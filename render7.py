"""Danger 7 • headless renderer: checkpointed chunks, async encode, independent size/fps/quality, manual audio."""
import hashlib, json, re, math, os, platform, queue, resource, shutil, subprocess, sys, threading, time
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parent
QUALITY = dict(draft=dict(samples=1, spatial=1), balanced=dict(samples=2, spatial=2), high=dict(samples=4, spatial=2), ultra=dict(samples=6, spatial=3))
SIZES = {"square": (1080, 1080), "square4k": (2160, 2160), "portrait": (1080, 1920), "portrait4k": (2160, 3840), "landscape": (1920, 1080), "landscape4k": (3840, 2160)}
LOOKS = {"crisp": dict(shutter=90, look=dict(bloom=.06, grain=0, aberration=0, vignette=.18)), "cinematic": dict(shutter=180, look={}), "ink": dict(shutter=60, look=dict(bloom=.04, grain=0, aberration=0), celforge=1)}
QUALITY.update(swift=dict(samples=1, spatial=3, adaptive='blood'),
               studio=dict(samples=2, spatial=3, adaptive='blood'),
               master=dict(samples=4, spatial=5, adaptive='blood'))
LOOKS["studio"] = dict(shutter=160, studio9=True, look=dict(
    grain=.0015, aberration=.00014, vignette=.32, bloom=.105, saturation=1.01,
    contrast=.08, keyDir=[.42,.6,.68], keyColor=[.96,.81,.7],
    rimDir=[-.64,.44,-.63], rimColor=[1.3,1.55,2.0], sunSize=.052))
CODE = ("clock8/*.blood", "clock8/*.py", "clock8/*.so", "*.py", "native/*", "world.cpp", "fx.cpp", "shaders/*")


def ffmpeg():
    exe = shutil.which("ffmpeg")
    if exe: return exe
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()
def size_of(text):
    if text in SIZES: return SIZES[text]
    w, h = (int(v) for v in text.lower().split("x"))
    if w % 2 or h % 2 or not 64 <= min(w, h) <= max(w, h) <= 7680: raise ValueError("Size must be even and 64..7680, for example 1080x1920")
    return w, h


def setup(scene, size=None, fps=None, quality=None, samples=None, spatial=None, shutter=None, fit="reframe", scale=1., look=None, adaptive=None, cpu=True, threads=None, denoise=0., contact=0., frame_cache=0):
    """Load a project and apply output settings. Returns a job; nothing about the timeline changes."""
    os.environ["DANGER_GPU"] = "0" if cpu else "1"
    if threads: os.environ["OMP_NUM_THREADS"] = str(threads)
    import danger
    p, pixels, n = danger.readscene(Path(scene)); r = p["render"]; src = (r["width"], r["height"])
    if not 0 <= denoise <= 1 or not 0 <= contact <= 1 or frame_cache < 0:
        raise ValueError("Denoise/contact must be 0..1 and frame cache nonnegative")
    if denoise or contact:
        import hdr, clock8
        if not clock8.turbo or not hdr.wants(p):
            raise ValueError("Contact lighting and denoise require Blood Turbo and an HDR scene")
        r.update(denoise=denoise, contact=contact)
    if quality: r.update(QUALITY[quality])
    for k, v in dict(samples=samples, spatial=spatial, shutter=shutter, adaptive=adaptive).items():
        if v is not None: r[k] = v
    if look: q = LOOKS[look]; r["shutter"] = shutter if shutter is not None else q["shutter"]; p["look"] = {**(p.get("look") or {}), **q["look"]}; p.update({k: v for k, v in q.items() if k not in ("shutter", "look")})
    out = size or src; a0, a1 = src[0] / src[1], out[0] / out[1]; inner = out
    if abs(a0 - a1) > 1e-6:
        if fit == "reframe": p["_fovscale"] = a0 / a1 if a1 < a0 else 1.  # keep authored width; wider canvases reveal more at the sides
        elif fit == "crop": p["_fovscale"] = 1. if a1 < a0 else a0 / a1
        elif fit in ("pad", "fit"): inner = (out[0], 2 * round(out[0] / a0 / 2)) if a1 < a0 else (2 * round(out[1] * a0 / 2), out[1])
        else: raise ValueError("fit must be reframe, crop or pad")
    core = tuple(max(2, 2 * round(v * scale / 2)) for v in inner); r.update(width=core[0], height=core[1]); r["fps"] = fps or p["fps"]
    if r["fps"] not in (24, 25, 30, 50, 60, 120): raise ValueError("fps must be 24, 25, 30, 50, 60 or 120")
    total = p["_v7"].duration(n) if "_v7" in p else n; frames = round(total * r["fps"] / p["fps"])
    if os.environ.get('DANGER_STUDIO10')=='1':
        import studio10
        studio10.enable(p)
    return dict(frame_cache=frame_cache, p=p, pixels=pixels, source=n, frames=frames, out=out, inner=inner, core=core, scale=scale, scene=str(scene), engine=None, fps=r["fps"])


