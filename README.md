<p align="center"><img src="docs/brand/banner-1.0.jpg" alt="Danger Animation 1.0" width="100%"></p>

# Danger Animation

A standalone CPU renderer for voxel films. Edit JSON, run one command, get a PNG or an MP4. No game, no GPU, no Blender.

Version 1.0 adds twelve dimensions, 69 animation clips, 86 particle presets, creatures, a film finish and a score. The original renderer and its scenes are untouched.

**[Watch Rift Run, the 35 second reel](docs/media/Rift-Run.mp4)**

| | |
|---|---|
| ![Stormwrack](docs/media/storm.jpg) | ![The End](docs/media/wyrm.jpg) |
| ![Frostfall](docs/media/frost.jpg) | ![Neon Sprawl](docs/media/neon.jpg) |
| ![Blossom Shrine](docs/media/blossom.jpg) | ![Crystal Hollow](docs/media/geode.jpg) |

Ten more frames are in [docs/media](docs/media).

## Quick start

Python 3.10+ and g++ with OpenMP. FFmpeg comes with the requirements if you do not have it.

```bash
python -m pip install -r requirements.txt
python danger.py preview --scene scenes/storm.json                      # quick 640x360 MP4
python danger.py frame   --scene scenes/frost.json --frame 22 --preset fullhd --samples 4 --spatial 4
python danger.py render  --scene scenes/neon.json --preset hd --stream   # full film
python danger.py reel    --preset hd                                     # all dimensions, with sound
```

The first run compiles the native code, which takes a few seconds. Every command prints JSON lines. Use the last `file` or `movie` field.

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

## Write a film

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

List everything that ships:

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

Put it in `dimensions.py`. Materials live in `blocks.py`, clips in `animations.py`, presets in `particles.py`. `python skins.py` repaints the bundled cast.

## How it works

`hdr.py` drives a second native library, `native/dimensions.cpp`, which includes `world.cpp` and shares its grid. Block light is solved once per world as a diffusion volume and rebaked after timed edits. Particles are pure functions of seed, index and time, so any frame can be rendered alone and seeking backwards is exact.

Limits worth knowing:

- Light is one bounce of sun plus diffused block light, not path tracing.
- The world is 224 × 224 × 72 blocks.
- Actors are lit by the light volume but do not add to it. Give an emitter a `light` when an effect should light the room.
- It is tested on Linux. macOS and Windows need a g++ with OpenMP and have not been tested.

On the 2-core machine used for this release, a 1280 × 720 frame at 3 samples takes about 2 to 2.5 seconds.

## Original engine

The v0.2 guide is in **[docs/CLASSIC.md](docs/CLASSIC.md)**: texture packs, block editing, `.schem` and `.litematic` import, Blockbench props, notebooks and the optional Blender Cycles build. All of those commands still work. Timed `operations` and imported maps also work inside the new dimensions.

## Tests

```bash
python -m unittest -q
```

26 tests cover both renderers: every world, clip, preset, creature and scene, exact seeking, relighting after edits, and that original scenes keep the original renderer.

## Credits

Block art is [Pixel Perfection Fidelity](https://modrinth.com/resourcepack/pixel-perfection-fidelity/version/PKfbrv5x) by SourAlien, based on XSSheep's Pixel Perfection, under CC BY-SA 4.0. The Fuxion skin and other supplied art remain with their creators. See [ATTRIBUTION.md](ATTRIBUTION.md).

<p align="center"><img src="docs/brand/logo-mark.svg" width="72" alt=""><br>Danger Animation · Team RealHackers</p>
