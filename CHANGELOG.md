## 6.0 — Cinematic Engine, Shaders, IK, Collision Avoidance & AI Micro-DSL

- **Camera v6.0 (`camera5.py`)**: 10 new cinematic modes (`spiral`, `dutch`, `pendulum`, `steadicam`, `jib`, `crash_zoom`, `reveal`, `dolly_arc`, `spline`, `match` — 28 total), 8 new Bezier timing curves (13 total), native C++ voxel DDA **Dynamic Camera Collision Avoidance (`avoid: true`)**, and auto rack-focus tracking (`focusTrack`).
- **Inverse Kinematics & Pro Action Clips (`ik6.py`, `animations.py`)**: Analytical 2-bone IK solver for arms & legs with pole vectors and actor-bone targets, terrain-aware voxel foot IK (`terrainIK`), head/torso `lookAt` constraints, and 12 new action clips (`lightning_catch`, `hero_landing`, `power_burst`, `wall_run`, `dash_strike`, `deflect`, `stagger_back`, `shockwave_brace`, `sword_draw`, `aerial_slam`, `recoil`, `relief_exhale`).
- **16 Facial Emotions & Verlet Hair/Cloth Physics (`cfx.py`)**: 10 new acting emotions (`relief`, `smirk`, `fear`, `determined`, `awe`, `pain`, `joy`, `suspicious`, `exhausted`, `berserk`), natural blinking, gaze, curved mouths, cheek blush, sweat drops; sub-stepped multi-strand Verlet hair & styled clothing (`cloak`, `scarf`, `coat`, `tattered`) with rotational centrifugal flare and body collision rejection.
- **Volumetric Lighting, Destruction Physics & 28 VFX Presets (`native/dimensions.cpp`, `native/gpu.cu`, `cfx.py`)**: Henyey-Greenstein anisotropic god-rays (`volAniso`), animated ground mist (`mistDensity`), volumetric rain streaks (`rainStreak`), multi-tier real voxel-bouncing & anti-gravity swirl fractures, and 18 new video-editing / action CFX presets (`impact_frame`, `kinetic_blur`, `anamorphic_flare`, `halftone_manga`, `energy_ripple`, `crimson_overdrive`, `prism_burn`, `prism_split`, `god_rays`, `rain_lens`, `ember_storm`, `vignette_pulse`, `freeze_echo`, `flash_cut`, `film_weave`, `cyber_scan`, `time_echo`, `letterbox_anim`).
- **2 Brand-New Built-In Shaders (`shaders6.py` + `shaders/*.glsl`)**: **CineGlow 6.0** (35mm physical film halation, anamorphic streaks, depth mist) and **CelForge 6.0** (depth+luma Sobel ink outlines, cel quantization, Arcane painterly shifts, manga cross-hatching / Spider-Verse halftones), plus 8 ACES grading LUT presets & anamorphic bokeh (`bokehAspect`).
- **CPU & CUDA Acceleration**: 2-pass **Adaptive Spatial Supersampling (`--fast`)** delivering 2.18x measured CPU speedup at 4x spatial samples, synced `native/gpu.cu`, and `Danger-Animation-v6.0.ipynb`.
- **AI Micro-DSL v6.0 (`micro6.py`) & Presets (`presets6.py`)**: 8 character presets, 12 coordinated `vfxStacks`, and `danger.micro.6` compact format reducing LLM scene tokens by ~75%+.
- **100% Backward Compatible**: All v0.2, v0.3, v1.0, v4.x, and v5.0 scenes, CLI flags, and manual `--music` workflow remain intact.

# Changelog

## 5.0

- New Aftershock HDR dimension and vertical demo, plus the original film and effects track.
- Add 18 camera rigs, shot retiming, editable Bezier curves and a standalone JSON timeline.
- Add player expressions, hair, cloth, debris physics, depth-based character masks and ten CFX cues.
- Fix player skin overrides for cast-only scenes, cached frame responses, cast path relocation and showcase downloads.
- Add local soundtrack input to the CLI and Colab notebook, with manual gain and delay.
- Add CPU analog modes when the optional NightTape pack is absent. Include v5 tests and a directing prompt.

## 4.3

**Colab GPU renderer**
- `Danger-Animation-v4.3.ipynb` and `colab_render.py` (`verify`, `preview`, `render`) compare small CPU and CUDA renders, preview a frame and render at a 1080 or 2160 pixel short edge.
- `--require-gpu` keeps CUDA ray tracing strict and accumulates shutter samples on the device. Cast triangles share CPU and CUDA intersection code (`native/cast_trace.inl`, `native/cast.hpp`).

