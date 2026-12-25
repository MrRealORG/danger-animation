"""Deterministic particle engine. Every particle is a pure function of (seed, index, time).

Nothing is simulated step by step, so frames can be rendered in any order, seeking
backwards is exact and motion blur streaks come from the true position a shutter ago.
Emitter kinds: `field` wraps around the camera, `stream` emits continuously, `burst`
fires once, and named effects (lightning, beam, runes, tornado...) build geometry.
"""
import math,functools
import numpy as np
from math import pi
TAU=2*pi
# ------------------------------------------------------------------ sprite atlas, 32 px cells drawn from code
NAMES=[]
_ART=dict(
 spark='...#....|...#....|..###...|#######.|..###...|...#....|...#....|........',star='...##...|...##...|########|.######.|..####..|.##..##.|##....##|........',
 snow1='...#...#|.#.#.#..|..###...|#######.|..###...|.#.#.#..|...#....|........',snow2='...##...|.#.##.#.|..####..|########|########|..####..|.#.##.#.|...##...',snow3='..#..#..|...##...|#.####.#|.######.|.######.|#.####.#|...##...|..#..#..',
 petal1='..##....|.####...|.#####..|.######.|..#####.|...####.|....##..|........',petal2='........|..####..|.######.|.######.|..####..|...##...|........|........',petal3='........|........|.#####..|#######.|.#####..|........|........|........',
 leaf1='......##|...####.|..#####.|.######.|.#####..|.####...|#.......|........',leaf2='...#....|..###...|.#####..|.#####..|..###...|...#....|...#....|........',heart='.##..##.|########|########|########|.######.|..####..|...##...|........',
 note='....###.|....#.##|....#..#|....#...|.####...|#####...|#####...|.###....',skull='.######.|########|#..##..#|#..##..#|########|.######.|.#.##.#.|.#.##.#.',drop='...#....|...#....|..###...|..###...|.#####..|.#####..|..###...|........',
 shard='....#...|...##...|...###..|..####..|..###...|.####...|..##....|..#.....',fish='........|#...###.|##.####.|########|##.####.|#...###.|........|........',butterfly='##....##|###..###|.######.|..####..|.######.|###..###|##....##|........',
 cross='##....##|.##..##.|..####..|...##...|..####..|.##..##.|##....##|........',bolt='...###..|..###...|.#####..|...###..|..###...|..##....|.##.....|.#......',feather='.....##.|....###.|...####.|..####..|.####...|.###....|##......|#.......')
@functools.lru_cache(1)
def atlas():
    y,x=np.mgrid[0:32,0:32];u=(x-15.5)/16;v=(y-15.5)/16;r=np.hypot(u,v);cells=[];stats=[]
    def add(name,a,smooth=0,rgb=None):
        a=np.clip(a,0,1);c=np.full((32,32,4),255,np.uint8)
        if rgb is not None:c[:,:,:3]=np.clip(rgb,0,1)*255
        c[:,:,3]=a*255;cells.append(c);w=max(a.sum(),1e-3);stats.append([*(np.ones(3) if rgb is None else ((rgb**2.2)*a[:,:,None]).sum((0,1))/w),a.mean(),smooth]);NAMES.append(name)
    NAMES.clear();add('line',np.exp(-(v*2.1)**2*2)*np.clip((1-abs(u))*7,0,1),1);add('glow',np.clip(1-r,0,1)**2.2,1);add('halo',np.clip(1-r,0,1)**1.1*.55,1);add('core',np.clip(1.25-r*1.6,0,1)**.8,1);add('pixel',np.ones((32,32)))
    for k,t in _ART.items():add(k,np.array([[c=='#' for c in row] for row in t.split('|')],float).repeat(4,0).repeat(4,1))
    q=np.random.default_rng(5)
    for i in range(6):
        g=np.zeros((8,8));g[1:7,1:7]=q.random((6,6));b=np.hypot(*(np.mgrid[0:8,0:8]-3.5))/4.2;add(f'smoke{i+1}',((g*.75+(1-b)*1.0)>.52+.05*i).astype(float).repeat(4,0).repeat(4,1)*(.86-.06*i))
    for i in range(3):
        h=np.zeros((8,8,3));m=np.zeros((8,8));tip=(3,4,2)[i]
        for yy in range(8):w=(yy+1)*.5*(1 if yy<6 else .8);xx=np.arange(8);k=abs(xx-3.5-(tip-3.5)*(1-yy/7))<=w*.9;m[yy,k]=1;h[yy]=np.stack([np.ones(8),np.full(8,.35+.09*yy),np.full(8,.05+.07*max(0,yy-3))],1)
        add(f'flame{i+1}',m.repeat(4,0).repeat(4,1),0,h.repeat(4,0).repeat(4,1))
    add('ring',np.clip(1-abs(r-.84)*9,0,1),1);add('bubble',np.clip(1-abs(r-.82)*11,0,1)*.8+(np.hypot(u+.35,v+.35)<.17)*.9+(r<.8)*.07,1)
    for i in range(10):
        g=np.zeros((8,8));h=q.random((6,3))<.56;g[1:7,1:4]=h;g[1:7,4:7]=h[:,::-1];g[1+i%5,1:7]=1;g[1:7,3 if i%2 else 4]=1;add(f'glyph{i+1}',g.repeat(4,0).repeat(4,1))
    add('streak',np.exp(-(v*3)**2*2)*np.clip(1-abs(u),0,1)**.7,1);return np.ascontiguousarray(np.stack(cells)),np.ascontiguousarray(np.array(stats,np.float32))
def sprite(n):
    atlas();return NAMES.index(n)
GLYPHS=[f'glyph{i}' for i in range(1,11)];SMOKE=[f'smoke{i}' for i in range(1,7)];FLAME=['flame1','flame2','flame3'];PETAL=['petal1','petal2','petal3'];SNOW=['snow1','snow2','snow3'];LEAF=['leaf1','leaf2']

# ------------------------------------------------------------------ hashing and rows
def rnd(i,k,ch,seed):
    with np.errstate(over='ignore'):
        a=np.asarray(i).astype(np.uint64)*np.uint64(0x9E3779B97F4A7C15)+np.asarray(k).astype(np.int64).astype(np.uint64)*np.uint64(0xC2B2AE3D27D4EB4F)+np.uint64((ch*0x165667B19E3779F9+seed*0x27D4EB2F165667C5)&0xffffffffffffffff)
        a^=a>>np.uint64(30);a*=np.uint64(0xBF58476D1CE4E5B9);a^=a>>np.uint64(27);a*=np.uint64(0x94D049BB133111EB);a^=a>>np.uint64(31)
    return (a>>np.uint64(11)).astype(np.float64)*2.**-53
def rows(p0,p1,size,rgb,alpha,sp,rot=0,add=1,lit=0,soft=.25,keep=0,aspect=1):
    n=len(p0);o=np.empty((n,18),np.float32);o[:,0:3]=p0;o[:,3:6]=p1;o[:,6]=size;o[:,7:10]=rgb;o[:,10]=alpha;o[:,11]=sp;o[:,12]=rot;o[:,13]=add;o[:,14]=lit;o[:,15]=soft;o[:,16]=keep;o[:,17]=aspect;return o
EMPTY=np.empty((0,18),np.float32)
def segs(pts,size,rgb,alpha,closed=False,sp='line'):
    p=np.asarray(pts,float);q=np.roll(p,-1,0) if closed else p[1:];p=p if closed else p[:-1];return rows(p,q,size,rgb,alpha,sprite(sp),keep=1)
def lerp(a,x):return a[0]+(a[1]-a[0])*x if not np.isscalar(a) else a
def ramp(colors,k):
    c=np.asarray(colors,float)
    if len(c)==1:return np.repeat(c,len(k),0)
    x=np.clip(k,0,1)*(len(c)-1);i=np.minimum(x.astype(int),len(c)-2);f=(x-i)[:,None];return c[i]*(1-f)+c[i+1]*f

