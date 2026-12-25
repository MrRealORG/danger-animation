"""Aftershock • isolated film extension for Danger Animation 5.0."""

import argparse, os, sys, time, subprocess, json, random, shutil
from pathlib import Path
from math import sin, cos, pi
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument(
    "--engine", type=Path, default=HERE.parent.parent, help="Danger Animation 5.0 checkout"
)
parser.add_argument("--size", type=int, default=864, help="Even square resolution")
parser.add_argument("--frame", type=int, help="Render a single PNG at a frame from 0 to 947")
parser.add_argument("--start", type=int, default=0, help="First frame for an MP4")
parser.add_argument("--end", type=int, default=948, help="Exclusive end frame")
parser.add_argument("--output", type=Path, help="New output path")
parser.add_argument("--silent", action="store_true", help="Do not include the sound effects mix")
parser.add_argument("--skin", type=Path)
parser.add_argument("--music", type=Path)
parser.add_argument("--music-delay", type=float, default=0)
parser.add_argument("--music-gain", type=float, default=-7.1)
args = parser.parse_args()
size = args.size
if not (128 <= size <= 4096 and size % 2 == 0):
    parser.error("Choose an even size from 128 to 4096.")
if not 0 <= args.start < args.end <= 948 or (args.frame is not None and not 0 <= args.frame < 948):
    parser.error("Choose frames within 0 through 947.")
source = args.engine.resolve()
output = args.output or Path(
    "Aftershock.mp4" if args.frame is None else f"Aftershock-{args.frame:03d}.png"
)
if output.exists():
    parser.error("Output exists. Set --output to a new filename.")
if output.suffix.lower() != (".mp4" if args.frame is None else ".png"):
    parser.error("Use .mp4 for video or .png for a still.")
if not (source / "danger.py").is_file():
    parser.error("Pass --engine with the path to the danger-animation repository.")
if not shutil.which("patch"):
    parser.error("Install the patch utility to apply the local extension.")
# Build in a private directory. No writes to the main engine or its installed libraries.
work = TemporaryDirectory(prefix="aftershock-")
local = Path(work.name)
for path in list(source.glob("*.py")) + [source / "world.cpp", source / "fx.cpp"]:
    shutil.copy2(path, local / path.name)
subprocess.run(
    ["patch", "-p1", "--batch", "--fuzz=0", "-i", str(HERE / "film.patch")], cwd=local, check=True
)
skins = source / "assets/skins/danger"
shutil.copy2(skins / "Mira.png", local / "Mira.png")
shutil.copy2(args.skin or skins / "GamerGG19.png", local / "gamergg19.png")
os.environ.setdefault("OMP_NUM_THREADS", str(min(6, os.cpu_count() or 1)))
os.environ.setdefault("OMP_WAIT_POLICY", "PASSIVE")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, str(local))
import numpy as np
import danger, director, rigs, materials

F = 30


def t(x):
    return round(x * F)


def K(*k):
    return [[t(a), *b] for a, *b in k]


def tr(keys, f):
    return danger.track(keys, f)


def val(keys, f):
    return float(tr(keys, f)[0])


def sm(a, b, x):
    return danger.smooth((x - a) / (b - a))


def pos(x):
    return np.array(x, float)


def timed(a, b, **kw):
    return {"from": t(a), "to": t(b), **kw}


def part(a, b, preset, at, **kw):
    return timed(a, b, preset=preset, at=at, **kw)


from courtyard import layout
ops = layout()

colors = {
    "soil": [125, 87, 61],
    "sod": [109, 156, 67],
    "leaf1": [52, 118, 62],
    "leaf2": [99, 148, 61],
    "sandstone": [216, 211, 199],
    "concrete": [171, 180, 190],
    "tar": [61, 67, 77],
    "iron": [105, 106, 108],
    "rust": [167, 72, 46],
    "tile": [213, 218, 222],
    "trim": [54, 68, 81],
    "yellow": [254, 193, 75],
    "glass1": [62, 94, 114],
    "warm": [255, 186, 98],
    "ochre": [212, 137, 58],
}


def tile(name, c):
    y, x = np.mgrid[:16, :16]
    r = np.random.default_rng(sum(map(ord, name)))
    d = np.minimum.reduce([x, 15 - x, y, 15 - y])
    rough = name in ["soil", "sod", "leaf1", "leaf2"]
    z = r.standard_normal((16, 16))
    k = 1 + (z * 0.12 + r.standard_normal((8, 8)).repeat(2, 0).repeat(2, 1) * 0.086) * (
        1 if rough else 0.27
    )
    if not rough:
        k[d == 0] *= 0.87
        k[(x == 0) | (y == 0)] *= 1.11
    if name == "glass1":
        k *= 0.69 + 0.64 * (y / 16)
        k[(x + y) % 13 < 2] *= 1.2
    if name == "iron":
        k[(y % 4 == 0) & (x > 0)] *= 0.78
    if name.startswith("leaf"):
        k[(x + y) % 3 == 0] *= 0.71
    if name == "tar":
        k *= 0.83 + z * 0.13
        k[(x % 8 == 0) | (y % 8 == 0)] *= 0.75
    a = np.full((16, 16, 4), 255, np.uint8)
    a[:, :, :3] = np.clip(k[:, :, None] * c, 0, 255)
    if name == "soil":
        top = y < r.integers(2, 6, (1, 16))
        a[top, :3] = np.clip(k[top, None] * [118, 154, 71], 0, 255)
    return (a, name)


