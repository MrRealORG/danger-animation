"""Danger 7 • compact direction language -> editable keyed scene.

    python danger7.py compile scenes/v7/face.d7       writes the expanded JSON
Text is parsed by a fixed grammar. Nothing is evaluated, imported or executed.
"""
import difflib, json, math, os, re
from pathlib import Path
import properties7 as props
from properties7 import PropertyError, near
from timeline7 import CURVES, SPECIAL, parse_time
ROOT = Path(__file__).resolve().parent
FORMAT = "danger.scene.7"
CAMERA_WORDS = {"follow": "chase", "dolly_zoom": "dollyzoom", "vertigo7": "dollyzoom", "first": "firstperson", "third": "thirdperson", "shoulder_swap": "swap", "orbital_rise": "rise", "counter_orbit": "counter", "bullet_time": "bullet", "zoom_through": "through", "fly": "drone", "match_cut": "matchcut", "tracking": "low"}


class Issue(dict):
    def __str__(s): return f"line {s.get('line', '?')}: {s.get('path', '')}: {s['message']}" + (f" | legal: {s['legal']}" if s.get("legal") else "") + (f" | try: {s['suggestion']}" if s.get("suggestion") else "")
class CompileError(ValueError):
    def __init__(s, issues): s.issues = issues; super().__init__("\n".join(map(str, issues)))


def tokens(line):
    """Split on spaces, keeping quotes, [..], (..) together. '#' starts a comment outside quotes."""
    out, cur, depth, q = [], "", 0, None
    for i, ch in enumerate(line):
        if q: q = None if ch == q else q; cur += ch if q else ""; continue
        if ch in "\"'": q = ch; continue
        if ch == "#" and not depth and (not cur or cur.endswith("=")) and not re.match(r"#[0-9a-fA-F]{6}\b", line[i:]): break
        depth += (ch in "[(") - (ch in ")]")
        if depth < 0: raise ValueError(f"unmatched '{ch}'")
        if ch.isspace() and not depth:
            if cur: out.append(cur); cur = ""
        else: cur += ch
    if depth or q: raise ValueError("unclosed bracket or quote")
    if cur: out.append(cur)
    return out


def split(text):
    """Comma split at depth zero."""
    out, cur, d = [], "", 0
    for ch in text:
        d += (ch in "[(") - (ch in ")]")
        if ch == "," and not d: out.append(cur.strip()); cur = ""
        else: cur += ch
    return out + ([cur.strip()] if cur.strip() else [])


def boolean(v):
    if str(v).lower() in ("true", "yes", "on", "1"): return True
    if str(v).lower() in ("false", "no", "off", "0"): return False
    raise ValueError(f"'{v}' is not true or false")


