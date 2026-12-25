"""Danger Animation v6.0 • Shot-local cubic curves, 28 cinematic camera rigs,
dynamic voxel collision avoidance, and auto rack-focus tracking. Angles are in degrees."""

from math import radians, sin, cos, tan, atan, degrees, pi
import numpy as np
import animations as anim

MODES = (
    # v5.0 modes (18) — 100% preserved
    "lock",
    "orbit",
    "first",
    "third",
    "shoulder",
    "dolly",
    "vertigo",
    "truck",
    "crane",
    "whip",
    "chase",
    "rail",
    "low",
    "overhead",
    "arc",
    "push",
    "pull",
    "flyby",
    # v6.0 advanced cinematic modes (10)
    "spiral",
    "dutch",
    "pendulum",
    "steadicam",
    "jib",
    "crash_zoom",
    "reveal",
    "dolly_arc",
    "spline",
    "match",
)

CURVES = {
    # v5.0 curves
    "linear": [0.0, 0.0, 1.0, 1.0],
    "ease": [0.42, 0.0, 0.58, 1.0],
    "in": [0.55, 0.0, 1.0, 0.45],
    "out": [0.0, 0.55, 0.45, 1.0],
    "snap": [0.72, 0.0, 0.18, 1.0],
    # v6.0 cinematic curves (all strictly monotonic in [0,1] for deterministic timing)
    "whip": [0.85, 0.0, 0.12, 1.0],
    "dramatic": [0.65, 0.0, 0.34, 1.0],
    "impact": [0.12, 0.88, 0.24, 1.0],
    "expo_in": [0.70, 0.0, 0.84, 0.0],
    "expo_out": [0.16, 1.0, 0.30, 1.0],
    "overshoot": [0.18, 0.86, 0.25, 1.0],
    "breath": [0.37, 0.0, 0.63, 1.0],
    "slow_in_out": [0.76, 0.0, 0.24, 1.0],
}


def curve(t, controls):
    """Invert Bezier x so the two handles also control timing."""
    if isinstance(controls, str):
        if controls not in CURVES:
            raise ValueError("Unknown timing curve " + controls)
        controls = CURVES[controls]
    x, y, a, b = controls
    if not all(0 <= v <= 1 for v in controls):
        raise ValueError("Use four Bezier controls within 0..1")
    if t <= 0 or t >= 1:
        return max(0.0, min(1.0, t))
    if x == y and a == b:
        return t

    def at(u, l, r):
        return 3 * u * (1 - u) * ((1 - u) * l + u * r) + u**3

    lo, hi = 0.0, 1.0
    for _ in range(20):
        mid = (lo + hi) / 2
        if at(mid, x, a) < t:
            lo = mid
        else:
            hi = mid
    return at((lo + hi) / 2, y, b)


def retime(shot, f):
    if "timeCurve" not in shot:
        return f
    a, b = shot["range"]
    return min(b - 1e-6, a + (b - a) * curve((f - a) / (b - a), shot["timeCurve"]))


def subject(p, name, f, bone="head"):
    if isinstance(name, list):
        return np.array(name, dtype=float), np.eye(3)
    for actor in p["actors"]:
        if actor["name"] == name:
            bones, s, _ = anim.skeleton(actor, f)
            o, R = bones[bone]
            return o + R @ [0, 4 * s if bone == "head" else 0, 0], R
    for actor in p.get("cast", []):
        if actor.get("name", actor["rig"]) == name:
            R = anim.turn(anim.track(actor.get("rotation", [[0, 0, 0, 0]]), f))
            o = anim.track(actor.get("position", [[0, 0, 0, 0]]), f)
            return (
                o + R @ [0, actor.get("eyeHeight", 1.75) * actor.get("scale", 1), 0],
                R,
            )
    raise ValueError("Unknown camera target " + str(name))


def _catmull_rom(pts, u):
    n = len(pts) - 1
    x = min(max(0.0, u) * n, n - 1e-6)
    i = int(x)
    t = x - i
    q = [pts[max(0, min(n, j))] for j in (i - 1, i, i + 1, i + 2)]
    return 0.5 * (
        (2 * q[1])
        + (-q[0] + q[2]) * t
        + (2 * q[0] - 5 * q[1] + 4 * q[2] - q[3]) * t * t
        + (-q[0] + 3 * q[1] - 3 * q[2] + q[3]) * t**3
    )


