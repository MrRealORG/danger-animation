# Danger Animation 10.1 · Fresh CPU rendering

[Run the engine and reproduce the benchmark](V101.md) · [Raw data](bench101.json)

Blood mesh processing and direct-light optimizations. On six fresh CPU frames, rendering took 3.22 s versus 7.41 s with identical pixels. After the first frame the measured gain was 1.36×.

# Danger Animation 10.0 · Blood Studio

[Setup, new controls, benchmarks and sample scenes](V10.md) · [Last Sip 4K and Colab](LAST-SIP.md)

```sh
python danger10.py options
python danger10.py render scenes/v10/grip.d7 --size 720x720 --quality studio -o grip.mp4
```

## Earlier releases

# Danger Animation 7  /  Selected CPU build

Unzip the complete folder. From the directory containing this file use Linux or WSL2 with Python 3.10–3.12, g++ and OpenMP. The render uses the original stereo recording. Some scenes include flashes.

Run a quick 2-second test with sound.

```bash
bash render.sh --size 360x360 --quality draft --stop 60 -o output/check.mp4
```

For the complete square film, run `bash render.sh`. For smoother motion and the same duration use `bash render.sh --fps 60 --quality high -o output/smooth.mp4`. For square UHD add `--size 2160x2160`. The long exports require much more compute than the test. New runs reuse completed chunks. Keep your output path and settings consistent for a resume.

The Python engine works independently of the optional browser editor. See SELECTION.md for the comparison, restored assets and test scope.

```bash
./render.sh                                   # Wrong Floor v7, 1080 square, sound included
./render.sh scenes/v7/face-closeup.d7         # any other scene
```

You need Python 3.9+, `g++` with OpenMP and about 1 GB of free memory. FFmpeg comes with `imageio-ffmpeg`.
Interrupted renders continue where they stopped: run the same command again.

## Everyday commands

```bash
python danger7.py check   scenes/v7/face-closeup.d7              # errors with line, legal range, suggestion
python danger7.py frame   scenes/v7/scale-lock.d7 -f 48 --size 720x720 -o still.png
python danger7.py render  scenes/v7/action-flight.d7 --size portrait --fps 60 --quality high -o out.mp4
python danger7.py compile scenes/v7/face-closeup.d7 -o face.json # every preset becomes editable keys
python danger7.py discover brow                                  # find a property path
python danger7.py debug   scenes/v7/scale-lock.d7 -f 50 -o ik.png # bones, IK targets, lock point
python danger7.py path    scenes/v7/action-flight.d7 -o cam.svg  # camera path from above
python danger7.py safe    scenes/v7/face-closeup.d7 --size portrait -f 48 -o safe.png
python danger7.py budget  films/wrong-floor/wrong-floor-v7.d7 --minutes 30
python danger7.py patch   face.json '[{"op":"scale","path":"GamerGG19.face.jaw.open","range":[40,90],"by":0.8}]' --dry-run
python danger7.py undo    face.json
OMP_NUM_THREADS=4 python -m unittest test_v5 test_v6 test_v7     # needs requirements-dev.txt
```

## Read next

| File | For |
| --- | --- |
| `AI-DIRECTOR.md` | Paste into an AI. The whole grammar with examples |
| `V7.md` | How time, scale, locks, face, camera and effects behave |
| `MIGRATION.md` | Moving v6 scenes and the film to v7 |
| `BENCHMARKS.md` | Measured v6 and v7 timings |
| `STATUS.md` | Implemented, tested, untested, remaining |
| `Danger-Animation-v7.0.ipynb` | Colab, GPU with CPU fallback |

`films/wrong-floor/original` is the untouched film with its own engine. `films/wrong-floor/wrong-floor-v7.d7` is the upgraded cut.
