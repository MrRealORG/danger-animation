> This is the original v0.2 guide. Everything in it still works: scenes without a `look` block or a named dimension use the original renderer, unchanged. For the 1.0 features see the [main README](../README.md).
>
> `Danger-Render.ipynb` is marked private below, so release ZIPs leave it out. It holds a separate copy of the v0.2 engine and is not needed for anything here.

<div align="center">

<img src="brand/banner.png" alt="Danger Animation" width="100%">

<br>

<img src="brand/logo-128.png" alt="Danger Animation logo" width="96" height="96">

### Code-driven voxel films, rendered on the CPU.

<p>
  <img alt="Version" src="https://img.shields.io/badge/version-v0.2-e0202b?style=flat-square">
  <img alt="Python" src="https://img.shields.io/badge/python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white">
  <img alt="C++ OpenMP" src="https://img.shields.io/badge/C%2B%2B-OpenMP-00599C?style=flat-square&logo=cplusplus&logoColor=white">
  <img alt="FFmpeg" src="https://img.shields.io/badge/FFmpeg-libx264-007808?style=flat-square&logo=ffmpeg&logoColor=white">
  <img alt="Blender Cycles" src="https://img.shields.io/badge/Blender%20Cycles-optional-E87D0D?style=flat-square&logo=blender&logoColor=white">
  <img alt="Platform" src="https://img.shields.io/badge/platform-Linux-1b1a20?style=flat-square&logo=linux&logoColor=white">
</p>

<a href="#showcase">Showcase</a> &nbsp;·&nbsp;
<a href="#features">Features</a> &nbsp;·&nbsp;
<a href="#quick-start">Quick start</a> &nbsp;·&nbsp;
<a href="#notebooks">Notebooks</a> &nbsp;·&nbsp;
<a href="#project-structure">Structure</a> &nbsp;·&nbsp;
<a href="../cinematic/README.md">Cinematic build</a>

</div>

---

# Danger Animation 0.2

Standalone Linux CPU renderer for agents. Edit JSON, run a command and inspect a PNG or MP4. Open **[Icebreak-HD.mp4](media/Icebreak-HD.mp4)** for the 6.75-second film. **[Fuxion-4K.png](media/Fuxion-4K.png)** is a 3840 × 2160 face study.

## Showcase

<table>
  <tr>
    <td width="50%" align="center">
      <a href="media/Icebreak-HD.mp4"><img src="media/Icebreak-poster.jpg" alt="Icebreak film, click to play"></a>
      <br><sub><b>Icebreak</b> · 6.75 s film · 1280 × 720 · <a href="media/Icebreak-HD.mp4">play MP4</a></sub>
    </td>
    <td width="50%" align="center">
      <a href="media/Fuxion-4K.png"><img src="media/Fuxion-4K.png" alt="Fuxion 4K face study"></a>
      <br><sub><b>Fuxion</b> · 3840 × 2160 face study</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <a href="media/Latest-blocks.png"><img src="media/Latest-blocks.png" alt="Latest blocks"></a>
      <br><sub><b>Latest blocks</b> · 1920 × 1080</sub>
    </td>
    <td width="50%" align="center">
      <a href="media/Fuxion-Cycles.png"><img src="media/Fuxion-Cycles.png" alt="Fuxion rendered with Cycles"></a>
      <br><sub><b>Cinematic build</b> · Cycles, shallow depth of field</sub>
    </td>
  </tr>
</table>

[Latest-blocks.png](media/Latest-blocks.png) shows the new block examples from left to right: snow bricks, polished calcite, polished calcite bricks, packed ice bricks and chiseled packed ice. All five are new to the 26.4 release line.

## Features

