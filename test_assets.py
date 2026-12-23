import unittest,struct,json,tempfile,os,hashlib,zipfile
import numpy as np
import danger as da, materials,schematic,performance
from pathlib import Path
class ImportTests(unittest.TestCase):
    def test_litematica(self):
        # 3-bit index at offset 63 spans two longs. Second region is independently placed.
        width=23;bits=(4<<63)+(1<<66)
        reg=dict(Size=dict(x=-width,y=1,z=1),Position=dict(x=7,y=0,z=0),
           BlockStatePalette=[dict(Name='minecraft:'+k) for k in ['air','dirt','glass','sand','rock']],
           BlockStates=struct.pack('>QQ',bits&((1<<64)-1),bits>>64))
        groups=dict(one=reg,two=dict(reg,Position=dict(x=7,y=1,z=0)))
        changes,mapping=schematic.convert(dict(Regions=groups),[0,1,2],False,True)
        self.assertEqual(changes,[[6,1,2,'rock'],[7,1,2,'dirt'],[6,2,2,'rock'],[7,2,2,'dirt']])
        self.assertFalse(mapping)
    def test_tiles(self):
        pack=da.ROOT/'packs/Fidelity-104.zip'
        self.assertEqual(materials.details(pack)['min_format'],104)
        with self.assertRaises(ValueError):materials.load_pack(pack,['no_such_texture'],True)
        names=materials.BASE+['packed_ice_bricks','polished_calcite']
        tiles,missing=materials.load_pack(pack,names,True)
        self.assertFalse(missing)
        with zipfile.ZipFile(pack) as z:
            for key,(pixels,digest) in tiles.items():
                file=json.loads(z.read('danger-pack.json'))['tiles'][key]
                self.assertEqual(hashlib.sha256(z.read(file)).hexdigest(),digest)
    def test_order(self):
        scene,pix,n=da.readscene(da.ROOT/'scene.json')
        e=da.engine(scene)
        for tick,expected in [(79,0),(81,scene['_names'].index('packed_ice_bricks')),(112,0),(90,scene['_names'].index('packed_ice_bricks')),(0,0)]:
            da.seek_world(e,tick)
            self.assertEqual(e.query(1,1,1),expected)
    def test_face_regions(self):
        scene,pix,n=da.readscene(da.ROOT/'scene.json')
        actor=scene['actors'][0]
        def expression(t):return performance.face(actor,pix[0],t,scene['_media'],da.track)
        base=pix[0,8:16,8:16].repeat(16,0).repeat(16,1)
        self.assertTrue(np.array_equal(expression(45)[112:],base[112:]))
        self.assertTrue(np.array_equal(expression(77)[112:],base[112:]))
        self.assertFalse(np.array_equal(expression(63)[112:],base[112:]))
        self.assertTrue(np.array_equal(expression(68)[:80],base[:80]))
        self.assertEqual(int(expression(68)[111,32,0]),0)
    def test_particle_occlusion(self):
        scene,_,_=da.readscene(da.ROOT/'scene.json')
        out=np.zeros((180,320,3),np.float32)
        cam=[1.5,1.7,4,1.5,1.7,1.5,50]
        performance.effects(scene,85,cam,out,np.zeros((180,320)))
        self.assertFalse(out.any())
        performance.effects(scene,85,cam,out,np.full((180,320),10.))
        self.assertTrue(out.any())
