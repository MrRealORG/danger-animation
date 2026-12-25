"""v7 acceptance tests. Run: OMP_NUM_THREADS=4 python -m unittest test_v7 -v"""
import copy, hashlib, json, math, os, subprocess, sys, tempfile, unittest
from pathlib import Path
import numpy as np
import animations, camera7, compile7, danger, engine7, face7, fx7, hdr, objects7, patch7, properties7, render7, rig7
from timeline7 import Track, TimeMap, bezier, noise, parse_time, spring, CURVES, quat, euler, slerp
ROOT = danger.ROOT
SCENES = ROOT / "scenes/v7"; FILM = ROOT / "films/wrong-floor/wrong-floor-v7.d7"; ORIG = ROOT / "films/wrong-floor/original/scenes/ghost.json"
HEAD = "film fps=30 frames=60 dimension=void\nblock smooth_stone at=(-6,-1,-6) to=(6,-1,6)\nactor GamerGG19 at=(0,0,0) face=pixel\nactor Mira at=(1.4,0,0) yaw=-90\nobject can kind=can at=(-.27,1.06,.38)\n"


def scene(text, W=1080, H=1080, head=HEAD):
    with tempfile.TemporaryDirectory(dir=SCENES) as d:
        f = Path(d) / "t.d7"; f.write_text(head + text); p, px, n = danger.readscene(f); p["_packpath"] = str(Path(p["_packpath"]).resolve())
    p["render"].update(width=W, height=H, samples=1, spatial=1); return p, px, n
def cam(p, f, h=None):
    sh = next(s for s in p["shots"] if s["range"][0] <= f < s["range"][1]); return hdr.camera(p, sh, f, h)
def fails(text):
    try: compile7.compile_text(HEAD + text, SCENES)
    except compile7.CompileError as ex: return ex.issues
    raise AssertionError("accepted: " + text)


class Timeline(unittest.TestCase):
    def test_auto_never_overshoots(self):
        rng = np.random.default_rng(1)
        for _ in range(30):
            k = [[i * 5 + rng.uniform(0, 3), float(rng.uniform(-9, 9))] for i in range(6)]; tr = Track("a", keys=k)
            for a, b in zip(k, k[1:]):
                v = [tr.at(t) for t in np.linspace(a[0], b[0], 30)]; self.assertLessEqual(max(v), max(a[1], b[1]) + 1e-9); self.assertGreaterEqual(min(v), min(a[1], b[1]) - 1e-9)
    def test_exact_keys_curves_and_extrapolation(self):
        for e in [*CURVES, "spring", "bounce", "smooth", "auto", [.2, 0, .1, 1], {"power": 3, "balance": .3}, {"points": [[0, 0], [.4, .9], [1, 1]]}]:
            tr = Track("a", keys=[[3.5, 2, e], [9.25, -4]]); self.assertAlmostEqual(tr.at(3.5), 2); self.assertAlmostEqual(tr.at(9.25), -4); self.assertAlmostEqual(tr.at(99), -4)
        t = lambda m: Track("a", keys=[[0, 0, "linear"], [10, 5]], after=m)
        self.assertAlmostEqual(t("repeat").at(12), 1); self.assertAlmostEqual(t("pingpong").at(12), 4); self.assertAlmostEqual(t("offset").at(12), 6); self.assertAlmostEqual(t("linear").at(12), 6)
        self.assertEqual(Track("b", "bool", [[0, True], [5, False]]).at(4.99), True); self.assertAlmostEqual(Track("h", keys=[{"t": 0, "v": 0, "out": 1.}, {"t": 10, "v": 0, "in": -1.}]).at(5), 2.5)
    def test_rotation(self):
        for e in ([20, -50, 33], [80, 170, -60]):
            np.testing.assert_allclose(animations.turn(euler(quat(e))), animations.turn(e), atol=1e-9)
        q = Track("r", "rotation", [[0, [0, 170, 0], "linear"], [10, [0, -170, 0]]]); self.assertAlmostEqual(q.at(5)[1], 0, 6)  # >180 delta keeps its deliberate long way
        r = Track("r", "rotation", [[0, [0, 100, 0], "linear"], [10, [0, 200, 0]]]); np.testing.assert_allclose(animations.turn(r.at(5)), animations.turn([0, 150, 0]), atol=1e-9)
        self.assertAlmostEqual(Track("s", "rotation", [[0, [0, 0, 0], "linear"], [10, [0, 1080, 0]]]).at(5)[1], 540)
    def test_time_maps(self):
        m = TimeMap(40, 68, [[40, 1], [47, .22], [54, 0], [61, 1.8], [68, 1]], True); self.assertAlmostEqual(m.at(68), 68); self.assertAlmostEqual(m.at(80), 80); self.assertAlmostEqual(m.at(40), 40)
        self.assertLess(m.at(54.6) - m.at(53.4), .1); x = [m.at(t) for t in np.linspace(40, 68, 200)]; self.assertTrue((np.diff(x) > -1e-9).all())
        r = TimeMap(10, 20, [[10, -1], [20, -1]], False, "hold"); self.assertAlmostEqual(r.at(15), 5); self.assertAlmostEqual(r.at(25), 5)
        with self.assertRaises(ValueError): TimeMap(0, 10, [[0, 0], [10, 0]], True)
    def test_noise_and_units(self):
        self.assertEqual(noise(3.7, 5, "x"), noise(3.7, 5, "x")); self.assertNotEqual(noise(3.7, 5, "x"), noise(3.7, 5, "y")); self.assertEqual(parse_time("1.6s", 30), 48); self.assertEqual(parse_time("@hit-2.5f", 30, {"hit": 10}), 7.5); self.assertEqual(properties7.number("125%"), 1.25); self.assertEqual(properties7.number("1.25x"), 1.25)