tiles = {n: tile(n, c) for n, c in colors.items()}
materials.TEXTURES["soil"] = ("sod", "soil", "soil")
# center of the two actors: he faces forward, she steps toward him from the path.
P = K(
    (0, -0.31, -0.19, -0.31),
    (1.27, -0.31, 0, -0.27),
    (2.66, -0.25, 0, -0.1),
    (4.2, -0.25, 0, 0),
    (8.45, -0.25, 0, 0),
    (10.2, -0.19, 0, 0.19),
    (11.65, -0.19, 0, 0.19),
    (12.05, -0.3, 0, 0.04),
    (12.7, -0.27, 0, 0.27),
    (17.4, -0.27, 0, 0.27),
    (18.15, -0.17, 0, 0.53),
    (20.92, -0.17, 0, 0.53),
    (21.94, -0.11, 0, 0.36),
    (22.37, -0.11, 0.05, 0.36),
    (23.65, -0.11, 0.22, 0.36),
    (25.8, -0.11, 0.88, 0.36),
    (26.8, -0.11, 0.81, 0.36),
    (28.5, -0.11, 0.96, 0.37),
    (29.87, -0.11, 0.69, 0.45),
    (30.96, -0.11, 0.89, 0.71),
    (31.6, -0.11, 0.94, 1.13),
)
G = K(
    (0, 0.32, 0, 3.18),
    (4, 0.32, 0, 3.18),
    (5.6, 0.32, 0, 2.41),
    (7.27, 0.24, 0, 1.59),
    (8.43, 0.24, 0, 1.59),
    (10, 0.23, 0, 1.36),
    (11.66, 0.23, 0, 1.36),
    (11.97, 0.13, 0.046, 1.21),
    (12.43, 0.12, 0, 1.21),
    (12.83, 0.18, 0, 1.26),
)
hero = dict(
    rig="pro",
    skin="gamergg19.png",
    position=P,
    bodyYaw=K(
        (0, -11),
        (2, 12),
        (3, 14),
        (8.6, 17),
        (10.45, 18),
        (11.6, 18),
        (12.1, -14),
        (13, 13),
        (17.4, 13),
        (18.62, 19),
        (21.2, 5),
        (22, -9),
        (23.8, 4),
        (26, -5),
        (27.5, 22),
        (28.9, 14),
        (30, -14),
        (31.6, 18),
    ),
    bones={},
)
girl = dict(
    rig="pro",
    skin="Mira.png",
    position=G,
    scale=0.94,
    bodyYaw=K(
        (0, 195),
        (5.8, 199),
        (7.23, 194),
        (8, 185),
        (10.4, 206),
        (11.65, 201),
        (12.26, 157),
        (12.69, 109),
        (12.87, 96),
    ),
    bones={},
    clips=[
        dict(clip="idle"),
        dict(clip="walk", at=t(4.05), speed=0.61, blend=9),
        dict(clip="idle", at=t(6.94), blend=12),
    ],
    to=t(21.85),
)
B = hero["bones"]


def poses(*keys):
    for q in set(k for a, d in keys for k in d):
        B[q] = K(*[(a, *d[q]) for a, d in keys if q in d])


def pose(a, h=None, ch=None, r=None, l=None, fr=None, fl=None, leg=None, shin=None, tor=None):
    d = {}
    for name, v in zip(
        ["head", "chest", "armR", "armL", "foreR", "foreL", "torso"], [h, ch, r, l, fr, fl, tor]
    ):
        if v is not None:
            d[name] = v if isinstance(v, tuple) else (v, 0, 0)
    for n, v in [("leg", leg), ("shin", shin)]:
        if v is not None:
            for side, u in zip("RL", v):
                d[n + side] = (u, 0, (-5 if side == "R" else 5) if n == "leg" else 0)
    return a, d


