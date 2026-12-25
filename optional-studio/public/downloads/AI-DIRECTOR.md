# AI director guide

Write a `.d7` text file. One instruction per line. Text is parsed, never executed.
Always run `python danger7.py check file.d7` and fix the reported lines.

## Setup lines (no time in front)

```
film title="Name" fps=30 frames=120 size=1080x1080 dimension=void
actor GamerGG19 at=(0,0,0) yaw=0 face=pixel blink=.8        # skin defaults to the name
object can kind=can at=(-.27,1.06,.38) pivot=grip           # can, cube, sofa, chair, boxes or any item name
marker contact 48
curve customA bezier(.3,0,.1,1)                              # points((0,0),(.4,.9),(1,1)) weighted(3,.3) spring(.4,2)
shot 0..60 "Wide"                                            # optional, must cover the film; a new shot is a hard cut
block smooth_stone at=(-6,-1,-6) to=(6,-1,6)
light at=(-2,3.4,2.6) color=(1,.86,.7) power=6 radius=11
look ambient=(.12,.11,.12) contrast=.1
option reducedFlash=true reducedShake=true
```

World units are blocks. Actors stand on `at`. yaw 0 faces +Z, so a camera at +Z sees the face. A player is about 2 blocks tall, eyes near y 1.65.

## Timed lines

`START..END subject value-or-keys options`. Times: `48`, `1.6s`, `@contact+2f`.

```
0..48    camera orbit GamerGG19.head angle=-35..45 radius=2.8 lock=eyes anchor=(0.50,0.41) ease=smooth
0..48    camera.fov keys=[0:54,14:29,31:60,48:46] curve=bezier
0..48    GamerGG19.scale keys=[0:75%,24:135%,48:100%] pivot=feet
6..28    GamerGG19.head.scale 1.0..1.12 ease=soft
8..42    GamerGG19.face laugh strength=0.72 speed=1.15 seed=7
10..22   GamerGG19.face.browL.inner lift=0.3 ease=smooth     # out and back; add= stays
12..36   can.scale 100%..125% pivot=grip
12..36   lock GamerGG19.handR to=can.grip blend=4f
16..38   GamerGG19.armL.rotation.x keys=[16:0,22:-65,30:-22,38:0] curve=customA
40..68   time actor=Fighter rate=[1,0.22,0,1.8,1] preserveDuration=true
@contact impact ink_inverse target=Fighter.handR duration=2f
@contact shake directed strength=0.45 decay=9f protectFace=true
@contact+2f glitch slice duration=3f intensity=0.25
```

* A single value (`86 X.visible false`) applies from that time on. A key can carry its own curve: `48:1.35~out`.
* Two lines on one channel are two moves. The value holds between them.
* Rotations and offsets add to the pose. Everything else replaces. Override with `mode=add|replace|multiply`.
* `only=true blend=4` limits a line to its own range.

## Words you can use

* **Face**: silent_laugh chuckle laugh full_laugh smirk suspicion shock fear rage relief calm smile grin sad frown determined, `blink`, `viseme keys=[10:M,14:A,18:O,24:rest]` with rest M B P A E I O U F V L.
* **Camera**: every v6 mode, plus static rise counter bullet projectile through dollyzoom drone spline7 firstperson thirdperson swap matchcut. Lock styles: hard soft predictive. `avoid=true` clears walls and furniture. `focus can.center blend=12` racks focus.
* **Events**: punch_contact sword_hit finishing_hit flight_launch dash near_miss transformation landing. Options: `strength direction without=[impact] hitstop=4f windup=5f+3f actors=[A,B]`.
* **Impacts**: ink_white ink_inverse split contour eyes. **Glitches**: slice rgb blocks scan strips echo skip. **Overlays**: shockring speedlines streaks slash wedge.
* **Clips**: `0..60 Mira clip run speed=1.1`. List them with `python danger.py clips`.

## Reuse

`30 use laugh-with-sway actor=Mira speed=1.2` pastes `presets/laugh-with-sway.d7` at frame 30. Save your own with `python danger7.py preset scene.d7 my-move --start 40 --stop 90 --actor Mira`.

## Who owns a prop?

```
# Hand drives the prop
0 attach can to=GamerGG19.handR offset=(0,0,.1)

# Prop drives the hand
0..60 can.position keys=[0:(-.3,1,.4),60:(-.2,1.4,.4)]
0..60 lock GamerGG19.handR to=can.grip

# Hand over without a jump: .fk is the hand before locks, so this is not a circle
0..45 attach can to=GamerGG19.handR.fk offset=(.1,0,.08)
74    attach can to=GamerGG19.mouth at=top glide=true
0..90 lock GamerGG19.handR to=can.grip
```

Attaching a prop to a hand AND locking that hand to the prop is rejected.

## Plain prompts and what they compile to

`python danger7.py prompt "..."` handles a small fixed vocabulary offline. For richer prompts, an AI writes the lines.

| Prompt | Core lines |
| --- | --- |
| GamerGG19 laughs while the camera orbits, 3 seconds | `camera orbit … lock=eyes`, `face laugh` |
| GamerGG19 ke gird camera ghumao aur wo hans raha ho | the same scene |
| Camera qareeb lao, GamerGG19 bara ho jaye aur can peeta hai | `camera push`, `scale 100%→135%→100%`, `lock handR to=can.grip` |
| Slowly push in on Mira, she looks shocked | `camera push Mira.head`, `face shock` |

Compiled examples are in `scenes/v7/prompts/`.

## Style rules that keep shots readable

1. One camera move per idea. Put `lock=eyes` on faces.
2. Anticipate for 5 frames before a hit and let 6 to 10 frames recover after it.
3. One ink cluster per hit. Add `option reducedFlash=true` for sensitive viewers.
4. Keep strength between 0.5 and 0.9 on faces.
