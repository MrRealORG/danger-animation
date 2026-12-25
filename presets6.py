"""Danger Animation v6.0 • Reusable Character Presets (8) and Cinematic VFX Stacks (12)."""

from pathlib import Path
import numpy as np
from PIL import Image


def _paint_rect(arr, x0, y0, w, h, col):
    arr[y0 : y0 + h, x0 : x0 + w] = col


def ensure_skin(root, name, palette):
    """Ensure a valid 64x64 RGBA Minecraft skin exists for a v6.0 character preset."""
    folder = Path(root) / "assets" / "skins" / "v6"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{name}.png"
    if path.exists():
        return path
    img = np.zeros((64, 64, 4), dtype=np.uint8)
    skin = np.array(palette["skin"], dtype=np.uint8)
    hair = np.array(palette["hair"], dtype=np.uint8)
    eye = np.array(palette["eye"], dtype=np.uint8)
    coat = np.array(palette["coat"], dtype=np.uint8)
    trim = np.array(palette["trim"], dtype=np.uint8)
    pants = np.array(palette["pants"], dtype=np.uint8)
    boots = np.array(palette["boots"], dtype=np.uint8)

    # Head base (0,0)-(32,16) + outer hair layer (32,0)-(64,16)
    _paint_rect(img, 0, 0, 32, 16, skin)
    _paint_rect(img, 8, 0, 8, 8, hair)   # top of head
    _paint_rect(img, 24, 8, 8, 8, hair)  # back of head
    _paint_rect(img, 0, 8, 8, 4, hair)   # side hair
    _paint_rect(img, 16, 8, 8, 4, hair)
    _paint_rect(img, 8, 8, 8, 2, hair)   # bangs
    # Eyes at row 12-13 (eyeLine ~ 2)
    img[12:14, 9:11] = [245, 248, 255, 255]
    img[12:14, 13:15] = [245, 248, 255, 255]
    img[12:14, 10:11] = eye
    img[12:14, 13:14] = eye
    # Layered hair fringe
    _paint_rect(img, 40, 0, 8, 8, hair)
    _paint_rect(img, 40, 8, 8, 3, hair)
    _paint_rect(img, 56, 8, 8, 8, hair)

    # Torso (16,16)-(40,32) + jacket overlay (16,32)-(40,48)
    _paint_rect(img, 16, 16, 24, 16, coat)
    _paint_rect(img, 22, 20, 4, 12, trim)  # glowing/accent center stripe
    _paint_rect(img, 16, 32, 24, 16, coat)
    _paint_rect(img, 20, 36, 8, 2, trim)

    # Arms (right: 40,16 + 40,32; left: 32,48 + 48,48)
    _paint_rect(img, 40, 16, 16, 16, coat)
    _paint_rect(img, 40, 28, 16, 4, skin)
    _paint_rect(img, 40, 26, 16, 2, trim)
    _paint_rect(img, 32, 48, 16, 16, coat)
    _paint_rect(img, 32, 60, 16, 4, skin)
    _paint_rect(img, 32, 58, 16, 2, trim)

    # Legs (right: 0,16; left: 16,48)
    _paint_rect(img, 0, 16, 16, 16, pants)
    _paint_rect(img, 0, 28, 16, 4, boots)
    _paint_rect(img, 16, 48, 16, 16, pants)
    _paint_rect(img, 16, 60, 16, 4, boots)

    Image.fromarray(img, "RGBA").save(path)
    return path


