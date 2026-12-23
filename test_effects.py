"""Tests for the 0.3 systems: sparse grid, rigs, clips, particles, shaders and films."""
import copy,json,re,unittest
import numpy as np
import clips,danger as da,director,effects,rigs,shaders,stages
FILMS=sorted((da.ROOT/'scenes').glob('*.json'))
def small(name,**k):
    p,px,n=da.readscene(da.ROOT/'scenes'/(name+'.json'));p['render'].update(width=160,height=90,samples=1,spatial=1,shutter=0,**k);return p,px,n
def shot(p,px,e,f):return np.asarray(da.evaluate(p,px,e,f)).astype(int)
class Effects(unittest.TestCase):
    def test_films_load_and_render(self):
        self.assertGreaterEqual(len(FILMS),7)
        for f in FILMS:
            p,px,n=small(f.stem);e=da.engine(p);im=shot(p,px,e,n//2)
            self.assertGreater(im.std(),4,f.stem)
    def test_effect_scenes(self):
        for f in sorted((da.ROOT/'scenes/effects').glob('*.json')):
            p,px,n=da.readscene(f);p['render'].update(width=96,height=96,samples=1,shutter=0);e=da.engine(p)
            for t in (2,n//2,n-2):self.assertGreater(shot(p,px,e,t).std(),3,(f.stem,t))
    def test_readme_example(self):
        text=next(t for t in re.findall(r'```json\n(.*?)```',(da.ROOT/'README.md').read_text(),re.S) if '"shader"' in t);path=da.ROOT/'scenes/_example.json'
        try:path.write_text(text);p,px,n=da.readscene(path)
        finally:path.unlink(missing_ok=True)
        p['render'].update(width=160,height=90,samples=1);self.assertGreater(shot(p,px,da.engine(p),38).std(),4)
    def test_seek_is_exact(self):
        # Frames must not depend on the order they are rendered in.
        p,px,n=small('Inferno');e=da.engine(p);a=shot(p,px,e,140);shot(p,px,e,20);shot(p,px,e,n-1)
        self.assertTrue(np.array_equal(a,shot(p,px,e,140)))
    def test_every_particle_preset(self):
        base,px,_=small('Rift')
        for name,layers in effects.PRESETS.items():
            rows=np.array(effects.rows(dict(preset=name,at=[0,2,0]),1,24,100),np.float32)
            self.assertEqual(rows.shape,(len(layers),len(effects.FIELDS)),name);self.assertTrue(np.isfinite(rows).all(),name)
        with self.assertRaises(ValueError):effects.rows(dict(preset='nope'),1,24,100)
    def test_every_clip_and_ease(self):
        for name in clips.NAMES:
            for t in np.linspace(0,clips.length(name)*1.3,9):self.assertTrue(np.isfinite(clips.sample(name,t)).all(),name)
        for name in clips.EASE:self.assertAlmostEqual(clips.ease(name,1),1,places=2,msg=name);self.assertAlmostEqual(clips.ease(name,0),0,places=2,msg=name)
    def test_feet_stay_on_the_ground(self):
        p,px,_=small('Sakura');a=copy.deepcopy(p['actors'][0]);a.update(position=[[0,0,1,0]],gear=[])
        for name in ('walk','march','strut','sneak','slash','kneel','groove'):
            a['clips']=[dict(clip=name)]
            for f in range(0,24,5):
                fr=rigs.Frame(64);rigs.actor(fr,a,0,f,24,da.track,None);low=min(r[1]-sum(abs(r[6+3*j+1])*r[3+j] for j in range(3)) for r in fr.rows if not r[20])
                self.assertLess(abs(low-1),.03,(name,f))
    def test_gear_and_creatures(self):
        p,px,_=small('Sakura');a=copy.deepcopy(p['actors'][0]);a['clips']=[dict(clip='ready')]
        for g in rigs.GEAR:
            fr=rigs.Frame(64);a['gear']=[];rigs.actor(fr,a,0,8,24,da.track,None);bare=len(fr.rows);fr=rigs.Frame(64);a['gear']=[g];rigs.actor(fr,a,0,8,24,da.track,None);self.assertGreater(len(fr.rows),bare,g)
        for c in rigs.CREATURES:
            fr=rigs.Frame(64);_,pts=rigs.creature(fr,dict(rig=c,position=[[0,0,1,0]]),10,24,da.track);self.assertTrue(np.isfinite(np.array(fr.rows)).all() and all(len(r)==rigs.ROW for r in fr.rows),c);self.assertIn('mouth',pts)
    def test_looks_and_skies(self):
        for k in shaders.LOOKS:
            for s in shaders.SKIES:
                post,env=shaders.resolve(dict(shader=dict(look=k,sky=s)),dict(range=[0,1]),0,da.track);self.assertFalse(set(post)-set(shaders.FIELDS),k);self.assertFalse({n for n,_ in shaders.SKY_FIELDS}-set(env),s)
        with self.assertRaises(ValueError):shaders.resolve(dict(shader=dict(look='nope')),dict(range=[0,1]),0,da.track)
    def test_stages_fit_the_grid(self):
        for k in stages.STAGES:
            names,cells,_=stages.build(k,416);self.assertGreater(len(cells),1000,k);self.assertTrue((cells[:,0]>=-112).all() and (cells[:,0]<112).all() and (cells[:,1]>=-16).all() and (cells[:,1]<56).all(),k)
    def test_sparse_grid_tracks_edits(self):
        # Placing a block mid-shot must show up through the brick masks, and clearing must remove it.
        p,px,_=small('Sakura');p['actors']=[];p['creatures']=[];p['particles']=[];p['lamps']=[]
        for s in p['shots']:s.pop('focus',None);s.pop('follow',None);s['aperture']=0
        e=da.engine(p);a=shot(p,px,e,100)
        da.apply(e,[[0,2,1,p['_names'].index('rock')]]);b=shot(p,px,e,100);da.apply(e,[[0,2,1,0]]);c=shot(p,px,e,100)
        self.assertFalse(np.array_equal(a,b));self.assertTrue(np.array_equal(a,c))
if __name__=='__main__':unittest.main()
