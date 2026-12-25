"""Danger 7 • skin-aware, head-local face rig. One owner per region.

The painted eyes, brows and mouth are removed from the IN-MEMORY texture (the PNG on disk is never
touched) and rebuilt as thin parts on the head, so nothing is drawn twice. The v6 mood overlay and
the film's old mouth pass are disabled for any actor that owns a v7 face.
"""
import json, math
from pathlib import Path
import numpy as np
import animations as anim
from timeline7 import clamp, smooth
ROOT = Path(__file__).resolve().parent
V = lambda *v: np.array(v, float)
lin = lambda c: tuple(((x / 255) / 12.92 if x / 255 <= .04045 else ((x / 255 + .055) / 1.055) ** 2.4) for x in c[:3])
DEFAULT = dict(eyeY=[1, 3], eyeX=[1, 3], browY=3.32, mouth=[0, .5], mouthWidth=1.75, depth=4.0, browDepth=4.56, scale=1., clean=True, iris="inner")

# Editable visemes: jaw, width, round, press, teeth, tongue, bite
VISEMES = dict(rest=(0, 1, 0, 0, .5, .3, 0), M=(0, .96, 0, 1, 0, .3, 0), A=(.82, 1.05, 0, 0, .7, .3, 0), E=(.42, 1.24, 0, 0, .95, .5, 0), I=(.26, 1.32, 0, 0, 1, .55, 0),
               O=(.66, .82, .85, 0, .15, .2, 0), U=(.34, .66, 1, 0, 0, .2, 0), F=(.16, 1.08, 0, 0, 1, .2, 1), L=(.44, 1.06, 0, 0, .8, 1, 0))
VISEMES.update(B=VISEMES["M"], P=VISEMES["M"], V=VISEMES["F"])
VCHAN = ("jaw.open", "mouth.width", "mouth.round", "mouth.press", "mouth.teeth", "mouth.tongue", "mouth.bite")

# Composable expressions, value at strength 1. `b.` drives body rotation tracks in degrees.
def _sym(**k):
    out = {}
    for key, v in k.items():
        key = key.replace("__", ".")
        for a, bs in (("brow.", ("browL.", "browR.")), ("lid.", ("lidL.", "lidR.")), ("corners", ("mouth.cornerL", "mouth.cornerR"))):
            if key.startswith(a) and key != "brow.separation":
                for b in bs: out[b + key[len(a):] if a != "corners" else b] = v
                break
        else: out[key] = v
    return out
EXPR = {
    "smirk": {**_sym(lid__squint=.28), "mouth.cornerL": .85, "mouth.cornerR": -.08, "browL.outer": .28, "browL.bend": .15, "browR.inner": -.12, "cheek": .2, "mouth.width": .08},
    "suspicion": {"browL.inner": -.3, "browL.outer": -.05, "browR.outer": .5, "browR.inner": .2, "browR.bend": .22, "lidL.squint": .55, "lidR.squint": .3, "lidL.close": .22, "mouth.cornerL": -.25, "mouth.cornerR": -.1, "mouth.width": -.14, "gaze.x": .3},
    "shock": _sym(brow__inner=.62, brow__outer=.5, brow__bend=.3, jaw__open=.78, mouth__round=.55, mouth__width=-.05, mouth__teeth=-.3, pupil__size=-.3, eyes__scale=.12),
    "fear": _sym(brow__inner=.66, brow__outer=.02, jaw__open=.26, corners=-.55, mouth__width=.14, mouth__teeth=.3, pupil__size=-.32, eyes__scale=.08, **{"brow.separation": -.15}),
    "rage": _sym(brow__inner=-.55, brow__outer=.3, brow__compress=.08, lid__squint=.4, lid__close=.08, jaw__open=.4, corners=-.45, mouth__width=.22, mouth__teeth=.5, mouth__lowerTeeth=.9, iris__glow=.5, **{"brow.separation": -.25}),
    "relief": _sym(brow__inner=.26, brow__outer=.05, lid__close=.42, corners=.36, jaw__open=.1, cheek=.18),
    "calm": _sym(lid__close=.14, corners=.12), "smile": _sym(corners=.7, cheek=.42, lid__squint=.24, brow__bend=.12, mouth__width=.1),
    "frown": _sym(corners=-.7, brow__inner=.34, brow__outer=-.12, lid__close=.12), "sad": _sym(corners=-.6, brow__inner=.55, brow__outer=-.2, lid__close=.25, gaze__y=-.3),
    "determined": _sym(brow__inner=-.38, brow__outer=.08, lid__squint=.25, corners=-.12, mouth__press=.4), "grin": _sym(corners=.85, jaw__open=.3, mouth__width=.25, mouth__teeth=.5, cheek=.5, lid__squint=.35, brow__bend=.15),
}
EXPR["neutral"] = {}
V6 = dict(focus="determined", rage="rage", shock="shock", grief="sad", relief="relief", smirk="smirk", fear="fear", determined="determined", awe="shock", pain="fear", joy="grin", suspicious="suspicion", exhausted="relief", berserk="rage", neutral="calm", calm="calm")
LAUGHS = dict(silent_laugh=(.26, .5, .55), chuckle=(.42, .75, .75), laugh=(.92, 1., 1.), full_laugh=(1.05, 1., 1.25))
BODY = {"laugh": 1, "rage": 1}


