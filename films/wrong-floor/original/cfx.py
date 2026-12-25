"""Deterministic HDR effects. Frame indices use source FPS, even on a retimed shot."""

import ctypes as C
import math
import numpy as np
from PIL import Image, ImageFilter
import animations as anim

# Brow angle, brow lift, mouth opening, tear length, emissive pupils
EMOTIONS = {
    "neutral": (0, 0, 0, 0, 0),
    "shock": (-4, 0.72, 0.82, 0, 0),
    "grief": (-20, 0.16, 0.3, 1, 0),
    "focus": (12, -0.16, 0.08, 0, 0),
    "rage": (24, -0.26, 0.48, 0, 5),
    "awake": (7, 0.2, 0.04, 0, 9),
}
PRESETS = (
    "aftershock",
    "silhouette",
    "aura",
    "split",
    "punch",
    "mono",
    "echo",
    "speed",
    "flare",
    "glitch",
)


def prepare(p):
    actors = {a["name"]: a for a in p["actors"]}
    for a in actors.values():
        a["_fps"] = p["fps"]
        keys = a.get("emotions", [])
        if keys:
            if any(k[1] not in EMOTIONS for k in keys):
                raise ValueError("Unknown emotion on " + a["name"])
            if any(b[0] <= a0[0] for a0, b in zip(keys, keys[1:])):
                raise ValueError("Emotion keys must increase")
            a["_mood"] = [[at, *EMOTIONS[name]] for at, name in keys]
    for cue in p.get("cfx", []):
        kind = cue["preset"]
        if kind not in PRESETS:
            raise ValueError("Unknown CFX preset " + kind)
        if cue["end"] <= cue["start"]:
            raise ValueError("Empty effect range")
        if (
            kind in ("aftershock", "silhouette", "aura", "echo")
            and cue.get("actor") not in actors
        ):
            raise ValueError("Character CFX requires a named player actor")
    for q in p.get("fractures", []):
        if not 1 <= q.get("count", 32) <= 256:
            raise ValueError("Use 1 to 256 fragments")
        if q.get("remove", True):
            p["world"].setdefault("operations", []).append(
                dict(op="break", at=q["at"], frame=q["frame"])
            )


def accessories(a, b, s, idx, f):
    # Sample past acceleration at a fixed rate. Solve each chain from scratch so seeking is exact.
    rows = []
    fps = a["_fps"]
    for key, bone, attach, n, width, base in [
        ("hair", "head", [0, 6, -4.8], 7, 4.3, [0.034, 0.02, 0.046]),
        ("cloth", "torso", [0, 11, -2.9], 8, 4.8, [0.03, 0.09, 0.15]),
    ]:
        if not a.get(key):
            continue
        opts = a[key] if isinstance(a[key], dict) else {}
        root, T = b[bone]
        o = root + T @ (np.array(attach) * s)
        angles = np.array([0.18, 0.0])
        vel = np.zeros(2)
        for j in range(14, -1, -1):
            tick = f - j * fps / 30
            pos = lambda df: anim.track(a["position"], tick + df * fps / 30)
            acc = T.T @ (pos(1) - 2 * pos(0) + pos(-1)) * 900
            wind = opts.get("wind", 0.35)
            force = np.array(
                [
                    0.15
                    + wind * (0.53 + 0.21 * math.sin(tick / fps * 6))
                    + 0.022 * acc[2],
                    -0.021 * acc[0],
                ]
            )
            vel += ((force - angles) * 75 - 11 * vel) / 30
            angles = np.clip(angles + vel / 30, [-0.2, -0.8], [1.42, 0.8])
        for i in range(n):
            u = (i + 1) / n
            wobble = math.sin(6.4 * f / fps - 3 * u) * 0.09
            M = T @ anim.rotation(
                x=max(0.03, (angles[0] + wobble) * u), z=(angles[1] + wobble) * u
            )
            length = (2.15 if key == "hair" else 2.45) * s
            end = o + M @ [0, -length, 0]
            tint = np.array(opts.get("color", base)) * (1 + 0.32 * u)
            if key == "cloth" and i == n - 1:
                tint = opts.get("trim", [0.8, 0.13, 0.04])
            rows.append(
                anim.plain(
                    (end + o) / 2,
                    np.array(
                        [
                            width
                            * s
                            * (1 - 0.18 * u if key == "hair" else 1 + 0.2 * u),
                            length * 0.53,
                            0.36 * s,
                        ]
                    ),
                    M,
                    tint,
                    group=600 + idx,
                )
            )
            o = end
    if "_mood" not in a:
        return rows
    angle, lift, gap, tear, energy = anim.track(a["_mood"], f)
    o, R = b["head"]
    y = a.get("eyeLine", 2.0)

    def part(x, y, w, h, color, tilt=0, emit=0):
        rows.append(
            anim.plain(
                o + R @ (np.array([x, y, 4.58]) * s),
                np.array([w, h, 0.06]) * s,
                R @ anim.rotation(z=math.radians(tilt)),
                color,
                emit,
                group=600 + idx,
            )
        )

    dark = [0.016, 0.006, 0.012]
    for side in (-1, 1):
        x = side * 2
        part(x, y + 1.36 + lift, 1.02, 0.13, dark, angle * side)
        if tear > 0.01:
            part(
                x + 0.42 * side,
                y - 0.79 - 0.52 * tear,
                0.13,
                0.52 * tear,
                [0.28, 0.68, 0.95],
                emit=0.38,
            )
        if energy > 0.01:
            part(x, y, 1.01, 1.01, a.get("eyeColor", [1, 0.09, 0.016]), emit=energy)
    part(0, 0.51, 0.62, 0.065 + gap * 0.34, dark)
    return rows


