"""Danger 7 • lens tracks, exact dolly zoom, screen-space subject lock and directed moves.

Modes marked V6 are delegated to camera5 unchanged, so all 28 earlier modes keep working.
"""
import math
import numpy as np
import animations as anim
from timeline7 import easing, noise, smooth, clamp
V = lambda *v: np.array(v, float)
rad, deg = math.radians, math.degrees
NEW = ("static", "rise", "counter", "bullet", "projectile", "through", "dollyzoom", "drone", "spline7", "firstperson", "thirdperson", "swap", "matchcut")
VAL = lambda v, u: v if np.isscalar(v) else v[0] + (v[1] - v[0]) * u


def focal_to_fov(mm, sensor=24.): return deg(2 * math.atan(sensor / (2 * mm)))
def fov_to_focal(fov, sensor=24.): return sensor / (2 * math.tan(rad(fov) / 2))


def basis(cam, roll):
    f = cam[3:6] - cam[:3]; f = f / np.linalg.norm(f); r = np.cross(f, [0, 1, 0]); r /= np.linalg.norm(r); u = np.cross(r, f); k = rad(roll); c, s = math.cos(k), math.sin(k)
    return f, r * c + u * s, u * c - r * s  # mirrors aim() in native/dimensions.cpp
def project(cam, roll, W, H, at):
    """Pixel position. Matches the tracer's lens exactly. None behind the camera."""
    f, r, u = basis(cam, roll); d = np.asarray(at, float) - cam[:3]; z = d @ f
    if z < .01: return None
    k = H / (2 * math.tan(rad(cam[6]) / 2)) / z; return np.array([W / 2 + d @ r * k, H / 2 - d @ u * k, z])


def aim_at(eye, point, fov, roll, anchor, aspect, old=None):
    """Look direction that places `point` at a normalized screen anchor. Newton on yaw/pitch, sub-0.01px."""
    d = point - eye; yaw = math.atan2(d[0], d[2]); pit = math.asin(clamp(d[1] / np.linalg.norm(d), -.9995, .9995)); lens = 2 * math.tan(rad(fov) / 2)
    gx, gy = (anchor[0] - .5) * lens * aspect, (.5 - anchor[1]) * lens
    def err(y, p):
        t = V(math.sin(y) * math.cos(p), math.sin(p), math.cos(y) * math.cos(p)); f, r, u = basis(V(*eye, *(eye + t), fov), roll); z = max(1e-6, d @ f); return V(d @ r / z - gx, d @ u / z - gy)
    for _ in range(12):
        e0 = err(yaw, pit)
        if np.abs(e0).max() < 1e-9: break
        h = 1e-6; J = np.column_stack([(err(yaw + h, pit) - e0) / h, (err(yaw, pit + h) - e0) / h])
        dy, dp = np.linalg.lstsq(J, -e0, rcond=None)[0]; yaw += clamp(dy, -.6, .6); pit = clamp(pit + clamp(dp, -.6, .6), -1.55, 1.55)
    return eye + V(math.sin(yaw) * math.cos(pit), math.sin(pit), math.cos(yaw) * math.cos(pit)) * np.linalg.norm(d)


def spline(pts, u, samples=160):
    """Catmull-Rom with constant distance travel. Returns position and unit tangent."""
    import camera5
    pts = np.asarray(pts, float); g = np.linspace(0, 1, samples * (len(pts) - 1) + 1); q = np.array([camera5._catmull_rom(pts, x) for x in g]); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    at = lambda x: V(*[np.interp(clamp(x) * L[-1], L, q[:, i]) for i in range(3)]); d = at(min(1, u + .01)) - at(max(0, u - .01)); return at(u), d / max(1e-9, np.linalg.norm(d))