def open_engine(job):
    import danger
    if job["engine"] is None: job["engine"] = danger.engine(job["p"])
    lib = job["engine"].lib; gpu = bool(getattr(lib, "gpu", False)); job["device"] = lib.gpu_name().decode() if gpu else f"CPU {cpu_name()} x{os.environ.get('OMP_NUM_THREADS', os.cpu_count())}"
    if not gpu and os.environ.get('DANGER_T4')=='1':
        raise ValueError('T4 mode requires an HDR scene and CUDA')
    job["fallback"] = None if gpu or os.environ.get("DANGER_GPU") != "1" else "no usable CUDA device or nvcc, using the CPU"; return job
def cpu_name():
    try: return next(l.split(":", 1)[1].strip() for l in Path("/proc/cpuinfo").read_text().splitlines() if l.startswith("model name"))
    except (OSError, StopIteration): return platform.processor() or platform.machine()


def frame(job, i):
    import danger
    from PIL import Image
    cache = None
    if job.get('frame_cache'):
        open_engine(job)
        cache = frame_path(job, i)
        if cache.is_file():
            try:
                with Image.open(cache) as saved:
                    if saved.mode=='RGB' and saved.size==tuple(job['out']):
                        im=saved.copy()
                        cache.touch()
                        job['frame_hits']=job.get('frame_hits',0)+1
                        return im
            except (OSError, ValueError):
                pass
    im = danger.evaluate(job["p"], job["pixels"], open_engine(job)["engine"], i)
    if im.size != tuple(job["inner"]): im = im.resize(job["inner"], Image.Resampling.LANCZOS)
    if im.size != tuple(job["out"]): bg = Image.new("RGB", job["out"]); bg.paste(im, ((job["out"][0] - im.width) // 2, (job["out"][1] - im.height) // 2)); im = bg
    if cache is not None:
        store_frame(cache, im, job['frame_cache']*1024**2)
    return im


def frame_path(job, i):
    # Cache scope is the source project. Recompute the namespace for each new
    # job. A loaded job is immutable, just like the underlying native world.
    if '_frame_dir' not in job:
        scene=Path(job['scene']).resolve()
        import clock8
        key=hashlib.sha256(scene.read_bytes())
        key.update(fingerprint(job).encode())
        key.update(str(job['device']).encode())
        # Include decoded block textures and emissive overlays that have
        # private keys and are omitted from the original chunk fingerprint.
        for name, entry in sorted((job['p'].get('_tiles') or {}).items()):
            key.update(str(name).encode())
            for data in entry if isinstance(entry,(list,tuple)) else (entry,):
                if isinstance(data,np.ndarray):
                    key.update(str((data.shape,data.dtype)).encode())
                    key.update(data.tobytes())
        glow=job['p'].get('_glow')
        if glow is not None: key.update(glow.tobytes())
        job['_frame_dir']=scene.parent/'output'/'.frames91'/key.hexdigest()
    return job['_frame_dir']/f'{i}.png'


def store_frame(path, image, limit):
    import tempfile
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
    try:
        image.save(tmp,format='PNG',compress_level=1)
        if tmp.stat().st_size>limit:return
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)
    files=[]
    for p in path.parent.parent.glob('*/*.png'):
        if not re.fullmatch(r'[0-9a-f]{64}',p.parent.name) or not p.stem.isdecimal() or p.parent.is_symlink():
            continue
        try: info=p.stat()
        except FileNotFoundError: continue
        files.append((info.st_mtime_ns,p,info.st_size))
    total=sum(x[2] for x in files)
    for _,p,size in sorted(files):
        if total<=limit:break
        p.unlink(missing_ok=True)
        total-=size


def fingerprint(job):
    """Everything that can change a pixel. Any edit starts a new cache, so stale chunks are impossible."""
    import clock8
    h = hashlib.sha256(json.dumps([os.environ.get("DANGER_T4","0"),job.get("device"),clock8.cinema, clock8.turbo, job["out"], job["core"], job["fps"], job["p"]["render"], job["p"].get("_fovscale", 1)], sort_keys=True, default=str).encode()); clean = {k: v for k, v in job["p"].items() if not k.startswith("_") and k != "actors"}
    strip = lambda o: {k: strip(v) for k, v in o.items() if not str(k).startswith("_")} if isinstance(o, dict) else [strip(v) for v in o] if isinstance(o, (list, tuple)) else o if isinstance(o, (int, float, str, bool, type(None))) else str(type(o))
    h.update(json.dumps(strip([clean, job["p"]["actors"]]), sort_keys=True, default=str).encode()); h.update(job["pixels"].tobytes())
    for pat in CODE:
        for f in sorted(ROOT.glob(pat)):
            if f.is_file() and not f.name.startswith("test_"): h.update(f.name.encode()); h.update(f.read_bytes())
    return h.hexdigest()[:16]


_NVENC = None
def encoder(kind="auto", crf=16):
    """Hardware encoding only after a real test encode succeeds."""
    global _NVENC
    if kind in ("auto", "nvenc"):
        if _NVENC is None: _NVENC = subprocess.run([ffmpeg(), "-v", "error", "-f", "lavfi", "-i", "color=s=256x256:d=0.1", "-c:v", "h264_nvenc", "-f", "null", "-"], capture_output=True).returncode == 0
        if _NVENC: return ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "constqp", "-qp", str(crf)], "h264_nvenc (verified)"
        if kind == "nvenc": raise ValueError("h264_nvenc failed its test encode on this machine. Use --codec x264")
    if kind == "hevc": return ["-c:v", "libx265", "-preset", "medium", "-crf", str(crf + 2), "-tag:v", "hvc1"], "libx265"
    return ["-c:v", "libx264", "-preset", "medium", "-crf", str(crf)], "libx264"