**Cast and faces (4.1, 4.2)**
- Imported cast in `cast/` with a catalog of 95 entries: Alex2, Player Actions & Stuff, Mob Morph, Yuzki, mouth2 and VerityPACK. `python danger.py cast` lists them. See CAST.md.
- Face attachments from `faces/roblox` (`face_decals.py`) with timed expression changes.
- New scenes including `cast-show`, `villains`, `expressions` and `last-spark`.

**NightTape and library (4.0)**
- Optional NightTape display pass on the director and HDR paths, read from a local pack ZIP that stays outside Git (`night_tape.py`, `demos/night-tape.json`).
- Expanded library: 22 dimensions, 161 clips, 208 particle presets and 31 creature or prop types (`*_plus.py`, `creature_bridge.py`, `native/creatures.mjs`), plus new scenes such as `volcano`, `glitch`, `lunar`, `jungle` and `colosseum`.
- New tests: `test_cast.py`, `test_faces.py`, `test_gpu.py`.

**GPU renderer**
- `--gpu` (or `DANGER_GPU=1`) renders 1.0 HDR scenes with CUDA through `native/gpu.cu`, built on first use with `nvcc`.
- On the GPU: primary rays and shading, light volume bake, particle blending, bloom and grade. Bokeh and the Python side stay on the CPU.
- Falls back to the CPU renderer when there is no `nvcc`, no device or a device error. `--cpu` or `DANGER_GPU=0` forces the CPU.
- Frames match the CPU output (no pixel off by more than 16 levels in 72 test frames). On a free Colab T4, 48 to 71 times faster per frame at 720 × 720 and 720 × 1280.
- `bench` reports the device it ran on.

## 1.0 Dimensions

**Worlds**
- Twelve procedural dimensions: `nether`, `end`, `skylands`, `frost`, `blossom`, `deepdark`, `geode`, `neon`, `storm`, `sporewild`, `expanse`, `abyss`.
- `@dimension` decorator and a numpy `World` builder for writing your own.

**Renderer**
- New HDR path in `native/dimensions.cpp`: flood-filled coloured block light, sun bounce, sky exposure, volumetric glow and sun shafts.
- Skies with stars, nebulae, auroras, ringed planets, moons, blocky clouds and a lensed black hole.
- Water with refraction, wet streets, glossy ice and stone, underwater caustics.
- Emissive textures (`*_e.png`) are read from the pack when present.
- Film finish: bloom, anamorphic streaks, bokeh, filmic tone curve, grading, grain, heat shimmer, shockwave distortion and shot transitions.

**Animation**
- 69 clips with elbows and knees, automatic foot planting, layering, mirroring and blending.
- Eight held items, animated capes, glowing skin texels and four new characters.
- Seven procedural creatures: dragon, sky whale, crystal, jellyfish, hover car, golem and orbiting shards.
- Camera paths, orbits, follow, handheld drift, shake and roll.

**Particles**
- 86 presets in a deterministic engine with motion-blurred streaks, depth occlusion, soft edges and lighting from the world.
- Bursts and spells cast real light and can distort the frame.

**Films**
- 13 scenes, a multi-dimension reel, pixel titles, and a synthesised score with effects placed from particle events.

**Includes 0.3**
- 1.0 is built on 0.3: the faster `world.cpp`, the `fx.cpp` effects unit, `director.py` and every 0.3 command and film are part of this release.
- Scenes with a `shader` block run through the 0.3 director. Scenes with a `look` block or a 1.0 dimension run through the HDR path. Everything else, including `scene.json`, `Materials.json` and `Desk.json`, runs through `world.cpp`.
- The HDR library includes its own copy of the 0.2 grid code, `native/world02.cpp`, so `native/dimensions.cpp` builds unchanged beside the new sparse grid.
- The 0.3 particle presets moved from `particles.py` to `effects.py`. `particles.py` is the 1.0 particle engine.

**Fixed**
- FFmpeg is found through the `imageio-ffmpeg` package when it is not on PATH.
- Thread detection no longer assumes Linux.

## 0.3

* New native effects unit, `fx.cpp`: particles, lightning, trails, magic circles, portals, shields, rubble and the post-shader stack.
* New modules: `director.py`, `rigs.py`, `clips.py`, `particles.py` (now `effects.py`), `shaders.py`, `stages.py`.
* Seven films in `scenes/` and twelve short effect scenes in `scenes/effects/`.
* `world.cpp` uses a sparse brick grid and a bounding volume hierarchy. The original film renders 2.2 times faster and a 24-actor scene 10.7 times faster on the test machine.
* New commands: `list` and `bench`.
* MP4 encoding runs beside rendering.
* The native library name now includes the processor features, so a copied folder rebuilds itself on a different machine.

Scenes from 0.2 render without changes.
