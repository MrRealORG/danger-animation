"""Danger Animation | standalone command-line voxel cinematography."""

import argparse, bisect, ctypes as C, hashlib, json, math, os, subprocess, sys, time
from pathlib import Path
import numpy as np
import materials, performance, cinema
from PIL import Image, ImageFilter
from math import sin, cos, radians, pi

ROOT = Path(__file__).resolve().parent
MATERIALS = materials.BASE


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def emit(**data):
    print(json.dumps(data), flush=True)


def smooth(x):
    u = max(0, min(1, x))
    return u * u * (3 - 2 * u)


def track(keys, t, step=False):
    for (t0, *a), (t1, *b) in zip(keys, keys[1:]):
        if t < t1:
            w = 0 if step else smooth((t - t0) / (t1 - t0))
            return np.array(a) + (np.array(b) - a) * w
    return np.array(keys[-1][1:])


def rotation(x=0, y=0, z=0):
    return (
        np.array([[cos(y), 0, sin(y)], [0, 1, 0], [-sin(y), 0, cos(y)]])
        @ np.array([[cos(z), -sin(z), 0], [sin(z), cos(z), 0], [0, 0, 1]])
        @ np.array([[1, 0, 0], [0, cos(x), -sin(x)], [0, sin(x), cos(x)]])
    )


def pose(a, idx, f):
    def val(key):
        return track(a.get(key, [[0, 0]]), f)[0]

    w = val("walk")
    swing = sin(f * 2 * pi / 19) * w
    wave = val("wave")
    arm = 3 if a["arms"] == "slim" else 4
    tilt = rotation(y=radians(val("bodyYaw")))
    scale = a.get("scale", 1) / 16
    root = track(a["position"], f) + [0, (0.75 * cos(swing) + 0.125 * abs(sin(swing)) - 0.75), 0]
    eye = a.get("eyes", {})
    gaze = track(eye.get("gaze", [[0, 0]]), f, True)[0]
    blink = any(0 <= f - t < 2.2 for t in eye.get("blinks", []))
    pieces = []

    def bone(key):
        return rotation(*np.radians(track(a.get("bones", {}).get(key, [[0, 0, 0, 0]]), f)))

    mouth = track(a.get("mouth", [[0, 0]]), f, True)[0]

    def part(pivot, offset, dims, rot, base, coat, head=False, mirror=False):
        center = root + tilt @ (pivot + rot @ offset) * scale
        for k, uv in enumerate((base, coat)):
            if k and (not uv or not a.get("layer", True)):
                continue
            half = (np.array(dims) / 2 + ((0.5 if head else 0.25) if k else 0)) * scale
            pieces.append(
                [
                    *center,
                    *half,
                    *(tilt @ rot).T.ravel(),
                    *uv,
                    *dims,
                    k,
                    head and not k,
                    eye.get("x", 9),
                    eye.get("y", 12),
                    eye.get("height", 0),
                    gaze,
                    blink,
                    mirror,
                    idx,
                    mouth,
                ]
            )

    old = a["_legacy"]
    part([0, 12, 0], [0, 6, 0], [8, 12, 4], rotation(), [16, 16], None if old else [16, 32])
    part(
        [0, 24, 0],
        [0, 4, 0],
        [8, 8, 8],
        rotation(radians(val("headPitch")), radians(val("headYaw"))),
        [0, 0],
        [32, 0],
        True,
    )
    for s in [-1, 1]:
        left = s == 1 and not old
        part(
            [2 * s, 12, 0],
            [0, -6, 0],
            [4, 12, 4],
            rotation(s * swing) @ bone("leftLeg" if s == 1 else "rightLeg"),
            [16, 48] if left else [0, 16],
            None if old else [0, 48] if left else [0, 32],
            mirror=s == 1 and old,
        )
        lift = s * (0.071 + 0.032 * cos(f * 0.13))
        if s == -1:
            lift -= wave * (2.29 + 0.33 * sin((f - 103) * 0.41))
        part(
            [s * (4 + arm / 2), 22, 0],
            [0, -4, 0],
            [arm, 12, 4],
            rotation(-s * swing * 0.94 + 0.03 * sin(0.13 * f), 0, lift)
            @ bone("leftArm" if s == 1 else "rightArm"),
            [32, 48] if left else [40, 16],
            None if old else [48, 48] if left else [40, 32],
            mirror=s == 1 and old,
        )
    return pieces