def directive(st, D, f, p, h):
    """Eye, target, fov, roll for one camera instruction at scene time f."""
    import camera5
    lo, hi = D["range"]; t = clamp(st.time("camera", f), lo, hi); u = easing(D.get("ease", "smooth"), (t - lo) / max(1e-6, hi - lo), st.curves); g = lambda k, d: VAL(D.get(k, d), u); mode = D["mode"]; tgt = D.get("target")
    if mode not in NEW:
        cam = {k: v for k, v in D.items() if k not in ("range", "ease", "lock", "anchor", "blend", "target", "from", "curve", "avoid")}; q = tgt.split(".") if isinstance(tgt, str) else [tgt]
        if q[0] in st.objects: cam["target"] = st.point(tgt, t, p, h).tolist()
        else: cam["target"] = q[0]; cam["bone"] = {"eyes": "head", "hip": "body"}.get(q[1], q[1]) if len(q) > 1 else "head"
        cam["curve"] = [0, 0, 1, 1]  # easing already applied through `ease`
        c, roll = camera5.resolve(p, dict(range=[0., 1.], camera=cam), u if u < 1 else 1.) if not _moving(mode) else camera5.resolve(p, dict(range=[lo, hi], camera=cam), t)
        if not _moving(mode) and isinstance(cam["target"], str):  # evaluate the subject at its real time, not at u
            a0, _ = camera5.subject(p, cam["target"], u if u < 1 else 1., cam["bone"]); a1, _ = camera5.subject(p, cam["target"], t, cam["bone"]); c[:6] += np.tile(a1 - a0, 2)
        return c, roll
    P = st.point(tgt, t, p, h) if tgt is not None else V(0, 1.5, 0); fov = g("fov", 50); roll = g("bank", 0.)
    ring = lambda a, r, y: P + V(r * math.sin(rad(a)), y, r * math.cos(rad(a)))
    if mode == "static": eye = V(*D.get("eye", (0, 1.6, 5)))
    elif mode == "rise": eye = ring(g("angle", [-40, 200]), g("radius", 3.6), g("height", [-.6, 2.6]))
    elif mode == "counter": eye = ring(g("angle", [40, -40]), g("radius", 3.4), g("height", .2)); roll = roll or -6 * math.sin(math.pi * u)
    elif mode == "bullet": P = st.point(tgt, D.get("at", (lo + hi) / 2), p, h); eye = ring(g("angle", [-70, 190]), g("radius", 2.8), g("height", [.1, .7]))
    elif mode == "projectile":
        a, b = V(*D["start"]), V(*D["end"]); P = a + (b - a) * u; fw = (b - a) / np.linalg.norm(b - a); eye = P - fw * g("radius", 1.4) + V(0, g("height", .25), 0); P = P + fw * 2
    elif mode == "through":  # travel past a foreground object toward the subject
        gate = st.point(D["past"], t, p, h) if isinstance(D["past"], str) else V(*D["past"]); eye0 = V(*D["eye"]) if "eye" in D else gate + (gate - P) / np.linalg.norm(gate - P) * 2.2
        side = np.cross(P - eye0, [0, 1, 0]); side /= np.linalg.norm(side); q = [eye0, eye0 * .5 + gate * .5 + side * .12, gate + side * g("clear", .22), P + (gate - P) / np.linalg.norm(gate - P) * g("radius", 1.6)]; eye, _ = spline(q, u)
    elif mode == "dollyzoom":  # exact: visible height at the subject plane is constant
        f0 = D["fov"][0] if isinstance(D.get("fov"), list) else 50; fov = st.value("camera.fov", t, g("fov", [f0, f0])); fr = st.value("camera.fov", lo, f0); d0 = D.get("radius", 4.); d0 = d0[0] if isinstance(d0, list) else d0
        eye = ring(g("angle", 0), 1, 0) - P; eye = P + eye * d0 * math.tan(rad(fr) / 2) / math.tan(rad(fov) / 2) + V(0, g("height", 0), 0) * 0
    elif mode in ("drone", "spline7"): eye, tan = spline(D["points"], u); P = P if tgt is not None and mode != "drone" else eye + tan * D.get("lookAhead", 2.); 
    elif mode == "firstperson":
        o, M = st.frame(f"{D['target'].split('.')[0]}.eyes", t, p, h); eye = o + M @ V(0, 0, .02); P = eye + M @ V(0, 0, 3.)
    elif mode in ("thirdperson", "swap"):
        n = D["target"].split(".")[0]; o, _ = st.frame(n + ".head", t, p, h); a = st.actors[n]; yw = rad(st.value(n + ".yaw", t, float(anim.track(a.get("bodyYaw", [[0, 0]]), t)[0]))); fw = V(math.sin(yw), 0, math.cos(yw)); sd = V(math.cos(yw), 0, -math.sin(yw)); w = g("side", [.7, -.7] if mode == "swap" else -.6)
        eye = o - fw * g("radius", 2.1) + sd * w + V(0, g("height", .25), 0); P = o + fw * g("lead", 2.5)
    elif mode == "matchcut": eye = V(*D["eye"]); P = V(*D["look"])
    if mode in ("drone", "spline7") and D.get("bank"): a, b = spline(D["points"], max(0, u - .03))[1], spline(D["points"], min(1, u + .03))[1]; roll = -deg(math.asin(clamp(np.cross(a, b)[1], -1, 1))) * VAL(D["bank"], u)
    if np.linalg.norm((P - eye)[[0, 2]]) < 1e-5: P = P + V(1e-3, 0, 1e-3)
    return V(*eye, *P, clamp(fov, 5, 140)), roll
