"""Danger 7 • stable property paths, units, legal ranges and discovery."""
import difflib, re

BONES = ("body", "torso", "head", "armR", "armL", "foreR", "foreL", "handR", "handL", "legR", "legL", "shinR", "shinL", "footR", "footL")
GROUPS = {"arms": ("armR", "foreR", "handR", "armL", "foreL", "handL"), "legs": ("legR", "shinR", "footR", "legL", "shinL", "footL"),
          "hands": ("handR", "handL"), "feet": ("footR", "footL"), "limbArmR": ("armR", "foreR", "handR"), "limbArmL": ("armL", "foreL", "handL"),
          "limbLegR": ("legR", "shinR", "footR"), "limbLegL": ("legL", "shinL", "footL")}
LIMBS = ("limbArmR", "limbArmL", "limbLegR", "limbLegL")
ALIASES = {"leftArm": "armL", "rightArm": "armR", "leftLeg": "legL", "rightLeg": "legR", "forearmR": "foreR", "forearmL": "foreL", "chest": "torso", "hip": "body", "hips": "body"}

# name: (type, default, lo, hi, unit, about)
S = lambda d, lo, hi, u, a: ("scalar", d, lo, hi, u, a)
HAND={k:S(.28,0,1,"0..1","Finger flexion. Individual digits override curl") for k in ("curl","thumb","index","middle","ring","pinky")}
HAND["spread"]=S(.12,-1,1,"-1..1","Fan the four fingers")
INERTIA=S(0,0,1,"0..1","Spring follow-through before locks")
SIZE = S(1., .01, 20, "x", "Size multiplier. 125%, 1.25x or 1.25")
FACE = {
    "jaw.open": S(0, 0, 1, "0..1", "Jaw drop. 0 is a clean closed mouth"), "jaw.rotate": S(0, -14, 14, "deg", "Sideways jaw rotation"),
    "mouth.width": S(1, .3, 1.8, "x", "Lip width"), "mouth.round": S(0, 0, 1, "0..1", "Lip rounding for O and U"),
    "mouth.cornerL": S(0, -1, 1, "-1..1", "Left corner: smile +, frown -"), "mouth.cornerR": S(0, -1, 1, "-1..1", "Right corner"),
    "mouth.teeth": S(.5, 0, 1, "0..1", "Upper teeth visibility while open"), "mouth.lowerTeeth": S(0, 0, 1, "0..1", "Lower teeth visibility"),
    "mouth.tongue": S(.35, 0, 1, "0..1", "Tongue height"), "mouth.press": S(0, 0, 1, "0..1", "Lips pressed together (M, B, P)"),
    "mouth.bite": S(0, 0, 1, "0..1", "Lower lip under the teeth (F, V)"), "mouth.scale": SIZE,
    "mouth.x": S(0, -2, 2, "px", "Offset"), "mouth.y": S(0, -1, 1, "px", "Offset"),
    "cheek": S(0, 0, 1, "0..1", "Cheek lift"), "eyes.scale": S(1, .3, 1.6, "x", "Eye size, kept inside the face"),
    "gaze.x": S(0, -1, 1, "-1..1", "Look to the character's left (+)"), "gaze.y": S(0, -1, 1, "-1..1", "Look up (+)"),
    "pupil.size": S(1, .4, 1.8, "x", "Iris size"), "iris.glow": S(0, 0, 8, "power", "Iris emission"), "catchlight": S(.6, 0, 2, "0..2", "Eye highlight"),
    "blush": S(0, 0, 1, "0..1", "Cheek color"), "brow.separation": S(0, -.6, .6, "px", "Distance between brows"),
}
for _k in "LR":
    FACE.update({f"brow{_k}.inner": S(0, -1, 1, "px", "Inner end height"), f"brow{_k}.outer": S(0, -1, 1, "px", "Outer end height"),
        f"brow{_k}.angle": S(0, -35, 35, "deg", "Tilt. + lowers the inner end"), f"brow{_k}.bend": S(0, -1, 1, "px", "Arch"),
        f"brow{_k}.compress": S(0, 0, .6, "0..0.6", "Shorten"), f"brow{_k}.scale": SIZE,
        f"lid{_k}.close": S(0, 0, 1, "0..1", "Upper lid. 1 is shut"), f"lid{_k}.squint": S(0, 0, 1, "0..1", "Lower lid")})