def perform(name, lo, hi, strength=1., speed=1., seed=0, attack=6, release=9, curve="smooth"):
    """Expand a performance to editable keys: [(control, keys, mode)]. Every channel returns to neutral at `hi`."""
    if name in EXPR:
        a, r = min(attack / speed, (hi - lo) * .4), min(release / speed, (hi - lo) * .45)
        return [(f"face.{k}", [[lo, 0, curve], [lo + a, v * strength], [hi - r, v * strength, curve], [hi, 0]], "add") for k, v in EXPR[name].items() if v]
    if name not in LAUGHS: raise ValueError(f"Unknown performance '{name}'. Known: {', '.join([*LAUGHS, *EXPR])}")
    jaw, voice, shake = LAUGHS[name]; rng = np.random.default_rng(int(seed) * 7919 + 13); n = hi - lo; breath = min(7 / speed, n * .22); settle = min(11 / speed, n * .3); s = strength
    out = {}; add = lambda k, t, v, e="auto": out.setdefault(k, []).append([round(float(t), 3), round(float(v), 4), e])
    ks = ("face.jaw.open", "b.torso.x", "b.head.x", "o.armR.y", "o.armL.y")
    for k in ks: add(k, lo, 0)
    add("face.jaw.open", lo + breath * .7, .16 * s); add("b.torso.x", lo + breath * .8, -5 * s * shake); add("b.head.x", lo + breath * .8, -6 * s * shake); add("o.armR.y", lo + breath * .8, .5 * s * shake); add("o.armL.y", lo + breath * .8, .5 * s * shake)
    t = lo + breath; i = 0; end = hi - settle
    while t < end - 1.5:  # uneven pulses: the interval, depth and shoulder kick all vary with the seed
        d = (4.6 + rng.uniform(-.9, 1.5)) / speed; env = .72 + .28 * math.sin(math.pi * clamp((t - lo - breath) / max(1, end - lo - breath))); k = env * rng.uniform(.68, 1.)
        a, b = t + d * .42, min(end, t + d)
        add("face.jaw.open", a, jaw * s ** .7 * k); add("face.jaw.open", b, jaw * s * .42 * k)
        for q in ("R", "L"): add(f"o.arm{q}.y", a, .62 * s * shake * k * rng.uniform(.8, 1.1)); add(f"o.arm{q}.y", b, .1 * s * shake)
        add("b.torso.x", a, 3.4 * s * shake * k); add("b.torso.x", b, .8 * s * shake); add("b.head.x", a, (-7 if name == "full_laugh" else 3.5) * s * shake * k); add("b.head.x", b, (-4 if name == "full_laugh" else 1) * s * shake); t = b + .01; i += 1
    for k in ks: add(k, end + settle * .45, .12 * out[k][-1][1]); add(k, hi, 0)
    g = lambda k, v: out.update({"face." + k: [[lo, 0], [lo + breath, v * .55 * s], [lo + breath * 1.8, v * s], [end, v * s * .9], [hi, 0]]})
    for c in ("mouth.cornerL", "mouth.cornerR"): g(c, .9)
    g("cheek", .85); g("lidL.squint", .62); g("lidR.squint", .62); g("lidL.close", .2 + .2 * voice); g("lidR.close", .2 + .2 * voice); g("mouth.width", .2 * voice); g("mouth.teeth", .4); g("browL.bend", .22); g("browR.bend", .22); g("browL.inner", .14); g("browR.inner", .14)
    return [(k, v, "add") for k, v in out.items()]


