"""Danger 7 • scalable props with grips, parent switching and explicit ownership.

Ownership: either the object is parented to a hand (hand drives prop) or a hand is locked to the
object's grip (prop drives hand). Both at once is a cycle and is rejected at compile time.
`ACTOR.handR.fk` parents to the hand BEFORE locks, which is a legal way to hand over.
"""
import math
import numpy as np
import animations as anim
from ik6 import _blend_mat
from timeline7 import smooth
V = lambda *v: np.array(v, float)
RED, SILVER, IVORY, BLACK, STEEL = (.84, .019, .012), (.76, .78, .81), (.84, .79, .69), (.008, .008, .011), (.24, .26, .31)
LETTERS = ("01110111010000110", "10000101010001001", "10000101010001111", "10000101010001001", "01110111011101001")

# sockets are [point, outward normal]. The normal lets a palm rest ON the surface instead of inside it.
KINDS = {
    "can": dict(size=(.23, .37, .23), sockets=dict(grip=[(-.088, -.03, -.070), (-.783, 0, -.622)], top=[(0, .186, -.095), (0, 1, 0)], center=[(0, 0, 0), None])),
    "cube": dict(size=(1, 1, 1), sockets=dict(grip=[(0, .5, 0), (0, 1, 0)], center=[(0, 0, 0), None], top=[(0, .5, 0), (0, 1, 0)])),
    "sofa": dict(size=(3.2, 1.2, 1.25), sockets=dict(seat=[(0, .47, .05), None], seatR=[(-.92, .47, .05), None], seatL=[(.92, .47, .05), None], grip=[(0, 0, 0), None], center=[(0, .5, 0), None])),
    "chair": dict(size=(.9, 1.4, .9), sockets=dict(seat=[(0, .55, .02), None], grip=[(0, 0, 0), None], center=[(0, .5, 0), None])),
    "boxes": dict(size=(1, 1, 1), sockets=dict(grip=[(0, 0, 0), None], center=[(0, 0, 0), None])),
}


def kind(spec):
    k = spec.get("kind", "cube")
    if k in KINDS: return KINDS[k]
    it = anim.ITEMS.get(k)
    if it is None:
        import difflib
        hint = difflib.get_close_matches(k, [*KINDS, *anim.ITEMS], 1); raise ValueError(f"Unknown object kind '{k}'." + (f" Try '{hint[0]}'." if hint else " Known: " + ", ".join([*KINDS, *anim.ITEMS])))
    bx = np.array([b[:6] for b in it[0]], float) / 16; lo = np.minimum(bx[:, :3], bx[:, 3:]).min(0); hi = np.maximum(bx[:, :3], bx[:, 3:]).max(0)
    return dict(size=tuple(hi - lo), sockets=dict(grip=[(0, 0, 0), None], grip2=[(0, -.22, 0), None], tip=[(0, it[1] / 16, 0), None], center=[tuple((lo + hi) / 2), None]))


def sockets(spec):
    out = {k: [np.array(p, float), None if n is None else np.array(n, float)] for k, (p, n) in kind(spec)["sockets"].items()}
    for k, v in (spec.get("sockets") or {}).items(): out[k] = [np.array(v[0] if isinstance(v[0], (list, tuple)) else v, float), None]
    return out


def scale(st, o, f):
    v = st.value(f"{o['name']}.scale", st.time(f"prop:{o['name']}", f), 1.); v = np.ones(3) * v if np.isscalar(v) else np.asarray(v, float)
    if o.get("fit"): r = np.array(o["fit"], float) / np.array(kind(o)["size"]); v = v * (r if o.get("aspect") == "free" else np.min(r))
    if o.get("inheritScale") and o.get("parent") in st.objects: v = v * scale(st, st.objects[o["parent"]], f)
    return v


