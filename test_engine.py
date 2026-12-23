"""Quick deterministic render tests. Run python -m unittest -v."""
import json, unittest, tempfile, copy
from pathlib import Path
import numpy as np
import danger as da
import schematic
class Render(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p,cls.tex,cls.n=da.readscene(da.ROOT/'scene.json')
        cls.p['render'].update(width=320,height=180,samples=1)
        cls.lib=da.engine(cls.p)
    def frame(self,t,p=None,tex=None):
        return np.asarray(da.evaluate(p or self.p,self.tex if tex is None else tex,self.lib,t))
    def test_cut_and_resume(self):
        a=self.frame(54)
        self.assertFalse(np.array_equal(self.frame(53),a))
        self.assertTrue(np.array_equal(a,self.frame(54)))
    def test_second_layer(self):
        p=copy.deepcopy(self.p)
        p['actors'][0]['layer']=False
        self.assertFalse(np.array_equal(self.frame(70),self.frame(70,p)))
    def test_eye_blink(self):
        p=copy.deepcopy(self.p)
        p['actors'][0]['eyes']['blinks']=[]
        self.assertFalse(np.array_equal(self.frame(67),self.frame(67,p)))
    def test_two_characters(self):
        p=copy.deepcopy(self.p)
        actor=copy.deepcopy(p['actors'][0])
        actor.update(name='Small',scale=.6,position=[[0,1,1,1.44]])
        p['actors'].append(actor)
        self.assertFalse(np.array_equal(self.frame(118),self.frame(118,p,np.repeat(self.tex,2,axis=0))))
    def test_skin_swap(self):
        p,tex,_=da.readscene(da.ROOT/'scene.json',da.ROOT/'assets/fuxion.png')
        self.assertTrue(np.array_equal(tex,self.tex))
        self.assertEqual(p['actors'][0]['arms'],'slim')
        self.assertNotIn('eyes',p['actors'][0])
    def test_bad_timeline(self):
        with tempfile.TemporaryDirectory(dir=da.ROOT) as d:
            p=json.loads((da.ROOT/"scene.json").read_text());p['shots'][1]['range'][0]+=1
            path=Path(d)/'bad.json';path.write_text(json.dumps(p))
            with self.assertRaises(ValueError):da.readscene(path)
    def test_map(self):
        m=schematic.decode(da.ROOT/'Pine-Stop.schem')
        edits,aliases=schematic.convert(m,[-18,0,-14],False,False)
        self.assertEqual(len(edits),1757)
        self.assertTrue(aliases)
        with self.assertRaises(ValueError):schematic.convert(m,[-18,0,-14],False,True)
if __name__=='__main__':unittest.main()
