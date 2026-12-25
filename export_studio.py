"""Export engine tables for the browser studio, so the preview and the renderer share one source of truth."""
import json, sys
from pathlib import Path
import numpy as np
import animations as A, face7, properties7 as P, timeline7 as T, fx7
clips = {}
for k in "idle walk run sprint guard charge fly hover hero_landing stagger_back wave point cheer nod think sit float dash_strike jump kick punch talk look_around land power_burst sword_draw".split():
    c = A.CLIPS.get(k)
    if c: n = 16 if c.loop else 24; clips[k] = dict(frames=c.frames, loop=c.loop, poses=[[round(float(v), 2) for v in c.fn(i / n if c.loop else i / (n - 1)).ravel()] for i in range(n)])
prof = {}
from PIL import Image
for s in ("GamerGG19", "Mira", "Lexion", "MaizG-2", "AaizG", "BaizG"):
    im = Image.open(f"assets/skins/danger/{s}.png").convert("RGBA"); tex = np.zeros((64, 64, 4), np.uint8); tex[:im.height] = np.asarray(im); pr = face7.profile(dict(skin=s + ".png"), tex); pr = {k: v for k, v in pr.items() if k not in ("about", "landmarks")}; pr["slim"] = bool(im.height == 64 and im.getpixel((54, 20))[3] == 0); prof[s] = pr
out = dict(clips=clips, allClips=sorted(A.CLIPS), expressions=face7.EXPR, visemes=face7.VISEMES, visemeChannels=face7.VCHAN, laughs={k: [[c, ks] for c, ks, m in face7.perform(k, 0, 60, seed=7)] for k in face7.LAUGHS}, curves=T.CURVES, face={k: v[1:] for k, v in P.FACE.items()}, faceGroups=P.FACE_GROUPS, faceAlias=P.FACE_ALIAS, bones=P.BONES, groups=P.GROUPS, aliases=P.ALIASES, bone=list(P.BONE), limb=list(P.LIMB), actor=list(P.ACTOR), object=list(P.OBJECT), camera={k: v[1:5] for k, v in P.CAMERA.items()}, recipes=list(fx7.RECIPES), impacts=fx7.IMPACTS, shakes=list(fx7.SHAKES), glitches=fx7.GLITCHES, overlays=fx7.OVERLAYS, profiles=prof)
Path(sys.argv[1]).write_text(json.dumps(out, default=lambda v: v.tolist() if hasattr(v, "tolist") else list(v), separators=(",", ":")))
