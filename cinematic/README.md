# Danger Animation v0.2 Cinematic

This separate v0.2 build uses the lighting setup from the Fuxion Impact still throughout a shot. The reference still used official 26.4.1 artwork. This project uses original community art by SourAlien and XSSheep. See ATTRIBUTION.md. The examples below show actual output from this build.

* [Fuxion-Cycles.png](../docs/media/Fuxion-Cycles.png) shows the smile overlay with shallow depth of field.
* [Materials-Cycles.png](../docs/media/Materials-Cycles.png) shows five newer block types with sun and fill lighting.

## Run locally

This folder holds only the files that differ from the main v0.2 engine at the repository root. Assemble a runnable copy first, then run the commands below from `build/cinematic/`:

```bash
python cinematic/assemble.py
cd build/cinematic
```

Use Linux with Python 3.10 or later, g++ and OpenMP, FFmpeg, and Blender 4.3 with Cycles on PATH. Tested with Python 3.12 and Blender 4.3.2 on CPU. Cycles uses built-in denoising when available. The optional oidn package supplies the fallback on Linux x86-64.

```bash
python -m pip install -r requirements.txt
python danger.py frame --frame 65 --res 960x540 --samples 1 --cycles-samples 10
python danger.py frame --scene Materials.json --frame 58 --res 960x540 --samples 1 --cycles-samples 12
python danger.py preview --renderer native
python danger.py render --preset hd --samples 1 --cycles-samples 16 --stream
```

## A consistent look across scenes

studio.json holds the default renderer, one global pack path, sun, fill, rim, sky, exposure, lens aperture, glow and Cycles samples. A CLI --pack override takes priority. A null studio pack restores per-scene pack selection. The studio path is relative to the installation folder. All assets are local. No network or game process is needed for rendering.

The Cycles backend exports evaluated terrain, skin and face layers, BBS cuboids, animated lights and camera transforms to a background Blender process. It keeps Blender open across frames. A native depth pass handles flipbook occlusion. The lights track the camera target. The terrain radius limits exported geometry around the target and can be increased for wide shots. Native lighting settings and --spatial only affect the native backend. --cycles-samples controls path samples per time sample. --samples controls time samples on both backends. Each extra time sample requires an additional render.

Cycles is slower. Use --renderer native for fast timing checks. These are the v0.2 scenes. The MuJoCo fracture simulator is in the separate v0.3 project. The preview still’s hand-placed spark accents are specific to that illustration.

## Verification

The test suite checks material loading, pack selection, backwards seeks, terrain face export, actor layers, map imports and effects. Three consecutive Cycles frames were checked around the ice break and a short H.264 stream across a camera cut was decoded with ffprobe. The full six-shot film has not been rendered in Cycles.

## Which textures are these?

The example uses **[Pixel Perfection Fidelity vR2.1-104](https://modrinth.com/resourcepack/pixel-perfection-fidelity/version/PKfbrv5x)**, an independently drawn resource pack by SourAlien and XSSheep for Java 26.4.1, format 104. [Credits and license](ATTRIBUTION.md). **The artwork differs from Mojang vanilla.** The user archive included Fuxion, face art, props and effects. It contained no complete vanilla block texture pack.

* [Inventory.json](Inventory.json) records the 467 files in stuff.zip. [assets/source.json](assets/source.json) lists the selected originals. Embedded archives are listed as individual files.
* [Catalog.json](Catalog.json) lists direct filename matches against 1,311 current block IDs. The pack contains 1,692 square or vertically stacked PNGs. 583 filenames match block IDs directly. Other filenames include individual faces and variants. The counts describe files, not the number of supported shapes.
* [Texture-report.json](Texture-report.json) gives dimensions and SHA-256 digests for all 25 texture slots loaded for Icebreak. Zero required slots were missing. This includes the base terrain palette whether a given tile is visible or not.
* [Research.md](Research.md) links release metadata, BBS, Mine-imator and import references. [index.json](index.json) holds pinned registry data and [Atlas.html](Atlas.html) is an optional offline reference.

## Other CLI examples

Run from the extracted project folder with Python 3.10+, g++ with OpenMP, FFmpeg with libx264, and ffprobe. The first render compiles world.cpp locally. The original v0.2 Colab notebook contains a separate, older copy of the engine. Use the code here to get Cycles.

```bash
python -m pip install -r requirements.txt
python danger.py check
python danger.py preview
python danger.py frame --scene Materials.json --frame 58 --preset fullhd --samples 4
python danger.py render --preset hd --fps 24 --stream
```

The CLI reports JSON lines. Use the final movie or file field. Each content hash gets its own output directory. Preview defaults to 640 × 360, one time sample, four Cycles samples and direct streaming. A completed stream render is reused. Use a new --out folder to force a fresh export. Omit --stream to retain PNGs and resume missing frames, then use encode with the same options to assemble a complete sequence. A partial render uses --start inclusive and --end exclusive. Frame numbers are zero-based.

```bash
python danger.py preview --skin my-skin.png
python danger.py render --preset fullhd --fps 60 --samples 4 --shutter 180 --stream
python danger.py render --res 2560x1440 --fps 30 --start 0 --end 30 --stream
python danger.py render --preset hd --fps 120 --samples 1 --stream
python danger.py frame --preset 4k --frame 64
```

Output FPS can be 24, 30, 60 or 120. Changing FPS preserves scene time to the nearest output frame. Use even resolutions from 64 to 8192 on either axis. --samples controls temporal samples, --shutter controls the interval in degrees and --spatial accepts 1, 2 or 4. Motion blur requires multiple samples and positive shutter. Samples stay inside the shot. 4K, high FPS and extra samples increase cost. --threads sets OpenMP workers.

## Use an uploaded texture pack

```bash
python catalog.py my-pack.zip --require-current --out my-catalog.json
python danger.py check --pack my-pack.zip --strict --audit my-textures.json
python danger.py preview --pack my-pack.zip --strict
```

The first command checks the declared format against the pinned release. The next checks PNG coverage. Version metadata cannot verify the artwork. Folders and ZIPs work. Use standard assets/minecraft/textures/block paths or a flat PNG folder. To override names, add danger-pack.json at the root using the tiles dictionary in the included pack as a template. Strict mode refuses missing required slots. Grass side overlay is optional. The global pack is checked for completeness. With an explicit --pack, pass --strict to prevent procedural fallbacks. The engine samples nearest texels, applies tint, light, fog and alpha tests, and plays vertical strips at 10 frames per second. It does not resolve arbitrary model JSON, pack shaders, mipmaps, biome tables or .mcmeta animation sequences.

## Write a shot

Use scene.json as the full example. Key arrays begin with the time in authored frames, followed by scalar or vector values. Interpolation is smoothstep. Shots are consecutive half-open ranges. Camera vectors are [x,y,z,targetX,targetY,targetZ,verticalFovDegrees]. Positive Y points up. Front-facing actors look toward positive Z. Set defocus in 720p pixel units for a depth-based blur and optionally specify focus distance. The native renderer uses directional shadows, occluded point lights, local contact shading, reflected water, fog, bloom and highlight compression. The native backend is a direct-light renderer with a depth blur approximation. It does not perform path-traced global illumination.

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