class Compiler:
    def __init__(s, folder=ROOT, name="scene"):
        s.folder, s.issues, s.line, s.path = Path(folder), [], 0, ""; s.p = None; s.name = name
        s.v = dict(version=7, tracks=[], time=[], locks=[], camera=[], cameraLocks=[], events=[], objects=[], follow=[], markers={}, curves={}); s.film = dict(fps=30, frames=None); s.actors = []; s.shots = []; s.look = {}; s.render = {}; s.ops = []; s.extra = {}; s.dim = "void"; s.touched = {}
    # ---- helpers
    def err(s, msg, legal=None, hint=None): s.issues.append(Issue(line=s.line, path=s.path, message=msg, legal=legal, suggestion=hint))
    def T(s, x): return parse_time(x, s.film["fps"], s.v["markers"])
    def names(s): return [a["name"] for a in s.actors], [o["name"] for o in s.v["objects"]]
    def vec(s, x, n=3):
        q = [float(props.number(v)) for v in split(x.strip("()[]"))]
        if n and len(q) != n: raise ValueError(f"expected {n} numbers, got '{x}'")
        return q
    def curve(s, name):
        if name.startswith("bezier(") or name.startswith("("): 
            c = s.vec(name[name.index("("):], 4)
            if not (0 <= c[0] <= 1 and 0 <= c[2] <= 1): raise ValueError("Bezier handle x values must stay in 0..1 so time never runs backwards")
            return c
        if name.startswith("points("): return {"points": [s.vec(q, 2) for q in split(name[7:-1])]}
        if name.startswith("weighted("): a = s.vec(name[8:], 0); return {"power": a[0], "balance": a[1] if len(a) > 1 else .5}
        if name.startswith("spring("): a = s.vec(name[6:], 0); return {"spring": dict(zeta=a[0], cycles=a[1] if len(a) > 1 else 2.2)}
        name = {"bezier": "soft"}.get(name, name); known = [*CURVES, *SPECIAL, *s.v["curves"]]
        if name not in known: raise PropertyError(f"Unknown curve '{name}'", ", ".join(known), near(name, known))
        return name
    def value(s, x, spec, path):
        ty = spec[0]
        if ty == "bool": return boolean(x)
        if ty == "enum": return x
        if ty == "color": return s.vec(x) if x[0] in "([" else x
        if x[0] in "([":
            v = s.vec(x)
            for q in v:
                if spec[2] is not None and not spec[2] <= q <= spec[3]: raise PropertyError(f"{path} = {q:g} is out of range", f"{spec[2]:g} to {spec[3]:g} {spec[4]}")
            return v
        return props.number(x, spec, path)
    def ref(s, x):
        """Check a spatial reference such as can.grip or GamerGG19.eyes."""
        if x in ("here", "ground"): return x
        if x[0] in "([":
            q = split(x[1:-1]); return [s.ref(v) for v in q] if not re.match(r"^-?[\d.]", q[0]) else s.vec(x)
        A, O = s.names(); n = x.split(".")[0]
        if n not in A + O: raise PropertyError(f"Unknown reference '{x}'", ", ".join(A + O), near(n, A + O))
        q = x.split(".")
        if n in O and len(q) > 1:
            import objects7
            so = objects7.sockets(next(o for o in s.v["objects"] if o["name"] == n))
            if q[1] not in so: raise PropertyError(f"{n} has no socket '{q[1]}'", ", ".join(so), near(q[1], so))
        if n in A and len(q) > 1 and props.ALIASES.get(q[1], q[1]) not in (*props.BONES, "eyes", "mouth", "feet", "soles", "elbowR", "elbowL", "kneeR", "kneeL"): raise PropertyError(f"Unknown bone '{q[1]}'", ", ".join([*props.BONES, "eyes", "mouth"]), near(q[1], [*props.BONES, "eyes", "mouth"]))
        return x
    def add(s, path, type, keys, mode="replace", axis=None, **k):
        """Insert keys. Same channel and mode merge into one editable track; the new range wins."""
        tr = dict(path=path, type=type, keys=keys, mode=mode, line=s.line, **({"axis": axis} if axis is not None else {}), **{a: b for a, b in k.items() if b is not None})
        if "range" not in tr and "layer" not in tr and not ({"before", "after", "rate", "offset"} & set(tr)):
            for q in s.v["tracks"]:
                if q["path"] == path and q["mode"] == mode and q.get("axis") == axis and "range" not in q and "layer" not in q and not ({"before", "after", "rate", "offset"} & set(q)):
                    lo, hi = keys[0][0], keys[-1][0]; old = [list(x) for x in q["keys"] if not lo <= x[0] <= hi]; pre = [x for x in old if x[0] < lo]; new = [list(x) for x in keys]
                    # separate lines are separate moves: hold between them, never drift
                    if pre: pre[-1][2:] = ["hold"]
                    if len(pre) < len(old): new[-1][2:] = ["hold"]
                    q["keys"] = sorted(old + new, key=lambda x: x[0]); return q
        s.v["tracks"].append(tr); return tr
    # ---- entry
    def run(s, text):
        lines, src = expand(text, s.folder); pend = []
        for i, raw in zip(src, lines):
            s.line, s.path = i, ""
            if raw.startswith("!!"): s.err(raw[2:]); continue
            try: tk = tokens(raw)
            except ValueError as ex: s.err(str(ex)); continue
            if tk: pend.append((i, tk))
        # Declarations first, so markers, curves and names can be used above the line that defines them.
        first = ("film", "base", "actor", "object", "marker", "curve", "set", "look", "block", "light", "shot", "option")
        for stage in (("film", "base"), ("curve", "marker"), ("actor", "object"), first):
            for i, tk in pend:
                if tk[0] in stage and not (stage is first and tk[0] in ("film", "base", "curve", "marker", "actor", "object")): s._do(i, tk, s.declare)
        end = s.film["frames"] or (s.p and s.p["shots"][-1]["range"][1])
        for i, tk in pend:
            if tk[0] not in first: s._do(i, tk, s.direct)
        s.end = end or int(math.ceil(max([48, *[k[0] for t in s.v["tracks"] for k in t["keys"]], *[c["range"][1] for c in s.v["camera"]]])))
        s.checks()
        if s.issues: raise CompileError(s.issues)
        return s.scene()
    def _do(s, i, tk, fn):
        s.line, s.path = i, tk[0]
        try: fn(tk)
        except PropertyError as ex: s.err(str(ex), ex.legal, ex.hint)
        except (ValueError, KeyError, IndexError, TypeError) as ex: s.err(str(ex) if not isinstance(ex, IndexError) else "this line is incomplete")
    @staticmethod
    def kv(tk):
        pos, k = [], {}
        for t in tk:
            m = re.match(r"^([A-Za-z_][\w.]*)=(.*)$", t, re.S)
            if m: k[m[1]] = m[2]
            else: pos.append(t)
        return pos, k
    def declare(s, tk):
        w = tk[0]; pos, k = s.kv(tk[1:])
        if w == "film":
            for a, b in k.items():
                if a == "fps": s.film["fps"] = int(b)
                elif a == "frames": s.film["frames"] = int(b)
                elif a == "seconds": s.film["frames"] = round(float(b) * s.film["fps"])
                elif a == "title": s.extra["title"] = b
                elif a == "size": x, y = b.lower().split("x"); s.render.update(width=int(x), height=int(y))
                elif a == "dimension": s.dim = b
                else: raise PropertyError(f"Unknown film option '{a}'", "fps, frames, seconds, title, size, dimension", near(a, ["fps", "frames", "seconds", "title", "size", "dimension"]))
        elif w == "base":
            f = (s.folder / pos[0]).resolve(); s.p = json.loads(f.read_text()); s.film["fps"] = s.p["fps"]; import danger; danger.relocate(s.p, f.parent, s.folder.resolve()); s.actors = s.p["actors"]
        elif w == "marker": s.v["markers"][pos[0]] = parse_time(pos[1], s.film["fps"], s.v["markers"])
        elif w == "curve": s.v["curves"][pos[0]] = s.curve(pos[1])
        elif w == "actor": s.actor(pos, k)
        elif w == "object": s.object(pos, k)
        elif w == "set":
            for a, b in k.items():
                if a in ("samples", "spatial", "width", "height", "fps", "shutter"): s.render[a] = int(float(b))
                elif a == "adaptive": s.render[a] = boolean(b)
                else: raise PropertyError(f"Unknown render setting '{a}'", "samples, spatial, shutter, width, height, fps, adaptive")
        elif w == "look":
            for a, b in k.items(): props.lookup("look." + a); s.look[a] = s.vec(b) if b[0] in "([" else float(b)
        elif w == "option":
            for a, b in k.items():
                if a not in ("reducedFlash", "reducedShake", "shakeCap"): raise PropertyError(f"Unknown option '{a}'", "reducedFlash, reducedShake, shakeCap")
                s.v[a] = float(b) if a == "shakeCap" else boolean(b)
        elif w == "block": s.ops.append(dict(op="fill", at=[int(x) for x in s.vec(k["at"])], to=[int(x) for x in s.vec(k.get("to", k["at"]))], block=pos[0], **({"frame": s.T(k["frame"])} if "frame" in k else {})))
        elif w == "light": s.v.setdefault("lights", []).append([*s.vec(k["at"]), *[c * float(k.get("power", 1)) for c in s.vec(k.get("color", "(1,.85,.65)"))], float(k.get("radius", 8))])
        elif w == "shot": a, b = pos[0].split(".."); s.shots.append(dict(name=" ".join(pos[1:]) or f"shot {len(s.shots) + 1}", range=[int(s.T(a)), int(s.T(b))], cut=boolean(k.get("cut", "true"))))
    def actor(s, pos, k):
        n = pos[0]; old = next((a for a in s.actors if a["name"] == n), None); a = old if old is not None else dict(name=n, position=[[0, 0, 0, 0]])
        if old is None or "skin" in k:
            sk = k.pop("skin", n); c = [ROOT / "assets/skins/danger" / f"{sk}.png", ROOT / "assets/skins" / f"{sk}.png", s.folder / sk]; f = next((q for q in c if q.is_file()), None)
            if f is None: opts = [q.stem for q in [*(ROOT / "assets/skins/danger").glob("*.png"), *(ROOT / "assets/skins").glob("*.png")]]; raise PropertyError(f"Skin '{sk}' was not found", None, near(sk, opts))
            a["skin"] = os.path.relpath(f, s.folder); import PIL.Image as I; im = I.open(f).convert("RGBA"); a["arms"] = "slim" if im.height == 64 and im.getpixel((54, 20))[3] == 0 else "classic"
        for q, b in k.items():
            if q == "at": a["position"] = [[0, *s.vec(b)]]
            elif q == "yaw": a["bodyYaw"] = [[0, float(b)]]
            elif q == "scale": a["scale"] = props.number(b, props.SIZE, n + ".scale")
            elif q in ("plant", "layer", "fingers", "inheritScale"): a[q] = boolean(b)
            elif q in ("springHz","damping"):
                a[q]=props.number(b,props.S(4.5,.1,30,"Hz","Spring frequency") if q=="springHz" else props.S(.58,0,5,"ratio","Damping"),n+"."+q)
            elif q == "arms": a[q] = b
            elif q == "face": a["face7"] = dict(mode=b) if b != "off" else None
            elif q in ("rim", "blinkRate", "curl", "wrist"): a[q] = float(b)
            elif q == "blink": a["blinkRate"] = float(b)
            elif q == "pivot": a[q] = b
            elif q == "hold": a["hold"] = dict(right=b)
            elif q == "holdL": a.setdefault("hold", {})["left"] = b
            elif q == "wear": a["wear"] = b.split(",")
            elif q == "clip": a.setdefault("clips", []).append(dict(clip=b, at=0, blend=0))
            else: raise PropertyError(f"Unknown actor option '{q}'", "skin, at, yaw, scale, plant, arms, face, blink, pivot, hold, holdL, wear, clip, fingers, curl, wrist, rim, layer, inheritScale, springHz, damping")
        if old is None: s.actors.append(a)
    def object(s, pos, k):
        import objects7
        o = dict(name=pos[0], kind=k.pop("kind", pos[0]))
        if o["name"] in ("camera", "look") or o["name"] in s.names()[0]: raise ValueError(f"'{o['name']}' is already used")
        for q, b in k.items():
            if q in ("at", "rotation", "fit"): o[q] = s.vec(b)
            elif q == "velocity": o[q]=s.vec(b)
            elif q in ("floor","gravity","bounce","friction","launch"):
                lo,hi={"floor":(-1e5,1e5),"gravity":(.01,1000),"bounce":(0,.94),"friction":(0,1),"launch":(0,1e8)}[q]
                o[q]=props.number(b,props.S(0,lo,hi,"","Ballistic motion"),q)
            elif q == "parent": o[q] = b
            elif q == "scale": s.add(o["name"] + ".scale", "scalar", [[0, props.number(b, props.SIZE, o["name"] + ".scale")]])
            elif q in ("pivot", "aspect"): o[q] = b
            elif q == "with":
                if b not in s.names()[0]: raise PropertyError(f"with={b} needs an actor declared above", ", ".join(s.names()[0]), near(b, s.names()[0]))
                o[q] = b
            elif q == "color": o[q] = s.vec(b)
            elif q in ("emit", "gloss", "from", "until"): o[q] = float(b)
            elif q == "inheritScale": o[q] = boolean(b)
            else: raise PropertyError(f"Unknown object option '{q}'", "kind, at, rotation, parent, with, scale, pivot, fit, aspect, color, emit, gloss, from, until, inheritScale, velocity, launch, floor, gravity, bounce, friction")
        objects7.kind(o); s.v["objects"].append(o)
    # ---- directions
    def direct(s, tk):
        A, O = s.names(); m = re.match(r"^(@?[\w.+@-]+?)\.\.(@?[\w.+@-]+)$", tk[0]); lo = hi = None
        if m: lo, hi = s.T(m[1]), s.T(m[2]); tk = tk[1:]
        elif re.match(r"^(@|-?[\d.]+(f|s|ms)?$)", tk[0]): lo = hi = s.T(tk[0]); tk = tk[1:]
        else: raise PropertyError(f"Lines start with a time range, a marker or a declaration, not '{tk[0]}'", "0..48, @contact, film, actor, object, marker, curve, look, set, shot, base, block, light, option", near(tk[0], ["film", "actor", "object", "marker", "curve", "look", "set", "shot", "base", "block", "light", "option"]))
        if hi < lo: raise ValueError(f"range ends before it starts ({lo:g}..{hi:g})")
        w = tk[0]; s.path = w; pos, k = s.kv(tk[1:]); s.lo, s.hi = lo, hi
        if w == "camera": return s.camera(pos, k)
        if w == "focus": s.v.setdefault("focus", []).append(dict(t=lo, target=s.ref(pos[0]), blend=s.T(k.get("blend", "8")))); s.v["focus"].sort(key=lambda q: q["t"]); return
        if w in ("time", "freeze", "reverse", "slow"): return s.time(w, pos, k)
        if w == "lock": return s.lock(pos, k)
        if w == "attach": return s.attach(pos, k)
        if w in ("impact", "shake", "glitch", "overlay") or w in RECIPE(): return s.event(w, pos, k)
        if w in A and pos: return s.act(w, pos, k)
        if w.endswith(".face") and w.split(".")[0] in A: return s.face(w.split(".")[0], pos, k)
        s.prop(w, pos, k)
    def prop(s, path, pos, k):
        A, O = s.names(); found = props.lookup(path, A, O); lo, hi = s.lo, s.hi; ease = s.curve(k.pop("ease", k.pop("curve", "auto"))); mode = k.pop("mode", None); blend = k.pop("blend", None); only = boolean(k.pop("only", "false")); ext = {q: k.pop(q) for q in ("before", "after") if q in k}; rate = k.pop("rate", None); off = k.pop("timeOffset", None); piv = k.pop("pivot", None); rot = k.pop("interp", None)
        n = path.split(".")[0]
        if piv:
            tgt = next((a for a in s.actors if a["name"] == n), None) or next((o for o in s.v["objects"] if o["name"] == n), None); ok = ("feet", "hip", "center", "head") if n in A else ("grip", "center", "top", "seat")
            if piv not in ok: raise PropertyError(f"pivot '{piv}' is not available for {n}", ", ".join(ok), near(piv, ok))
            if path.count(".") == 1: tgt["pivot"] = piv
        for cp, spec, axis in found:
            s.path = cp; sc = ("scalar", *spec[1:]) if axis is not None else spec; V = lambda x: s.value(x, sc, cp); md = mode; ty = "scalar" if axis is not None else spec[0]
            if "keys" in k:
                keys = []
                for it in split(k["keys"].strip()[1:-1]):
                    q = it.split(":", 1)
                    if len(q) != 2: raise ValueError(f"key '{it}' needs time:value")
                    va, _, e = q[1].partition("~"); t = s.T(q[0]) if not q[0].startswith("+") else lo + s.T(q[0][1:]); keys.append([t, V(va), *([s.curve(e)] if e else [ease] if ease != "auto" else [])])
                bad = [q[0] for q in keys if not lo - 1e-6 <= q[0] <= hi + 1e-6]
                if bad and lo != hi: raise PropertyError(f"key time {bad[0]:g} is outside the line's range", f"{lo:g} to {hi:g}")
            elif "lift" in k or "pulse" in k:  # out and back to neutral
                v = V(k.get("lift", k.get("pulse"))); r = (hi - lo) * .35; base = 1. if spec[4] == "x" else 0.; keys = [[lo, 0., ease], [lo + r, v, ease], [hi - r, v, ease], [hi, 0.]]; md = md or "add"
            elif "add" in k or "by" in k: v = V(k.get("add", k.get("by"))); keys = [[lo, 0., ease], [hi, v]] if hi > lo else [[lo, v]]; md = md or ("multiply" if spec[4] == "x" and "%" in k.get("by", "") else "add")
            elif "match" in k:
                src = props.lookup(k["match"], A, O)[0][0]; q = [t for t in s.v["tracks"] if t["path"] == src]
                keys = [list(x) for t in q for x in t["keys"]] or [[lo, 1.]]
            elif pos:
                m = re.match(r"^(.+?)(?:\.\.|->)(.+)$", pos[0]) if pos[0][0] not in "([" or ")->" in pos[0] or ")..(" in pos[0] else None
                if m and hi > lo: keys = [[lo, V(m[1]), ease], [hi, V(m[2])]] if ease != "auto" else [[lo, V(m[1])], [hi, V(m[2])]]
                elif m: raise ValueError("a value range needs a time range, for example 6..28")
                else: keys = [[lo, V(pos[0])]] if hi <= lo or not only else [[lo, V(pos[0])], [hi, V(pos[0])]]
            else: raise PropertyError(f"{path} needs a value", "1.0..1.2, keys=[0:1,24:1.2], lift=0.3, add=0.3")
            if md is None: md = "add" if spec[0] == "rotation" or ".rotation" in cp or cp.endswith(".offset") else "replace"
            if md not in ("replace", "add", "multiply"): raise PropertyError(f"Unknown mode '{md}'", "replace, add, multiply")
            if ty == "scalar" and any(isinstance(q[1], list) for q in keys): ty = "vector"
            if ty == "vector" and not all(isinstance(q[1], list) for q in keys): keys = [[q[0], q[1] if isinstance(q[1], list) else [q[1]] * 3, *q[2:]] for q in keys]
            s.add(cp, ty, keys, md, axis, range=[lo, hi] if only else [lo, 1e9] if len(keys) == 1 and lo > 0 else None, blend=s.T(blend) if blend else None, rate=float(rate) if rate else None, offset=s.T(off) if off else None, rotation=rot, **ext)
        extra = set(k) - {"keys", "lift", "pulse", "add", "by", "match"}
        if extra: raise PropertyError(f"Unknown option '{sorted(extra)[0]}' for {path}", "keys, ease, curve, mode, blend, only, pivot, before, after, rate, timeOffset, lift, add, match", near(sorted(extra)[0], ["keys", "ease", "curve", "mode", "pivot", "lift"]))
    def camera(s, pos, k):
        import camera5, camera7
        w = pos[0]; lo, hi = s.lo, s.hi; s.path = "camera." + w
        if w == "lock":
            to = s.ref(pos[1] if len(pos) > 1 else k.pop("to")); return s.camlock(to, k)
        mode = CAMERA_WORDS.get(w, w); known = [*camera5.MODES, *camera7.NEW, *CAMERA_WORDS, "lock"]
        if mode not in (*camera5.MODES, *camera7.NEW): raise PropertyError(f"Unknown camera move '{w}'", ", ".join(known), near(w, known))
        D = dict(mode=mode, range=[lo, hi], line=s.line)
        if "target" in k: pos = [w, k.pop("target")]
        if len(pos) > 1: D["target"] = s.ref(pos[1])
        if hi <= lo: raise ValueError("camera moves need a range, for example 0..48")
        lk = {q: k.pop(q) for q in ("lock", "anchor", "style", "deadZone", "damping", "lead", "axis", "horizon", "avoid") if q in k}
        for a, b in k.items():
            if a in ("ease", "curve"): D["ease"] = s.curve(b)
            elif a == "points": D[a] = [s.vec(q) for q in split(b[1:-1])]
            elif a in ("eye", "look", "start", "end"): D[a] = s.vec(b)
            elif a == "past": D[a] = s.ref(b)
            elif a in ("blend", "at"): D[a] = s.T(b)
            elif a in ("angle", "radius", "height", "fov", "bank", "side", "lookAhead", "clear", "tilt", "lift", "dip", "lag"):
                q = b.split(".."); D[a] = [props.number(v) for v in q] if len(q) == 2 else props.number(b)
            else: raise PropertyError(f"Unknown camera option '{a}'", "angle, radius, height, fov, bank, side, points, eye, look, past, start, end, lead, blend, ease, lock, anchor, style, avoid", near(a, ["angle", "radius", "height", "bank", "side", "points", "anchor", "ease", "lock"]))
        need = dict(drone="points", spline7="points", projectile="start", static="eye", through="past", matchcut="eye").get(mode)
        if need and need not in D: raise ValueError(f"camera {w} needs {need}=")
        for a in ("fov",):
            for v in D.get(a, []) if isinstance(D.get(a), list) else [D[a]] if a in D else []: props.number(v, props.CAMERA["fov"], "camera.fov")
        s.v["camera"].append(D)
        if lk:
            t = lk.pop("lock", None); base = pos[1].split(".")[0] if len(pos) > 1 else None
            to = pos[1] if t in (None, "true") else f"{base}.{t}" if t in ("eyes", "head", "mouth", "torso", "handR", "handL", "grip", "center") else t; s.camlock(s.ref(to), lk)
    def camlock(s, to, k):
        L = dict(to=to, range=[s.lo, s.hi], anchor=[.5, .45], style="hard", line=s.line)
        for a, b in k.items():
            if a == "anchor": L[a] = s.vec(b, 2)
            elif a == "style" and b in ("hard", "rock", "soft", "predictive"): L[a] = "hard" if b == "rock" else b
            elif a in ("strength", "damping", "deadZone", "lead", "blend"): L[a] = s.T(b) if a in ("blend", "lead") else float(b)
            elif a == "axis" and b in ("yaw", "pitch"): L[a] = b
            elif a in ("horizon", "avoid"): L[a] = boolean(b)
            else: raise PropertyError(f"Unknown lock option '{a}={b}'", "anchor=(x,y), style=hard|soft|predictive, strength, damping, deadZone, lead, blend, axis=yaw|pitch, horizon, avoid")
        if not all(0 <= v <= 1 for v in L["anchor"]): raise PropertyError("anchor is outside the picture", "0 to 1 on both axes")
        prev = [q for q in s.v["cameraLocks"] if q["range"][1] >= L["range"][0] and q["range"][0] < L["range"][0]]
        if prev and L.get("blend"):  # continuous transfer: one lock whose target changes, never two fighting locks
            q = prev[-1]; ks = q["to"] if isinstance(q["to"], list) and q["to"] and isinstance(q["to"][0], dict) else [dict(t=q["range"][0], target=q["to"])]; q["to"] = ks + [dict(t=L["range"][0], target=to, blend=L["blend"])]; q["range"][1] = max(q["range"][1], L["range"][1])
            if L["anchor"] != q["anchor"]: s.add("camera.anchor", "vector", [[L["range"][0], [*q["anchor"], 0]], [L["range"][0] + L["blend"], [*L["anchor"], 0]]])
        else: s.v["cameraLocks"].append(L)
    def domain(s, k):
        A, O = s.names()
        for q in ("actor", "face", "prop", "bone", "shot"):
            if q in k:
                v = k.pop(q)
                if q in ("actor", "face", "bone") and v.split(".")[0] not in A: raise PropertyError(f"Unknown actor '{v}'", ", ".join(A), near(v, A))
                if q == "prop" and v not in O: raise PropertyError(f"Unknown object '{v}'", ", ".join(O), near(v, O))
                return f"{q}:{v}"
        return None
    def time(s, w, pos, k):
        d = s.domain(k) or (pos.pop(0) if pos and pos[0] in ("global", "camera", "effects") else "global"); lo, hi = s.lo, s.hi; pd = boolean(k.pop("preserveDuration", "false"))
        if w == "freeze": keys = [[lo, 0], [hi, 0]]; ez = "hold"
        elif w == "reverse": keys = [[lo, -1], [hi, -1]]; ez = "hold"
        elif w == "slow": keys = [[lo, 1], [lo + (hi - lo) * .2, float(k.pop("rate", .3))], [hi - (hi - lo) * .25, float(s.v and keys_last(k, .3))], [hi, 1]]; ez = "smooth"
        else:
            r = k.pop("rate"); ez = s.curve(k.pop("ease", "smooth")); r = split(r.strip("[]"))
            keys = [[s.T(q.split(":")[0]), props.number(q.split(":")[1])] for q in r] if ":" in r[0] else [[lo + (hi - lo) * i / max(1, len(r) - 1), props.number(q)] for i, q in enumerate(r)]
        if k: raise PropertyError(f"Unknown time option '{sorted(k)[0]}'", "actor, face, bone, prop, shot, rate, preserveDuration, ease")
        from timeline7 import TimeMap
        TimeMap(lo, hi, keys, pd, ez, s.v["curves"]); s.v["time"].append(dict(domain=d, range=[lo, hi], keys=keys, preserveDuration=pd, ease=ez, line=s.line))
    def lock(s, pos, k):
        A, O = s.names(); q = pos[0].split("."); n = q[0]; s.path = "lock " + pos[0]
        if n not in A: raise PropertyError(f"Locks start on an actor, not '{n}'", ", ".join(A), near(n, A))
        part = props.ALIASES.get(q[1], q[1]) if len(q) > 1 else "hip"; L = dict(actor=n, range=[s.lo, s.hi], line=s.line)
        if len(q) > 2:
            if q[2] != "rotation": raise PropertyError(f"Channel locks hold rotations, not '{q[2]}'", f"{n}.{part}.rotation or .rotation.x")
            L.update(type="channel", bone=part, axes=[props.AXES[q[3]]] if len(q) > 3 else [0, 1, 2]); b = part
            if b not in ("body","torso","head","armR","armL","foreR","foreL","handR","handL","legR","legL","shinR","shinL"): raise PropertyError(f"'{b}' has no rotation channel", "body, torso, head, armR, armL, foreR, foreL, handR, handL, legR, legL, shinR, shinL")
        else:
            part = {"body": "hip"}.get(part, part) if len(q) < 2 or q[1] != "facing" else "body"; ok = ("handR", "handL", "footR", "footL", "hip", "eyes", "facing")
            if part not in (*ok, "body"): raise PropertyError(f"Cannot lock '{part}'", ", ".join(ok), near(part, ok))
            to = s.ref(k.pop("to", "here"))
            if to in ("here",) and part in ("hip", "eyes", "body"): raise ValueError(f"lock {part} needs to=")
            L.update(type="world", part=part, to=to)
        for a, b in k.items():
            if a in ("blend", "headLag"): L[a] = s.T(b)
            elif a in ("strength", "priority", "head", "shoulders"): L[a] = s.keyed(b) if b[0] == "[" else float(b)
            elif a in ("offset", "pole"): L[a] = s.vec(b)
            elif a == "blink": 
                if boolean(b): s.blink(n, s.lo); s.blink(n, max(s.lo + 9, s.hi - 5))
            elif a == "id": L[a] = b
            else: raise PropertyError(f"Unknown lock option '{a}'", "to, blend, strength, offset, pole, priority, head, shoulders, headLag, blink", near(a, ["to", "blend", "strength", "offset", "pole", "priority"]))
        s.v["locks"].append(L)
    def keyed(s, b): return [[s.T(q.split(":")[0]), props.number(q.split(":")[1])] for q in split(b[1:-1])]
    def attach(s, pos, k):
        A, O = s.names(); n = pos[0]; o = next((q for q in s.v["objects"] if q["name"] == n), None); s.path = "attach " + n
        if o is None: raise PropertyError(f"'{n}' is not an object", ", ".join(O), near(n, O))
        ks = o.setdefault("parents", [dict(t=-1e9, parent=o.get("parent"), offset=o.get("at", [0, 0, 0]), rotation=o.get("rotation", [0, 0, 0]))]); to = k.pop("to", "world"); K = dict(t=s.lo, parent=to if to == "world" else s.ref(to), preserve=boolean(k.pop("preserve", "false" if {"offset", "at", "rotation"} & set(k) else "true")))
        for a, b in k.items():
            if a in ("offset", "rotation"): K[a] = s.vec(b)
            elif a == "blend": K[a] = s.T(b)
            elif a == "glide": K[a] = boolean(b)
            elif a == "at": s.ref(f"{n}.{b}"); K["at"] = b
            elif a == "space": K[a] = b
            else: raise PropertyError(f"Unknown attach option '{a}'", "to, preserve, offset, rotation, at, blend, glide, space")
        ks[:] = sorted([q for q in ks if q["t"] != K["t"]] + [K], key=lambda q: q["t"])
    def act(s, n, pos, k):
        w = pos[0]; a = next(q for q in s.actors if q["name"] == n); s.path = f"{n} {w}"; import animations as anim
        if w in ("clip", "pose"):
            c = pos[1]
            if c not in anim.CLIPS: raise PropertyError(f"Unknown clip '{c}'", None, near(c, anim.CLIPS))
            q = dict(clip=c, at=s.lo, blend=s.T(k.pop("blend", "4")), speed=float(k.pop("speed", 1)))
            if s.hi > s.lo: q["length"] = (s.hi - s.lo) * (q["speed"] or 1)
            for b in ("hold", "mirror"):
                if b in k: q[b] = boolean(k.pop(b))
            for b in ("weight", "phase"):
                if b in k: q[b] = float(k.pop(b))
            if w == "pose": q.update(speed=0, phase=q.get("phase", 0)); q.pop("length", None); q["hold"] = True
            a.setdefault("clips", []).append(q); a["clips"].sort(key=lambda q: q["at"])
        elif w == "follow":
            F = dict(actor=n, bone=props.ALIASES.get(pos[1], pos[1]), lag=float(k.pop("lag", 4)), amount=float(k.pop("amount", .6)), limit=s.vec(k.pop("limit", "(14,14,14)"))); F["from"], F["to"] = s.lo, s.hi if s.hi > s.lo else 1e9; s.v["follow"].append(F)
        elif w == "move": s.lo, s.hi = s.lo, s.hi; return s.prop(n + ".position", pos[1:], k)
        elif w == "breath":
            A = float(k.pop("strength", 1)); r = float(k.pop("rate", 40)); keys = [[t, (1.3 if i % 2 else 0) * A] for i, t in enumerate(frange(s.lo, s.hi, r / 2))]; s.add(n + ".torso.rotation", "scalar", keys, "add", 0, layer="breath"); s.add(n + ".torso.scale", "scalar", [[t, 1 + v * .012] for t, v in keys], "multiply", 2, layer="breath")
        else: raise PropertyError(f"Unknown action '{w}'", "clip, pose, follow, move, breath", near(w, ["clip", "pose", "follow", "move", "breath"]))
        if k: raise PropertyError(f"Unknown option '{sorted(k)[0]}'", "speed, blend, hold, mirror, weight, phase, lag, amount, limit")
    def blink(s, n, t):
        for q in "LR": s.v["tracks"].append(dict(path=f"{n}.face.lid{q}.close", type="scalar", mode="add", layer="blink", line=s.line, keys=[[t, 0], [t + 2, 1, "hold"], [t + 3, 1], [t + 6, 0]]))
    def face(s, n, pos, k):
        import face7
        w = pos[0]; s.path = f"{n}.face {w}"
        if w == "blink": return s.blink(n, s.lo)
        if w in ("viseme", "visemes", "say"):
            ks = split(k["keys"][1:-1]); rows = []
            for it in ks:
                t, v = it.split(":"); v = v if v in face7.VISEMES else v.upper() if v.upper() in face7.VISEMES else v
                if v not in face7.VISEMES: raise PropertyError(f"Unknown viseme '{v}'", ", ".join(face7.VISEMES))
                rows.append((s.T(t), face7.VISEMES[v]))
            st = float(k.get("strength", 1)); base = face7.VISEMES["rest"]
            for i, c in enumerate(face7.VCHAN): s.v["tracks"].append(dict(path=f"{n}.face.{c}", type="scalar", mode="add", layer="viseme", line=s.line, keys=([[rows[0][0] - 4, 0, "smooth"]] if rows[0][1] != base else []) + [[t, round((v[i] - base[i]) * st, 4), "smooth"] for t, v in rows] + ([[rows[-1][0] + 5, 0]] if rows[-1][1] != base else [])))
            return
        w = {"silent": "silent_laugh"}.get(w, w); known = [*face7.LAUGHS, *face7.EXPR, "blink", "viseme"]
        if w not in known: raise PropertyError(f"Unknown face performance '{w}'", ", ".join(known), near(w, known))
        if s.hi - s.lo < 4: raise ValueError(f"{w} needs at least 4 frames")
        o = {a: float(k.pop(a)) for a in ("strength", "speed", "seed", "attack", "release") if a in k}
        if "strength" in o and not 0 <= o["strength"] <= 1.5: raise PropertyError("strength is out of range", "0 to 1.5", "0.7")
        o.setdefault("curve", s.curve(k.pop("ease", k.pop("curve", "smooth"))))
        if k: raise PropertyError(f"Unknown face option '{sorted(k)[0]}'", "strength, speed, seed, attack, release, curve", near(sorted(k)[0], ["strength", "speed", "seed"]))
        for c, keys, mode in face7.perform(w, s.lo, s.hi, **o):
            if c.startswith("b."): _, b, ax = c.split("."); path, axis = f"{n}.{b}.rotation", props.AXES[ax]
            elif c.startswith("o."): _, b, ax = c.split("."); path, axis = f"{n}.{b}.offset", props.AXES[ax]
            else: path, axis = f"{n}.{c}", None
            s.v["tracks"].append(dict(path=path, type="scalar", mode=mode, layer=w, line=s.line, keys=keys, **({"axis": axis} if axis is not None else {})))
    def event(s, w, pos, k):
        import copy, fx7
        tgt = k.pop("target", None); ev = dict(name=w, t=s.lo, layers=[], line=s.line, seed=int(k.pop("seed", 7)), cooldown=float(k.pop("cooldown", 12)))
        if tgt: ev["target"] = s.ref(tgt)
        if "contact" in k: a = split(k.pop("contact").strip("()[]")); ev["when"] = dict(contact=[s.ref(q) for q in a], within=float(k.pop("within", .2)), range=[s.lo, s.hi if s.hi > s.lo else 1e6]); 
        if w in fx7.RECIPES:
            ev["layers"] = copy.deepcopy(fx7.RECIPES[w]); st = float(k.pop("strength", 1)); off = split(k.pop("without", "").strip("[]")); ev["layers"] = [L for L in ev["layers"] if L["kind"] not in off]
            for L in ev["layers"]:
                if L["kind"] == "shake": L["strength"] = round(L["strength"] * st, 4)
            if "direction" in k: d = s.vec(k.pop("direction"), 2); [L.update(direction=d) for L in ev["layers"]]
            hs = k.pop("hitstop", None); wind = k.pop("windup", None)
            if hs or wind:
                h = s.T(hs or "0"); an, ac = [s.T(q) for q in wind.split("+")] if wind else (0, 0)
                for a in split(k.pop("actors").strip("[]")) if "actors" in k else ([tgt.split(".")[0]] if tgt else []):
                    if wind: s.v["time"].append(dict(domain="actor:" + a, range=[s.lo - an - ac, s.lo], keys=[[s.lo - an - ac, .55], [s.lo - ac - .01, .55], [s.lo - ac, 1.7], [s.lo, 1.7]], preserveDuration=True, ease="smooth", line=s.line))
                    if h: s.v["time"].append(dict(domain="actor:" + a, range=[s.lo, s.lo + h + 8], keys=[[s.lo, .04], [s.lo + h, .04], [s.lo + h + 3, 1.5], [s.lo + h + 8, 1]], preserveDuration=True, ease="smooth", line=s.line))
        else:
            ty = pos[0] if pos else {"impact": "ink_white", "shake": "directed", "glitch": "slice", "overlay": "shockring"}[w]; ty = {"white": "ink_white", "inverse": "ink_inverse"}.get(ty, ty); ok = dict(impact=fx7.IMPACTS, shake=list(fx7.SHAKES), glitch=fx7.GLITCHES, overlay=fx7.OVERLAYS)[w]
            if ty not in ok: raise PropertyError(f"Unknown {w} '{ty}'", ", ".join(ok), near(ty, ok))
            L = dict(kind=w, dt=0, **{"style" if w == "impact" else "type": ty})
            if s.hi > s.lo: L["duration"] = s.hi - s.lo
            for a, b in k.items():
                if a == "direction": L[a] = s.vec(b, 2)
                elif a in ("duration", "decay", "attack", "hold", "back"): L[a] = s.T(b)
                elif a in ("protectFace", "wedge", "ring", "slash", "flat", "behind", "lockTarget"): L[a] = boolean(b)
                elif a == "actors": L[a] = split(b.strip("[]"))
                elif a == "color": L[a] = [255 * q for q in s.vec(b)]
                elif a == "lines": L[a] = b
                elif a in ("strength", "intensity", "radius", "yaw", "pitch", "roll", "fov", "push", "freq", "phase", "falloff", "slices", "rgb", "amplitude", "squash"): L[a] = props.number(b)
                else: raise PropertyError(f"Unknown {w} option '{a}'", "target, duration, strength, intensity, decay, attack, direction, freq, phase, falloff, seed, protectFace, wedge, ring, slash, color, radius", near(a, ["target", "duration", "strength", "intensity", "decay", "direction", "protectFace"]))
            if not 0 <= L.get("strength", .5) <= 3: raise PropertyError("strength is out of range", "0 to 3", "0.5")
            ev["layers"] = [L]; k = {}
        if k: raise PropertyError(f"Unknown option '{sorted(k)[0]}' for {w}", "target, direction, strength, without, hitstop, windup, actors, seed, cooldown, contact, within")
        s.v["events"].append(ev)
    # ---- whole-scene checks
    def checks(s):
        """Ownership graph. An edge X -> Y means X's pose needs Y. Any cycle is rejected with both fixes."""
        g = {}; A, O = s.names()
        for o in s.v["objects"]:
            if "velocity" in o:
                if o.get("parent") not in (None,"world") or o.get("parents") or any(x["path"]==o["name"]+".position" for x in s.v["tracks"]):
                    s.err("Ballistic props require a fixed launch position in world space.")
                if o.get("kind") not in ("cube","can") or o.get("pivot")!="center":
                    s.err("Use kind=cube or kind=can with pivot=center for floor collisions.")
            for q in o.get("parents") or [dict(parent=o.get("parent"), t=0)]:
                r = q.get("parent")
                if r in (None, "world"): continue
                s.line = 0; s.path = o["name"] + ".parent"
                try: s.ref(r)
                except ValueError as ex: s.err(str(ex)); continue
                if r.endswith(".fk"): continue
                h = r.split("."); node = h[0] if h[0] in O else ".".join(h[:2]) if len(h) > 1 and h[1] in ("handR", "handL", "footR", "footL") else h[0] + ".body"; g.setdefault(o["name"], []).append((node, 0))
        for L in s.v["locks"]:
            if L["type"] == "channel" or not isinstance(L.get("to"), str) or L["to"] in ("here", "ground"): continue
            h = L["to"].split("."); node = h[0] if h[0] in O else ".".join(h[:2]) if len(h) > 1 and h[1] in ("handR", "handL", "footR", "footL") else h[0] + ".body"; me = f"{L['actor']}.{L['part']}" if L["part"] in ("handR", "handL", "footR", "footL") else L["actor"] + ".body"
            if L["part"] == "eyes" and node == me and h[0] in A: s.line = L["line"]; s.path = "lock"; s.err(f"{L['actor']} cannot look at itself"); continue
            g.setdefault(me, []).append((node, L["line"]))
        for n in A:
            for q in ("handR", "handL", "footR", "footL"): g.setdefault(f"{n}.{q}", []).append((n + ".body", 0))
        def walk(n, seen):
            for m, line in g.get(n, ()):
                if m in seen: return [*seen[seen.index(m):], m], line
                r = walk(m, seen + [m])
                if r: return r[0], r[1] or line
        done = set()
        for n in list(g):
            r = walk(n, [n])
            if r and frozenset(r[0]) not in done:
                done.add(frozenset(r[0])); s.line = r[1] or next((ln for a, b in zip(r[0], r[0][1:]) for m, ln in g.get(a, ()) if m == b and ln), 0); s.path = " -> ".join(r[0]); s.err("circular ownership: each side is waiting for the other", "one owner at a time", "remove the lock (hand drives the prop), or attach the prop to world or to ACTOR.handR.fk (prop drives the hand)")
        if s.shots:
            e = 0
            for q in s.shots:
                if q["range"][0] != e: s.line = 0; s.path = "shot"; s.err(f"shot '{q['name']}' starts at {q['range'][0]}, expected {e}")
                e = q["range"][1]
    def scene(s):
        if s.p is None:
            s.p = dict(format="danger.scene.1", title=s.extra.get("title", s.name), fps=s.film["fps"], render=dict(width=1080, height=1080, samples=2, spatial=2, shutter=180), world=dict(seed=7, dimension=s.dim), actors=[], shots=[], look={})
            s.p["shots"] = s.shots or [dict(name="shot 1", range=[0, s.end])]
            for q in s.p["shots"]: q.setdefault("from", [0, 1.7, 5.2, 0, 1.4, 0, 46]); q.setdefault("to", q["from"])
            if s.p["shots"][-1]["range"][1] < s.end and s.film["frames"]: s.p["shots"][-1]["range"][1] = s.end
        p = s.p; p["actors"] = s.actors; p["render"].update(s.render); p["look"] = {**(p.get("look") or {}), **s.look}
        if s.ops: p["world"].setdefault("operations", []).extend(s.ops)
        if "title" in s.extra: p["title"] = s.extra["title"]
        p["v7"] = {a: b for a, b in s.v.items() if b not in ([], {})}; p["v7"]["version"] = 7; return p