def _moving(mode): return mode in ("chase", "steadicam", "first", "third", "shoulder")


def _raw(st, p, shot, f, h, legacy):
    act = [D for D in st.camera if D["range"][0] <= f <= D["range"][1] and D["mode"] not in ("lock",)]
    act = [D for D in act if D["range"][0] >= shot["range"][0] - 1e-6 or not shot.get("cut", True)]
    if not act: 
        prev = [D for D in st.camera if D["mode"] != "lock" and shot["range"][0] <= D["range"][0] and D["range"][1] < f]
        if not prev: return legacy()
        return directive(st, max(prev, key=lambda D: D["range"][1]), max(D["range"][1] for D in prev), p, h)  # hold the last directed pose
    D = act[-1]; cam, roll = directive(st, D, f, p, h); n = D.get("blend", 0)
    if n and f < D["range"][0] + n:
        w = smooth((f - D["range"][0]) / n); old = [q for q in st.camera if q is not D and q["mode"] != "lock" and q["range"][0] < D["range"][0] and q["range"][0] >= shot["range"][0]]
        c0, r0 = directive(st, old[-1], min(f, old[-1]["range"][1]), p, h) if old else legacy(); cam = c0 + (cam - c0) * w; roll = r0 + (roll - r0) * w
    return cam, roll


def lens(st, f, cam, roll):
    t = st.time("camera", f); s = st.value("camera.sensor", t, 24.); fov = st.value("camera.fov", t, cam[6]); mm = st.value("camera.focal", t)
    if mm is not None: fov = focal_to_fov(mm, s)
    if not 1 <= fov <= 170: raise ValueError(f"camera.fov {fov:.1f} at frame {f:g} is outside the lens limits")
    return float(clamp(fov, 1, 170))


def locks(st, f):
    return [L for L in st.v.get("cameraLocks", []) if L["range"][0] <= f <= L["range"][1]]


def _want(st, L, f, p, h):
    """Lock point. A list of keyed targets blends focus smoothly from one subject to the next."""
    ks = L["to"]
    if isinstance(ks, list) and ks and isinstance(ks[0], dict):
        i = max([0, *[j for j, k in enumerate(ks) if k["t"] <= f]]); P = st.point(ks[i]["target"], f, p, h); n = ks[i].get("blend", 0)
        if i and n and f < ks[i]["t"] + n: Q = st.point(ks[i - 1]["target"], f, p, h); P = Q + (P - Q) * smooth((f - ks[i]["t"]) / n)
        return P
    return st.point(ks, f + (L.get("lead", 3) if L.get("style") == "predictive" else 0), p, h)