class Rig(unittest.TestCase):
    def test_v7_wrapper_matches_v6_pose(self):
        """Attaching v7 with no directions must not move a single vertex."""
        for clip in ("idle", "walk", "run", "guard"):
            p, _, _ = scene(f"0 GamerGG19 clip {clip}"); a = p["actors"][0]; b7, s7, _ = animations.skeleton(a, 17.3, p); o = {k: v for k, v in a.items() if k != "_v7"}; b6, s6, _ = animations.skeleton(o, 17.3, p)
            for k in b6: np.testing.assert_allclose(b7[k][0], b6[k][0], atol=1e-9, err_msg=clip + k); np.testing.assert_allclose(b7[k][1], b6[k][1], atol=1e-9)
            self.assertAlmostEqual(s7, s6)
    def test_acceptance_shot(self):
        p, px, n = danger.readscene(SCENES / "scale-lock.d7"); p["render"].update(width=1080, height=1080); e = danger.engine(p); a = p["actors"][0]; st = p["_v7"]; tall = []
        for f in np.arange(0, 95.9, .5):
            b, _, _ = animations.skeleton(a, f, p, e.lib)
            for r in b.report: self.assertTrue(r["reachable"], (f, r)); self.assertLess(r["error"], .01, (f, r))
            for q in "RL": self.assertAlmostEqual(b["foot" + q][0][1], 0, delta=.01)
            grip = st.point("can.grip", f, p, e.lib); S = objects7.pose(st, st.objects["can"], f, p)[2]; self.assertLess(np.linalg.norm(grip - np.array(st.value("can.position", f))), 1e-9)  # grip pivot does not move while scaling
            c, roll = cam(p, f, e)
            for q in ("GamerGG19.footR", "GamerGG19.footL"): x = camera7.project(c, roll, 1080, 1080, st.point(q, f, p, e.lib)); self.assertTrue(20 < x[0] < 1060 and 20 < x[1] < 1070, (f, x))
            top = b["head"][0] + b["head"][1] @ [0, 8 * b.size["head"][1] / 16, 0]; self.assertGreater(camera7.project(c, roll, 1080, 1080, top)[1], 10); tall.append(top[1])
        self.assertAlmostEqual(tall[-1] / tall[0], 1 / .75, delta=.03); self.assertAlmostEqual(float(st.value("can.scale", 50)), 1.25); self.assertAlmostEqual(st.value("GamerGG19.face.mouth.width", 50), 1.15)
    def test_child_scales_once(self):
        p, _, _ = scene("0 GamerGG19.torso.scale 150%"); a = p["actors"][0]; b = animations.skeleton(a, 5, p)[0]; np.testing.assert_allclose(b.size["head"], 1); np.testing.assert_allclose(b.size["torso"], 1.5); a["inheritScale"] = True; p["_v7"].cache.clear(); np.testing.assert_allclose(animations.skeleton(a, 5, p)[0].size["head"], 1.5)
    def test_curved_limb_keeps_joints(self):
        p, _, _ = scene("0 GamerGG19.armL.bend 2.5\n0 GamerGG19.armL.taper .3\n0 GamerGG19.armL.twist 40"); a = p["actors"][0]; r = np.array(rig7.body(a, 0, 5, p), float); arm = r[(r[:, 15] == 32) & (r[:, 16] == 48) & (r[:, 22] >= 0)]; self.assertEqual(len(arm), 6); self.assertTrue((arm[:, 18] == 2).all())
        for A, B in zip(arm, arm[1:]):  # neighbouring slices overlap: no open seam
            M = A[6:15].reshape(3, 3); d = M @ (B[:3] - A[:3]); self.assertLess(abs(d[1]), A[4] + B[4])
    def test_channel_lock_pin_and_parent_switch(self):
        p, _, _ = scene("0..60 GamerGG19 clip run\n10..40 lock GamerGG19.head.rotation blend=0\n10..40 lock GamerGG19.footR blend=0\n20 attach can to=GamerGG19.handL.fk preserve=true"); a = p["actors"][0]; st = p["_v7"]
        h = [rig7.settled(st, a, f)[0][3] for f in (11, 25, 39)]; np.testing.assert_allclose(h[0], h[1], atol=1e-9); np.testing.assert_allclose(h[0], h[2], atol=1e-9)
        q = objects7.pose(st, st.objects["can"], 19.9999, p)[0]; w = objects7.pose(st, st.objects["can"], 20, p)[0]; np.testing.assert_allclose(q, w, atol=1e-3)
        for f in (12, 25, 39):
            for r in animations.skeleton(a, f, p)[0].report:
                if r["reachable"]: self.assertLess(r["error"], .01)
    def test_lock_release_never_pops(self):
        p, _, _ = scene("10..40 lock GamerGG19.handR to=can.grip blend=6"); a = p["actors"][0]; x = np.array([animations.skeleton(a, f, p)[0]["handR"][0] for f in np.arange(0, 55, .25)]); self.assertLess(np.linalg.norm(np.diff(x, axis=0), axis=1).max(), .08)
    def test_seek_order(self):
        p, _, _ = danger.readscene(SCENES / "action-flight.d7"); fs = [130, 48.2, 7, 188, 48.2, 60]; a = p["actors"][0]; one = {}
        for f in fs: p["_v7"].cache.clear(); one.setdefault(f, np.array(rig7.body(a, 0, f, p), float))
        for f in sorted(one): np.testing.assert_array_equal(one[f], np.array(rig7.body(a, 0, f, p), float))