# ------------------------------------------------------------------ presets
PRESETS={}
def preset(name,about,**k):PRESETS[name]=dict(about=about,**k)
base=dict(kind='burst',count=100,at=[0,1,0],shape='sphere',radius=.3,life=[.6,1.2],size=[.04,.10],grow=0,shrink=.6,speed=[1,3],up=0,gravity=0,drag=1.2,swirl=0,turb=0,freq=1.4,wind=[0,0,0],sprite='glow',colors=[[1,1,1]],power=1,alpha=1,fade=[.06,.45],add=1,lit=0,streak=1,spin=0,over=.05,twinkle=0,soft=.25,seed=1,box=[24,14,24],vel=[0,0,0],vary=[.2,.2,.2],lead=.32)
W=[1,1,1]
# ambient fields
preset('embers','Rising sparks from fires below',kind='field',count=1500,box=[34,18,34],vel=[.5,1.5,.1],vary=[1.1,1.5,1.1],turb=.5,size=[.018,.055],sprite='pixel',colors=[[1,.62,.16],[1,.25,.03]],power=7,twinkle=2.2)
preset('ash','Slow falling ash',kind='field',count=1100,box=[30,16,30],vel=[.3,-.5,.1],vary=[.4,.4,.4],turb=.5,size=[.02,.05],sprite='pixel',colors=[[.12,.10,.10],[.20,.16,.15]],add=0,lit=.6,alpha=.8,spin=1)
preset('white_ash','Pale basalt ash',kind='field',count=2600,box=[30,16,30],vel=[1.8,-.8,.5],vary=[.8,.6,.8],turb=.4,size=[.02,.05],sprite='pixel',colors=[[.5,.5,.54]],add=0,lit=.8,alpha=.8)
preset('end_motes','Violet drifting motes',kind='field',count=900,box=[30,16,30],vel=[.1,.25,0],vary=[.3,.3,.3],turb=.7,size=[.02,.06],sprite='pixel',colors=[[.62,.16,1.2],[.95,.35,1.3],[.3,.3,1.3]],power=3.2,twinkle=2)
preset('void_dust','Fine star dust',kind='field',count=1200,box=[44,24,44],vel=[-.2,.05,.1],vary=[.2,.2,.2],turb=.3,size=[.012,.03],sprite='glow',colors=[[.8,.85,1.2],[1.2,.8,.6]],power=2.2,twinkle=3)
preset('pollen','Sunlit pollen',kind='field',count=750,box=[24,11,24],vel=[.35,.05,.1],vary=[.25,.2,.25],turb=.5,size=[.014,.032],sprite='glow',colors=[[1.2,.95,.5]],power=1.8,twinkle=1.2,alpha=.75)
preset('drift_petals','Loose petals on a breeze',kind='field',count=240,box=[30,13,30],vel=[1.3,-.5,.4],vary=[.6,.35,.6],turb=.7,size=[.07,.13],sprite=PETAL,colors=[[1,.66,.76],[1,.80,.50]],add=0,lit=1,spin=2.2,streak=.4)
preset('petals','Cherry petal storm',kind='field',count=1700,box=[34,16,34],vel=[1.5,-.95,.7],vary=[.8,.5,.8],turb=.8,size=[.075,.145],sprite=PETAL,colors=[[1,.50,.68],[1,.70,.80],[.95,.36,.58]],power=1.25,add=0,lit=.85,spin=2.8,streak=.35)
preset('fireflies_day','Few warm lights at dusk',kind='field',count=110,box=[26,6,26],vel=[0,.02,0],vary=[.2,.1,.2],turb=1.3,size=[.03,.05],sprite='glow',colors=[[1.2,.75,.2]],power=5,twinkle=2.5)
preset('snow','Snowfall with real flakes up close',kind='field',count=3400,box=[34,20,34],vel=[.7,-1.7,.3],vary=[.5,.6,.5],turb=.5,size=[.028,.075],sprite=SNOW,colors=[[.82,.92,1.1]],power=1.15,add=0,lit=.72,spin=1,streak=.7)
preset('blizzard','Sideways storm snow',kind='field',count=7000,box=[34,18,34],vel=[13,-3,4],vary=[4,1.5,3],turb=.6,size=[.03,.07],sprite=SNOW,colors=[[.85,.93,1.1]],add=0,lit=.8,streak=1)
preset('frost_glitter','Ice crystals catching the light',kind='field',count=420,box=[20,9,20],vel=[.1,-.12,0],vary=[.2,.1,.2],turb=.4,size=[.03,.07],sprite='spark',colors=[[.5,1.1,1.5],[.8,1,1.4]],power=3,twinkle=5)
preset('sculk_souls','Soul wisps leaving the floor',kind='field',count=420,box=[30,13,30],vel=[0,.75,0],vary=[.3,.5,.3],turb=.6,size=[.05,.12],sprite=['flame1','flame2','drop'],colors=[[.06,1,1.05],[.16,.6,.8]],power=2.0,twinkle=1.4,alpha=.75)
preset('spores_cyan','Cold spores',kind='field',count=850,box=[26,13,26],vel=[.05,.1,0],vary=[.2,.2,.2],turb=.6,size=[.014,.035],sprite='pixel',colors=[[.1,.9,1]],power=2.8,twinkle=2)
preset('crystal_dust','Glittering mineral dust',kind='field',count=950,box=[28,15,28],vel=[0,-.12,0],vary=[.15,.15,.15],turb=.5,size=[.014,.036],sprite='pixel',colors=[[1.1,.5,1.4],[.4,.8,1.5],[1.4,.5,.9]],power=3.2,twinkle=3.5)
preset('sparkle_field','Rare large star glints',kind='field',count=130,box=[28,15,28],vel=[0,0,0],vary=[.1,.1,.1],turb=.2,size=[.10,.22],sprite='spark',colors=[[1.3,.8,1.6]],power=3,twinkle=6)
preset('fireflies','Wandering fireflies',kind='field',count=430,box=[30,9,30],vel=[0,.02,0],vary=[.25,.15,.25],turb=1.6,freq=.8,size=[.035,.06],sprite='glow',colors=[[.85,1.25,.2],[.4,1.2,.4]],power=7,twinkle=2.6)
preset('glow_spores','Upward luminous spores',kind='field',count=1100,box=[30,15,30],vel=[.05,.42,0],vary=[.2,.3,.2],turb=.8,size=[.018,.05],sprite='pixel',colors=[[.12,1.1,.9],[.7,.3,1.3],[1.2,.35,.7]],power=3.2,twinkle=1.8)
preset('dust','Wind-blown desert dust',kind='field',count=1200,box=[36,12,36],vel=[4.6,.1,1.2],vary=[2,.3,1],turb=.5,size=[.018,.045],sprite='pixel',colors=[[1,.55,.32],[.9,.42,.24]],add=0,lit=.7,alpha=.75)
preset('marine_snow','Drifting particles underwater',kind='field',count=1700,box=[26,15,26],vel=[.12,-.16,.05],vary=[.15,.12,.15],turb=.5,size=[.012,.034],sprite='glow',colors=[[.5,.95,1]],power=.9,alpha=.7)
preset('rain_field','Rain streaks',kind='field',count=5200,box=[26,18,26],vel=[-1.6,-21,.5],vary=[.8,4,.8],size=[.012,.020],sprite='line',colors=[[.55,.65,.95]],power=.75,alpha=.42,streak=1.25,soft=.1)
preset('storm_field','Driving storm rain',kind='field',count=8200,box=[26,18,26],vel=[-8,-23,2.5],vary=[1.6,4,1.4],size=[.012,.022],sprite='line',colors=[[.6,.72,.9]],power=.62,alpha=.42,streak=1.25,soft=.1)
preset('glitch_bits','Corrupted voxels blinking in and out',kind='field',count=600,box=[24,13,24],vel=[0,0,0],vary=[.4,.4,.4],size=[.04,.14],sprite='pixel',colors=[[1,.1,.5],[.1,1,1],[1,1,1]],power=3,twinkle=9)
preset('hearts_field','Floating hearts',kind='field',count=140,box=[18,9,18],vel=[0,.7,0],vary=[.2,.3,.2],turb=.5,size=[.10,.20],sprite='heart',colors=[[1,.12,.26]],power=2)
preset('notes_field','Floating music notes',kind='field',lead=.42,count=150,box=[18,9,18],vel=[0,.8,0],vary=[.3,.3,.3],turb=.7,size=[.12,.22],sprite='note',colors=[[.2,1,.5],[1,.3,.8],[.3,.7,1.2]],power=2.2)
# streams
preset('torch','Torch flame',kind='stream',count=26,radius=.05,life=[.35,.7],speed=[.1,.3],up=1.5,size=[.09,.17],sprite=FLAME,colors=[[1,.95,.6],[1,.5,.12]],power=3,shrink=1)
preset('bonfire','Large layered fire',kind='stream',count=230,shape='disc',radius=.62,life=[.5,1.2],speed=[0,.35],up=3.0,turb=.32,size=[.16,.40],sprite=FLAME,colors=[[1.1,.9,.5],[1,.42,.08],[.7,.12,.02]],power=2.7,shrink=1,light=dict(color=[1,.46,.13],power=5,radius=13,flicker=.3))
preset('soul_fire','Cyan fire',kind='stream',count=190,shape='disc',radius=.5,life=[.5,1.1],speed=[0,.3],up=2.7,turb=.3,size=[.14,.34],sprite='flame1',colors=[[.25,1.2,1.3],[.05,.5,.7]],power=2.6,shrink=1,light=dict(color=[.1,.85,1],power=4,radius=12,flicker=.2))
preset('smoke','Rising smoke column',kind='stream',count=110,shape='disc',radius=.3,life=[2.2,4.4],speed=[0,.3],up=1.5,turb=.6,wind=[.45,0,.1],drag=.4,size=[.35,.65],grow=1.8,shrink=0,sprite=SMOKE,colors=[[.16,.15,.15],[.30,.29,.30]],add=0,lit=.8,alpha=.55,spin=.4,soft=.8)
preset('steam','White steam',kind='stream',count=90,shape='disc',radius=.3,life=[1.2,2.6],speed=[.1,.4],up=2.1,turb=.5,drag=.7,size=[.25,.5],grow=1.6,shrink=0,sprite=SMOKE,colors=[[.8,.85,.9]],add=0,lit=.9,alpha=.35,soft=.8)
preset('fountain','Arcing water jet',kind='stream',count=640,radius=.08,life=[1.1,1.7],speed=[.4,1.3],up=8.6,gravity=11,drag=.12,size=[.05,.10],sprite='drop',colors=[[.55,.9,1.2],[.7,1,1.2]],power=1.3,alpha=.75)
preset('sparks','Continuous welding sparks',kind='stream',count=210,radius=.03,life=[.3,.8],speed=[2.2,6.5],up=1.6,gravity=13,drag=.8,size=[.022,.045],sprite='line',colors=[[1.2,1,.7],[1,.45,.1]],power=9,streak=1.7)
preset('drips','Falling drips',kind='stream',count=30,shape='disc',radius=1.2,life=[.7,1.1],speed=[0,0],gravity=12,drag=0,size=[.04,.07],sprite='drop',colors=[[.5,.8,1.2]],power=1.2)
preset('enchant','Glyphs spiralling inward',kind='stream',count=130,shape='sphere',radius=2.6,life=[1.1,2],speed=[-2.4,-1.4],drag=.5,swirl=1.3,size=[.12,.21],sprite=GLYPHS,colors=[[.5,.4,1.3],[.9,.7,1.3]],power=2.6,shrink=.4)
preset('aura','Power aura that hugs an actor',kind='stream',count=330,shape='tube',radius=.62,life=[.45,.95],speed=[0,.2],up=3.5,size=[.05,.12],sprite='line',colors=[[1.1,.35,.2],[1,.05,.05]],power=4.5,streak=2.4,swirl=1.1,light=dict(color=[1,.12,.08],power=3,radius=8,flicker=.25))
preset('jet','Rocket boot exhaust',kind='stream',count=170,radius=.07,life=[.15,.4],speed=[.1,.5],up=-7,size=[.09,.20],sprite=FLAME,colors=[[.7,1,1.3],[.2,.5,1.2]],power=3.5,shrink=1)
preset('flamethrower','Directed fire stream',kind='stream',count=520,shape='cone',dir=[0,0,1],over=.16,radius=.06,life=[.5,.95],speed=[8,13],drag=1.4,up=.8,turb=.35,size=[.14,.30],grow=2.4,shrink=.3,sprite=FLAME,colors=[[1.2,1,.6],[1,.45,.08],[.4,.05,.01]],power=2.6,light=dict(color=[1,.45,.1],power=6,radius=12,flicker=.2))
preset('dragon_breath','Violet breath cloud',kind='stream',count=440,shape='cone',dir=[0,-.4,1],over=.20,radius=.12,life=[.7,1.4],speed=[7,12],drag=1.3,turb=.5,size=[.16,.34],grow=2.2,shrink=.2,sprite=SMOKE,colors=[[1.3,.5,1.4],[.7,.10,1.0],[.25,.02,.5]],power=2.0,light=dict(color=[.8,.15,1.1],power=6,radius=12))
preset('gate_swirl','Particles pulled into a gate',kind='stream',count=420,shape='gate',radius=3.4,life=[.8,1.7],speed=[-2.6,-1.4],drag=.2,size=[.045,.10],sprite='pixel',colors=[[.6,.12,1.2],[1.1,.4,1.4]],power=4,streak=1.5)
preset('bubbles','Rising bubble columns',kind='stream',count=420,shape='floor',radius=15,life=[2.4,5.5],speed=[0,.05],up=1.9,turb=.32,drag=.05,size=[.05,.16],sprite='bubble',colors=[[.6,1,1.1]],power=1.25,alpha=.8,shrink=0)
preset('lava_pops','Lava spitting above the lakes',kind='stream',count=190,shape='lava',radius=44,life=[.7,1.5],speed=[.4,1.8],up=5.4,gravity=10,drag=.2,size=[.07,.17],sprite='pixel',colors=[[1.2,.7,.2],[1,.25,.03]],power=6,shrink=.8)
preset('splashes','Rain hitting the ground',kind='stream',count=560,shape='floor',radius=9,life=[.16,.34],speed=[.5,1.1],up=1.7,gravity=11,drag=0,size=[.018,.036],sprite='pixel',colors=[[.6,.75,1.2]],power=1.3,alpha=.7)
preset('sea_spray','Spray thrown up by waves',kind='stream',count=460,shape='shore',radius=13,life=[.6,1.4],speed=[.8,2.6],up=5.2,wind=[-2.6,0,.8],gravity=9,drag=.4,size=[.04,.12],sprite=['smoke1','smoke2','pixel'],colors=[[.75,.88,1]],add=0,lit=.9,alpha=.5)
preset('footsteps','Dust kicked up while running',kind='stream',count=60,shape='disc',radius=.16,life=[.35,.8],speed=[.3,.9],up=.5,drag=2.4,size=[.08,.18],grow=1.4,shrink=0,sprite=SMOKE,colors=[[.55,.48,.42]],add=0,lit=.9,alpha=.45)
# bursts
preset('explosion','Fireball, smoke, sparks and shockwave',kind='combo',parts=[dict(preset='fireball'),dict(preset='blast_smoke'),dict(preset='blast_sparks'),dict(preset='shockwave'),dict(preset='debris')],warp=.09)
preset('fireball','Expanding fire core',count=170,radius=.4,life=[.28,.8],speed=[3,8.5],drag=4.2,size=[.35,.85],grow=1.0,sprite=FLAME+['core'],colors=[[1.4,1.1,.6],[1.1,.42,.07],[.35,.05,.01]],power=2.3,light=dict(color=[1,.5,.16],power=42,radius=26,decay=5))
preset('blast_smoke','Dark rolling smoke',count=95,radius=.5,life=[1.1,2.5],speed=[1.6,5],drag=2.6,up=.8,turb=.4,size=[.5,1.0],grow=1.5,shrink=0,sprite=SMOKE,colors=[[.30,.14,.07],[.11,.10,.10],[.18,.17,.17]],add=0,lit=.6,alpha=.66,over=.12,spin=.5,soft=.8)
preset('blast_sparks','Fast streaking sparks',count=230,radius=.2,life=[.4,1.3],speed=[6,19],drag=1.6,gravity=10,size=[.025,.055],sprite='line',colors=[[1.3,1.1,.8],[1,.45,.1]],power=10,streak=1.6)
preset('debris','Blocky chunks',count=70,radius=.4,life=[.8,1.7],speed=[3,9.5],up=3.5,gravity=16,drag=.3,size=[.07,.19],sprite='pixel',colors=[[.10,.09,.09],[.2,.17,.15]],add=0,lit=1,spin=5,shrink=.3)
preset('impact','Sharp hit flash',count=70,radius=.05,life=[.12,.4],speed=[4,14],drag=4,size=[.03,.06],sprite='line',colors=[[1.5,1.3,1.0],[1,.5,.2]],power=9,streak=2.2,flashball=dict(size=1.1,color=[1.3,1.1,.8],power=6),light=dict(color=[1,.8,.5],power=12,radius=9,decay=9),warp=.035)
preset('crit','Critical-hit stars',count=34,radius=.3,life=[.35,.8],speed=[2,5.5],drag=3,gravity=2,size=[.10,.20],sprite=['spark','star'],colors=[[1.4,1.2,.5]],power=3.2,spin=2)
preset('totem','Green and gold revival burst',count=420,radius=.4,life=[.9,2.2],speed=[2.4,8.5],up=2,drag=1.7,gravity=3,size=[.07,.15],sprite=['pixel','spark'],colors=[[.35,1.3,.25],[1.3,1.1,.2]],power=2.6,spin=2,light=dict(color=[.6,1,.2],power=14,radius=14,decay=2.4))
preset('hearts','Rising hearts',count=16,radius=.6,life=[.9,1.7],speed=[.2,.8],up=1.5,drag=1,size=[.16,.30],sprite='heart',colors=[[1,.08,.20]],power=2.2)
preset('confetti','Party confetti',count=360,radius=.2,life=[1.6,3.2],speed=[3,8],up=5.5,gravity=5,drag=1.7,turb=.4,size=[.06,.12],sprite='pixel',colors=[[1,.15,.25],[1,.8,.1],[.15,.8,1],[.4,1,.3],[.8,.3,1]],pick=True,add=0,lit=.5,power=1.5,spin=6,shrink=0)
preset('teleport','Violet blink',count=300,shape='tube',radius=.55,life=[.4,1.1],speed=[.4,2.6],drag=2,swirl=2.2,size=[.05,.12],sprite=['pixel','glyph1','glyph4'],colors=[[.7,.15,1.3],[1.1,.5,1.4]],power=4.5,light=dict(color=[.7,.2,1.2],power=16,radius=12,decay=5),warp=.05)
preset('ice_burst','Ice shards and cold mist',kind='combo',parts=[dict(preset='ice_shards'),dict(preset='frost_mist'),dict(preset='shockwave',colors=[[.4,1.1,1.6]])],warp=.05)
preset('ice_shards','Tumbling shards',count=190,radius=.35,life=[.7,1.6],speed=[3,10.5],up=3,gravity=14,drag=.6,size=[.09,.24],sprite='shard',colors=[[.6,1.1,1.5],[.85,1,1.2]],power=2.1,spin=5,light=dict(color=[.35,.85,1.3],power=16,radius=14,decay=4))
preset('frost_mist','Low cold fog roll',count=100,shape='ring',radius=.5,life=[.9,2.2],speed=[2.2,6.5],drag=2.1,up=.3,size=[.4,.8],grow=1.4,shrink=0,sprite=SMOKE,colors=[[.7,.88,1.1]],add=0,lit=.8,alpha=.4,soft=.8)
preset('petal_burst','Petals thrown from a cut',count=360,radius=.4,life=[1.1,2.8],speed=[2,8.5],up=1.6,gravity=2.2,drag=1.7,turb=.6,size=[.08,.15],sprite=PETAL,colors=[[1,.45,.62],[1,.72,.82]],power=1.35,add=0,lit=.75,spin=4,shrink=0)
preset('leaf_burst','Leaves shaken loose',count=130,radius=.7,life=[1.4,3],speed=[1,4],gravity=1.8,drag=1.6,turb=.7,size=[.09,.17],sprite=LEAF,colors=[[.95,.52,.08],[.8,.72,.12]],add=0,lit=1,spin=3,shrink=0)
preset('blood_free_hit','Red pixel hit marker',count=60,radius=.2,life=[.3,.8],speed=[1.5,5],gravity=9,drag=1,size=[.05,.10],sprite='pixel',colors=[[1,.06,.08]],power=1.6)
preset('water_splash','Crown splash',count=300,shape='ring',radius=.35,life=[.5,1.2],speed=[1.2,3.4],up=6,gravity=13,drag=.2,size=[.05,.12],sprite=['drop','pixel'],colors=[[.6,.95,1.2]],power=1.3,alpha=.8)
preset('magic_burst','Coloured magic pop',count=260,radius=.2,life=[.5,1.3],speed=[2,7.5],drag=2.8,swirl=1.4,size=[.05,.12],sprite=['spark','pixel','glyph3'],colors=[[1.2,.5,1.4],[.4,.7,1.5]],power=4,light=dict(color=[.7,.4,1.2],power=14,radius=12,decay=4))
preset('dust_ring','Landing dust',count=95,shape='ring',radius=.3,life=[.5,1.2],speed=[2,5.5],drag=3.2,up=.3,size=[.18,.4],grow=1.3,shrink=0,sprite=SMOKE,colors=[[.5,.45,.42]],add=0,lit=.95,alpha=.5,soft=.6)
preset('xp','Experience orbs',count=40,radius=.5,life=[.8,1.8],speed=[1,3],up=2,gravity=5,drag=1,size=[.10,.18],sprite='core',colors=[[.6,1.2,.15],[1,1.1,.2]],power=2.4,twinkle=3)
preset('electric_burst','Short arcs from a point',kind='arcs',count=9,radius=1.7,life=.5,color=[.45,.75,1.6],power=7,light=dict(color=[.4,.6,1.3],power=16,radius=13,decay=5))
# geometry effects
preset('shockwave','Flat expanding ring',kind='wave',life=.75,speed=13,width=.10,colors=[[1.3,.9,.5]],power=2.6,warp=.05)
preset('sphere_wave','Expanding energy shell',kind='shell',life=.7,speed=9,colors=[[.5,.8,1.5]],power=2.6)
preset('sonic_boom','Rings fired along a line',kind='sonic',life=1.1,to=[0,1.6,-14],colors=[[.15,1.1,1.25]],power=4.5,warp=.10)
preset('lightning','Branching strike from sky to ground',kind='lightning',life=.42,height=42,colors=[[.75,.88,1.6]],power=20,flash=.34,light=dict(color=[.65,.8,1.3],power=46,radius=44,decay=7),warp=.04)
preset('beam','Energy beam with spiral sheath',kind='beam',life=1.2,to=[0,1.6,14],width=.34,colors=[[1.3,.35,.25],[1,.05,.08]],power=6)
preset('sky_beam','Vertical light pillar',kind='beam',life=1e9,to=[0,54,0],width=.5,colors=[[.6,.9,1.4],[.25,.5,1.2]],power=2.2,loop=True)
preset('rune_circle','Rotating magic circle on the ground',kind='runes',life=2.5,radius=2.6,colors=[[1.1,.12,.12]],power=4.2)
preset('helix','Double helix around an actor',kind='helix',life=1.6,radius=.85,height=2.6,colors=[[.4,.9,1.5],[1.2,.4,1.4]],power=4.5)
preset('orbit','Orbs circling with trails',kind='orbit',life=1e9,count=3,radius=1.5,height=1.1,colors=[[1.1,.4,1.5]],power=5,loop=True)
preset('tornado','Dust devil',kind='tornado',life=1e9,count=2600,radius=2.6,height=17,colors=[[1,.52,.30],[.8,.36,.2]],loop=True)
preset('dust_devils','Three distant dust devils',kind='combo',parts=[dict(preset='tornado',at=[-20,1,-31],height=21,radius=3.0,drift=[1.1,0,.4]),dict(preset='tornado',at=[27,1,-46],height=30,radius=4.4,drift=[-1.0,0,.5],seed=5),dict(preset='tornado',at=[8,1,-26],height=10,radius=1.5,count=1100,drift=[-.7,0,-.3],seed=9)])
preset('blade_trail','Ribbon behind a held weapon',kind='trail',colors=[[1.4,.35,.25],[1,.04,.06]],power=5.5,length=5)
preset('body_trail','Afterimage streaks behind a dash',kind='bodytrail',colors=[[1,.10,.12]],power=1.7,length=9)
preset('firework','Rocket and star burst',kind='firework',height=15,count=340,colors=[[1.3,.3,.4],[1.3,1,.4],[.4,.8,1.5]],power=6)
preset('sky_traffic','Light trails of flying traffic',kind='traffic',count=46,power=7)
preset('fish_school','Schooling fish',kind='fish',count=130)
preset('lighthouse','Sweeping light cone',kind='lighthouse',at=[-20,38,-31],power=.055,rate=.8)
preset('rain','City rain with splashes',kind='combo',parts=[dict(preset='rain_field'),dict(preset='splashes')])
preset('storm_rain','Gale rain with splashes and distant lightning',kind='combo',parts=[dict(preset='storm_field'),dict(preset='splashes',count=700),dict(preset='lighthouse'),dict(preset='distant_lightning')])
preset('distant_lightning','Random strikes on the horizon',kind='horizon',power=16)