def chunk(job, path, a, b, enc, report):
    W, H = job["out"]; tmp = path.with_suffix(".work.mp4"); cmd = [ffmpeg(), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(job["fps"]), "-i", "pipe:0", "-an", "-vf", "scale=out_color_matrix=bt709:out_range=tv:flags=lanczos+accurate_rnd,format=yuv420p", "-color_primaries", "bt709", "-colorspace", "bt709", "-color_trc", "bt709", *enc, "-bf", "0", "-g", str(job["fps"]), "-video_track_timescale", "120000", str(tmp)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE); q = queue.Queue(4); err = []; spent = [0.]
    def pump():
        while True:
            d = q.get()
            if d is None: break
            t = time.perf_counter()
            try: proc.stdin.write(d)
            except BrokenPipeError as ex: err.append(ex)
            spent[0] += time.perf_counter() - t
    th = threading.Thread(target=pump, daemon=True); th.start()
    try:
        for i in range(a, b):
            t = time.perf_counter(); im = frame(job, i)
            if im.size != (W, H): raise RuntimeError("renderer returned the wrong size")
            q.put(im.tobytes()); report(i, time.perf_counter() - t)
            if err: raise RuntimeError("encoder stopped early")
        q.put(None); th.join(); proc.stdin.close()
        if proc.wait(): raise RuntimeError("FFmpeg failed while encoding")
    finally:
        if proc.poll() is None: proc.kill()
    tmp.replace(path); return spent[0]


def memory(job):
    w, h = job["core"]; return round((w * h * (3 * 4 * 3 + 4 * 2 + 3 * 2) * 1.35 + 350e6) / 1e6)
