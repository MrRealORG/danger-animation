"""Danger 7 • event effects: directional impulses, art-directed glitches, ink impact frames, overlays.

Impulses move the camera inside each shutter sample. Every graphic pass runs once, AFTER temporal
sampling and grading, so two opposite ink frames can never average into gray.
Durations are source frames, so a 2-frame hit is 2 frames at 30 fps and 4 at 60 fps.
"""
import ctypes as C, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from timeline7 import clamp, smooth, noise
V = lambda *v: np.array(v, float)
# translation (blocks), yaw/pitch/roll (fraction of fov), fov kick, frequency (cycles/frame), decay (frames)
SHAKES = dict(directed=dict(yaw=.8, pitch=.5, roll=.25, fov=0, push=.06, freq=.17), punch=dict(yaw=.9, pitch=.35, roll=.35, fov=-.05, push=.10, freq=.2), recoil=dict(yaw=.15, pitch=1, roll=.1, fov=.03, push=-.14, freq=.12),
    explosion=dict(yaw=.8, pitch=.9, roll=.8, fov=.10, push=-.16, freq=.23), slam=dict(yaw=.12, pitch=1.2, roll=.2, fov=.04, push=0, freq=.18), landing=dict(yaw=.1, pitch=1., roll=.15, fov=.05, push=0, freq=.13),
    flight=dict(yaw=.35, pitch=.4, roll=.6, fov=.02, push=.02, freq=.31, noise=True), whip=dict(yaw=1.3, pitch=.1, roll=.5, fov=.02, push=0, freq=.1), handheld=dict(yaw=.3, pitch=.3, roll=.15, fov=0, push=.01, freq=.045, noise=True))
IMPACTS = ("ink_white", "ink_inverse", "split", "contour", "eyes")
GLITCHES = ("slice", "rgb", "blocks", "scan", "strips", "echo", "skip")
OVERLAYS = ("shockring", "speedlines", "streaks", "slash", "wedge")


def _layer(kind, dt=0, **k): return dict(kind=kind, dt=dt, **k)
RECIPES = {
    "punch_contact": [_layer("impact", style="ink_white", duration=1), _layer("shake", 0, type="punch", strength=.45, decay=7), _layer("overlay", 1, type="shockring", duration=6, radius=1.1)],
    "sword_hit": [_layer("impact", style="split", duration=2, slash=True), _layer("shake", 0, type="directed", strength=.4, decay=8), _layer("overlay", 2, type="slash", duration=4)],
    "finishing_hit": [_layer("impact", 0, style="ink_white", duration=2, wedge=True), _layer("impact", 2, style="ink_inverse", duration=1, ring=True), _layer("shake", 0, type="punch", strength=.8, decay=9, duration=20), _layer("overlay", 3, type="shockring", duration=8, radius=2.2)],
    "flight_launch": [_layer("overlay", 0, type="shockring", duration=10, radius=3, flat=True), _layer("shake", 0, type="slam", strength=.6, decay=8), _layer("overlay", 2, type="speedlines", duration=16)],
    "dash": [_layer("overlay", 0, type="streaks", duration=8), _layer("shake", 0, type="whip", strength=.2, decay=5)],
    "near_miss": [_layer("shake", 0, type="whip", strength=.35, decay=6), _layer("overlay", 0, type="streaks", duration=5)],
    "transformation": [_layer("impact", 0, style="ink_inverse", duration=2, wedge=True), _layer("shake", 0, type="explosion", strength=.5, decay=12), _layer("overlay", 2, type="shockring", duration=12, radius=3)],
    "landing": [_layer("shake", 0, type="landing", strength=.7, decay=7), _layer("overlay", 0, type="shockring", duration=9, radius=2.4, flat=True)],
}


def prepare(st):
    """Resolve contact triggers once. Each event fires on the first verified crossing, then respects its cooldown."""
    out = []
    for ev in st.events:
        w = ev.get("when")
        if not w: out.append(ev); continue
        a, b = w["contact"]; lo, hi = w.get("range", [0, st.p["shots"][-1]["range"][1]]); last = -1e9; was = False; f = lo
        while f < hi:
            near = np.linalg.norm(st.point(a, f) - st.point(b, f)) <= w.get("within", .2)
            if near and not was and f - last >= ev.get("cooldown", 12): out.append({**ev, "t": f}); last = f
            if near and w.get("once", True): break
            was = near; f += .5
    st.events = sorted(out, key=lambda e: e["t"])