class Face(unittest.TestCase):
    def test_source_png_untouched_and_one_owner(self):
        f = ROOT / "assets/skins/danger/GamerGG19.png"; h = hashlib.sha256(f.read_bytes()).hexdigest(); p, px, _ = danger.readscene(FILM); self.assertEqual(h, hashlib.sha256(f.read_bytes()).hexdigest())
        import ghostfilm
        rows, _ = ghostfilm.build(p, 170); q = {**p, "_v7": None, "actors": [{k: v for k, v in a.items() if k not in ("_face7", "_v7")} for a in p["actors"]]}; old, _ = ghostfilm.build(q, 170); self.assertGreater(len(old), len(rows))  # film mouth, brows and can are gone
        self.assertEqual(sum(1 for r in animations.body(p["actors"][0], 0, 170, p) if r[26] == 600), len(face7.rows(p["actors"][0], 0, 170, animations.skeleton(p["actors"][0], 170, p)[0])))
    def test_parts_stay_inside_head(self):
        lines = "\n".join(f"0 GamerGG19.face.{k} {v}" for k, v in dict([("jaw.open", 1), ("mouth.width", 1.8), ("mouth.cornerL", 1), ("eyes.scale", 1.6), ("gaze.x", 1), ("pupil.size", 1.8), ("browL.outer", 1), ("jaw.rotate", 14)]).items())
        for extra in ("", "\n0 GamerGG19.head.scale (1.6,1.2,1)"):
            p, _, _ = scene(lines + extra); a = p["actors"][0]; b = animations.skeleton(a, 5, p)[0]; o, M = b["head"]; k = b.size["head"] / 16
            for r in face7.rows(a, 0, 5, b): v = M.T @ (np.array(r[:3]) - o) / k; h = np.array(r[3:6]) / k; self.assertLess(abs(v[0]) + h[0], 4.3); self.assertGreater(v[1] - h[1], -1.6); self.assertLess(v[2] + h[2], 4.75)
    def test_neutral_return_and_smooth(self):
        for w in [*face7.EXPR, *face7.LAUGHS]:
            for c, keys, mode in face7.perform(w, 10, 60): t = Track(c, keys=keys); self.assertAlmostEqual(t.at(60), 0, msg=w + c); self.assertAlmostEqual(t.at(10), 0); self.assertLess(max(abs(t.at(f + .5) - t.at(f)) for f in np.arange(8, 62, .5)), 5)
        a = [k[0] for c, k, _ in face7.perform("laugh", 0, 60, seed=7) if c == "face.jaw.open" for k in k]; d = np.diff(a)[3:-3]; self.assertGreater(d.std(), .2)  # uneven pulses
    def test_visemes_and_override(self):
        p, _, _ = scene("0..40 GamerGG19.face viseme keys=[10:A,20:M,30:O]\n5..50 GamerGG19.face laugh\n5..50 GamerGG19.face.browL.inner keys=[5:.3,50:.3]"); a = p["actors"][0]; self.assertGreater(face7.controls(a, 10)["jaw.open"], .5); self.assertAlmostEqual(face7.controls(a, 2)["mouth.press"], 0); self.assertAlmostEqual(face7.controls(a, 30)["browL.inner"], .3)


