"""Danger 7 • scalable skeleton, curved limbs, locks and natural follow-through.

Solve order (later stages win, documented in V7.md):
  pose -> channel locks -> follow-through -> size -> root/hip lock -> gaze -> feet -> hands
Within one limb, higher `priority` wins, then the later declaration.
"""
import math
import numpy as np
import animations as anim
import ik6
from timeline7 import smooth, clamp

class Bones(dict):
    """Bone dict plus per-bone size vectors and lock diagnostics."""
    size = None; scale = None; report = None
FEET = 12.
def V(*v): return np.array(v, float)
LEN = dict(arm=4., fore=5., leg=6., shin=6.)


def limb(st, name, key, t):
    g = lambda k, d: st.get(f"{name}.{key}.{k}", t, d)
    return dict(bend=g("bend", 0.), side=g("bendSide", 0.), at=g("bendAt", .5), taper=g("taper", 0.), twist=g("twist", 0.), stretch=g("stretch", 1.), volume=g("volume", 1.))


def pose(st, a, f):
    """12x3 pose matrix with per-bone time ramps, additive rotation tracks, channel locks and lag."""
    n = a["name"]; t = st.time(f"actor:{n}", f); m = anim.active(a, t)
    for b, i in anim.I.items():
        if i < 1: continue
        if b=="spin": b="body"
        key = f"bone:{n}.{b}"
        if key in st.maps: m[i] = anim.active(a, st.time(key, t))[i]
        bt = st.time(key, t); path = f"{n}.{b}.rotation"
        if path in st.tracks: m[i] = st.value(path, bt, m[i])
    return m, t


def settled(st, a, f):
    m, t = pose(st, a, f); n = a["name"]
    if n in st.inertial:
        import studio10
        studio10.inertia(st,a,f,m,t,pose,anim.I)
    for L in st.channel_locks.get(n, ()):
        if L["bone"] in ("handR","handL"):continue
        w = L["w"](f)
        if w > 0:
            hold = pose(st, a, L["from"])[0]; i = anim.I["spin" if L["bone"]=="body" else L["bone"]]
            for ax in L["axes"]: m[i, ax] += (hold[i, ax] - m[i, ax]) * w
    for F in st.follow.get(n, ()):
        if not F["from"] <= f <= F["to"]: continue
        i = anim.I[F["bone"]]; lag = F["lag"]; acc = np.zeros(3); wt = 0.; cut = st.cut(f)
        parent = lambda mm: mm[anim.I["torso"]] if F["bone"] != "torso" else np.zeros(3)
        for k in range(7):  # finite, stateless window: identical after any seek
            w = math.exp(-k / 2.2); tt = max(cut, f - k * lag / 3); mm = pose(st, a, tt)[0]; acc += (mm[i] + parent(mm)) * w; wt += w
        d = np.clip(acc / wt - (m[i] + parent(m)), -np.array(F["limit"]), F["limit"])
        env = smooth((f - F["from"]) / 4) * smooth((F["to"] - f) / 4) if F["to"] < 1e8 else smooth((f - F["from"]) / 4) if F["from"] > 0 else 1
        m[i] += d * F["amount"] * env
    return m, t


def bone_size(st, n, bone, t, S):
    v = st.value(f"{n}.{bone}.scale", t, 1.); v = np.ones(3) * v if np.isscalar(v) else np.asarray(v, float)
    return S * v


