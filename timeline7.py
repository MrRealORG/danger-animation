"""Danger 7 • one typed track system for every animatable channel.

All times are SOURCE FRAMES (floats). Evaluation is a pure function of (track, time):
no state is carried between calls, so scrubbing, reversed playback and resumed chunks
always agree with continuous playback.
"""
from functools import lru_cache
from clock8 import settle, spring as blood_spring, recoil
import bisect, hashlib, math, re

TYPES = ("scalar", "vector", "rotation", "color", "bool", "enum", "event")
EXTRAP = ("hold", "repeat", "pingpong", "offset", "linear")

# Named reusable curves. Four numbers are cubic Bezier handles. y may leave 0..1 on purpose.
CURVES = {
    "linear": [0, 0, 1, 1], "ease": [.25, .1, .25, 1], "soft": [.42, 0, .58, 1], "in": [.55, 0, 1, .45],
    "out": [0, .55, .45, 1], "inout": [.65, 0, .35, 1], "snap": [.08, .9, .12, 1], "whip": [.85, 0, .15, 1],
    "anticipate": [.6, -.28, .74, .05], "overshoot": [.34, 1.56, .64, 1], "expo_in": [.7, 0, .84, 0], "expo_out": [.16, 1, .3, 1],
}
SPECIAL = ("settle", "snap", "impact", "hold", "auto", "smooth", "spring", "bounce")


def clamp(x, a=0., b=1.): return a if x < a else b if x > b else x
def smooth(x): x = clamp(x); return x * x * (3 - 2 * x)


def noise(t, seed=0, identity=""):
    """Smooth value noise in -1..1, seeded by time and identity. Never uses global random state."""
    k = int.from_bytes(hashlib.blake2b(f"{identity}|{seed}".encode(), digest_size=4).digest(), "little") % 99991
    i = math.floor(t); u = t - i; u = u * u * (3 - 2 * u)
    r = lambda n: (math.sin(n * 127.1 + k * 0.3117) * 43758.5453) % 1 * 2 - 1
    return r(i) * (1 - u) + r(i + 1) * u


def bezier(u, c):
    return _solve(u, tuple(c))

@lru_cache(maxsize=4096)
def _solve(u, c):
    """Editable timing curve. Solves x(t)=u, returns y(t)."""
    x1, y1, x2, y2 = c
    if u <= 0: return 0.
    if u >= 1: return 1.
    lo, hi = 0., 1.
    for _ in range(40):
        m = (lo + hi) / 2
        if 3 * m * (1 - m) * ((1 - m) * x1 + m * x2) + m ** 3 < u: lo = m
        else: hi = m
    m = (lo + hi) / 2
    return 3 * m * (1 - m) * ((1 - m) * y1 + m * y2) + m ** 3


def spring(u, zeta=.38, cycles=2.2):
    """Damped settle. Exactly 0 at u=0 and exactly 1 at u=1."""
    if u <= 0: return 0.
    if u >= 1: return 1.
    w = 2 * math.pi * cycles; k = zeta * w
    raw = 1 - math.exp(-k * u) * (math.cos(w * u) + zeta * math.sin(w * u))
    end = 1 - math.exp(-k) * (math.cos(w) + zeta * math.sin(w))
    return raw + (1 - end) * u ** 3


def bounce(u):
    if u >= 1: return 1.
    n, d = 7.5625, 2.75
    if u < 1 / d: return n * u * u
    if u < 2 / d: u -= 1.5 / d; return n * u * u + .75
    if u < 2.5 / d: u -= 2.25 / d; return n * u * u + .9375
    u -= 2.625 / d; return n * u * u + .984375