FACE_ALIAS = {"jaw": "jaw.open", "smile": "mouth.corners", "mouth.corner": "mouth.corners", "blink": "lids.close", "squint": "lids.squint", "brows.lift": "brows.lift"}
FACE_GROUPS = {"mouth.corners": ("mouth.cornerL", "mouth.cornerR"), "lids.close": ("lidL.close", "lidR.close"), "lids.squint": ("lidL.squint", "lidR.squint"),
               "browL.lift": ("browL.inner", "browL.outer"), "browR.lift": ("browR.inner", "browR.outer"), "brows.lift": ("browL.inner", "browL.outer", "browR.inner", "browR.outer"),
               "brows.angle": ("browL.angle", "browR.angle"), "brows.scale": ("browL.scale", "browR.scale")}
BONE = {"rotation": ("rotation", [0, 0, 0], -3600, 3600, "deg", "Additive FK rotation x,y,z"), "scale": SIZE, "offset": ("vector", [0, 0, 0], -8, 8, "px", "Local offset")}
LIMB = {"bend": S(0, -4, 4, "px", "Curve the whole limb forward/back at bendAt"), "bendSide": S(0, -4, 4, "px", "Curve sideways"), "bendAt": S(.5, .1, .9, "0..1", "Curve position, shoulder/hip 0 to wrist/ankle 1"),
        "taper": S(0, -.6, .8, "0..0.8", "Narrow toward the end"), "twist": S(0, -180, 180, "deg", "Twist along the limb"), "stretch": S(1, .4, 2.5, "x", "Length"),
        "volume": S(1, 0, 1, "0..1", "Keep volume when stretched")}
ACTOR = {"position": ("vector", None, -1e4, 1e4, "blocks", "World position of the feet"), "yaw": S(0, -36000, 36000, "deg", "Body facing"), "scale": SIZE,
         "visible": ("bool", True, None, None, "", "Render visibility, independent of scale"), "held.scale": SIZE, "tint": ("color", [1, 1, 1], 0, 4, "rgb", "Skin tint"),
         "emit": S(0, 0, 8, "power", "Self illumination"), "hair.scale": SIZE, "cloth.scale": SIZE, "wear.scale": SIZE}
OBJECT = {"position": ("vector", [0, 0, 0], -1e4, 1e4, "blocks", "Grip position, or offset from its parent"), "rotation": ("rotation", [0, 0, 0], -3600, 3600, "deg", "x,y,z"),
          "scale": SIZE, "visible": ("bool", True, None, None, "", "Visibility"), "emit": S(0, 0, 20, "power", "Glow")}
CAMERA = {"fov": S(None, 5, 140, "deg", "Vertical field of view"), "focal": S(None, 4, 600, "mm", "Focal length on camera.sensor (vertical)"), "sensor": S(24, 4, 70, "mm", "Sensor HEIGHT. 24 is full frame"),
          "roll": S(0, -360, 360, "deg", "Bank"), "position": ("vector", None, -1e4, 1e4, "blocks", "Eye point"), "target": ("vector", None, -1e4, 1e4, "blocks", "Look-at point"),
          "offset": ("vector", [0, 0, 0], -100, 100, "blocks", "Move in camera space: right, up, forward"), "anchor": ("vector", [.5, .5], 0, 1, "screen", "Where the lock target sits. 0,0 is top left"),
          "distance": S(1, .05, 20, "x", "Multiply eye-to-target distance"), "focus": S(None, .05, 500, "blocks", "Focus distance"), "aperture": S(None, 0, .2, "blocks", "Lens radius for depth of field"),
          "bob": S(0, 0, 3, "x", "Walk bob"), "handheld": S(None, 0, 1, "blocks", "Handheld drift"), "shake": S(1, 0, 3, "x", "Shake master"), "strength": S(1, 0, 1, "0..1", "Lock strength")}
AXES = dict(x=0, y=1, z=2, r=0, g=1, b=2)


class PropertyError(ValueError):
    def __init__(s, msg, legal=None, hint=None): super().__init__(msg); s.legal, s.hint = legal, hint


def near(word, options):
    hit = difflib.get_close_matches(word, list(options), 1, .5); return hit[0] if hit else None


