"""Tests for the optional Cycles bridge. The native exporter runs without Blender."""

import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import numpy as np
import cinema
import danger as da


class Cinema(unittest.TestCase):
    def test_pack_and_renderer(self):
        for backend in [None, "native"]:
            cfg = SimpleNamespace(
                renderer=backend,
                pack=None,
                preset="draft",
                command="frame",
                cycles_samples=None,
            )
            scene = {"render": {}}
            with patch("cinema.shutil.which", return_value="blender"):
                cinema.get_settings(cfg, scene)
            self.assertEqual(cfg.pack, da.ROOT / "packs/Fidelity-104.zip")
            self.assertTrue(cfg.strict)
            self.assertEqual(scene["render"]["renderer"], backend or "cycles")
            if not backend:
                self.assertEqual(scene["render"]["cycles"]["samples"], 4)

    def test_override(self):
        cfg = SimpleNamespace(renderer="native", pack=Path("custom.zip"), strict=True)
        cinema.get_settings(cfg, {"render": {}})
        self.assertEqual(cfg.pack, Path("custom.zip"))

    def test_emit_and_seek(self):
        p, _, _ = da.readscene(da.ROOT / "scene.json")
        e = da.engine(p)

        def at(frame):
            da.seek_world(e, frame)
            rows = cinema.terrain(e, p, np.array([1, 2, 1]), 6)
            return rows[(rows[:, :3] == [1, 1, 1]).all(axis=1)]

        self.assertEqual(at(80).shape[0], 0)
        row = at(100)
        self.assertEqual(row[0][3], p["_names"].index("packed_ice_bricks"))
        self.assertTrue(row[0][4] & 8)
        self.assertEqual(at(112).shape[0], 0)
        self.assertTrue(np.array_equal(at(100), row))


if __name__ == "__main__":
    unittest.main()