# ------------------------------------------------------------------ emitter resolution
def expand(em,parent=None):
    name=em.get('preset')
    if name is not None and name not in PRESETS:raise ValueError('Unknown particle preset '+str(name)+'. Try python danger.py particles')
    d=dict(base);d.update(PRESETS.get(name,{}));d.update(em)
    if d['kind'] in ('trail','bodytrail') and not d.get('actor'):raise ValueError('Trail requires an actor name')
    if d['kind']=='combo':
        out=[];share={k:v for k,v in em.items() if k not in ('preset','count')}
        for i,q in enumerate(d['parts']):
            r=dict(q);r.update({k:v for k,v in share.items() if k not in q});r['seed']=em.get('seed',1)*31+i;out+=expand(r)
        if d.get('warp') and out:out[0]['warp']=d['warp']
        return out
    # Only line sprites should smear far. Petals, shards and smoke keep their silhouette.
    if 'streak' not in em and 'streak' not in PRESETS.get(name,{}) and d['sprite'] not in ('line','drop'):d['streak']=.22
    k=d.get('scale',1)
    if k!=1:
        for q in ('radius','size','speed','up','gravity','width','height','turb'):
            if q in d:d[q]=[v*k for v in d[q]] if isinstance(d[q],(list,tuple)) else d[q]*k
        if d.get('light'):d['light']=dict(d['light'],power=d['light']['power']*k*k,radius=d['light']['radius']*k)
    return [d]
