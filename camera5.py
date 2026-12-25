"""Shot-local cubic curves and world-space camera rigs. Angles are in degrees."""

from math import radians, sin, cos, tan, atan, degrees
import numpy as np
import animations as anim

MODES = (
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
)
CURVES = {
    "linear": [0, 0, 1, 1],
    "ease": [0.42, 0, 0.58, 1],
    "in": [0.55, 0, 1, 0.45],
    "out": [0, 0.55, 0.45, 1],
    "snap": [0.72, 0, 0.18, 1],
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


def resolve(p, shot, f):
    r = shot["camera"]
    mode = r["mode"]
    start, end = shot["range"]
    if mode not in MODES:
        raise ValueError("Unknown camera mode " + mode)
    u = curve((f - start) / (end - start), r.get("curve", "ease"))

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
    elif mode in ("third", "shoulder", "chase"):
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
        target = target + forward * val("lead", 1)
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
        h = val("height", heights.get(mode, 0))
        dx = val("side", [-2, 2] if mode == "truck" else 0)
        eye = target + [
            radius * sin(angle) + dx * cos(angle),
            h,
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
    if np.linalg.norm((target - eye)[[0, 2]]) < 1e-6:
        raise ValueError("Camera needs a nonvertical sightline")
    return np.array([*eye, *target, np.clip(fov, 5, 140)], float), roll


def hidden(shot):
    r = shot.get("camera", {})
    return r.get("target") if r.get("mode") == "first" else None