def debris(p, f):
    """Ballistic fragments, gravity, spin and inelastic bounces on a ground plane."""
    out = []
    for j, q in enumerate(p["fractures"]):
        t = (f - q["frame"]) / p["fps"]
        life = q.get("life", 1.8)
        if not 0 <= t < life:
            continue
        rng = np.random.default_rng(q.get("seed", 730 + j))
        for _ in range(q.get("count", 32)):
            r = rng.uniform(0.036, 0.15)
            half = r * np.array([1, 0.74, 1]) * min(1, (life - t) * 4)
            o = np.array(q["at"]) + rng.uniform(0.12, 0.88, 3)
            v = (o - 0.5 - q["at"]) * q.get("power", 9)
            v[1] = abs(v[1]) + rng.uniform(1, 4)
            spin = rng.uniform(-8, 8, 3)
            tint = rng.uniform(0.55, 1.15) * np.array(
                q.get("color", [0.26, 0.21, 0.15])
            )
            floor = q.get("floor", 1) + r
            g = 18
            left = t
            for bounce in range(5):
                dt = (v[1] + math.sqrt(v[1] ** 2 + 2 * g * max(0, o[1] - floor))) / g
                step = min(dt, left)
                o += v * step
                o[1] -= 0.5 * g * step**2
                if left < dt:
                    break
                left -= dt
                o[1] = floor
                v[1] = (g * dt - v[1]) * 0.39
                v[[0, 2]] *= 0.61
            out.append(
                anim.plain(
                    o,
                    half,
                    anim.rotation(*(spin * (t - left if bounce == 4 else t))),
                    tint,
                    group=900 + j,
                )
            )
    return out


def matte(e, rig, depth, view, idx):
    pieces = np.ascontiguousarray(
        rig[np.isin(rig[:, 26], [idx, 100 + idx, 200 + idx, 400 + idx, 600 + idx])],
        np.float32,
    )
    h, w = depth.shape
    mask = np.zeros((h, w), np.uint8)
    ptr = C.c_void_p
    integer = C.c_int
    e.subject_matte.argtypes = [ptr, integer, ptr, integer, integer, ptr, ptr]
    e.subject_matte.restype = None
    e.subject_matte(
        pieces.ctypes.data,
        len(pieces),
        view.ctypes.data,
        w,
        h,
        depth.ctypes.data,
        mask.ctypes.data,
    )
    return Image.fromarray(mask)