def easing(ease, u, curves=None):
    """0..1 progress for a segment. `ease` is a name, 4 handles, or {"spring":{}, "power":n, "points":[[x,y]..]}."""
    if isinstance(ease, str) and curves and ease in curves: ease = curves[ease]
    if isinstance(ease, str):
        if ease == "settle": return settle(u)
        if ease in ("snap", "impact"):
            if u <= 0 or u >= 1: return float(u >= 1)
            if ease == "impact": return settle(u * 3) + .35 * recoil((u - .33) * .35, 1)
            response = blood_spring(u, 2.2, .58)
            return response + (1 - response) * settle((u - .75) * 4)
        if ease == "hold": return 0. if u < 1 else 1.
        if ease in ("smooth", "auto"): return smooth(u)
        if ease == "spring": return spring(u)
        if ease == "bounce": return bounce(u)
        ease = CURVES.get(ease) or _bad_ease(ease, curves)
    if isinstance(ease, dict):
        if "spring" in ease: return spring(u, **(ease["spring"] or {}))
        if "power" in ease:  # weighted easing: in/out weights shape each side independently
            n = float(ease["power"]); b = clamp(float(ease.get("balance", .5)), .01, .99)
            return b * (u / b) ** n if u < b else 1 - (1 - b) * ((1 - u) / (1 - b)) ** n
        if "points" in ease: return Track("curve", "scalar", [[x, y, "auto"] for x, y in ease["points"]]).at(u)
        raise ValueError("Unknown easing object " + str(ease))
    return bezier(u, ease)


def _bad_ease(name, curves):
    import difflib
    names = list(CURVES) + list(SPECIAL) + list(curves or {})
    hint = difflib.get_close_matches(name, names, 1)
    raise ValueError(f"Unknown curve '{name}'." + (f" Did you mean '{hint[0]}'?" if hint else " Known: " + ", ".join(names)))


# ---------------------------------------------------------------- quaternions
def quat(e):
    """Quaternion for the engine's rotation order R = Ry * Rz * Rx, degrees."""
    x, y, z = (math.radians(v) / 2 for v in e)
    q = lambda c, s, a: (c, *[s if i == a else 0. for i in range(3)])
    return qmul(qmul(q(math.cos(y), math.sin(y), 1), q(math.cos(z), math.sin(z), 2)), q(math.cos(x), math.sin(x), 0))
def qmul(a, b):
    w, x, y, z = a; W, X, Y, Z = b
    return (w * W - x * X - y * Y - z * Z, w * X + x * W + y * Z - z * Y, w * Y - x * Z + y * W + z * X, w * Z + x * Y - y * X + z * W)
def slerp(a, b, u):
    d = sum(x * y for x, y in zip(a, b))
    if d < 0: b = tuple(-v for v in b); d = -d
    if d > .9995: r = [x + (y - x) * u for x, y in zip(a, b)]
    else:
        t = math.acos(d); s = math.sin(t); r = [(math.sin((1 - u) * t) * x + math.sin(u * t) * y) / s for x, y in zip(a, b)]
    n = math.sqrt(sum(v * v for v in r)); return tuple(v / n for v in r)
def euler(q):
    w, x, y, z = q
    r10 = 2 * (x * y + w * z); r00 = 1 - 2 * (y * y + z * z); r20 = 2 * (x * z - w * y); r11 = 1 - 2 * (x * x + z * z); r12 = 2 * (y * z - w * x)
    return [math.degrees(math.atan2(-r12, r11)), math.degrees(math.atan2(-r20, r00)), math.degrees(math.asin(clamp(r10, -1, 1)))]


def color(v):
    if isinstance(v, str):
        h = v.lstrip("#")
        if not re.fullmatch(r"[0-9a-fA-F]{6}", h): raise ValueError(f"Expected #RRGGBB, got {v}")
        s = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        return [c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in s]
    return [float(c) for c in v]