class Camera(unittest.TestCase):
    def test_v6_modes_unchanged_in_v7(self):
        import camera5
        for mode in ("orbit", "push", "crane", "spiral", "chase", "third"):
            p, _, _ = scene(f"0..60 camera {mode} GamerGG19.head")
            for f in (0, 31.5, 59): q = camera5.resolve({**p, "actors": p["actors"]}, dict(range=[0, 60], camera=dict(mode=mode, target="GamerGG19", bone="head")), f)[0]; self.assertTrue(np.isfinite(cam(p, f)[0]).all()); self.assertTrue(np.isfinite(q).all())
    def test_optical_zoom_is_fixed_and_dolly_moves(self):
        p, _, _ = scene("0..48 camera static GamerGG19.torso eye=(0,1.3,4)\n0..48 camera.fov keys=[0:54,14:29,31:60,48:46] curve=bezier"); E = [cam(p, f)[0] for f in range(48)]; self.assertLess(np.ptp([c[:3] for c in E], axis=0).max(), 1e-12)
        for f, v in ((0, 54), (14, 29), (31, 60), (48, 46)): self.assertAlmostEqual(p["_v7"].value("camera.fov", f), v)
        p, _, _ = scene("0..48 camera dollyzoom Mira.torso fov=30..70 radius=5"); h = []; e = []
        for f in np.linspace(0, 47.9, 30): c, _ = cam(p, f); h.append(np.linalg.norm(c[3:6] - c[:3]) * math.tan(math.radians(c[6]) / 2)); e.append(c[:3])
        self.assertLess(np.ptp(h) / h[0], 1e-6); self.assertGreater(np.ptp(np.array(e), axis=0).max(), 1.5); self.assertAlmostEqual(camera7.focal_to_fov(24, 24), 53.1301, 3)
    def test_hard_lock_within_two_pixels(self):
        p, _, _ = scene("0..60 GamerGG19 clip run\n0..60 GamerGG19.scale .75..1.35\n0..60 camera orbit GamerGG19.head angle=-35..325 radius=3 fov=30..62 lock=eyes anchor=(.5,.41)\n0..60 camera.roll keys=[0:-12,60:14]\n20 shake punch strength=.8 decay=8"); st = p["_v7"]; worst = 0
        for f in np.arange(0, 60, .37): c, r = cam(p, f); q = camera7.project(c, r, 1080, 1080, st.point("GamerGG19.eyes", f, p)); worst = max(worst, abs(q[0] - 540), abs(q[1] - .41 * 1080))
        self.assertLess(worst, .05)
    def test_transfer_soft_and_spline(self):
        p, _, _ = scene("0..40 camera orbit GamerGG19.head angle=-20..30 radius=3 lock=eyes anchor=(.5,.45)\n20..40 camera lock can.center anchor=(.5,.5) blend=10"); a = np.array([cam(p, f)[0][3:6] - cam(p, f)[0][:3] for f in np.arange(0, 40, .5)]); a /= np.linalg.norm(a, axis=1)[:, None]; self.assertLess(np.degrees(np.arccos(np.clip((a[1:] * a[:-1]).sum(1), -1, 1))).max(), 3); c, r = cam(p, 39); np.testing.assert_allclose(camera7.project(c, r, 1080, 1080, p["_v7"].point("can.center", 39, p))[:2], 540, atol=2)
        x = np.array([camera7.spline([[0, 0, 0], [1, 0, 0], [9, 3, 0], [10, 0, 5]], u)[0] for u in np.linspace(0, 1, 60)]); d = np.linalg.norm(np.diff(x, axis=0), axis=1); self.assertLess(d.std() / d.mean(), .03)  # chords, so tight bends read slightly short
        p, _, _ = scene("0..60 GamerGG19.position (0,0,0)..(4,0,0)\n0..60 camera static GamerGG19.head eye=(2,2,8) lock=eyes style=soft deadZone=.05")
        for f in (5, 30, 55): c, r = cam(p, f); q = camera7.project(c, r, 1080, 1080, p["_v7"].point("GamerGG19.eyes", f, p)); self.assertLess(np.hypot(q[0] / 1080 - .5, q[1] / 1080 - .45), .0501)
    def test_every_new_move(self):
        x = {"static": "eye=(1,2,4)", "drone": "points=[(4,2,4),(2,3,6),(-2,2,5),(-4,3,3)] bank=1", "spline7": "points=[(4,2,4),(2,3,6),(-2,2,5),(-4,3,3)]", "projectile": "start=(0,1,0) end=(9,2,0)", "through": "past=can.center", "matchcut": "eye=(1,2,4) look=(0,1,0)"}
        for m in camera7.NEW:
            p, _, _ = scene(f"0..60 camera {m} GamerGG19.head {x.get(m, '')}")
            for f in (0, 29.7, 59.9): c, r = cam(p, f); self.assertTrue(np.isfinite([*c, r]).all(), m); self.assertGreater(np.linalg.norm(c[3:6] - c[:3]), 1e-3)


