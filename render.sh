#!/usr/bin/env bash
# One-command local render: ./render.sh [scene] [extra danger7 options]
set -euo pipefail
cd "$(dirname "$0")"
command -v g++ >/dev/null || { echo "Install a C++ compiler first: apt install g++   or   xcode-select --install"; exit 1; }
if python3 -c 'import numpy, PIL; import shutil; assert shutil.which("ffmpeg") or __import__("imageio_ffmpeg")' >/dev/null 2>&1; then
    PY=python3
else
    if [ ! -x .venv/bin/python ]; then python3 -m venv .venv; fi
    PY=.venv/bin/python
    if ! "$PY" -c 'import numpy, PIL, imageio_ffmpeg' >/dev/null 2>&1; then "$PY" -m pip install -r requirements.txt; fi
fi
scene=films/wrong-floor/wrong-floor-v7.d7
if [[ $# -gt 0 && "$1" != -* ]]; then scene="$1"; shift; fi
extra=(); [ "$scene" = films/wrong-floor/wrong-floor-v7.d7 ] && extra=(--audio films/wrong-floor/original/sound.m4a)
gpu=(); command -v nvidia-smi >/dev/null && command -v nvcc >/dev/null && gpu=(--gpu)
exec "$PY" danger7.py render "$scene" --size square --quality balanced ${extra[@]+"${extra[@]}"} ${gpu[@]+"${gpu[@]}"} -o "output/$(basename "${scene%.*}").mp4" "$@"