def _attached(st, o, i, f, p, e):
    """Pose of the PIVOT (default: grip) under parent key i."""
    ks = o["_parents"]; k = ks[i]; t = st.time(f"prop:{o['name']}", f); par = k.get("parent")
    if par in (None, "world"): P, R = V(0, 0, 0), np.eye(3)
    else: P, R = st.frame(par, f, p, e)
    if k.get("preserve") and i:  # keep the world pose at the moment of the switch
        w0, r0 = _attached(st, o, i - 1, k["t"], p, e); Pk, Rk = (V(0, 0, 0), np.eye(3)) if par in (None, "world") else st.frame(par, k["t"], p, e)
        return P + R @ (Rk.T @ (w0 - Pk)), R @ Rk.T @ r0
    base = st.value(f"{o['name']}.position", t, V(*k.get("offset", o.get("at", (0, 0, 0)))))
    rot = st.value(f"{o['name']}.rotation", t, V(*k.get("rotation", o.get("rotation", (0, 0, 0)))))
    Q = anim.turn(rot) if k.get("space") == "world" else R @ anim.turn(rot); P = P + (np.eye(3) if k.get("space") == "world" else R) @ np.asarray(base, float)
    if k.get("at"): so = sockets(o); P = P + Q @ ((so.get(o.get("pivot", "grip"), so["grip"])[0] - so[k["at"]][0]) * scale(st, o, f))  # this socket touches the parent
    return P, Q


def pose(st, o, f, p=None, e=None):
    key = ("obj", o["name"], f)
    if key in st.cache: return st.cache[key]
    ks = o["_parents"]; i = max([0, *[j for j, k in enumerate(ks) if k["t"] <= f]]); P, R = _attached(st, o, i, f, p, e)
    if i + 1 < len(ks) and ks[i + 1].get("glide"):  # travel continuously toward the next attachment
        k = ks[i + 1]; w = smooth((f - ks[i]["t"]) / max(1e-6, k["t"] - ks[i]["t"])); P1, R1 = _attached(st, o, i + 1, f, p, e); P, R = P + (P1 - P) * w, _blend_mat(R, R1, w)
    elif i and ks[i].get("blend"):
        w = smooth((f - ks[i]["t"]) / ks[i]["blend"])
        if w < 1: P0, R0 = _attached(st, o, i - 1, f, p, e); P, R = P0 + (P - P0) * w, _blend_mat(R0, R, w)
    S=scale(st,o,f)
    if "velocity" in o:
        import studio10
        seconds=(st.time("prop:"+o["name"],f)-o.get("launch",o.get("from",0)))/st.fps
        if seconds>=0:
            half=np.array(kind(o)["size"])*S*.5
            floor=o.get("floor",0)+float(np.abs(R[1])@half)
            launch=np.array(P,float)
            launch[1]-=floor
            P=studio10.ballistic([*launch,*o["velocity"]],seconds,o.get("gravity",9.81),
                                 o.get("bounce",.46),o.get("friction",.24))
            P[1]+=floor
    st.cache[key] = (P, R, S); return st.cache[key]


def socket(st, o, name, f, p=None, e=None, size=None):
    P, R, S = pose(st, o, f, p, e); so = sockets(o)
    if name not in so: raise ValueError(f"{o['name']} has no socket '{name}'. Known: {', '.join(so)}")
    pivot = so.get(o.get("pivot", "grip"), so["grip"])[0]; q, n = so[name]; w = P + R @ ((q - pivot) * S)
    return w if n is None or size is None else w + R @ n * (2 / 16 * size)


def present(st, a, f):
    """Is this actor drawn at f? Props declared `with=ACTOR` vanish and return with their owner."""
    if not a.get("from", 0) <= f < a.get("until", 1e9) or not st.value(a["name"] + ".visible", st.time("actor:" + a["name"], f), True): return False
    if st.p.get("ghost"): import ghostfilm; return bool(ghostfilm.visible(a, f))
    return True