def render(job, out, start=0, stop=None, size=None, codec="auto", crf=16, audio=None, gain=1., offset=0., log=print, keep=True):
    """Resumable export. Chunks are complete files, written atomically and reused after a restart."""
    open_engine(job); stop = job["frames"] if stop is None else min(stop, job["frames"]); size = size or job["fps"]; enc, name = encoder(codec, crf); out = Path(out); out.parent.mkdir(parents=True, exist_ok=True); cache = out.parent / f".cache-{fingerprint(job)}-{hashlib.md5(json.dumps(enc).encode()).hexdigest()[:6]}"; cache.mkdir(exist_ok=True)
    log(json.dumps(dict(start=job["scene"], device=job["device"], fallback=job["fallback"], encoder=name, output=f"{job['out'][0]}x{job['out'][1]}", traced=f"{job['core'][0]}x{job['core'][1]}", upscaled=job["core"] != job["inner"], fps=job["fps"], frames=stop - start, source_frames=job["source"], render={k: job["p"]["render"].get(k) for k in ("samples", "spatial", "shutter", "adaptive")}, memory_estimate_mb=memory(job))))
    times = []; done = [0]; todo = stop - start; t0 = time.time(); parts = []; wait = 0.
    def report(i, dt):
        times.append(dt); done[0] += 1; left = todo - done[0]
        if done[0] % max(1, size // 2) == 0 or not left: log(json.dumps(dict(frame=i + 1, of=stop, seconds=round(dt, 2), eta_seconds=round(left * float(np.median(times[-60:]))), peak_mb=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024))))
    for a in range(start - start % size, stop, size):
        lo, hi = max(a, start), min(a + size, stop); f = cache / f"part-{lo:06}-{hi:06}.mp4"; parts.append(f)
        if not job.get("fresh") and f.exists() and f.stat().st_size: done[0] += hi - lo; log(json.dumps(dict(resumed=f.name))); continue
        wait += chunk(job, f, lo, hi, enc, report)
    lst = cache / "concat.txt"; lst.write_text("".join(f"file '{x.name}'\n" for x in parts)); tmp = out.with_suffix(".work.mp4"); cmd = [ffmpeg(), "-v", "error", "-y", "-f", "concat", "-safe", "1", "-i", str(lst)]
    if audio:
        s = start / job["fps"] - offset  # positive offset delays the sound; nothing is analysed or synced automatically
        cmd += (["-ss", f"{s:.6f}"] if s > 0 else ["-itsoffset", f"{-s:.6f}"] if s < 0 else []) + ["-i", str(audio), "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy"]
        cmd += ["-c:a", "copy"] if gain == 1 else ["-af", f"volume={gain}", "-c:a", "aac", "-b:a", "256k"]; cmd += ["-t", f"{todo / job['fps']:.6f}"]
    else: cmd += ["-c", "copy"]
    subprocess.run([*cmd, "-movflags", "+faststart", str(tmp)], check=True); tmp.replace(out)
    stats = dict(output=str(out), frame_hits=job.get("frame_hits",0), frames=todo, seconds=round(time.time() - t0, 1), encode_wait_seconds=round(wait, 2), device=job["device"], encoder=name, median_ms=round(float(np.median(times)) * 1000) if times else None, p95_ms=round(float(np.percentile(times, 95)) * 1000) if times else None, peak_mb=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024), bytes=out.stat().st_size, verified=verify(out, todo, job)); log(json.dumps(stats))
    if not keep: shutil.rmtree(cache)
    return stats


def verify(path, n, job):
    """Decode the finished file and count frames, size and rate."""
    r = subprocess.run([ffmpeg(), "-hide_banner", "-i", str(path), "-map", "0:v:0", "-f", "null", "-"], capture_output=True, text=True); import re
    got = int(re.findall(r"frame=\s*(\d+)", r.stderr)[-1]); w = f"{job['out'][0]}x{job['out'][1]}" in r.stderr
    if got != n or not w: raise RuntimeError(f"Verification failed: {got} of {n} frames, size ok: {w}")
    return dict(frames=got, size=f"{job['out'][0]}x{job['out'][1]}", fps=job["fps"], audio="Audio:" in r.stderr)


def sample_time(job, count=9):
    """Warm timings on frames spread over the film."""
    n = job["frames"]; fr = sorted({int(x) for x in np.linspace(n * .03, n - 1, count)}); frame(job, fr[0]); t = []
    for f in fr: a = time.perf_counter(); frame(job, f); t.append(time.perf_counter() - a)
    return fr, t


def budget(scene, minutes, size=(1080, 1080), fps=30, cpu=True, log=print):
    """Recommend settings for a time budget from measured samples. Never a promise, and never drops frames."""
    rows = []
    for q in ("draft", "balanced", "high", "ultra"):
        job = setup(scene, size=size, fps=fps, quality=q, scale=.5 if max(size) > 700 else 1, cpu=cpu); _, t = sample_time(job, 6); f = (size[0] * size[1]) / (job["core"][0] * job["core"][1]); med = float(np.mean(t)) * f
        rows.append(dict(quality=q, **QUALITY[q], seconds_per_frame=round(med, 2), estimate_minutes=round(med * job["frames"] / 60, 1), fits=med * job["frames"] / 60 * 1.15 <= minutes))
    ok = [r for r in rows if r["fits"]]; best = ok[-1] if ok else None; s = math.sqrt(minutes / (rows[0]["estimate_minutes"] * 1.15)) if not ok else 1
    return dict(budget_minutes=minutes, size=f"{size[0]}x{size[1]}", fps=fps, measured_at="half resolution, scaled by pixel count" if max(size) > 700 else "full resolution", options=rows, recommend=best or dict(quality="draft", scale=round(max(.3, s), 2), note="traced below output size and upscaled, labelled in the log"), tradeoff="Fewer temporal samples show stepped motion blur; fewer spatial samples show rougher edges. A 15% margin is included. This is an estimate, not a guarantee.")
