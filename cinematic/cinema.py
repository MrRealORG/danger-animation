"""Bridge from Danger Animation's evaluated scenes to a background Cycles process."""

import ctypes as C
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import numpy as np
from PIL import Image
import materials, performance

ROOT = Path(__file__).resolve().parent


def get_settings(args, scene):
    config = json.loads((ROOT / "studio.json").read_text())
    backend = args.renderer or config["renderer"]
    if backend not in ("native", "cycles"):
        raise ValueError("Invalid renderer")
    if not args.pack and config.get("pack"):
        args.pack = ROOT / config["pack"]
        args.strict = True
    scene["render"]["renderer"] = backend
    if backend == "cycles":
        if not shutil.which("blender") and args.command != "encode":
            raise ValueError("Install Blender 4.3 or pass --renderer native")
        cfg = config["cycles"]
        if args.cycles_samples is not None:
            cfg["samples"] = args.cycles_samples
        elif args.command == "preview" or args.preset == "draft":
            cfg["samples"] = min(cfg["samples"], 4)
        if not 1 <= cfg["samples"] <= 4096 or not 3 <= cfg["radius"] <= 112 or cfg["fstop"] <= 0:
            raise ValueError("Invalid Cycles settings")
        scene["render"]["cycles"] = cfg


def terrain(e, p, anchor, radius):
    grid = np.empty((224, 224, 72), np.uint16)
    e.copy_cells.argtypes = [C.c_void_p]
    e.copy_cells.restype = None
    e.copy_cells(grid.ctypes.data)
    x, z = np.floor(anchor[[0, 2]]).astype(int) + 112
    x0, x1 = max(x - radius, 0), min(x + radius + 1, 224)
    z0, z1 = max(z - radius, 0), min(z + radius + 1, 224)
    if x1 <= x0 or z1 <= z0:
        raise ValueError("Camera target outside terrain")
    a = grid[x0:x1, z0:z1, :].transpose(0, 2, 1)
    pad = np.pad(a, 1)
    masks = np.zeros(a.shape, dtype=np.uint8)
    porous = np.array([0, 5, 6, 11, 12, 13, 14, 16])
    for i in range(6):
        idx = [slice(1, -1)] * 3
        idx[i // 2] = slice(2, None) if i % 2 else slice(None, -2)
        adj = pad[tuple(idx)]
        open_face = np.isin(adj, porous) & ~((a == 6) & (adj == 6))
        masks |= open_face.astype(np.uint8) << i
    coords = np.argwhere((a != 0) & (masks != 0))
    idx = tuple(coords.T)
    return np.column_stack([coords + [x0 - 112, -16, z0 - 112], a[idx], masks[idx]]).astype(
        np.int32
    )


class Worker:
    def __init__(self, scene, skins, e, threads):
        self.temp = tempfile.TemporaryDirectory(prefix="danger-cycles-")
        self.folder = Path(self.temp.name)
        self.scene = scene
        self.e = e
        self.skins = skins
        self.cache = None
        self.tiles = {}
        self.files = {}
        self.has_oidn = importlib.util.find_spec("oidn") is not None and sys.platform == "linux"
        from collections import deque

        self.log = deque(maxlen=30)
        self.proc = subprocess.Popen(
            [
                "blender",
                "-b",
                "-t",
                str(threads),
                "--factory-startup",
                "--python-exit-code",
                "1",
                "--python",
                str(ROOT / "cycles_worker.py"),
                "--",
                str(self.folder),
            ],
            cwd=self.folder,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )

    def close(self):
        try:
            self.proc.stdin.close()
            self.proc.wait(timeout=15)
        except (subprocess.TimeoutExpired, BrokenPipeError):
            self.proc.kill()
            self.proc.wait()
        finally:
            self.temp.cleanup()

    def put(self, key, img):
        # Asset identifiers never become filesystem paths.
        if key not in self.files:
            self.files[key] = "image-%04d.png" % len(self.files)
        Image.fromarray(img).save(self.folder / self.files[key], compress_level=1)

    def packet(self, api, t, cam, shot):
        p = self.scene
        e = self.e
        r = p["render"]
        api.seek_world(e, t)
        center = np.asarray(cam[3:6])
        key = (e.cursor, *np.floor(center[[0, 2]]))
        if self.cache != key:
            np.save(self.folder / "blocks.npy", terrain(e, p, center, r["cycles"]["radius"]))
            self.cache = key
        for name, (img, _) in p["_tiles"].items():
            side = img.shape[1]
            frame = int(t * 10 / p["fps"]) % (img.shape[0] // side)
            if self.tiles.get(name) != frame:
                self.put(name, img[side * frame : side * (frame + 1)])
                self.tiles[name] = frame
        actors = []
        for i, a in enumerate(p["actors"]):
            if "skin#" + str(i) not in self.files:
                self.put("skin#" + str(i), self.skins[i])
            self.put(
                "face#" + str(i), performance.face(a, self.skins[i], t, p["_media"], api.track)
            )
            actors.extend(api.pose(a, i, t))
        props = performance.animate(p, self.skins, t, e, api.track, api.rotation)
        cuboids = []
        for i, (part, (img, uv)) in enumerate(
            zip(props, [(im, uv) for im, uv in e.buffers if uv is not None], strict=True)
        ):
            name = "prop#" + str(i)
            if name not in self.files:
                self.put(name, img)
            cuboids.append([part, name, uv.tolist()])
        return (
            dict(
                cam=cam,
                actors=actors,
                cubes=cuboids,
                images=self.files,
                settings=r,
                blocks=p["_names"],
                faces={name: materials.faces(name) for name in p["_names"]},
                lamps=e.lampdata.tolist(),
                focus=shot.get("focus"),
                time=t / p["fps"],
                python=sys.executable,
                oidn=self.has_oidn,
            ),
            actors + props,
        )

    def submit(self, packet):
        self.proc.stdin.write(json.dumps(packet, default=float, allow_nan=False) + "\n")
        self.proc.stdin.flush()
        for line in self.proc.stdout:
            if line.strip() == "DANGER_FRAME_OK":
                return
            self.log.append(line)
        raise RuntimeError("Cycles stopped: " + "".join(self.log)[-1400:])

    def render(self, api, frame):
        p = self.scene
        r = p["render"]
        fps = p["fps"]
        ratio = fps / r["fps"]
        center = (frame + 0.5) * ratio
        shot = next(
            (s for s in p["shots"] if s["range"][0] <= center < s["range"][1]), p["shots"][-1]
        )
        lo, hi = shot["range"]
        N = r["samples"] if r["shutter"] else 1
        W, H = r["width"], r["height"]
        out = np.zeros((H, W, 3), np.float32)
        for i in range(N):
            t = np.clip(center + ((i + 0.5) / N - 0.5) * r["shutter"] / 360 * ratio, lo, hi - 1e-6)
            f = api.smooth((t - lo) / (hi - lo))
            cam = [a + (b - a) * f for a, b in zip(shot["from"], shot["to"])]
            packet, parts = self.packet(api, t, cam, shot)
            self.submit(packet)
            with Image.open(self.folder / "frame.png") as frame_image:
                rgb = np.asarray(frame_image.convert("RGB"), dtype=np.float32) ** 2
            if any(q["frame"] <= t for q in p.get("bursts", [])):
                # Preserve authored flipbook timing and occlusion with a native depth pass.
                data = np.array(
                    [*cam, *p["light"]["sun"], 1, 0, 0, 0, t / fps, 0.5, 0.5], np.float32
                )
                depth = np.empty((H, W), np.float32)
                dummy = np.zeros_like(rgb)
                rig = np.array(parts, np.float32)
                self.e.paint(
                    rig.ctypes.data,
                    len(rig),
                    self.skins.ctypes.data,
                    data.ctypes.data,
                    W,
                    H,
                    1,
                    dummy.ctypes.data,
                    depth.ctypes.data,
                )
                performance.effects(p, t, cam, rgb, depth)
            out += rgb
        return Image.fromarray(np.clip(np.sqrt(out / N) + 0.5, 0, 255).astype(np.uint8))