- **JSON-authored shots.** Cameras, actors, limb tracks, face layers, decals, props and particle bursts are all keyframed in plain JSON with smoothstep interpolation.
- **Native C++ renderer.** `world.cpp` is compiled locally with OpenMP on first run: directional shadows, occluded point lights, contact shading, reflected water, fog, bloom, highlight compression and depth-based defocus.
- **Film-grade output controls.** 24, 30, 60 or 120 FPS, even resolutions from 64 up to 8192, temporal samples with a shutter angle for motion blur, spatial supersampling and resumable PNG sequences or direct H.264 streaming.
- **Texture packs.** Load folder or ZIP resource packs, audit PNG coverage against pinned registry data and refuse missing slots in strict mode.
- **World building and import.** Place, break, fill and clear blocks, drop in houses, import Sponge `.schem` and Litematica `.litematic` maps, and convert Blockbench cuboid models into props.
- **Cinematic variant.** An optional Blender Cycles backend with a shared studio look (sun, fill, rim, exposure, aperture, glow). See [cinematic/](../cinematic/README.md).
- **Agent-friendly CLI.** Every command reports JSON lines, and every content hash gets its own output directory, so renders are cached and reproducible.

## Quick start

Run from the project folder with Python 3.10+, g++ with OpenMP, FFmpeg with libx264, and ffprobe. The first render compiles world.cpp locally.

```bash
python -m pip install -r requirements.txt
python danger.py check
python danger.py preview
python danger.py frame --scene Materials.json --frame 58 --preset fullhd --samples 4
python danger.py render --preset hd --fps 24 --stream
```

The CLI reports JSON lines. Use the final movie or file field. Each content hash gets its own output directory. Preview defaults to 640 × 360, one sample and direct streaming. A completed stream render is reused. Use a new --out folder to force a fresh export. Omit --stream to retain PNGs and resume missing frames, then use encode with the same options to assemble a complete sequence. A partial render uses --start inclusive and --end exclusive. Frame numbers are zero-based.

```bash
python danger.py preview --skin my-skin.png
python danger.py render --preset fullhd --fps 60 --samples 4 --shutter 180 --stream
python danger.py render --res 2560x1440 --fps 30 --start 0 --end 30 --stream
python danger.py render --preset hd --fps 120 --samples 1 --stream
python danger.py frame --preset 4k --frame 64
```

Output FPS can be 24, 30, 60 or 120. Changing FPS preserves scene time to the nearest output frame. Use even resolutions from 64 to 8192 on either axis. --samples controls temporal samples, --shutter controls the interval in degrees and --spatial accepts 1, 2 or 4. Motion blur requires multiple samples and positive shutter. Samples stay inside the shot. 4K, high FPS and extra samples increase cost. --threads sets OpenMP workers.

Run the test suite with:

```bash
python -m unittest -q
```

## Notebooks

| Notebook | What it does |
| --- | --- |
| [notebooks/Danger-Render.ipynb](../notebooks/Danger-Render.ipynb) | Self-contained Colab or Linux notebook that renders the Icebreak film. It embeds the film sources and art, installs g++ and FFmpeg if missing, renders with the chosen `preset` and `fps`, verifies the result with ffprobe and offers the MP4 for download. **Keep this notebook private.** |
| [notebooks/Frame-check.ipynb](../notebooks/Frame-check.ipynb) | Compares a reference PNG with the same shot rendered in Danger Animation and writes a JSON report of changed pixels and bounds. Use lossless 8-bit sRGB PNGs with identical resolution. |

To use the render notebook in Colab, upload `notebooks/Danger-Render.ipynb`, run the cells in order, and change `preset` (`draft`, `hd`, `fullhd`, `4k`) and `fps` (`24`, `30`, `60`, `120`) in the third cell. The notebook carries its own copy of the v0.2 engine, so it does not need the rest of this repository. For the Frame-check notebook, upload the reference and candidate PNGs when prompted, or put `reference.png` and `render.png` next to it when running locally.

## Which textures are these?