def skeleton(a, f, p=None, e=None, locks=True):
    """Drop-in replacement for animations.skeleton on actors that carry v7 data."""
    st = a["_v7"]; n = a["name"]; key = (n, f, locks)
    hit = st.cache.get(key)
    if hit is not None: return hit
    m, t = settled(st, a, f)
    k = st.value(f"{n}.scale", t, 1.); S = (np.ones(3) * k if np.isscalar(k) else np.asarray(k, float)) * float(a.get("scale", 1))
    s = float(np.prod(S)) ** (1 / 3) / 16; u = 1 / 16.
    size = {b: bone_size(st, n, b, t, S) for b in ("body", "torso", "head", "armR", "armL", "foreR", "foreL", "handR", "handL", "legR", "legL", "shinR", "shinL", "footR", "footL")}
    if a.get("inheritScale"):  # opt in. Default compensates the parent, so children never scale twice
        rel = {b: size[b] / S for b in size}
        for b, par in (("head", "torso"), ("armR", "torso"), ("armL", "torso"), ("foreR", "armR"), ("foreL", "armL"), ("handR", "foreR"), ("handL", "foreL"), ("shinR", "legR"), ("shinL", "legL"), ("footR", "shinR"), ("footL", "shinL")):
            rel[b] = rel[b] * rel[par]
        size = {b: rel[b] * S for b in rel}
    arm = 3 if a.get("arms") == "slim" else 4
    L = {q: limb(st, n, q, t) for q in ("limbArmR", "limbArmL", "limbLegR", "limbLegL")} if st.has_limb(n) else None
    ln = lambda b: LEN[b[:-1]] * u * size[b][1] * (L[("limbArm" if b[:3] in ("arm", "for") else "limbLeg") + b[-1]]["stretch"] if L else 1)
    # The palm sits 5px below the elbow; a bigger hand moves it by its own size.
    fore_len = lambda q: (4 * size["fore" + q][1] + 1 * size["hand" + q][1]) * u * (L["limbArm" + q]["stretch"] if L else 1)
    shin_len = lambda q: (4 * size["shin" + q][1] + 2 * size["foot" + q][1]) * u * (L["limbLeg" + q]["stretch"] if L else 1)
    yaw = float(anim.track(a.get("bodyYaw", [[0, 0]]), t)[0]); yaw = float(st.value(f"{n}.yaw", t, yaw))
    for B in st.locks.get((n, "body"), ()):
        w = B["w"](f)
        if w > 0 and locks:
            tgt = st.point(B["to"], f, p, e, skip=n); org = anim.track(a["position"], t); want = math.degrees(math.atan2(tgt[0] - org[0], tgt[2] - org[2]))
            yaw += ((want - yaw + 180) % 360 - 180) * w
    Y = anim.rotation(y=math.radians(yaw)); R0 = Y @ anim.turn(m[1])
    A = {q: R0 @ anim.turn(m[anim.I["leg" + q]]) for q in "RL"}; K = {q: A[q] @ anim.turn(m[anim.I["shin" + q]]) for q in "RL"}
    # Lowest sole relative to the hip decides planting, using the real scaled leg.
    low = 0.
    for q in "RL":
        rA, rK = R0.T @ A[q], R0.T @ K[q]; knee = rA @ V(0, -ln("leg" + q), 0); hx, hz = 1.6 * u * size["foot" + q][0], 2 * u * size["foot" + q][2]
        low = min(low, -2 * u * S[1], min((rA @ V(0, -ln("leg" + q), z))[1] for z in (-2 * u * size["leg" + q][2], 2 * u * size["leg" + q][2])), min((knee + rK @ V(x, -shin_len(q), z))[1] for x in (-hx, hx) for z in (-hz, hz)))
    base_pos = np.asarray(st.value(f"{n}.position", t, anim.track(a["position"], t)), float) + Y @ m[0] * float(np.mean(S))
    rest = 12 * u * S[1]
    hip_h = -low if a.get("plant", True) else rest
    if not a.get("plant", True): hip_h = max(ln("legR") + shin_len("R"), ln("legL") + shin_len("L")) if st.has(f"{n}.scale", f"{n}.legR.scale", f"{n}.shinR.scale") and a.get("pivot", "feet") == "feet" else rest
    piv = a.get("pivot", "feet")
    if piv != "feet":  # keep a chosen point of the UNSCALED body fixed while size changes
        y0 = {"hip": 12, "center": 16, "head": 28}.get(piv, piv if isinstance(piv, (int, float)) else 0) * u * float(a.get("scale", 1))
        base_pos = base_pos + V(0, y0 * (1 - S[1] / float(a.get("scale", 1))), 0)
    hip = base_pos + V(0, hip_h, 0) + R0 @ V(0, -u * S[1], 0) + V(0, u * S[1], 0)
    for B in st.locks.get((n, "hip"), ()):
        w = B["w"](f)
        if w > 0 and locks: hip = hip + (st.point(B["to"], f, p, e, skip=n) + np.asarray(B["offset"]) - hip) * w
    if locks is True:  # pelvis correction: sink just enough for planted feet to reach (at most 0.12 of leg length)
        sink = 0.
        for q, sx in (("R", -1), ("L", 1)):
            for C in st.locks.get((n, "foot" + q), ()):
                w = C["w"](f); l = ln("leg" + q) + shin_len(q)
                if w <= 0: continue
                g = skeleton(a, C["from"], p, e, False)[0]["foot" + q][0] if C["to"] == "here" else None if C["to"] == "ground" else st.point(C["to"], f, p, e, skip=n)
                o = hip + R0 @ (V(sx * 2 * S[0], 0, 0) * u)
                if g is None: ft = o + K[q] @ V(0, -shin_len(q), 0) + A[q] @ V(0, -ln("leg" + q), 0); gy = ik6.ground_height(e, ft[0], ft[2], ft[1]) if e is not None else None; g = V(ft[0], base_pos[1] if gy is None else gy, ft[2])
                d = np.asarray(g) + C["offset"] - o; far = np.linalg.norm(d) - l * .9975
                if far > 0: hz = d[0] ** 2 + d[2] ** 2; need = -d[1] - math.sqrt(max(0, (l * .9975) ** 2 - hz)); sink = max(sink, min(need, .12 * l) * w)
        hip = hip - V(0, max(0., sink), 0)
    b = Bones(); b.size = size; b.scale = S; b.report = []; b.limb = L; off = lambda q: np.asarray(st.value(f"{n}.{q}.offset", t, V(0, 0, 0)), float) * u
    T = R0 @ anim.turn(m[2]); b["body"] = (hip, R0); b["torso"] = (hip + R0 @ off("torso"), T)
    head = b["torso"][0] + T @ (V(0, 12 * u * size["torso"][1], 0) + off("head")); b["head"] = (head, T @ anim.turn(m[3]))
    def place_arm(q, X, B, o=None):
        o = b["arm" + q][0] if o is None else o; el = o + X @ V(0, -ln("arm" + q), 0); b["arm" + q] = (o, X); b["fore" + q] = (el, B)
        b["hand" + q] = (el + B @ V(0, -fore_len(q), 0), B); b["elbow" + q] = (el, ik6._blend_mat(X, B, .5))
    def place_leg(q, X, B, o=None):
        o = b["leg" + q][0] if o is None else o; el = o + X @ V(0, -ln("leg" + q), 0); b["leg" + q] = (o, X); b["shin" + q] = (el, B)
        b["foot" + q] = (el + B @ V(0, -shin_len(q), 0), B); b["knee" + q] = (el, ik6._blend_mat(X, B, .5))
    def shoulders(T):
        for q, sx in (("R", -1), ("L", 1)):
            o = b["torso"][0] + T @ (V(sx * (4 * size["torso"][0] + arm / 2 * size["arm" + q][0]), 12 * size["torso"][1] - 2 * size["arm" + q][1], 0) * u + off("arm" + q))
            X = T @ anim.turn(m[anim.I["arm" + q]]); place_arm(q, X, X @ anim.turn(m[anim.I["fore" + q]]), o)
    shoulders(T)
    for q, sx in (("R", -1), ("L", 1)): place_leg(q, A[q], K[q], hip + R0 @ (V(sx * 2 * S[0], 0, 0) * u + off("leg" + q)))
    b.gaze = None
    if locks:
        if a.get("lookAt") or a.get("ik") or a.get("terrainIK"): ik6.apply(a, b, s, f, p, e); 
        for G in st.locks.get((n, "eyes"), ()):
            w = G["w"](f)
            if w <= 0: continue
            tgt = st.point(G["to"], f, p, e, skip=n); o, H = b["head"]; eye = o + H @ (V(0, 2, 4) * u * size["head"]); d = tgt - eye; d /= max(1e-6, np.linalg.norm(d))
            loc = b["torso"][1].T @ d; yw = math.degrees(math.atan2(loc[0], max(1e-3, loc[2]))); pt = math.degrees(-math.asin(clamp(loc[1], -1, 1)))
            lead = G["w"](f - G["headLag"])  # eyes arrive first, then the head, then the shoulders
            want = anim.turn(V(clamp(pt, -38, 38) * G["head"], clamp(yw, -68, 68) * G["head"], 0)); H2 = ik6._blend_mat(H, b["torso"][1] @ want, lead * G["head"] ** .5 if G["head"] else 0)
            if G["shoulders"]:
                sh = G["w"](f - 2 * G["headLag"]) * G["shoulders"]; T2 = b["torso"][1] @ anim.turn(V(0, clamp(yw, -50, 50) * sh, 0)); b["torso"] = (b["torso"][0], T2); shoulders(T2)
            b["head"] = (o, H2); eye = o + H2 @ (V(0, 2, 4) * u * size["head"]); lc = H2.T @ (tgt - eye); r = max(.05, abs(lc[2]))
            b.gaze = (clamp(lc[0] / r / .55, -1, 1), clamp(lc[1] / r / .55, -1, 1), w)
        for q in "RL" if locks is True else "":
            for part, place, l1, l2 in (("foot", place_leg, ln("leg" + q), shin_len(q)), ("hand", place_arm, ln("arm" + q), fore_len(q))):
                cons = [(C["priority"], i, C) for i, C in enumerate(st.locks.get((n, part + q), ()))]
                for _, _, C in sorted(cons, key=lambda c: c[:2]):
                    w = C["w"](f)
                    if w <= 0: continue
                    now = b[part + q][0]; pin = C["to"] == "here"
                    if pin: goal = np.array(skeleton(a, C["from"], p, e, False)[0][part + q][0])
                    elif C["to"] == "ground":
                        gy = ik6.ground_height(e, now[0], now[2], now[1]) if e is not None else None; goal = V(now[0], gy if gy is not None else base_pos[1], now[2])
                    else: goal = st.point(C["to"], f, p, e, skip=n, size=float(np.mean(size[part + q])))
                    goal = goal + np.asarray(C["offset"], float); root = b[("arm" if part == "hand" else "leg") + q][0]
                    aim = now + (goal - now) * w; reach = np.linalg.norm(goal - root); ok = abs(l1 - l2) <= reach <= (l1 + l2) * .9995
                    if part == "hand": pole = root + b["torso"][1] @ V((-1 if q == "R" else 1) * .45, -.35, -.9)
                    else: pole = root + b["body"][1] @ V(0, -.2, 1.2)
                    if C.get("pole") is not None: pole = np.asarray(C["pole"], float)
                    _, end, R1, R2 = ik6.solve_two_bone(root, aim, l1, l2, pole, .9998)
                    place(q, R1, R2)
                    b.report.append(dict(lock=C["id"], limb=part + q, target=goal.tolist(), error=float(np.linalg.norm(b[part + q][0] - goal)) if w >= .999 else None, reachable=bool(ok), strength=w))
    for q in "RL":
        name="hand"+q
        path=f"{n}.{name}.rotation"
        if path in st.tracks:
            origin,frame=b[name]
            def wrist(at):
                local=st.time(f"bone:{n}.{name}",st.time("actor:"+n,at))
                return np.array(st.value(path,local,np.zeros(3)),float)
            angles=wrist(f)
            for lock in st.channel_locks.get(n,()):
                if lock["bone"]!=name:continue
                weight=lock["w"](f)
                if weight>0:
                    held=wrist(lock["from"])
                    for axis in lock["axes"]:
                        angles[axis]+=((held[axis]-angles[axis]+180)%360-180)*weight
            b[name]=(origin,frame @ anim.turn(angles))
    if len(st.cache) > 512: st.cache.clear()
    st.cache[key] = (b, s, m); return b, s, m