CHARACTER_PRESETS = {
    "GamerGG19": dict(
        bundled="assets/skins/danger/GamerGG19.png",
        arms="classic",
        eyeColor=[1.0, 0.09, 0.016],
        cloth={"style": "cloak", "wind": 0.55, "color": [0.018, 0.038, 0.028], "trim": [0.95, 0.12, 0.05]},
    ),
    "Mira": dict(
        bundled="assets/skins/danger/Mira.png",
        arms="slim",
        eyeColor=[0.22, 0.78, 1.0],
        hair={"wind": 0.55, "strands": 3, "color": [0.04, 0.025, 0.055]},
    ),
    "Fuxion": dict(
        bundled="assets/fuxion.png",
        arms="slim",
        eyeColor=[1.0, 0.18, 0.06],
        cloth={"style": "scarf", "wind": 0.65, "color": [0.08, 0.02, 0.03], "trim": [1.0, 0.14, 0.04]},
    ),
    "ShadowBlade": dict(
        arms="classic",
        eyeColor=[0.78, 0.18, 1.0],
        palette=dict(skin=[224, 192, 168, 255], hair=[22, 18, 32, 255], eye=[190, 60, 255, 255], coat=[26, 22, 36, 255], trim=[160, 48, 245, 255], pants=[18, 18, 26, 255], boots=[12, 10, 18, 255]),
        cloth={"style": "cloak", "wind": 0.7, "color": [0.03, 0.02, 0.06], "trim": [0.72, 0.15, 1.0]},
        hold={"right": "katana"},
    ),
    "FrostWarden": dict(
        arms="classic",
        eyeColor=[0.18, 0.85, 1.0],
        palette=dict(skin=[216, 210, 220, 255], hair=[210, 232, 248, 255], eye=[48, 215, 255, 255], coat=[34, 62, 92, 255], trim=[82, 210, 255, 255], pants=[24, 38, 56, 255], boots=[18, 26, 38, 255]),
        cloth={"style": "coat", "wind": 0.5, "color": [0.04, 0.12, 0.22], "trim": [0.22, 0.82, 1.0]},
        hold={"right": "frostfang"},
    ),
    "VoltRunner": dict(
        arms="slim",
        eyeColor=[1.0, 0.82, 0.12],
        palette=dict(skin=[232, 194, 162, 255], hair=[36, 32, 26, 255], eye=[255, 212, 42, 255], coat=[30, 38, 52, 255], trim=[255, 198, 28, 255], pants=[22, 26, 34, 255], boots=[220, 150, 20, 255]),
        hair={"wind": 0.75, "strands": 2, "color": [0.06, 0.05, 0.03]},
        cloth={"style": "scarf", "wind": 0.85, "color": [0.16, 0.12, 0.02], "trim": [1.0, 0.82, 0.10]},
    ),
    "SakuraRonin": dict(
        arms="slim",
        eyeColor=[1.0, 0.42, 0.68],
        palette=dict(skin=[242, 212, 198, 255], hair=[240, 154, 186, 255], eye=[255, 96, 158, 255], coat=[48, 26, 38, 255], trim=[255, 146, 192, 255], pants=[32, 20, 28, 255], boots=[22, 14, 18, 255]),
        hair={"wind": 0.62, "strands": 3, "color": [0.58, 0.24, 0.38]},
        hold={"right": "katana"},
    ),
    "VoidKnight": dict(
        arms="classic",
        eyeColor=[0.12, 1.0, 0.72],
        palette=dict(skin=[180, 186, 198, 255], hair=[14, 18, 22, 255], eye=[32, 255, 186, 255], coat=[16, 20, 26, 255], trim=[24, 235, 170, 255], pants=[12, 14, 18, 255], boots=[10, 12, 14, 255]),
        cloth={"style": "tattered", "wind": 0.7, "color": [0.02, 0.03, 0.04], "trim": [0.12, 0.95, 0.68]},
        hold={"right": "rift_blade"},
    ),
}


def resolve_character(actor, root):
    """Resolve any v5.0 or v6.0 character preset into a full actor dict."""
    if "character" not in actor:
        return actor
    name = actor["character"]
    if name not in CHARACTER_PRESETS:
        raise ValueError("Unknown character " + name)
    spec = CHARACTER_PRESETS[name]
    if "bundled" in spec and (Path(root) / spec["bundled"]).exists():
        skin_path = Path(root) / spec["bundled"]
    else:
        skin_path = ensure_skin(root, name, spec["palette"])
    base = dict(
        name=actor.get("name", name),
        skin=str(skin_path),
        arms=spec["arms"],
        eyeColor=spec["eyeColor"],
        position=[[0, 0, 1, 0]],
    )
    for k in ("hair", "cloth", "hold"):
        if k in spec:
            base[k] = dict(spec[k])
    return base | actor