def resolve(p, shot, f, h, legacy):
    """legacy() returns the untouched v6 camera. Everything here layers on top of it."""
    import engine7, fx7
    st = p["_v7"]; r = p["render"]; aspect = r["width"] / r["height"]; t = st.time("camera", f); cam, roll = _raw(st, p, shot, f, h, legacy); cam = np.array(cam, float)
    D = next((D for D in reversed(st.camera) if D["mode"] == "dollyzoom" and D["range"][0] <= f <= D["range"][1]), None); cam[6] = cam[6] if D else lens(st, f, cam, roll); roll += st.value("camera.roll", t, 0.)
    if st.has("camera.position"): cam[:3] = st.value("camera.position", t, cam[:3])
    if st.has("camera.target"): cam[3:6] = st.value("camera.target", t, cam[3:6])
    k = st.value("camera.distance", t, 1.)
    if k != 1: cam[:3] = cam[3:6] + (cam[:3] - cam[3:6]) * k
    off = st.value("camera.offset", t)
    if off is not None: fw, rt, up = basis(cam, 0); d = rt * off[0] + up * off[1] + fw * off[2]; cam[:3] += d; cam[3:6] += d
    act = locks(st, f); hv = st.value("camera.handheld", t, 0.) or 0.
    if hv: s = f / p["fps"]; cam[:3] += V(*[noise(s * (.8 + .1 * i), 40 + i) * hv for i in range(3)]); cam[3:6] += V(*[noise(s * (1.1 + .1 * i), 50 + i) * hv for i in range(3)])
    bob = st.value("camera.bob", t, 0.)
    if bob: s = f / p["fps"] * 6.2; cam[[1, 4]] += abs(math.sin(s)) * .045 * bob; roll += math.sin(s) * .5 * bob
    I = fx7.impulse(st, f, cam[6]); eye0 = cam[:3].copy()
    if I is not None: fw, rt, up = basis(cam, 0); d = rt * I["x"] + up * I["y"] + fw * I["z"]; cam[:3] += d; cam[3:6] += d; roll += I["roll"]; cam[6] = clamp(cam[6] + I["fov"], 2, 160)
    for L in act:  # occlusion recovery before framing, so the lock is solved from the final eye
        P = _want(st, L, f, p, h)
        if L.get("avoid"): cam[:3] = clear(p, st, f, cam[:3], P, h, L)
        w = L.get("_w") or engine7._ramp(*L["range"], L.get("blend", 0), L.get("strength", 1.)); L["_w"] = w; k = w(f) * st.value("camera.strength", t, 1.)
        if k <= 0: continue
        A = L.get("anchor", (.5, .5)); A = np.asarray(st.value("camera.anchor", t, V(*A, 0)[:3] if len(A) == 2 else V(*A)), float)[:2]
        if L.get("style") in ("soft", "predictive") and L.get("deadZone", .04): A = _soft(st, p, shot, L, f, h, cam, roll, A, aspect, legacy)
        if L.get("horizon"): roll = 0.
        T = aim_at(cam[:3], P, cam[6], roll, A, aspect); fa = (cam[3:6] - cam[:3]) / np.linalg.norm(cam[3:6] - cam[:3]); fb = (T - cam[:3]) / np.linalg.norm(T - cam[:3]); q = fa + (fb - fa) * k; dist = np.linalg.norm(P - cam[:3])
        axis = L.get("axis")
        if axis == "yaw": q[1] = fa[1]
        elif axis == "pitch": q[[0, 2]] = fa[[0, 2]]
        cam[3:6] = cam[:3] + q / np.linalg.norm(q) * dist
    if I is not None and (I["yaw"] or I["pitch"]) and not any(L.get("style", "hard") == "hard" and I["protect"] for L in act):
        d = cam[3:6] - cam[:3]; n = np.linalg.norm(d); y = math.atan2(d[0], d[2]) + rad(I["yaw"]); q = clamp(math.asin(d[1] / n) + rad(I["pitch"]), -1.5, 1.5); cam[3:6] = cam[:3] + V(math.sin(y) * math.cos(q), math.sin(q), math.cos(y) * math.cos(q)) * n
    return cam, roll


def _soft(st, p, shot, L, f, h, cam, roll, A, aspect, legacy):
    """Damped anchor: the subject may drift inside the dead zone. Stateless exponential window, reset at cuts."""
    lag = L.get("damping", 5.); lo = max(L["range"][0], shot["range"][0]); acc, wt = V(0, 0, 0), 0.; P = _want(st, L, f, p, h)
    for k in range(9): w = math.exp(-k / 2.6); acc += _want(st, L, max(lo, f - k * lag / 3), p, h) * w; wt += w
    c = np.array(cam); c[3:6] = aim_at(cam[:3], acc / wt, cam[6], roll, A, aspect); q = project(c, roll, aspect, 1., P)
    if q is None: return A
    d = V(q[0] / aspect, q[1]) - A; m = L.get("deadZone", .04); n = np.linalg.norm(d); return A + (d * min(1, m / n) if n > 1e-9 else 0)


def clear(p, st, f, eye, target, h, cfg):
    """Pull the eye in front of voxels and of procedural set pieces."""
    import camera5, objects7
    if h is not None: eye = camera5.avoid_obstacles(eye, target, h, cfg.get("avoid"))
    rows = objects7.rows(st, f, p, h); skip = cfg.get("ignore") or []
    if p.get("ghost"): import ghostfilm; rows = rows + ghostfilm.scenery(p, f)
    if rows:
        d = eye - target; n = np.linalg.norm(d); hit = objects7.ray_block(rows, target + d / n * .45, d / n, n)
        if hit < n - .45: eye = target + d / n * max(.7, hit + .45 - .2)
    return eye


def focus(st, p, f, base, h, cam):
    """(focus distance, lens blur) with rack-focus targets."""
    t = st.time("camera", f); d = st.value("camera.focus", t); ks = st.v.get("focus")
    if d is None and ks: P = _want(st, dict(to=ks), f, p, h); fw = cam[3:6] - cam[:3]; d = float((P - cam[:3]) @ fw / np.linalg.norm(fw))
    return base if d is None else float(max(.05, d))