def relocate(p, old, new):
    def rebase(obj, key):
        if key in obj:
            obj[key] = os.path.relpath(old / obj[key], new)

    rebase(p, "pack")
    for actor in p["actors"]:
        rebase(actor, "skin")
        rebase(actor.get("eyes", {}), "palette")
        for d in actor.get("decals", []):
            rebase(d, "texture")
    for obj in p.get("props", []) + p.get("bursts", []):
        for key in ["texture", "definition", "model"]:
            rebase(obj, key)


def palette(p):
    names = list(MATERIALS)
    for entry in p["world"].get("edits", []) + [
        op for op in p["world"].get("operations", []) if op.get("op") in ["place", "fill"]
    ]:
        mat = entry["block"] if isinstance(entry, dict) else entry[3]
        if mat not in names:
            names.append(mat)
    check(len(names) <= 2048, "Too many materials")
    p["_names"] = names
    return names


def readscene(path, override=None):
    p = json.loads(path.read_text())
    check(p.get("format") == "danger.scene.1", "Wrong project format")
    check(1 <= p["fps"] <= 120 and 1 <= len(p["actors"]) <= 64, "Invalid frame rate or actor count")
    end = 0
    for shot in p["shots"]:
        lo, hi = shot["range"]
        check(lo == end and isinstance(hi, int) and hi > lo, "Shots must cover consecutive frames")
        end = hi
        for key in ["from", "to"]:
            v = shot[key]
            check(
                len(v) == 7 and 5 <= v[-1] <= 140 and (v[0] != v[3] or v[2] != v[5]),
                "Invalid camera",
            )
    check(end > 0, "Empty timeline")
    pixels = []
    for i, a in enumerate(p["actors"]):
        src = override if i == 0 and override else path.parent / a["skin"]
        im = Image.open(src)
        check(
            im.format == "PNG" and im.size in [(64, 32), (64, 64)], "Expected a 64×64 or 64×32 PNG"
        )
        im = im.convert("RGBA")
        a["_legacy"] = im.height == 32
        if override and i == 0:
            a["arms"] = (
                "slim"
                if im.height == 64
                and im.getpixel((54, 20))[3] == 0
                and im.getpixel((55, 31))[3] == 0
                else "classic"
            )
            a.pop("eyes", None)
            a.pop("mouth", None)
            a.pop("decals", None)
        check(
            a["arms"] in ["classic", "slim"] and 0 < a.get("scale", 1) <= 10,
            "Check arm type or scale",
        )
        if a["_legacy"]:
            a["arms"] = "classic"
        tex = np.zeros((64, 64, 4), np.uint8)
        tex[: im.height] = np.asarray(im)
        pixels.append(tex)
        for key in ["position", "walk", "bodyYaw", "headYaw", "headPitch", "wave"]:
            if key not in a:
                continue
            keys = a[key]
            check(
                len(keys) > 0
                and all(len(v) == (4 if key == "position" else 2) for v in keys)
                and all(x[0] < y[0] for x, y in zip(keys, keys[1:])),
                f"Bad track {key}",
            )
        eye = a.get("eyes", {})
        check(
            eye.get("height", 0) in [0, 1, 2, 3]
            and 8 <= eye.get("y", 12) <= 15
            and 8 <= eye.get("x", 9) <= 10,
            "Eye region invalid",
        )
    palette(p)
    if p.get("pack"):
        p["_packpath"] = str(path.parent / p["pack"])
    p["_media"] = performance.prepare(p, path.parent)
    return p, np.ascontiguousarray(pixels), end


