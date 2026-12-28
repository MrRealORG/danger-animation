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

# Danger Animation 9.1 · Blood Turbo

[Quick start, optional lighting and denoising, caching and v9 comparison](V91.md)

# Danger Animation 9.0 · Blood Studio

[Quick start, quality settings and CPU benchmarks](V9.md)

```sh
python danger9.py choreo plans/pulse.json -o pulse.d7
python danger9.py render pulse.d7 --quality studio --size 1920x1080 -o pulse.mp4
```

# Danger Animation 8.2 · Blood motion

[Choreography CLI, new easing curves and matched 1080p results](V82.md)

# Danger Animation 8.1 · renderer preview

[1080p benchmarks and CUDA instructions](PERFORMANCE81.md)

# Danger Animation 8 · CPU preview

[Start here for v8, the AI shot format and benchmark](V8.md).

# Danger Animation 7.0

Start with [START_HERE.md](START_HERE.md). Direct with [AI-DIRECTOR.md](AI-DIRECTOR.md). Behavior is in [V7.md](V7.md), upgrades in [MIGRATION.md](MIGRATION.md), verified results in [STATUS.md](STATUS.md) and [BENCHMARKS.md](BENCHMARKS.md).

Everything below documents the earlier versions, which still work.

---

# Danger Animation 5.0

[Camera and effects guide](V5.md) · [Timeline](Studio.html) · [Aftershock film](films/Aftershock/README.md) · [Directing prompt](CAMERA-VFX-PROMPT.md) · [Colab](Danger-Animation-v5.0.ipynb)

The Aftershock Station demo uses GamerGG19 and Mira, an actor-tracked camera, animated expressions, breakable blocks and a depth-masked red transformation. Contains brief flashes. Install the Linux dependencies listed in [V5.md](V5.md) and try the five-second vertical scene.

~~~bash
python danger.py render --scene scenes/aftershock.json --cpu --stream --res 360x640 --samples 1
~~~

Use --music with a local file for manual soundtrack placement. The original 31.6-second film has its own render command and bundled effects track.

## Colab GPU renderer

Open [the notebook](Danger-Animation-v5.0.ipynb) in Google Colab, select a GPU runtime, and run the cells in order. Upload the v5.0 project ZIP when prompted. Only upload a project whose code you trust. The optional NightTape ZIP goes in the same upload selection. Download your MP4 before disconnecting.

The notebook compares two small CPU and CUDA renders, then previews one full-size frame. It stops on a large mean color difference or a nearly blank GPU frame. These checks catch gross failures and do not establish pixel identity. The default render preserves aspect ratio and scene FPS with a 1080-pixel short edge, four shutter samples, two spatial samples and H.264 CRF 15 encoding. Output is silent unless you enable the music upload. Choose 2160 for UHD on a 16:9 scene.

On Linux with CUDA, install requirements.txt, FFmpeg, g++ with OpenMP and Node 22+. Run these commands from the project root.

```bash
python colab_render.py verify
python colab_render.py preview --scene scenes/expressions.json --frame 13
python colab_render.py render --scene scenes/cast-show.json --size 1080 --fps 24
```

Use `--require-gpu` on the main CLI for strict CUDA ray tracing. It keeps shutter samples in GPU memory until the final sample and reads depth once. Cast triangles share CPU and CUDA intersection code. The older `--gpu` option allows CPU fallback. Legacy scenes with a shader block use the CPU. Posing, building the mesh acceleration structure, bokeh, and encoding still use CPU time. Hardware speed varies. Older benchmarks below predate imported rigs.

## v4.2 faces and display effects

## Face attachments

Render a clean example with `python danger.py render --scene scenes/expressions.json --stream`. To switch expressions on Alex2, put this object in the actor's attachments array in place of mouth2.

```json
{"rig":"roblox","bone":"head","faces":[[0,18],[9,44],[17,72],[24,80]]}
```

Each pair selects a Part texture by frame number and even ID from 2 through 110. The 55 mouth overlays follow the head and omit the drawn eyes using texture coordinates. Original PNGs stay intact. The windows are hand fitted, so details joined to eyes can be clipped. Adjust the attachment position for other head sizes. Use `"fullFace":true` for the original expression on a blank skin, or the string `"Mogu2"` for the extra graphic. Check rights before republishing third-party assets.