def _active(st, f, kind):
    f = st.time("effects", f)
    for i, ev in enumerate(st.events):
        for j, L in enumerate(ev["layers"]):
            if L["kind"] == kind:
                d = f - ev["t"] - L.get("dt", 0); yield d, ev, L, i * 31 + j + int(L.get("seed", ev.get("seed", 0))) * 101


def impulse(st, f, fov):
    """Sum of camera impulses, capped as a stack, and exactly zero once every impulse has finished."""
    tot = dict(x=0., y=0., z=0., yaw=0., pitch=0., roll=0., fov=0., protect=False); on = False; cap = st.v.get("shakeCap", .06); master = st.value("camera.shake", f, 1.) * (.3 if st.v.get("reducedShake") else 1)
    for d, ev, L, seed in _active(st, f, "shake"):
        s = {**SHAKES[L.get("type", "directed")], **{k: L[k] for k in ("yaw", "pitch", "roll", "fov", "push", "freq", "noise") if k in L}}; dec = L.get("decay", 8); dur = L.get("duration", dec * 3.2)
        if not 0 <= d < dur: continue
        on = True; at = L.get("attack", .6); env = smooth(d / at if at else 1) * math.exp(-d / dec * 1.6) * smooth((dur - d) / min(4, dur * .3)); env = 1 * smooth(min(1, d / 6)) * smooth((dur - d) / 6) if s.get("noise") else env
        dist = 1.
        if L.get("falloff"): c = st.p["_cam_eye"] if "_cam_eye" in st.p else None; dist = 1 / (1 + (np.linalg.norm(st.point(ev["target"], f) - c) / L["falloff"]) ** 2) if c is not None and ev.get("target") else 1.
        a = L.get("strength", .5) * env * dist * master; ph = L.get("phase", 0.) * 2 * math.pi; dx, dy = L.get("direction", (1, .35)); n = math.hypot(dx, dy) or 1; dx, dy = dx / n, dy / n
        wave = lambda k, off: noise(d * s["freq"] * 2.6, seed + k, "shake") if s.get("noise") else math.cos(2 * math.pi * s["freq"] * (1 + .13 * k) * d + ph + off)
        tot["yaw"] += a * .075 * fov * s["yaw"] * dx * wave(0, 0); tot["pitch"] += a * .075 * fov * s["pitch"] * (dy if s["yaw"] > .5 else -1) * wave(1, 0); tot["roll"] += a * 5.5 * s["roll"] * wave(2, .5); tot["fov"] += a * fov * s["fov"] * wave(3, 0)
        tot["z"] += a * s["push"] * wave(4, 0); tot["x"] += a * .04 * dx * wave(5, 0); tot["protect"] = tot["protect"] or bool(L.get("lockTarget", True))
    if not on: return None
    m = math.hypot(tot["yaw"], tot["pitch"]); lim = cap * fov
    if m > lim: tot["yaw"] *= lim / m; tot["pitch"] *= lim / m
    tot["roll"] = clamp(tot["roll"], -9, 9); return tot


def skip_time(st, f):
    for d, ev, L, _ in _active(st, f, "glitch"):
        if L.get("type") == "skip" and 0 <= d < L.get("duration", 4): n = L.get("hold", 2); return f - d % n
    return f


def matte(e, rig, depth, view, groups):
    pc = np.ascontiguousarray(rig[np.isin(rig[:, 26], groups)], np.float32); h, w = depth.shape; m = np.zeros((h, w), np.uint8)
    if not len(pc): return m
    P = C.c_void_p; I = C.c_int; e.subject_matte.argtypes = [P, I, P, I, I, P, P]; e.subject_matte.restype = None; e.subject_matte(pc.ctypes.data, len(pc), view.ctypes.data, w, h, depth.ctypes.data, m.ctypes.data); return m


