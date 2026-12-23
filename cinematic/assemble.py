"""Assemble a runnable copy of the Cinematic (Blender Cycles) build.

The Cinematic variant shares every scene, asset, pack and helper with the main
v0.2 engine. This folder only holds the files that differ or are new. Running
this script copies the shared project files into build/cinematic/ and lays the
Cinematic files over them.

    python cinematic/assemble.py
    cd build/cinematic
    python -m pip install -r requirements.txt
    python danger.py frame --frame 65 --res 960x540 --samples 1 --cycles-samples 10
"""
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SKIP_ROOT = {".git", "build", "output", "cinematic", "docs", "notebooks", "site", "__pycache__", "README.md", "CHANGELOG.md",
             # 1.0 HDR pipeline. The Cycles build does not use it.
             "native", "scenes", "reels", "hdr.py", "blocks.py", "dimensions.py", "animations.py", "creatures.py",
             "particles.py", "titles.py", "soundtrack.py", "reel.py", "skins.py", "test_dimensions.py",
             # 0.3 tests read scenes/, which the Cycles build leaves out.
             "test_effects.py"}
SKIP_HERE = {"assemble.py", "__pycache__"}


def main():
    dst = ROOT / "build" / "cinematic"
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True)
    for item in ROOT.iterdir():
        if item.name in SKIP_ROOT or item.name.startswith(".") or item.suffix == ".so":
            continue
        target = dst / item.name
        if item.is_dir():
            shutil.copytree(item, target, ignore=shutil.ignore_patterns("__pycache__", "*.so"))
        else:
            shutil.copy2(item, target)
    for item in HERE.iterdir():
        if item.name in SKIP_HERE:
            continue
        shutil.copy2(item, dst / item.name)
    print(dst)


if __name__ == "__main__":
    main()