def expand(text, folder):
    """`30 use NAME actor=Mira speed=1.2` pastes presets/NAME.d7 with $A replaced and its times moved to frame 30."""
    out, src = [], []
    for i, raw in enumerate(text.splitlines(), 1):
        m = re.match(r"^\s*([\d.]+)\s+use\s+([\w-]+)((?:\s+\w+=\S+)*)\s*(?:#.*)?$", raw)
        if not m: out.append(raw); src.append(i); continue
        k = dict(q.split("=", 1) for q in m[3].split()); f = next((d / f"{m[2]}.d7" for d in (Path(folder) / "presets", ROOT / "presets") if (d / f"{m[2]}.d7").is_file()), None)
        if f is None: known = [q.stem for q in (ROOT / "presets").glob("*.d7")]; hint = near(m[2], known); out.append(f"!!Unknown preset '{m[2]}'" + (f". Did you mean '{hint}'?" if hint else "") + " Known: " + ", ".join(sorted(known))); src.append(i); continue
        for q in shift(f.read_text(), float(m[1]), float(k.pop("speed", 1))).splitlines():
            for a, b in {"A": k.get("actor", ""), **k}.items(): q = q.replace("$" + a, b)
            out.append(q); src.append(i)
    return out, src


def shift(text, by, speed=1.):
    """Move and time-scale the numeric times of a snippet: line ranges and key times. Values are untouched."""
    T = lambda v: f"{round(float(v) / speed + by, 3):g}"; rows = []
    for q in text.splitlines():
        q = re.sub(r"^(\s*)([\d.]+?)\.\.([\d.]+)(?=\s)", lambda m: f"{m[1]}{T(m[2])}..{T(m[3])}", q) if re.match(r"^\s*[\d.]+?\.\.[\d.]+\s", q) else re.sub(r"^(\s*)([\d.]+)(?=\s)", lambda m: m[1] + T(m[2]), q)
        rows.append(re.sub(r"keys=\[(.*?)\](?=\s|$)", lambda m: "keys=[" + ",".join(re.sub(r"^([\d.]+):", lambda n: T(n[1]) + ":", x) for x in split(m[1])) + "]", q))
    return "\n".join(rows)