poses(
    pose(0, (16, 15, 7), 14, (-38, 10, -27), (-57, -13, 23), -28, -13, (-68, -10), (85, 120), 22),
    pose(0.37, (25, 7, -3), 20, (-5, 6, -13), (-24, -8, 15), -37, -36, (-62, -20), (79, 108), 17),
    pose(0.84, (6, 1, -3), 12, (-25, 9, -16), (-33, 0, 16), -58, -38, (-53, -18), (64, 99), 13),
    pose(1.23, (19, -13, -7), 22, (-17, 12, -7), (-8, -9, 11), -17, -16, (-45, -28), (61, 66), 22),
    pose(1.94, (12, 3, 5), 6, (9, 0, -12), (14, 0, 7), -21, -28, (-18, 7), (23, 13), 4),
    pose(2.7, (7, 2, 7), 0, 4, 2, -12, -13, (-5, 5), (4, 3), 0),
    pose(3.07, (-6, -4, 3), -2),
    pose(3.86, (4, 0, -5), 0, (-4, 0, -7), (-8, 0, 9), -15, -21),
    pose(4.5, (-2, -7, 5), -4, r=(-22, 0, -14), fr=-52),
    pose(5, (6, 1, 2), 0, r=(-28, 0, -10), fr=-53),
    pose(6.5, (3, -2, -6), 1, (-8, 0, -5), (-2, 0, 2), -8, -8),
    pose(7.9, (1, 0, -2), 0),
    pose(8.69, (9, -3, 7), 1),
    pose(9.28, (5, 1, 4), 2, l=(-11, 0, 9), fl=-21),
    pose(10.17, (0, 0, -4), 3, l=(-50, -4, 9), fl=-29),
    pose(10.9, (5, 2, -3), 6, l=(-72, -8, 4), fl=-8),
    pose(11.65, (0, -4, -3), 4, r=(-8, 0, -6), l=(-67, -8, 6), fl=-16),
    pose(11.93, (-10, -3, -7), -9, (-37, 3, -26), (-88, 0, 28), -42, -33, (-28, 8), (41, 14)),
    pose(12.65, (21, 6, 6), 11, (-37, 8, -16), (-56, -7, 8), -22, -20, (-41, -12), (54, 30), 10),
    pose(13.38, (22, 4, 5), 9, (-18, 7, -10), (-34, 0, 6), -26, -18, (-29, -16), (40, 25), 5),
    pose(17.1, (14, -4, 6), 10, (-13, 0, -7), (-14, 0, 7), -15, -16, (-36, -12), (49, 37), 10),
    pose(17.8, (9, -10, -5), 13, (-7, 10, -10), (-15, -5, 12), -14, -24, (-67, -21), (90, 116), 16),
    pose(18.35, (15, 4, 1), 14, (2, 10, -7), (-18, 0, 6), -16, -7, (-64, -25), (79, 119), 17),
    pose(19, (17, 5, -7), 19, (0, 0, -7), (-13, 0, 7), -21, -6, (-65, -21), (79, 118), 20),
    pose(19.6, (9, -11, 0), 14, l=1, fl=-22),
    pose(20.22, (13, 0, 6), 10, r=-6, l=0, fr=-58, fl=-49),
    pose(20.92, (1, -12, 4), 15, (-16, 0, -11), (-17, 0, 10), -71, -68, (-61, -33), (80, 89), 11),
    pose(21.56, (22, 8, -4), 17, (-13, 3, -12), (-9, 0, 14), -94, -93, (-48, -42), (67, 71), 12),
    pose(22.03, (12, 0, 2), 20, (2, 0, -7), (4, 0, 6), -96, -100, (-36, -33), (54, 61), 11),
    pose(22.26, (-24, 9, 1), -13, (11, 0, -46), (19, 0, 56), -26, -17, (-4, 12), (9, 8), -5),
    pose(22.87, (21, -2, -4), 4, (12, 0, -23), (17, 0, 21), -21, -16, (-7, 4), (10, 11), 2),
    pose(24.0, (11, -8, -3), 0, (4, 0, -13), (8, 0, 12), -16, -11, (-9, 3), (15, 11), 1),
    pose(25.9, (4, 6, -3), -1, (13, 0, -17), (8, 0, 15), -29, -17, (-18, 9), (19, 17), 0),
    pose(26.62, (-4, 3, 2), -4, (-1, 0, -19), (11, 0, 18), -32, -14, (-17, 9), (24, 19)),
    pose(27.43, (0, -18, 3), (-2, 4, 1), (-48, 7, -17), (14, 0, 15), -45, -13),
    pose(28.2, (5, -19, -6), (-4, 5, 2), (-54, 9, -18), (15, 0, 16), -48, -16, (-25, 19), (29, 26)),
    pose(29.17, (1, -16, -2), (-2, 3, 2), (-57, 10, -23), (14, 0, 19), -76, -17),
    pose(29.94, (2, 11, 6), (-4, -12, 4), (-12, 18, -42), (33, 0, 28), -98, -25, (-35, 16), (43, 32), 3),
    pose(30.7, (-2, 5, -2), (-7, 8, -3), (-39, 6, -34), (15, 0, 12), -70, -14, (-17, 9), (24, 17), 0),
    pose(31.25, (-6, -25, -2), (3, 14, 0), (-69, 16, -13), (28, 0, 24), -35, -26),
    pose(31.58, (-14, -24, -1), 16, (-106, 12, -8), (46, 0, 34), -6, -21),
)
B = girl["bones"]
poses(
    pose(0, (8, 0, 0), 2, 2, 3, -9, -10),
    pose(4.8, (7, -6, -2), -2, 1, 2, -6, -7),
    pose(5.62, (-5, 7, 5), 1, r=(-26, 2, -44), fr=-85),
    pose(6, (-4, -2, -9), 3, r=(-32, 7, -25), fr=-97),
    pose(6.59, (-2, -7, 9), 2, r=(-36, 8, -34), fr=-89),
    pose(7.29, (-4, 7, 4), 4, (-11, 0, -12), (-12, 0, 9), -18, -23),
    pose(7.81, (-9, 3, -6), 8),
    pose(8.59, (-4, 3, -5), 1, (-7, 0, -5), (-9, 0, 5), -11, -10),
    pose(9.3, (-4, 4, 1), 3, r=(-22, 11, -9), fr=-23),
    pose(10.25, (-13, -8, -6), 6, r=(-56, 6, -10), fr=-21),
    pose(10.91, (-7, -6, -9), 4, r=(-66, 4, -4), fr=-9),
    pose(11.66, (-7, -9, -3), 2, (-69, 0, -5), (-7, 0, 4), -6, -11),
    pose(11.85, (-34, -4, -11), 20, (-97, 0, -46), (43, 0, 57), -42, -27, (-24, 9), (35, 13)),
    pose(12.28, (8, 20, -9), 4, (-19, 0, -29), (19, 0, 25), -31, -11, (-32, 9), (54, 43)),
    pose(12.65, (2, -22, -5), 4, (7, 0, -27), (6, 0, 35), -18, -12, (-13, 5), (22, 14)),
    pose(12.92, (4, -26, -2), 0, (1, 0, -27), (-2, 0, 25), -7, -4, (0, 0), (2, 4)),
)
B["hip"] = K(
    (11.68, 0, 0, 0),
    (11.95, 9, 0, 4),
    (12.18, -26, 0, 2),
    (12.57, -90, 0, 4),
    (12.72, -80, 0, 3),
    (12.98, -89, 0, 0),
)
# hand-painted atlas, additional 3D facial features and moving strands
M = rigs.MATS


def mat(n, c):
    c = [int(c[i : i + 2], 16) for i in (0, 2, 4)]
    M[n] = (c, [round(x * 0.91) for x in c], "noise")


for nm, c in dict(
    iris="2f8789",
    pine="48852b",
    ink="19101f",
    hair="2d2038",
    heir="422f4d",
    brow="3e2714",
    blush="f29387",
    skin="ffd3ba",
    mouth="65323d",
    whites="fff9eb",
    slate="273546",
    kevlar="151d29",
    rubber="101520",
    barrel="434e57",
    visor="7f9bab",
    rose="ec644f",
    headband="5a3b4b",
    onyx="0b0c12",
).items():
    mat(nm, c)
orig = rigs.actor