class Track:
    """keys: [time, value] or [time, value, ease] or {"t","v","ease","in":m,"out":m}.

    `ease` shapes the segment that STARTS at its key. `in`/`out` are Hermite slopes per frame.
    Default ease 'auto' is a monotone cubic: smooth through keys, never overshooting them.
    """
    def __init__(s, path, type="scalar", keys=(), ease="auto", before="hold", after="hold", offset=0., rate=1., curves=None, rotation="quaternion", **meta):
        if type not in TYPES: raise ValueError(f"{path}: unknown track type {type}")
        for e in (before, after):
            if e not in EXTRAP: raise ValueError(f"{path}: extrapolation must be one of {', '.join(EXTRAP)}")
        s.path, s.type, s.before, s.after, s.offset, s.rate, s.curves, s.meta, s.rotation = path, type, before, after, float(offset), float(rate), curves or {}, meta, rotation
        rows = []
        for k in keys:
            if not isinstance(k, dict): k = dict(t=k[0], v=k[1], **({"ease": k[2]} if len(k) > 2 else {}))
            v = k.get("v", True)
            if type == "color": v = color(v)
            elif type == "scalar": v = float(v)
            elif type in ("vector", "rotation"): v = [float(x) for x in v]
            elif type == "bool": v = bool(v)
            for x in v if isinstance(v, list) else [v]:
                if isinstance(x, float) and not math.isfinite(x): raise ValueError(f"{path}: value at {k['t']} is not finite")
            rows.append((float(k["t"]), v, k.get("ease", ease), k.get("in"), k.get("out")))
        rows.sort(key=lambda r: r[0])
        if not rows and type != "event": raise ValueError(f"{path}: needs at least one key")
        if any(a[0] == b[0] for a, b in zip(rows, rows[1:])): raise ValueError(f"{path}: two keys share one time")
        s.keys, s.times = rows, [r[0] for r in rows]
        vec = type in ("vector", "rotation", "color")
        s.quats = [quat(r[1]) for r in rows] if type == "rotation" else None
        s.slopes = None
        if type == "scalar": s.slopes = s._runs([r[1] for r in rows])
        elif vec: s.slopes = list(zip(*[s._runs(list(c)) for c in zip(*[r[1] for r in rows])]))

    def _runs(s, v):
        """Tangents per run: a held segment starts a fresh curve, so nothing leaks across it."""
        out, i = [], 0
        for j in range(len(v)):
            if j == len(v) - 1 or s.keys[j][2] == "hold": out += _monotone(s.times[i:j + 1], v[i:j + 1]); i = j + 1
        return out

    def _wrap(s, t):
        a, b = s.times[0], s.times[-1]; span = b - a; base = 0
        t = (t - s.offset) * s.rate
        mode = s.before if t < a else s.after if t > b else "hold"
        if span <= 0 or mode in ("hold", "linear"): return t, 0, mode
        n = math.floor((t - a) / span); u = (t - a) - n * span
        if mode == "pingpong" and n % 2: u = span - u
        return a + u, n if mode == "offset" else 0, mode

    def at(s, t):
        if s.type == "event": return [r[0] for r in s.keys if r[0] <= t][-1:] or None
        t, n, mode = s._wrap(t); K = s.keys
        if len(K) == 1 or t <= s.times[0]: v = K[0][1]; edge = 0
        elif t >= s.times[-1]: v = K[-1][1]; edge = -1
        else: v = s._segment(bisect.bisect_right(s.times, t) - 1, t); edge = None
        if s.type in ("bool", "enum"): return v
        add = lambda v, d: [x + y for x, y in zip(v, d)] if isinstance(v, list) else v + d
        if n:
            d = [(y - x) * n for x, y in zip(K[0][1], K[-1][1])] if isinstance(v, list) else (K[-1][1] - K[0][1]) * n
            v = add(v, d)
        if mode == "linear" and edge is not None and len(K) > 1:
            i, j = (0, 1) if edge == 0 else (-2, -1); dt = K[j][0] - K[i][0]; k = (t - K[edge][0]) / dt
            v = add(v, [(y - x) * k for x, y in zip(K[i][1], K[j][1])] if isinstance(v, list) else (K[j][1] - K[i][1]) * k)
        return list(v) if isinstance(v, list) else v

    def _segment(s, i, t):
        t0, a, ease, _, out = s.keys[i]; t1, b, _, into, _ = s.keys[i + 1]; h = t1 - t0; u = (t - t0) / h
        if s.type in ("bool", "enum"): return a
        if isinstance(ease, str) and ease in s.curves: ease = s.curves[ease]
        if s.type == "rotation" and s.rotation == "quaternion" and not any(abs(y - x) > 180 for x, y in zip(a, b)):
            return euler(slerp(s.quats[i], s.quats[i + 1], easing(ease, u, s.curves)))  # >180° deltas are deliberate spins
        if ease == "auto" or out is not None or into is not None:
            m0, m1 = s.slopes[i], s.slopes[i + 1]
            if out is not None: m0 = out
            if into is not None: m1 = into
            h00 = 2 * u ** 3 - 3 * u * u + 1; h10 = u ** 3 - 2 * u * u + u; h01 = 3 * u * u - 2 * u ** 3; h11 = u ** 3 - u * u
            f = lambda a, b, p, q: h00 * a + h10 * h * p + h01 * b + h11 * h * q
            if isinstance(a, list):
                w = lambda m: m if isinstance(m, (list, tuple)) else [m] * len(a)
                return [f(*q) for q in zip(a, b, w(m0), w(m1))]
            return f(a, b, m0, m1)
        k = easing(ease, u, s.curves)
        return [x + (y - x) * k for x, y in zip(a, b)] if isinstance(a, list) else a + (b - a) * k


