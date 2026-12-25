"""HDR pipeline tests: worlds, clips, particles, seeking, reels and score."""
import copy,json,unittest
from pathlib import Path
import numpy as np
import danger as da,animations,blocks,creatures,dimensions,hdr,materials,particles,reel,soundtrack
SCENES=sorted((da.ROOT/'scenes').glob('*.json'))
def small(name,**k):
    p,px,n=da.readscene(da.ROOT/'scenes'/f'{name}.json');p['render'].update(width=160,height=90,samples=1,spatial=1,**k);return p,px,n
class Worlds(unittest.TestCase):
    def test_every_dimension_has_a_clear_stage(self):
        for name,d in dimensions.REGISTRY.items():
            with self.subTest(name):
                names=list(dict.fromkeys(materials.BASE+d['blocks']));self.assertFalse([b for b in names if b!='air' and b not in blocks.SPEC])
                w=dimensions.World(7,names);d['build'](w)
                for x in (-2,0,2):
                    for z in (-2,0,2):self.assertTrue(w.get(x,0,z),'floor');self.assertFalse(any(w.get(x,y,z) for y in range(1,8)),'headroom')
    def test_worlds_follow_the_seed(self):
        d=dimensions.REGISTRY['frost'];names=list(dict.fromkeys(materials.BASE+d['blocks']));grids=[]
        for seed in (4,4,5):w=dimensions.World(seed,names);d['build'](w);grids.append(w.g)
        self.assertTrue(np.array_equal(grids[0],grids[1]));self.assertFalse(np.array_equal(grids[0],grids[2]))
    def test_bundled_pack_covers_every_material(self):
        names=[n for n in blocks.SPEC];_,missing=materials.load_pack(da.ROOT/'packs/Fidelity-104.zip',names,True);self.assertFalse(missing)
class Performance(unittest.TestCase):
    def test_clips_are_finite_and_stay_on_the_floor(self):
        a=dict(position=[[0,0,1,0]],arms='slim',hold=dict(right='katana'),cape=True)
        for name,c in animations.CLIPS.items():
            with self.subTest(name):
                for u in np.linspace(0,.99,12):
                    a['clips']=[dict(clip=name,at=0,blend=0,hold=True)];r=np.array(animations.body(a,0,u*c.frames),float);self.assertEqual(r.shape[1],36);self.assertTrue(np.isfinite(r).all())
                    feet=r[r[:,31]>0];self.assertGreater((feet[:,1]-np.abs(feet[:,6:15].reshape(-1,3,3)[:,:,1]*feet[:,3:6]).sum(1)).min(),.70)
    def test_flips_end_upright(self):
        for name in ('backflip','frontflip','sideflip','cartwheel'):self.assertTrue(np.allclose(animations.CLIPS[name].fn(1.)[1]%360,0,atol=1e-6),name)
    def test_creatures(self):
        for kind in creatures.KINDS:
            r=np.array(creatures.stage(dict(fps=24,creatures=[dict(kind=kind,path=[[0,0,5,-9],[40,8,6,-20]])]),11.),float);self.assertTrue(len(r) and np.isfinite(r).all(),kind)
    def test_unknown_names_are_reported(self):
        for bad in (lambda:particles.expand(dict(preset='nope')),lambda:animations.active(dict(clips=[dict(clip='nope')]),0),lambda:creatures.stage(dict(fps=24,creatures=[dict(kind='nope')]),0)):
            with self.assertRaises(ValueError):bad()
class Particles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.p,cls.px,_=small('storm');cls.h=da.engine(cls.p)
    def test_every_preset_emits_finite_rows(self):
        cam=np.array([4,2,9,0,2,0,50.])
        for name in particles.PRESETS:
            with self.subTest(name):
                q=dict(self.p,ambience=[],emitters=[dict(preset=name,actor='Fuxion',bone='tip') if particles.PRESETS[name].get('kind') in ('trail','bodytrail') else dict(preset=name)]);q.pop('_emit',None);q.pop('_sites',None);total=0
                for f in (range(0,120,4) if name=='distant_lightning' else (1,3,8,20,44,88,103)):r=particles.collect(q,self.h,f,cam,{},1/48);self.assertTrue(np.isfinite(r).all());total+=len(r)
                if name!='lava_pops':self.assertGreater(total,0)
    def test_seeking_is_exact(self):
        frame=lambda t:np.asarray(da.evaluate(self.p,self.px,self.h,t));a=frame(50);frame(110);frame(3);self.assertTrue(np.array_equal(a,frame(50)));self.assertFalse(np.array_equal(a,frame(52)))
    def test_particles_respect_depth(self):
        row=particles.rows(np.array([[0,2,0.]]),np.array([[0,2,0.]]),1.,np.array([[5,5,5.]]),1.,particles.sprite('pixel'));at,st=particles.atlas();cam=np.array([0,2,6,0,2,0,50,0,0,6,0,0],np.float32)
        for depth,seen in ((3.,False),(20.,True)):
            out=np.zeros((90,160,3),np.float32);z=np.full((90,160),depth,np.float32);row=np.ascontiguousarray(row,np.float32);self.h.lib.splat(row.ctypes.data,1,at.ctypes.data,st.ctypes.data,cam.ctypes.data,160,90,out.ctypes.data,z.ctypes.data,6.,0.);self.assertEqual(bool(out.any()),seen)
class Films(unittest.TestCase):
    def test_scenes_load(self):
        films=0
        for f in SCENES:
            # 0.3 films carry a `shader` block and stay on the 0.3 director.
            with self.subTest(f.stem):p,px,n=da.readscene(f);director=p.get('shader') is not None;self.assertEqual(hdr.wants(p),not director);films+=not director;da.timeline(p)
        self.assertGreaterEqual(films,12)
    def test_timed_edits_relight_and_rewind(self):
        p,px,_=small('expanse');h=da.engine(p);da.evaluate(p,px,h,40);before=h.query(-22,9,-20);da.evaluate(p,px,h,60);self.assertEqual(h.query(-22,9,-20),0);self.assertTrue(before);da.evaluate(p,px,h,40);self.assertEqual(h.query(-22,9,-20),before)
    def test_original_scenes_keep_the_original_renderer(self):
        for f in ('scene.json','Materials.json','Desk.json'):p,_,_=da.readscene(da.ROOT/f);self.assertFalse(hdr.wants(p),f)
    def test_reel_and_score(self):
        r,clips,seconds=reel.plan(da.ROOT/'reels/rift-run.json');self.assertEqual(sum(c['range'][1]-c['range'][0] for c in clips),round(seconds*24));x=soundtrack.compose([0,2],4.,[(1.,'explosion')],intro=2,outro=1);self.assertEqual(len(x),4*soundtrack.SR);self.assertLessEqual(np.abs(x).max(),.9);self.assertTrue(np.isfinite(x).all())
if __name__=='__main__':unittest.main()