def emitters(p):
    if '_emit' not in p:
        import dimensions
        dim=dimensions.REGISTRY.get(p['world'].get('dimension'));amb=p.get('ambience',True);names=(dim['ambience'] if dim else []) if amb is True else (amb or [])
        p['_emit']=[e for i,em in enumerate([dict(preset=n) if isinstance(n,str) else n for n in names]+p.get('emitters',[])) for e in expand(dict(em,seed=em.get('seed',i+1)))]
    return p['_emit']
def when(em,fps):return em.get('frame',0)/fps,(em['until']/fps if 'until' in em else math.inf)
def anchors(p,em,t):
    """World position of the emitter at the given times. Actor bones are sampled once per frame and cached."""
    t=np.atleast_1d(np.asarray(t,float));off=np.array(em['at'],float)
    if 'actor' in em:
        import animations
        key=(em['actor'],em.get('bone','torso'));cache=p.setdefault('_paths',{})
        if key not in cache:
            a=next((a for a in p['actors'] if a['name']==key[0]),None)
            if a is None:raise ValueError('Unknown actor '+str(key[0]))
            end=p['shots'][-1]['range'][1]+2;out=[]
            for f in range(-24,end):
                if key[1]=='tip':out.append(animations.reach(a,f)[1])
                elif key[1]=='feet':b,_,_=animations.skeleton(a,f);out.append((b['footR'][0]+b['footL'][0])/2)
                elif key[1]=='hands':b,_,_=animations.skeleton(a,f);out.append((b['handR'][0]+b['handL'][0])/2)
                elif key[1]=='body':b,s,_=animations.skeleton(a,f);out.append(b['body'][0]+[0,2*s,0])
                else:out.append(animations.skeleton(a,f)[0][key[1]][0])
            cache[key]=np.array(out)
        c=cache[key];x=np.clip(t*p['fps']+24,0,len(c)-1.001);i=x.astype(int);k=(x-i)[:,None];return c[i]*(1-k)+c[i+1]*k+np.array(em.get('offset',[0,0,0]),float)
    if 'path' in em:
        from creatures import catmull
        return np.array([catmull(em['path'],x*p['fps']) for x in t])
    return off+t[:,None]*np.array(em.get('drift',[0,0,0]),float)