def save_preset(path, name, lo, hi, actor=None):
    """Cut lines that lie inside lo..hi out of a scene and store them as presets/NAME.d7 starting at 0."""
    keep = []
    for q in Path(path).read_text().splitlines():
        m = re.match(r"^\s*([\d.]+?)(?:\.\.([\d.]+))?\s", q)
        if m and lo <= float(m[1]) and float(m[2] or m[1]) <= hi and (actor is None or re.search(rf"\b{re.escape(actor)}\b", q)): keep.append(q)
    if not keep: raise ValueError(f"No lines between {lo:g} and {hi:g}" + (f" mention {actor}" if actor else ""))
    text = shift("\n".join(keep), -lo); text = re.sub(rf"\b{re.escape(actor)}\b", "$A", text) if actor else text; f = ROOT / "presets" / f"{name}.d7"; f.parent.mkdir(exist_ok=True); f.write_text(text + "\n"); return f


def RECIPE():
    import fx7
    return fx7.RECIPES
def keys_last(k, d): return d
def frange(a, b, st):
    out = [a]
    while out[-1] + st <= b: out.append(out[-1] + st)
    return out if len(out) > 1 else [a, b]


def compile_text(text, folder=ROOT, name="scene"): return Compiler(folder, name).run(text)


def load(path):
    """Read .d7 text, danger.scene.7 JSON ({"direct": [lines]} or expanded) or any older format unchanged."""
    path = Path(path)
    if path.suffix == ".d7": return compile_text(path.read_text(), path.parent, path.stem)
    p = json.loads(path.read_text())
    if p.get("format") == FORMAT:
        if "direct" in p: return compile_text("\n".join(p["direct"]) if isinstance(p["direct"], list) else p["direct"], path.parent, path.stem)
        p["format"] = "danger.scene.1"
    if "v7" in p: validate(p)
    return p


