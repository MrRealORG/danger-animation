# Status of 7.0

Device for every result here: Intel Xeon 2.60 GHz, 4 threads, CPU renderer. No GPU was available.

## Implemented and tested
- One typed track system: seven channel types, Bezier, Hermite, monotone auto tangents, springs, bounce, weighted and custom curves, repeat, ping-pong, offsets, multi-turn spins, quaternion rotation.
- Integrated time ramps per film, shot, actor, bone, face, camera, prop and effects, with reverse, freeze and optional duration preservation.
- Independent size for every body part, XYZ or uniform, with pivots and no double scaling. Curved limbs. Acceptance shot: soles and grip within 0.01 block at every half frame, the body in frame throughout.
- Locks for hands, feet, hips, eyes, facing and single channels, with smooth release, parent switching and cycle rejection.
- Face rig with one owner per region, checked on five skins. Laughs, expressions, visemes, blinks, gaze.
- Camera: all v6 modes, thirteen new ones, FOV and focal tracks, exact dolly zoom, hard, soft and predictive locks, target transfer, constant-speed splines, rack focus. Hard lock error stayed under 0.05 px at 1080 with an orbit, scaling, roll and shake combined.
- Ink impact frames, glitches, overlays, capped shake, contact triggers, reduced-flash and reduced-shake options.
- Compiler with line, legal range and suggestion; JSON Schema; undoable patches; presets; offline prompt matcher for a small vocabulary in English and Roman Urdu.
- Renderer: checkpoints, verified frame counts, audio gain and offset, reframe, crop and pad. Output is byte-identical across seek order and 1 or 4 threads.
- Wrong Floor: 809 frames at 30 fps, 1,618 at 60 fps, all five hit cues start on their source frame.
- 86 automated tests pass, including the 18 original v5 and v6 tests. One CUDA test is skipped. Every shipped scene loads.

## Implemented, not tested
- CUDA. `native/gpu.cu` was updated for the new material flag and silhouette flag, but it was never compiled here. The CPU speedups do not apply to it.
- The Colab notebook. Its commands are the ones tested locally, but it was not run in Colab.
- NVENC. It is used only if a test encode succeeds. Only libx264 was exercised.
- Complete renders at 2160 or portrait 4K. A short native 2160 x 2160 sample was rendered and verified.
- 120 fps and HEVC were exercised only on small test clips.

## Remaining
- Joint limits are not enforced on hand-keyed poses. Only gaze is clamped.
- Fingers are simple boxes with one curl value per hand.
- Decals, hair strands and cloth panels have a size control but no separate pivot or softness tracks.
- Tiled rendering, dynamic acceleration-structure refits and batched CUDA work were not built. Profiling pointed at ray traversal and bokeh, which were fixed instead.
- The browser preview approximates lighting, laughs and effects. It opens self-contained `.d7` scenes, not `base` projects such as the film. The headless render is the reference.
- `prompt` matches keywords. It does not understand free text.
