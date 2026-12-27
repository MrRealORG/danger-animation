"""Danger Animation v6.0 • Deterministic HDR Effects, 16 Facial Emotions, Verlet Hair/Cloth Physics,
Multi-Tier Voxel Destruction Physics, and 28 Video-Editing / Action VFX Presets."""

import ctypes as C
import math
import numpy as np
from PIL import Image, ImageFilter
import animations as anim
import presets6

# Brow angle, brow lift, mouth opening, tear length, emissive pupils, mouth curve (smirk/frown), cheek blush, sweat, brow asym
EMOTIONS = {
    # v5.0 emotions (6) — 100% preserved
    "neutral":    (0,    0.00, 0.00, 0.0, 0.0,  0.00, 0.0, 0.0, 0.0),
    "shock":      (-4,   0.72, 0.82, 0.0, 0.0, -0.10, 0.0, 0.4, 0.0),
    "grief":      (-20,  0.16, 0.30, 1.0, 0.0, -0.40, 0.0, 0.0, 0.0),
    "focus":      (12,  -0.16, 0.08, 0.0, 0.0,  0.00, 0.0, 0.0, 0.0),
    "rage":       (24,  -0.26, 0.48, 0.0, 5.0, -0.35, 0.0, 0.0, 0.0),
    "awake":      (7,    0.20, 0.04, 0.0, 9.0,  0.15, 0.0, 0.0, 0.0),
    # v6.0 advanced acting emotions (10)
    "relief":     (-10,  0.34, 0.16, 0.25, 0.0,  0.42, 0.25, 0.0, 0.0),
    "smirk":      (8,    0.08, 0.12, 0.0, 0.0,  0.65, 0.0, 0.0, 10.0),
    "fear":       (-18,  0.68, 0.64, 0.2, 0.0, -0.38, 0.0, 0.9, 0.0),
    "determined": (18,  -0.20, 0.14, 0.0, 1.8, -0.12, 0.0, 0.0, 0.0),
    "awe":        (-6,   0.56, 0.52, 0.0, 2.2,  0.12, 0.15, 0.0, 0.0),
    "pain":       (-22, -0.10, 0.60, 0.5, 0.0, -0.50, 0.0, 0.7, 6.0),
    "joy":        (-5,   0.26, 0.36, 0.0, 0.0,  0.75, 0.55, 0.0, 0.0),
    "suspicious": (14,  -0.12, 0.05, 0.0, 0.0, -0.15, 0.0, 0.0, 16.0),
    "exhausted":  (-14, -0.22, 0.32, 0.0, 0.0, -0.22, 0.0, 0.85, 0.0),
    "berserk":    (30,  -0.32, 0.78, 0.0, 13.0, -0.45, 0.0, 0.0, 0.0),
}

ACTOR_PRESETS = ("aftershock", "silhouette", "aura", "echo", "crimson_overdrive", "freeze_echo")

