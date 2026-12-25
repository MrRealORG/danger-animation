# Migration

**Nothing to do for old scenes.** `danger.scene.1`, `danger.micro.6`, `danger.py` and all v5/v6 commands still work. v7 code runs only for scenes with a `v7` block or a `.d7` file.

To upgrade a scene without rewriting it, layer v7 on top:

```
base old-scene.json
actor Mira face=pixel
20..50 Mira.face smirk
```

| v6 | v7 |
| --- | --- |
| `emotions: [[0,"smirk"]]` | `0..40 Mira.face smirk` (the v6 overlay is off once the actor has a v7 face) |
| `scale: 1.2` | unchanged, tracks multiply it |
| `ik.handR.target` | `lock Mira.handR to=…` |
| `cfx: impact_frame` | `@hit impact ink_white` |
| `shake: [{frame,strength}]` | `@hit shake punch strength=.5` |

## Wrong Floor
Unchanged: 809 frames, 16 shots, camera paths, cast, looks, five decal hits, light flashes, sound.
Changed: GamerGG19's face uses the rig. The can is an object that owns its path, with the hand locked to its grip and the rim on his mouth. The TV signal tear clamps at the frame edge instead of wrapping.
`ghostfilm.finish` takes source time, so cues last the same at 60 fps.

## Rendering differences
The tracer and the bokeh pass were optimized. On old scenes the largest difference measured was 3/255 on isolated pixels.