def validate(p):
    """Structural check for hand-edited JSON. Reports the exact property path."""
    v = p["v7"]; bad = []; A = [a["name"] for a in p.get("actors", [])]; O = [o["name"] for o in v.get("objects", [])]
    if v.get("version") != 7: bad.append(Issue(line="json", path="v7.version", message="must be 7"))
    for i, t in enumerate(v.get("tracks", [])):
        w = f"v7.tracks[{i}]"
        try:
            spec = props.lookup(t["path"], A, O)[0][1] if ".limb" not in t["path"] or True else None
            from timeline7 import Track
            Track(t["path"], t.get("type", "scalar"), t["keys"], ease=t.get("ease", "auto"), curves=v.get("curves", {}))
            if t.get("mode", "replace") == "replace" and spec and spec[2] is not None:
                for k in t["keys"]:
                    for x in k[1] if isinstance(k[1], list) else [k[1]]:
                        if isinstance(x, (int, float)) and not spec[2] <= x <= spec[3]: bad.append(Issue(line="json", path=f"{w}.keys @{k[0]}", message=f"{t['path']} = {x} is out of range", legal=f"{spec[2]:g} to {spec[3]:g}", suggestion=min(max(x, spec[2]), spec[3])))
        except PropertyError as ex: bad.append(Issue(line="json", path=w, message=str(ex), legal=ex.legal, suggestion=ex.hint))
        except (ValueError, KeyError, TypeError) as ex: bad.append(Issue(line="json", path=w, message=str(ex)))
    if bad: raise CompileError(bad)
    return p