def composite(p, f, img, depth, view, rig, post, e):
    import hdr

    masks = {}
    h, w = depth.shape
    for q in p["cfx"]:
        if not q["start"] <= f < q["end"]:
            continue
        kind = q["preset"]
        power = hdr.value(q.get("power", 1.0), f)
        color = np.array(q.get("color", [1, 0.049, 0.012]), np.float32)
        if kind in ("aftershock", "silhouette", "aura", "echo"):
            name = q["actor"]
            idx = next(i for i, a in enumerate(p["actors"]) if a["name"] == name)
            if idx not in masks:
                masks[idx] = matte(e, rig, depth, view, idx)
            im = masks[idx]
            mask = np.asarray(im, dtype=np.float32) / 255
            if not mask.any():
                continue
            if kind == "silhouette":
                img[:] = np.where(mask[:, :, None] > 0, 0.001, 3.6)
                post.update(bloom=0, grain=0, aberration=0, vignette=0, saturation=0)
                continue
            if kind == "echo":
                for k in range(1, 4):
                    d = round(w * q.get("offset", 0.03) * k)
                    if 0 < abs(d) < w:
                        shifted = np.roll(mask, d, axis=1)
                        if d > 0:
                            shifted[:, :d] = 0
                        else:
                            shifted[:, d:] = 0
                        img += ((1 - mask) * shifted * power / (k + 1))[
                            :, :, None
                        ] * color
                continue
            blur = (
                lambda radius: np.asarray(
                    im.filter(ImageFilter.GaussianBlur(radius)), dtype=np.float32
                )
                / 255
            )
            edge = blur(max(1, h * 0.006))
            halo = blur(h * 0.048)
            if kind == "aftershock":
                img *= (
                    1
                    - (mask * min(0.92, 0.89 * power) * (img.max(2) < 2.4))[:, :, None]
                )
                post["streak"] = 0.4 * power
            y, x = np.ogrid[:h, :w]
            turbulence = (
                1
                + 0.24 * np.sin(74 * x / w + 5 * np.sin(28 * y / h + f * 0.64))
                + 0.18 * np.sin(y / h * 46 + f * 0.45)
            )
            heat = (
                np.abs(mask - edge) * 14 + halo * (1 - mask) * 4.8 * turbulence
            ) * power
            img += heat[:, :, None] * color
        elif kind == "mono":
            post["saturation"] = 0
        elif kind == "punch":
            post.update(zoom=power, aberration=0.009 * power)
        elif kind == "split":
            post["aberration"] = 0.026 * power
        elif kind == "glitch":
            post["glitch"] = power
        elif kind == "flare":
            post.update(whiteout=power, whiteoutColor=color.tolist(), streak=power)
        elif kind == "speed":
            y, x = np.ogrid[:h, :w]
            u = (x - w / 2) / w
            v = (y - h / 2) / h
            phi = np.arctan2(v, u)
            r = np.hypot(u, v)
            streams = np.maximum(0, np.cos(157 * phi + 11 * np.sin(13 * phi))) ** 18
            img += (
                streams
                * np.clip((r - 0.28 + 0.06 * np.cos(47 * phi + f)) * 5, 0, 1)
                * power
            )[:, :, None] * color


def character(actor, root):
    """Resolve a bundled character without making the scene depend on its location."""
    if "character" not in actor:
        return actor
    name = actor["character"]
    if name not in ("Mira", "GamerGG19"):
        raise ValueError("Unknown character " + name)
    base = dict(
        name=name,
        skin=str(root / "assets" / "skins" / "danger" / (name + ".png")),
        arms="slim" if name == "Mira" else "classic",
        position=[[0, 0, 1, 0]],
    )
    if name == "Mira":
        base["hair"] = {"wind": 0.45}
    return base | actor
