"""Wrong Floor • portable, restartable master export. Run python render.py --help."""

import argparse, hashlib, os, subprocess, shutil, sys, time, json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCENE = ROOT / "scenes/ghost.json"
SOUND = ROOT / "sound.m4a"
FPS = 30
CHUNK = 30


def ffmpeg_path():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


def identity(size, samples, spatial):
    h = hashlib.sha256(f"{size}/{samples}/{spatial}/{CHUNK}".encode())
    for path in sorted(ROOT.rglob("*")):
        if (
            path.is_file()
            and path.suffix.lower()
            in (
                ".cpp",
                ".cu",
                ".py",
                ".inl",
                ".hpp",
                ".json",
                ".png",
                ".bobj",
                ".zip",
                ".m4a",
            )
            and "output" not in path.relative_to(ROOT).parts
            and not any(p.startswith(".") for p in path.relative_to(ROOT).parts)
        ):
            h.update(path.relative_to(ROOT).as_posix().encode())
            h.update(path.read_bytes())
    return h.hexdigest()[:14]


def segment(filename, frames, size, ffmpeg):
    temp = filename.with_suffix(".work.mp4")
    cmd = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{size}x{size}",
        "-r",
        str(FPS),
        "-i",
        "pipe:0",
        "-an",
        "-vf",
        "scale=out_color_matrix=bt709:out_range=tv:flags=lanczos+accurate_rnd+full_chroma_int,format=yuv420p",
        "-color_primaries",
        "bt709",
        "-colorspace",
        "bt709",
        "-color_trc",
        "bt709",
        "-c:v",
        "libx264",
        "-preset",
        "slow",
        "-crf",
        "14",
        "-threads",
        "4",
        "-bf",
        "0",
        "-g",
        "30",
        "-video_track_timescale",
        "90000",
        str(temp),
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        try:
            for im in frames:
                assert im.size == (size, size) and im.mode == "RGB"
                proc.stdin.write(im.tobytes())
            proc.stdin.close()
            if proc.wait():
                raise RuntimeError("FFmpeg could not encode the segment")
        finally:
            if proc.poll() is None:
                proc.kill()
    temp.replace(filename)


def assemble(parts, out, ffmpeg):
    listing = parts[0].parent / "concat.txt"
    listing.write_text("".join("file " + x.name + "\n" for x in parts))
    temp = out.with_suffix(".work.mp4")
    subprocess.run(
        [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "concat",
            "-safe",
            "1",
            "-i",
            str(listing),
            "-i",
            str(SOUND),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c",
            "copy",
            "-movflags",
            "+faststart",
            "-shortest",
            str(temp),
        ],
        check=True,
    )
    temp.replace(out)


def check(out, n, size):
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return
    info = json.loads(
        subprocess.check_output(
            [ffprobe, "-v", "error", "-show_streams", "-of", "json", str(out)]
        )
    )
    video, audio = info["streams"]
    if not (
        video["codec_name"] == "h264"
        and video["width"] == video["height"] == size
        and int(video["nb_frames"]) == n
        and video["avg_frame_rate"] == "30/1"
        and audio["codec_name"] == "aac"
        and abs(float(audio["duration"]) - n / FPS) < 0.08
    ):
        raise RuntimeError(
            "Output did not pass stream validation. Inspect it with ffprobe."
        )
    print("Validated video geometry, frame count, rate and audio duration.")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--quality",
        choices=["master", "ultra", "draft"],
        default="master",
        help="master 1440 square, ultra 2160 square or draft 720 square",
    )
    ap.add_argument(
        "--cpu", action="store_true", help="skip optional NVIDIA CUDA detection"
    )
    ap.add_argument(
        "--check",
        action="store_true",
        help="test isolated small frames in memory without saving any movie",
    )
    ap.add_argument(
        "--still",
        type=int,
        metavar="FRAME",
        help="save just one frame at the chosen quality",
    )
    args = ap.parse_args()
    size, samples, spatial = {
        "master": (1440, 3, 2),
        "ultra": (2160, 5, 2),
        "draft": (720, 1, 1),
    }[args.quality]
    if args.check:
        size, samples, spatial = 176, 1, 1
    os.environ["DANGER_GPU"] = "0" if args.cpu else "1"
    os.environ["DANGER_REQUIRE_GPU"] = "0"
    os.environ.setdefault(
        "OMP_NUM_THREADS",
        str(
            min(
                32,
                (
                    len(os.sched_getaffinity(0))
                    if hasattr(os, "sched_getaffinity")
                    else os.cpu_count() or 4
                ),
            )
        ),
    )
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    import danger
    import numpy as np

    ffmpeg = ffmpeg_path()
    p, pixels, n = danger.readscene(SCENE)
    assert n == 809 and p["fps"] == FPS and SOUND.stat().st_size > 0
    if args.still is not None and not 0 <= args.still < n:
        ap.error("Frame index must be 0 to 808")
    p["render"].update(width=size, height=size, samples=samples, spatial=spatial)
    print(
        f"Wrong Floor • {n} frames • {size} square • {samples} temporal x {spatial} spatial samples",
        flush=True,
    )
    engine = danger.engine(p)

    def frame(i):
        return danger.evaluate(p, pixels, engine, i)

    if args.check:
        subprocess.run(
            [ffmpeg, "-v", "error", "-i", str(SOUND), "-f", "null", "-"], check=True
        )
        for i in (
            0,
            17,
            82,
            130,
            153,
            170,
            194,
            236,
            270,
            306,
            335,
            380,
            388,
            400,
            416,
            492,
            530,
            554,
            605,
            644,
            679,
            726,
            772,
            808,
        ):
            a = np.asarray(frame(i))
            assert a.shape == (size, size, 3) and (i == 0 or a.std() > 2), i
        print("Scene, camera, audio and 24 test frames passed. No movie written.")
        return
    outdir = ROOT / "output"
    outdir.mkdir(exist_ok=True)
    if args.still is not None:
        path = outdir / f"{args.quality}-{args.still:04}.png"
        frame(args.still).save(path)
        print(path)
        return
    token = identity(size, samples, spatial)
    cache = outdir / ("parts-" + token)
    cache.mkdir(exist_ok=True)
    parts = []

    def frames(start, stop):
        for i in range(start, stop):
            now = time.monotonic()
            im = frame(i)
            print(f"{i+1:03}/{n}  {time.monotonic()-now:.2f} seconds", flush=True)
            yield im

    for start in range(0, n, CHUNK):
        path = cache / f"part-{start:04}.mp4"
        parts.append(path)
        if path.exists() and path.stat().st_size > 0:
            print("Resuming past", path.name, flush=True)
            continue
        segment(path, frames(start, min(start + CHUNK, n)), size, ffmpeg)
    result = outdir / f"Wrong-Floor-GamerGG19-{size}.mp4"
    assemble(parts, result, ffmpeg)
    check(result, n, size)
    print("Finished", result)


if __name__ == "__main__":
    main()
