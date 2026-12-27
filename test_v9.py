import ctypes as C
import json
from pathlib import Path
import unittest
from unittest.mock import patch
import numpy as np
import clock8, motion82, render7

class Cinema(unittest.TestCase):
    def test_tracks(self):
        p=json.loads(motion82.EXAMPLE.read_text())
        for fps in (24,30,60,120):
            for tempo in (120,137):
                shot=dict(p,fps=fps,bpm=tempo)
                got=motion82.compile_plan(shot)
                with patch.object(clock8,'tables',return_value=None):
                    self.assertEqual(got,motion82.compile_plan(shot))

    @unittest.skipUnless(clock8.cinema,'Blood v9 unavailable')
    def test_budget(self):
        col=np.ones((5,5,3),np.float32)
        depth=np.ones((5,5),np.float32)
        mask=np.zeros_like(depth,dtype=np.uint8)
        def run():
            return clock8.lib.danger_budget(col.ctypes.data,col.size,depth.ctypes.data,
                                            depth.size,5,mask.ctypes.data,mask.size)
        self.assertEqual(run(),25)
        self.assertEqual(mask[2,2],0)
        col[1,2,0]=1.2
        run()
        self.assertEqual(mask[2,2],1)
        depth[2,3]=3
        run()
        self.assertEqual(mask[2,2],2)
        self.assertEqual(mask[0,0],2)
        self.assertEqual(clock8.lib.danger_curves(60,(C.c_float*2)(),2),0)

    def test_grade(self):
        a=np.linspace(0,12,180,dtype=np.float32).reshape(10,6,3)
        b=a.copy()
        clock8.studio(a)
        with patch.object(clock8,'cinema',False):
            clock8.studio(b)
        np.testing.assert_allclose(a,b,rtol=2e-6,atol=1e-6)
        self.assertTrue(np.isfinite(a).all())
        with self.assertRaises(ValueError):
            clock8.studio(a[:,::2])

    def test_cache(self):
        scene=Path(__file__).parent/'scenes/v82/pulse.d7'
        ids=set()
        for quality,look in [('swift','studio'),('studio','studio'),('studio',None),('master','studio')]:
            job=render7.setup(scene,size=(320,180),quality=quality,look=look)
            self.assertEqual(job['core'],(320,180))
            ids.add(render7.fingerprint(job))
        self.assertEqual(len(ids),4)
