import unittest
import numpy as np
import cast_rigs as cast
import danger

class CastTests(unittest.TestCase):
    def test_uploaded_library(self):
        index=list(cast.inventory())
        self.assertEqual(index,cast.load(cast.ROOT/'catalog.json'))
        self.assertTrue({'Alex2','Yuzki','villager','verity_open','warden','mouth2'} <= set(cast.catalog()))
        for entry in index:
            path,image=cast.catalog()[entry['rig']]
            self.assertTrue(image.is_file())
            rig=cast.compile_rig(path)
            self.assertEqual(list(rig[1]),entry['actions'])
            for name in entry['actions'] or [None]:
                with self.subTest(rig=entry['rig'],clip=name):
                    arr=cast.pose(dict(rig=entry['rig'],actions=[[0,name]]),rig,5,24)
                    if arr is not None:
                        self.assertEqual(arr.shape[1],15)
                        self.assertTrue(np.isfinite(arr).all())

    def test_expression_sandbox(self):
        self.assertEqual(cast.scalar('math.sin(query.anim_time * 90)',1),1)
        self.assertEqual(cast.scalar('open("test").read()',0,-1),-1)

    def test_mouth_follows_head(self):
        p,_,_=danger.readscene(danger.ROOT/'scenes/cast-show.json')
        actor=p['cast'][0]
        rig,_,children=p['_cast'][0]
        mouth=actor['attachments'][0]
        def points(x):
            sockets={}
            cast.pose(dict(actor,position=[[0,x,1,0]]),rig,8,24,sockets=sockets)
            return cast.pose(mouth,children[0][0],8,24,sockets['head'])[:,:9].reshape(-1,3)
        self.assertTrue(np.allclose(points(1)-points(0),[1,0,0],atol=1e-6))

    def test_villains_seek(self):
        p,px,_=danger.readscene(danger.ROOT/'scenes/villains.json')
        p['render'].update(width=160,height=90)
        engine=danger.engine(p)
        def render(f):return np.asarray(danger.evaluate(p,px,engine,f))
        first=render(1)
        self.assertFalse(np.array_equal(first,render(17)))
        self.assertTrue(np.array_equal(first,render(1)))
