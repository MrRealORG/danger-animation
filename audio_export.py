"""Manual soundtrack placement. Audio files stay outside the scene and repository."""

import os
from pathlib import Path
import math
import subprocess


def mix(
    ffmpeg,
    video,
    audio,
    destination,
    start,
    duration,
    delay=0,
    gain=-7.1,
    effects=False,
):
    audio = Path(audio).resolve()
    if not audio.is_file():
        raise ValueError("Missing audio file " + str(audio))
    if not math.isfinite(delay) or not -120 <= gain <= 18:
        raise ValueError("Invalid audio delay or gain")
    # Use a silent bed of the requested length even if the music ended before a partial render.
    samples = round(duration * 48000)
    shift = max(
        -round(start * 48000) - 10**10, min(samples, round((delay - start) * 48000))
    )
    trim = max(0, -shift)
    offset = max(0, shift)
    filters = [
        f"anullsrc=r=48000:cl=stereo,atrim=end_sample={samples}[bed]",
        f"[1:a:0]aresample=48000,atrim=start_sample={trim},asetpts=PTS-STARTPTS,volume={gain}dB,adelay={offset}S:all=1[m]",
    ]
    if effects:
        filters += ["[0:a:0]aresample=48000,volume=-4.5dB[fx]"]
    sources = "[bed][m]" + ("[fx]" if effects else "")
    fade = max(0, duration - 0.04)
    filters += [
        f"{sources}amix=inputs={3 if effects else 2}:duration=first:normalize=0,alimiter=limit=0.85:level=0:latency=1,afade=t=out:st={fade}:d=0.04[a]"
    ]
    destination = Path(destination)
    tmp = destination.with_suffix(f".{os.getpid()}.audio.mp4")
    if destination.resolve() == audio:
        raise ValueError("Choose a separate audio input and movie destination")
    try:
        subprocess.run(
            [
                ffmpeg,
                "-v",
                "error",
                "-nostdin",
                "-y",
                "-i",
                str(video),
                "-i",
                str(audio),
                "-filter_complex",
                ";".join(filters),
                "-map",
                "0:v:0",
                "-map",
                "[a]",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-b:a",
                "256k",
                "-movflags",
                "+faststart",
                str(tmp),
            ],
            check=True,
        )
        tmp.replace(destination)
    finally:
        tmp.unlink(missing_ok=True)
