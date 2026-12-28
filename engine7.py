"""Danger 7 • evaluated project state shared by rig, face, camera, props and effects."""
import numpy as np
import animations as anim
from timeline7 import Track, TimeMap, smooth
import properties7 as props


class Layer:
    def __init__(s, spec, curves):
        s.path, s.mode, s.axis, s.label = spec["path"], spec.get("mode", "replace"), spec.get("axis"), spec.get("layer")
        s.range, s.blend, s.weight = spec.get("range"), float(spec.get("blend", 0)), spec.get("weight", 1.)
        s.track = Track(s.path, spec.get("type", "scalar"), spec["keys"], ease=spec.get("ease", "auto"), curves=curves,
                        **{k: spec[k] for k in ("before", "after", "offset", "rate", "rotation") if k in spec})
        s.wt = Track(s.path + ":weight", "scalar", s.weight) if isinstance(s.weight, list) else None
    def w(s, t):
        w = s.wt.at(t) if s.wt else s.weight
        if s.range:
            a, b = s.range
            if t < a or t > b: return 0.
            if s.blend: w *= smooth((t - a) / s.blend) * smooth((b - t) / s.blend)
        return w
    def apply(s, t, base):
        w = s.w(t)
        if w <= 0: return base
        v = s.track.at(t)
        if s.track.type in ("bool", "enum"): return v if w >= .5 else base
        if base is None: base = v
        v = np.asarray(v, float) if isinstance(v, list) else v
        if s.axis is not None or not np.isscalar(v) or not np.isscalar(base):
            b = np.ones(3) * base if np.isscalar(base) else np.asarray(base, float).copy()
            if s.axis is not None:
                i = s.axis; b[i] = b[i] + (_mix(s.mode, b[i], v) - b[i]) * w; return b
            return b + (_mix(s.mode, b, v) - b) * w
        return base + (_mix(s.mode, base, v) - base) * w
def _mix(mode, a, b): return a + b if mode == "add" else a * b if mode == "multiply" else b


