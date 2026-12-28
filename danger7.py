#!/usr/bin/env python3
"""Danger Animation 7. Run `python danger7.py <command> --help`.

  check FILE              validate and report
  compile FILE            expand directions to editable JSON (--dry-run prints a summary)
  frame FILE -f 48        one still          render FILE -o out.mp4     resumable video
  discover [text]         animatable paths   schema                     JSON Schema
  path FILE               camera path preview (SVG)   debug FILE -f 48  IK and contact overlay
  patch FILE ops.json     undoable edit      undo FILE                  bench / profile / budget
  preset FILE NAME --start 40 --stop 90 --actor Mira     save lines, reuse with `30 use NAME actor=Lexion`
"""
import argparse, json, os, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent
def out(o): print(json.dumps(o, indent=1, default=float))


def camera_svg(job, path):
    """Top view: eye path, targets every 12 frames, FOV as wedge, actor and prop paths."""
    import numpy as np, hdr, math
    p = job["p"]; st = p.get("_v7"); n = job["source"]; h = None; E, T, F, A = [], [], [], {}
    for f in np.linspace(0, n - 1, min(240, n)):
        sh = next(s for s in p["shots"] if s["range"][0] <= f < s["range"][1]); c, _ = hdr.camera(p, sh, f, None); E.append(c[:3]); T.append(c[3:6]); F.append((f, c[6]))
        for a in p["actors"]:
            if a.get("from", 0) <= f < a.get("until", 1e9): import animations; A.setdefault(a["name"], []).append(animations.skeleton(a, f, p)[0]["body"][0])
    E, T = np.array(E), np.array(T); pts = np.vstack([E, *[np.array(v) for v in A.values()]])[:, [0, 2]]; lo, hi = pts.min(0) - .8, pts.max(0) + .8; k = 760 / max(hi - lo); X = lambda v: f"{(v[0] - lo[0]) * k + 20:.1f},{(v[2] - lo[1]) * k + 20:.1f}"; s = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 800" font-family="monospace" font-size="12"><rect width="800" height="800" fill="#14161b"/>']
    for i in range(0, len(E), max(1, len(E) // 20)): d = T[i] - E[i]; a = math.atan2(d[2], d[0]); w = math.radians(F[i][1] / 2); q = [E[i] + np.array([math.cos(a + b), 0, math.sin(a + b)]) * 1.1 for b in (-w, w)]; s.append(f'<path d="M{X(E[i])} L{X(q[0])} L{X(q[1])}Z" fill="#6cf" opacity=".13"/><text x="{X(E[i]).split(",")[0]}" y="{X(E[i]).split(",")[1]}" fill="#9ab">{F[i][0]:.0f} · {F[i][1]:.0f}°</text>')
    s.append(f'<polyline points="{" ".join(X(v) for v in E)}" fill="none" stroke="#6cf" stroke-width="2"/>')
    for i, (nme, v) in enumerate(A.items()): s.append(f'<polyline points="{" ".join(X(x) for x in v)}" fill="none" stroke="hsl({i * 70 + 100},70%,60%)" stroke-width="5" stroke-linecap="round"/><text x="{X(v[0]).split(",")[0]}" y="{float(X(v[0]).split(",")[1]) - 8}" fill="#fff">{nme}</text>')
    Path(path).write_text("\n".join(s) + "</svg>")


def debug(job, f, path):
    """Bones, IK targets (green reached, red out of reach), planted soles and the camera lock point."""
    import render7, hdr, camera7, animations; from PIL import ImageDraw
    im = render7.frame(job, int(f)).convert("RGB"); d = ImageDraw.Draw(im); p = job["p"]; W, H = im.size; t = (f + .5) * p["fps"] / job["fps"]; t = p["_v7"].scene_time(t) if "_v7" in p else t; sh = next(s for s in p["shots"] if s["range"][0] <= t < s["range"][1]); cam, roll = hdr.camera(p, sh, t, job["engine"]); P = lambda v: camera7.project(cam, roll, W, H, v); info = []
    for a in p["actors"]:
        if not a.get("from", 0) <= t < a.get("until", 1e9): continue
        b, *_ = animations.skeleton(a, t, p, job["engine"].lib)
        for chain in (("torso", "head"), ("armR", "elbowR", "handR"), ("armL", "elbowL", "handL"), ("body", "legR", "kneeR", "footR"), ("body", "legL", "kneeL", "footL")):
            q = [P(b[c][0]) for c in chain]
            if all(x is not None for x in q): d.line([tuple(x[:2]) for x in q], fill=(255, 210, 60), width=max(2, H // 400))
        for r in getattr(b, "report", None) or []:
            q = P(r["target"]); info.append(r)
            if q is not None: c = (80, 255, 120) if r["reachable"] else (255, 60, 60); s = H // 90; d.ellipse([q[0] - s, q[1] - s, q[0] + s, q[1] + s], outline=c, width=3)
    for L in (camera7.locks(p["_v7"], t) if "_v7" in p else []):
        q = P(camera7._want(p["_v7"], L, t, p, job["engine"]))
        if q is not None: s = H // 60; d.line([q[0] - s, q[1], q[0] + s, q[1]], fill=(90, 200, 255), width=2); d.line([q[0], q[1] - s, q[0], q[1] + s], fill=(90, 200, 255), width=2); info.append(dict(camera_lock=L["to"], pixel=[round(float(v), 3) for v in q[:2]], anchor=L["anchor"]))
    im.save(path); return info


def schema():
    import properties7 as P
    from timeline7 import CURVES, SPECIAL, EXTRAP, TYPES
    key = {"oneOf": [{"type": "array", "minItems": 2, "maxItems": 3, "description": "[source frame, value, ease?]"}, {"type": "object", "required": ["t", "v"], "properties": {"t": {"type": "number"}, "v": {}, "ease": {"$ref": "#/$defs/ease"}, "in": {}, "out": {}}}]}
    rng = {"type": "array", "items": {"type": "number"}, "minItems": 2, "maxItems": 2}
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": "danger.scene.7", "title": "Danger Animation 7 project", "type": "object", "required": ["format"], "properties": {"format": {"enum": ["danger.scene.7", "danger.scene.1"]}, "direct": {"oneOf": [{"type": "string"}, {"type": "array", "items": {"type": "string"}}]}, "fps": {"type": "number", "minimum": 1, "maximum": 120}, "actors": {"type": "array", "maxItems": 64}, "shots": {"type": "array", "minItems": 1},
        "v7": {"type": "object", "required": ["version"], "properties": {"version": {"const": 7}, "markers": {"type": "object", "additionalProperties": {"type": "number"}}, "curves": {"type": "object"}, "tracks": {"type": "array", "items": {"type": "object", "required": ["path", "keys"], "properties": {"path": {"type": "string"}, "type": {"enum": list(TYPES)}, "mode": {"enum": ["replace", "add", "multiply"]}, "axis": {"enum": [0, 1, 2]}, "keys": {"type": "array", "items": key, "minItems": 1}, "range": rng, "blend": {"type": "number", "minimum": 0}, "weight": {}, "layer": {"type": "string"}, "before": {"enum": list(EXTRAP)}, "after": {"enum": list(EXTRAP)}, "offset": {"type": "number"}, "rate": {"type": "number"}}}},
            "time": {"type": "array", "items": {"type": "object", "required": ["domain", "range", "keys"], "properties": {"domain": {"type": "string", "pattern": "^(global|camera|effects|(shot|actor|bone|face|prop):.+)$"}, "range": rng, "preserveDuration": {"type": "boolean"}}}}, "locks": {"type": "array", "items": {"type": "object", "required": ["type", "actor", "range"], "properties": {"type": {"enum": ["world", "channel"]}, "range": rng}}}, "camera": {"type": "array"}, "cameraLocks": {"type": "array"}, "events": {"type": "array"}, "objects": {"type": "array"}, "follow": {"type": "array"}, "reducedFlash": {"type": "boolean"}, "reducedShake": {"type": "boolean"}}}},
        "$defs": {"ease": {"oneOf": [{"enum": [*CURVES, *SPECIAL]}, {"type": "array", "items": {"type": "number"}, "minItems": 4, "maxItems": 4}, {"type": "object"}]}}, "x-properties": P.discover()}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("command", choices="check compile frame render discover schema path debug patch undo bench profile budget prompt safe preset".split()); ap.add_argument("file", nargs="?"); ap.add_argument("extra", nargs="?")
    ap.add_argument("-o", "--out"); ap.add_argument("-f", "--frame", type=float, default=0); ap.add_argument("--size", help="square, portrait, landscape, square4k, portrait4k, landscape4k or WxH"); ap.add_argument("--fps", type=int); ap.add_argument("--quality", choices=["draft", "balanced", "high", "ultra", "swift", "studio", "master"]); ap.add_argument("--samples", type=int); ap.add_argument("--spatial", type=int); ap.add_argument("--shutter", type=float); ap.add_argument("--fit", default="reframe", choices=["reframe", "crop", "pad"]); ap.add_argument("--scale", type=float, default=1., help="traced fraction of the output; below 1 is upscaled and labelled"); ap.add_argument("--look", choices=["crisp", "cinematic", "ink", "studio"]); ap.add_argument("--fast", action="store_true", help="adaptive edge sampling")
    ap.add_argument("--gpu", action="store_true"); ap.add_argument("--threads", type=int); ap.add_argument("--start", type=int, default=0); ap.add_argument("--stop", type=int); ap.add_argument("--codec", default="auto", choices=["auto", "x264", "hevc", "nvenc"]); ap.add_argument("--crf", type=int, default=16); ap.add_argument("--audio"); ap.add_argument("--gain", type=float, default=1.); ap.add_argument("--audio-offset", type=float, default=0., help="seconds, positive delays the sound"); ap.add_argument("--dry-run", action="store_true"); ap.add_argument("--actor", help="actor to generalize when saving a preset"); ap.add_argument("--minutes", type=float, default=30)
    ap.add_argument('--denoise',type=float,default=0.,help='Blood edge-aware filter strength 0..1')
    ap.add_argument('--contact',type=float,default=0.,help='Blood contact shadows and colour bounce 0..1')
    ap.add_argument('--frame-cache',type=int,default=0,help='Lossless PNG frame cache budget in MiB')
    ap.add_argument('--t4',action='store_true',help='Require CUDA and use fresh GPU lens rendering')
    ap.add_argument('--fresh',action='store_true',help='Ignore earlier render chunks and frames')
    a = ap.parse_args(argv); os.environ.setdefault("OMP_NUM_THREADS", str(a.threads or os.cpu_count() or 4)); sys.path.insert(0, str(ROOT)); c = a.command
    if c == "discover": import properties7; [print(f"{r['path']:<34}{str(r['default']):<14}{str(r['min']) + '..' + str(r['max']):<16}{r['unit']:<9}{r['about']}") for r in properties7.discover(a.file or "")]; return
    if c == "schema": s = json.dumps(schema(), indent=1); Path(a.out).write_text(s) if a.out else print(s); return
    if c == "prompt": import prompts7; return print(prompts7.to_d7(a.file))
    if not a.file: ap.error("give a scene file")
    if c == "preset": import compile7; return out(dict(wrote=str(compile7.save_preset(a.file, a.extra or "preset", a.start, a.stop if a.stop is not None else 1e9, a.actor))))
    if c == "patch": import patch7; return print(patch7.commit(a.file, json.loads(Path(a.extra).read_text() if Path(a.extra).exists() else a.extra), a.dry_run) or "no change")
    if c == "undo": import patch7; return print(patch7.undo(a.file))
    if c == "compile":
        import compile7, patch7
        p = compile7.load(a.file); v = p.get("v7", {}); s = {k: len(v.get(k, [])) for k in ("tracks", "locks", "camera", "events", "time", "objects")}; s["keys"] = sum(len(t["keys"]) for t in v.get("tracks", []))
        if a.dry_run: return out(s)
        f = Path(a.out or Path(a.file).with_suffix(".json"))
        if f.resolve() == Path(a.file).resolve(): raise ValueError("choose another output with -o")
        import danger; danger.relocate(p, Path(a.file).resolve().parent, f.resolve().parent) if f.resolve().parent != Path(a.file).resolve().parent else None; f.write_text(patch7.dump(p)); return out(dict(wrote=str(f), **s))
    import render7
    if a.t4:
        if c not in ('frame','render'): ap.error('--t4 requires frame or render')
        os.environ.update(DANGER_T4='1',DANGER_REQUIRE_GPU='1')
        a.gpu=a.fresh=True
    if a.fresh and a.frame_cache: ap.error('--fresh and --t4 exclude --frame-cache')
    kw = dict(size=render7.size_of(a.size) if a.size else None, fps=a.fps, quality=a.quality, samples=a.samples, spatial=a.spatial, shutter=a.shutter, fit=a.fit, scale=a.scale, look=a.look, adaptive=True if a.fast else None, cpu=not a.gpu, threads=a.threads)
    if c == "budget": return out(render7.budget(a.file, a.minutes, kw["size"] or (1080, 1080), a.fps or 30, not a.gpu))
    job = render7.setup(a.file, denoise=a.denoise, contact=a.contact, frame_cache=a.frame_cache, **kw)
    job["fresh"]=a.fresh
    if c == "check": import patch7; return out(dict(ok=True, scene=a.file, source_frames=job["source"], output_frames=job["frames"], fps=job["fps"], size=job["out"], actors=[x["name"] for x in job["p"]["actors"]], markers=job["p"].get("v7", {}).get("markers", {})))
    dst = a.out or f"output/{Path(a.file).stem}" + {"render": ".mp4", "path": "-camera.svg"}.get(c, f"-{int(a.frame):04}.png"); Path(dst).parent.mkdir(parents=True, exist_ok=True)
    if c == "frame": render7.frame(job, int(a.frame)).save(dst); return out(dict(wrote=dst, device=job["device"]))
    if c == "safe":
        from PIL import ImageDraw
        im = render7.frame(job, int(a.frame)); d = ImageDraw.Draw(im); W, H = im.size
        for m, col in ((.05, (255, 210, 60)), (.10, (90, 220, 255))): d.rectangle([W * m, H * m, W * (1 - m), H * (1 - m)], outline=col, width=max(2, H // 500))
        im.save(dst); return out(dict(wrote=dst, yellow="action safe 90%", blue="title safe 80%"))
    if c == "render": render7.render(job, dst, a.start, a.stop, codec=a.codec, crf=a.crf, audio=a.audio, gain=a.gain, offset=a.audio_offset, log=lambda s: print(s, flush=True)); return
    if c == "path": camera_svg(job, dst); return out(dict(wrote=dst))
    if c == "debug": return out(dict(wrote=dst, constraints=debug(job, a.frame, dst)))
    if c == "bench": fr, t = render7.sample_time(job, 12); import numpy as np, resource; return out(dict(device=job["device"], size=job["core"], frames=fr, median_ms=round(float(np.median(t)) * 1000), p95_ms=round(float(np.percentile(t, 95)) * 1000), peak_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024))
    if c == "profile":
        import profile7; render7.open_engine(job); render7.frame(job, 1); T = profile7.attach(job["engine"]); fr = [int(job["frames"] * k) for k in (.1, .3, .5, .7, .9)]; t = time.perf_counter(); im = [render7.frame(job, f) for f in fr]; tot = (time.perf_counter() - t) / len(fr); return out(dict(device=job["device"], total_ms=round(tot * 1000), stages_ms={k: round(v / len(fr) * 1000, 1) for k, v in sorted(T.items(), key=lambda q: -q[1])}))


if __name__ == "__main__":
    try: main()
    except (ValueError, FileNotFoundError, RuntimeError) as ex: print("error: " + str(ex), file=sys.stderr); sys.exit(2)
