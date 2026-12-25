# Aftershock

A 31.6-second voxel short with 29 shots, rendered with Danger Animation 5.0. GamerGG19 and Mira meet in a rain-soaked training yard. Two sentries interrupt the encounter. A burst of red light transforms the survivor.

## Render

Run from the Danger Animation 5.0 repository root. The original film uses the CPU director and a temporary native extension. For an editable HDR example, see ../../scenes/aftershock.json. Pass --skin to override the lead texture. To mix a local song with the included effects use --music my-track.mp3 --music-delay 0.13 --music-gain -7.1. Adjust the delay manually for your recording. No song is included.

On Linux, install Python 3.10 or newer, g++ with OpenMP, the patch utility, FFmpeg with libx264 and the engine’s Python dependencies. From the checkout root, run the following commands. Choose a new output path for each render.

```bash
python -m pip install -r requirements.txt
python films/Aftershock/render.py --size 360 --frame 821 --output portrait.png
python films/Aftershock/render.py --size 360 --start 645 --end 720 --output test.mp4
python films/Aftershock/render.py --output Aftershock.mp4
```

The full film has 948 frames at 30 fps and a square 864 × 864 frame. The renderer accepts even sizes and zero-based frame numbers. The end frame is exclusive. Add `--silent` to render without audio. The build uses a temporary directory and compiles once per invocation. It leaves the engine source and its compiled libraries untouched.

## Timing for an editor

Set the timeline to 30 fps and start the film and effects track at zero. The MP4 already has the effects mix, so mute that stream before adding the separate Opus track. The film has no music.

| Seconds | Frame | Event |
| --- | --- | --- |
| 0.00 | 0 | Loose earth and the climb |
| 6.77 | 203 | Mira’s reaction |
| 10.00 | 300 | Reaching hands |
| 11.70 | 351 | Rifle crack |
| 11.77 | 353 | Silhouette cut |
| 13.03 | 391 | Sentries revealed |
| 17.83 | 535 | Return to the courtyard |
| 21.50 | 645 | Eyes open |
| 22.17 | 665 | Power-up cut |
| 22.20 | 666 | Main impact and suggested musical drop |
| 23.53 | 706 | Wide shot down the lane |
| 29.87 | 896 | Second energy pulse |
| 31.43 | 943 | Final impact |

## Editing the scene

- `render.py` builds the courtyard, character rigs, facial animation, shot list, particles and lighting. The keys in `K` use seconds. Each `shot` specifies an end time and camera coordinates in the order XYZ, target XYZ, vertical field of view.
- `film.patch` applies only to temporary copies of world.cpp and fx.cpp. It adds a silhouette mask, rising energy around the actor, directional rim light, local depth-based contact shadows, a monochrome cut and the final warm-color flash. These changes depend on the positions and times of this film. If you change the staging or edit points, update the mask bounds and effect times too.
- `assets/skins/danger/GamerGG19.png` is the [original hero skin supplied for the project](https://www.minecraftskins.com/uploads/skins/2026/07/11/gamergg19-24187639.png?v982). `assets/skins/danger/Mira.png` is an original 64 × 64 atlas for this production. The face details and moving hair are additional rig geometry.
- `Aftershock-FX.opus` is the 48 kHz stereo mix of the generated rain and action effects. It contains no audio from the reference Short.

The map is a reconstruction from visible reference angles. Its off-camera architecture and the characters’ performances are original. The setup includes brief bright flashes.