class Context:
    """Per-instant lights and flashes that particles feed back into the renderer."""
    def __init__(c,p,h,f,cam):
        c.flash=0.;c.lamps=[];t=f/p['fps']
        for em in emitters(p):
            t0,t1=when(em,p['fps']);age=t-t0
            if em['kind']=='horizon':
                k=strike(em,t)
                if k:c.flash+=.13*k[1]
                continue
            if em['kind']=='field' or age<0:continue
            L=em.get('light');burst=em['kind'] not in ('stream',) and not em.get('loop');life=em['life'] if np.isscalar(em['life']) else em['life'][1]
            if em.get('flash') and age<life*2:c.flash+=em['flash']*math.exp(-age*8)*(1 if (age*24)%3<2 else .45)
            if not L:continue
            if burst:k=math.exp(-age*L.get('decay',4))*min(1,age*60+.3) if age<life*2+1 else 0
            else:k=1-smoothstep((t-t1)*4+1) if t>t1-.25 else min(1,age*4)
            if L.get('flicker'):k*=1-L['flicker']*(.5+.5*math.sin(t*23+em['seed'])*math.sin(t*37+1))
            if k>.004 and len(c.lamps)<24:c.lamps.append([*(anchors(p,em,[t])[0]+np.array(L.get('offset',[0,.4,0]))),*(np.array(L['color'],float)*L['power']*k),L['radius']])
def smoothstep(x):x=min(1.,max(0.,x));return x*x*(3-2*x)
def warps(p,f):
    return [dict(frame=em.get('frame',0),at=anchors(p,em,[em.get('frame',0)/p['fps']])[0],strength=em['warp'],speed=em.get('speed') if em['kind']=='wave' else 9,life=.7) for em in emitters(p) if em.get('warp') and 0<=f-em.get('frame',0)<p['fps']*.7]

# ------------------------------------------------------------------ kinds
def look(em,i,k,cyc,x,n):
    s=em['seed'];names=em['sprite'] if isinstance(em['sprite'],list) else [em['sprite']];ids=np.array([sprite(q) for q in names]);pick=ids[(rnd(i,cyc,20,s)*len(ids)).astype(int)]
    if names==FLAME and len(names)==3:pick=ids[((x*14+i)%3).astype(int)]
    col=np.asarray(em['colors'],float)[(rnd(i,cyc,21,s)*len(em['colors'])).astype(int)] if (em['kind']=='field' or em.get('pick')) else ramp(em['colors'],k);return pick,col*em['power']
def field(p,em,t,dt,cam,h):
    n=int(em['count']);i=np.arange(n);s=em['seed'];z=np.zeros(n,int);B=np.array(em['box'],float);fw=cam[3:6]-cam[:3];fw=fw/np.linalg.norm(fw);c=cam[:3]+fw*B[2]*em['lead'];c[1]=max(c[1],1+B[1]*.28) if em.get('grounded',True) else c[1]
    b=np.stack([rnd(i,z,a,s)*B[a] for a in range(3)],1);v=np.array(em['vel'])+np.stack([(rnd(i,z,3+a,s)-.5)*em['vary'][a] for a in range(3)],1);ph=np.stack([rnd(i,z,6+a,s)*TAU for a in range(3)],1);w=em['freq']*(.6+.8*rnd(i,z,9,s))[:,None]
    pos=lambda T:b+v*T+em['turb']*np.sin(ph+w*T*[1,.8,1.1])
    q=pos(t);d=(q-c+B/2)%B-B/2;now=c+d;prev=now-(q-pos(t-dt*em['streak']));edge=np.clip((1-np.abs(d)/(B/2)).min(1)*5,0,1);a=em['alpha']*edge
    if em['twinkle']:a=a*(.5+.5*np.sin(t*em['twinkle']*(1+rnd(i,z,10,s))+rnd(i,z,11,s)*TAU))**1.6
    sp,col=look(em,i,None,z,np.full(n,t),n);return rows(now,prev,lerp(em['size'],rnd(i,z,12,s)),col,a,sp,rnd(i,z,13,s)*TAU+t*em['spin']*(rnd(i,z,14,s)*2-1)*3,em['add'],em['lit'],em['soft'],0,1 if not em['spin'] else .45+.55*np.abs(np.sin(t*em['spin']*1.7+rnd(i,z,15,s)*TAU)))