def _monotone(t, v):
    """Fritsch-Carlson tangents: zero at extrema, so auto keys never overshoot."""
    n = len(t)
    if n < 2: return [0.] * n
    d = [(v[i + 1] - v[i]) / (t[i + 1] - t[i]) for i in range(n - 1)]; m = [0.] * n
    for i in range(1, n - 1):
        if d[i - 1] * d[i] > 0:
            h0, h1 = t[i] - t[i - 1], t[i + 1] - t[i]; w1, w2 = 2 * h1 + h0, h1 + 2 * h0
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    return m


class TimeMap:
    """Integrates a playback-rate track into local time: local(t) = t + ∫(rate-1).

    rate 1 normal, .25 slow motion, 0 freeze, -1 reverse. With preserve=True the segment is
    normalised so local time meets source time again at the end of the range (hits after it
    stay in sync). With preserve=False the accumulated offset persists after the range.
    """
    STEP = 1 / 32
    def __init__(s, lo, hi, keys, preserve=False, ease="smooth", curves=None):
        if hi <= lo: raise ValueError("time range must be longer than zero")
        s.lo, s.hi, s.preserve = float(lo), float(hi), preserve
        tr = Track("rate", "scalar", keys, ease=ease, curves=curves); n = max(2, int(math.ceil((hi - lo) / s.STEP))); h = (hi - lo) / n
        acc = [0.]; r0 = tr.at(lo)
        for i in range(n):  # Simpson per cell: exact for polynomial eases up to cubic
            a = lo + i * h; r1 = tr.at(a + h); acc.append(acc[-1] + h * (r0 + 4 * tr.at(a + h / 2) + r1) / 6); r0 = r1
        if preserve:
            if acc[-1] <= 1e-6: raise ValueError("preserveDuration needs a positive average rate. Add recovery speed or set preserveDuration=false")
            k = (hi - lo) / acc[-1]; acc = [x * k for x in acc]
        s.acc, s.h, s.n, s.track = acc, h, n, tr
    def at(s, t):
        if t <= s.lo: return t
        if t >= s.hi: return s.lo + s.acc[-1] + (t - s.hi)
        x = (t - s.lo) / s.h; i = min(s.n - 1, int(x)); u = x - i
        return s.lo + s.acc[i] + (s.acc[i + 1] - s.acc[i]) * u


def parse_time(text, fps, markers=None):
    """'48', '48.5f', '1.6s', '@contact+2f' -> source frames."""
    text = str(text).strip()
    if text.startswith("@"):
        m = re.fullmatch(r"@([A-Za-z_]\w*)(?:([+-])(.+))?", text)
        if not m or m[1] not in (markers or {}): raise ValueError(f"Unknown marker {text}. Known: {', '.join(markers or {}) or 'none'}")
        d = parse_time(m[3], fps) if m[3] else 0
        return markers[m[1]] + (d if m[2] != "-" else -d)
    m = re.fullmatch(r"(-?\d+(?:\.\d+)?|-?\.\d+)(f|s|ms)?", text)
    if not m: raise ValueError(f"'{text}' is not a time. Use 48, 48f, 1.6s or @marker+2f")
    v = float(m[1]); return v * fps if m[2] == "s" else v * fps / 1000 if m[2] == "ms" else v
