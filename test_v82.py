import json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import clock8, danger, motion82

class MotionTests(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads(motion82.EXAMPLE.read_text())

    def test_curves(self):
        for t in (0,.01,.05,.16,.21,.22,.3,.6,1.5):
            def sample():
                return [clock8.spring(t,3,z) for z in (.6,1,1.6)] + [
                    clock8.recoil(t,8), clock8.impulse(t,5,7,20,.65)]
            actual = sample()
            with patch.object(clock8,'native_motion',False):
                for a,b in zip(actual,sample()):
                    self.assertAlmostEqual(a,b,places=4)
        self.assertEqual(clock8.recoil(.22,10),0)
        self.assertGreater(clock8.spring(.18),1)

    def test_fractional_duet(self):
        self.plan['bpm']=137
        self.plan['actors']['Guest']='Fuxion'
        self.plan['cues'] += [[0,'Guest','wave'],[1.5,'Guest','guard']]
        data=motion82.compile_plan(self.plan)
        self.assertIn('19.708..',data)
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'test.d7'
            f.write_text(data)
            danger.readscene(f)

    def test_reduced(self):
        data=motion82.compile_plan(self.plan,True)
        self.assertIn('camera.fov keys=[0:39,90:39]',data)
        self.assertEqual(data,motion82.compile_plan(self.plan,True))
        self.assertNotEqual(data,motion82.compile_plan(self.plan))

    def test_native_easing(self):
        from timeline7 import easing
        for name in ("snap","impact"):
            self.assertEqual(easing(name,0),0)
            self.assertEqual(easing(name,1),1)
            self.assertGreater(max(easing(name,i/100) for i in range(100)),1)

    def test_limits(self):
        for k,v in [('fps',25),('bpm',float('nan')),('actors',{'A\n':'Fuxion'}),
                    ('cues',[]),('cues',[[0,'Lead','hit'],[0,'Lead','wave']])]:
            with self.assertRaises(ValueError):
                motion82.compile_plan(dict(self.plan,**{k:v}))