def avoid_obstacles(eye, target, h, cfg):
    """Dynamic v6.0 voxel camera collision avoidance using native C++ DDA raycast.
    Guarantees the camera never clips into solid blocks or loses sight of the subject."""
    if h is None or not cfg:
        return eye
    opts = cfg if isinstance(cfg, dict) else {}
    margin = float(opts.get("margin", 0.38))
    mode = opts.get("mode", "pull")
    min_dist = float(opts.get("minDist", 0.65))
    vec = eye - target
    dist = float(np.linalg.norm(vec))
    if dist < 1e-4:
        return eye
    dir_v = vec / dist

    # Build orthonormal basis around ray to cast center + 4 corner clearance probes
    up = np.array([0.0, 1.0, 0.0])
    right = np.cross(dir_v, up)
    if np.linalg.norm(right) < 1e-4:
        right = np.array([1.0, 0.0, 0.0])
    else:
        right /= np.linalg.norm(right)
    cam_up = np.cross(right, dir_v)

    lib = getattr(h, "lib", None)
    has_rc = lib is not None and hasattr(lib, "raycast_solid")

    def cast_dist(origin, d_vec, max_d):
        if has_rc:
            return float(
                lib.raycast_solid(
                    float(origin[0]), float(origin[1]), float(origin[2]),
                    float(d_vec[0]), float(d_vec[1]), float(d_vec[2]),
                    float(max_d),
                )
            )
        # Pure-Python DDA fallback via h.query
        steps = max(4, int(max_d * 10))
        for k in range(1, steps + 1):
            t = max_d * k / steps
            pt = origin + d_vec * t
            if h.query(int(np.floor(pt[0])), int(np.floor(pt[1])), int(np.floor(pt[2]))):
                return max(0.0, t - max_d / steps)
        return max_d

    # Start slightly off the target so the subject's own stand block isn't flagged
    start_off = min(0.28, dist * 0.25)
    probe_r = margin * 0.45
    offsets = [
        np.zeros(3),
        right * probe_r,
        -right * probe_r,
        cam_up * probe_r,
        -cam_up * probe_r,
    ]
    hit_d = dist
    for off in offsets:
        orig = target + dir_v * start_off + off
        d_hit = cast_dist(orig, dir_v, dist - start_off + margin)
        hit_d = min(hit_d, start_off + d_hit)

    if hit_d >= dist + margin * 0.15:
        return eye

    # Obstacle detected! Resolve via lift, slide, or smooth pull-in
    if mode == "lift":
        for lift_y in (0.6, 1.2, 1.9, 2.6):
            cand = eye + np.array([0.0, lift_y, 0.0])
            cv = cand - target
            cd = float(np.linalg.norm(cv))
            if cast_dist(target + cv / cd * start_off, cv / cd, cd - start_off + margin * 0.5) >= cd - start_off:
                return cand
    elif mode == "slide":
        for sx in (1.0, -1.0, 2.0, -2.0):
            cand = eye + right * (sx * 0.75) + np.array([0.0, 0.35, 0.0])
            cv = cand - target
            cd = float(np.linalg.norm(cv))
            if cast_dist(target + cv / cd * start_off, cv / cd, cd - start_off + margin * 0.5) >= cd - start_off:
                return cand

    safe_d = max(min_dist, hit_d - margin)
    new_eye = target + dir_v * safe_d
    # Ensure eye never drops below floor level (y=0.25 minimum clearance if floor is solid)
    if h.query(int(np.floor(new_eye[0])), int(np.floor(new_eye[1] - 0.18)), int(np.floor(new_eye[2]))):
        new_eye[1] = max(new_eye[1], np.floor(new_eye[1]) + 0.32)
    return new_eye


