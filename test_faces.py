import unittest
import numpy as np
from PIL import Image
import face_decals as faces,night_tape as tape,cast_rigs as cast

class Decals(unittest.TestCase):
    def test_windows(self):
        self.assertEqual(list(faces.TOP),list(range(2,111,2)))
        def read(path):
            with Image.open(path) as im:return np.asarray(im.convert('RGBA'))
        for n in [*faces.TOP,'Mogu2']:
            _,frames,_=faces.prepare({'faces':[[0,n]]},read)
            rig,img=frames[0][1]
            arr=cast.pose({},rig,0,24)
            uv=arr[:,9:].reshape(-1,2)
            self.assertTrue(np.all((uv>=0)&(uv<=1)))
            if n!='Mogu2':self.assertGreaterEqual(float(uv[:,1].min())+1e-6,faces.TOP[n]/img.shape[0])

    def test_bad_inputs(self):
        for key in [1,3,'../file',112]:
            with self.assertRaises(ValueError):faces.prepare({'faces':[[0,key]]},None)
        for setting in [7,{'pitch':0},{'noise':-1},{'bad':1}]:
            with self.assertRaises(ValueError):tape.options(setting)

    def test_off(self):
        image=Image.new('RGB',(32,16))
        self.assertIs(tape.apply(image,0,0),image)

    @unittest.skipUnless(tape.PACK.exists(),'local NightTape ZIP required')
    def test_modes(self):
        image=Image.new('RGB',(71,42),'gray')
        outputs=[tape.apply(image,i,1).tobytes() for i in range(1,7)]
        self.assertEqual(len(set(outputs)),6)
        self.assertEqual(tape.apply(image,2,1).tobytes(),outputs[1])