class State:
    def __init__(s, p):
        v = p["v7"]; s.p, s.v, s.cache, s.curves = p, v, {}, v.get("curves", {}); s.fps = p["fps"]
        s.tracks = {}
        for spec in v.get("tracks", []): s.tracks.setdefault(spec["path"], []).append(Layer(spec, s.curves))
        s.maps = {}
        for r in v.get("time", []): s.maps.setdefault(r["domain"], []).append(TimeMap(*r["range"], r["keys"], r.get("preserveDuration", False), r.get("ease", "smooth"), s.curves))
        s.actors = {a["name"]: a for a in p["actors"]}; s.objects = {o["name"]: o for o in v.get("objects", [])}
        for o in s.objects.values(): o["_parents"] = sorted(o.get("parents") or [dict(t=-1e9, parent=o.get("parent"))], key=lambda k: k["t"]); o["_parents"][0].setdefault("t", -1e9)
        s.locks, s.channel_locks, s.follow = {}, {}, {}
        for i, L in enumerate(v.get("locks", [])):
            L = dict(L); lo, hi = L["range"]; L["w"] = _ramp(lo, hi, L.get("blend", 4), L.get("strength", 1.)); L["from"] = lo; L["id"] = L.get("id", f"lock{i}")
            L.setdefault("priority", 0); L.setdefault("offset", [0, 0, 0]); L.setdefault("head", .55); L.setdefault("shoulders", .12); L.setdefault("headLag", 3)
            if L["type"] == "channel": s.channel_locks.setdefault(L["actor"], []).append(L)
            else: s.locks.setdefault((L["actor"], L["part"]), []).append(L)
        for F in v.get("follow", []):
            F = {"from": -1e9, "to": 1e9, "lag": 4, "amount": .6, "limit": [14, 14, 14], **F}; s.follow.setdefault(F["actor"], []).append(F)
        s.inertial={path.split(".")[0] for path in s.tracks if path.endswith(".inertia")}
        s._limbs = {n: any(q.startswith(n + ".limb") for q in s.tracks) for n in s.actors}
        s.cuts = [0, *[sh["range"][0] for sh in p["shots"] if sh.get("cut", True)]]
        s.camera = v.get("camera", []); s.events = v.get("events", []); s.markers = v.get("markers", {})
    # ---- channels
    def has(s, *paths): return any(q in s.tracks for q in paths)
    def has_limb(s, n): return s._limbs.get(n, False)
    def value(s, path, t, base=None):
        for L in s.tracks.get(path, ()): base = L.apply(t, base)
        return base
    get = value
    # ---- time domains: output -> scene (global, then shot) -> actor -> bone/face, camera, prop, effects
    def time(s, domain, t):
        for m in s.maps.get(domain, ()): t = m.at(t)
        return t
    def scene_time(s, out):
        t = s.time("global", out)
        for i, sh in enumerate(s.p["shots"]):
            if f"shot:{i}" in s.maps and sh["range"][0] <= t < sh["range"][1]: t = min(sh["range"][1] - 1e-4, max(sh["range"][0], s.time(f"shot:{i}", t))); break
        return t
    def duration(s, n):
        """Output frames needed to reach source frame n (ramps with preserveDuration=false lengthen or shorten the film)."""
        out = n
        for m in s.maps.get("global", ()):
            if not m.preserve: out += (m.hi - m.lo) - m.acc[-1]
        return out
    def cut(s, f): return max([c for c in s.cuts if c <= f], default=0)
    # ---- spatial references
    def frame(s, ref, f, p=None, e=None):
        """World origin and rotation of 'Actor.bone', 'Actor.bone.fk', 'Actor.mouth' or an object."""
        parts = ref.split("."); n = parts[0]; p = p or s.p
        if n in s.objects:
            import objects7
            P, R, S = objects7.pose(s, s.objects[n], f, p, e); return (objects7.socket(s, s.objects[n], parts[1], f, p, e) if len(parts) > 1 else P), R
        if n not in s.actors: raise ValueError(f"Unknown reference '{ref}'")
        bone = parts[1] if len(parts) > 1 else "head"; a = s.actors[n]; limbs = props.ALIASES.get(bone, bone)[:4] in ("armR", "armL", "fore", "hand", "legR", "legL", "shin", "foot", "elbo", "knee", "feet", "sole")
        if a.get("_v7") is not None:  # head, mouth, eyes and torso are solved before the limbs, so a hand may follow a prop that touches the mouth
            import rig7
            b, sc, _ = rig7.skeleton(a, f, p, e, False if "fk" in parts[2:] else True if limbs else "body")
        else: b, sc, _ = anim.skeleton(a, f, p, e)
        sz = b.size["head"] / 16 if getattr(b, "size", None) else np.ones(3) * sc; o, M = b["head"]
        if bone == "eyes": return o + M @ (np.array([0, 2., 4]) * sz), M
        if bone == "mouth": return o + M @ (np.array([0, .55, 4.1]) * sz), M
        if bone == "head": return o + M @ (np.array([0, 4., 0]) * sz), M
        if bone in ("feet", "soles"): return (b["footR"][0] + b["footL"][0]) / 2, b["body"][1]
        bone = {"hip": "body", "chest": "torso"}.get(props.ALIASES.get(bone, bone), props.ALIASES.get(bone, bone))
        if bone == "torso": return o - M @ np.zeros(3) - b["torso"][1] @ (np.array([0, 4., 0]) * sc), b["torso"][1]
        if bone not in b: raise ValueError(f"Unknown bone in '{ref}'. Known: {', '.join(b)}")
        return b[bone]
    def point(s, ref, f, p=None, e=None, skip=None, size=None):
        if isinstance(ref, (list, tuple)):
            if ref and isinstance(ref[0], str): return np.mean([s.point(r, f, p, e) for r in ref], 0)  # group target
            return np.array(ref, float)
        if ref.split(".")[0] in s.objects:
            import objects7
            q = ref.split("."); o = s.objects[q[0]]; return objects7.socket(s, o, q[1] if len(q) > 1 else "center", f, p or s.p, e, size)
        return np.array(s.frame(ref, f, p, e)[0], float)


def _ramp(lo, hi, n, strength):
    st = Track("strength", "scalar", strength) if isinstance(strength, list) else None
    def w(f):
        if f < lo or f > hi: return 0.
        k = st.at(f) if st else strength
        if n: k *= smooth((f - lo) / n if lo > 0 else 1.) * smooth((hi - f) / n)
        return k
    return w


def attach(p, pixels, folder=None):
    """Bind v7 data to a loaded danger.scene.1. Scenes without a `v7` block never reach this code."""
    st = State(p); p["_v7"] = st
    for i, a in enumerate(p["actors"]):
        a["_v7"] = st; a["_index"] = i
        if a.get("fingers"):
            a["_digitColor"]={}
            for q in "RL":
                x,y=(36,62) if q=="L" and not a.get("_legacy") else (44,30)
                patch=pixels[i,y:y+2,x:x+(3 if a.get("arms")=="slim" else 4)]
                rgb=patch[patch[:,:,3]>=100,:3]
                if len(rgb): a["_digitColor"][q]=(np.median(rgb,axis=0)/255.)**2.2
        if a.get("face7") or any(q.startswith(a["name"] + ".face") for q in st.tracks) or any(k == (a["name"], "eyes") for k in st.locks):
            import face7
            face7.prepare(a, pixels[i], folder)
    return st