def body(a, idx, f, p=None, e=None):
    """Renderer rows. Rigid voxel limbs by default; a limb with bend/taper/twist becomes texel-aligned 2px slices."""
    st = a["_v7"]; n = a["name"]; b, s, _ = skeleton(a, f, p, e); t = st.time(f"actor:{n}", f); u = 1 / 16.; size = b.size
    if not st.value(f"{n}.visible", t, True): return []
    arm = 3 if a.get("arms") == "slim" else 4; old = bool(a.get("_legacy")); coat = a.get("layer", True) and not old; rows = []; rim = a.get("rim", 1)
    tint = st.value(f"{n}.tint", t, a.get("tint", [1, 1, 1])); glow = st.value(f"{n}.emit", t, a.get("emit", 0))
    def part(o, M, off, dims, uv, uv2, sz, voff=0, head=False, mirror=False, foot=0, shrink=0, thick=None, pad=0.):
        for k, w in enumerate((uv, uv2)):
            if w is None or (k and not coat and not (head and old)): continue
            g = np.ones(3) * ((.5 if head else .26) if k else -shrink); g[1] = min(g[1], pad) if pad else g[1]
            half = (np.array(dims) / 2 + g) * u * sz
            if thick is not None: half = half * [thick[0], 1, thick[1]]
            rows.append([*(o + M @ (np.array(off, float) * u * sz)), *half, *M.T.ravel(), *w, *dims, k, head and not k, idx, mirror, voff, glow, idx, *tint, idx, foot and not k, rim, 0, 0, 0])
    o, M = b["torso"]; part(o, M, [0, 6, 0], [8, 12, 4], (16, 16), (16, 32), size["torso"])
    o, M = b["head"]; part(o, M, [0, 4, 0], [8, 8, 8], (0, 0), (32, 0), size["head"], 0, True)
    for q in "RL":
        left = q == "L" and not old; mir = q == "L" and old
        for up, lo, end, w, uv, uv2, cut, c0 in (("arm", "fore", "hand", arm, (32, 48) if left else (40, 16), (48, 48) if left else (40, 32), 4, 2.), ("leg", "shin", "foot", 4, (16, 48) if left else (0, 16), (0, 48) if left else (0, 32), 4, 0.)):
            oA, MA = b[up + q]; oB, MB = b[lo + q]; oE = b[end + q][0]; sA, sB, sE = size[up + q], size[lo + q], size[end + q]
            L = b.limb and b.limb[("limbArm" if up == "arm" else "limbLeg") + q]; shr = .01 * (q == "L" and up == "leg")
            if L and any(abs(L[k]) > 1e-4 for k in ("bend", "side", "taper", "twist")) or L and abs(L["stretch"] - 1) > 1e-4:
                _curved(part, L, oA, MA, oB, MB, sA, sB, sE, w, uv, uv2, up, mir, c0, b[end+q][1] if up=="arm" and st.has(f"{n}.hand{q}.rotation") else None); continue
            if up == "arm": part(oA, MA, [0, -1, 0], [w, 6, 4], uv, uv2, sA, 0, mirror=mir)
            else: part(oA, MA, [0, -3, 0], [w, 6, 4], uv, uv2, sA, 0, mirror=mir, shrink=shr)
            if up=="arm" and st.has(f"{n}.hand{q}.rotation"):
                part(oB,MB,[0,-2,0],[w,4,4],uv,uv2,sB,6,mirror=mir)
                part(oE,b[end+q][1],[0,0,0],[w,2,4],uv,uv2,sE,10,mirror=mir)
            elif np.allclose(sB, sE): part(oB, MB, [0, -3, 0], [w, 6, 4], uv, uv2, sB, 6, mirror=mir, foot=up == "leg", shrink=shr)
            else:  # independent hand or foot: split on a texel row, overlap hidden inside
                part(oB, MB, [0, -2, 0], [w, 4, 4], uv, uv2, sB, 6, mirror=mir, shrink=shr); oC = oB + MB @ V(0, -4 * u * sB[1], 0)
                part(oC, MB, [0, -1, 0], [w, 2, 4], uv, uv2, sE, 10, mirror=mir, foot=up == "leg", shrink=shr)
            oJ, MJ = b[("elbow" if up == "arm" else "knee") + q]; part(oJ, MJ, [0, 0, 0], [w, 4, 4], uv, None, np.minimum(sA, sB), 4, mirror=mir, shrink=.03)
        fingers(st, a, b, q, t, idx, rows, arm)
    if a.get("hair") or a.get("cloth") or ((a.get("emotions") or a.get("blinkRate")) and not a.get("_face7")):
        import cfx
        for part, bone in (("hair", "head"), ("cloth", "torso")):
            if a.get(part): only = {k: v for k, v in a.items() if k not in ("hair", "cloth", "_mood", "blinkRate") or k == part}; rows += cfx.accessories(only, b, float(np.mean(size[bone])) / 16 * float(np.mean(st.value(f"{n}.{part}.scale", t, 1.))), idx, f)
        if not a.get("_face7") and (a.get("emotions") or a.get("blinkRate")): rows += cfx.accessories({k: v for k, v in a.items() if k not in ("hair", "cloth")}, b, s, idx, f)
    if a.get("cape"): rows += anim.cape(a, b, s, f, 200 + idx)
    hs = float(st.value(f"{n}.held.scale", t, 1.))
    rows += anim.held(a, b, s * hs, f, 100 + idx) + anim.worn(a, b, s * float(st.value(f"{n}.wear.scale", t, 1.)), f, 400 + idx)
    if a.get("_face7"):
        import face7
        rows += face7.rows(a, idx, f, b, p, e)
    return rows


