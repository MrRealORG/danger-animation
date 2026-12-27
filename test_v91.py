import json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from PIL import Image
import clock8, motion82, cfx, render7

ROOT=Path(__file__).resolve().parent

@unittest.skipUnless(clock8.turbo,'Needs the v9.1 Blood runtime')
class Turbo(unittest.TestCase):
    def test_motion(self):
        for bpm in [120,137]:
            for rate in [24,30,60,120]:
                p=json.loads(motion82.EXAMPLE.read_text())
                p.update(bpm=bpm,fps=rate)
                p['actors']['Friend']='Fuxion'
                p['cues'] += [[0,'Friend','ready'],[1.5,'Friend','hit'],[2,'Friend','recover']]
                for reduced in [False,True]:
                    with patch.object(clock8,'turbo',False):
                        ref=motion82.compile_plan(p,reduced)
                    self.assertEqual(motion82.compile_plan(p,reduced),ref)

    def test_chain(self):
        actor=dict(_fps=60,position=[[0,0,1,0],[20,2,1,1]],bodyYaw=[[0,0],[16,80]])
        for name in ('hair','cloth'):
            args=(actor,np.eye(3),np.zeros(3),dict(wind=.4),14.2,name,6,2.,2.,[1.,.3,.1],1/16,0,.2)
            native=cfx._sim_chain(*args)
            with patch.object(clock8,'turbo',False):
                np.testing.assert_allclose(native,cfx._sim_chain(*args),atol=1.e-10)

    def test_filter(self):
        x=np.ones((7,7,3),np.float32)
        z=np.ones((7,7),np.float32)
        x[3,3]=1.05
        self.assertLess(clock8.finish(x,z,.7,0)[3,3,0],1.05)
        self.assertTrue(np.array_equal(clock8.finish(x,z,0,0),x))
        z[3,2]=.94
        self.assertLess(clock8.finish(x,z,0,.6)[3,3,0],x[3,3,0])
        x[3,3]=8
        self.assertGreater(clock8.finish(x,z,.7,0)[3,3,0],7.999)
        with self.assertRaises(ValueError):
            clock8.finish(x,z[:2],.5,0)

    def test_tile_subtrees(self):
        b=np.array([[0,0,-16,-8],[0,0,-7,-8],[9,0,-16,-8]],np.float32)
        j=np.array([2,0,0],np.uint32)
        roots=np.zeros(4,np.uint32)
        count=clock8.lib.danger_tiles(b.ctypes.data,b.size,j.ctypes.data,j.size,4,roots.ctypes.data,roots.size)
        self.assertEqual(count,4)
        self.assertEqual(roots.tolist(),[1,2,2,3])

    def test_tile_image(self):
        for scene in ['v82/pulse','v7/face-closeup','v7/scale-lock']:
            job=render7.setup(ROOT/f'scenes/{scene}.d7',size=(162,100),quality='studio',look='studio')
            actual=render7.frame(job,10)
            with patch.object(clock8,'turbo',False):
                ref=render7.frame(job,10)
            np.testing.assert_array_equal(actual,ref)

class Cache(unittest.TestCase):
    def test_cache(self):
        with tempfile.TemporaryDirectory() as folder:
            scene=Path(folder)/'a.d7'
            scene.write_bytes((ROOT/'scenes/v82/pulse.d7').read_bytes())
            with patch('render7.open_engine',lambda j:j),patch('danger.evaluate',return_value=Image.new('RGB',(160,90),'blue')) as draw:
                job=render7.setup(scene,size=(160,90),frame_cache=1)
                job['device']='test'
                render7.frame(job,1)
                render7.frame(job,1)
                self.assertEqual(draw.call_count,1)
                render7.frame_path(job,1).write_bytes(b'damaged')
                render7.frame(job,1)
                self.assertEqual(draw.call_count,2)
                render7.frame(job,2)
                self.assertEqual(draw.call_count,3)
                scene.write_text(scene.read_text().replace('Pulse','New'))
                fresh=render7.setup(scene,size=(160,90),frame_cache=1)
                fresh['device']='test'
                self.assertNotEqual(render7.frame_path(job,1),render7.frame_path(fresh,1))
