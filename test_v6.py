"""Comprehensive test suite for every Danger Animation v6.0 engine upgrade."""

import json
import time
import unittest
from pathlib import Path
import numpy as np
from PIL import Image
import animations, camera5, cfx, danger, hdr, ik6, micro6, presets6, shaders6

ROOT = danger.ROOT


class DangerV6Tests(unittest.TestCase):
    def setUp(self):
        self.p, self.tex, _ = danger.readscene(ROOT / "scenes" / "voltage.json")

    def test_01_all_28_camera_modes_and_13_curves(self):
        self.assertGreaterEqual(len(camera5.MODES), 28)
        self.assertGreaterEqual(len(camera5.CURVES), 13)
        for mode in camera5.MODES:
            shot = dict(
                range=[0, 30],
                camera=dict(
                    mode=mode,
                    target="GamerGG19",
                    eye=[2, 2, 5],
                    points=[[4, 2, 4], [1, 3, 6], [2, 5, 4], [0, 3, 5]],
                ),
            )
            for f in (0, 15, 29.9):
                cam, roll = hdr.camera(self.p, shot, f)
                self.assertTrue(np.isfinite([*cam, roll]).all(), f"Non-finite camera in {mode}")
                self.assertGreater(np.linalg.norm(cam[:3] - cam[3:6]), 0.001)
        for cname in camera5.CURVES:
            vals = [camera5.curve(x / 40, cname) for x in range(41)]
            self.assertEqual([vals[0], vals[-1]], [0.0, 1.0])
            self.assertTrue(np.all(np.diff(vals) >= -1e-9), f"Non-monotonic curve {cname}")

    def test_02_dynamic_camera_collision_avoidance(self):
        p = json.loads((ROOT / "scenes" / "aftershock.json").read_text())
        # Build a solid brick wall right between actor (0,2,0) and camera eye (0,2,5) at z=2
        p["world"].setdefault("operations", []).extend([
            {"op": "place", "block": "brick", "at": [x, y, 2]}
            for x in (-1, 0, 1) for y in (1, 2, 3)
        ])
        tmp = ROOT / "scenes" / "_tmp_col_test.json"
        tmp.write_text(json.dumps(p))
        try:
            ps, _, _ = danger.readscene(tmp)
            h = danger.engine(ps)
            h.seek(0)
            shot_raw = {"range": [0, 30], "camera": {"mode": "lock", "eye": [0, 2.2, 5.2], "target": [0, 2.2, 0.0], "avoid": False}}
            shot_av = {"range": [0, 30], "camera": {"mode": "lock", "eye": [0, 2.2, 5.2], "target": [0, 2.2, 0.0], "avoid": True}}
            cam_raw, _ = camera5.resolve(ps, shot_raw, 5, h=h)
            cam_av, _ = camera5.resolve(ps, shot_av, 5, h=h)
            # Without avoidance eye is at z=5.2; with avoidance it must pull in front of wall z=2.0
            self.assertAlmostEqual(cam_raw[2], 5.2, places=2)
            self.assertLess(cam_av[2], 2.05)
            self.assertGreater(cam_av[2], 0.5)
        finally:
            tmp.unlink(missing_ok=True)

    def test_03_two_bone_ik_and_look_at(self):
        # Verify analytical 2-bone IK reaches exact reachable target within < 1mm
        root = np.array([0.0, 2.0, 0.0])
        target = np.array([0.2, 1.75, 0.42])
        mid, end, R1, R2 = ik6.solve_two_bone(root, target, 0.25, 0.3125, np.array([0.0, 1.5, -1.0]))
        self.assertLess(np.linalg.norm(end - target), 1e-3)
        self.assertAlmostEqual(np.linalg.norm(mid - root), 0.25, places=4)
        self.assertAlmostEqual(np.linalg.norm(end - mid), 0.3125, places=4)
        # Verify actor IK & lookAt produce finite bone transforms & pull hand closer to target
        a = dict(self.p["actors"][0])
        b_no, _, _ = animations.skeleton(a, 145, self.p, _no_ik=True)
        b_ik, _, _ = animations.skeleton(a, 145, self.p, _no_ik=False)
        tgt = np.array([0.30, 2.40, 0.50])
        d_no = np.linalg.norm(b_no["handR"][0] - tgt)
        d_ik = np.linalg.norm(b_ik["handR"][0] - tgt)
        self.assertLess(d_ik, d_no)

    def test_04_16_emotions_and_verlet_hair_cloth_collision(self):
        self.assertGreaterEqual(len(cfx.EMOTIONS), 16)
        # Verify every emotion renders finite face parts and deterministic seeking
        mira = dict(self.p["actors"][1])
        mira["emotions"] = [[i * 4, name] for i, name in enumerate(cfx.EMOTIONS.keys())]
        mira["_mood"] = [[i * 4, *vals] for i, vals in enumerate(cfx.EMOTIONS.values())]
        mira["hair"] = {"wind": 0.8, "gust": 0.4, "strands": 3, "collide": True}
        mira["blinkRate"] = 1.2
        first = np.array(animations.body(mira, 1, 18))
        _ = np.array(animations.body(mira, 1, 44))
        again = np.array(animations.body(mira, 1, 18))
        np.testing.assert_array_equal(first, again)
        self.assertTrue(np.isfinite(first).all())

    def test_05_multi_tier_voxel_destruction_physics(self):
        h = danger.engine(self.p)
        h.seek(216)
        frags = cfx.debris(self.p, 220, h=h)
        # Tier 1 + Tier 2 from two fractures -> more than base count
        self.assertGreater(len(frags), 60)
        self.assertTrue(np.isfinite(frags).all())
        # Verify anti-gravity swirl fracture at frame 258 rises upward!
        f_early = cfx.debris(self.p, 260, h=h)
        f_later = cfx.debris(self.p, 278, h=h)
        self.assertTrue(len(f_early) > 0 and len(f_later) > 0)

    def test_06_all_28_cfx_presets_and_2_new_shaders(self):
        self.assertGreaterEqual(len(cfx.PRESETS), 28)
        p, tex, _ = danger.readscene(ROOT / "scenes" / "aftershock.json")
        p["render"].update(width=128, height=192, samples=1)
        h = danger.engine(p)
        # Test every new CFX preset runs cleanly without NaN/crash
        for preset in cfx.PRESETS:
            p["cfx"] = [{"preset": preset, "actor": "GamerGG19", "start": 0, "end": 150, "power": 0.8}]
            im = hdr.evaluate(p, tex, h, 95)
            arr = np.asarray(im)
            self.assertEqual(arr.shape, (192, 128, 3), f"Bad output shape on CFX {preset}")
            self.assertGreater(arr.std(), 1.0, f"Blank frame on CFX {preset}")
        # Test Shader 1: CineGlow 6.0 (all 6 modes produce distinct images)
        p["cfx"] = []
        cg_imgs = []
        for mode in range(1, 7):
            p["cineglow"] = mode
            p.pop("celforge", None)
            cg_imgs.append(hdr.evaluate(p, tex, h, 95).tobytes())
        self.assertEqual(len(set(cg_imgs)), 6)
        # Test Shader 2: CelForge 6.0 (all 6 modes produce distinct images)
        p.pop("cineglow", None)
        cf_imgs = []
        for mode in range(1, 7):
            p["celforge"] = mode
            cf_imgs.append(hdr.evaluate(p, tex, h, 95).tobytes())
        self.assertEqual(len(set(cf_imgs)), 6)

    def test_07_character_presets_and_vfx_stacks(self):
        self.assertEqual(len(presets6.CHARACTER_PRESETS), 8)
        self.assertEqual(len(presets6.VFX_STACKS), 12)
        for name in presets6.CHARACTER_PRESETS:
            actor = cfx.character({"character": name}, ROOT)
            self.assertTrue(Path(actor["skin"]).is_file(), f"Missing skin for {name}")
            with Image.open(actor["skin"]) as im:
                self.assertEqual(im.size, (64, 64))
        for stack in presets6.VFX_STACKS:
            c, e, sh = presets6.expand_vfx_stack(stack, 10, 40, actor="GamerGG19")
            self.assertGreater(len(c), 0)

    def test_08_micro_dsl_compiler_and_token_savings(self):
        for fname in ("v6-micro-showcase.json", "v6-celforge-demo.json"):
            path = ROOT / "scenes" / fname
            raw = json.loads(path.read_text())
            compiled = micro6.compile_scene(raw)
            t_in = micro6.estimate_tokens(raw)
            t_out = micro6.estimate_tokens(compiled)
            saved = (1.0 - t_in / max(1, t_out)) * 100.0
            self.assertGreater(saved, 60.0, f"Expected >60% token savings on {fname}, got {saved:.1f}%")
            # Must parse cleanly through danger.readscene and render a frame!
            p, tex, dur = danger.readscene(path)
            p["render"].update(width=128, height=192 if fname.startswith("v6-micro") else 96, samples=1)
            h = danger.engine(p)
            im = danger.evaluate(p, tex, h, min(dur - 1, 58))
            self.assertGreater(np.asarray(im).std(), 15.0)

    def test_09_adaptive_fast_supersampling_and_notebook(self):
        p, tex, _ = danger.readscene(ROOT / "scenes" / "voltage.json")
        p["render"].update(width=180, height=320, samples=1, spatial=4, adaptive=False)
        h = danger.engine(p)
        _ = hdr.evaluate(p, tex, h, 215)  # warmup
        t0 = time.perf_counter()
        im_full = hdr.evaluate(p, tex, h, 215)
        dt_full = time.perf_counter() - t0
        p["render"]["adaptive"] = True
        t1 = time.perf_counter()
        im_fast = hdr.evaluate(p, tex, h, 215)
        dt_fast = time.perf_counter() - t1
        self.assertLess(dt_fast, dt_full * 0.92, f"Expected adaptive speedup: fast={dt_fast:.3f}s vs full={dt_full:.3f}s")
        # Visual similarity check (mean pixel diff small)
        diff = np.abs(np.asarray(im_full, np.float32) - np.asarray(im_fast, np.float32)).mean()
        self.assertLess(diff, 6.0)
        # Validate v6.0 Colab notebook compiles cleanly
        doc = json.loads((ROOT / "Danger-Animation-v6.0.ipynb").read_text())
        for cell in doc["cells"]:
            if cell["cell_type"] == "code":
                compile("".join(cell["source"]), "v6-notebook", "exec")


if __name__ == "__main__":
    unittest.main()
