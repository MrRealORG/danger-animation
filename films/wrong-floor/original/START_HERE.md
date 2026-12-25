# Wrong Floor • GamerGG19

**For the AI doing the render**

> Render this complete Danger Animation 5.0 project in a Linux environment with shell access. Use the included camera edit, characters, effects and sound. Run the checks and the master export below. Let the process finish, confirm the output has 809 frames and AAC audio, then give me the actual finished MP4 as a downloadable file. Keep the square framing and original timing. Use the included project directly. If your session times out, keep the output folder and resume with the same command.

## Run

Unzip the whole archive into a writable directory. Open a terminal in the folder containing this file. Use Linux x86-64, Python 3.10–3.12, g++ with OpenMP, and FFmpeg with libx264. For Windows, use Ubuntu in WSL2. Python's imageio-ffmpeg package supplies a fallback encoder when system FFmpeg is absent. FFprobe enables the final automatic checks. A CUDA toolkit with nvcc and an NVIDIA GPU can accelerate the ray tracing. The renderer also runs on CPU.

For a fresh Ubuntu system, install the system tools if needed.

```sh
sudo apt-get update
sudo apt-get install -y python3 python3-venv g++ ffmpeg
```

Prepare the Python environment once.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python render.py --check
```

**Render the high-quality master with one command.**

```sh
python render.py
```

Return **output/Wrong-Floor-GamerGG19-1440.mp4**. The final file is H.264 CRF 14 at 1440 × 1440, 30 fps, with the supplied stereo AAC recording. Each frame combines three temporal passes with two spatial samples per pass. The first frame is black. The picture runs for 26.967 seconds.

On a powerful machine, use `python render.py --quality ultra` for a 2160 × 2160 master with five temporal passes and two spatial samples each. The output filename ends in `-2160.mp4`. Run only the requested export. A complete CPU render may take hours. Set `OMP_NUM_THREADS` to limit worker count. Use `--cpu` to bypass CUDA. The CPU path was tested during preparation. CUDA was unavailable for testing.

## Resume and verify

- Run the same command again from this directory to resume. Keep `output/parts-*`. Each complete one-second section is saved atomically. The last section has 29 frames. An interrupted section will restart. Allow several GB of free working space.
- `python render.py --still 270` saves a single test frame. `--quality draft` is a separate 720-square preview option.
- If the host cannot run shell commands, transfer this archive to a machine with a Python runtime. All project media are local. No GitHub login, external texture downloads, game installation, Blender or video-generation model is required.
- Keep all 809 frames, numbered 0 through 808. Audio is copied from sound.m4a starting at zero. Do not time-stretch, add effects to the audio or replace it. The encoder trims the small AAC tail at picture end.

```sh
ffprobe -v error -show_entries stream=codec_name,width,height,avg_frame_rate,nb_frames,duration,channels -of json output/Wrong-Floor-GamerGG19-1440.mp4
```

Expect one H.264 stream at 30/1 and one stereo AAC stream. Check the opening, the red TV sequence at 8 seconds, the group reveal at 13 seconds and the final shot at 26 seconds. The TV sequence includes rapid red flashes.

## Edit the production

This is an editable 3D reconstruction of the uploaded reference with GamerGG19 in the lead. The character poses, set, lighting and screen graphics were rebuilt. The reference movie and rendered frames are excluded.

- `scenes/ghost.json` holds the active scene, actor keys, cameras, shot ranges, room and lighting tracks. Edit it directly, or edit `choreography.py` and run `python choreography.py` to regenerate the JSON. Regeneration overwrites direct edits.
- `ghostfilm.py` builds the furniture, props, face controls, Verity deformation, lights, depth rim, impact smears and decals. The POV, TV and stair angles use separate set layouts.
- `assets/skins/danger` contains the five character textures and source records. `cast/VerityPACK` contains Verity. `packs` contains the block art.
- `render.py` is the export entry point. The film uses a bundled Danger 5.0 build with film-specific changes. Preserve the local engine and native files.
- See `ATTRIBUTION.md` for media provenance. The archive is designed for a private rendering handoff.

| Frames | Action |
| --- | --- |
| 0–42 | Push toward GamerGG19 on the sofa |
| 43–117 | Orbit and raise the soda can |
| 118–153 | TV blackout, signal tears and red pulses |
| 154–177 | Lower the can |
| 178–246 | Side tracking shot as Verity emerges |
| 247–287 | Hands plant on the console, head rises |
| 288–321 | Empty-sofa flashes and reaction |
| 322–360 | Foreground escape |
| 361–384 | Verity climbs into view |
| 385–465 | Reveal MaizG, AaizG, BaizG and Lexion |
| 466–546 | BaizG's cyan eye |
| 547–561 | Pan right |
| 562–633 | Lexion looks back |
| 634–652 | Pan left |
| 653–723 | AaizG opens his eyes |
| 724–808 | MaizG crown and final pullback |