def rows(st, f, p, e, first=700):
    from rig7 import solid
    out = []
    for gi, o in enumerate(st.objects.values()):
        t = st.time(f"prop:{o['name']}", f)
        if not o.get("from", -1e9) <= f < o.get("until", 1e9) or not st.value(o["name"] + ".visible", t, True): continue
        if o.get("with") and not present(st, st.actors[o["with"]], f): continue
        P, R, S = pose(st, o, f, p, e); piv = sockets(o).get(o.get("pivot", "grip"), sockets(o)["grip"])[0]; em = float(st.value(o["name"] + ".emit", t, o.get("emit", 0))); grp = first + gi * 3
        def B(c, d, col, M=np.eye(3), e_=0, g=0, r=.045, k=0): out.append(solid(P + R @ ((np.array(c, float) - piv) * S), np.array(d, float) / 2 * (S if M is None or np.allclose(M, np.eye(3)) else V(S[0], S[1], S[2]) if np.allclose(M[1], [0, 1, 0]) else np.mean(S)), R @ M, col, e_ + em, g, grp + k, r))
        kd = o.get("kind", "cube")
        if kd == "can": _can(B)
        elif kd == "sofa": _sofa(B, 3, o.get("color"))
        elif kd == "chair":
            c = o.get("color", (.22, .12, .05)); B((0, .48, 0), (.9, .14, .9), c); B((0, 1, -.38), (.9, .9, .14), c)
            for x in (-.36, .36):
                for z in (-.36, .36): B((x, .21, z), (.13, .42, .13), c)
        elif kd == "cube": B((0, 0, 0), (1, 1, 1), o.get("color", (.5, .5, .5)), g=o.get("gloss", 0), r=.2)
        else:
            for x0, y0, z0, x1, y1, z1, c, e0, g in (o["boxes"] if kd == "boxes" else anim.ITEMS[kd][0]):
                B(V(x0 + x1, y0 + y1, z0 + z1) / 32, V(x1 - x0, y1 - y0, z1 - z0) / 16, c, e_=e0, g=g, r=.8)
    return out


def _can(B):
    for j in range(8):
        N = anim.turn([0, 22.5 * j, 0]); B((0, 0, 0), (.046, .326, .224), RED, N, .128, .038)
        for t in (-1, 1): B((0, t * .169, 0), (.042, .02, .202), SILVER, N, 0, .19)
    for y in (-.113, .108): B((0, y, .113), (.092, .009, .006), IVORY, e_=.44)
    B((0, .184, .023), (.058, .009, .061), BLACK); B((0, .188, -.036), (.039, .01, .071), STEEL)
    for j, row in enumerate(LETTERS):
        i = 0
        while i < len(row):  # run-length boxes: same lettering, about half the geometry
            if row[i] == "1":
                n = 1
                while i + n < len(row) and row[i + n] == "1": n += 1
                B((.013 * (j - 2), .011 * (i + (n - 1) / 2 - 8), .114), (.014, .011 * n + .001, .006), IVORY, e_=.5, k=1); i += n
            else: i += 1


def _sofa(B, n, color):
    w = n * .92; c = np.array(color or (.285, .063, .033)); B((0, .21, -.14), (w + .42, .25, .852), c * .4); B((0, .72, -.47), (w, .91, .25), c * .32)
    for sg in (-1, 1):
        x = sg * (w / 2 + .155); B((x, .51, 0), (.32, .56, 1.23), c * .48); B((x, .809, 0), (.34, .075, 1.24), c * .8)
        for z in (-.41, .44): B((x, .11, z), (.19, .22, .18), (.079, .027, .018))
    for i in range(n):
        x = (i - (n - 1) / 2) * .92; k = c * (1 + .092 * math.cos(i * 4.7))
        for y, z, h, d, a in ((.39, -.025, .16, .669, 0), (.825, -.291, .73, .226, -9)): B((x, y, z), (.907, h, d), k, anim.turn([a, 0, 0]), k=1)


def ray_block(rows, o, d, reach):
    """Nearest hit of a ray against renderer rows (procedural furniture). Returns distance or reach."""
    if not len(rows): return reach
    r = np.asarray(rows, float); M = r[:, 6:15].reshape(-1, 3, 3); q = np.einsum("nij,nj->ni", M, r[:, :3] - o); v = M @ d; v = np.where(np.abs(v) < 1e-9, 1e-9, v); h = r[:, 3:6]
    a, b = (q - h) / v, (q + h) / v; lo = np.minimum(a, b).max(1); hi = np.maximum(a, b).min(1); ok = (hi >= lo) & (lo > 0); return float(min(reach, lo[ok].min())) if ok.any() else reach