def engine(p):
    src = ROOT / "world.cpp"
    lib = ROOT / ("world-" + hashlib.sha256(src.read_bytes()).hexdigest()[:12] + ".so")
    if not lib.exists():
        temp = lib.with_suffix(f".{os.getpid()}.tmp")
        subprocess.run(
            [
                "g++",
                "-std=c++17",
                "-fopenmp",
                "-O3",
                "-ffast-math",
                "-shared",
                "-fPIC",
                str(src),
                "-o",
                str(temp),
            ],
            check=True,
        )
        temp.replace(lib)
    if "_tiles" not in p and p.get("pack"):
        p["_tiles"], _ = materials.load_pack(p["_packpath"], p["_names"], True)
    e = C.CDLL(str(lib))
    e.generate.argtypes = [C.c_uint]
    e.generate.restype = None
    e.patch.argtypes = [C.c_void_p, C.c_int]
    e.patch.restype = None
    e.paint.argtypes = [
        C.c_void_p,
        C.c_int,
        C.c_void_p,
        C.c_void_p,
        C.c_int,
        C.c_int,
        C.c_int,
        C.c_void_p,
        C.c_void_p,
    ]
    e.paint.restype = None
    performance.bind(e)
    e.reset_grid.argtypes = [C.c_int]
    e.reset_grid.restype = None
    e.query.argtypes = [C.c_int] * 3
    e.query.restype = C.c_int
    e.generate(p["world"]["seed"])
    materials.bind(e, p)
    e.reset_grid(
        {"valley": 0, "flat": 1, "void": 2, "cavern": 3}[p["world"].get("dimension", "valley")]
    )
    base, events = timeline(p)
    apply(e, base)
    e.queue = events
    e.cursor = 0
    e.restore = {
        pos: e.query(*pos) for _, changes in events for *xyz, k in changes for pos in [tuple(xyz)]
    }
    return e


def apply(e, entries):
    if not len(entries):
        return
    data = np.ascontiguousarray(entries, dtype=np.int32)
    check(data.shape == (len(entries), 4), "Expected Nx4 voxel array")
    e.patch(data.ctypes.data, len(data))


def timeline(p):
    from itertools import product

    world = p["world"]
    check(
        world.get("dimension", "valley") in ("valley", "flat", "void", "cavern"),
        "Unknown dimension",
    )
    base = []
    events = []
    names = p.get("_names") or palette(p)

    def expand(xyz, end, mat):
        check(mat in names, "Unknown material " + str(mat))
        check(len(xyz) == len(end) == 3, "Expected three coordinates")
        for pt in (xyz, end):
            check(
                all(type(k) == int for k in pt)
                and -112 <= pt[0] < 112
                and -16 <= pt[1] < 56
                and -112 <= pt[2] < 112,
                "Edit outside world",
            )
        mid = names.index(mat)
        return [
            [*pos, mid]
            for pos in product(*(range(min(a, b), max(a, b) + 1) for a, b in zip(xyz, end)))
        ]

    for x, y, z, mat in world.get("edits", []):
        base += expand([x, y, z], [x, y, z], mat)
    for entry in world.get("operations", []):
        kind = entry["op"]
        xyz = entry["at"]
        frame = entry.get("frame")
        check(kind in ("place", "break", "fill", "clear"), "Unknown operation " + kind)
        changes = expand(
            xyz,
            entry["to"] if kind in ("fill", "clear") else xyz,
            "air" if kind in ("clear", "break") else entry["block"],
        )
        if frame is None:
            base.extend(changes)
        else:
            check(
                isinstance(frame, (int, float)) and 0 <= frame < p["shots"][-1]["range"][1],
                "Invalid edit time",
            )
            events.append((frame, changes))
    return base, sorted(events, key=lambda v: v[0])


def seek_world(e, f):
    # Rebuild only the cells touched by animation when seeking backwards.
    if e.cursor and e.queue[e.cursor - 1][0] > f:
        apply(e, [(*pos, k) for pos, k in e.restore.items()])
        e.cursor = 0
    while e.cursor < len(e.queue) and e.queue[e.cursor][0] <= f:
        apply(e, e.queue[e.cursor][1])
        e.cursor += 1