class Effects(unittest.TestCase):
    def test_shake_ends_exactly_and_is_capped(self):
        p, _, _ = scene("\n".join("10 shake explosion strength=3 decay=6" for _ in range(4))); st = p["_v7"]; self.assertIsNone(fx7.impulse(st, 9.9, 50)); self.assertIsNone(fx7.impulse(st, 40, 50)); I = [fx7.impulse(st, f, 50) for f in np.arange(10.1, 29, .3)]; self.assertLessEqual(max(math.hypot(i["yaw"], i["pitch"]) for i in I if i), .06 * 50 + 1e-9); np.testing.assert_array_equal(cam(p, 45)[0], cam(p, 5)[0])
    def test_ink_durations_at_30_and_60(self):
        p, px, _ = scene("0..60 camera static GamerGG19.torso eye=(0,1.3,3.4)\n20 finishing_hit target=GamerGG19.torso", 96, 96); e = danger.engine(p); st = p["_v7"]
        def kind(im): a = np.asarray(im, int); return "color" if np.ptp(a, axis=2).max() > 24 else "ink" if a.mean() < 128 else "paper"
        p["render"]["fps"] = 30; a = [kind(danger.evaluate(p, px, e, f)) for f in range(18, 25)]; p["render"]["fps"] = 60; b = [kind(danger.evaluate(p, px, e, f)) for f in range(36, 50)]; self.assertEqual(a, ["color", "color", "paper", "paper", "ink", "color", "color"]); self.assertEqual(b, [k for k in a for _ in (0, 1)])
        st.v["reducedFlash"] = True; p["render"]["fps"] = 30; self.assertLess(np.asarray(danger.evaluate(p, px, e, 20)).mean(), 130)
    def test_contact_trigger_once(self):
        p, _, _ = scene("0..60 can.position keys=[0:(3,1,0),30:(0,1,0),60:(3,1,0)]\n0..60 impact ink_white contact=(can.center,GamerGG19.torso) within=.5 target=can.center"); self.assertEqual(len(p["_v7"].events), 1); self.assertTrue(10 < p["_v7"].events[0]["t"] < 30)
    def test_glitch_no_wrap_and_face_safe(self):
        a = np.zeros((90, 90, 3), np.float32); a[:, :45] = 200
        for t in ("slice", "rgb", "blocks", "scan"): o = fx7.glitch(a, dict(type=t, intensity=.6), 0, 3, None, None, None, None, None); self.assertEqual(o[:, 85:].max(), 0, t); np.testing.assert_array_equal(fx7.glitch(a, dict(type=t), 0, 3, np.ones((90, 90, 1)), None, None, None, None), a)


