# Cast scenes

Use [cast-show.json](scenes/cast-show.json) as a template. Keep the named HDR dimension and an actors array, which can be empty. Copy entries from the cast array into other HDR scenes. The CLI prints the output folder. Use --require-gpu on an NVIDIA CUDA runtime for GPU ray tracing of imported models. Animation and mesh preparation still run on the CPU.

## Pick a rig

The bundled [catalog](cast/catalog.json) lists 95 entries, including texture variants and attachments. Paths in the catalog are relative to the cast directory. Run `python danger.py cast` to print the current index. Rig and clip names are case sensitive.

| Source | Rig IDs | Example use |
| --- | --- | --- |
| Alex2 | Alex2 | Play idle, running or sword_swing_first |
| Player Actions & Stuff | alex, steve, female, baby_alex, baby_steve | Override the supplied colored skins with a scene texture |
| Mob Morph | 82 mob rigs including villager, zombie_villager and warden | Use animation.warden.roar on warden |
| Yuzki | Yuzki | Attach hair to alex with the look.png skin |
| mouth2 | mouth2 | Select one of 33 mouth poses with actions |
| VerityPACK | verity, verity_open, verity_giant, verity_ball, verity_mouth | Copy the staged [villain cast](scenes/villains.json) and change the textures track |

## Direct a shot

This entry moves a character one block in 24 frames. It switches the mouth pose at frame 8 and again at frame 14.

```json
{
  "rig": "Alex2",
  "position": [[0,0,1,0],[24,0,1,1]],
  "rotation": [[0,0,12,0],[24,0,0,0]],
  "actions": [[0,"running"],[24,"idle"]],
  "attachments": [{
    "rig": "mouth2",
    "bone": "head",
    "position": [[0,0,24.4,8.3]],
    "actions": [[0,"m_1"],[8,"m_2"],[14,"m_1"]]
  }]
}
```

* All keys start with an absolute scene frame in increasing order. The optional from frame is inclusive and until is exclusive. Position uses XYZ world blocks for root actors. Attachments use the parent model coordinates in pixels before its bone transform. The default attachment bone is head. Rotation uses XYZ degrees and scale is a single multiplier.
* An actions key restarts the named clip. Use speed and loop to change playback. Mouth keys are manual. No audio analysis is required.
* Set texture to a PNG path relative to the scene file. Add textures as pairs of frame and path for stepped expression changes. Example paths for Verity Ball are in villains.json. Its dark expressions are under cast/VerityPACK/VerityBall/textures/oscuro.
* The renderer reads cuboid geometry and joint tracks from these GEO and BBS files. It interpolates numeric keys linearly and supports basic arithmetic, animation time, sine and cosine. Unsupported expressions fall back to channel defaults. BBS scripts, game logic, constraints and some authoring curves are outside this importer.
* Verity OBJ and BOBJ files render as textured meshes with root transforms. Their internal skeletons are not animated. Blender source files are preserved as data.
* The extracted packs are user-supplied. Check redistribution permissions before publishing them. Existing project licenses do not automatically cover the new models or textures.

## Danger skins

[assets/skins/danger](assets/skins/danger) holds the Danger skin set: AaizG, BaizG, Fuxion, GamerGG19, KaizG, Lexion and MaizG with their variants, 23 PNG player skins at 64 × 64. Open Preview.html there to pick one. From a scene in scenes/ use `"skin":"../assets/skins/danger/AaizG.png"` on a player, or the texture field on a cast rig with the matching classic or slim arms listed in sources.json. Credits are in [ATTRIBUTION.md](ATTRIBUTION.md).