def face(b, j, s, f):
    girl = j == 1
    eye = val(
        K(
            (0, 1),
            (1, 0.72),
            (2.8, 0.85),
            (3.2, 1.07),
            (4.5, 0.68),
            (5.5, 0.86),
            (7, 0.9),
            (8.7, 0.85),
            (9.2, 0.35),
            (10, 1),
            (11.69, 1),
            (11.82, 1.2),
            (12.64, 0.9),
            (17.5, 0.86),
            (18.24, 1.12),
            (19.3, 0.55),
            (19.97, 0.93),
            (20.55, 0.08),
            (21.28, 0.01),
            (21.76, 0.42),
            (22.05, 1.17),
            (23, 0.62),
            (26, 0.67),
            (30, 0.65),
            (31.5, 0.45),
        ),
        f,
    )
    if girl:
        eye = 1 - 0.83 * (sm(7.22, 7.54, s) - sm(7.88, 8.1, s)) - 0.99 * sm(11.76, 12.16, s)
    for tick in ([5.81, 10.31] if girl else [1.3, 3.79, 6.86, 9.8, 18.76]):
        eye *= 1 - max(0, 1 - abs(s - tick) / 0.094)
    mood = val(
        K(
            (0, 0),
            (2.7, 0),
            (4.6, 0.95),
            (8, 0.61),
            (9.34, 1),
            (11.62, 0.8),
            (11.82, -0.83),
            (18, -0.59),
            (19.2, -1),
            (21.6, -0.4),
            (22, -0.82),
            (23, -0.33),
            (31, -0.55),
        ),
        f,
    )
    if girl:
        mood = 0.75 + 0.23 * sin(3 * s) if s < 11.7 else -0.22
    rage = sm(21.37, 22.05, s) if not girl else 0
    dy = (
        val(
            K(
                (0, -0.24),
                (3, 0),
                (4.3, 0.04),
                (9, -0.08),
                (11.6, -0.08),
                (11.98, 0.02),
                (12.52, -0.32),
                (19, -0.26),
                (20.21, 0.1),
                (21.64, 0),
            ),
            f,
        )
        if not girl
        else 0.12
    )
    for side in [-1, 1]:
        x = side * 2.03
        b.box("head", [x, 2.07, 4.042], [2.13, 2.14, 0.086], "skin")
        ht = 1.78 * eye
        if eye > 0.12:
            b.box(
                "head",
                [x, 2.06, 4.116],
                [1.89, ht, 0.082],
                "whites" if rage < 0.4 else "blood",
                emit=0.15 + rage * 0.62,
            )
            off = side * (1.67 + 0.17 * sin(s * 2.3))
            b.box(
                "head",
                [off, 2.06 + dy * eye, 4.181],
                [1.02, ht * 0.94, 0.057],
                "iris" if girl else "pine" if rage < 0.35 else "blood",
                emit=0.08 + rage * 0.78,
            )
            b.box(
                "head",
                [off, 2.1 + dy * eye, 4.22],
                [0.48, ht * 0.71, 0.035],
                "ink" if rage < 0.45 else "holy",
                emit=rage * 3.0,
            )
            b.box(
                "head",
                [off - 0.19, 2.06 + ht * 0.23 + dy * eye, 4.25],
                [0.263, 0.247, 0.03],
                "white",
                emit=0.53,
            )
        slant = (22 * rage + (-18 if 12 < s < 21.1 else 0)) if not girl else -6
        b.box(
            "head",
            [x, 2.08 + ht * 0.47, 4.29],
            [2.01, 0.23 if girl else 0.16, 0.07],
            "ink",
            r=[0, 0, side * (slant * 0.56 if eye > 0.25 else -7 * mood)],
        )
        b.box(
            "head",
            [x, 2.68 + ht * 0.48, 4.55],
            [1.98, 0.27, 0.1],
            "hair" if girl else "brow",
            r=[0, 0, side * (slant - 6 * mood)],
        )
        if girl:
            b.box("head", [side * 2.52, 0.88, 4.12], [0.88, 0.24, 0.08], "blush")
        if 18.23 < s < 21.74 and not girl:
            drop = sm(18.25, 19.69, s)
            b.box(
                "head",
                [2.39 * side, 1.13 - drop * 0.61, 4.31],
                [0.17, drop * 1.23 + 0.03, 0.06],
                "glass",
                emit=0.23,
            )
        b.box(
            "head",
            [side * 0.45, 0.5 + mood * 0.11, 4.086],
            [0.55, 0.139, 0.071],
            "mouth",
            r=[0, 0, side * 27 * mood],
        )
    b.box(
        "head",
        [0, 0.47, 4.08],
        [0.51, 0.15 + (0.29 if 11.75 < s < 19.1 and not girl else 0), 0.092],
        "mouth",
    )
    if girl:
        tilt = sin(5 * s) * 3 + sin(2.6 * s) * 2
        for side in [-1, 1]:
            b.bone(
                "strand" + str(side),
                "head",
                [side * 3.45, 5, 3.84],
                [-4 - tilt, 0, side * (5 + 2 * sin(4 * s))],
            )
            b.box("strand" + str(side), [0, -3.9, 0], [1.05, 8.2, 1.06], "hair")
            b.box("strand" + str(side), [0, -8.3, 0], [0.76, 1.21, 0.9], "heir")
        b.bone(
            "locks", "head", [0, 6, -3.7], [-min(55, sm(11.7, 12.78, s) * 55) + 5 + tilt, 0, tilt * 0.3]
        )
        for n in range(-3, 4):
            b.box(
                "locks",
                [n * 1.06, -5.2 + 0.22 * abs(n), -0.44],
                [1.18, 14.3 - abs(n), 1.45],
                "heir" if n % 3 == 0 else "hair",
            )
        for x, y in [(0, 0.6), (0, -0.6), (-0.6, 0), (0.6, 0)]:
            b.box("head", [3.43 + x, 5.86 + y, 4.65], [0.77, 0.77, 0.54], "rose")
        b.box("head", [3.43, 5.86, 4.98], [0.63, 0.63, 0.33], "gold")
        for r in [-1, 1]:
            b.box("chest", [r * 2.74, 3.6, 2.48], [1.1, 7.1, 1.01], "hair")
    else:
        for n in range(6):
            b.box(
                "head",
                [n - 2.5, 5.8 + sin(n * 7) * 0.39, 4.32],
                [1.03, 1.7 + sin(n * 2) * 0.61, 0.64],
                "brow",
            )
        if 19.41 < s < 19.91:
            b.box(
                "head", [2.39, 0.3 - 8 * sm(19.41, 19.9, s), 4.6], [0.19, 0.41, 0.19], "glass", emit=0.28
            )