PRESETS = (
    # v5.0 presets (10)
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
    # v6.0 pro VFX & video-editing presets (18)
    "impact_frame",
    "kinetic_blur",
    "anamorphic_flare",
    "halftone_manga",
    "energy_ripple",
    "crimson_overdrive",
    "prism_burn",
    "prism_split",
    "god_rays",
    "rain_lens",
    "ember_storm",
    "vignette_pulse",
    "freeze_echo",
    "flash_cut",
    "film_weave",
    "cyber_scan",
    "time_echo",
    "letterbox_anim",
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

    # Expand v6.0 reusable vfxStack entries at scene or shot level
    for item in p.get("vfxStacks", []):
        c_list, e_list, sh_list = presets6.expand_vfx_stack(
            item["stack"], item["start"], item["end"],
            actor=item.get("actor"), at=item.get("at"), color=item.get("color"),
        )
        p.setdefault("cfx", []).extend(c_list)
        p.setdefault("emitters", []).extend(e_list)
        if sh_list:
            for sh in p.get("shots", []):
                if sh["range"][0] <= item["start"] < sh["range"][1]:
                    sh.setdefault("shake", []).extend(sh_list)
                    break

    for cue in p.get("cfx", []):
        kind = cue["preset"]
        if kind not in PRESETS:
            raise ValueError("Unknown CFX preset " + kind)
        if cue["end"] <= cue["start"]:
            raise ValueError("Empty effect range")
        if kind in ACTOR_PRESETS and cue.get("actor") not in actors:
            raise ValueError("Character CFX requires a named player actor")

    for q in p.get("fractures", []):
        if not 1 <= q.get("count", 32) <= 256:
            raise ValueError("Use 1 to 256 fragments")
        if q.get("remove", True):
            p["world"].setdefault("operations", []).append(
                dict(op="break", at=q["at"], frame=q["frame"])
            )


def _sim_chain(a, T, bone_origin, opts, f, key, n_seg, seg_len, width, base_col, s, idx, strand_off=0.0):
    """Deterministic sub-stepped coupled Verlet-spring chain with wind gusts,
    rotational centrifugal flare, and body-box collision rejection."""
    rows = []
    fps = a["_fps"]
    wind = float(opts.get("wind", 0.35))
    gust = float(opts.get("gust", 0.25))
    stiff = float(opts.get("stiffness", 75.0))
    drag = float(opts.get("drag", 11.0))
    collide = bool(opts.get("collide", True))
    style = opts.get("style", "cloak")

    import clock8
    history = []
    angles = np.array([0.18, strand_off * 0.12])
    vel = np.zeros(2)
    yaw_track = a.get("bodyYaw", [[0, 0]])
    for j in range(16, -1, -1):
        tick = f - j * fps / 30.0
        pos = lambda df: anim.track(a["position"], tick + df * fps / 30.0)
        acc = T.T @ (pos(1) - 2 * pos(0) + pos(-1)) * 900.0
        # Rotational centrifugal flare from bodyYaw angular velocity
        ang_vel = (anim.track(yaw_track, tick + 0.5)[0] - anim.track(yaw_track, tick - 0.5)[0])
        if clock8.turbo:
            history.extend((acc[0],acc[2],ang_vel))
            continue
        centrifugal = min(0.65, abs(ang_vel) * 0.018)
        t_sec = tick / max(1.0, fps)
        gust_wave = 0.53 + 0.21 * math.sin(t_sec * 6.0 + strand_off) + gust * 0.22 * math.sin(t_sec * 13.5 + strand_off * 2.1)
        force = np.array([
            0.15 + wind * gust_wave + 0.022 * acc[2] + centrifugal,
            -0.021 * acc[0] - ang_vel * 0.014 + strand_off * 0.08,
        ])
        vel += ((force - angles) * stiff - drag * vel) / 30.0
        # Collision rejection: prevent hair/cloth from clipping forward into head/torso (x angle >= 0.04)
        min_x = 0.05 if collide else -0.2
        angles = np.clip(angles + vel / 30.0, [min_x, -0.88], [1.46, 0.88])

    if clock8.turbo:
        angles = clock8.chain(history,f/max(1.,fps),strand_off,wind,gust,stiff,drag,collide)
    o = bone_origin.copy()
    for i in range(n_seg):
        u = (i + 1) / n_seg
        t_sec = f / max(1.0, fps)
        wobble = math.sin(6.4 * t_sec - 3.0 * u + strand_off * 1.4) * (0.09 + 0.05 * gust)
        ax = max(0.04 if collide else -0.1, (angles[0] + wobble) * u)
        az = (angles[1] + wobble * 0.8) * u
        M = T @ anim.rotation(x=ax, z=az)
        L = seg_len * s
        end = o + M @ np.array([0.0, -L, 0.0])
        tint = np.array(opts.get("color", base_col), dtype=float) * (1.0 + 0.32 * u)
        if key == "cloth" and i == n_seg - 1:
            tint = np.array(opts.get("trim", [0.8, 0.13, 0.04]), dtype=float)
        # Style-aware width profile
        if key == "hair":
            seg_w = width * s * (1.0 - 0.22 * u)
        elif style == "scarf":
            seg_w = width * s * 0.42 * (1.0 + 0.15 * u)
        elif style == "tattered":
            seg_w = width * s * (1.0 + 0.22 * u) * (0.68 if i == n_seg - 1 else 1.0)
        elif style == "coat":
            seg_w = width * s * (1.06 + 0.28 * u)
        else:
            seg_w = width * s * (1.0 + 0.20 * u)
        rows.append(
            anim.plain(
                (end + o) / 2.0,
                np.array([seg_w, L * 0.53, 0.36 * s]),
                M,
                tint,
                emit=float(opts.get("emit", 0.0)) * (1.0 if i == n_seg - 1 else 0.15),
                group=600 + idx,
            )
        )
        o = end
    return rows


def accessories(a, b, s, idx, f):
    """Verlet-simulated multi-strand hair, styled clothing with collision rejection,
    and 16-emotion expressive facial acting (brows, eyelids/blinks, gaze, tears, sweat, blush, mouth)."""
    rows = []
    fps = a["_fps"]

    # 1. Hair (single or multi-strand)
    if a.get("hair"):
        opts = a["hair"] if isinstance(a["hair"], dict) else {}
        root, T = b["head"]
        strands = max(1, min(3, int(opts.get("strands", 1))))
        if strands == 1:
            o = root + T @ (np.array([0.0, 6.0, -4.8]) * s)
            rows.extend(_sim_chain(a, T, o, opts, f, "hair", 7, 2.15, 4.3, [0.034, 0.02, 0.046], s, idx, 0.0))
        else:
            # Back main flow + left/right side-locks
            configs = [
                ([0.0, 6.0, -4.8], 7, 2.15, 3.6, 0.0),
                ([-3.4, 5.2, -3.0], 5, 1.85, 1.35, -1.0),
                ([3.4, 5.2, -3.0], 5, 1.85, 1.35, 1.0),
            ][:strands]
            for att, n_s, sl, wd, soff in configs:
                o = root + T @ (np.array(att) * s)
                rows.extend(_sim_chain(a, T, o, opts, f, "hair", n_s, sl, wd, [0.034, 0.02, 0.046], s, idx, soff))

    # 2. Cloth (cloak / scarf / coat / tattered)
    if a.get("cloth"):
        opts = a["cloth"] if isinstance(a["cloth"], dict) else {}
        root, T = b["torso"]
        style = opts.get("style", "cloak")
        attach = [0.0, 11.4, -2.6] if style == "scarf" else [0.0, 11.0, -2.9]
        n_s = 9 if style == "scarf" else 8
        o = root + T @ (np.array(attach) * s)
        rows.extend(_sim_chain(a, T, o, opts, f, "cloth", n_s, 2.45, 4.8, [0.03, 0.09, 0.15], s, idx, 0.0))

    if "_mood" not in a and not a.get("blinkRate"):
        return rows

    if "_mood" in a:
        mood = anim.track(a["_mood"], f)
        angle, lift, gap, tear, energy, mcurve, blush, sweat, asym = mood
    else:
        angle = lift = gap = tear = energy = mcurve = blush = sweat = asym = 0.0

    o, R = b["head"]
    y = a.get("eyeLine", 2.0)

    def part(x, py, w, h, color, tilt=0.0, emit=0.0, z_off=4.58):
        rows.append(
            anim.plain(
                o + R @ (np.array([x, py, z_off]) * s),
                np.array([w, h, 0.06]) * s,
                R @ anim.rotation(z=math.radians(tilt)),
                color,
                emit,
                group=600 + idx,
            )
        )

    dark = [0.016, 0.006, 0.012]
    skin_lid = a.get("lidColor", [0.68, 0.50, 0.40])

    # Deterministic natural eye blinking
    blink_amt = 0.0
    if a.get("blinkRate", 0):
        period = max(20.0, 88.0 / float(a["blinkRate"]))
        phase = (f + idx * 17.0) % period
        if phase < 3.5:
            blink_amt = math.sin(phase / 3.5 * math.pi)

    gaze_x = float(anim.track(a["gaze"], f)[0]) if isinstance(a.get("gaze"), list) else float(a.get("gaze", 0.0))

    for side in (-1, 1):
        x = side * 2.0
        b_tilt = angle * side + (asym if side == 1 else -asym * 0.35)
        b_lift = lift + (0.22 if asym > 5 and side == 1 else 0.0)
        part(x, y + 1.36 + b_lift, 1.02, 0.13, dark, b_tilt)

        if blink_amt > 0.15 and energy < 2.0:
            part(x, y + 0.45 - 0.45 * blink_amt, 1.06, 0.55 * blink_amt, skin_lid, 0.0, z_off=4.62)

        if tear > 0.01:
            part(
                x + 0.42 * side,
                y - 0.79 - 0.52 * tear,
                0.13,
                0.52 * tear,
                [0.28, 0.68, 0.95],
                emit=0.38,
            )

        if blush > 0.05:
            part(x + 0.45 * side, y - 0.95, 0.62, 0.22, [0.95, 0.32, 0.38], emit=0.05 * blush, z_off=4.55)

        if energy > 0.01:
            pulse = 1.0 + 0.14 * math.sin(f / max(1.0, fps) * 18.0)
            part(x + gaze_x * 0.25, y, 1.01, 1.01, a.get("eyeColor", [1, 0.09, 0.016]), emit=energy * pulse)

    # Sweat drop accent on temple for fear / shock / exhausted
    if sweat > 0.35:
        drop_y = y + 1.75 - ((f * 0.08) % 0.9)
        part(3.1, drop_y, 0.16, 0.34, [0.55, 0.85, 1.0], emit=0.25, z_off=4.62)

    # Expressive mouth acting (center + curved smirk/frown corners + teeth glint on rage/joy)
    mh = 0.065 + gap * 0.34
    part(0.0, 0.51, 0.62 + abs(mcurve) * 0.22, mh, dark)
    if abs(mcurve) > 0.18:
        for side in (-1, 1):
            part(side * 0.68, 0.51 + mcurve * 0.22, 0.24, 0.08, dark, tilt=mcurve * 22.0 * side)
    if (gap > 0.42 and energy > 2.0) or mcurve > 0.6:
        part(0.0, 0.51 + mh * 0.38, 0.52, 0.075, [0.95, 0.95, 0.98], emit=0.08, z_off=4.61)

    return rows


def debris(p, f, h=None):
    """Multi-tier ballistic fragments with gravity, levitation/swirl, spin, and optional real voxel collision."""
    out = []
    fps = p["fps"]
    for j, q in enumerate(p["fractures"]):
        t = (f - q["frame"]) / fps
        life = q.get("life", 1.8)
        if not 0 <= t < life:
            continue
        rng = np.random.default_rng(q.get("seed", 730 + j))
        tiers = max(1, min(2, int(q.get("tiers", 1))))
        base_count = int(q.get("count", 32))
        world_col = bool(q.get("worldCollide", False)) and h is not None
        g = float(q.get("gravity", 18.0))
        swirl = float(q.get("swirl", 0.0))
        emit_v = float(q.get("emit", 0.0))
        origin_blk = np.array(q["at"], dtype=float)
        base_tint = np.array(q.get("color", [0.26, 0.21, 0.15]), dtype=float)

        for tier in range(tiers):
            cnt = base_count if tier == 0 else max(6, base_count // 2)
            for _ in range(cnt):
                r = rng.uniform(0.036, 0.15) if tier == 0 else rng.uniform(0.018, 0.052)
                half = r * np.array([1.0, 0.74, 1.0]) * min(1.0, (life - t) * 4.0)
                o = origin_blk + rng.uniform(0.12, 0.88, 3)
                pwr = q.get("power", 9.0) * (1.0 if tier == 0 else 1.45)
                v = (o - 0.5 - origin_blk) * pwr
                v[1] = abs(v[1]) + rng.uniform(1.0, 4.0 if tier == 0 else 6.0)
                spin = rng.uniform(-8.0, 8.0, 3) * (1.0 if tier == 0 else 1.8)
                tint = rng.uniform(0.55, 1.15) * base_tint
                floor = q.get("floor", 1.0) + r
                if g <= 0.05:
                    # Levitating / anti-gravity / orbital swirl debris field!
                    o = o + v * (t * 0.35) + np.array([0.0, -0.5 * g * t * t, 0.0])
                    if swirl != 0.0:
                        rel = o - (origin_blk + 0.5)
                        ang = swirl * t
                        ca, sa = math.cos(ang), math.sin(ang)
                        o[0] = origin_blk[0] + 0.5 + rel[0] * ca - rel[2] * sa
                        o[2] = origin_blk[2] + 0.5 + rel[0] * sa + rel[2] * ca
                    out.append(anim.plain(o, half, anim.rotation(*(spin * t)), tint, emit=emit_v, group=900 + j))
                    continue

                left = t
                bounce = 0
                if world_col:
                    # Sub-stepped voxel-grid collision off real walls and floors
                    dt_step = 1.0 / 30.0
                    steps = min(64, int(t / dt_step))
                    rem = t - steps * dt_step
                    for st in range(steps + 1):
                        dt = dt_step if st < steps else rem
                        if dt <= 1e-6:
                            break
                        nxt = o + v * dt
                        nxt[1] -= 0.5 * g * dt * dt
                        v[1] -= g * dt
                        # Check voxel floor & walls
                        if nxt[1] <= floor:
                            nxt[1] = floor
                            v[1] = abs(v[1]) * 0.39
                            v[[0, 2]] *= 0.61
                        elif h.query(int(math.floor(nxt[0])), int(math.floor(nxt[1])), int(math.floor(nxt[2]))):
                            if h.query(int(math.floor(nxt[0])), int(math.floor(o[1])), int(math.floor(o[2]))):
                                v[0] *= -0.48
                                nxt[0] = o[0]
                            if h.query(int(math.floor(o[0])), int(math.floor(o[1])), int(math.floor(nxt[2]))):
                                v[2] *= -0.48
                                nxt[2] = o[2]
                            if h.query(int(math.floor(o[0])), int(math.floor(nxt[1])), int(math.floor(o[2]))):
                                v[1] = abs(v[1]) * 0.39
                                nxt[1] = o[1]
                        o = nxt
                    rot_t = t
                else:
                    for bounce in range(5):
                        dt = (v[1] + math.sqrt(v[1] ** 2 + 2 * g * max(0.0, o[1] - floor))) / g
                        step = min(dt, left)
                        o += v * step
                        o[1] -= 0.5 * g * step**2
                        if left < dt:
                            break
                        left -= dt
                        o[1] = floor
                        v[1] = (g * dt - v[1]) * 0.39
                        v[[0, 2]] *= 0.61
                    rot_t = t - left if bounce == 4 else t
                out.append(
                    anim.plain(
                        o,
                        half,
                        anim.rotation(*(spin * rot_t)),
                        tint,
                        emit=emit_v if tier == 1 else emit_v * 0.4,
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
    y_grid, x_grid = np.ogrid[:h, :w]

    def get_mask(actor_name):
        idx = next(i for i, a in enumerate(p["actors"]) if a["name"] == actor_name)
        if idx not in masks:
            masks[idx] = matte(e, rig, depth, view, idx)
        im = masks[idx]
        return im, np.asarray(im, dtype=np.float32) / 255.0

    for q in p["cfx"]:
        if not q["start"] <= f < q["end"]:
            continue
        kind = q["preset"]
        power = float(hdr.value(q.get("power", 1.0), f))
        color = np.array(q.get("color", [1.0, 0.049, 0.012]), np.float32)
        prog = (f - q["start"]) / max(1.0, q["end"] - q["start"])

        if kind in ACTOR_PRESETS:
            im, mask = get_mask(q["actor"])
            if not mask.any():
                continue
            if kind == "silhouette":
                img[:] = np.where(mask[:, :, None] > 0, 0.001, 3.6)
                post.update(bloom=0, grain=0, aberration=0, vignette=0, saturation=0)
                continue
            if kind in ("echo", "freeze_echo"):
                copies = 5 if kind == "freeze_echo" else 4
                step_off = q.get("offset", 0.036 if kind == "freeze_echo" else 0.03)
                for k in range(1, copies):
                    d = round(w * step_off * k)
                    if 0 < abs(d) < w:
                        shifted = np.roll(mask, d, axis=1)
                        if d > 0:
                            shifted[:, :d] = 0
                        else:
                            shifted[:, d:] = 0
                        decay = (0.72**k) if kind == "freeze_echo" else (1.0 / (k + 1))
                        img += ((1 - mask) * shifted * power * decay)[:, :, None] * color
                continue
            blur = lambda radius: np.asarray(im.filter(ImageFilter.GaussianBlur(radius)), dtype=np.float32) / 255.0
            edge = blur(max(1.0, h * 0.006))
            halo = blur(h * 0.048)
            if kind in ("aftershock", "crimson_overdrive"):
                img *= 1 - (mask * min(0.92, 0.89 * power) * (img.max(2) < 2.4))[:, :, None]
                post["streak"] = max(post.get("streak", 0), 0.45 * power)
            turbulence = (
                1.0
                + 0.24 * np.sin(74 * x_grid / w + 5 * np.sin(28 * y_grid / h + f * 0.64))
                + 0.18 * np.sin(y_grid / h * 46 + f * 0.45)
            )
            heat = (np.abs(mask - edge) * 14.0 + halo * (1.0 - mask) * 4.8 * turbulence) * power
            if kind == "crimson_overdrive":
                # Extra rising lightning wisps + chromatic punch + outer rim sparks
                wisps = np.maximum(0.0, np.sin(x_grid * 0.18 + np.sin(y_grid * 0.09 - f * 0.7) * 4.0)) ** 10
                outer = blur(h * 0.09) * (1.0 - mask)
                heat += outer * wisps * 12.0 * power
                post["aberration"] = max(post.get("aberration", 0), 0.008 * power)
                post["halation"] = max(post.get("halation", 0), 0.45 * power)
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
            u = (x_grid - w / 2) / w
            v = (y_grid - h / 2) / h
            phi = np.arctan2(v, u)
            r = np.hypot(u, v)
            streams = np.maximum(0, np.cos(157 * phi + 11 * np.sin(13 * phi))) ** 18
            img += (streams * np.clip((r - 0.28 + 0.06 * np.cos(47 * phi + f)) * 5, 0, 1) * power)[:, :, None] * color

        # -------- v6.0 18 Brand-New Video Editing & Action VFX Presets --------
        elif kind == "impact_frame":
            # Classic anime sakuga black-and-white / inverted high-contrast burst frame
            luma = img[:, :, 0] * 0.2126 + img[:, :, 1] * 0.7152 + img[:, :, 2] * 0.0722
            u = (x_grid - w * 0.5) / w
            v = (y_grid - h * 0.5) / h
            phi = np.arctan2(v, u)
            r = np.hypot(u, v)
            rays = (np.cos(96 * phi + f * 3.1) > 0.55).astype(np.float32) * np.clip((r - 0.14) * 5.0, 0, 1)
            inv = (int(f) % 2 == 1)
            thresh = float(np.median(luma)) * 1.05 + 0.05
            bw = (luma > thresh).astype(np.float32)
            if inv:
                bw = 1.0 - bw
            bw = np.clip(bw + rays * (0.9 if not inv else -0.9), 0.0, 1.0)
            img[:] = np.where(bw[:, :, None] > 0.5, 4.2, 0.002) * (0.4 + 0.6 * np.clip(color + 0.75, 0, 1.5))
            post.update(saturation=0, contrast=0.5, vignette=0.1, bloom=0.12)

        elif kind == "kinetic_blur":
            # Directional whip-pan / velocity motion smear for dynamic edits
            dx = max(1, int(w * 0.018 * power))
            acc = img.copy()
            for k in (-2, -1, 1, 2):
                acc += np.roll(img, k * dx, axis=1)
            img[:] = acc / 5.0
            post["radialBlur"] = max(post.get("radialBlur", 0), 0.35 * power)

        elif kind == "anamorphic_flare":
            # Wide horizontal cinema lens streak + twin iris ghosts
            luma = img.max(axis=2)
            hi = np.clip((luma - 0.85) * 1.4, 0, 4.0)
            row_energy = hi.mean(axis=1, keepdims=True)
            band = np.exp(-(((y_grid - h * 0.48) / max(1.0, h * 0.14)) ** 2)) * 0.25 + row_energy * 1.4
            horiz = np.exp(-(((x_grid - w * 0.5) / max(1.0, w * 0.52)) ** 2))
            img += (band * horiz * power * 0.85)[:, :, None] * color
            post["streak"] = max(post.get("streak", 0), 0.8 * power)

        elif kind == "halftone_manga":
            # Comic / anime halftone dots in shadows & edges
            luma = img[:, :, 0] * 0.299 + img[:, :, 1] * 0.587 + img[:, :, 2] * 0.114
            dots = (np.sin(x_grid * 1.25) * np.sin(y_grid * 1.25) > 0.22).astype(np.float32)
            mask_d = np.clip((0.55 - luma) * 2.4, 0.0, 1.0)
            img *= 1.0 - (dots * mask_d * 0.42 * power)[:, :, None]

        elif kind == "energy_ripple":
            # Expanding refractive shockwave ring with luminous rim
            post.update(
                waveX=0.0,
                waveY=0.0,
                waveR=0.08 + prog * 0.72,
                waveW=0.07 + prog * 0.05,
                waveS=0.08 * power * (1.0 - prog),
            )
            u = (x_grid - w * 0.5) / h
            v = (y_grid - h * 0.5) / h
            r = np.hypot(u, v)
            ring = np.exp(-(((r - (0.08 + prog * 0.72)) / 0.025) ** 2)) * (1.0 - prog)
            img += (ring * power * 1.8)[:, :, None] * color

        elif kind == "prism_burn":
            # Organic warm spectral film burn / light-leak transition for pro edits
            u = x_grid / float(w)
            v = y_grid / float(h)
            leak = np.exp(-(((u - (0.15 + 0.7 * prog)) / 0.34) ** 2 + ((v - 0.5) / 0.62) ** 2))
            leak2 = np.exp(-(((u - (0.85 - 0.6 * prog)) / 0.28) ** 2 + ((v - 0.3) / 0.45) ** 2))
            c1 = color * np.array([1.2, 0.65, 0.25], np.float32)
            c2 = np.array([0.35, 0.72, 1.25], np.float32)
            img += (leak[:, :, None] * c1 + leak2[:, :, None] * c2 * 0.6) * (power * 1.15)

        elif kind == "prism_split":
            # 3-way angled RGB prism displacement for sharp impact edits
            shift = max(1, int(w * 0.015 * power))
            img[:, :, 0] = np.roll(img[:, :, 0], shift, axis=1)
            img[:, :, 2] = np.roll(img[:, :, 2], -shift, axis=1)
            img[:, :, 1] = np.roll(img[:, :, 1], max(1, shift // 2), axis=0)
            post["aberration"] = max(post.get("aberration", 0), 0.018 * power)

        elif kind == "god_rays":
            # Natural off-screen diagonal crepuscular light shafts modulated by scene luminance
            cx = float(q.get("centerX", 0.84)) * w
            cy = float(q.get("centerY", -0.22)) * h
            u = (x_grid - cx) / max(1.0, h)
            v = (y_grid - cy) / max(1.0, h)
            ang = np.arctan2(v, u)
            dist = np.hypot(u, v)
            shafts = (
                0.48 * np.maximum(0, np.sin(ang * 9.0 + 0.6 + f * 0.02)) ** 2
                + 0.34 * np.maximum(0, np.sin(ang * 17.0 - 0.9 - f * 0.015)) ** 3
                + 0.18
            )
            fade = np.exp(-dist * 1.15) * np.clip(1.1 - y_grid / float(h) * 0.65, 0.25, 1.0)
            img += (shafts * fade * power * 0.38)[:, :, None] * color

        elif kind == "rain_lens":
            # Specular water droplets & streaks clinging to the cinema camera lens
            rng = np.random.default_rng(707 + int(f // 3))
            n_drops = max(8, int(22 * power))
            for _ in range(n_drops):
                dx = rng.uniform(0.05, 0.95) * w
                dy = (rng.uniform(0.0, 1.0) + (f % 90) * 0.004) % 1.0 * h
                rad = rng.uniform(0.008, 0.022) * min(w, h)
                x0, x1 = max(0, int(dx - rad * 1.6)), min(w, int(dx + rad * 1.6))
                y0, y1 = max(0, int(dy - rad * 1.6)), min(h, int(dy + rad * 1.6))
                if x1 <= x0 or y1 <= y0:
                    continue
                yy, xx = np.ogrid[y0:y1, x0:x1]
                rr = np.hypot((xx - dx) / max(1.0, rad), (yy - dy) / max(1.0, rad))
                rim = np.exp(-((rr - 0.85) ** 2) * 14.0) * 0.55
                spec = np.exp(-(((xx - (dx - rad * 0.3)) ** 2 + (yy - (dy - rad * 0.3)) ** 2) / max(1.0, rad * rad * 0.25)))
                img[y0:y1, x0:x1] += (rim + spec * 0.75)[:, :, None] * np.array([0.75, 0.88, 1.0], np.float32) * (0.35 * power)

        elif kind == "ember_storm":
            # Foreground out-of-focus bokeh embers drifting across the frame
            rng = np.random.default_rng(919)
            n_emb = max(12, int(34 * power))
            for k in range(n_emb):
                ex = ((rng.uniform(0, 1) + f * rng.uniform(0.004, 0.012)) % 1.0) * w
                ey = ((rng.uniform(0, 1) - f * rng.uniform(0.006, 0.016)) % 1.0) * h
                rad = rng.uniform(0.006, 0.020) * min(w, h)
                x0, x1 = max(0, int(ex - rad * 2)), min(w, int(ex + rad * 2))
                y0, y1 = max(0, int(ey - rad * 2)), min(h, int(ey + rad * 2))
                if x1 <= x0 or y1 <= y0:
                    continue
                yy, xx = np.ogrid[y0:y1, x0:x1]
                blob = np.exp(-(((xx - ex) ** 2 + (yy - ey) ** 2) / max(1.0, rad * rad * 0.65)))
                img[y0:y1, x0:x1] += blob[:, :, None] * color * (1.25 * power)

        elif kind == "vignette_pulse":
            pulse = 0.65 + 0.35 * math.sin(f * 0.38)
            post["vignette"] = min(0.95, post.get("vignette", 0.42) + 0.38 * power * pulse)

        elif kind == "flash_cut":
            post["whiteout"] = max(post.get("whiteout", 0), power)
            post["whiteoutColor"] = color.tolist()

        elif kind == "film_weave":
            # 35mm organic gate weave + halation + subtle celluloid grain
            sx = int(round(math.sin(f * 1.7) * 1.4 * power))
            sy = int(round(math.cos(f * 1.3) * 1.0 * power))
            if sx != 0:
                img[:] = np.roll(img, sx, axis=1)
            if sy != 0:
                img[:] = np.roll(img, sy, axis=0)
            post["halation"] = max(post.get("halation", 0), 0.42 * power)
            post["grain"] = max(post.get("grain", 0.01), 0.024 * power)

        elif kind == "cyber_scan":
            # Holographic horizontal scan sweep + tactical depth contour
            scan_y = (prog * 1.2 - 0.1) * h
            band = np.exp(-(((y_grid - scan_y) / max(2.0, h * 0.028)) ** 2))
            grid_line = ((y_grid % 6 == 0).astype(np.float32) * 0.18 + band * 1.45)
            img += (grid_line * power)[:, :, None] * color

        elif kind == "time_echo":
            # Radial slow-motion time-dilation ghost trails
            s1 = np.roll(img, max(1, int(w * 0.012 * power)), axis=1)
            s2 = np.roll(img, -max(1, int(w * 0.012 * power)), axis=1)
            img[:] = img * 0.62 + (s1 + s2) * 0.19

        elif kind == "letterbox_anim":
            # Smoothly animated 2.39:1 cinema aspect ratio bars sliding in
            ease = min(1.0, prog * 4.0) * min(1.0, (1.0 - prog) * 4.0 + 0.25)
            ease = max(0.0, min(1.0, ease))
            target_asp = 1.0 + (2.39 - 1.0) * ease * min(1.0, power)
            post["bars"] = max(post.get("bars", 0), target_asp)


def character(actor, root):
    """Resolve any bundled v5.0 or v6.0 character preset."""
    return presets6.resolve_character(actor, root)