def lookup(path, actors=(), objects=()):
    """Resolve a user path to a list of (canonical path, spec, axis). Raises PropertyError with a suggestion."""
    parts = path.split("."); head, rest = parts[0], parts[1:]
    if head == "camera": return _pick("camera", CAMERA, rest)
    if head == "look":
        import hdr
        ok = {k: n for k, n in hdr.FIELDS + hdr.POST}
        if not rest or rest[0] not in ok: raise PropertyError(f"Unknown look channel '{'.'.join(rest)}'", ", ".join(ok), rest and near(rest[0], ok))
        n = ok[rest[0]]; return [("look." + rest[0], ("vector" if n == 3 else "scalar", None, -1e3, 1e3, "", "Grade or environment"), AXES[rest[1]] if len(rest) > 1 else None)]
    if head in objects: return _pick(head, OBJECT, rest)
    if head not in actors: raise PropertyError(f"Unknown subject '{head}'", ", ".join(["camera", "look", *actors, *objects]), near(head, ["camera", "look", *actors, *objects]))
    if not rest: raise PropertyError(f"'{head}' needs a property, for example {head}.scale", ", ".join(ACTOR))
    if rest[0] == "face":
        key = ".".join(rest[1:]); key = FACE_ALIAS.get(key, key); names = FACE_GROUPS.get(key, (key,))
        for n in names:
            if n not in FACE: raise PropertyError(f"Unknown face control '{key}'", ", ".join([*FACE, *FACE_GROUPS]), near(key, [*FACE, *FACE_GROUPS]))
        return [(f"{head}.face.{n}", FACE[n], None) for n in names]
    if rest[0] in ("eyes", "eye", "brows", "mouth") and rest[1:] == ["scale"]:
        k = {"eyes": ("eyes.scale",), "eye": ("eyes.scale",), "brows": ("browL.scale", "browR.scale"), "mouth": ("mouth.scale",)}[rest[0]]
        return [(f"{head}.face.{n}", FACE[n], None) for n in k]
    bone = ALIASES.get(rest[0], rest[0])
    if bone in ("hands","handR","handL") and len(rest)==2 and rest[1] in HAND:
        return [(f"{head}.{b}.{rest[1]}",HAND[rest[1]],None) for b in GROUPS.get(bone,(bone,))]
    if rest[1:]==["inertia"] and bone in BONES and not bone.startswith(("hand","foot")):
        return [(f"{head}.{bone}.inertia",INERTIA,None)]
    if bone in GROUPS:
        if bone in LIMBS and len(rest) > 1 and rest[1] in LIMB: return [(f"{head}.{bone}.{rest[1]}", LIMB[rest[1]], None)]
        return [r for b in GROUPS[bone] for r in _pick(f"{head}.{b}", BONE, rest[1:])]
    if bone in BONES:
        if len(rest) > 1 and rest[1] in LIMB:  # armL.bend is the whole left arm
            limb = {"arm": "limbArm", "for": "limbArm", "han": "limbArm", "leg": "limbLeg", "shi": "limbLeg", "foo": "limbLeg"}.get(bone[:3])
            if limb: return [(f"{head}.{limb}{bone[-1]}.{rest[1]}", LIMB[rest[1]], None)]
        return _pick(f"{head}.{bone}", BONE, rest[1:])
    two = ".".join(rest[:2])
    if two in ACTOR: return _pick(head, ACTOR, [two, *rest[2:]])
    if rest[0] in ACTOR: return _pick(head, ACTOR, rest)
    opts = [*ACTOR, *BONES, *GROUPS, "face"]
    raise PropertyError(f"Unknown property '{'.'.join(rest)}' on {head}", ", ".join(opts), near(rest[0], opts))


def _pick(prefix, table, rest):
    if not rest or rest[0] not in table:
        got = ".".join(rest); raise PropertyError(f"Unknown property '{got}' on {prefix}", ", ".join(table), near(got, table) if got else None)
    axis = None
    if len(rest) > 1:
        if rest[1] not in AXES: raise PropertyError(f"'{rest[1]}' is not an axis of {prefix}.{rest[0]}", "x, y, z")
        axis = AXES[rest[1]]
    return [(f"{prefix}.{rest[0]}", table[rest[0]], axis)]


UNIT = re.compile(r"^(-?(?:\d+\.?\d*|\.\d+))(%|x|deg|mm|px|b|)$")
def number(text, spec=None, path=""):
    m = UNIT.match(str(text).strip())
    if not m: raise PropertyError(f"'{text}' is not a number for {path or 'this value'}", "125%, 1.25x, 1.25, 30deg, 35mm")
    v = float(m[1]); v = v / 100 if m[2] == "%" else v
    if spec and spec[2] is not None and not spec[2] <= v <= spec[3]:
        raise PropertyError(f"{path} = {text} is out of range", f"{spec[2]:g} to {spec[3]:g} {spec[4]}".strip(), f"{min(max(v, spec[2]), spec[3]):g}")
    return v


def discover(filter="", actor="ACTOR", obj="OBJECT"):
    rows = []
    add = lambda pre, table: rows.extend(dict(path=f"{pre}.{k}", type=v[0], default=v[1], min=v[2], max=v[3], unit=v[4], about=v[5]) for k, v in table.items())
    add(actor+".handR",HAND); add(actor+".handL",HAND); add(actor+".head",{"inertia":INERTIA})
    add(actor, ACTOR); add(actor + ".BONE", BONE); add(actor + ".LIMB", LIMB); add(actor + ".face", FACE); add(obj, OBJECT); add("camera", CAMERA)
    return [r for r in rows if filter.lower() in (r["path"] + r["about"]).lower()]