def soldiers(fr, s, f):
    for j in [-1, 1]:
        near = j == -1
        mm = 1 if near else -1
        r = sm(11.55, 11.69, s) - sm(11.7, 12.1, s) if near else 0
        q = sm(14.4, 15.36, s) - sm(16.53, 17.4, s)
        panic = sm(22.15, 22.67, s)
        z = 13.03 if near else 14.6
        # Low crouch, with the spotter standing directly behind
        h = rigs.Bones(fr, [-0.58 if near else 0.78, 0, z], rigs.rot(0, 177 if near else 185, 0), 0.065)
        y = 7.1 if near else 12.3
        h.bone(
            "core",
            "root",
            [0, y + 0.16 * sin(s * 5 + j), 0],
            [(14 if near else 6) - 11 * r - 16 * panic + sin(4 * s), 4 * j + q * 5, 3 * j],
        )
        for k in [-1, 1]:
            h.box("root", [k * 2.67, y * 0.56, k * 1.6], [4.53, y, 4.89], "kevlar", r=[k * 12, 0, k * 7])
            h.box("root", [k * 3.46, 1.71, 1 + k * 2], [4.8, 3.4, 6.2], "onyx")
            if near:
                h.box("root", [k * 2.73, 3.15, 4.97], [4.88, 5.87, 9], "slate", r=[-8, 0, -4 * k])
        h.box("core", [0, 5.83, 0], [9.55, 11.97, 6], "kevlar")
        h.box("core", [0, 6, 1.8], [10.5, 9.8, 4], "slate")
        for k in [-1, 0, 1]:
            h.box("core", [k * 3.1, 4, 4.26], [2.95, 4.14, 1.69], "rubber")
            h.box("core", [k * 3.1, 5.61, 4.95], [2.96, 0.84, 0.62], "barrel")
        h.bone(
            "head",
            "core",
            [0, 12, 0],
            [
                (-7 if near else -2) - q * 2 + sin(s * 6 + j) * 3 + panic * 4,
                4 * mm + q * 7 * j + panic * 16 * cos(s * 4) * j,
                -10 * q * j + 9 * r + 5 * sin(s * 3),
            ],
        )
        for c, d, m in [
            ([0, 3.56, 0], [8.45, 8.3, 8.34], "kevlar"),
            ([0, 6.4, -0.23], [9.6, 4.6, 9.7], "rubber"),
            ([0, 8.93, -0.23], [8.62, 0.97, 8.44], "slate"),
            ([0, 5.85, 1], [9.82, 1, 9.4], "onyx"),
            ([0, 3.77, 4.3], [8.68, 3.8, 1.2], "onyx"),
            ([0, 3.91, 5], [7.61, 2.44, 0.43], "visor"),
            ([0, 4.8, 5.4], [7.04, 0.28, 0.12], "steel"),
            ([0, 2.92, 5.41], [2.55, 1.13, 0.43], "rubber"),
            ([0, 1.14, 4.34], [5.18, 2.72, 1.21], "slate"),
        ]:
            h.box("head", c, d, m)
        for side in [-1, 1]:
            h.box("head", [side * 4.76, 3, 0], [1.44, 4.65, 4.34], "slate")
            h.box("head", [side * 5.52, 3, 0], [0.34, 2.76, 2.71], "rubber")
            h.box("core", [side * 6.1, 9, 1], [4.4, 5.4, 6], "rubber")
        # shouldered long rifle, lower and raise
        drop = 19 * q + 7 * panic if near else 42 - 28 * sm(13.5, 15.2, s) + 17 * q - 8 * panic
        h.bone(
            "gun",
            "core",
            [-2.31, 9.6, 5.86],
            [
                -12 + (drop if near else drop - 3) - r * 14,
                3 * mm + q * 7 * j + 1.8 * sin(3 * s),
                q * 20 - 6,
            ],
        )
        for side in [-1, 1]:
            A = h.point("core", [side * 6, 8, 1.4])
            D = h.point("gun", [0, -1.3, 2 if side < 0 else 12])
            C = (A + D) * 0.5 + np.array([side * 0.085, -0.14, 0.035])
            for a, b in ((A, C), (C, D)):
                axis = director.aim(b - a)
                fr.box((a + b) * 0.5, [0.121, 0.119, np.linalg.norm(b - a) / 2 + 0.035], axis, "kevlar")
            h.box("gun", [0, -1.3, 2 if side < 0 else 12], [3.75, 3.26, 3.85], "rubber")
        for c, d, m in [
            ([0, 0.3, 1], [2.6, 3, 9], "rubber"),
            ([0, 0, 8], [2.52, 2.43, 9], "barrel"),
            ([0, 0.15, 17], [1.03, 1.03, 12], "rubber"),
            ([0, 0.15, 24], [1.85, 1.85, 6.97], "slate"),
            ([0, 0.15, 27.5], [1.23, 1.23, 0.2], "onyx"),
            ([0, -2.13, 5], [1.62, 5.5, 2.9], "rubber"),
            ([0, 1.94, 3], [1.72, 1.45, 3], "slate"),
            ([0, 3.07, 3], [1.97, 1.89, 8.7], "onyx"),
            ([0, 3.07, 6.44], [2.45, 2.41, 2.87], "rubber"),
            ([0, 3.07, 7.91], [1.94, 1.95, 0.18], "visor"),
        ]:
            h.box("gun", c, d, m)
        for n in range(5):
            h.box("gun", [0, 0.44, 5.48 + n * 1.37], [2.6, 1.99, 0.71], "onyx")
        if near and 14.66 < s < 15.32:
            h.box("gun", [0, 0.26, 27.66], [0.34, 0.34, 0.18], "ember", emit=0.64)