def surface(p,h,what,radius,cam):
    """Cached emission sites: lava tops, shorelines or the ground around the camera target."""
    key=what if what!='floor' else ('floor',)+tuple(np.round(cam[3:6]/4).astype(int)[[0,2]]);c=p.setdefault('_sites',{})
    if key not in c:
        g=h.grid
        if g is None:c[key]=np.zeros((0,3));return c[key]
        air=np.zeros_like(g,bool);air[:,:,:-1]=(g[:,:,:-1]>0)&(g[:,:,1:]==0);name={'lava':'lava','shore':'water'}.get(what);m=air&(g==h.names.index(name)) if name and name in h.names else air
        if what=='shore':w=g==h.names.index('water') if 'water' in h.names else np.zeros_like(g,bool);rock=(g>0)&~w;near=np.roll(rock,1,0)|np.roll(rock,-1,0)|np.roll(rock,1,1)|np.roll(rock,-1,1);m=air&w&near
        q=np.argwhere(m).astype(float)
        if len(q):q=np.stack([q[:,0]-112,q[:,2]-15,q[:,1]-112],1);o=cam[3:6] if what=='floor' else np.array([0,0,-14.]);d=np.hypot(q[:,0]-o[0],q[:,2]-o[2]);q=q[d<(16 if what=='floor' else 60)]
        c[key]=q
    return c[key]
def emit(p,em,t,dt,cam,h):
    n=int(em['count']);i=np.arange(n);s=em['seed'];t0,t1=when(em,p['fps'])
    if t<t0:return EMPTY
    if em['kind']=='stream':
        life=lerp(em['life'],rnd(i,i*0,0,s));cyc=np.floor(t/life-rnd(i,i*0,1,s));birth=(cyc+rnd(i,i*0,1,s))*life;ok=(birth>=t0)&(birth<=t1)
    else:
        if t>t0+em['over']+(em['life'] if np.isscalar(em['life']) else em['life'][1]):return EMPTY
        cyc=np.zeros(n);life=lerp(em['life'],rnd(i,cyc,0,s));birth=t0+rnd(i,cyc,1,s)*em['over'];ok=(t>=birth)&(t<birth+life)
    if not ok.any():return EMPTY
    i,cyc,life,birth=i[ok],cyc[ok].astype(int),life[ok],birth[ok];n=len(i);age=t-birth;k=age/life;R=lambda c:rnd(i,cyc,c,s);az,cz=R(2)*TAU,R(3)*2-1;sr=np.sqrt(1-cz*cz);ball=np.stack([sr*np.cos(az),cz,sr*np.sin(az)],1);flat=np.stack([np.cos(az),0*az,np.sin(az)],1);shape=em['shape'];rad=em['radius']
    if shape in ('lava','floor','shore'):
        q=surface(p,h,shape,rad,cam)
        if not len(q):return EMPTY
        o=q[(R(4)*len(q)).astype(int)]+np.stack([R(5),0*az+.05,R(6)],1);d=ball
    else:
        o=anchors(p,em,birth)
        if shape=='sphere':o=o+ball*rad*np.cbrt(R(4))[:,None];d=ball
        elif shape in ('disc','ring'):o=o+flat*(rad*(np.sqrt(R(4)) if shape=='disc' else 1))[:,None] if shape=='disc' else o+flat*rad;d=flat
        elif shape=='tube':o=o+flat*(rad*(.7+.5*R(4)))[:,None]+np.stack([0*az,(R(5)-.5)*1.9,0*az],1);d=flat
        elif shape=='gate':o=o+np.stack([np.cos(az)*rad*(.5+.7*R(4)),np.sin(az)*rad*(.5+.9*R(4)),2.6*R(5)+.4],1);d=o-anchors(p,em,birth);d/=np.linalg.norm(d,axis=1,keepdims=True)
        else:
            f=np.array(em.get('dir',[0,0,1]),float);d=f/np.linalg.norm(f)+ball*em['over']*1.6;d/=np.linalg.norm(d,axis=1,keepdims=True)
    v=d*lerp(em['speed'],R(7))[:,None]+[0,1,0]*(em['up']*(.7+.6*R(8)))[:,None];g=np.array([0,-em['gravity'],0]);wind=np.array(em['wind'],float);ph=np.stack([R(9),R(10),R(11)],1)*TAU;D=em['drag'];mid=anchors(p,em,birth) if em['swirl'] else None
    def pos(a):
        a=a[:,None];x=o+v*((1-np.exp(-D*a))/D if D>1e-3 else a)+.5*g*a*a/(1+.35*D*a)+wind*a
        if em['turb']:x=x+em['turb']*np.minimum(a,1.5)*np.sin(ph+a*em['freq']*[2.1,1.6,2.4])
        if em['swirl']:w=em['swirl']*a[:,0]*2;q=x-mid;c,z=np.cos(w),np.sin(w);x=mid+np.stack([q[:,0]*c-q[:,2]*z,q[:,1],q[:,0]*z+q[:,2]*c],1)
        return x
    now=pos(age);prev=pos(np.maximum(0,age-dt*em['streak']));sz=lerp(em['size'],R(12))*(1+em['grow']*k)*(1-k)**em['shrink'];a=em['alpha']*np.clip(k/max(em['fade'][0],1e-3),0,1)*np.clip((1-k)/max(em['fade'][1],1e-3),0,1)
    if em['twinkle']:a=a*(.5+.5*np.sin(t*em['twinkle']*5+R(13)*TAU))
    sp,col=look(em,i,k,cyc,age,n);out=rows(now,prev,sz,col,a,sp,R(14)*TAU*(em['spin']>0 or em['sprite'] in (SMOKE,))+age*em['spin']*(R(15)*2-1)*2,em['add'],em['lit'],em['soft'],0,1)
    fb=em.get('flashball')
    if fb and t-t0<.22:x=1-(t-t0)/.22;out=np.concatenate([out,rows(anchors(p,em,[t0]),anchors(p,em,[t0]),fb['size']*(1.6-.6*x)*2,np.array([fb['color']])*fb['power']*x*x,1,sprite('glow'))])
    return out
def jag(a,b,q,amp,depth=6):
    p=np.array([a,b],float)
    for _ in range(depth):m=(p[:-1]+p[1:])/2+q.normal(size=(len(p)-1,3))*amp*[1,.45,1];o=np.empty((len(p)*2-1,3));o[::2]=p;o[1::2]=m;p=o;amp*=.53
    return p
