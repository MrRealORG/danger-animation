import unittest
from unittest.mock import patch
from pathlib import Path
import numpy as np
import studio10 as s
import animations, rig7, render7, objects7, compile7
from test_v7 import scene
ROOT=Path(__file__).resolve().parent

class Blood10(unittest.TestCase):
    def test_corner_normals(self):
        # First two faces share a shallow seam; last is perpendicular.
        a=np.array([[0,0,0,1,0,0,0,1,0],[0,0,0,1,0,0,0,1,.4],[0,0,0,0,1,0,0,0,1],[0]*9],np.float32)
        n=s.normals(a)
        with patch.object(s,'native',False):
            np.testing.assert_allclose(n,s.normals(a),atol=1e-6)
        np.testing.assert_allclose(n[0,:3],n[1,:3],atol=1e-6)
        np.testing.assert_allclose(n[2,:3],[1,0,0],atol=1e-6)
        self.assertTrue(np.isfinite(n).all())
        self.assertAlmostEqual(s.normals(a,10)[0,1],0.)

    def test_film(self):
        ramp=np.linspace(0,20,12000,dtype=np.float32).reshape(100,40,3)
        hdr=s.film(ramp)
        self.assertTrue((np.diff(hdr.ravel())>0).all())
        with patch.object(s,'native',False):
            np.testing.assert_allclose(hdr,s.film(ramp),atol=1e-5)
        np.testing.assert_array_equal(s.film(ramp,0),ramp)

    def test_spring(self):
        seq=np.ones((150,12));seq[0]=0
        result=s.spring(seq,1/240)
        np.testing.assert_allclose(result,1,atol=.0002)
        with patch.object(s,'native',False):
            np.testing.assert_allclose(result,s.spring(seq,1/240),atol=1e-10)

    def test_bounce(self):
        for t in (0,.2,.8,1.6,5.,340):
            a=[0,1,0,1,1,0]
            v=s.ballistic(a,t)
            with patch.object(s,'native',False):
                np.testing.assert_allclose(v,s.ballistic(a,t),atol=1e-10)
            self.assertGreaterEqual(v[1],0)
        self.assertAlmostEqual(s.ballistic(a,.2)[1],1.2-9.81*.02)

    def test_scaled_floor(self):
        p=render7.setup(ROOT/'scenes/v10/bounce.d7')['p']
        st=p['_v7'];obj=st.objects["drink"]
        for f in (86,7,29,64,12,86):
            v,R,S=objects7.pose(st,obj,f,p)
            self.assertGreaterEqual(v[1],.185-1e-7)
        self.assertAlmostEqual(v[1],.185,places=3)

    def test_replay_and_grip(self):
        p=render7.setup(ROOT/'scenes/v10/grip.d7')['p']
        a=p['actors'][0];st=p['_v7']
        poses=[]
        for f in (32.3,65,0,32.3):
            st.cache.clear()
            rows=np.array(rig7.body(a,0,f,p),float)
            self.assertTrue(np.isfinite(rows).all())
            self.assertGreaterEqual((rows[:,22]==-1).sum(),28)
            poses.append(rows)
        np.testing.assert_array_equal(poses[0],poses[-1])
        self.assertGreater(np.linalg.norm(rig7.pose(st,a,26)[0]-rig7.settled(st,a,26)[0]),.01)
        np.testing.assert_array_equal(rig7.pose(st,a,0)[0],rig7.settled(st,a,0)[0])

    def test_lock_overrides_inertia(self):
        p,_,_=scene("0..60 GamerGG19.head.rotation.y keys=[0:0,24:32,48:-10]\n0 GamerGG19.head.inertia .84\n12..40 lock GamerGG19.head.rotation blend=0")
        st=p['_v7'];a=p['actors'][0]
        np.testing.assert_allclose(rig7.settled(st,a,16)[0][3],rig7.settled(st,a,35)[0][3],atol=1e-8)

    def test_rotated_wrist(self):
        p,_,_=scene("0 GamerGG19.handR.rotation.z 47\n0 GamerGG19.handR.scale 1.8\n0 GamerGG19.armR.bend 1.3")
        a=p['actors'][0]; b=rig7.skeleton(a,2,p)[0]
        rows=np.array(rig7.body(a,0,2,p),float)
        end=rows[(rows[:,15]==40)&(rows[:,16]==16)&(rows[:,24]==10)][0]
        np.testing.assert_allclose(end[:3],b['handR'][0],atol=1e-9)
        np.testing.assert_allclose(end[6:15],b['handR'][1].T.ravel(),atol=1e-9)

    def test_controls_validation(self):
        with self.assertRaises(compile7.CompileError):
            scene('0 GamerGG19.handR.index 2')
        with self.assertRaises(compile7.CompileError):
            scene('object bad kind=cube pivot=center velocity=(1,1,1) bounce=1.1')

    def test_wrist_lock(self):
        p,_,_=scene("0..60 GamerGG19.handR.rotation.x keys=[0:0,60:60]\n10..40 lock GamerGG19.handR.rotation.x blend=0")
        a=p["actors"][0]
        def angle(t):
            b=rig7.skeleton(a,t,p)[0]
            return b["foreR"][1].T@b["handR"][1]
        np.testing.assert_allclose(angle(12),angle(36),atol=1e-8)
        self.assertGreater(np.linalg.norm(angle(36)-angle(58)),.1)