def actor(fr, a, idx, f, fps, track, legacy):
    s = f / fps
    hide = (idx == 0 and 6.765 <= s < 8.11) or (idx == 1 and (5.64 <= s < 6.765 or 8.96 <= s < 9.965))
    if hide:
        fr = rigs.Frame(64)
    b, pts = orig(fr, a, idx, f, fps, track, legacy)
    face(b, idx, s, f)
    if not idx and s > 7:
        soldiers(fr, s, f)
    if idx == 1 and 11.68 < s < 21.76:
        for x, y, w in [
            (1.13, 4.4, 2.3),
            (0.52, 3.6, 2.6),
            (1.38, 2.7, 1.36),
            (1.14, 1.87, 0.7),
            (-1, 4.52, 0.56),
            (-0.72, 2.31, 0.42),
        ]:
            b.box("chest", [x, y, 2.56], [w, 0.89, 0.19], "cloth-red")
        b.box("head", [-2.7, 1.21, 4.39], [0.35, 1.45, 0.07], "cloth-red")
    if idx == 0 and 21.57 < s < 31.6:
        for n in range(15):
            u = sm(21.57 + n % 8 * 0.06, 23.8, s)
            an = n * 2.4 + s * (0.29 + 0.1 * (n % 5))
            r = 1.05 + 0.09 * (n % 9)
            sz = 0.014 + 0.008 * (n % 5)
            fr.box(
                [r * cos(an), u * (1.23 + sin(2 * s + n)), 0.33 + r * sin(an)],
                [sz, sz * 0.92, sz * 0.69],
                rigs.rot(n * 51, s * 105, s * 159),
                "stone",
                tint=(1, 0.3, 0.24),
            )
    return b, pts


rigs.actor = actor
shots = []


def shot(end, C, D=None, ap=2, roll=0, shake=0, **kw):
    a = shots[-1]["range"][1] if shots else 0
    shots.append(
        {
            "range": [a, t(end)],
            "from": C,
            "to": D or C,
            "aperture": ap,
            "roll": [[a, roll[0]], [t(end), roll[1]]] if type(roll) == tuple else roll,
            "shake": shake,
            "handheld": 0.42,
            **kw,
        }
    )


def follow(i, y=3.46, move=0, w=0.94):
    return dict(
        follow=dict(actor=i, bone="head", offset=[0, y, 1.6], weight=w, move=move),
        focus=dict(actor=i, bone="head", offset=[0, 3, 3.9]),
    )