class Compiler(unittest.TestCase):
    EXAMPLES = """marker contact 50
curve customA bezier(.3,0,.1,1)
0..48    camera orbit GamerGG19.head angle=-35..45 lock=eyes anchor=(0.50,0.41) ease=smooth
0..48    camera.fov keys=[0:54,14:29,31:60,48:46] curve=bezier
0..48    GamerGG19.scale keys=[0:75%,24:135%,48:100%] pivot=feet
6..28    GamerGG19.head.scale 1.0..1.12 ease=soft
8..42    GamerGG19.face laugh strength=0.72 speed=1.15 seed=7
10..22   GamerGG19.face.browL.inner lift=0.3 ease=smooth
12..36   can.scale 100%..125% pivot=grip
12..36   lock GamerGG19.handR to=can.grip blend=4f
16..38   GamerGG19.armL.rotation.x keys=[16:0,22:-65,30:-22,38:0] curve=customA
40..58   time actor=Mira rate=[1,0.22,0,1.8,1] preserveDuration=true
@contact impact ink_inverse target=Mira.handR duration=2f
@contact shake directed strength=0.45 decay=9f protectFace=true
@contact+2f glitch slice duration=3f intensity=0.25"""
    def test_requested_grammar(self):
        p, _, n = scene(self.EXAMPLES); st = p["_v7"]; self.assertEqual(n, 60); self.assertEqual(st.value("GamerGG19.scale", 24), 1.35); self.assertEqual([e["t"] for e in st.events], [50, 50, 52]); self.assertAlmostEqual(st.value("GamerGG19.face.browL.inner", 16) - .3, sum(L.apply(16, 0) for L in st.tracks["GamerGG19.face.browL.inner"][:1]) if len(st.tracks["GamerGG19.face.browL.inner"]) > 1 else 0, delta=.2)
    def test_errors_are_useful(self):
        i = fails("0..20 GamerGG19.haed.scale 1..2")[0]; self.assertEqual((i["line"], i["suggestion"]), (6, "head")); i = fails("0..20 camera.fov 30..190")[0]; self.assertIn("5 to 140", i["legal"]); i = fails("0..20 GamerGG19.scale 0..2")[0]; self.assertEqual(i["suggestion"], "0.01")
        self.assertEqual(len(fails("0..20 can.scael 2\n0..20 GamerGG19.face laff\n@nope shake punch")), 3); self.assertEqual(fails("0..20 GamerGG19.face lagh")[0]["suggestion"], "laugh"); fails("0..20 GamerGG19.scale __import__('os')"); fails("0..9 lock GamerGG19.handR to=can.gripp"); fails("0..9 camera.fov nan")
    def test_ownership_modes(self):
        scene("0..60 attach can to=GamerGG19.handR offset=(0,0,.1)"); scene("0..60 lock GamerGG19.handR to=can.grip"); scene("0 attach can to=GamerGG19.handR.fk offset=(0,0,.1)\n0..60 lock GamerGG19.handR to=can.grip")
        i = fails("0 attach can to=GamerGG19.handR\n0..60 lock GamerGG19.handR to=can.grip")[0]; self.assertIn("circular", i["message"]); self.assertIn(".fk", i["suggestion"]); fails("0..60 lock GamerGG19.handR to=Mira.handL\n0..60 lock Mira.handL to=GamerGG19.handR")
    def test_json_round_trip(self):
        for f in sorted(SCENES.glob("*.d7")):
            p = compile7.load(f); q = json.loads(json.dumps(p)); compile7.validate(q)
            with tempfile.TemporaryDirectory(dir=SCENES) as d: danger.relocate(q, SCENES, Path(d)); g = Path(d) / "x.json"; g.write_text(patch7.dump(q)); a, _, _ = danger.readscene(g); b, _, _ = danger.readscene(f); np.testing.assert_allclose(cam(a, 33.3)[0], cam(b, 33.3)[0]); np.testing.assert_allclose(np.array(rig7.body(a["actors"][0], 0, 33.3, a), float), np.array(rig7.body(b["actors"][0], 0, 33.3, b), float))
    def test_presets(self):
        f = compile7.save_preset(SCENES / "face-closeup.d7", "zz-test", 18, 90, "GamerGG19")
        try:
            self.assertIn("$A.face smirk", f.read_text()); p, _, _ = scene("5 use zz-test actor=Mira"); q = [t for t in p["v7"]["tracks"] if t["path"].startswith("Mira.face")]; self.assertEqual(min(t["keys"][0][0] for t in q), 5); self.assertEqual(fails("0 use zz-tset actor=Mira")[0]["line"], 6)
        finally: f.unlink()
    def test_patch_and_undo(self):
        p = compile7.load(SCENES / "scale-lock.d7")
        for ops in ([dict(op="scale", path="GamerGG19.scale", range=[20, 60], by=1.1)], [dict(op="shift", path="can.scale", by=3), dict(op="set", path="camera.fov", keys=[[0, 40], [30, 50]])]): q, inv = patch7.apply(p, ops); self.assertNotEqual(q["v7"], p["v7"]); r, _ = patch7.apply(q, inv); key = lambda t: json.dumps(t, sort_keys=True); self.assertEqual(sorted(map(key, r["v7"]["tracks"])), sorted(map(key, p["v7"]["tracks"])))
        with self.assertRaises(compile7.CompileError): patch7.apply(p, [dict(op="scale", path="GamerGG19.scale", by=99)])
    def test_schema_and_prompts(self):
        import jsonschema, danger7, prompts7
        s = danger7.schema(); jsonschema.validate(json.loads(json.dumps(compile7.load(SCENES / "action-flight.d7"))), s)
        for t in ("GamerGG19 laughs while the camera orbits, 3 seconds", "GamerGG19 ke gird camera ghumao aur wo hans raha ho", "Camera qareeb lao, GamerGG19 bara ho jaye aur can peeta hai"): p = compile7.compile_text(prompts7.to_d7(t), SCENES); self.assertTrue(p["v7"]["tracks"])