def profile(a, tex):
    """Per-skin profile: assets/face_profiles/<skin>.json, then actor `faceProfile`, over sampled defaults."""
    name = Path(a["skin"]).stem; f = ROOT / "assets/face_profiles" / (name + ".json"); pr = dict(DEFAULT); pr.update(json.loads(f.read_text()) if f.exists() else {}); pr.update(a.get("faceProfile") or {}); face = tex[8:16, 8:16].copy(); px = lambda x, y: tuple(int(v) for v in face[int(clamp(7 - y, 0, 7)), int(clamp(x + 4, 0, 7))][:3])
    y0, y1 = pr["eyeY"]; x0, x1 = pr["eyeX"]; low = [px(x, max(0, y0 - 1)) for x in (-1, 0)]; pr.setdefault("skin", [int(v) for v in np.mean(low, 0)]); pr.setdefault("lip", None)
    for q, sg in (("R", -1), ("L", 1)):
        inn, out_ = (x0 if sg > 0 else -x0 - 1), (x1 - 1 if sg > 0 else -x1)
        if pr["iris"] == "outer": inn, out_ = out_, inn
        pr.setdefault("iris" + q, [px(inn, y1 - 1), px(inn, y0)]); pr.setdefault("sclera" + q, px(out_, y0))
    pr.setdefault("brow", px(x0, y1)); pr.setdefault("cheek", px(x1 - 1, max(0, y0 - 1)))
    if sum(pr["brow"]) > sum(pr["skin"]) * .9: pr["brow"] = [60, 40, 30]
    return pr


def prepare(a, tex, folder=None):
    pr = profile(a, tex); a["_face7"] = pr; a["_skin"] = lin(pr["skin"]); a["faceMode"] = a.get("faceMode", (a.get("face7") or {}).get("mode", "pixel") if isinstance(a.get("face7"), dict) else "pixel")
    if pr["clean"]:
        y0, y1 = pr["eyeY"]; x0, x1 = pr["eyeX"]
        for x in [*range(-x1, -x0), *range(x0, x1)]:
            c = 8 + x + 4
            for y in range(y0, y1): tex[8 + 7 - y, c, :3] = pr["skin"]
            if y1 < 7 and pr.get("cleanBrow", True): tex[8 + 7 - y1, c, :3] = tex[8 + 7 - y1 - 1, c, :3]
        for y in pr.get("underHair", []):  # hidden skin row behind the bangs, seen only at steep angles
            tex[8 + 7 - y, 8:16, :3] = tex[8 + 7 - y, 40:48, :3]
        for x, y in pr.get("mouthPixels", []): tex[8 + 7 - y, 12 + x, :3] = pr["skin"]
    return pr


def controls(a, f, b=None):
    """All face values at one time, after layers, locks and safety limits."""
    import properties7
    st = a["_v7"]; n = a["name"]; t = st.time(f"face:{n}", st.time(f"actor:{n}", f)); c = {}
    for k, sp in properties7.FACE.items():
        v = st.value(f"{n}.face.{k}", t, sp[1]); c[k] = float(clamp(v, sp[2], sp[3]))
    g = getattr(b, "gaze", None)
    if g: c["gaze.x"] += (g[0] - c["gaze.x"]) * g[2]; c["gaze.y"] += (g[1] - c["gaze.y"]) * g[2]
    if a.get("blinkRate"):
        per = max(24., 88. / float(a["blinkRate"])); ph = (t + a["_index"] * 17.) % per
        if ph < 5: q = math.sin(ph / 5 * math.pi) ** .6; c["lidL.close"] = max(c["lidL.close"], q); c["lidR.close"] = max(c["lidR.close"], q)
    return c