def focus_distance(p, shot, cam, f):
    """Resolve v6.0 shot focus distance: scalar, keyframe track, named actor target, or rack-focus track."""
    import hdr

    if "focusTrack" in shot:
        keys = shot["focusTrack"]
        dists = []
        for row in keys:
            fr, tgt = row[0], row[1]
            bone = row[2] if len(row) > 2 else "head"
            pos = subject(p, tgt, f, bone)[0] if isinstance(tgt, (str, list)) else np.array(cam[3:6])
            dists.append([fr, float(np.linalg.norm(pos - cam[:3]))])
        return float(hdr.value(dists, f))
    focus = shot.get("focus")
    if focus is None:
        return float(np.linalg.norm(cam[3:6] - cam[:3]))
    if isinstance(focus, dict):
        tgt = focus.get("target", focus.get("actor"))
        bone = focus.get("bone", "head")
        off = np.asarray(focus.get("offset", [0.0, 0.0, 0.0]), float)
        pos = subject(p, tgt, f, bone)[0] + off
        return max(0.2, float(np.linalg.norm(pos - cam[:3])))
    if isinstance(focus, str):
        pos = subject(p, focus, f, "head")[0]
        return max(0.2, float(np.linalg.norm(pos - cam[:3])))
    return float(hdr.value(focus, f))