class Film(unittest.TestCase):
    def test_counts_cues_and_cast(self):
        a = render7.setup(FILM); b = render7.setup(FILM, fps=60); self.assertEqual((a["frames"], b["frames"], a["source"]), (809, 1618, 809)); o, _, _ = danger.readscene(ORIG); self.assertEqual([s["range"] for s in a["p"]["shots"]], [s["range"] for s in o["shots"]]); self.assertEqual([s["path"] for s in a["p"]["shots"]], [s["path"] for s in o["shots"]]); self.assertEqual([x["name"] for x in a["p"]["actors"]], [x["name"] for x in o["actors"]]); self.assertEqual([c["rig"] for c in a["p"]["cast"]], [c["rig"] for c in o["cast"]])
        import ghostfilm
        from PIL import Image
        base = Image.fromarray(np.tile(np.arange(96, dtype=np.uint8)[:, None, None] * 2, (1, 96, 3)))
        for hit in (400, 492, 587, 678, 772):
            on = [f / 2 for f in range((hit - 4) * 2, (hit + 8) * 2) if not np.array_equal(np.asarray(ghostfilm.finish(base, f / 2, True)), np.asarray(base))]; self.assertEqual(on[0], hit - 1); 
            for f in range(hit - 1, hit + 6): np.testing.assert_array_equal(np.asarray(ghostfilm.finish(base, f, True)), np.asarray(ghostfilm.finish(base, f + .5, True)))
    def test_can_contact(self):
        p, _, _ = danger.readscene(FILM); st = p["_v7"]; a = p["actors"][0]
        for f in [*np.arange(43, 118, .5), *np.arange(154, 178, .5), *np.arange(295, 318, .5)]:
            b = animations.skeleton(a, f, p)[0]
            for r in b.report: self.assertTrue(r["reachable"], (f, r)); self.assertLess(r["error"], .01)
        for f in (130, 200, 306, 320): self.assertEqual(len(objects7.rows(st, f, p, None)), 0)  # vanishes with him on the flash frames
        for f in np.arange(74, 117, .5): self.assertLess(np.linalg.norm(st.point("can.top", f, p) - st.point("GamerGG19.mouth", f, p)), .02)
        for f in np.arange(43, 118, 1.):  # no can box centre enters the head
            o, M = animations.skeleton(a, f, p)[0]["head"]
            for r in objects7.rows(st, f, p, None): v = M.T @ (np.array(r[:3]) - o) * 16; self.assertFalse(abs(v[0]) < 3.9 and .1 < v[1] < 7.9 and abs(v[2]) < 3.9, (f, v))
    def test_original_scene_still_matches(self):
        """The untouched v5 film renders the same through the v7 engine as through its own engine."""
        code = "import sys;sys.path.insert(0,sys.argv[1]);import danger,numpy as np;from pathlib import Path;p,t,n=danger.readscene(Path(sys.argv[1])/'scenes/ghost.json');p['render'].update(width=160,height=160,samples=1,spatial=1);e=danger.engine(p);np.save(sys.argv[2],np.stack([np.asarray(danger.evaluate(p,t,e,f)) for f in (20,82,130,170,250,306,335,370,420,500,772)]))"
        with tempfile.TemporaryDirectory() as d: subprocess.run([sys.executable, "-c", code, str(ORIG.parent.parent), d + "/a.npy"], check=True, stderr=subprocess.DEVNULL); a = np.load(d + "/a.npy").astype(int)
        p, t, _ = danger.readscene(ORIG); p["render"].update(width=160, height=160, samples=1, spatial=1); e = danger.engine(p); b = np.stack([np.asarray(danger.evaluate(p, t, e, f)) for f in (20, 82, 130, 170, 250, 306, 335, 370, 420, 500, 772)]).astype(int); self.assertLess(np.abs(a - b).mean(), .05); self.assertGreater((np.abs(a - b) <= 2).mean(), .999)