def rows(a, idx, f, b, p=None, e=None):
    from rig7 import solid
    pr = a["_face7"]; c = controls(a, f, b); o, M = b["head"]; k = b.size["head"] / 16 * pr["scale"]; out = []; z = pr["depth"]; pixel = a["faceMode"] != "articulated"; grp = 600 + idx
    k = k * V(1, 1, 1)
    def B(x, y, dz, w, h, d, col, e_=0., tilt=0., rim=.65, g=0.):
        if w < .012 or h < .012: return
        R = M @ anim.rotation(z=math.radians(tilt)) if tilt else M; out.append(solid(o + M @ (V(x, y, z + dz) * k), V(w, h, d) / 2 * k, R, col, e_, g, grp, rim))
    skin = np.array(a["_skin"]); dark = np.array(lin(pr["brow"])) * .55; y0, y1 = pr["eyeY"]; x0, x1 = pr["eyeX"]; es = c["eyes.scale"]
    # ---- eyes
    for q, sg in (("L", 1), ("R", -1)):
        w, h = (x1 - x0) * es, (y1 - y0) * es; cx, cy = sg * (x0 + x1) / 2, (y0 + y1) / 2; w = min(w, 2 * min(abs(cx) - .12, 3.92 - abs(cx))); h = min(h, 2 * min(cy - .92, 3.75 - cy) if es > 1 else h); L, R_, bot, top = cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2
        B(cx, cy, .02, w, h, .05, lin(pr["sclera" + q]))
        iw = clamp(w * .5 * c["pupil.size"], .2, w * .92); ih = clamp(h * (.5 + .5 * c["pupil.size"]) if c["pupil.size"] < 1 else h, .3, h); room = w - iw
        # Irises rest at the inner edge (Minecraft style). A look slides them toward it; the far eye is already there.
        at = clamp((0. if sg > 0 else 1.) + c["gaze.x"])
        ix = L + room * at + iw / 2; iy = clamp(cy + c["gaze.y"] * h * .28, bot + ih / 2, top - ih / 2) if ih < h - 1e-6 else cy; col = pr["iris" + q]; gl = c["iris.glow"]; shift = c["gaze.y"] * h * .2
        B(ix, (iy + ih / 2 + cy + shift) / 2, .05, iw, max(.02, iy + ih / 2 - cy - shift), .05, lin(col[0]), gl); B(ix, (iy - ih / 2 + cy + shift) / 2, .05, iw, max(.02, cy + shift - iy + ih / 2), .05, lin(col[1]), gl * .8)
        if not pixel: B(ix, iy + shift, .08, iw * .46, ih * .42, .05, (.006, .005, .008))
        if c["catchlight"] > .05: B(ix - iw * .22, clamp(cy + h * .24 + shift, bot + .15, top - .16), .11, .3 * min(1, w / 2), .3 * min(1, w / 2), .05, (.95, .97, 1), .35 * c["catchlight"])
        up = clamp(c[f"lid{q}.close"]); lo = clamp(c[f"lid{q}.squint"] * .36 + .08 * c["cheek"]); up = min(up, 1 - lo) if up < .97 else 1.; lid = skin * (.90, .84, .82)
        if up > .02: hh = up * h; B(cx, top - hh / 2, .15, w + .03, hh, .06, lid); B(cx, max(bot + .09, top - hh), .19, w + .05, .2, .05, dark * .8)
        if lo > .02 and up < .98: hh = lo * h; B(cx, bot + hh / 2 - .01, .15, w + .03, hh, .06, skin * (.97, .9, .88))
    # ---- brows
    zb = pr["browDepth"] - z; n = 3 if pixel else 5
    for q, sg in (("L", 1), ("R", -1)):
        ln = (x1 - x0 + .08) * (1 - c[f"brow{q}.compress"]) * c[f"brow{q}.scale"]; xi = x0 + c["brow.separation"] - .04; th = .44 * c[f"brow{q}.scale"]; Y = lambda u: pr["browY"] + c[f"brow{q}.inner"] * (1 - u) + c[f"brow{q}.outer"] * u + c[f"brow{q}.bend"] * 4 * u * (1 - u) * .7 + math.tan(math.radians(c[f"brow{q}.angle"])) * (u - .5) * ln
        for i in range(n):
            u0, u1 = i / n, (i + 1) / n; ya, yb = Y(u0), Y(u1); tilt = 0 if pixel else math.degrees(math.atan2(yb - ya, ln / n)) * sg; B(sg * (xi + ln * (u0 + u1) / 2), clamp((ya + yb) / 2, 2.7, 6.5), zb + .004 * i, ln / n * (1.08 if pixel else 1.16 / max(.5, math.cos(math.radians(tilt)))), th * (1 - .22 * (i == n - 1)), .09, dark, tilt=tilt)
    # ---- cheeks
    for q, sg in (("L", 1), ("R", -1)):
        ch = c["cheek"]
        if ch > .04 or c["blush"] > .04: B(sg * 2.55, .74 + .16 * ch, .015 + .05 * ch, 1.7, .5 + .28 * ch, .05, skin * (1, .93 - .05 * ch, .9 - .06 * ch) if c["blush"] <= .04 else skin * (1 - c["blush"] * .5) + np.array((.8, .16, .16)) * c["blush"] * .5)
    # ---- mouth: columns under two lip curves, so corners, asymmetry and rounding share one shape
    mx, my = pr["mouth"]; mx += c["mouth.x"]; my += c["mouth.y"]; ms = c["mouth.scale"]; rd = c["mouth.round"]; pr_ = c["mouth.press"]; op = c["jaw.open"] * (1 - pr_); W = pr["mouthWidth"] * c["mouth.width"] * (1 - .4 * rd) * ms * (1 - .06 * pr_); H = op * (1.38 + .12 * rd) * ms; N = 7 if pixel else 13; drop = op * .86 * ms; js = c["jaw.rotate"] / 14 * .28; line = np.array(lin(pr["lip"])) * .62 if pr["lip"] else skin * (.22, .085, .07)
    if op > .015:  # the jaw is a real part with depth: it follows the lower lip and closes flush with the chin
        B(js * op, (.30 - drop) / 2 - .01, -.62, 4.5, max(.05, .30 + drop), 1.36, skin * (.96, .9, .88))
    for i in range(N):
        u = (i + .5) / N * 2 - 1; q = abs(u); cn = c["mouth.cornerL"] if u > 0 else c["mouth.cornerR"]; mean = (c["mouth.cornerL"] + c["mouth.cornerR"]) / 2; lift = .40 * ms * cn * q ** 1.7 - .07 * mean; bow = math.sqrt(max(0, 1 - q ** (2 + 1.2 * (1 - rd)))); cw = W / N * 1.07; x = mx + u * W / 2; yy = my + lift; t_ = min(yy + H * .34 * bow, y0 - .03 + .0); b_ = yy - H * .66 * bow - js * u * op * .5; xb = x + js * op * (.5)
        hh = t_ - b_; lw = .13 * ms * (1 + .25 * pr_)
        if hh > .05:
            cxm = (x + xb) / 2; B(cxm, (t_ + b_) / 2, .06, cw, hh, .05, (.040, .007, .010))
            te = min(hh * .36, .30 * ms * c["mouth.teeth"] * min(1, op * 2.6)) * (bow ** .4)
            if te > .03 and q < .86: B(x, t_ - te / 2 - .03, .09, cw * (.93 if pixel else 1), te, .05, (.80, .77, .70))
            lt = min(hh * .3, .2 * ms * c["mouth.lowerTeeth"]) * bow
            if lt > .03 and q < .8: B(xb, b_ + lt / 2 + .03, .09, cw * .93, lt, .05, (.70, .67, .60))
            tg = min(hh * .72, (.10 + .34 * c["mouth.tongue"]) * hh * bow)
            if tg > .03 and q < .72 and lt <= .03: B(xb, b_ + tg / 2 + .02, .085, cw, tg, .05, (.42, .075, .07))
            B(x, t_ + lw * .2, .125, cw, lw * .72, .05, line * 1.25); B(xb, b_ - lw * .15, .125, cw, lw, .06, line * 1.7)
            if c["mouth.bite"] > .3 and q < .7: B(x, b_ + .06, .15, cw * .93, .2 * ms, .05, (.80, .77, .70))
        else: B(x, yy, .10, cw, lw * (1.15 if q < .7 else .9), .05, line)
    return out
