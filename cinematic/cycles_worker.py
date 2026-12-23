"""Background Blender 4.3 worker. Inputs are local files written by cinema.Worker."""

import bpy as b
import numpy as np
import sys, json, math, os, subprocess
from mathutils import Vector
from pathlib import Path
import _cycles


def render(d):
    r = d["settings"]
    cfg = r["cycles"]
    b.ops.wm.read_factory_settings(use_empty=True)
    sc = b.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = cfg["samples"]
    sc.cycles.use_denoising = bool(_cycles.with_openimagedenoise)
    sc.cycles.max_bounces = 4
    sc.cycles.diffuse_bounces = 2
    sc.cycles.glossy_bounces = 2
    sc.cycles.transparent_max_bounces = 12
    sc.cycles.sample_clamp_indirect = 4
    W = r["width"]
    sc.render.resolution_x = W
    sc.render.resolution_y = r["height"]
    sc.render.resolution_percentage = 100

    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.image_settings.compression = 35
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
    sc.view_settings.exposure = cfg["exposure"]
    sc.world = b.data.worlds.new("Summer")
    sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (*cfg["sky"], 1)
    bg.inputs[1].default_value = 0.74

    def coord(p):
        return (p[0], -p[2], p[1])

    def light(name, typ, xyz, rgb, power, r, aim=(0.9, 2.0, 0.85)):
        data = b.data.lights.new(name, typ)
        o = b.data.objects.new(name, data)
        sc.collection.objects.link(o)
        o.location = coord(xyz)
        o.rotation_euler = (Vector(coord(aim)) - o.location).to_track_quat("-Z", "Y").to_euler()
        data.energy = power
        data.color = rgb
        if typ == "SUN":
            data.angle = r
        elif typ == "AREA":
            data.shape = "DISK"
            data.size = r
        else:
            data.shadow_soft_size = r
        return o

    cam = d["cam"]
    target = np.array(cam[3:6])
    light("Late sun", "SUN", target + cfg["sun"], (1, 0.79, 0.53), cfg["sunPower"], 0.097, target)
    light("Rim", "AREA", target + [-3.5, 2.7, -1.5], (1, 0.56, 0.25), cfg["rimPower"], 2.6, target)
    light(
        "Softbox", "AREA", target + [0.6, 3.8, 4.45], (1, 0.89, 0.82), cfg["fillPower"], 4, target
    )
    for i, point in enumerate(d["lamps"]):
        power = max(point[3:6])
        if power > 0:
            light(
                "Practical " + str(i),
                "POINT",
                point[:3],
                np.array(point[3:6]) / power,
                40 * power,
                0.25,
            )
    data = b.data.cameras.new("Portrait")
    c = b.data.objects.new("Camera", data)
    sc.collection.objects.link(c)
    sc.camera = c
    c.location = coord(cam[:3])
    to = Vector(coord(cam[3:6])) - c.location
    c.rotation_euler = to.to_track_quat("-Z", "Y").to_euler()
    data.lens = 36 * min(1, r["height"] / W) / 2 / math.tan(math.radians(cam[-1] / 2))
    data.dof.use_dof = True
    data.dof.focus_distance = d["focus"] or to.length
    data.dof.aperture_fstop = cfg["fstop"]
    data.dof.aperture_blades = 7

    images = {
        key: b.data.images.load(str(Path(filename).resolve()))
        for key, filename in d["images"].items()
    }
    mats = {}

    def mat(name):
        if name in mats:
            return mats[name]
        m = b.data.materials.new(name)
        mats[name] = m
        m.use_nodes = True
        n = m.node_tree.nodes
        l = m.node_tree.links.new
        bs = n.get("Principled BSDF")
        bs.inputs["Roughness"].default_value = 0.83
        bs.inputs["Specular IOR Level"].default_value = 0.18

        def tex(k):
            a = n.new("ShaderNodeTexImage")
            a.image = images[k]
            a.interpolation = "Closest"
            return a.outputs

        def tint(col, rgb):
            a = n.new("ShaderNodeMixRGB")
            a.blend_type = "MULTIPLY"
            a.inputs[0].default_value = 1
            a.inputs[2].default_value = (*rgb, 1)
            l(col, a.inputs[1])
            return a.outputs[0]

        t = tex(name)
        col = t["Color"]
        if name in ("short_grass", "grass_block_top", "oak_leaves"):
            col = tint(col, (0.22, 0.58, 0.055) if name != "oak_leaves" else (0.22, 0.5, 0.05))
        if name == "grass_block_side" and "grass_block_side_overlay" in images:
            layer = tex("grass_block_side_overlay")
            mix = n.new("ShaderNodeMixRGB")
            l(layer["Alpha"], mix.inputs[0])
            l(col, mix.inputs[1])
            l(tint(layer["Color"], (0.22, 0.58, 0.055)), mix.inputs[2])
            col = mix.outputs[0]
        if name == "water_still":
            col = tint(col, (0.018, 0.27, 0.67))
            bs.inputs["Roughness"].default_value = 0.12
            bs.inputs["Metallic"].default_value = 0.32
        if name in ("glowstone", "diamond_ore"):
            if name == "glowstone":
                l(col, bs.inputs["Emission Color"])
                bs.inputs["Emission Strength"].default_value = 2.5
            else:
                channels = n.new("ShaderNodeSeparateColor")
                l(col, channels.inputs[0])
                diff = n.new("ShaderNodeMath")
                diff.operation = "SUBTRACT"
                l(channels.outputs[1], diff.inputs[0])
                l(channels.outputs[0], diff.inputs[1])
                gain = n.new("ShaderNodeMath")
                gain.operation = "MULTIPLY"
                gain.use_clamp = True
                l(diff.outputs[0], gain.inputs[0])
                gain.inputs[1].default_value = 3.6
                l(gain.outputs[0], bs.inputs["Metallic"])
                l(gain.outputs[0], bs.inputs["Emission Strength"])
                bs.inputs["Emission Color"].default_value = (0.001, 0.31, 0.39, 1)
                bs.inputs["Roughness"].default_value = 0.43
                col = tint(col, (0.49, 0.64, 0.71))
        l(col, bs.inputs["Base Color"])
        if name != "water_still":
            l(t["Alpha"], bs.inputs["Alpha"])
        return m

    meshes = {}

    def quad(name, verts, rect=(0, 0, 1, 1)):
        vs, uvs = meshes.setdefault(name, ([], []))
        vs.extend(verts)
        a, b1, c1, d1 = rect
        uvs.extend([(a, 1 - d1), (c1, 1 - d1), (c1, 1 - b1), (a, 1 - b1)])

    # source axes are X right, Y up, Z forward
    ax = np.array([[-1, 0, 0], [1, 0, 0], [0, -1, 0], [0, 1, 0], [0, 0, -1], [0, 0, 1]])
    right = np.array([[0, 0, 1], [0, 0, -1], [1, 0, 0], [1, 0, 0], [-1, 0, 0], [1, 0, 0]])
    up = np.cross(ax, right)
    q = np.array([[a - r - u, a + r - u, a + r + u, a - r + u] for a, r, u in zip(ax, right, up)])

    def box(pos, half, rot, names, uv=None, show=range(6)):
        v = (q * half) @ rot.T + pos
        for i in show:
            quad(names[i], v[i], uv[i] if uv else (0, 0, 1, 1))

    I = np.identity(3)

    for x, y, z, mid, mask in np.load("blocks.npy"):
        xyz = (x, y, z)
        k = d["blocks"][mid]
        show = [i for i in range(6) if mask & (1 << i)]
        pos = np.array(xyz) + 0.5
        top, side, bottom = d["faces"][k]
        if k in ("poppy", "bush", "gold", "daisy"):
            for j in [-1, 1]:
                r = np.array([0.5, 0, 0.5 * j])
                u = np.array([0, 0.5, 0])
                quad(side, [pos - r - u, pos + r - u, pos + r + u, pos - r + u])
        else:
            box(pos, 0.5, I, [side, side, bottom, top, side, side], show=show)
    for v in d["actors"]:
        x, y, w, h, f = map(int, v[15:20])

        def uv(a, b, w, h):
            return np.array([x + a, y + b, x + a + w, y + b + h]) / 64

        rects = [
            uv(0, f, f, h),
            uv(f + w, f, f, h),
            uv(f + w, f, w, -f),
            uv(f, 0, w, f),
            uv(2 * f + w, f, w, h),
            uv(f, f, w, h),
        ]
        if v[27]:
            rects = [(u1, v0, u0, v1) for u0, v0, u1, v1 in rects]
            rects[0], rects[1] = rects[1], rects[0]
        names = ["skin#" + str(int(v[28]))] * 6
        if v[21]:
            rects[5] = (0, 0, 1, 1)
            names[5] = "face#" + str(int(v[28]))
        box(np.array(v[:3]), np.array(v[3:6]), np.array(v[6:15]).reshape(3, 3).T, names, rects)

    for part, key, rects in d["cubes"]:
        visible = [i for i, (a, b0, c0, d0) in enumerate(rects) if a != c0 and b0 != d0]
        box(
            np.array(part[:3]),
            np.array(part[3:6]),
            np.array(part[6:15]).reshape(3, 3).T,
            [key] * 6,
            rects,
            visible,
        )
    for name, (verts, uvs) in meshes.items():
        me = b.data.meshes.new(name)
        obj = b.data.objects.new(name, me)
        sc.collection.objects.link(obj)
        me.from_pydata([coord(v) for v in verts], [], np.arange(len(verts)).reshape(-1, 4).tolist())
        me.materials.append(mat(name))
        me.uv_layers.new().data.foreach_set("uv", np.asarray(uvs, np.float32).flatten())
        me.update()
    sc.use_nodes = True
    nt = sc.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("CompositorNodeComposite")
    src = nt.nodes.new("CompositorNodeRLayers")
    gl = nt.nodes.new("CompositorNodeGlare")
    gl.glare_type = "FOG_GLOW"
    gl.quality = "HIGH"
    gl.threshold = 1.9
    gl.size = 7
    gl.mix = cfg["glow"] - 1
    nt.links.new(src.outputs["Image"], gl.inputs[0])
    nt.links.new(gl.outputs[0], out.inputs[0])

    sc.render.filepath = str(Path("frame.png").resolve())
    if d["oidn"] and not sc.cycles.use_denoising:
        dest = sc.render.filepath
        sc.render.image_settings.file_format = "OPEN_EXR"
        sc.render.filepath = os.path.abspath("samplebuffer.exr")
        b.ops.render.render(write_still=True)
        buf = b.data.images.load(sc.render.filepath)
        w, h = buf.size
        floats = np.zeros(w * h * 4, dtype=np.float32)
        buf.pixels.foreach_get(floats)
        lin = np.ascontiguousarray(floats.reshape(h, w, 4)[:, :, :3])
        output = np.empty_like(lin)
        np.save("samplebuffer.npy", lin)
        subprocess.run(
            [d["python"], str(Path(__file__).resolve().with_name("cycles_filter.py"))], check=True
        )
        output = np.load("filtered.npy")
        floats.reshape(h, w, 4)[:, :, :3] = 0.91 * output + 0.09 * lin
        buf.pixels.foreach_set(floats)
        sc.render.image_settings.file_format = "PNG"
        sc.render.image_settings.color_mode = "RGB"
        buf.save_render(dest, scene=sc)
    else:
        b.ops.render.render(write_still=True)


if __name__ == "__main__":
    for line in sys.stdin:
        render(json.loads(line))
        print("DANGER_FRAME_OK", flush=True)
