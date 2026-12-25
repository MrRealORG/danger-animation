"""Scene integration tests for the v5 timeline and render paths."""

import json, subprocess, tempfile, unittest
from pathlib import Path
import numpy as np
from PIL import Image
import animations, audio_export, camera5, cfx, danger, hdr, night_tape

ROOT = danger.ROOT
FILE = ROOT / "scenes" / "aftershock.json"


class Cinema(unittest.TestCase):
    def setUp(self):
        self.p, self.tex, _ = danger.readscene(FILE)

    def test_every_rig_is_finite(self):
        for mode in camera5.MODES:
            shot = dict(
                range=[0, 25],
                camera=dict(
                    mode=mode,
                    target="Mira",
                    eye=[2, 2, 5],
                    points=[[4, 2, 4], [1, 3, 6], [2, 5, 4], [0, 3, 5]],
                ),
            )
            for f in (0, 13, 24.9):
                cam, roll = hdr.camera(self.p, shot, f)
                self.assertTrue(np.isfinite([*cam, roll]).all(), mode)
                self.assertGreater(np.linalg.norm(cam[:3] - cam[3:6]), 0.001)

    def test_curves(self):
        for name in camera5.CURVES:
            out = [camera5.curve(x / 50, name) for x in range(51)]
            self.assertTrue(np.all(np.diff(out) >= 0))
            self.assertEqual([out[0], out[-1]], [0, 1])
        with self.assertRaises(ValueError):
            camera5.curve(0.3, [-1, 0, 1, 1])

    def test_override_cast(self):
        f = ROOT / "scenes" / "expressions.json"
        a, _, _ = danger.readscene(f)
        b, _, _ = danger.readscene(f, ROOT / "assets/skins/danger/GamerGG19.png")
        self.assertNotEqual(a["_media"]["cast.digest"], b["_media"]["cast.digest"])
        self.assertTrue(np.array_equal(b["_cast"][0][1][0][1], self.tex[0]))

    def test_characters(self):
        for name in ["Mira", "GamerGG19"]:
            actor = cfx.character({"character": name}, ROOT)
            self.assertTrue(Path(actor["skin"]).exists())
            self.assertEqual(actor["name"], name)

    def test_seek_accessories_and_breaks(self):
        a = self.p["actors"][1]
        pose = lambda f: np.array(animations.body(a, 1, f))
        first = pose(22)
        pose(55)
        np.testing.assert_array_equal(pose(22), first)
        self.assertEqual(len(cfx.debris(self.p, 88)), 0)
        self.assertEqual(len(cfx.debris(self.p, 99)), 48)
        self.assertTrue(np.isfinite(cfx.debris(self.p, 99)).all())
        self.assertEqual(len(cfx.debris(self.p, 149)), 0)
        self.assertEqual(len(danger.timeline(self.p)[1]), 2)

    def test_subject_and_shot(self):
        p = self.p
        p["render"].update(width=128, height=196, samples=1)
        h = danger.engine(p)
        render = lambda f: np.array(danger.evaluate(p, self.tex, h, f))
        before = render(87)
        self.assertGreater(before.std(), 65)
        render(95)
        self.assertEqual(h.query(-2, 1, 1), 0)
        render(10)
        self.assertNotEqual(h.query(-2, 1, 1), 0)
        self.assertEqual(camera5.hidden(p["shots"][0]), "GamerGG19")

    def test_analog(self):
        im = Image.new("RGB", (50, 32), "#d39e88")
        modes = [night_tape.analog(im, i, 1).tobytes() for i in range(1, 7)]
        self.assertEqual(len(set(modes)), 6)
        self.assertEqual(modes[0], night_tape.analog(im, 1, 1).tobytes())

    def test_notebook(self):
        doc = json.loads((ROOT / "Danger-Animation-v5.0.ipynb").read_text())
        for cell in doc["cells"]:
            if cell["cell_type"] == "code":
                compile("".join(cell["source"]), "notebook", "exec")

    def test_manual_audio(self):
        ff = danger.ffmpeg()
        with tempfile.TemporaryDirectory() as folder:
            track = ROOT / "films/Aftershock/Aftershock-FX.opus"
            v = Path(folder) / "v.mp4"
            out = v.with_name("out.mp4")
            subprocess.run(
                [
                    ff,
                    "-v",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    "color=s=64x64:r=30:d=0.4",
                    "-c:v",
                    "libx264",
                    str(v),
                ],
                check=True,
            )
            for start, offset, sound in [
                (0, 0.1, True),
                (22, -0.03, True),
                (40, 0, False),
            ]:
                audio_export.mix(ff, v, track, out, start, 0.4, offset)
                raw = subprocess.check_output(
                    [
                        ff,
                        "-v",
                        "error",
                        "-i",
                        str(out),
                        "-map",
                        "0:a",
                        "-ac",
                        "1",
                        "-ar",
                        "48000",
                        "-f",
                        "f32le",
                        "-",
                    ]
                )
                samples = np.frombuffer(raw, dtype=np.float32)
                self.assertLess(abs(len(samples) - 19200), 1025)
                self.assertEqual(bool(abs(samples).max() > 0.0001), sound)
                if offset > 0:
                    self.assertLess(abs(samples[:3900]).max(), 0.00001)


if __name__ == "__main__":
    unittest.main()