shot(
    1.44,
    [1.47, 1.67, 1.59, -0.22, 0.66, 0, 39],
    [0.94, 1.54, 1.58, -0.2, 0.86, 0.08, 45],
    2.6,
    (5, -3),
    0.01,
)
shot(
    2.93,
    [1.66, 1.27, 0.59, -0.22, 1.34, -0.1, 46],
    [0.93, 1.65, 1.37, -0.21, 1.63, -0.07, 39],
    3.5,
    (-7, 1),
    **follow(0, 1, 0, 0.78),
)
shot(
    4.66,
    [-0.26, 1.74, 1.64, -0.22, 1.68, 0.1, 32],
    [0.18, 1.71, 1.35, -0.21, 1.68, 0.1, 29],
    4.7,
    (1, 5),
    **follow(0),
)
shot(
    5.64,
    [-0.78, 0.36, 1.89, 0.22, 0.24, 2.93, 38],
    [-0.68, 0.45, 1.51, 0.3, 0.43, 2.48, 36],
    3.6,
    (5, -3),
)
shot(
    6.76,
    [-1.39, 1.54, 1.77, -0.23, 1.65, 0.17, 32],
    [-0.67, 1.54, 1.36, -0.2, 1.61, 0, 35],
    4.5,
    (-3, 0),
    **follow(0, 2.3),
)
shot(
    8.11,
    [-0.24, 1.46, 0.04, 0.25, 1.57, 1.53, 43],
    [-0.18, 1.55, 0.12, 0.24, 1.52, 1.54, 40],
    4.7,
    (3, -3),
    **follow(1, 2.65),
)
shot(
    8.96, [2.94, 1.67, 1.36, 0.04, 1.12, 0.84, 49], [2.82, 1.54, 1.04, 0.04, 1.12, 0.8, 48], 2.6, (1, -2)
)
shot(
    9.95,
    [0.01, 1.73, 1.57, -0.23, 1.68, 0, 34],
    [-0.12, 1.62, 1.34, -0.23, 1.66, 0.18, 37],
    4.5,
    (-4, 0),
    **follow(0, 2.44),
)
shot(
    10.94, [1.61, 1.44, 0.73, 0.12, 1.18, 0.76, 34], [1.49, 1.37, 0.96, 0.09, 1.36, 0.79, 36], 4, (-5, 0)
)
shot(
    11.77,
    [2.41, 1.48, 0.58, -0.04, 1.54, 0.74, 41],
    [2.21, 1.6, 0.59, -0.01, 1.59, 0.72, 44],
    2.6,
    (2, 0),
)
shot(12.13, [3.41, 1.13, 1.34, 0, 1.26, 0.8, 42], [3.9, 1.26, 1.17, 0, 1.25, 0.7, 44], 0, (0, -9), 0.02)
shot(
    13.03,
    [2.72, 1.42, 2.16, 0.04, 1.17, 0.71, 47],
    [2.57, 0.35, 2.02, 0.04, 0.55, 0.65, 48],
    2,
    (-10, 0),
)
shot(
    14.42,
    [-1.48, 0.56, 8.71, 0.18, 1.03, 13.4, 41],
    [-1.5, 0.58, 9.01, 0.16, 1.04, 13.29, 40],
    2.2,
    (-5, 1),
)
shot(
    15.55,
    [-2.4, 0.92, 10.67, -0.69, 1.14, 12.55, 37],
    [-2.29, 1.14, 11.44, -0.58, 1.13, 12.67, 36],
    3.7,
    (2, -5),
)
shot(
    16.92,
    [1.68, 1.51, 12.14, 0.75, 1.62, 14.61, 34],
    [1.08, 1.64, 12.65, 0.83, 1.7, 14.52, 35],
    3.8,
    (6, -1),
)
shot(
    17.83,
    [1.41, 0.65, 10.72, -0.63, 1.12, 13, 40],
    [0.73, 1.02, 10.73, -0.61, 1.26, 13.02, 37],
    2.6,
    (1, -6),
)
shot(
    18.65,
    [-0.61, 1.14, 4.0, -0.1, 0.84, 0.94, 43],
    [-0.33, 0.89, 3.54, -0.1, 0.78, 0.96, 43],
    2.4,
    (-3, 3),
)
shot(
    19.43,
    [0.93, 0.42, 2.34, 0.08, 0.9, 0.87, 44],
    [0.84, 0.66, 1.97, 0.05, 0.92, 0.97, 39],
    4,
    (6, 0),
    **follow(0, 3.1, 0, 0.89),
)
shot(
    20.03,
    [-1.34, 1.51, 2.12, -0.65, 0.37, 1.32, 36],
    [-0.97, 1.26, 2.06, -0.69, 0.4, 1.33, 39],
    3.7,
    (-6, 0),
)
shot(
    21.5,
    [-1.21, 0.5, 9.83, -0.52, 1.17, 12.93, 36],
    [-1.39, 0.8, 10.27, -0.54, 1.23, 12.89, 30],
    2.9,
    (2, -4),
)
shot(
    22.16,
    [0.1, 0.93, 2.12, -0.12, 1.12, 0.64, 30],
    [-0.04, 1.18, 1.67, -0.15, 1.04, 0.81, 32],
    4.2,
    (0, -7),
    0.012,
    **follow(0, 3.4),
)
shot(
    23.53,
    [-0.12, 0.55, 2.79, -0.11, 1.22, 0.35, 50],
    [0.43, 0.66, 3.32, -0.11, 1.19, 0.35, 46],
    2.6,
    (-8, 1),
    0.015,
)
shot(
    24.8,
    [-1.46, 0.15, 11.67, -0.13, 1.02, 0.52, 58],
    [-0.66, 0.24, 9.12, -0.12, 1.33, 0.45, 53],
    1.3,
    (10, 3),
    0.024,
)
shot(
    25.8,
    [1.52, 0.8, 10.48, -0.55, 1.21, 12.94, 36],
    [1.45, 0.7, 10.83, -0.5, 1.17, 12.96, 38],
    3.2,
    (4, 9),
    0.014,
)
shot(
    27.82,
    [-1.83, 0.68, 4.16, -0.1, 1.83, 0.37, 43],
    [0.93, 1.3, 3.27, -0.13, 2.16, 0.42, 43],
    2.2,
    (-6, 3),
    0.015,
)
shot(
    28.65,
    [-2.11, 1.1, 9.45, 0.19, 1.16, 13.46, 41],
    [-1.46, 0.83, 9.1, 0.14, 1.11, 13.32, 40],
    2.8,
    (-6, 3),
    0.024,
)
shot(
    29.62,
    [0.36, 1.74, 4.06, -0.13, 1.98, 0.34, 41],
    [0.04, 1.11, 3.41, -0.1, 2.03, 0.56, 42],
    2,
    (-3, 6),
    0.013,
)
shot(
    30.47,
    [1.35, 1.89, 2.68, -0.04, 2.27, 0.52, 38],
    [0.17, 2.27, 2.61, -0.11, 2.19, 0.52, 35],
    3,
    (9, -4),
    0.015,
)
shot(
    31.6,
    [0.26, 2.63, 2.61, -0.17, 2.53, 0.56, 33],
    [0.09, 2.73, 2.48, -0.11, 2.53, 0.72, 34],
    2.8,
    (0, -5),
    0.012,
    **follow(0, 3.1),
)
lamps = [
    timed(-1, 21.88, at=[-1.9, 3.26, 2.34], color=[0.72, 0.98, 0.95], power=1.02, radius=5.1),
    timed(-1, 21.9, at=[1.59, 2.12, -0.4], color=[0.39, 0.86, 1.16], power=1.01, radius=4.3),
    timed(12, 32, at=[-2.2, 3.16, 10.76], color=[0.69, 0.82, 1.0], power=1.2, radius=5.6),
    timed(
        21.95,
        32,
        at=[-0.17, 2, -0.49],
        color=[1.88, 0.04, 0.018],
        power=K((21.95, 0), (22.26, 6), (22.92, 2.72), (26, 3.5), (31, 5.4)),
        radius=8.71,
        flicker=0.27,
        halo=True,
    ),
    timed(21.9, 32, at=[-0.75, 0.31, 0.79], color=[2.2, 0.08, 0.05], power=0.47, radius=4.8),
    timed(24, 32, at=[0.36, 1, 9.9], color=[1.5, 0.15, 0.09], power=1.42, radius=6.9),
]
parts = [
    part(0, 32, "rain", "camera", alpha=0.37, amount=1.55, size_scale=1.04),
    part(0, 4, "splash", [0, 0.02, 0], amount=0.52, scale=0.37),
    part(
        21.68,
        31.6,
        "embers",
        [0, 0, 0.34],
        color=[[2, 0.27, 0.1], [2, 0.04, 0.03], [1, 0.04, 0.02]],
        amount=1.39,
        scale=0.65,
    ),
    part(21.64, 22.3, "red-charge", [0, 1.22, 0.31], scale=0.74),
    part(22, 31.6, "aura-red", [0, 0.08, 0.38], alpha=0.053, light=0.16, amount=0.91),
    part(11.69, 11.8, "crimson-hit", [0.21, 1.43, 1.2], scale=0.42, light=0.1, amount=0.84),
    part(11.69, 11.81, "sparks", [0.21, 1.44, 1.3], scale=0.54, amount=0.74),
]
beams = [
    timed(
        11.62,
        11.78,
        style="laser",
        start=[-0.54, 1.36, 11.8],
        end=[0.24, 1.41, 1.3],
        grow=2,
        width=0.012,
        color=[2, 1.41, 0.79],
        power=1.3,
    )
]
for i in range(29):
    s = 22.15 + i * 0.32
    an = 2.4 * i
    if i % 3 == 2:
        continue
    beams.append(
        timed(
            s,
            s + 0.114,
            start=[-0.11 + 0.42 * sin(an), 1.8 + 0.6 * sin(s * 2), 0.37 + 0.31 * cos(an)],
            end=[-0.11 + (1.6 + i % 3) * sin(an), 0.01, 0.36 + (1.8 + i % 3) * cos(an)],
            width=0.0065,
            jitter=1.13,
            color=[2, 0.43, 0.25],
            branches=3,
            power=1.04,
            seed=53 + i,
        )
    )


