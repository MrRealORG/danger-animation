"""Undoable edits on expanded scenes. Every patch stores its inverse in <scene>.history.json."""
import copy, difflib, json
from pathlib import Path
OPS = ("set", "delete", "offset", "scale", "shift", "ease")


def apply(p, ops):
    """Return (new project, inverse ops). An op edits only keys inside `range`; the rest of the scene is untouched."""
    q = copy.deepcopy(p); inv = []; tr = q["v7"].setdefault("tracks", [])
    for op in ops:
        kind = op["op"]
        if kind == "restore": 
            old = [t for t in tr if t["path"] == op["path"]]; inv.insert(0, dict(op="restore", path=op["path"], tracks=copy.deepcopy(old))); tr[:] = [t for t in tr if t["path"] != op["path"]] + copy.deepcopy(op["tracks"]); continue
        if kind not in OPS: raise ValueError(f"Unknown patch op '{kind}'. Legal: {', '.join(OPS)}")
        path = op["path"]; hit = [t for t in tr if t["path"] == path and (op.get("layer") is None or t.get("layer") == op["layer"])]; inv.insert(0, dict(op="restore", path=path, tracks=copy.deepcopy([t for t in tr if t["path"] == path]))); lo, hi = op.get("range", [-1e9, 1e9])
        if kind == "set":
            keys = [list(k) for k in op["keys"]]
            if not hit: tr.append(dict(path=path, type=op.get("type", "vector" if isinstance(keys[0][1], list) else "scalar"), mode=op.get("mode", "replace"), keys=keys)); continue
            t = hit[0]; a, b = op.get("range", [keys[0][0], keys[-1][0]]); t["keys"] = sorted([k for k in t["keys"] if not a <= k[0] <= b] + keys, key=lambda k: k[0]); continue
        if not hit: raise ValueError(f"No track at '{path}'. Tracks: {', '.join(sorted({t['path'] for t in tr})[:20])}")
        for t in hit:
            f = lambda v, g: [g(x) for x in v] if isinstance(v, list) else g(v); out = []
            for k in t["keys"]:
                k = list(k)
                if lo <= k[0] <= hi:
                    if kind == "delete": continue
                    if kind == "offset": k[1] = f(k[1], lambda x: x + op["by"])
                    if kind == "scale": pv = op.get("about", 0.); k[1] = f(k[1], lambda x: pv + (x - pv) * op["by"])
                    if kind == "shift": k[0] += op["by"]
                    if kind == "ease": k[2:] = [op["ease"]]
                out.append(k)
            if not out: raise ValueError(f"Deleting every key of {path} would leave an empty track")
            t["keys"] = sorted(out, key=lambda k: k[0])
    import compile7
    compile7.validate(q); return q, inv


def diff(a, b): return "\n".join(difflib.unified_diff(dump(a).splitlines(), dump(b).splitlines(), "before", "after", lineterm="", n=1))
def dump(p):
    """One key row per line, so a diff shows exactly which keys moved."""
    import re
    return re.sub(r"\[\s+(-?[\d.e+-]+),\s+(\[[^\[\]]*\]|[^\[\]\s]+)(?:,\s+(\"\w+\"|\[[^\[\]]*\]))?\s+\]", lambda m: "[" + ", ".join(re.sub(r"\s+", " ", g) for g in m.groups() if g) + "]", json.dumps(p, indent=1))


def commit(path, ops, dry=False):
    path = Path(path); p = json.loads(path.read_text()); q, inv = apply(p, ops); d = diff(p, q)
    if not dry:
        h = path.with_suffix(".history.json"); log = json.loads(h.read_text()) if h.exists() else []; log.append(dict(ops=ops, undo=inv)); h.write_text(json.dumps(log, indent=1)); path.write_text(dump(q))
    return d
def undo(path):
    path = Path(path); h = path.with_suffix(".history.json"); log = json.loads(h.read_text()) if h.exists() else []
    if not log: raise ValueError("Nothing to undo")
    p = json.loads(path.read_text()); q, _ = apply(p, log.pop()["undo"]); path.write_text(dump(q)); h.write_text(json.dumps(log, indent=1)); return diff(p, q)
