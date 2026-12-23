# Changelog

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

**Unchanged**
- `world.cpp` is byte-identical to 0.2. `scene.json`, `Materials.json` and `Desk.json` use it exactly as before.

**Fixed**
- FFmpeg is found through the `imageio-ffmpeg` package when it is not on PATH.
- Thread detection no longer assumes Linux.