LIMB = {(16, 16): 1, (16, 32): 1, (0, 0): 2, (32, 0): 2, (40, 16): 3, (40, 32): 3, (32, 48): 4, (48, 48): 4, (0, 16): 5, (0, 32): 5, (16, 48): 6, (0, 48): 6}
def contours(e, rig, depth, view, groups):
    """Interior ink from actor IDs, limb IDs and true surface normals. Texture layers never create stray lines."""
    h, w = depth.shape; q = rig[np.isin(rig[:, 26], groups) & (rig[:, 26] < 600)]
    if not len(q): return np.zeros((h, w))
    tags = np.array([(LIMB.get((int(r[15]), int(r[16])), 7) if r[22] >= 0 else 8) + 10 * int(r[26]) for r in q], np.int32); q = np.ascontiguousarray(q, np.float32); idm = np.zeros((h, w), np.int32); n = np.zeros((h, w, 3), np.float32); P = C.c_void_p
    e.part_normals.argtypes = [P, P, C.c_int, P, C.c_int, C.c_int, P, P, P]; e.part_normals.restype = None; e.part_normals(q.ctypes.data, tags.ctypes.data, len(q), view.ctypes.data, w, h, depth.ctypes.data, idm.ctypes.data, n.ctypes.data)
    edge = np.zeros((h, w), bool); s = max(1, round(h / 720))
    for ax in (0, 1):
        j = np.roll(idm, s, ax); both = (idm > 0) & (j > 0); edge |= both & (j != idm); edge |= both & ((n * np.roll(n, s, ax)).sum(2) < .6)
    img = Image.fromarray(edge.astype(np.uint8) * 255)
    if h >= 700: img = img.filter(ImageFilter.MaxFilter(3))
    return np.asarray(img.filter(ImageFilter.GaussianBlur(h / 2200)), float) / 255


def _poly(size, polys, ss=2):
    W, H = size; im = Image.new("L", (W * ss, H * ss)); d = ImageDraw.Draw(im)
    for q in polys: d.polygon([(float(x) * ss, float(y) * ss) for x, y in q], fill=255)
    return np.asarray(im.resize((W, H), Image.Resampling.BOX), float) / 255
def wedges(W, H, c, seed, n=30, inner=.24):
    rng = np.random.default_rng(seed); out = []; R = 1.6 * max(W, H)
    for i in range(n):
        a = (i + rng.uniform(-.38, .38)) / n * 2 * math.pi; r = H * inner * rng.uniform(.8, 1.7); t = rng.uniform(.010, .036); out.append([c + r * V(math.cos(a), math.sin(a)), c + R * V(math.cos(a - t), math.sin(a - t)), c + R * V(math.cos(a + t), math.sin(a + t))])
    return out
def lines(W, H, dirn, seed, n=34, c=None, clear=.16):
    rng = np.random.default_rng(seed); d = V(*dirn[:2]); d = d / (np.linalg.norm(d) or 1); q = V(-d[1], d[0]); out = []; c = V(W / 2, H / 2) if c is None else c
    for i in range(n):
        o = rng.uniform(-.75, .75) * max(W, H)
        if abs(o) < clear * H: continue
        s = rng.uniform(-.9, .2) * W; l = rng.uniform(.35, 1.) * W; t = rng.uniform(.0012, .006) * H; m = c + q * o + d * s; out.append([m, m + d * l * .7 + q * t, m + d * l, m + d * l * .7 - q * t])
    return out
def slash(W, H, c, ang, seed, size=.62, grow=1.):
    rng = np.random.default_rng(seed); d = V(math.cos(ang), math.sin(ang)); q = V(-d[1], d[0]); L = H * size; up, dn = [], []
    for i in range(15): u = i / 14 * 2 - 1; bow = (1 - u * u); jag = rng.uniform(-.008, .008) * H; m = c + d * u * L * grow + q * bow * H * .07; up.append(m + q * (bow ** .8 * H * .030 + jag * bow)); dn.append(m - q * (bow ** .8 * H * .022 - jag * bow))
    return [up + dn[::-1]]