## NightTape 1.0

The engine has 21 director looks and 14 sky presets. The optional NightTape pass runs after rendering on both the director and HDR paths. It uses the local pack's analog display shader, with six active modes. It does not import Minecraft's world lighting. Run `python danger.py list` to see available presets.

Without the ZIP, six independent CPU analog looks are available by mode. For the original shader follow these steps.

1. Put your original NightTape-1.0.zip in packs/. It stays outside Git and the release ZIP. The adapter checks the display shader against the supplied 1.0 version.
2. On Linux install an EGL/OpenGL 3.3 driver (Mesa works) and run `python -m pip install moderngl`.
3. Run `python danger.py render --scene demos/night-tape.json --stream`. The first second is clean and the second uses mode 2.

Set `"nightTape":2` at scene or shot level. Mode 0 turns it off. For finer control use `"nightTape":{"mode":2,"lines":48,"noise":55}`. Other integer controls include curve, pitch, snow, drift, fringe, tint, pixels and borders. The adapter reads shaders/lib/nightTape.glsl from the local ZIP. Credit to Night Tape and its [Complementary](https://www.complementary.dev/) base. See the pack's License.txt for its terms.

## v4.1 cast

Run the new cast scenes with the Python CLI after installing the dependencies below. Attach a rendered MP4 in the timeline for reference playback.

```bash
python danger.py cast
python danger.py frame --scene scenes/villains.json --frame 16 --res 1280x720
python danger.py render --scene scenes/cast-show.json --res 768x432 --samples 1 --stream
```

The four-second scene cuts from Alex, Yuzki and a small Fuxion to Verity and the Warden. [Villains](scenes/villains.json) is a standalone two-second shot with expression changes. See the [cast guide](CAST.md) and [machine-readable catalog](cast/catalog.json) for the imported characters, skins and actions.

## Browser timeline

Open Studio.html in a desktop browser. It starts with Aftershock Station. You can load a scene JSON, edit the shot timeline and export a new file for the renderer. Open Release.html for download links.

## Render locally

Install Python 3.10+, g++ with OpenMP and FFmpeg on Linux. Node 22+ runs the extended creature library. The worker is bundled in native/creatures.mjs and requires no npm install. CUDA is optional.

```bash
python -m pip install -r requirements.txt
python last_spark.py
python danger.py frame --scene scenes/last-spark.json --frame 51 --res 540x960
OMP_NUM_THREADS=4 python -m unittest -q
```

The CLI creates Last-Spark.mp4 using 24 FPS and 540 × 960 pixels. Change the scene render dimensions to scale it up. The browser uses its own rendering and audio paths and can differ from the CLI. Use the CPU option if WebGPU is unavailable.

## Changes in v4

* The current main branch and CUDA branch are integrated with both uploaded projects. The legacy renderers and films remain available.
* The expanded library contains 22 dimensions, 161 clips, 208 particle presets and 31 creature or prop types. A persistent Node worker shares the extended studio rigs with the CLI. Trails require an actor. The cache signature covers the new Python modules and bundled rigs.
## Rebuild the front ends

Run python studio/build.py from the repository root. For the separate showcase website, run npm ci, npm run check and npm run build inside site/. Its built page is site/dist/index.html. The optional legacy exporter and WebAssembly sources are separate from the timeline.

The source archive includes earlier showcase movies. Extract before uploading source to GitHub. The original reference guide below describes the 1.0 release and its older counts.

---

<div align="center">

<img src="docs/brand/banner-1.0.jpg" alt="Danger Animation 1.0" width="100%">

<br>

<img src="docs/brand/logo-128.png" alt="Danger Animation logo" width="96" height="96">

### Code-driven voxel films, rendered on the CPU.

<p>
  <img alt="Version" src="https://img.shields.io/badge/version-v5.0-e0202b?style=flat-square">
  <img alt="Python" src="https://img.shields.io/badge/python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white">
  <img alt="C++ OpenMP" src="https://img.shields.io/badge/C%2B%2B-OpenMP-00599C?style=flat-square&logo=cplusplus&logoColor=white">
  <img alt="FFmpeg" src="https://img.shields.io/badge/FFmpeg-libx264-007808?style=flat-square&logo=ffmpeg&logoColor=white">
  <img alt="Platform" src="https://img.shields.io/badge/platform-Linux-1b1a20?style=flat-square&logo=linux&logoColor=white">
</p>

</div>

---

# Danger Animation 1.0

A standalone CPU renderer for voxel films. Edit JSON, run one command, get a PNG or an MP4. No game, no GPU, no Blender.

Version 1.0 adds twelve dimensions, 69 animation clips, 86 particle presets, creatures, a film finish and a score. It is built on 0.3, so the faster voxel tracer, the native effects unit, jointed rigs, gear, voxel sets, skies, the post-shader stack and all seven 0.3 films are here too. Every 0.2 scene still renders.

**[Watch Rift Run, the 35 second reel](docs/media/Rift-Run.mp4)**

| | |
|---|---|
| ![Stormwrack](docs/media/storm.jpg) | ![The End](docs/media/wyrm.jpg) |
| ![Frostfall](docs/media/frost.jpg) | ![Neon Sprawl](docs/media/neon.jpg) |
| ![Blossom Shrine](docs/media/blossom.jpg) | ![Crystal Hollow](docs/media/geode.jpg) |

Ten more frames are in [docs/media](docs/media).

## Quick start

You need Linux, Python 3.10 or later and g++ with OpenMP. FFmpeg comes with the requirements if you do not have it. The first render compiles the native code for your processor, which takes a few seconds.

```bash
python -m pip install -r requirements.txt
python danger.py list                                                    # every preset, clip, creature, look and dimension
python danger.py preview --scene scenes/storm.json                      # quick 640x360 MP4
python danger.py frame   --scene scenes/frost.json --frame 22 --preset fullhd --samples 4 --spatial 4
python danger.py render  --scene scenes/neon.json --preset hd --stream   # full film
python danger.py render  --scene scenes/Inferno.json --preset hd --stream
python danger.py frame   --scene scenes/Rift.json --frame 150 --preset 4k
python danger.py reel    --preset hd                                     # all dimensions, with sound
python danger.py bench   --scene scenes/Inferno.json --preset hd         # speed on your machine
python danger.py render  --gpu --scene scenes/storm.json --preset hd --stream   # 1.0 scenes on an NVIDIA GPU
```

Every command prints JSON lines. Use the last `file` or `movie` field. `preview` renders at 640 × 360. `render --stream` encodes the MP4 while it renders. Presets are `draft`, `hd`, `fullhd` and `4k`. Output runs at 24, 30, 60 or 120 FPS.

## Which renderer a scene uses

| Scene has | Renderer | Examples |
| --- | --- | --- |
| a `shader` block | 0.3 director: `director.py`, `world.cpp` and `fx.cpp` | `scenes/Inferno.json`, `scenes/effects/*.json` |
| a `look` block or a 1.0 `dimension` | 1.0 HDR path: `hdr.py` and `native/dimensions.cpp` | `scenes/storm.json`, `scenes/neon.json` |
| neither | the original renderer in `world.cpp` | `scene.json`, `Materials.json`, `Desk.json` |

The two newer paths use different keys for effects. 0.3 scenes list them under `particles` (presets in `effects.py`). 1.0 scenes list them under `emitters` (presets in `particles.py`).

## Dimensions

| Name | Title | What is there |
|---|---|---|
| `nether` | Nether Rift | Lava seas, lavafalls, a fortress causeway, crimson and warped forests, a lit gate |
| `end` | The End | Obsidian spires, chorus groves, a purpur city, a black hole with an accretion disc |
| `skylands` | Skylands | Floating golden groves, waterfalls into a cloud sea, a marble temple |
| `frost` | Frostfall | A frozen lake that mirrors the aurora, ice spires, a warm cabin |
| `blossom` | Blossom Shrine | Cherry canopies at sunset, a vermilion gate, a pagoda, a snow peak |
| `deepdark` | Deep Dark | A sculk city, soul lanterns, a humming gate |
| `geode` | Crystal Hollow | Towering lit crystals, still water, shafts of daylight |
| `neon` | Neon Sprawl | A rain-soaked megacity, blade signs, flying traffic |
| `storm` | Stormwrack | Black ocean, a sweeping lighthouse, a wreck, lightning |
| `sporewild` | Glowshroom Vale | Giant luminous fungi, pools, fireflies |
| `expanse` | Red Expanse | Banded mesas, a stone arch, dust devils, a ringed planet |
| `abyss` | The Abyss | Sunken prismarine halls, coral, kelp, caustics, fish |

Set `"world": {"dimension": "frost", "seed": 7}`. Every dimension keeps a clear stage around the origin with its floor at y = 0, so an actor at y = 1 works in all of them. The original `valley`, `flat`, `void` and `cavern` also work here: add `"look": {}` to render them in HDR.

## Write a 1.0 film

This is a complete scene. Save it next to the others in `scenes/`.

```json
{
  "format": "danger.scene.1",
  "fps": 24,
  "world": {"dimension": "nether", "seed": 7},
  "actors": [{
    "name": "Fuxion", "skin": "../assets/fuxion.png", "arms": "slim",
    "position": [[0, 0, 1, -4], [40, 0, 1, 0]],
    "clips": [{"clip": "run", "at": 0, "length": 36}, {"clip": "sword_combo", "at": 38, "hold": true}],
    "hold": {"right": "rift_blade"}, "cape": true,
    "glow": {"match": [255, 0, 0], "tolerance": 60, "strength": 0.45}
  }],
  "emitters": [
    {"preset": "blade_trail", "actor": "Fuxion", "bone": "tip"},
    {"preset": "explosion", "frame": 84, "at": [0, 1.1, 1.8]}
  ],
  "creatures": [{"kind": "golem", "at": [7, 1, -7], "yaw": -40}],
  "shots": [
    {"id": "a", "range": [0, 38], "from": [3, 1.6, 5, 0, 2, -2, 52], "to": [2, 1.6, 5, 0, 2, 0, 50], "handheld": 0.06},
    {"id": "b", "range": [38, 108], "orbit": {"center": [0, 2, 0], "radius": 5, "height": -0.4, "angle": [35, -20], "fov": 52},
     "shake": [{"frame": 84, "strength": 0.4}], "out": ["flash", 7]}
  ]
}
```

**Actors.** `clips` layer in order. Each takes `at`, `length`, `speed`, `blend`, `weight`, `mirror` and `hold`. `bones` tracks add on top: `head`, `torso`, `armR`, `foreR`, `legL`, `shinL` and so on. Feet are planted for you. Set `"plant": false` for floating actors. `wrist` angles a held item: 74 points it ahead, 180 continues the arm.

**Emitters.** `at` places one in the world. `actor` with `bone` attaches it (`tip`, `hands`, `feet`, `head`, `torso`, `handR`). `frame` and `until` time it, `scale` resizes the whole effect. Any preset field can be overridden: `count`, `colors`, `power`, `size`, `life`, `speed`, `gravity`, `light`. Dimensions bring their own ambience. Use `"ambience": []` to silence it or list presets to replace it.

**Shots.** Use `from` and `to`, a `path` of camera keys (Catmull-Rom), or an `orbit`. Camera keys are `[x, y, z, targetX, targetY, targetZ, fov]`, with roll as an optional eighth value on paths. Extras: `ease`, `follow`, `handheld`, `shake`, `roll`, `blur` with `focus`, and `in` / `out` transitions (`fade`, `flash`, `rift`, `glitch`, `zoom`).

**Look.** Override any sky, fog, light or grade value: `{"look": {"exposure": 1.2, "fog": [0.1, 0.02, 0.01], "aurora": 2}}`. A list of `[frame, value]` rows animates it, including `sunDir` for time lapses. See `FIELDS` and `POST` in `hdr.py`.

**Titles.** `{"titles": [{"text": "HELLO", "at": [0.5, 0.8], "size": 0.08, "frame": 6, "until": 60}]}`

List the 1.0 libraries as JSON lines:

```bash
python danger.py dimensions
python danger.py clips
python danger.py particles
python danger.py creatures
```

## Reels and sound

A reel cuts scenes together and scores them. `reels/rift-run.json` is the example.

```json
{"format": "danger.reel.1", "score": {"bpm": 120, "intro": 4, "outro": 2},
 "clips": [{"scene": "../scenes/storm.json", "range": [28, 124], "in": ["flash", 6]}]}
```

The music is synthesised with numpy. Effects follow the particles: an `explosion` emitter is also an explosion on the audio track. At 120 BPM a beat is 12 frames, so ranges in multiples of 48 land cuts on the bar.

## 0.3 films

| Film | What it shows |
| --- | --- |
| [Inferno](docs/media/Inferno.mp4) | Sword combo against a magma golem. Slam impact, rubble, blade trails, speed lines |
| [Frostbite](docs/media/Frostbite.mp4) | Dragon breath on an ice shield under an aurora |
| [Neon-Rain](docs/media/Neon-Rain.mp4) | Wet rooftop reflections, drones, glitch, impact frames, lightning |
| [Rift](docs/media/Rift.mp4) | Magic circles, a portal, eight lightning beams, wings |
| [Sakura](docs/media/Sakura.mp4) | Petals, dancing, koi and a wolf |
| [Synthwave](docs/media/Synthwave.mp4) | Neon grid run with a tracking camera |
| [Icebreak-Remaster](docs/media/Icebreak-Remaster.mp4) | The 0.2 film with the new lighting, rubble and particles |
| [Icebreak-HD](docs/media/Icebreak-HD.mp4) | The original 0.2 film, unchanged |

The 1.0 dimension scenes and these films all live in [scenes/](scenes). [scenes/effects/](scenes/effects) holds twelve two-second scenes that each show one effect. They are the quickest starting point.

## Write a 0.3 scene

A scene uses the new path when it has a `shader` block. Everything else is optional.

```json
{
 "format": "danger.scene.1", "fps": 24, "pack": "../packs/Fidelity-104.zip",
 "world": {"seed": 416, "dimension": "void", "stage": "inferno"},
 "shader": {"look": "inferno", "sky": "nether", "aberration": [[0, 0.3], [40, 2.2], [48, 0.3]]},
 "render": {"width": 1280, "height": 720, "samples": 2, "shutter": 180, "spatial": 1},
 "shots": [{"range": [0, 72], "orbit": {"center": [0, 2.2, 0], "radius": [6, 4], "height": 0.4, "angle": [-30, 20], "fov": 46},
            "aperture": 1.4, "focus": {"actor": 0, "bone": "chest"}}],
 "actors": [{"name": "Fuxion", "skin": "../assets/fuxion.png", "arms": "slim", "rig": "pro",
             "position": [[0, 0, 1, 0]], "gear": ["frost-blade", "cape"],
             "clips": [{"clip": "ready", "at": 0}, {"clip": "slam", "at": 20, "blend": 4}]}],
 "impacts": [{"frame": 35, "at": [0, 1, 1.6], "kind": "fire", "power": 1.2}],
 "particles": [{"preset": "embers", "at": [0, 0.6, 0]},
               {"preset": "soul-fire", "attach": {"actor": 0, "gear": "frost-blade"}, "scale": 0.3}],
 "trails": [{"actor": 0, "gear": "frost-blade", "color": [0.3, 1.1, 1.9], "style": "fire"}]
}
```

### Actors

Set `"rig":"pro"` for elbows, knees, a bending torso and automatic foot planting. `clips` crossfade in order. Add `"layer":"upper"`, `"arms"`, `"head"`, `"legs"`, `"left"` or `"right"` to play a clip on part of the body. The 0.2 tracks `bodyYaw`, `headYaw`, `headPitch`, `bones`, `eyes` and `decals` still work and add to the clip. Actors without `rig` use the 0.2 skeleton.

### Creatures

`{"rig":"dragon","skin":"red","position":[...],"yaw":[...],"anim":"fly","roar":[[0,0],[20,1]]}`. `anim` can be a list of `[frame, name]` pairs. Golems have `walk`, `slam`, `roar`, `stagger` and `collapse`. Wolves have `walk`, `run`, `sit` and `howl`.

### Effects

| Key | Purpose |
| --- | --- |
| `particles` | Presets or custom emitters. Use `at`, a `position` track, `attach` to a bone, gear or creature, or `"at":"camera"` for weather |
| `impacts` | One line for burst, rubble, shock ring, ground cracks, screen wave and camera shake |
| `debris` | Block-textured rubble that bounces off the world |
| `trails` | Ribbons behind gear or bones, `solid`, `fire` or `digital` |
| `beams` | Lightning with branches, or `"style":"laser"` |
| `sigils` | Magic circles, portals, shock rings, cracks, holograms and hex shields |
| `lamps` | Film lights at a point or attached to an actor |

Sparks, rain splashes and rubble test the voxel grid, so they bounce off real blocks. Every effect depends only on scene time. Frames can be rendered in any order and resumed.

### Camera

Shots accept `from`/`to`, an `orbit`, or a `path` of `[frame,x,y,z,tx,ty,tz,fov]` keys. Add `follow`, `handheld`, `shake`, `roll`, `ease`, `aperture` and `focus`.

### Shader settings

Start from a `look` and a `sky`, then override any value. Any number can be a key track, and a shot can carry its own `shader` block. Useful ones are `exposure`, `bloom`, `streak`, `rays`, `aberration`, `heat`, `glitch`, `pixelate`, `outline`, `halftone`, `speedlines`, `flash`, `impact`, `letterbox`, `grain`, `wet`, `aurora`, `low` (ground fog) and `storm`. The full lists are at the top of [shaders.py](shaders.py).

## What is in the box

The 0.3 libraries, listed by `python danger.py list`:

| | Count | Names |
| --- | --- | --- |
| Effect presets | 68 | fire in six colours, explosions, slams, auras, weather, magic, portal, tornado, confetti |
| Animation clips | 63 | run, sprint, slash, spin-slash, slam, backflip, roundhouse, cast, levitate, groove, floss |
| Easings | 30 | sine to quint, expo, circ, back, elastic, bounce |
| Gear | 25 | swords, scythe, staff, hammer, four kinds of wings, cape, halo, visor, jetpack |
| Creatures | 9 | dragon, golem, spider, wolf, wisp, slime, drone, bat, koi |
| Looks | 21 | cinema, inferno, frostbite, neon, void, noir, vhs, crt, comic, toon, retro |
| Skies | 14 | day, sunset, night, aurora, nether, end, synthwave, storm, blood-moon, space |
| Stages | 9 | inferno, frost, neon, rift, sakura, crystal, synth, islands, studio |

The 1.0 libraries add 12 dimensions, 69 clips, 86 particle presets and 7 creatures. See [Dimensions](#dimensions) and `python danger.py clips`, `particles` and `creatures`.

## Add your own

A new dimension is one function. It gets a `World` with noise, boxes, blobs, lines, trees and plants:

```python
from dimensions import dimension, smooth

@dimension('dunes', 'Glass Dunes', 'Sand and lit crystal.', 'air sand crystal_azure',
           dict(zenith=[.1, .2, .5], horizon=[.9, .6, .4], fog=[.8, .5, .35], sunDir=[-.5, .4, .2], sunColor=[4, 2.6, 1.6], skylight=[.3, .3, .4]),
           [5, 2.4, 13, -1, 4, -9, 58], ['dust'])
def dunes(w):
    w.ground((w.fbm(.04) * 16 - 5) * smooth(7, 26, w.r), 'sand', 'sand', 'sand')
    for x, y, z in w.spots('sand', 30, gap=9, near=12):
        w.line((x, y, z), (x + 1, y + 7, z), 1.4, .2, 'crystal_azure')
```

Put it in `dimensions.py`. Materials live in `blocks.py`, clips in `animations.py`, presets in `particles.py`. For 0.3 scenes, effect presets live in `effects.py`, clips in `clips.py`, rigs and gear in `rigs.py`, looks and skies in `shaders.py` and voxel sets in `stages.py`. `python skins.py` repaints the bundled cast.

## Speed

Measured on the same 2-thread machine at 1280 × 720, one sample.

| Scene | 0.2 | 0.3 | |
| --- | --- | --- | --- |
| Icebreak, six frames, average | 354 ms | 164 ms | 2.2× |
| 24 actors on screen | 2147 ms | 201 ms | 10.7× |

Rays skip empty air through a grid of 4 × 4 × 4 bricks. Actors, props and creatures sit in a bounding volume hierarchy, so crowds gain the most. Bloom, defocus and grading moved from Pillow to C++. The 0.2 scenes match the old output to within 0.4 of 255 levels on average.

The 0.2 and 0.3 scenes use this tracer. Run `python danger.py bench --scene scenes/Inferno.json --preset hd` for your own numbers.

## GPU rendering (CUDA)

Scenes on the 1.0 HDR path (a `dimension` or a `look` block) can trace on an NVIDIA GPU. Add `--gpu`, or set `DANGER_GPU=1`:

```bash
python danger.py render --gpu --scene scenes/storm.json --preset hd --stream
python danger.py frame  --gpu --scene scenes/frost.json --frame 22 --preset fullhd
python danger.py bench  --gpu --scene scenes/storm.json --preset hd        # prints "device"
```

The first GPU run compiles `native/gpu.cu` with `nvcc` (about 15 seconds) and caches it as `dimensions-gpu-<hash>.so`. With no `nvcc`, no CUDA device or a device error, the same command renders on the CPU and says so on stderr. `--cpu` or `DANGER_GPU=0` forces the CPU.

What runs where:

| Stage | GPU path |
| --- | --- |
| Primary rays, water, reflections, sun and lamp shadows, sky, fog (`render_hdr`) | GPU |
| Light volume bake (`bake`) | GPU, result copied back for particle lighting |
| Particles (`splat`) | sprite setup on the CPU, blending on the GPU in 16 × 16 tiles |
| Bloom, streaks, lens warps and grade (`finish`) | GPU |
| Bokeh (`bokeh`), world building, animation, Python side | CPU |

`DANGER_GPU_BAKE=0` keeps the bake on the CPU and `DANGER_GPU_POST=0` keeps particles and the grade on the CPU, for debugging. The GPU code is a line by line port of `native/dimensions.cpp`, so frames match the CPU: across 72 test frames on this engine (nether, skylands, storm and a custom bedroom scene at 720 × 720 and 720 × 1280), plus 104 more before the 0.3 merge, no pixel differed by more than 16 of 255 levels and the worst frame was 60.9 dB PSNR. The 0.3 director (`shader` scenes) and the original `world.cpp` renderer still run on the CPU only.

Median time per frame on a free Colab T4 with its 2-vCPU host, 2 samples, 9 frames per run after the first:

| Scene | 720 × 720 CPU | 720 × 720 GPU | 720 × 1280 CPU | 720 × 1280 GPU |
| --- | --- | --- | --- | --- |
| nether | 2.39 s | 0.050 s | 4.76 s | 0.075 s |
| skylands | 1.84 s | 0.039 s | 3.28 s | 0.050 s |
| storm (rain) | 3.40 s | 0.049 s | 5.26 s | 0.092 s |
| bedroom (custom dimension) | 1.12 s | 0.019 s | 2.06 s | 0.029 s |

That is 48 to 71 times faster per frame. `python danger.py bench --scene scenes/storm.json --preset hd` on the same machine: 3278 ms per frame on the CPU, 58 ms with `--gpu`. The first frame of a shot, which bakes the light volume, drops from 2.5 to 9.6 s to 0.2 to 0.5 s. PNG writing and world building are not included; `--stream` keeps PNG writing out of the loop.

On Colab, pick Runtime > Change runtime type > T4 GPU, then:

```python
!nvidia-smi -L && nvcc --version | tail -1
!git clone https://github.com/MrRealORG/danger-animation /content/danger-animation   # private: use a token or upload the folder
%cd /content/danger-animation
!pip -q install -r requirements.txt
!python danger.py render --gpu --scene scenes/storm.json --preset hd --stream
```

A side module that registers its own dimensions works the same way, for example `DANGER_ROOT=/content/danger-animation python myfilm.py render --gpu --scene room.json --res 720x1280 --stream`.

## How it works

`hdr.py` drives a second native library, `native/dimensions.cpp`. It includes `native/world02.cpp`, the 0.2 voxel grid, unchanged, while 0.2 and 0.3 scenes use the faster sparse grid in `world.cpp`. Block light is solved once per world as a diffusion volume and rebaked after timed edits. Particles are pure functions of seed, index and time, so any frame can be rendered alone and seeking backwards is exact.

Limits worth knowing:

- The HDR path uses one bounce of sun plus diffused block light. The 0.3 director uses direct light, sky light and one reflection bounce. Neither is path traced.
- The world is 224 × 224 × 72 blocks.
- Actors are lit by the light volume but do not add to it. Give an emitter a `light` when an effect should light the room.
- Non-cube block shapes render only in the HDR path. `world.cpp` (0.2 and 0.3 scenes) draws full cubes.
- It is tested on Linux. macOS and Windows need a g++ with OpenMP and have not been tested. The native build compiles for the processor it runs on, and compiles again by itself when the folder moves to a different one.

On the 2-core machine used for this release, a 1280 × 720 frame at 3 samples takes about 2 to 2.5 seconds.

## Building and importing

`build.py`, `schematic.py`, `blockbench.py` and `catalog.py` work as before.

```bash
python build.py place --at -2 1 3 --block snow_bricks --frame 75 --out built.json
python schematic.py Pine-Stop.schem --origin -18 0 -14 --out station.json
python blockbench.py model.bbmodel --out assets/new-prop
python danger.py check --pack my-pack.zip --strict
python -m unittest -q
```

The [Cinematic build](cinematic/README.md) still renders 0.2 scenes through Blender Cycles. It does not read the 0.3 or 1.0 keys.

### Original engine

The v0.2 guide is in **[docs/CLASSIC.md](docs/CLASSIC.md)**: texture packs, block editing, `.schem` and `.litematic` import, Blockbench props, notebooks and the optional Blender Cycles build. All of those commands still work. Timed `operations` and imported maps also work inside the new dimensions.

## Notebooks

[notebooks/Danger-Render-03.ipynb](notebooks/Danger-Render-03.ipynb) renders a 0.3 film in Colab or on Linux. [notebooks/Danger-Render.ipynb](notebooks/Danger-Render.ipynb) and [notebooks/Frame-check.ipynb](notebooks/Frame-check.ipynb) are the 0.2 notebooks described in [docs/CLASSIC.md](docs/CLASSIC.md).

## Files

```
danger.py        command line          hdr.py          1.0 HDR frame loop
director.py      0.3 frame loop        dimensions.py   1.0 worlds
rigs.py          0.3 actors, creatures blocks.py       1.0 materials
clips.py         0.3 animation library animations.py   1.0 clips and held items
effects.py       0.3 effect presets    creatures.py    1.0 creatures
shaders.py       0.3 looks and skies   particles.py    1.0 particle engine
stages.py        0.3 voxel sets        reel.py         reels
world.cpp        voxel tracer          soundtrack.py   score
fx.cpp           0.3 effects, post     titles.py       pixel titles
materials.py     texture packs         skins.py        bundled cast
performance.py   0.2 props, faces      native/         1.0 HDR library
scenes/          films and examples    reels/          reel files
```

## Tests

```bash
python -m unittest -q
```

`test_engine.py` and `test_assets.py` cover the original renderer and packs, `test_effects.py` the 0.3 grid, rigs, clips, effects, shaders and films, and `test_dimensions.py` every 1.0 world, clip, preset, creature and scene, exact seeking, relighting after edits, and that original scenes keep the original renderer.

## Credits

Block art is [Pixel Perfection Fidelity](https://modrinth.com/resourcepack/pixel-perfection-fidelity/version/PKfbrv5x) by SourAlien, based on XSSheep's Pixel Perfection, under CC BY-SA 4.0. The Fuxion skin and other supplied art remain with their creators. The creatures, gear, particle sprites, stages, characters, titles and score are generated by code in this repository. See [ATTRIBUTION.md](ATTRIBUTION.md).

<div align="center">
<br>
<img src="docs/brand/logo-mark.svg" alt="" width="40">
<br>
<sub>Danger Animation · Team RealHackers</sub>
</div>