def _curved(part, L, oA, MA, oB, MB, sA, sB, sE, w, uv, uv2, up, mir, c0, wrist=None):
    """Share the exact same knots on both sides of the joint. Preserve UV rows."""
    u=1/16
    stretch=L["stretch"]
    vol=stretch**(-.5*L["volume"])
    at=clamp(L["at"],.001,.999)
    def knot(y):
        x=clamp((y-c0)/(12-c0))
        q=x/at if x<=at else (1-x)/(1-at)
        base=(oA-MA[:,1]*((y-c0)*sA[1]*stretch*u) if y<=6 else
              oB-MB[:,1]*((min(y,10)-6)*sB[1]+max(0,y-10)*sE[1])*stretch*u)
        frame=ik6._blend_mat(MA,MB,x)
        bump=frame @ V(L["side"],0,L["bend"])*smooth(q)*u
        return base+bump,frame,x
    points=[knot(y) for y in range(0,13,2)]
    axes=[]
    lengths=[]
    for (a,A,_),(b,_,_) in zip(points,points[1:]):
        length=np.linalg.norm(a-b)
        axes.append((a-b)/length if length>1e-8 else A[:,1])
        lengths.append(max(length,1e-6))
    for i,axis in enumerate(axes):
        a,A,x=points[i]; b,B,y=points[i+1]
        z=(A+B)[:,2]; z-=axis*(axis@z)
        if np.linalg.norm(z)<1e-7:
            z=np.eye(3)[np.argmin(np.abs(axis))]
            z-=axis*(axis@z)
        z/=np.linalg.norm(z)
        R=np.column_stack([np.cross(axis,z),axis,z])
        xm=(x+y)*.5
        R=R@anim.rotation(y=math.radians(L["twist"]*xm))
        sz=np.array(sA if i<3 else sB if i<5 else sE,float)
        sz[[0,2]]*=vol*(1-L["taper"]*xm)
        def cover(j):
            if not 0<=j<6:return 0.
            cosine=clamp(axis@axes[j],-1.,1.)
            return min(.46*lengths[i],.012*lengths[i]+u*max(sz[0],sz[2])*2*math.sqrt((1-cosine)/max(.001,1+cosine)))
        top,bottom=cover(i-1),cover(i+1)
        center=(a+b+axis*(top-bottom))*.5
        sz[1]=(lengths[i]+top+bottom)/(2*u)
        if i==5 and wrist is not None:
            R=wrist
            center=oB-MB[:,1]*(4*sB[1]+sE[1])*stretch*u
            sz[1]=sE[1]*stretch
        part(center,R,[0,0,0],[w,2,4],uv,uv2,sz,2*i,mirror=mir,foot=up=="leg" and i==5,pad=.02)