def ring(W, H, c, r, width, squash=1., tilt=0.):
    y, x = np.mgrid[:H, :W]; dx, dy = x - c[0], y - c[1]; k = math.cos(tilt); s = math.sin(tilt); u, v = dx * k + dy * s, (-dx * s + dy * k) / squash; d = np.hypot(u, v); ang = np.arctan2(v, u); w = width * (.65 + .5 * np.abs(np.sin(ang * 1.5 + .7))); return np.clip((w - np.abs(d - r)) / 1.5 + .5, 0, 1)


def composite(p, st, shot, fs, im, ctx):
    """Graphic pass. fs is scene time at the START of the output frame, so cue edges are exact."""
    from camera7 import project
    W, H = im.size; depth, rig, view, cam, roll, e = (ctx[k] for k in ("depth", "rig", "view", "cam", "roll", "e")); a = np.asarray(im).astype(np.float32); eps = 1e-4; red = st.v.get("reducedFlash", False); vis = [x for x in p["actors"] if x.get("name") != ctx["hidden"]]
    def center(ev, fallback=(.5, .48)):
        if ev.get("target"):
            q = project(cam, roll, W, H, st.point(ev["target"], ctx["f"], p))
            if q is not None: return q[:2]
        return V(W * fallback[0], H * fallback[1])
    def groups(names=None):
        g = [k + x["_index"] for x in vis if names is None or x["name"] in names for k in (0, 100, 200, 400, 600)]; return g + ([int(v) for v in np.unique(rig[:, 26]) if 700 <= v < 780] if names is None else [])
    def travel(ev, L):
        if L.get("direction"): return V(L["direction"][0], -L["direction"][1])
        if ev.get("target"):
            q0, q1 = (project(cam, roll, W, H, st.point(ev["target"], max(0, ctx["f"] - k), p)) for k in (1.5, 0))
            if q0 is not None and q1 is not None and np.linalg.norm((q1 - q0)[:2]) > H * .002: return (q1 - q0)[:2]
        return V(1, -.35)
    def away(ev):
        """Travel mostly along the view axis reads as radial streaks, not parallel ones."""
        if not ev.get("target"): return False
        v = st.point(ev["target"], ctx["f"], p) - st.point(ev["target"], max(0, ctx["f"] - 1.5), p); fw = cam[3:6] - cam[:3]; n = np.linalg.norm(v); return n > 1e-3 and abs(v @ fw) / n / np.linalg.norm(fw) > .7
    def faces():
        y, x = np.ogrid[:H, :W]; m = np.zeros((H, W), np.float32)
        for q in vis:
            if not q.get("from", 0) <= ctx["f"] < q.get("until", 1e9): continue
            o, _ = st.frame(q["name"] + ".head", ctx["f"], p); c = project(cam, roll, W, H, o)
            if c is not None: r = .36 * float(q.get("scale", 1)) * st_scale(st, q, ctx["f"]) * H / (2 * math.tan(math.radians(cam[6]) / 2)) / c[2]; m = np.maximum(m, np.clip((r - np.hypot(x - c[0], y - c[1])) / max(2, r * .15) + 1, 0, 1).astype(np.float32))
        return m[..., None]
    # 1. ink. The last matching cue wins; it replaces the picture, it never blends with another ink frame
    cue = [q for q in _active(st, fs + eps, "impact") if 0 <= q[0] < q[2].get("duration", 1)]
    if cue:
        d, ev, L, seed = cue[-1]; style = L.get("style", "ink_white")
        if not (red and style != "ink_white"):
            m = matte(e, rig, depth, view, groups(L.get("actors"))); c = center(ev); fg = np.asarray(Image.fromarray(m).filter(ImageFilter.MedianFilter(3)).filter(ImageFilter.GaussianBlur(H / 1900)), float) / 255; pap = np.ones((H, W)); inv = style == "ink_inverse"
            if style == "contour": fg = fg * 0; 
            art = np.zeros((H, W)); dr = travel(ev, L); ang = math.atan2(dr[1], dr[0])
            if L.get("wedge") or style in ("ink_white", "ink_inverse") and L.get("wedge", True) and not L.get("lines"): art = np.maximum(art, _poly((W, H), wedges(W, H, c, seed)))
            if L.get("lines") == "travel": art = np.maximum(art, _poly((W, H), lines(W, H, dr, seed, c=c)))
            pap = pap * (1 - art * (1 - fg)); ink = pap * (1 - fg)
            if style == "split": y, x = np.mgrid[:H, :W]; side = np.clip(((x - c[0]) * -math.sin(ang) + (y - c[1]) * math.cos(ang)) / 1.5 + .5, 0, 1); ink = ink * (1 - side) + (1 - ink) * side
            if L.get("ring") or style == "ink_inverse" and L.get("ring", True): r = ring(W, H, c, H * (.20 + .06 * d), H * .012) * (1 - fg); ink = ink * (1 - r) + (1 - ink) * r
            if L.get("slash") or style == "split": r = _poly((W, H), slash(W, H, c, ang, seed)); ink = ink * (1 - r) + (1 - ink) * r
            line = contours(e, rig, depth, view, groups(L.get("actors"))); body = 1 - fg if style != "contour" else np.ones((H, W))
            here = np.clip(1 - ink, 0, 1) if style == "split" else None; tgt = 1. if style != "contour" else 0.
            if style == "split": ink = ink * (1 - line) + here * line
            else: ink = ink * (1 - line) + tgt * line
            for q in vis: ink = eyes(st, p, q, ctx, W, H, ink, tgt if style != "split" else None)
            if inv: ink = 1 - ink
            lo, hi = (6, 248) if not red else (14, 118); g = lo + (hi - lo) * np.clip(ink, 0, 1); a = np.repeat(g[..., None], 3, 2).astype(np.float32)
    # 2. overlays live in color frames only, so an ink frame stays pure
    else:
        for d, ev, L, seed in _active(st, fs + eps, "overlay"):
            n = L.get("duration", 8)
            if not 0 <= d < n: continue
            u = d / n; ty = L["type"]; c = center(ev); al = (1 - u) ** 1.3 * L.get("strength", .8); col = np.array(L.get("color", (255, 250, 240)), np.float32)
            m = matte(e, rig, depth, view, groups()) / 255. if L.get("behind", True) else np.zeros((H, W))
            if ty == "shockring":
                q = project(cam, roll, W, H, st.point(ev["target"], ev["t"], p)) if ev.get("target") else V(*c, 4.)
                if q is None: continue
                r = L.get("radius", 1.5) * (1 - (1 - u) ** 2.4) * H / (2 * math.tan(math.radians(cam[6]) / 2)) / q[2]; sq = L.get("squash", max(.12, abs(math.sin(math.atan2(cam[1] - cam[4], np.linalg.norm((cam[3:6] - cam[:3])[[0, 2]]))))) if L.get("flat") else 1.); k = ring(W, H, q[:2], r, max(1.5, H * .022 * (1 - u)), sq)
            elif ty == "speedlines": k = _poly((W, H), wedges(W, H, c, seed + int(d) // 2, 34, .40))
            elif ty == "wedge": k = _poly((W, H), wedges(W, H, c, seed))
            elif ty == "streaks": k = _poly((W, H), wedges(W, H, c, seed + int(d) // 2, 38, .42) if away(ev) else lines(W, H, travel(ev, L), seed + int(d) // 2, 40, c, .12))
            else: dr = travel(ev, L); k = _poly((W, H), slash(W, H, c, math.atan2(dr[1], dr[0]), seed, grow=smooth(min(1, (u + .25) * 2)))); m = m * 0
            k = (k * al * (1 - m))[..., None]; a = a + (col - a) * k
    # 3. signal damage with clamped sampling: nothing wraps around an edge
    for d, ev, L, seed in _active(st, fs + eps, "glitch"):
        n = L.get("duration", 3)
        if 0 <= d < n and L.get("type") != "skip": a = glitch(a, L, d, seed, faces() if L.get("protectFace", True) else None, p, st, ev, ctx)
    return Image.fromarray(np.clip(a + .5, 0, 255).astype(np.uint8))


def st_scale(st, a, f):
    v = st.value(a["name"] + ".scale", f, 1.); w = st.value(a["name"] + ".head.scale", f, 1.); return float(np.max(v)) * float(np.max(w))


def eyes(st, p, q, ctx, W, H, ink, tgt):
    from camera7 import project
    f = ctx["f"]
    if not q.get("from", 0) <= f < q.get("until", 1e9): return ink
    import animations as anim
    b, s, _ = anim.skeleton(q, f, p); o, M = b["head"]; cam = ctx["cam"]
    k = b.size["head"] / 16 if getattr(b, "size", None) else np.ones(3) * s; fw = cam[:3] - o
    if M[:, 2] @ fw / np.linalg.norm(fw) < .15: return ink
    pol = []
    for sg in (-1, 1):
        pts = [project(cam, ctx["roll"], W, H, o + M @ (V(sg * x, y, 4.12) * k)) for x, y in ((1., 1.2), (3., 1.45), (3., 2.5), (1., 1.95))]
        if any(v is None for v in pts): return ink
        c = np.mean(pts, 0); ix, iy = int(clamp(c[0], 0, W - 1)), int(clamp(c[1], 0, H - 1))
        if ctx["depth"][iy, ix] < c[2] - .22: continue
        pol.append([v[:2] for v in pts])
    if not pol: return ink
    r = _poly((W, H), pol); return ink * (1 - r) + (tgt if tgt is not None else 1 - ink) * r


def glitch(a, L, d, seed, face, p, st, ev, ctx):
    H, W = a.shape[:2]; I = L.get("intensity", .4); step = int(d / L.get("hold", 1)); rng = np.random.default_rng(seed * 977 + step); src = a; ty = L.get("type", "slice"); amp = L.get("amplitude", .11) * I * W; out = a.copy(); xs = np.arange(W)
    if ty in ("slice", "strips", "echo", "rgb"):
        other = _still(p, ctx, max(0, ev["t"] - (L.get("back", 3) if ty == "echo" else 0))) if ty in ("strips", "echo") else None
        n = L.get("slices", max(3, int(4 + 9 * I)))
        for _ in range(n):
            h = int(H * rng.uniform(.008, .055)); y = int(rng.uniform(0, H - h)); dx = rng.choice([-1, 1]) * rng.uniform(.35, 1) * amp; idx = np.clip(xs - int(dx), 0, W - 1); s = (other if other is not None else src)[y:y + h][:, idx]
            if ty == "rgb" or rng.random() < L.get("rgb", .35): k = max(1, int(abs(dx) * .35)); s = np.stack([(other if other is not None else src)[y:y + h][:, np.clip(xs - int(dx) + o, 0, W - 1), c] for c, o in enumerate((k, 0, -k))], 2)
            out[y:y + h] = s
    elif ty == "blocks":
        g = max(8, H // 45)
        for _ in range(int(6 + 26 * I)): x, y = int(rng.integers(0, W // g)) * g, int(rng.integers(0, H // g)) * g; w, h = g * int(rng.integers(1, 6)), g * int(rng.integers(1, 3)); sx = int(clamp(x + rng.uniform(-1, 1) * amp * 2, 0, max(0, W - w))); q = src[y:y + h, sx:sx + w]; t = out[y:y + h, x:x + w]; k = min(q.shape[1], t.shape[1]); t[:, :k] = np.round(q[:, :k] / 42) * 42
    elif ty == "scan":
        for _ in range(int(2 + 5 * I)): y = int(rng.uniform(0, H)); h = max(1, int(H * .004)); out[y:y + h] = out[y:y + h] * .25
    return out if face is None else out * (1 - face) + src * face


def _still(p, ctx, f):
    """Held picture for frozen strips and interrupted echoes. Rendered from the exact earlier time, so seeking is safe."""
    st = p["_v7"]; key = ("still", round(f, 3), p["render"]["width"], p["render"]["height"])
    if key not in st.cache:
        import hdr
        ratio = p["fps"] / p["render"].get("fps", p["fps"]); r = dict(p["render"]); p["render"].update(samples=1); p["_nofx"] = True
        try: st.cache[key] = np.asarray(hdr.evaluate(p, ctx["pixels"], ctx["h"], f / ratio)).astype(np.float32)
        finally: p["render"].clear(); p["render"].update(r); p.pop("_nofx")
    return st.cache[key]