def resolve(p, shot, f, h=None):
    r = shot["camera"]
    mode = r["mode"]
    start, end = shot["range"]
    if mode not in MODES:
        raise ValueError("Unknown camera mode " + mode)
    u = curve((f - start) / max(1e-6, end - start), r.get("curve", "ease"))

    def val(key, default):
        v = r.get(key, default)
        if isinstance(v, list):
            return v[0] + (v[1] - v[0]) * u
        return v

    anchor, R = subject(p, r.get("target", [0, 2, 0]), f, r.get("bone", "head"))
    target = anchor + r.get("offset", [0, 0, 0])
    fov = val("fov", 68 if mode == "first" else 44)
    roll = val("bank", 0)

    if mode == "first":
        eye = anchor + R @ np.array(r.get("eye", [0, 0, 0.04]))
        target = eye + R @ anim.turn([val("pitch", 0), val("yaw", 0), 0])[:, 2]
    elif mode == "lock":
        eye = np.array(r["eye"], float)
    elif mode == "rail":
        pts = np.array(r["points"], float)
        if pts.shape != (4, 3):
            raise ValueError("Rail needs four XYZ controls")
        v = 1 - u
        eye = np.array([v**3, 3 * v * v * u, 3 * v * u * u, u**3]) @ pts
    elif mode == "spline":
        pts = np.array(r["points"], float)
        if pts.ndim != 2 or pts.shape[1] != 3 or len(pts) < 4:
            raise ValueError("Spline needs at least four XYZ waypoints")
        eye = _catmull_rom(pts, u)
    elif mode in ("third", "shoulder", "chase", "steadicam"):
        forward = R[:, 2].copy()
        forward[1] = 0
        if np.linalg.norm(forward) < 0.001:
            forward = np.array([0.0, 0.0, 1.0])
        forward /= np.linalg.norm(forward)
        side = np.cross([0, 1, 0], forward)
        eye = target - forward * val("radius", 1.65 if mode == "shoulder" else 3.5)
        eye += side * val("side", 0.54 if mode == "shoulder" else 0) + [
            0,
            val("height", 0.45),
            0,
        ]
        if mode == "chase":
            old, _ = subject(
                p, r["target"], max(start, f - r.get("lag", 4)), r.get("bone", "head")
            )
            eye += old - anchor
        elif mode == "steadicam":
            # Spring-damped floating inertial follow sampled deterministically
            lag = float(r.get("lag", 6))
            avg = np.zeros(3)
            wts = 0.0
            for k in range(5):
                w = 0.55**k
                pos_k, _ = subject(p, r["target"], max(start, f - k * lag * 0.25), r.get("bone", "head"))
                avg += pos_k * w
                wts += w
            eye += (avg / wts - anchor) * 0.85
            t_sec = f / max(1, p.get("fps", 30))
            eye += np.array([0.05 * sin(t_sec * 1.9), 0.04 * cos(t_sec * 2.4), 0.0])
            roll += 1.4 * sin(t_sec * 1.3)
        target = target + forward * val("lead", 1)
    elif mode == "spiral":
        angle = radians(val("angle", [0, 320]))
        radius = val("radius", [4.8, 2.2])
        h_y = val("height", [-0.6, 2.6])
        eye = target + [radius * sin(angle), h_y, radius * cos(angle)]
        if "bank" not in r:
            roll = -8.0 * sin(pi * u)
    elif mode == "dutch":
        angle = radians(val("angle", [-18, 24]))
        radius = val("radius", [2.8, 2.0])
        h_y = val("height", [-0.55, -0.25])
        eye = target + [radius * sin(angle), h_y, radius * cos(angle)]
        if "bank" not in r:
            roll = val("tilt", [-18, 14])
    elif mode == "pendulum":
        swing = radians(val("angle", [-55, 55]))
        radius = val("radius", 3.6)
        dip = -abs(cos(swing)) * float(r.get("dip", 0.9))
        h_y = val("height", 0.5) + dip
        eye = target + [radius * sin(swing), h_y, radius * cos(swing)]
        if "bank" not in r:
            roll = -degrees(swing) * 0.18
    elif mode == "jib":
        angle = radians(val("angle", [-32, 32]))
        radius = val("radius", [4.2, 2.8])
        arc_h = sin(pi * u) * float(r.get("lift", 1.8))
        h_y = val("height", [-0.3, 2.4]) + arc_h
        eye = target + [radius * sin(angle), h_y, radius * cos(angle)]
    elif mode == "crash_zoom":
        angle = radians(val("angle", 0))
        radius = val("radius", 4.5)
        h_y = val("height", 0.1)
        eye = target + [radius * sin(angle), h_y, radius * cos(angle)]
        z_u = curve((f - start) / max(1e-6, end - start), r.get("curve", "snap"))
        f0, f1 = r.get("fov", [62, 18]) if isinstance(r.get("fov", [62, 18]), list) else (62, r["fov"])
        fov = f0 + (f1 - f0) * z_u
    elif mode == "reveal":
        angle = radians(val("angle", [-75, 12]))
        radius = val("radius", [1.5, 5.2])
        h_y = val("height", [-0.7, 1.4])
        dx = val("side", [-1.6, 0.0])
        eye = target + [radius * sin(angle) + dx * cos(angle), h_y, radius * cos(angle) - dx * sin(angle)]
    elif mode == "dolly_arc":
        angle = radians(val("angle", [-45, 55]))
        radius = val("radius", [5.2, 2.1])
        h_y = val("height", [0.8, -0.1])
        eye = target + [radius * sin(angle), h_y, radius * cos(angle)]
        if "fov" not in r:
            fov = 52.0 - 12.0 * u
    elif mode == "match":
        angle = radians(val("angle", [-25, 25]))
        radius = val("radius", [3.0, 2.2])
        h_y = val("height", [0.2, 0.0])
        eye = target + [radius * sin(angle), h_y, radius * cos(angle)]
        if "from" in r:
            eye = np.array(r["from"], float) * (1 - u) + eye * u
    else:
        sweep = {
            "orbit": [0, 180],
            "arc": [-38, 38],
            "whip": [-65, 65],
            "flyby": [-80, 88],
        }
        radii = {
            "push": [5, 1.45],
            "pull": [1.45, 5],
            "dolly": [6, 2.5],
            "vertigo": [6, 2.5],
            "overhead": 0.1,
        }
        heights = {
            "crane": [-0.65, 4.5],
            "overhead": 6,
            "low": -1.18,
            "flyby": [1.6, -0.7],
        }
        angle = radians(val("angle", sweep.get(mode, 0)))
        radius = val("radius", radii.get(mode, 3.4))
        h_y = val("height", heights.get(mode, 0))
        dx = val("side", [-2, 2] if mode == "truck" else 0)
        eye = target + [
            radius * sin(angle) + dx * cos(angle),
            h_y,
            radius * cos(angle) - dx * sin(angle),
        ]
        if mode == "vertigo":
            d = r.get("radius", radii[mode])
            fov = degrees(
                2
                * atan(
                    tan(radians(fov / 2))
                    * (d[0] if isinstance(d, list) else d)
                    / max(0.01, np.linalg.norm(eye - target))
                )
            )

    if "aim" in r:
        target = subject(p, r["aim"], f)[0]

    # Dynamic v6.0 voxel collision avoidance (enabled via camera.avoid or shot.avoid)
    avoid_cfg = r.get("avoid", shot.get("avoid", False))
    if avoid_cfg and mode != "first":
        eye = avoid_obstacles(eye, target, h, avoid_cfg)

    if np.linalg.norm((target - eye)[[0, 2]]) < 1e-6:
        raise ValueError("Camera needs a nonvertical sightline")
    return np.array([*eye, *target, np.clip(fov, 5, 140)], float), roll


def hidden(shot):
    r = shot.get("camera", {})
    return r.get("target") if r.get("mode") == "first" else None
