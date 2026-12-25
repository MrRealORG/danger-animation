"""Regenerate the standalone timeline after updating camera or effect lists."""

from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from cfx import PRESETS
from camera5 import MODES

html = (root / "studio/timeline.html").read_text()
html = html.replace(
    "__SCENE__", (root / "scenes/aftershock.json").read_text().replace("<", r"\u003c")
)
html = html.replace("__MODES__", "','".join(MODES)).replace(
    "__PRESETS__", "','".join(PRESETS)
)
(root / "Studio.html").write_text(html)