def evaluate(p, pixels, e, frame):
    r = p["render"]
    W, H, N = r["width"], r["height"], r["samples"]
    output_fps = r.get("fps", p["fps"])
    ratio = p["fps"] / output_fps
    center = (frame + 0.5) * ratio
    shot = next((s for s in p["shots"] if s["range"][0] <= center < s["range"][1]), p["shots"][-1])
    l = p["light"]
    out = np.zeros((H, W, 3), np.float32)
    depth = np.empty((H, W), np.float32) if p.get("bursts") or shot.get("defocus") else None
    for i in range(N):
        t0, t1 = shot["range"]
        f = max(t0, min(t1 - 1e-6, center + ((i + 0.5) / N - 0.5) * r["shutter"] / 360 * ratio))
        t = smooth((f - t0) / (t1 - t0))
        seek_world(e, f)
        cam = [a + (b - a) * t for a, b in zip(shot["from"], shot["to"])]
        u = (i + 0.5) / N
        v = ((i * max(1, N - 1)) % N + 0.5) / N
        if N == 3:
            v = [0.5, 0.833333, 0.166667][i]
        sun = np.array(l["sun"]) + l.get("softness", 0) * np.array([u - 0.5, 0, v - 0.5])
        data = np.array(
            [*cam, *sun, l["exposure"], l["warmth"], l["intensity"], l["fog"], f / p["fps"], u, v],
            np.float32,
        )
        props = performance.animate(p, pixels, f, e, track, rotation)
        rig = np.asarray(
            [v for j, a in enumerate(p["actors"]) for v in pose(a, j, f)] + props, np.float32
        )
        check(
            rig.shape[1] == 30
            and len(data) == 17
            and np.isfinite(rig).all()
            and np.isfinite(data).all(),
            "Invalid geometry or camera",
        )
        buffer = np.zeros_like(out) if p.get("bursts") and N > 1 else out
        e.paint(
            rig.ctypes.data,
            len(rig),
            pixels.ctypes.data,
            data.ctypes.data,
            W,
            H,
            r["spatial"],
            buffer.ctypes.data,
            depth.ctypes.data if depth is not None else None,
        )
        if p.get("bursts"):
            performance.effects(p, f, cam, buffer, depth)
            if buffer is not out:
                out += buffer
    out *= 1 / N
    np.sqrt(out, out=out)
    if shot.get("defocus"):
        focus = shot.get("focus", np.linalg.norm(np.subtract(cam[:3], cam[3:6])))
        amount = np.clip((np.abs(1 - focus / np.maximum(depth, 0.01)) - 0.12) * 1.6, 0, 1)[
            :, :, None
        ]
        width = shot["defocus"] * H / 720
        blurred = Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).filter(
            ImageFilter.GaussianBlur(width)
        )
        out += amount * (np.asarray(blurred) - out)
    if l.get("bloom", 0):
        glow = Image.fromarray(np.clip((out - 191) * 2, 0, 255).astype(np.uint8))
        glow = (
            glow.resize((W // 4, H // 4))
            .filter(ImageFilter.GaussianBlur(max(1, W / 290)))
            .resize((W, H))
        )
        out += l["bloom"] * np.asarray(glow, dtype=np.float32)
    # Small drifting shafts of pollen. Particles stay fixed in world space.
    fx = p.get("pollen")
    if fx:
        rng = np.random.default_rng(p["world"]["seed"])
        points = rng.uniform([-6, 1, -5], [6, 5, 3], (fx["count"], 3))
        t = center / p["fps"]
        points[:, 0] += 0.22 * t
        points[:, 1] += 0.13 * np.sin(t * 1.3 + points[:, 2])
        camvec = np.asarray(cam)
        forward = camvec[3:6] - camvec[:3]
        forward /= np.linalg.norm(forward)
        right = np.cross(forward, [0, 1, 0])
        right /= np.linalg.norm(right)
        up = np.cross(right, forward)
        rel = points - camvec[:3]
        focal = H / (2 * math.tan(math.radians(cam[-1]) * 0.5))
        for j, (u, v, z) in enumerate(rel @ np.array([right, up, forward]).T):
            if not 1.2 < z < 10:
                continue
            x, y = int(W / 2 + focal * u / z), int(H / 2 - focal * v / z)
            if not 9 < x < W - 9 or not 9 < y < H - 9 or abs(x - W * 0.5) < 0.11 * W:
                continue
            a = (0.5 + 0.5 * sin(t * 2 + j)) ** 2 * fx["glow"] * min(1, z - 1.2, 10 - z)
            if a <= 0:
                continue
            k = max(1, min(3, int(focal * 0.007 / z)))
            out[y - k : y + k, x - k : x + k] += np.array([142, 110, 51], np.float32) * a
            out[y - 4 : y + 4, x - 4 : x + 4] += np.array([34, 25, 14], np.float32) * a
    return Image.fromarray(np.clip(out + 0.5, 0, 255).astype("uint8"))


PRESETS = {
    "draft": (640, 360, 1, 0, 1),
    "hd": (1280, 720, 2, 160, 1),
    "fullhd": (1920, 1080, 3, 180, 1),
    "4k": (3840, 2160, 3, 180, 1),
}
KEYS = ("width", "height", "samples", "shutter", "spatial")


def setup(args):
    p, pixels, duration = readscene(args.scene, args.skin)
    r = p["render"]
    if args.preset:
        r.update(zip(KEYS, PRESETS[args.preset]))
    if args.res:
        w, h = args.res.lower().split("x")
        r.update(width=int(w), height=int(h))
    for k in KEYS:
        if getattr(args, k) != None:
            r[k] = getattr(args, k)
    r["fps"] = args.fps or p["fps"]
    n = max(1, math.floor(duration * r["fps"] / p["fps"] + 0.5))
    check(
        all(type(r[k]) is int and 64 <= r[k] <= 8192 and r[k] % 2 == 0 for k in ["width", "height"])
        and 0 <= r["shutter"] <= 360
        and 1 <= r["samples"] <= 32
        and r["spatial"] in [1, 2, 4],
        "Use even dimensions 64–8192 and valid shutter/sample count",
    )
    names = p["_names"]
    cinema.get_settings(args, p)
    tiles = {}
    missing = []
    if not args.pack and p.get("pack"):
        args.pack = args.scene.parent / p["pack"]
        args.strict = True
    if args.pack:
        tiles, missing = materials.load_pack(args.pack, names, args.strict)
        emit(
            pack=str(args.pack),
            textures=len(tiles),
            missing=missing,
            metadata=materials.details(args.pack),
        )
        if args.audit:
            with args.audit.open("w") as audit:
                json.dump(
                    dict(
                        pack=str(args.pack),
                        metadata=materials.details(args.pack),
                        missing=missing,
                        tiles={
                            key: dict(sha256=digest, width=im.shape[1], height=im.shape[0])
                            for key, (im, digest) in tiles.items()
                        },
                    ),
                    audit,
                    indent=2,
                )
    elif args.strict or r["renderer"] == "cycles":
        raise ValueError("Supply --pack with --strict")
    if r["renderer"] == "cycles" and missing:
        raise ValueError("Cycles requires all referenced textures")
    for name in names[len(MATERIALS) :]:
        check(name in tiles, "Missing cube texture " + name)
    timeline(p)
    signature = hashlib.sha256(
        json.dumps(
            {k: v for k, v in p.items() if k not in ("_media", "_packpath")}, sort_keys=True
        ).encode()
        + pixels.tobytes()
    )
    for k, v in p["_media"].items():
        signature.update(k.encode())
        signature.update(
            v.tobytes() + str(v.shape).encode()
            if isinstance(v, np.ndarray)
            else json.dumps(v).encode()
        )
    for key, (_, digest) in tiles.items():
        signature.update((key + digest).encode())
    p["_tiles"] = tiles
    for file in [
        "danger.py",
        "world.cpp",
        "materials.py",
        "performance.py",
        "cinema.py",
        "cycles_worker.py",
        "cycles_filter.py",
    ]:
        if (ROOT / file).exists():
            signature.update((ROOT / file).read_bytes())
    dst = args.out / signature.hexdigest()[:16]
    return p, pixels, n, dst


def encoder(r, dst, stream, n):
    input_options = (
        ["-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{r['width']}x{r['height']}"]
        if stream
        else []
    )
    return [
        "ffmpeg",
        "-loglevel",
        "error",
        "-y",
        *input_options,
        "-framerate",
        str(r["fps"]),
        "-i",
        "pipe:0" if stream else str(dst / "%05d.png"),
        "-frames:v",
        str(n),
        "-c:v",
        "libx264",
        "-threads",
        "3",
        "-preset",
        "veryfast",
        "-crf",
        "15",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
    ]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("command", choices=["check", "frame", "render", "encode", "preview"])
    ap.add_argument("--scene", type=Path, default=ROOT / "scene.json")
    ap.add_argument("--skin", type=Path)
    ap.add_argument("--out", type=Path, default=Path("output"))
    ap.add_argument("--frame", type=int, default=0)
    ap.add_argument("--preset", choices=PRESETS)
    ap.add_argument("--res", help="WIDTHxHEIGHT e.g. 3840x2160")
    ap.add_argument("--fps", type=int, choices=[24, 30, 60, 120])
    ap.add_argument("--renderer", choices=["native", "cycles"])
    ap.add_argument("--cycles-samples", type=int)
    ap.add_argument("--pack", type=Path, help="User-provided ZIP or folder of block textures")
    ap.add_argument("--audit", type=Path, help="Write a report of PNG hashes for the selected pack")
    ap.add_argument("--strict", action="store_true", help="Reject missing texture slots")
    ap.add_argument(
        "--stream", action="store_true", help="Pipe RGB frames into FFmpeg and skip PNG writing"
    )
    ap.add_argument("--threads", type=int, default=min(8, len(os.sched_getaffinity(0))))
    for k in [*KEYS, "start", "end"]:
        ap.add_argument("--" + k, type=int)
    args = ap.parse_args()
    if args.command == "preview":
        args.preset = args.preset or "draft"
        args.stream = True
    check(1 <= args.threads <= 128, "Invalid thread count")
    os.environ["OMP_NUM_THREADS"] = str(args.threads)
    p, pixels, n, dst = setup(args)
    r = p["render"]
    emit(
        project=dst.name,
        frames=n,
        seconds=n / r["fps"],
        settings=r,
        actors=[a["name"] for a in p["actors"]],
        folder=str(dst),
    )
    if args.command == "check":
        return
    dst.mkdir(exist_ok=True, parents=True)
    lo = 0 if args.start == None else args.start
    hi = n if args.end == None else args.end
    if args.command == "frame":
        lo = args.frame
        hi = lo + 1
        args.stream = False
    check(0 <= lo < hi <= n, "Frame range outside project")
    partial = lo != 0 or hi != n
    movie = dst / (f"film-{lo}-{hi}.mp4" if partial else "film.mp4")
    tmp = movie.with_suffix(f".{os.getpid()}.part.mp4")
    start = time.monotonic()
    if args.stream and movie.is_file():
        emit(movie=str(movie), cached=True)
        return
    if args.command != "encode":
        e = engine(p)
        proc = None
        worker = None
        if args.stream:
            proc = subprocess.Popen(
                encoder(r, dst, True, hi - lo) + [str(tmp)], stdin=subprocess.PIPE
            )
        try:
            for f in range(lo, hi):
                file = dst / f"{f:05}.png"
                if not proc and file.exists():
                    continue
                if r["renderer"] == "cycles":
                    if worker is None:
                        worker = cinema.Worker(p, pixels, e, args.threads)
                    im = worker.render(sys.modules[__name__], f)
                else:
                    im = evaluate(p, pixels, e, f)
                if proc:
                    proc.stdin.write(im.tobytes())
                else:
                    temp = file.with_suffix(f".{os.getpid()}.tmp")
                    im.save(temp, format="PNG", compress_level=1)
                    temp.replace(file)
                if f == lo or (f + 1) % r["fps"] == 0 or f == hi - 1:
                    emit(
                        frame=f,
                        seconds=round(time.monotonic() - start, 3),
                        file=str(file) if not proc else None,
                    )
        finally:
            if worker:
                worker.close()
            if proc:
                try:
                    proc.stdin.close()
                finally:
                    proc.wait()
        if proc:
            check(proc.returncode == 0, "FFmpeg stream encoding failed")
        elif args.command == "frame" or partial:
            return
    else:
        check(not partial and not args.stream, "encode takes a full PNG sequence")
    if not args.stream:
        check(all((dst / f"{i:05}.png").is_file() for i in range(n)), "Missing frames")
        subprocess.run(encoder(r, dst, False, n) + [str(tmp)], check=True)
    tmp.replace(movie)
    emit(movie=str(movie), frames=hi - lo, wall_seconds=round(time.monotonic() - start, 3))


if __name__ == "__main__":
    try:
        main()
    except (
        RuntimeError,
        ValueError,
        KeyError,
        OSError,
        StopIteration,
        TypeError,
        IndexError,
        subprocess.CalledProcessError,
    ) as ex:
        emit(error=str(ex))
        sys.exit(1)