def pulse(points):
    out = [(0, 0)]
    for sec, mag, length in points:
        out.extend([(sec - 0.05, 0), (sec, mag), (sec + length, 0)])
    return K(*out)


shader = dict(
    look="clean",
    sky="storm",
    letterbox=0,
    bloom=0.48,
    bloomThreshold=0.85,
    streak=0.1,
    aberration=0.44,
    ambient=[0.77, 0.94, 1.02],
    sunDir=[-0.54, 0.72, -0.47],
    sunCol=[245, 245, 253],
    intensity=0.27,
    wet=0.31,
    fog=0.071,
    low=0.049,
    halo=0.012,
    fogCol=[129, 154, 170],
    contrast=1.063,
    shadowB=0.048,
    shadowG=0.033,
    shadowR=0.008,
    grain=0.077,
    vignette=0.34,
    saturation=0.83,
    exposure=1.14,
    rain=0.12,
    tonemap=0.72,
    mist=0.04,
    temperature=-0.18,
    flash=pulse([(11.69, 0.27, 0.13), (22.17, 0.66, 0.34), (29.86, 0.24, 0.22), (31.49, 0.26, 0.16)]),
    speedlines=pulse([(11.8, 0.31, 0.24), (22.23, 0.38, 0.6), (29.86, 0.38, 0.38), (31.44, 0.7, 0.3)]),
    fade=K((0, 0.21), (0.22, 0), (31.53, 0), (31.6, 1)),
)
for sh in shots:
    s = sh["range"][0] / F
    if 11.76 < s < 12.11:
        sh["shader"] = dict(
            impact=1,
            exposure=1.01,
            flash=0,
            bloom=0,
            streak=0,
            vignette=0,
            ambient=[0.28, 0.3, 0.34],
            intensity=0.08,
            low=0.165,
            shadowR=0,
            shadowG=0,
            shadowB=0,
        )
    if 17.8 <= s < 20.03:
        sh["shader"] = dict(
            temperature=-0.33,
            ambient=[0.47, 0.82, 0.88],
            contrast=1.13,
            shadowG=0.06,
            shadowB=0.063,
            saturation=0.72,
        )
    if s >= 22.15:
        sh["shader"] = dict(
            ambient=[0.66, 0.48, 0.52],
            sunCol=[255, 150, 136],
            fogCol=[143, 104, 115],
            heat=0.78,
            heatLine=0.04,
            streak=0.04,
            streakR=1.2,
            streakG=0.45,
            streakB=0.4,
            aberration=1.32,
            bloom=0.42,
            bloomThreshold=0.86,
            contrast=1.13,
            temperature=0.07,
            saturation=1.07,
            low=0.082,
            shadowR=0.054,
            shadowG=0.011,
            shadowB=0.041,
        )
    if 24.73 < s < 25.5 or 27.7 < s < 28.2:
        sh["shader"] = dict(ambient=[0.88, 0.75, 0.8], fogCol=[130, 128, 143], temperature=0.02)
    if s > 30.4:
        sh["shader"].update(
            impact=K((31.32, 0), (31.44, 0.98), (31.6, 0.94)), aberration=K((31.23, 1), (31.55, 7))
        )
impacts = [
    dict(frame=t(x), at=where, kind=kind, power=k, block="soil")
    for x, where, kind, k in [
        (22.17, [0, 0.04, 0.36], "fire", 0.72),
        (29.85, [0, 0.06, 0.5], "fire", 0.76),
    ]
]
debris = [
    dict(
        frame=t(0.09),
        at=[-0.2, 0.43, 0.16],
        block="soil",
        count=33,
        speed=1.45,
        up=2.95,
        spread=0.82,
        size=0.045,
        life=1.85,
    ),
    dict(
        frame=t(1.27),
        at=[-0.45, 0.23, -0.05],
        block="soil",
        count=27,
        speed=1.34,
        up=2.29,
        spread=0.56,
        size=0.043,
        life=1.26,
    ),
]
scene = dict(
    format="danger.scene.1",
    fps=F,
    actors=[hero, girl],
    world=dict(seed=16, dimension="void", operations=ops, glow={"warm": 0.9}),
    shader=shader,
    shots=shots,
    particles=parts,
    lamps=lamps,
    impacts=impacts,
    beams=beams,
    debris=debris,
)
path = local / "project.json"
path.write_text(json.dumps(scene))
p, pixels, end = danger.readscene(path)
p["_tiles"] = tiles
p["render"].update(width=size, height=size, samples=1)
e = danger.engine(p)


def render(f):
    p["render"]["samples"] = (
        2
        if any(start <= f < end for start, end in [(348, 387), (655, 679), (886, 901), (935, 948)])
        else 1
    )
    return danger.evaluate(p, pixels, e, f)


if args.frame is not None:
    render(args.frame).save(output)
else:
    cmd = [
        danger.ffmpeg(),
        "-loglevel",
        "error",
        "-n",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{size}x{size}",
        "-r",
        "30",
        "-i",
        "-",
    ]
    if not args.silent:
        cmd += [
            "-ss",
            str(args.start / 30),
            "-t",
            str((args.end - args.start) / 30),
            "-i",
            str(HERE / "Aftershock-FX.opus"),
            "-c:a",
            "aac",
            "-b:a",
            "256k",
        ]
    cmd += [
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "14",
        "-pix_fmt",
        "yuv420p",
        "-threads",
        "3",
        "-movflags",
        "+faststart",
        str(local / "picture.mp4" if args.music else output),
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as enc:
        start = time.time()
        for f in range(args.start, args.end):
            enc.stdin.write(render(f).tobytes())
            if (f - args.start) % 30 == 0:
                print(f"Frame {f} of {args.end-1}, {time.time()-start:.1f} s elapsed", flush=True)
        enc.stdin.close()
        if enc.wait():
            raise RuntimeError("Encoding failed")
    if args.music:
        import audio_export
        audio_export.mix(danger.ffmpeg(), local / "picture.mp4", args.music, output,
                         args.start/30, (args.end-args.start)/30, args.music_delay,
                         args.music_gain, not args.silent)
print(output.resolve())
work.cleanup()