# ------------------------------------------------------------------ 12 Reusable Cinematic VFX Stacks
def expand_vfx_stack(stack_name, start, end, actor=None, at=None, color=None):
    """Expand a reusable v6.0 cinematic VFX stack into coordinated CFX + Emitter + Shake entries."""
    at = at or [0, 1.1, 0]
    mid = start + max(1, (end - start) // 4)
    cfx = []
    emitters = []
    shakes = []

    if stack_name == "aftershock_powerup":
        c = color or [1.0, 0.05, 0.014]
        if actor:
            cfx.append({"preset": "silhouette", "actor": actor, "start": start, "end": min(end, start + 3)})
            cfx.append({"preset": "crimson_overdrive", "actor": actor, "start": start + 2, "end": end, "color": c, "power": [[start + 2, 0.4], [start + 7, 1.15], [end, 0.85]]})
        cfx.append({"preset": "anamorphic_flare", "start": start + 2, "end": min(end, start + 14), "color": [1.0, 0.52, 0.25], "power": [[start + 2, 1.2], [min(end, start + 14), 0]]})
        cfx.append({"preset": "punch", "start": start + 2, "end": min(end, start + 10), "power": [[start + 2, 0.75], [min(end, start + 10), 0]]})
        emitters.append({"preset": "shockwave", "at": at, "frame": start + 2})
        emitters.append({"preset": "blast_sparks", "at": at, "frame": start + 3})
        shakes.append({"frame": start + 2, "strength": 0.16, "decay": 7})

    elif stack_name == "lightning_awakening":
        c = color or [1.0, 0.12, 0.06]
        cfx.append({"preset": "impact_frame", "start": start, "end": min(end, start + 2), "power": 1.0})
        if actor:
            cfx.append({"preset": "crimson_overdrive", "actor": actor, "start": start + 2, "end": end, "color": c, "power": [[start + 2, 1.1], [end, 0.65]]})
        cfx.append({"preset": "energy_ripple", "start": start + 1, "end": min(end, start + 18), "color": c, "power": 0.9})
        cfx.append({"preset": "god_rays", "start": start + 2, "end": end, "color": [1.0, 0.45, 0.35], "power": [[start + 2, 0.9], [end, 0.25]]})
        emitters.append({"preset": "red_lightning", "at": at, "frame": start + 1})
        emitters.append({"preset": "shockwave", "at": at, "frame": start + 2})
        emitters.append({"preset": "blast_sparks", "at": at, "frame": start + 2})
        shakes.append({"frame": start + 1, "strength": 0.22, "decay": 8})

    elif stack_name == "anime_clash":
        c = color or [0.25, 0.85, 1.0]
        cfx.append({"preset": "impact_frame", "start": start, "end": min(end, start + 2), "power": 1.0})
        cfx.append({"preset": "prism_split", "start": start + 2, "end": min(end, start + 10), "power": [[start + 2, 1.1], [min(end, start + 10), 0]]})
        cfx.append({"preset": "speed", "start": start + 2, "end": min(end, start + 16), "color": c, "power": [[start + 2, 1.3], [min(end, start + 16), 0]]})
        cfx.append({"preset": "anamorphic_flare", "start": start + 1, "end": min(end, start + 9), "color": c, "power": [[start + 1, 1.4], [min(end, start + 9), 0]]})
        emitters.append({"preset": "blast_sparks", "at": at, "frame": start + 1})
        shakes.append({"frame": start + 1, "strength": 0.24, "decay": 9})

    elif stack_name == "sakuga_impact":
        cfx.append({"preset": "impact_frame", "start": start, "end": min(end, start + 3), "power": 1.0})
        cfx.append({"preset": "kinetic_blur", "start": start + 3, "end": min(end, start + 12), "power": [[start + 3, 1.1], [min(end, start + 12), 0]]})
        cfx.append({"preset": "halftone_manga", "start": start + 2, "end": min(end, start + 14), "power": 0.65})
        if actor:
            cfx.append({"preset": "freeze_echo", "actor": actor, "start": start + 3, "end": end, "color": color or [1.0, 0.2, 0.45], "power": 0.85})
        shakes.append({"frame": start, "strength": 0.26, "decay": 10})

    elif stack_name == "blockbuster_chase":
        cfx.append({"preset": "kinetic_blur", "start": start, "end": end, "power": 0.35})
        cfx.append({"preset": "rain_lens", "start": start, "end": end, "power": 0.55})
        cfx.append({"preset": "film_weave", "start": start, "end": end, "power": 0.45})

    elif stack_name == "cyber_overdrive":
        c = color or [0.15, 0.95, 1.0]
        cfx.append({"preset": "cyber_scan", "start": start, "end": end, "color": c, "power": 0.8})
        cfx.append({"preset": "prism_split", "start": start, "end": min(end, start + 10), "power": [[start, 0.9], [min(end, start + 10), 0.15]]})
        cfx.append({"preset": "anamorphic_flare", "start": start, "end": end, "color": c, "power": 0.55})

    elif stack_name == "dramatic_reveal":
        cfx.append({"preset": "god_rays", "start": start, "end": end, "color": color or [1.0, 0.82, 0.55], "power": 0.7})
        cfx.append({"preset": "letterbox_anim", "start": start, "end": end, "power": 0.85})
        cfx.append({"preset": "film_weave", "start": start, "end": end, "power": 0.4})

    elif stack_name == "storm_noir":
        cfx.append({"preset": "rain_lens", "start": start, "end": end, "power": 0.75})
        cfx.append({"preset": "vignette_pulse", "start": start, "end": end, "power": 0.7})
        cfx.append({"preset": "mono", "start": start, "end": mid})

    elif stack_name == "speed_edit":
        cfx.append({"preset": "flash_cut", "start": start, "end": min(end, start + 6), "color": color or [1.0, 1.0, 1.0], "power": [[start, 1.4], [min(end, start + 6), 0]]})
        cfx.append({"preset": "kinetic_blur", "start": start, "end": min(end, start + 12), "power": [[start, 1.2], [min(end, start + 12), 0]]})
        cfx.append({"preset": "prism_burn", "start": start, "end": min(end, start + 10), "color": color or [1.0, 0.35, 0.12], "power": [[start, 0.9], [min(end, start + 10), 0]]})

    elif stack_name == "boss_fracture":
        cfx.append({"preset": "energy_ripple", "start": start, "end": min(end, start + 20), "color": color or [1.0, 0.45, 0.12], "power": 1.1})
        cfx.append({"preset": "ember_storm", "start": start, "end": end, "color": color or [1.0, 0.42, 0.08], "power": 0.85})
        emitters.append({"preset": "explosion", "at": at, "frame": start})
        shakes.append({"frame": start, "strength": 0.32, "decay": 6})

    elif stack_name == "dream_memory":
        cfx.append({"preset": "prism_burn", "start": start, "end": end, "color": color or [1.0, 0.72, 0.86], "power": 0.35})
        cfx.append({"preset": "time_echo", "start": start, "end": end, "power": 0.65})
        cfx.append({"preset": "film_weave", "start": start, "end": end, "power": 0.55})

    elif stack_name == "calm_epilogue":
        cfx.append({"preset": "god_rays", "start": start, "end": end, "color": color or [0.45, 1.0, 0.68], "power": 0.45})
        cfx.append({"preset": "film_weave", "start": start, "end": end, "power": 0.35})
    else:
        raise ValueError("Unknown v6.0 vfxStack " + str(stack_name))

    return cfx, emitters, shakes


VFX_STACKS = (
    "aftershock_powerup",
    "lightning_awakening",
    "anime_clash",
    "sakuga_impact",
    "blockbuster_chase",
    "cyber_overdrive",
    "dramatic_reveal",
    "storm_noir",
    "speed_edit",
    "boss_fracture",
    "dream_memory",
    "calm_epilogue",
)
