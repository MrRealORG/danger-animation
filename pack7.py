"""Build the source archive: every required asset, no caches, renders, credentials or build products."""
import hashlib, json, sys, zipfile
from pathlib import Path
R = Path(__file__).resolve().parent; NAME = "danger-animation-v7.0"
SKIP = {"__pycache__", "output", ".venv", ".deps", "venv", "node_modules", ".git", "build", "dist"}
def files():
    for f in sorted(R.rglob("*")):
        r = f.relative_to(R)
        if f.is_file() and not any(p in SKIP or p.startswith(".cache") for p in r.parts) and f.suffix not in (".so", ".o", ".tmp", ".pyc", ".mp4") and not f.name.startswith(".env") and not f.name.endswith(".history.json"): yield f, r
if __name__ == "__main__":
    out = Path(sys.argv[1]); out.parent.mkdir(parents=True, exist_ok=True); man = {}
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f, r in files():
            if r.as_posix() == "MANIFEST.json": continue
            b = f.read_bytes(); man[r.as_posix()] = hashlib.sha256(b).hexdigest(); i = zipfile.ZipInfo(f"{NAME}/{r.as_posix()}", (2026, 1, 1, 0, 0, 0)); i.compress_type = zipfile.ZIP_DEFLATED; i.external_attr = (0o755 if f.suffix == ".sh" else 0o644) << 16; z.writestr(i, b)
        i = zipfile.ZipInfo(f"{NAME}/MANIFEST.json", (2026, 1, 1, 0, 0, 0)); i.compress_type = zipfile.ZIP_DEFLATED; z.writestr(i, json.dumps(man, indent=0))
    print(json.dumps(dict(archive=str(out), files=len(man), megabytes=round(out.stat().st_size / 1e6, 1), sha256=hashlib.sha256(out.read_bytes()).hexdigest())))