def bolt(a,b,q,amp,col,power,k,w=1,forks=5):
    m=jag(a,b,q,amp);c=np.array(col);out=[segs(m,.075*w,c*power,k),segs(m,.30*w,c*power*.16,k),segs(m,1.6*w,c*power*.018,k,sp='line')]
    for _ in range(forks):i=int(q.integers(len(m)//6,len(m)*5//6));e=m[i]+(np.array(b)-a)*q.uniform(.12,.3)+q.normal(size=3)*np.linalg.norm(np.array(b)-a)*.13;f=jag(m[i],e,q,amp*.45,4);out+=[segs(f,.04*w,c*power*.55,k),segs(f,.16*w,c*power*.09,k)]
    return out
def strike(em,t):
    gap=em.get('every',1.9);n=int(t//gap);q=np.random.default_rng([em['seed'],n]);s=n*gap+q.uniform(.1,gap-.55);d=t-s
    return (q,math.exp(-d*7)*(1 if (d*24)%3<2 else .4)) if 0<=d<.5 and q.random()<em.get('chance',.85) else None
def special(p,em,t,dt,cam,h):
    kind=em['kind'];t0,t1=when(em,p['fps']);age=t-t0;s=em['seed'];col=np.asarray(em['colors'],float);pw=em['power'];out=[]
    if kind=='horizon':
        k=strike(em,t)
        if k is None:return EMPTY
        q,a=k;an=q.uniform(-.75,.75);R=q.uniform(60,96);g=np.array([math.sin(an)*R,-2,-math.cos(an)*R]);return np.concatenate(bolt(g+[q.uniform(-12,12),62,0],g,q,7,[.7,.85,1.5],pw,a,3.2,6))
    if age<0 or t>t1:return EMPTY
    life=em['life'] if np.isscalar(em['life']) else em['life'][1];k=age/life
    if kind in ('lightning','arcs','wave','shell','sonic','runes','helix') or (kind=='beam' and not em.get('loop')):
        if k>=1:return EMPTY
    at=anchors(p,em,[t])[0];st=anchors(p,em,[t0])[0]
    if kind=='lightning':
        q=np.random.default_rng([s,int(age*14)]);a=math.exp(-age*6)*(1 if (age*24)%3<2 else .5);out=bolt(st+[q.uniform(-7,7),em['height'],q.uniform(-7,7)],st,q,4.2,col[0],pw,a,1.6,8);n=26
        for i in range(5):e=st+np.array([q.normal()*2.2,.05,q.normal()*2.2]);out.append(segs(jag(st,e,q,.35,3),.05,col[0]*pw*.5,a))
        out.append(rows([st],[st],3.4,col[0]*pw*.4,a,sprite('glow')))
    elif kind=='arcs':
        q=np.random.default_rng([s,int(age*20)]);a=(1-k)**1.3
        for i in range(int(em['count'])):d=q.normal(size=3);d/=np.linalg.norm(d);e=st+d*em['radius']*q.uniform(.5,1.15);out+=bolt(st,e,q,.24,em.get('color',col[0]),pw,a,.55,1)
    elif kind=='wave':
        R=em['speed']*(1-math.exp(-age*3.2))/3.2;n=84;th=np.arange(n)*TAU/n;a=(1-k)**1.6
        for j,(w,z) in enumerate(((em['width'],1),(em['width']*3.5,.07))):out.append(segs(np.stack([st[0]+R*np.cos(th),np.full(n,st[1]+.06),st[2]+R*np.sin(th)],1),w,col[0]*pw*z,a,True))
        R*=.72;out.append(segs(np.stack([st[0]+R*np.cos(th),np.full(n,st[1]+.05),st[2]+R*np.sin(th)],1),em['width']*.5,col[-1]*pw*.6,a,True))
    elif kind=='shell':
        R=em['speed']*(1-math.exp(-age*3.5))/3.5;a=(1-k)**1.5
        for b in np.linspace(-1.2,1.2,7):th=np.arange(48)*TAU/48+age*2;out.append(segs(np.stack([at[0]+R*np.cos(b)*np.cos(th),at[1]+R*np.sin(b)*np.ones(48),at[2]+R*np.cos(b)*np.sin(th)],1),.06,col[0]*pw,a*.8,True))
    elif kind=='sonic':
        to=np.array(em['to'],float);d=to-st;L=np.linalg.norm(d);d/=L;u=np.cross(d,[0,1,0]);u/=np.linalg.norm(u);v=np.cross(u,d)
        for j in range(11):
            a=age-j*.045
            if a<0:continue
            x=min(1,a/.24)*L*(j+1)/11;R=.35+.10*j+a*1.9;fade=max(0,1-a/.75)**1.4
            if fade<=0:continue
            th=np.arange(40)*TAU/40;c=st+d*x;ring=c+R*(np.cos(th)[:,None]*u+np.sin(th)[:,None]*v);out+=[segs(ring,.10,col[0]*pw,fade,True),segs(ring,.5,col[0]*pw*.10,fade,True)]
        f=max(0,1-age/.5);out+=[segs([st,st+d*L*min(1,age/.22)],.42,col[0]*pw*1.4,f*f),segs([st,st+d*L*min(1,age/.22)],1.9,col[0]*pw*.14,f*f)]
    elif kind=='beam':
        to=np.array(em['to'],float)+(np.array([0,0,0]) if not em.get('relative') else at);d=to-at;L=np.linalg.norm(d);grow=1 if em.get('loop') else min(1,age/.13);a=1 if em.get('loop') else min(1,(1-k)*5)*min(1,age*20);d/=L;L*=grow;u=np.cross(d,[0,1,0]) if abs(d[1])<.95 else np.array([1.,0,0]);u/=np.linalg.norm(u);v=np.cross(u,d);w=em['width']*(1+.10*math.sin(t*47))*a;m=np.linspace(0,1,13)[:,None]*d*L+at
        out+=[segs(m,w,(col[0]*.5+.6)*pw*1.6,a),segs(m,w*2.6,col[0]*pw*.42,a),segs(m,w*7,col[-1]*pw*.055,a)]
        for ph in (0,pi):z=np.linspace(0,L,70);th=z*2.4-t*22+ph;out.append(segs(at+d*z[:,None]+(np.cos(th)[:,None]*u+np.sin(th)[:,None]*v)*(w*.95+.12),.05,col[-1]*pw*.8,a))
        n=int(min(260,L*14));i=np.arange(n);z=rnd(i,i*0+int(t*6),0,s)*L;th=rnd(i,i*0+int(t*6),1,s)*TAU;r=w*(.6+1.8*rnd(i,i*0,2,s));q=at+d*z[:,None]+(np.cos(th)[:,None]*u+np.sin(th)[:,None]*v)*r[:,None];out.append(rows(q,q-d*.5*rnd(i,i*0,3,s)[:,None],.045,col[0]*pw,.8*a,sprite('line')))
        if not em.get('loop'):e=at+d*L;out+=[rows([at,e],[at,e],np.array([w*6.5,w*9]),np.stack([col[0]*pw*.7]*2),a,sprite('glow'))]
    elif kind=='runes':
        g=smoothstep(min(1,k*5))*(1 if k<.8 else smoothstep((1-k)*5));R=em['radius']*(.55+.45*g);y=at[1]+.05;c=col[0]*pw;spin=t*.9
        ring=lambda r,n,o=0:np.stack([at[0]+r*np.cos(np.arange(n)*TAU/n+o),np.full(n,y),at[2]+r*np.sin(np.arange(n)*TAU/n+o)],1)
        for r,w,z in ((R,.055,1),(R*.84,.03,.8),(R*.50,.035,.9),(R,.36,.09)):out.append(segs(ring(r,72),w,c*z,g,True))
        for o,n,r,w in ((spin,3,R*.84,.035),(-spin,3,R*.84,.035),(spin*1.6,4,R*.50,.03),(-spin*.7,6,R*.84,.018)):out.append(segs(ring(r,n,o),w,c*.8,g,True))
        th=np.arange(14)*TAU/14-spin*.6;q=np.stack([at[0]+R*.92*np.cos(th),np.full(14,y+.10),at[2]+R*.92*np.sin(th)],1);out.append(rows(q,q,.24,c*.8,g,np.array([sprite(GLYPHS[j%10]) for j in range(14)])));n=90;i=np.arange(n);l=.5+rnd(i,i*0,1,s);cy=np.floor(t/l);ag=(t/l-cy);th=rnd(i,cy,2,s)*TAU;r=R*np.sqrt(rnd(i,cy,3,s));q=np.stack([at[0]+r*np.cos(th),y+ag*2.3*l,at[2]+r*np.sin(th)],1);out.append(rows(q,q-[0,.12,0],.035,c,g*(1-ag),sprite('line')))
    elif kind=='helix':
        n=64;z=np.linspace(0,1,n);a=min(1,(1-k)*3)
        for j,ph in enumerate((0,pi)):th=z*TAU*1.7+t*7+ph;r=em['radius']*(.6+.4*np.sin(z*pi));q=np.stack([at[0]+r*np.cos(th),at[1]-1+z*em['height']*min(1,k*4),at[2]+r*np.sin(th)],1);out+=[segs(q,.06,col[j%len(col)]*pw,a),segs(q,.32,col[j%len(col)]*pw*.10,a),rows(q[::5],q[::5],.10,col[j%len(col)]*pw,a,sprite('spark'))]
    elif kind=='orbit':
        n=int(em['count'])
        for j in range(n):
            T=t-np.arange(16)*.016;th=T*4.2+j*TAU/n;q=anchors(p,em,T)+np.stack([em['radius']*np.cos(th),em['height']*0+.35*np.sin(T*2.6+j*2),em['radius']*np.sin(th)],1);c=col[j%len(col)]*pw;out+=[rows(q[:1],q[:1],.62,c*.5,1,sprite('glow')),rows(q[:1],q[:1],.20,c*1.4,1,sprite('core')),rows(q[:-1],q[1:],np.linspace(.13,.02,15),c,np.linspace(.9,.05,15),sprite('line'),keep=1)]
    elif kind=='tornado':
        n=int(em['count']);i=np.arange(n);z0=i*0;l=2.2+2.4*rnd(i,z0,0,s);H=em['height'];g=min(1,age*1.2) if t0 else 1
        def pos(T):
            u=(T/l+rnd(i,z0,1,s))%1;y=u**.8*H*g;r=em['radius']*(.16+.9*(y/H)**1.25)*(.72+.5*rnd(i,z0,2,s));th=rnd(i,z0,3,s)*TAU+T*(7.5/(.5+r*.55));return np.stack([at[0]+r*np.cos(th)+np.sin(T*1.1+y*.22)*y*.075,at[1]+y,at[2]+r*np.sin(th)+np.cos(T*.9+y*.18)*y*.06],1),u,r
        a,u,r=pos(t);b,_,_=pos(t-dt*1.3);smoky=i%3==0;fade=np.clip(u*8,0,1)*np.clip((1-u)*4,0,1);c=col[(rnd(i,z0,5,s)*len(col)).astype(int)]
        out.append(rows(a[smoky],a[smoky],(.55+1.5*u[smoky])*em['radius']*.40,c[smoky]*.8,.30*fade[smoky],np.array([sprite(SMOKE[j%6]) for j in i[smoky]]),rnd(i[smoky],z0[smoky],6,s)*TAU+t,0,.9,1.2));out.append(rows(a[~smoky],b[~smoky],.05+.07*rnd(i[~smoky],z0[~smoky],7,s),c[~smoky]*1.1,.85*fade[~smoky],sprite('pixel'),0,0,.9,.2))
    elif kind=='trail':
        import animations
        a=next(v for v in p['actors'] if v['name']==em['actor']);side='L' if em.get('side')=='left' else 'R';f=t*p['fps'];m=int(em['length']*4);T=[f-j*.25 for j in range(m+1)];g=np.array([animations.reach(a,x,side) for x in T]);speed=np.linalg.norm(g[0,1]-g[2,1])*2;gain=smoothstep((speed-.12)/.35);nb=13;w=np.linspace(.25,1,nb);ln=np.linalg.norm(g[0,1]-g[0,0])
        if gain<=0:return EMPTY
        for j in range(m):
            z=(1-j/m)**1.7*gain;A=g[j,0]+(g[j,1]-g[j,0])*w[:,None];B=g[j+1,0]+(g[j+1,1]-g[j+1,0])*w[:,None];c=ramp(col,np.linspace(1,0,nb))*pw*(.16+.84*w[:,None]**3);out.append(rows(A,B,ln/nb*1.9,c*.34,z,sprite('line'),keep=1))
        A,B=g[:-1,1],g[1:,1];out.append(rows(A,B,.07,col[0]*pw*1.6,(1-np.arange(m)/m)**1.2*gain,sprite('line'),keep=1))
    elif kind=='bodytrail':
        import animations
        a=next(v for v in p['actors'] if v['name']==em['actor']);f=t*p['fps'];pts=[]
        for j in range(int(em['length'])+1):b,_,_=animations.skeleton(a,f-j*.8);pts.append([b['head'][0]+[0,.2,0],b['armR'][0],b['armL'][0],b['torso'][0],b['handR'][0],b['handL'][0],b['kneeR'][0],b['kneeL'][0],b['footR'][0],b['footL'][0]])
        g=np.array(pts);v=np.linalg.norm(g[0,3]-g[1,3]);gain=smoothstep((v-.05)/.16)
        for j in range(len(g)-1):z=(1-j/len(g))**1.5*gain;out+=[rows(g[j],g[j+1],.22,col[0]*pw*.45,z*.8,sprite('line'),keep=1),rows(g[j],g[j+1],.045,col[0]*pw*2,z,sprite('line'),keep=1)]
    elif kind=='firework':
        up=.75;H=em['height'];top=st+[0,H,0]
        if age<up:z=1-(1-age/up)**2;q=st+[0,H*z,0];return np.concatenate([segs([q-[0,1.6*(1-z)+.3,0],q],.12,[1.2*pw,.9*pw,.5*pw],1),rows([q],[q],.8,np.array([[1,.7,.3]])*pw*.4,1,sprite('glow'))])
        a=age-up;n=int(em['count']);i=np.arange(n);z=i*0;l=1.15+.7*rnd(i,z,0,s);cz=1-2*(i+.5)/n;th=i*2.39996;sr=np.sqrt(1-cz**2);d=np.stack([sr*np.cos(th),cz,sr*np.sin(th)],1);v=9.5*(.82+.18*rnd(i,z,1,s));P=lambda x:top+d*(v*(1-np.exp(-1.9*x))/1.9)[:,None]-np.array([0,1,0])*(1.6*x*x)[:,None] if np.ndim(x) else P(np.full(n,x));k2=a/l;ok=k2<1;c=col[i%len(col)];out.append(rows(P(a)[ok],P(max(0,a-.05-dt))[ok],.09,(c*pw)[ok],(np.maximum(0,1-k2)**.7*(.6+.4*np.sin(a*40+i)))[ok],sprite('line')));out.append(rows([top],[top],7,col[0]*pw*.5*max(0,1-a*3.2),1,sprite('glow')))
    elif kind=='traffic':
        n=int(em['count']);i=np.arange(n);z0=i*0;lane=(rnd(i,z0,0,s)*4).astype(int);sg=np.where(lane%2,1,-1);x=np.array([-3.6,-1.4,1.5,3.7])[lane];y=11+rnd(i,z0,1,s)*24;v=15+13*rnd(i,z0,2,s);L=150.;z=((rnd(i,z0,3,s)*L+t*v*sg)%L)-112;a=np.stack([x,y,z],1);trail=np.stack([0*x,0*y,-sg*(1.8+v*.07)],1);c=np.where((sg>0)[:,None],[1,.9,.75],[1,.06,.05]);out+=[rows(a,a+trail,.15,c*pw,1,sprite('streak'),keep=1),rows(a,a,.9,c*pw*.14,1,sprite('glow'))]
    elif kind=='fish':
        n=int(em['count']);i=np.arange(n);z=i*0;g=i%5;c0=np.array([[-7,5,-9],[9,7,-14],[2,10,-20],[-15,8,-22],[12,4,-6]],float)[g];R=4.5+g*1.3;w=(.42+.09*g)*np.where(g%2,1,-1);o=np.stack([(rnd(i,z,a,s)-.5) for a in range(3)],1)*[3.4,1.7,3.4]
        P=lambda T:c0+np.stack([R*np.cos(T*w+g+o[:,0]*.35),.7*np.sin(T*.8+g)+.12*np.sin(T*5+i),R*np.sin(T*w+g+o[:,0]*.35)],1)+o
        q=P(t);d=P(t+.05)-q;r=np.cross(cam[3:6]-cam[:3],[0,1,0]);r/=np.linalg.norm(r);flip=(d@r)>0;c=np.array([[1.1,.5,.08],[.2,.7,1.2],[1.1,.85,.15],[.9,.2,.35],[.5,.9,.9]])[g];out.append(rows(q,q,.34+.12*rnd(i,z,5,s),c,1,sprite('fish'),np.where(flip,0,pi)+.18*np.sin(t*9+i),0,.75,.1,0,1))
    elif kind=='lighthouse':
        for j in (0,1):
            th=t*em['rate']+j*pi+em.get('angle',1.0);d=np.array([math.sin(th),-.13,math.cos(th)]);u=np.cross(d,[0,1,0]);u/=np.linalg.norm(u);v=np.cross(u,d);q=np.random.default_rng(3);n=60;a=q.uniform(0,TAU,n);r=np.sqrt(q.random(n))
            for x0,x1,z in ((3,26,1),(26,60,.62),(60,110,.3)):A=np.array(em['at'])+d*x0+(np.cos(a)[:,None]*u+np.sin(a)[:,None]*v)*(r*(.5+x0*.075))[:,None];B=np.array(em['at'])+d*x1+(np.cos(a)[:,None]*u+np.sin(a)[:,None]*v)*(r*(.5+x1*.075))[:,None];out.append(rows(A,B,1.0+x0*.10,np.array([1.3,1.15,.85])*em['power']*z,1,sprite('line'),soft=1.5,keep=1))
        q=np.array([em['at']],float);out.append(rows(q,q,7,np.array([[1.2,1.05,.8]])*1.6,1,sprite('glow'),soft=3))
    else:raise ValueError('Unknown emitter kind '+kind)
    return np.concatenate(out) if out else EMPTY
def collect(p,h,f,cam,shot,shutter):
    t=f/p['fps'];out=[]
    for em in emitters(p):
        if em.get('shot') and em['shot']!=shot.get('id'):continue
        r=(field if em['kind']=='field' else emit if em['kind'] in ('stream','burst') else special)(p,em,t,max(shutter,1/240),cam,h)
        if len(r):out.append(r)
    return np.ascontiguousarray(np.concatenate(out),np.float32) if out else EMPTY
import particles_plus  # 2.0 presets