The example uses **[Pixel Perfection Fidelity vR2.1-104](https://modrinth.com/resourcepack/pixel-perfection-fidelity/version/PKfbrv5x)**, an independently drawn resource pack by SourAlien and XSSheep for Java 26.4.1, format 104. [Credits and license](../ATTRIBUTION.md). **The artwork differs from Mojang vanilla.** The user archive included Fuxion, face art, props and effects. It contained no complete vanilla block texture pack.

* [Inventory.json](../Inventory.json) records the 467 files in stuff.zip. [assets/source.json](../assets/source.json) lists the selected originals. Embedded archives are listed as individual files.
* [Catalog.json](../Catalog.json) lists direct filename matches against 1,311 current block IDs. The pack contains 1,692 square or vertically stacked PNGs. 583 filenames match block IDs directly. Other filenames include individual faces and variants. The counts describe files, not the number of supported shapes.
* [Texture-report.json](../Texture-report.json) gives dimensions and SHA-256 digests for all 25 texture slots loaded for Icebreak. Zero required slots were missing. This includes the base terrain palette whether a given tile is visible or not.
* [Research.md](../Research.md) links release metadata, BBS, Mine-imator and import references. [index.json](../index.json) holds pinned registry data and [Atlas.html](../Atlas.html) is an optional offline reference.

## Use an uploaded texture pack

```bash
python catalog.py my-pack.zip --require-current --out my-catalog.json
python danger.py check --pack my-pack.zip --strict --audit my-textures.json
python danger.py preview --pack my-pack.zip --strict
```

The first command checks the declared format against the pinned release. The next checks PNG coverage. Version metadata cannot verify the artwork. Folders and ZIPs work. Use standard assets/minecraft/textures/block paths or a flat PNG folder. To override names, add danger-pack.json at the root using the tiles dictionary in the included pack as a template. Strict mode refuses missing required slots. Grass side overlay is optional. The default scene demands complete coverage from its bundled pack. With an explicit --pack, pass --strict to prevent procedural fallbacks. The engine samples nearest texels, applies tint, light, fog and alpha tests, and plays vertical strips at 10 frames per second. It does not resolve arbitrary model JSON, pack shaders, mipmaps, biome tables or .mcmeta animation sequences.

## Write a shot

Use scene.json as the full example. Key arrays begin with the time in authored frames, followed by scalar or vector values. Interpolation is smoothstep. Shots are consecutive half-open ranges. Camera vectors are [x,y,z,targetX,targetY,targetZ,verticalFovDegrees]. Positive Y points up. Front-facing actors look toward positive Z. Set defocus in 720p pixel units for a depth-based blur and optionally specify focus distance. The lighting model uses directional shadows, occluded point lights, local contact shading, reflected water, fog, bloom and highlight compression. It is a direct-light renderer with a depth blur approximation. It does not perform path-traced global illumination.

* Copy an actor, change its name, position and scale to add another character. Use classic or slim arms. Skins can be 64 × 64 or legacy 64 × 32. --skin replaces actor zero and clears Fuxion-specific face settings. Set limb tracks under bones with angles in degrees. See the leftArm wind-up near frame 105.
* The face uses an 8 × 8 front-face coordinate system, scaled internally to 128 × 128. The supplied red eye sheet provides palette colors. Gaze runs from −1 to +1. Blinks give their start frames. The supplied smile has explicit opacity keys. No speech is generated. Add a decal with texture, optional crop, rect [x,y,width,height] and opacity keys. For example, use the following object in the actor's decals array for a temporary crack.

```json
{"texture":"assets/crack.png","rect":[1,2,5,5],"opacity":[[109,0],[112,0.7],[137,0]]}
```

* props supports flat BBS groups of textured cuboids with per-face UVs, pivots and animated group rotations. See the supplied door. Desk.json demonstrates the converted Blockbench monitor. bursts projects flipbook sprites in world space, with depth occlusion. The example uses the uploaded electric and dust definitions, with scene-authored motion, color, count and timing. Molang, replay files, mesh skinning and full BBS simulation are outside this version.

## Build and import

```bash
python build.py place --at -2 1 3 --block snow_bricks --frame 75 --out built.json
python build.py break --scene built.json --at -2 1 3 --frame 110 --out broken.json
python build.py house --at -19 0 -12 --out village.json
python schematic.py Pine-Stop.schem --origin -18 0 -14 --out station.json
python danger.py preview --scene station.json
python blockbench.py model.bbmodel --out assets/new-prop
python -m unittest -q
```

build.py writes a new file and accepts place, break, fill, clear and house. Use --to for the second inclusive corner. A missing frame applies edits before playback. Extra material names use the PNG stem as a full cube on all sides. The four terrain presets are valley, flat, void and cavern. The grid spans X and Z −112 through 111 and Y −16 through 55. This is a finite set for filming. Imported edits apply before scene operations, so overlapping operations take precedence. Use separate processes for concurrent scenes because the native grid is shared inside each process.

schematic.py reads gzip Sponge v2/v3 and multi-region Litematica .litematic files. It imports static blocks, reports mapped states and ignored entity counts, and can reject approximations with --strict. Use --air to include air cells. Non-cube shapes and arbitrary block states need custom modeling. blockbench.py imports visible cuboids with one embedded PNG and unrotated face UVs. It flattens unrotated groups, skips animation clips and rejects unsupported meshes. Use the resulting model.bbs.json and texture.png as a prop like the one in Desk.json.

## Cinematic build

[cinematic/](../cinematic/README.md) is a separate v0.2 build that renders through Blender 4.3 Cycles with one studio look across every shot. It shares all scenes, assets and packs with the main engine, so the folder holds only the files that differ. Assemble a runnable copy with:

```bash
python cinematic/assemble.py
cd build/cinematic
python danger.py frame --frame 65 --res 960x540 --samples 1 --cycles-samples 10
```

<p align="center">
  <img src="media/Materials-Cycles.png" alt="Materials rendered with Cycles" width="70%">
  <br><sub>Five newer block types with sun and fill lighting, rendered by the Cinematic build.</sub>
</p>

## Project structure

```
danger-animation/
├── danger.py              CLI: check, preview, frame, render, encode
├── world.cpp              native voxel renderer (compiled on first run)
├── materials.py           texture pack loading and coverage audit
├── performance.py         sampling and threading helpers
├── build.py               place, break, fill, clear, house
├── schematic.py           Sponge .schem and Litematica import
├── blockbench.py          Blockbench cuboid model import
├── catalog.py             texture pack catalog against pinned block IDs
├── test_engine.py         engine tests
├── test_assets.py         asset and pack tests
├── scene.json             the Icebreak film
├── Materials.json         block material showcase scene
├── Desk.json              Blockbench monitor prop scene
├── Pine-Stop.schem        sample schematic
├── assets/                skin, face layers, decals, props, particles
├── packs/                 bundled Fidelity-104 texture pack
├── cinematic/             Blender Cycles variant (overlay + assemble.py)
├── notebooks/             Danger-Render and Frame-check notebooks
├── docs/
│   ├── media/             sample renders and the Icebreak film
│   └── brand/             logo and banner
├── index.json             pinned registry data
├── Catalog.json           pack-to-block filename matches
├── Inventory.json         source archive inventory
├── Texture-report.json    texture slot dimensions and digests
├── Research.md            references
├── Atlas.html             optional offline reference
└── ATTRIBUTION.md         credits and licenses for bundled art
```

## Verification

The 162-frame HD demo at 24 FPS took about 100 seconds on this shared CPU during concurrent tests. The 640 × 360 notebook run took 12.7 seconds locally. FFprobe confirmed the full clip and four one-second 384 × 216 exports at 24, 30, 60 and 120 FPS. A single 4K frame was rendered. Hosted Colab and a full 4K 120 FPS movie were not benchmarked. The test suite includes layer and blink behavior, backwards seeking, map decoding, particle depth, texture hashes and strict loading.

## Credits

Block art is [Pixel Perfection Fidelity](https://modrinth.com/resourcepack/pixel-perfection-fidelity/version/PKfbrv5x) by SourAlien, based on XSSheep's Pixel Perfection, under CC BY-SA 4.0. The Fuxion skin and other supplied art remain with their creators. See [ATTRIBUTION.md](../ATTRIBUTION.md) for full credits.

<div align="center">
<br>
<img src="brand/logo-mark.svg" alt="" width="40">
<br>
<sub>Danger Animation · Team RealHackers</sub>
</div>