def fingers(st, a, b, q, t, idx, rows, arm):
    """Four three-joint chains plus an opposed two-joint thumb."""
    if not a.get("fingers"): return
    name="hand"+q
    path=a["name"]+"."+name
    t=st.time("bone:"+path,t)
    control=lambda k,v: float(st.value(path+"."+k,t,v))
    value=a.get("curl",.28)
    curl=control("curl",value.get(q,.28) if isinstance(value,dict) else value)
    spread=control("spread",.12)
    origin,M=b[name]
    sz=b.size[name].copy()/16
    if b.limb:sz[1]*=b.limb["limbArm"+q]["stretch"]
    side=1 if q=="R" else -1
    col=a.get("_digitColor",{}).get(q,a.get("_skin",[.6,.4,.3]))
    for i,digit in enumerate(("index","middle","ring","pinky","thumb")):
        amount=clamp(control(digit,curl))
        if i==4:
            root=V(side*(arm*.5-.1),.05,.66)
            R=M@anim.rotation(y=math.radians(-side*56),z=math.radians(side*(45-35*amount)))
            segments=((.91,40),(.74,60))
        else:
            root=V(side*(1.5-i)*arm/4.2,-.87,.58)
            R=M@anim.rotation(z=math.radians(side*(1.5-i)*spread*17))
            k=(.95,1.,.91,.75)[i]
            segments=((k*.93,62),(k*.72,74),(k*.54,44))
        start=origin+M@(root*sz)
        for length,angle in segments:
            R=R@anim.rotation(x=math.radians(-angle*amount))
            end=start-R[:,1]*(length*sz[1])
            half=V(arm*.098,length*.5+.065,.37)*sz
            rows.append(solid((start+end)*.5,half,R,col,group=idx))
            start=end


def solid(center, half, M, tint, emit=0., gloss=0., group=0, rim=.6):
    """Untextured box with stable flat color (u=7 marks it for the tracer: no per-index tone noise)."""
    r = anim.plain(center, half, M, tint, emit, gloss, group, rim); r[15] = 7; return r
