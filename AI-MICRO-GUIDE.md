# Danger Micro-DSL v6.0 — Low-Token AI Animation Guide

Write full multi-shot Minecraft animations in ~150 tokens instead of 1,400+ tokens!
Save as `.json` with `"format": "danger.micro.6"` and render directly:
```bash
python danger.py render --scene my_film.json --cpu --fast --stream
python danger.py tokens --scene my_film.json
```

## Schema Cheat Sheet
- `cast`: `{ "Alias": "<CharacterPreset> @x,y,z[->x2,y2,z2@frame] yaw=a[->b@f] [cloth=cloak|scarf|coat|tattered] [hair=1..3] [hold=item] [terrainIK] | <frame:clip ...> | mood <frame:emotion ...> | ik <limb->Actor:bone@a..b> | look <Actor> | blink 1.0" }`
- `shots`: `"<start>-<end> <mode> [target] [ang0..ang1] [r=a->b] [h=a->b] [fov=a->b] [curve] [slow=0..1] [avoid] | [vfx <stack>] | [cfx <preset[@a..b]> ...] | [break x,y,z@f ...] | [rack A->B] | [focus A] | [shader cineglow:1..6|celforge:1..6]"`
- **Character Presets**: `GamerGG19`, `Mira`, `Fuxion`, `ShadowBlade`, `FrostWarden`, `VoltRunner`, `SakuraRonin`, `VoidKnight`
- **VFX Stacks**: `aftershock_powerup`, `lightning_awakening`, `anime_clash`, `sakuga_impact`, `blockbuster_chase`, `cyber_overdrive`, `dramatic_reveal`, `storm_noir`, `speed_edit`, `boss_fracture`, `dream_memory`, `calm_epilogue`
- **Shaders**: `cineglow:1..6`, `celforge:1..6`, `nightTape:1..6`
