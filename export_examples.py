"""Bundle the shipped .d7 demos for the browser studio."""
import json, sys
from pathlib import Path
R = Path(__file__).resolve().parent / "scenes/v7"
Path(sys.argv[1]).write_text(json.dumps([dict(id=f.stem, source=f.read_text()) for f in (R / "face-closeup.d7", R / "scale-lock.d7", R / "action-flight.d7", R / "camera-fov.d7")], indent=1))