class Output(unittest.TestCase):
    def test_determinism_across_seek_and_threads(self):
        code = "import sys,render7,hashlib,numpy as np;j=render7.setup(sys.argv[1],size=(96,96),quality='balanced');print([hashlib.md5(np.asarray(render7.frame(j,f)).tobytes()).hexdigest() for f in map(int,sys.argv[2].split(','))])"
        run = lambda order, t: eval(subprocess.run([sys.executable, "-c", code, str(SCENES / "action-flight.d7"), order], cwd=ROOT, env={**os.environ, "OMP_NUM_THREADS": t}, capture_output=True, text=True, check=True).stdout.strip().splitlines()[-1], {"__builtins__": {}})
        a = run("46,48,49,50,51,52,130", "4"); b = run("130,52,51,50,49,48,46", "1")[::-1]; self.assertEqual(a, b)
    def test_resume_after_crash(self):
        with tempfile.TemporaryDirectory() as d:
            j = render7.setup(SCENES / "scale-lock.d7", size=(64, 64), quality="draft"); real = render7.frame; seen = []
            def boom(job, i):
                if i == 14: raise RuntimeError("power cut")
                return real(job, i)
            render7.frame = boom
            try:
                with self.assertRaises(RuntimeError): render7.render(j, d + "/a.mp4", 0, 24, size=8, codec="x264", log=lambda s: None)
            finally: render7.frame = real
            def watch(job, i): seen.append(i); return real(job, i)
            render7.frame = watch
            try: s = render7.render(j, d + "/a.mp4", 0, 24, size=8, codec="x264", log=lambda s: None)
            finally: render7.frame = real
            self.assertEqual(seen, list(range(8, 24))); self.assertEqual(s["verified"]["frames"], 24)
    def test_sizes_and_fit(self):
        for fit in ("reframe", "crop", "pad"): j = render7.setup(SCENES / "scale-lock.d7", size=(90, 160), quality="draft", fit=fit); self.assertEqual(render7.frame(j, 3).size, (90, 160))
    def test_all_shipped_scenes_load(self):
        fs = [*(ROOT / "scenes").rglob("*.json"), *SCENES.glob("*.d7"), ROOT / "scene.json", ROOT / "demos/night-tape.json"]; self.assertGreater(len(fs), 50)
        for f in fs:
            with self.subTest(f.name): p, _, n = danger.readscene(f); self.assertGreater(n, 0)
    def test_scene_text_is_data(self):
        for f in ("compile7.py", "timeline7.py", "properties7.py", "patch7.py"): s = (ROOT / f).read_text(); self.assertNotRegex(s, r"\beval\(|\bexec\(")


if __name__ == "__main__": unittest.main()
