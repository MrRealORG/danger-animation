<div align="center">

<img src="docs/brand/banner-03.jpg" alt="Danger Animation" width="100%">

<br>

<img src="docs/brand/logo-128.png" alt="Danger Animation logo" width="96" height="96">

### Code-driven voxel films, rendered on the CPU.

<p>
  <img alt="Version" src="https://img.shields.io/badge/version-v0.3-e0202b?style=flat-square">
  <img alt="Python" src="https://img.shields.io/badge/python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white">
  <img alt="C++ OpenMP" src="https://img.shields.io/badge/C%2B%2B-OpenMP-00599C?style=flat-square&logo=cplusplus&logoColor=white">
  <img alt="FFmpeg" src="https://img.shields.io/badge/FFmpeg-libx264-007808?style=flat-square&logo=ffmpeg&logoColor=white">
  <img alt="Platform" src="https://img.shields.io/badge/platform-Linux-1b1a20?style=flat-square&logo=linux&logoColor=white">
</p>

</div>

---

# Danger Animation 0.3

Standalone Linux CPU renderer. Edit JSON, run a command, get a PNG or MP4.

Version 0.3 keeps every 0.2 scene working and adds a particle engine, jointed rigs, an animation library, creatures, gear, voxel sets, skies and a full post-shader stack.

## Films in this release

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

Every film is a scene file in [scenes/](scenes). [scenes/effects/](scenes/effects) holds twelve two-second scenes that each show one effect. They are the quickest starting point.

## Quick start

You need Linux, Python 3.10 or later, g++ with OpenMP, and FFmpeg with libx264. The first render compiles the native code for your processor.

```bash
python -m pip install -r requirements.txt
python danger.py list
python danger.py preview --scene scenes/Inferno.json
python danger.py render --scene scenes/Inferno.json --preset hd --stream
python danger.py frame --scene scenes/Rift.json --frame 150 --preset 4k
```

`list` prints every preset name. `preview` renders at 640 × 360. `render --stream` writes an MP4. Presets are `draft`, `hd`, `fullhd` and `4k`. Output runs at 24, 30, 60 or 120 FPS.

## What is in the box

| | Count | Names |
| --- | --- | --- |
| Particle presets | 68 | fire in six colours, explosions, slams, auras, weather, magic, portal, tornado, confetti |
| Animation clips | 63 | run, sprint, slash, spin-slash, slam, backflip, roundhouse, cast, levitate, groove, floss |
| Easings | 30 | sine to quint, expo, circ, back, elastic, bounce |
| Gear | 25 | swords, scythe, staff, hammer, four kinds of wings, cape, halo, visor, jetpack |
| Creatures | 9 | dragon, golem, spider, wolf, wisp, slime, drone, bat, koi |
| Looks | 21 | cinema, inferno, frostbite, neon, void, noir, vhs, crt, comic, toon, retro |
| Skies | 14 | day, sunset, night, aurora, nether, end, synthwave, storm, blood-moon, space |
| Stages | 9 | inferno, frost, neon, rift, sakura, crystal, synth, islands, studio |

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

## Speed

Measured on the same 2-thread machine at 1280 × 720, one sample.

| Scene | 0.2 | 0.3 | |
| --- | --- | --- | --- |
| Icebreak, six frames, average | 354 ms | 164 ms | 2.2× |
| 24 actors on screen | 2147 ms | 201 ms | 10.7× |

Rays skip empty air through a grid of 4 × 4 × 4 bricks. Actors, props and creatures sit in a bounding volume hierarchy, so crowds gain the most. Bloom, defocus and grading moved from Pillow to C++. The 0.2 scenes match the old output to within 0.4 of 255 levels on average.

Run `python danger.py bench --scene scenes/Inferno.json --preset hd` for your own numbers.

## Building and importing

`build.py`, `schematic.py`, `blockbench.py` and `catalog.py` work as before.

```bash
python build.py place --at -2 1 3 --block snow_bricks --frame 75 --out built.json
python schematic.py Pine-Stop.schem --origin -18 0 -14 --out station.json
python blockbench.py model.bbmodel --out assets/new-prop
python danger.py check --pack my-pack.zip --strict
python -m unittest -q
```

The [Cinematic build](cinematic/README.md) still renders 0.2 scenes through Blender Cycles. It does not read the 0.3 keys.

## Notebook

[notebooks/Danger-Render-03.ipynb](notebooks/Danger-Render-03.ipynb) renders a film from the release ZIP in Colab or on Linux. It has not been run on hosted Colab yet.

## Limits

* Direct light, sky light and one reflection bounce. There is no path-traced global illumination.
* Set size is 224 × 72 × 224 blocks. Non-cube block shapes are not supported.
* The native build targets Linux. It compiles for the processor it runs on, and compiles again by itself when the folder moves to a different one.

## Files

```
danger.py        command line        particles.py   particle presets
director.py      0.3 frame loop      shaders.py     looks and skies
rigs.py          actors, creatures   stages.py      voxel sets
clips.py         animation library   world.cpp      voxel tracer
materials.py     texture packs       fx.cpp         particles, beams, post shaders
performance.py   0.2 props, faces    scenes/        films and effect examples
```

## Credits

Block art is [Pixel Perfection Fidelity](https://modrinth.com/resourcepack/pixel-perfection-fidelity/version/PKfbrv5x) by SourAlien, based on XSSheep's Pixel Perfection, under CC BY-SA 4.0. The Fuxion skin and other supplied art remain with their creators. The 0.3 creatures, gear, particle sprites and stages are generated by code in this repository. See [ATTRIBUTION.md](ATTRIBUTION.md).

<div align="center">
<br>
<img src="docs/brand/logo-mark.svg" alt="" width="40">
<br>
<sub>Danger Animation · Team RealHackers</sub>
</div>
