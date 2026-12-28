"""Clip library, blending, held items and capes for actors in HDR scenes.

Limbs have elbows and knees. Every pose is planted automatically, so crouches,
kicks and dances keep a foot on the floor without hand keyed root motion.
Angles are degrees. Negative arm x swings forward, positive knee flex folds back.
"""
import math
import numpy as np
from math import sin,cos,pi,radians
BONES=('root','spin','torso','head','armR','armL','foreR','foreL','legR','legL','shinR','shinL');I={b:i for i,b in enumerate(BONES)}
def _elastic(x):return 0. if x<=0 else 1. if x>=1 else 2**(-10*x)*sin((x*10-.75)*2*pi/3)+1
def _bounce(x):
    for a,b,c in ((1/2.75,0,0),(2/2.75,1.5,.75),(2.5/2.75,2.25,.9375),(9,2.625,.984375)):
        if x<a:return 7.5625*(x-b/2.75)**2+c
EASE=dict(linear=lambda x:x,smooth=lambda x:x*x*(3-2*x),smoother=lambda x:x**3*(x*(6*x-15)+10),inQuad=lambda x:x*x,outQuad=lambda x:1-(1-x)**2,inCubic=lambda x:x**3,outCubic=lambda x:1-(1-x)**3,inOutCubic=lambda x:4*x**3 if x<.5 else 1-(2-2*x)**3/2,
 inQuart=lambda x:x**4,outQuart=lambda x:1-(1-x)**4,inExpo=lambda x:0. if x<=0 else 2**(10*x-10),outExpo=lambda x:1. if x>=1 else 1-2**(-10*x),outBack=lambda x:1+2.70158*(x-1)**3+1.70158*(x-1)**2,inBack=lambda x:2.70158*x**3-1.70158*x*x,elastic=_elastic,bounce=_bounce,hold=lambda x:0.,snap=lambda x:1-(1-min(1,x*1.6))**4)
def track(keys,t,step=False):
    for (t0,*a),(t1,*b) in zip(keys,keys[1:]):
        if t<t1:
            x=max(0,min(1,(t-t0)/(t1-t0)));w=0 if step else x*x*(3-2*x);return np.array(a)+(np.array(b)-a)*w
    return np.array(keys[-1][1:])
def rotation(x=0,y=0,z=0):
    cx,sx,cy,sy,cz,sz=cos(x),sin(x),cos(y),sin(y),cos(z),sin(z)
    return np.array([[cy*cz,-cy*sz*cx+sy*sx,cy*sz*sx+sy*cx],[sz,cz*cx,-cz*sx],[-sy*cz,sy*sz*cx+cy*sx,-sy*sz*sx+cy*cx]])
def turn(v):return rotation(*np.radians(v))

# ------------------------------------------------------------------ poses
def P(root=(0,0,0),spin=(0,0,0),torso=(0,0,0),head=(0,0,0),a=None,aR=None,aL=None,f=None,fR=0,fL=0,l=None,lR=(0,0,0),lL=(0,0,0),s=None,sR=0,sL=0):
    # Past horizontal the abduction axis flips, so outward stays outward for raised arms.
    out=lambda v:(v[0],v[1],v[2]*max(-1.,min(1.,(v[0]+90)/20)))
    m=np.zeros((12,3));m[0]=root;m[1]=spin;m[2]=torso;m[3]=head
    if a is not None:a=out(a);m[4]=(a[0],-a[1],-a[2]);m[5]=a
    if aR is not None:m[4]=out(aR)
    if aL is not None:m[5]=out(aL)
    m[6,0]=-(fR if f is None else f);m[7,0]=-(fL if f is None else f)
    if l is not None:m[8]=(l[0],-l[1],-l[2]);m[9]=l
    else:m[8]=lR;m[9]=lL
    m[10,0]=sR if s is None else s;m[11,0]=sL if s is None else s;return m
CLIPS={}
class Clip:
    def __init__(c,name,frames,loop,fn,tags,about):c.name=name;c.frames=frames;c.loop=loop;c.fn=fn;c.tags=tags;c.about=about
def cycle(name,frames,tags,about=''):
    def deco(fn):CLIPS[name]=Clip(name,frames,True,lambda u:fn(sin(2*pi*u),cos(2*pi*u),u),tags,about);return fn
    return deco
def keys(name,frames,tags,about,*rows):
    rows=[(r[0],r[1],r[2] if len(r)>2 else 'smooth') for r in rows]
    def fn(u):
        for (a,x,_),(b,y,e) in zip(rows,rows[1:]):
            if u<b:return x+(y-x)*EASE[e]((u-a)/(b-a))
        return rows[-1][1]
    CLIPS[name]=Clip(name,frames,False,fn,tags,about)
R=lambda *v:(v[0],v[1],v[2])
REST=P(a=(0,0,4),f=7)

# ---- locomotion
@cycle('idle',64,'rest','Breathing stand')
def _(S,C,u):return P(torso=(1.4+1.1*S,0,0),head=(-1-.9*S,4*sin(2*pi*u+1),0),a=(1.5*S,0,4.5+1.4*S),f=8+2.5*S,lR=(0,0,-1.5),lL=(0,0,1.5))
@cycle('walk',24,'move','Relaxed walk')
def _(S,C,u):return P(torso=(3,6*S,0),head=(-2,-5*S,0),aR=(24*S,0,-4),aL=(-24*S,0,4),fR=12+9*max(0,-S),fL=12+9*max(0,S),lR=(-29*S,0,0),lL=(29*S,0,0),sR=6+34*max(0,C),sL=6+34*max(0,-C))
@cycle('run',16,'move','Full run with flight phase')
def _(S,C,u):return P(root=(0,.10*abs(C),0),torso=(14,11*S,0),head=(-10,-9*S,0),aR=(54*S,0,-7),aL=(-54*S,0,7),f=82,lR=(-50*S-6,0,0),lL=(50*S-6,0,0),sR=16+78*max(0,C),sL=16+78*max(0,-C))
@cycle('sprint',13,'move','Head-down dash with trailing arms')
def _(S,C,u):return P(root=(0,.12*abs(C),0),torso=(38,6*S,0),head=(-32,-5*S,0),aR=(66+5*C,0,-15),aL=(66-5*C,0,15),f=5,lR=(-62*S-10,0,0),lL=(62*S-10,0,0),sR=18+88*max(0,C),sL=18+88*max(0,-C))
@cycle('sneak',32,'move','Low creeping steps')
def _(S,C,u):return P(torso=(33,5*S,0),head=(-26,8*S,0),a=(-38,0,14),f=58,lR=(-20*S-32,0,-3),lL=(20*S-32,0,3),sR=54+22*max(0,C),sL=54+22*max(0,-C))
@cycle('strut',26,'move','Confident swagger')
def _(S,C,u):return P(torso=(-5,10*S,4*C),head=(4,-10*S,-4*C),aR=(34*S,0,-11),aL=(-34*S,0,11),f=26,lR=(-26*S,0,0),lL=(26*S,0,0),sR=5+40*max(0,C),sL=5+40*max(0,-C))
@cycle('moonwalk',28,'move','Backwards glide')
def _(S,C,u):return P(torso=(4,5*S,0),head=(8,0,0),aR=(-20*S-8,0,-9),aL=(20*S-8,0,9),f=30,lR=(18*S,0,0),lL=(-18*S,0,0),sR=36*max(0,S),sL=36*max(0,-S))
@cycle('swim',26,'move','Front crawl')
def _(S,C,u):return P(root=(0,.35+.05*S,0),spin=(76,0,6*S),head=(-48,8*S,0),aR=(-180-85*S,0,-10-12*C),aL=(-180+85*S,0,10-12*C),fR=18+24*max(0,C),fL=18+24*max(0,-C),lR=(18*sin(6*pi*u),0,0),lL=(-18*sin(6*pi*u),0,0),s=12)
@cycle('fly',36,'move','Arms-forward flight')
def _(S,C,u):return P(root=(0,.7+.06*S,0),spin=(72,0,5*S),head=(-55,0,0),aR=(-176,0,-6),aL=(14,0,9),fR=4,fL=12,lR=(8+3*S,0,-2),lL=(3-3*S,0,2),sR=10,sL=24)
@cycle('hover',48,'move','Weightless hover')
def _(S,C,u):return P(root=(0,.72+.09*S,0),torso=(-3+2*S,0,0),head=(5,0,0),a=(-6,0,33+6*S),f=20+5*C,lR=(-9+4*S,0,-3),lL=(6-3*S,0,3),sR=26,sL=14+5*C)
@cycle('fall',18,'move','Flailing drop')
def _(S,C,u):return P(root=(0,.5,0),torso=(12,0,6*S),aR=(-150+34*S,0,-40),aL=(-150-34*S,0,40),f=28,lR=(-22+18*C,0,-8),lL=(12-18*C,0,8),sR=42,sL=30)
@cycle('climb',26,'move','Ladder climb')
def _(S,C,u):return P(torso=(4,0,3*S),head=(-22,0,0),aR=(-138-30*S,0,-3),aL=(-138+30*S,0,3),fR=44+26*S,fL=44-26*S,lR=(-36+28*S,0,0),lL=(-36-28*S,0,0),sR=50-22*S,sL=50+22*S)
crouch=P(torso=(24,0,0),head=(-16,0,0),a=(34,0,10),f=18,l=(-44,0,3),s=76)
keys('jump',26,'move','Vertical leap',(0,REST),(.2,crouch),(.32,P(root=(0,.25,0),torso=(-6,0,0),a=(-150,0,14),f=8,l=(8,0,2),s=6),'outQuad'),(.52,P(root=(0,1.35,0),torso=(4,0,0),a=(-120,0,32),f=16,l=(-26,0,3),s=46),'outQuad'),(.8,P(root=(0,.02,0),torso=(12,0,0),a=(-40,0,38),f=14,l=(-12,0,3),s=18),'inQuad'),(.88,crouch,'outQuad'),(1,REST))
def flip(name,axis,sign,about):
    v=lambda d:tuple(sign*d if i==axis else 0 for i in range(3));tuck=dict(torso=(26,0,0),head=(14,0,0),a=(-62,0,6),f=66,l=(-96,0,4),s=112)
    keys(name,30,'move',about,(0,REST),(.18,crouch),(.3,P(root=(0,.5,0),spin=v(14),a=(-165,0,8),f=6,l=(6,0,2),s=4),'outQuad'),(.5,P(root=(0,1.45,0),spin=v(168),**tuck),'outQuad'),(.68,P(root=(0,1.0,0),spin=v(306),**tuck),'linear'),(.8,P(root=(0,.05,0),spin=v(360),torso=(10,0,0),a=(-70,0,34),f=16,l=(-16,0,4),s=26),'inQuad'),(.88,P(spin=v(360),torso=(22,0,0),a=(-48,0,40),f=20,l=(-42,0,5),s=72),'outQuad'),(1,P(spin=v(360),a=(0,0,4),f=7)))
flip('backflip',0,-1,'Tucked backflip');flip('frontflip',0,1,'Tucked frontflip');flip('sideflip',2,1,'Aerial side flip')
keys('cartwheel',28,'move','Hands-down cartwheel',(0,REST),(.16,P(spin=(0,0,18),a=(-172,0,16),f=4,lR=(0,0,-22),lL=(0,0,8))),(.8,P(spin=(0,0,342),a=(-176,0,14),f=4,l=(0,0,36)),'linear'),(1,P(spin=(0,0,360),a=(0,0,4),f=7)))
keys('roll',22,'move','Shoulder roll',(0,REST),(.15,crouch),(.8,P(root=(0,-.38,0),spin=(350,0,0),torso=(42,0,0),head=(30,0,0),a=(-70,0,4),f=78,l=(-112,0,3),s=126),'linear'),(1,P(spin=(360,0,0),a=(0,0,4),f=7),'outQuad'))
keys('land',16,'move','Three-point landing',(0,P(root=(0,.6,0),a=(-140,0,30),l=(-8,0,3),s=14)),(.22,P(torso=(46,-14,0),head=(-30,8,0),aR=(-58,0,-6),aL=(62,0,34),fR=2,fL=20,lR=(-96,0,-12),lL=(-12,0,20),sR=112,sL=78),'inQuad'),(.62,P(torso=(44,-14,0),head=(-34,8,0),aR=(-56,0,-6),aL=(58,0,30),fR=2,fL=20,lR=(-94,0,-12),lL=(-12,0,20),sR=112,sL=78)),(1,REST))

# ---- combat
guard=P(torso=(8,-22,0),head=(-4,20,0),aR=(-44,0,-10),aL=(-62,0,10),fR=74,fL=78,lR=(14,0,-7),lL=(-20,0,7),sR=14,sL=22)
keys('guard',20,'fight','Fighting stance',(0,REST),(.5,guard),(1,guard))
keys('jab_cross',24,'fight','One-two punch',(0,guard),(.16,P(torso=(10,24,0),head=(-4,-20,0),aR=(-46,0,-8),aL=(-92,-8,2),fR=88,fL=2,lR=(18,0,-7),lL=(-24,0,7),sR=14,sL=28),'outExpo'),(.32,guard),(.5,P(torso=(12,-46,0),head=(-4,42,0),aR=(-94,34,-2),aL=(-50,0,8),fR=2,fL=92,lR=(24,0,-7),lL=(-28,0,7),sR=8,sL=32),'outExpo'),(.72,P(torso=(12,38,0),head=(-4,-34,0),aR=(-94,6,-2),aL=(-50,0,8),fR=2,fL=92,lR=(24,0,-7),lL=(-28,0,7),sR=8,sL=32),'outExpo'),(1,guard))
keys('uppercut',22,'fight','Rising uppercut',(0,guard),(.28,P(torso=(26,-34,0),head=(-16,30,0),aR=(30,0,-8),aL=(-56,0,8),fR=78,fL=84,l=(-46,0,5),s=78)),(.46,P(root=(0,.75,0),torso=(-12,30,0),head=(-18,-12,0),aR=(-176,0,-4),aL=(-20,0,12),fR=34,fL=70,lR=(10,0,-3),lL=(-44,0,3),sR=22,sL=74),'outExpo'),(.7,P(root=(0,.55,0),torso=(-8,24,0),head=(-14,-10,0),aR=(-172,0,-4),aL=(-20,0,14),fR=30,fL=60,lR=(8,0,-3),lL=(-34,0,3),sR=22,sL=60)),(.86,crouch,'inQuad'),(1,guard))
keys('kick',20,'fight','Front snap kick',(0,guard),(.28,P(torso=(6,-8,0),aR=(-30,0,-20),aL=(-56,0,16),f=70,lR=(-92,0,-2),lL=(6,0,3),sR=104,sL=10)),(.46,P(torso=(-22,8,0),head=(14,0,0),aR=(18,0,-34),aL=(-50,0,28),f=54,lR=(-104,0,0),lL=(10,0,3),sR=2,sL=8),'outExpo'),(.68,P(torso=(4,-6,0),a=(-36,0,18),f=70,lR=(-86,0,-2),lL=(4,0,3),sR=98,sL=10)),(1,guard))
keys('spin_kick',28,'fight','Tornado kick',(0,guard),(.22,P(spin=(0,70,0),torso=(12,0,0),a=(-30,0,30),f=60,l=(-34,0,4),s=62)),(.5,P(root=(0,.65,0),spin=(0,250,0),torso=(-6,0,-26),head=(0,30,0),a=(-20,0,62),f=30,lR=(-88,0,-26),lL=(-18,0,6),sR=4,sL=70),'outQuad'),(.74,P(root=(0,.1,0),spin=(0,350,0),torso=(6,0,-8),a=(-30,0,44),f=40,lR=(-30,0,-14),lL=(-10,0,4),sR=16,sL=20)),(1,guard+P(spin=(0,360,0))))
wind=P(torso=(-6,-40,0),head=(0,34,0),aR=(-168,0,-26),aL=(-44,0,16),fR=56,fL=60,lR=(20,0,-8),lL=(-20,0,8),sR=16,sL=26)
cut=P(torso=(22,42,0),head=(-10,-30,0),aR=(-52,52,0),aL=(26,0,26),fR=6,fL=30,lR=(30,0,-8),lL=(-38,0,8),sR=12,sL=48)
keys('slash',20,'fight blade','Diagonal cut',(0,guard),(.34,wind),(.52,cut,'outExpo'),(.74,cut),(1,guard))
rise=P(torso=(-10,-34,0),head=(-4,26,0),aR=(-150,-46,-20),aL=(-30,0,30),fR=8,fL=40,lR=(-18,0,-8),lL=(18,0,8),sR=22,sL=18)
keys('rising_slash',20,'fight blade','Low to high cut',(0,guard),(.32,P(torso=(28,44,0),head=(-16,-34,0),aR=(-18,58,0),aL=(20,0,24),fR=16,fL=40,l=(-40,0,6),s=66)),(.52,rise,'outExpo'),(.74,rise),(1,guard))
keys('sword_combo',58,'fight blade','Three cuts and a spinning finisher',(0,guard),(.10,wind),(.17,cut,'outExpo'),(.25,cut),(.33,rise,'outExpo'),(.40,rise),(.47,P(spin=(0,-60,0),torso=(12,-40,0),aR=(-84,-64,0),aL=(-50,0,20),fR=20,fL=60,l=(-34,0,7),s=58)),(.60,P(root=(0,.28,0),spin=(0,300,0),torso=(10,20,0),aR=(-88,20,0),aL=(10,0,66),fR=2,fL=12,lR=(18,0,-10),lL=(-40,0,8),sR=40,sL=44),'outQuad'),(.70,P(root=(0,.9,0),spin=(0,360,0),torso=(-20,0,0),head=(12,0,0),aR=(-196,0,-8),aL=(-186,0,8),f=34,l=(-20,0,4),s=70),'outQuad'),(.80,P(spin=(0,360,0),torso=(48,0,0),head=(-34,0,0),aR=(-44,8,0),aL=(-44,-8,0),f=4,lR=(26,0,-6),lL=(-70,0,6),sR=52,sL=92),'inQuart'),(.92,P(spin=(0,360,0),torso=(46,0,0),head=(-36,0,0),aR=(-42,8,0),aL=(-42,-8,0),f=4,lR=(26,0,-6),lL=(-70,0,6),sR=52,sL=92)),(1,guard+P(spin=(0,360,0))))
keys('overhead_slam',34,'fight blade','Leaping two-hand slam',(0,guard),(.2,crouch),(.42,P(root=(0,1.7,0),torso=(-24,0,0),head=(18,0,0),aR=(-200,0,-6),aL=(-200,0,6),f=40,l=(-30,0,5),s=92),'outQuad'),(.54,P(root=(0,1.62,0),torso=(-26,0,0),head=(20,0,0),aR=(-204,0,-6),aL=(-204,0,6),f=44,l=(-32,0,5),s=96)),(.64,P(torso=(52,0,0),head=(-34,0,0),aR=(-40,6,0),aL=(-40,-6,0),f=3,lR=(22,0,-8),lL=(-74,0,8),sR=56,sL=96),'inQuart'),(.86,P(torso=(50,0,0),head=(-36,0,0),aR=(-38,6,0),aL=(-38,-6,0),f=3,lR=(22,0,-8),lL=(-74,0,8),sR=56,sL=96)),(1,guard))
keys('block',22,'fight','Raised guard with recoil',(0,guard),(.25,P(torso=(12,-14,0),aR=(-104,46,0),aL=(-98,-34,0),fR=62,fL=74,l=(-26,0,6),s=44),'outQuad'),(.45,P(root=(0,0,-.12),torso=(-8,-14,0),aR=(-112,46,0),aL=(-106,-34,0),fR=72,fL=84,l=(-30,0,6),s=50),'outExpo'),(.75,P(torso=(12,-14,0),aR=(-104,46,0),aL=(-98,-34,0),fR=62,fL=74,l=(-26,0,6),s=44)),(1,guard))
keys('bow_shot',34,'fight','Draw and release',(0,REST),(.25,P(torso=(0,-64,0),head=(0,60,0),aL=(-92,64,0),aR=(-86,20,0),fL=2,fR=60,lR=(8,0,-10),lL=(-8,0,10))),(.6,P(torso=(0,-68,0),head=(0,64,0),aL=(-92,68,0),aR=(-88,-34,0),fL=2,fR=132,lR=(8,0,-10),lL=(-8,0,10))),(.66,P(torso=(0,-62,0),head=(0,60,0),aL=(-96,64,0),aR=(-80,-74,0),fL=2,fR=60,lR=(8,0,-10),lL=(-8,0,10)),'outExpo'),(1,REST))
keys('throw',24,'fight','Overarm throw',(0,REST),(.35,P(torso=(-14,-46,0),head=(4,40,0),aR=(-150,0,-46),aL=(-80,0,10),fR=84,fL=10,lR=(16,0,-4),lL=(-34,0,4),sR=20,sL=30)),(.52,P(torso=(30,36,0),head=(-18,-28,0),aR=(-70,18,0),aL=(30,0,20),fR=4,fL=20,lR=(32,0,-4),lL=(-34,0,4),sR=20,sL=40),'outExpo'),(1,REST))
@cycle('charge',14,'magic','Power build-up, trembling')
def _(S,C,u):return P(root=(0,.012*S,0),torso=(-6+1.4*S,0,1.2*C),head=(-12+1.5*C,0,0),a=(16,0,34+2*S),f=74+3*C,l=(-26,0,13),s=42)
keys('cast',34,'magic','Two-hand cast',(0,REST),(.34,P(torso=(-10,-18,0),head=(2,14,0),a=(-40,0,30),f=108,l=(-14,0,7),s=24)),(.5,P(torso=(16,0,0),head=(-10,0,0),a=(-92,-10,2),f=4,lR=(26,0,-6),lL=(-32,0,6),sR=14,sL=40),'outExpo'),(.82,P(torso=(12,0,0),head=(-8,0,0),a=(-94,-10,3),f=6,lR=(24,0,-6),lL=(-30,0,6),sR=14,sL=38)),(1,REST))
keys('raise',44,'magic','Summon with raised arms',(0,REST),(.3,P(torso=(18,0,0),head=(18,0,0),a=(-24,0,18),f=44,l=(-20,0,5),s=36)),(.62,P(root=(0,.35,0),torso=(-14,0,0),head=(-24,0,0),a=(-164,0,34),f=14,l=(6,0,4),s=14),'outCubic'),(.9,P(root=(0,.42,0),torso=(-14,0,0),head=(-26,0,0),a=(-166,0,36),f=12,l=(8,0,4),s=18)),(1,REST))
keys('ray',50,'magic','Cupped-hands beam attack',(0,REST),(.16,P(torso=(10,-52,0),head=(-6,48,0),aR=(-20,24,-6),aL=(-58,-62,0),fR=84,fL=70,lR=(12,0,-13),lL=(-26,0,13),sR=34,sL=42)),(.44,P(torso=(12,-56,0),head=(-8,52,0),aR=(-16,24,-6),aL=(-56,-64,0),fR=88,fL=74,lR=(12,0,-13),lL=(-28,0,13),sR=36,sL=46)),(.52,P(torso=(14,0,0),head=(-8,0,0),a=(-90,-14,0),f=3,lR=(34,0,-10),lL=(-36,0,10),sR=10,sL=46),'outExpo'),(.88,P(root=(0,0,-.10),torso=(8,0,0),head=(-4,0,0),a=(-92,-14,0),f=8,lR=(34,0,-10),lL=(-34,0,10),sR=10,sL=44)),(1,REST))
keys('ground_pound',32,'magic fight','Leap and fist-slam',(0,REST),(.18,crouch),(.42,P(root=(0,1.9,0),torso=(-22,-20,0),head=(16,14,0),aR=(-190,0,-14),aL=(-40,0,46),fR=58,fL=20,l=(-40,0,5),s=98),'outQuad'),(.52,P(root=(0,1.85,0),torso=(-24,-22,0),head=(18,16,0),aR=(-196,0,-14),aL=(-40,0,46),fR=62,fL=20,l=(-42,0,5),s=100)),(.62,P(torso=(54,10,0),head=(-30,-6,0),aR=(-52,6,0),aL=(56,0,40),fR=1,fL=16,lR=(-14,0,-10),lL=(-90,0,12),sR=88,sL=108),'inQuart'),(.88,P(torso=(52,10,0),head=(-34,-6,0),aR=(-50,6,0),aL=(54,0,38),fR=1,fL=16,lR=(-14,0,-10),lL=(-90,0,12),sR=88,sL=108)),(1,REST))
keys('hit',14,'fight','Flinch',(0,REST),(.25,P(root=(0,0,-.16),torso=(-24,18,0),head=(-20,16,0),a=(-46,0,34),f=30,lR=(16,0,-4),lL=(-14,0,4),sL=18),'outExpo'),(1,REST))
keys('knockdown',40,'fight','Thrown onto the back and up again',(0,REST),(.16,P(root=(0,.55,-.5),spin=(-46,0,0),a=(-84,0,40),f=14,l=(-46,0,6),s=20),'outQuad'),(.34,P(root=(0,-.68,-1.3),spin=(-90,0,0),a=(-24,0,58),f=8,l=(-8,0,8),s=12),'inQuad'),(.58,P(root=(0,-.68,-1.3),spin=(-90,0,0),head=(18,0,0),a=(-10,0,44),f=14,l=(-6,0,8),s=12)),(.8,P(root=(0,0,-1.0),torso=(38,0,0),a=(-40,0,16),f=20,lR=(-94,0,-6),lL=(-24,0,8),sR=106,sL=92)),(1,P(root=(0,0,-1.),a=(0,0,4),f=7)))
keys('death',36,'fight','Kneel and collapse',(0,REST),(.2,P(torso=(20,0,0),head=(28,0,0),aR=(-46,30,0),aL=(-10,0,10),fR=96,l=(-22,0,2),s=44)),(.42,P(torso=(12,0,0),head=(34,0,0),aR=(-40,30,0),aL=(4,0,8),fR=96,l=(-8,0,3),s=94)),(.5,P(torso=(14,0,0),head=(36,0,0),aR=(-36,30,0),aL=(4,0,8),fR=90,l=(-8,0,3),s=94)),(.72,P(root=(0,-.68,.4),spin=(88,0,8),head=(-8,34,0),a=(-160,0,28),f=22,l=(2,0,6),s=6),'inQuad'),(1,P(root=(0,-.68,.4),spin=(88,0,8),head=(-6,36,0),a=(-160,0,28),f=22,l=(2,0,6),s=6)))

# ---- emotes
@cycle('wave',22,'emote','Friendly wave')
def _(S,C,u):return P(torso=(0,0,-3),head=(-2,0,7+2*S),aR=(-168,0,-26-6*S),aL=(2,0,6),fR=24+20*S,fL=10)
keys('salute',34,'emote','Crisp salute',(0,REST),(.2,P(torso=(-3,0,0),aR=(-104,52,-34),aL=(0,0,2),fR=128),'outBack'),(.78,P(torso=(-3,0,0),aR=(-104,52,-34),aL=(0,0,2),fR=128)),(1,REST,'outQuad'))
@cycle('clap',12,'emote','Applause')
def _(S,C,u):return P(torso=(4+2*S,0,0),head=(-3,0,0),a=(-72,-22-15*S,0),f=62)
keys('point',36,'emote','Point ahead',(0,REST),(.25,P(torso=(4,20,0),head=(-2,-16,0),aR=(-92,-14,0),aL=(4,0,14),fL=44,lR=(10,0,-5),lL=(-12,0,5)),'outBack'),(.8,P(torso=(4,20,0),head=(-2,-16,0),aR=(-92,-14,0),aL=(4,0,14),fL=44,lR=(10,0,-5),lL=(-12,0,5))),(1,REST))
keys('bow',40,'emote','Formal bow',(0,REST),(.35,P(torso=(52,0,0),head=(18,0,0),aR=(-24,46,0),aL=(28,0,8),fR=92,fL=10)),(.65,P(torso=(52,0,0),head=(18,0,0),aR=(-24,46,0),aL=(28,0,8),fR=92,fL=10)),(1,REST))
@cycle('nod',18,'emote','Yes')
def _(S,C,u):return P(head=(9+13*S,0,0),a=(0,0,5),f=8)
@cycle('shake_head',18,'emote','No')
def _(S,C,u):return P(head=(4,26*S,0),torso=(0,4*S,0),a=(0,0,5),f=8)
keys('shrug',30,'emote','No idea',(0,REST),(.28,P(head=(-4,0,12),a=(-26,0,32),f=96),'outBack'),(.7,P(head=(-4,0,14),a=(-28,0,34),f=98)),(1,REST))
keys('facepalm',42,'emote','Disappointment',(0,REST),(.24,P(torso=(14,0,0),head=(26,0,0),aR=(-116,40,0),fR=122,aL=(6,0,4),fL=6),'outBack'),(.6,P(torso=(16,0,0),head=(28,7,0),aR=(-116,40,0),fR=122,aL=(6,0,4),fL=6)),(.8,P(torso=(16,0,0),head=(28,-7,0),aR=(-116,40,0),fR=122,aL=(6,0,4),fL=6)),(1,REST))
@cycle('think',60,'emote','Chin in hand')
def _(S,C,u):return P(torso=(5,8,0),head=(8+2*S,-6+4*C,7),aR=(-62,34,0),aL=(-46,-48,0),fR=126,fL=84,lR=(0,0,-3),lL=(0,0,3))
@cycle('laugh',10,'emote','Belly laugh')
def _(S,C,u):return P(torso=(-14+5*S,0,0),head=(-20+4*S,0,0),a=(-34,-30,0),f=88+4*S,l=(-8,0,4),s=14)
@cycle('cheer',18,'emote','Jumping cheer')
def _(S,C,u):return P(root=(0,.34*max(0,S),0),torso=(-4,0,0),head=(-12,0,0),a=(-166+12*C,0,24),f=22-14*S,l=(-8-8*C,0,5),s=14+22*max(0,-S))
keys('victory',46,'emote','Fist-pump finish',(0,REST),(.2,P(torso=(20,-16,0),head=(10,10,0),aR=(-30,0,-6),aL=(-20,0,8),fR=112,fL=60,l=(-26,0,6),s=48)),(.36,P(root=(0,.18,0),torso=(-12,8,0),head=(-22,0,0),aR=(-178,0,-6),aL=(-8,0,30),fR=10,fL=96,lR=(6,0,-5),lL=(-8,0,5)),'outBack'),(.86,P(torso=(-12,8,0),head=(-20,0,0),aR=(-178,0,-6),aL=(-8,0,30),fR=10,fL=96,lR=(6,0,-9),lL=(-4,0,9))),(1,REST))
@cycle('flex',40,'emote','Double biceps')
def _(S,C,u):return P(torso=(-5,14*S,0),head=(0,-24*S,0),a=(-6,0,84),f=112+8*C,lR=(6,0,-8),lL=(-6,0,8))
@cycle('beckon',16,'emote','Come at me')
def _(S,C,u):return P(torso=(-3,-14,0),head=(-4,12,0),aR=(-82,0,0),aL=(0,0,8),fR=34+30*S,fL=10,lR=(6,0,-6),lL=(-8,0,6))

# ---- dance
@cycle('groove',24,'dance','Two-step bounce')
def _(S,C,u):return P(root=(.10*S,0,0),torso=(4,14*S,7*S),head=(6*abs(C),-10*S,-6*S),aR=(-44-26*S,0,-14),aL=(-44+26*S,0,14),f=76,lR=(-12-10*C,0,-6),lL=(-12+10*C,0,6),s=30+14*abs(S))
@cycle('floss',12,'dance','Arms and hips in opposition')
def _(S,C,u):return P(root=(.12*S,0,0),torso=(0,0,11*S),head=(0,0,-11*S),aR=(26*C,0,-34*S+6),aL=(26*C,0,-34*S-6),f=3,lR=(-4,0,-9*S-3),lL=(-4,0,-9*S+3),s=9)
@cycle('twist',20,'dance','Low twist')
def _(S,C,u):return P(torso=(12,38*S,0),head=(-8,-30*S,0),aR=(-58,18*S,-12),aL=(-58,18*S,12),f=66,lR=(-38,24*S,-9),lL=(-38,24*S,9),s=62+8*C)
@cycle('headbang',10,'dance','Metal')
def _(S,C,u):return P(torso=(18+13*S,0,0),head=(20+30*S,0,0),aR=(-54,14,0),aL=(-20,-26,0),fR=88+14*S,fL=88,lR=(-18,0,-11),lL=(-18,0,11),s=34)
keys('dab',22,'dance','Dab',(0,REST),(.32,P(torso=(12,16,14),head=(34,34,0),aR=(-124,56,0),aL=(-14,0,106),fR=92,fL=2,lR=(4,0,-9),lL=(-8,0,10)),'outBack'),(.75,P(torso=(12,16,14),head=(34,34,0),aR=(-124,56,0),aL=(-14,0,106),fR=92,fL=2,lR=(4,0,-9),lL=(-8,0,10))),(1,REST))
@cycle('shuffle',16,'dance','Running man')
def _(S,C,u):return P(root=(0,.07*abs(S),0),torso=(9,0,0),head=(-5,0,0),aR=(-46+34*S,0,-9),aL=(-46-34*S,0,9),f=78,lR=(-42*max(0,S)+20*max(0,-S),0,0),lL=(-42*max(0,-S)+20*max(0,S),0,0),sR=70*max(0,S)+8,sL=70*max(0,-S)+8)
@cycle('robot',48,'dance','Locked mechanical moves')
def _(S,C,u):
    k=int(u*8)%8;q=[(0,90,0),(30,90,90),(-30,0,90),(0,90,90),(25,0,0),(-25,90,0),(0,0,90),(15,90,45)][k];return P(torso=(0,q[0],0),head=(0,-q[0]*1.4,0),aR=(-q[1],0,-6),aL=(-q[2],0,6),f=90,lR=(0,0,-4),lL=(0,0,4),s=6*(k%2))
@cycle('spin_dance',30,'dance','Pirouettes')
def _(S,C,u):return P(root=(0,.06*abs(S),0),spin=(0,360*u,0),torso=(0,0,5),head=(-6,0,0),aR=(-172,0,-14),aL=(-20,0,74),fR=20,fL=20,lR=(0,0,-2),lL=(-46,22,6),sL=92)
@cycle('disco',24,'dance','Point high, point low')
def _(S,C,u):return P(root=(.05*S,0,0),torso=(0,12*S,-7*S),head=(-6,14*S,0),aR=(-104-58*S,22-22*S,-22),aL=(-12,0,24),fR=6,fL=92,lR=(-6,0,-9),lL=(-10-10*max(0,-S),0,9),sR=10,sL=22+18*max(0,-S))
@cycle('wobble',14,'dance','Loose-limbed wobble')
def _(S,C,u):return P(torso=(5*C,0,16*S),head=(0,0,-24*S),aR=(-110+26*C,0,-54+22*S),aL=(-110-26*C,0,54+22*S),f=34+22*C,lR=(-14,0,-9+7*S),lL=(-14,0,9+7*S),s=30)

# ---- rest
@cycle('sit',70,'rest','Sitting on the ground')
def _(S,C,u):return P(torso=(-10+1.2*S,0,0),head=(8,5*C,0),a=(26,0,16),f=4,lR=(-86,8,-5),lL=(-80,-6,5),sR=6,sL=26)
@cycle('meditate',80,'rest magic','Cross-legged, hands on knees')
def _(S,C,u):return P(root=(0,.10+.05*S,0),torso=(3+1.2*S,0,0),head=(9,0,0),a=(-34,0,24),f=34,l=(-82,52,8),s=112)
keys('kneel',30,'rest','Down on one knee',(0,REST),(.45,P(torso=(10,0,0),head=(12,0,0),aR=(-36,14,0),aL=(-8,0,8),fR=66,fL=14,lR=(-90,0,-5),lL=(-6,0,5),sR=90,sL=92)),(1,P(torso=(12,0,0),head=(14,0,0),aR=(-36,14,0),aL=(-8,0,8),fR=66,fL=14,lR=(-90,0,-5),lL=(-6,0,5),sR=90,sL=92)))
@cycle('sleep',90,'rest','Asleep on the back')
def _(S,C,u):return P(root=(0,-.68,0),spin=(-90,0,0),head=(6,24,0),torso=(1.5*S,0,0),aR=(-160,0,-24),aL=(-6,0,16),fR=110,fL=20+3*S,lR=(-4,0,-6),lL=(-24,0,6),sL=44)
@cycle('lean',60,'rest','Arms folded')
def _(S,C,u):return P(torso=(-4+S,0,0),head=(4,8*C,0),aR=(-58,50,0),aL=(-52,-50,0),f=94,lR=(-14,0,0),lL=(6,0,0),sR=20)


# ---- v6.0 pro cinematic Minecraft action clips (12)
keys('lightning_catch',30,'fight v6','Step forward and catch lightning in raised right hand',
 (0,guard),
 (.28,P(torso=(14,-18,0),head=(-10,16,0),aR=(-148,-12,-14),aL=(-48,18,12),fR=24,fL=72,lR=(-28,0,-6),lL=(18,0,6),sR=34,sL=18),'outQuad'),
 (.52,P(torso=(-10,22,0),head=(-24,-14,0),aR=(-164,8,-18),aL=(22,0,34),fR=12,fL=42,lR=(-38,0,-8),lL=(26,0,8),sR=44,sL=12),'outExpo'),
 (.80,P(torso=(-6,18,0),head=(-18,-12,0),aR=(-158,6,-16),aL=(18,0,28),fR=18,fL=48,lR=(-32,0,-7),lL=(22,0,7),sR=38,sL=14)),
 (1,P(torso=(8,10,0),head=(-6,-8,0),aR=(-110,4,-12),aL=(-32,0,18),fR=28,fL=62,lR=(-22,0,-6),lL=(16,0,6),sR=24,sL=14)))

keys('hero_landing',26,'move fight v6','Superhero three-point slam landing with recoil rise',
 (0,P(root=(0,1.2,0),torso=(10,0,0),aR=(-150,0,-22),aL=(-140,0,26),f=18,l=(-18,0,4),s=26)),
 (.28,P(root=(0,-.05,0),torso=(52,-18,0),head=(-38,14,0),aR=(-64,12,-4),aL=(72,0,44),fR=4,fL=26,lR=(-102,0,-14),lL=(-16,0,22),sR=118,sL=86),'inExpo'),
 (.68,P(torso=(48,-16,0),head=(-40,12,0),aR=(-62,10,-4),aL=(66,0,38),fR=6,fL=24,lR=(-98,0,-12),lL=(-14,0,20),sR=114,sL=84)),
 (1,guard,'outCubic'))

keys('power_burst',32,'magic fight v6','Draw energy inward then erupt outward in a shockwave',
 (0,guard),
 (.32,P(torso=(26,0,0),head=(16,0,0),a=(-52,38,10),f=98,l=(-38,0,8),s=68),'inQuad'),
 (.50,P(root=(0,.38,0),torso=(-24,0,0),head=(-32,0,0),a=(-18,0,76),f=14,l=(16,0,18),s=12),'outExpo'),
 (.82,P(root=(0,.45,0),torso=(-18,0,0),head=(-26,0,0),a=(-24,0,68),f=18,l=(12,0,14),s=16)),
 (1,P(root=(0,.22,0),torso=(-6,0,0),head=(-8,0,0),a=(-12,0,38),f=22,l=(4,0,6),s=14)))

@cycle('wall_run',16,'move v6','Angled parkour wall sprint')
def _(S,C,u):return P(root=(0,.22+.08*abs(C),0),spin=(0,0,24),torso=(20,10*S,-10),head=(-12,-8*S,-12),aR=(48*S,0,-24),aL=(-48*S,0,28),f=72,lR=(-54*S-8,0,-10),lL=(54*S-8,0,10),sR=18+76*max(0,C),sL=18+76*max(0,-C))

keys('dash_strike',22,'fight blade v6','Low explosive dash into horizontal cleave',
 (0,guard),
 (.24,P(torso=(36,-44,0),head=(-26,38,0),aR=(48,0,-16),aL=(-58,20,14),fR=54,fL=72,lR=(-48,0,-8),lL=(34,0,8),sR=78,sL=24),'inQuad'),
 (.54,P(root=(0,.12,0),torso=(22,58,0),head=(-14,-44,0),aR=(-88,68,-10),aL=(36,0,36),fR=6,fL=24,lR=(32,0,-10),lL=(-46,0,10),sR=14,sL=64),'outExpo'),
 (1,guard,'outQuad'))

keys('deflect',18,'fight blade v6','Cross-guard blade parry with knockback absorption',
 (0,guard),
 (.26,P(torso=(-10,-32,0),head=(6,28,0),aR=(-102,48,-12),aL=(-78,-36,10),fR=52,fL=68,lR=(24,0,-8),lL=(-28,0,8),sR=22,sL=34),'outExpo'),
 (.62,P(torso=(-6,-24,0),head=(4,20,0),aR=(-96,42,-10),aL=(-72,-30,10),fR=48,fL=62,lR=(20,0,-8),lL=(-24,0,8),sR=18,sL=28)),
 (1,guard))

keys('stagger_back',20,'fight react v6','Heavy hit recoil and footing recovery',
 (0,REST),
 (.28,P(torso=(-28,-18,8),head=(-22,12,-10),aR=(-68,0,-44),aL=(-42,0,48),f=36,lR=(-18,0,-8),lL=(26,0,8),sR=28,sL=16),'outExpo'),
 (.68,P(torso=(-14,-8,4),head=(-10,6,-4),aR=(-38,0,-26),aL=(-24,0,28),f=44,lR=(-12,0,-6),lL=(18,0,6),sR=24,sL=18)),
 (1,guard))

keys('shockwave_brace',26,'react v6','Shield face with crossed arms against blast wind',
 (0,REST),
 (.25,P(torso=(22,-14,0),head=(10,16,-8),aR=(-118,46,-8),aL=(-106,-42,8),fR=88,fL=92,lR=(-34,0,-10),lL=(26,0,10),sR=52,sL=22),'outCubic'),
 (.76,P(torso=(26,-16,0),head=(12,18,-10),aR=(-122,48,-8),aL=(-110,-44,8),fR=92,fL=96,lR=(-38,0,-10),lL=(30,0,10),sR=56,sL=24)),
 (1,REST))

keys('sword_draw',24,'fight blade v6','Quick-draw iaido stance unsheathing blade',
 (0,REST),
 (.35,P(torso=(18,-36,0),head=(-10,32,0),aR=(-28,54,0),aL=(-36,-24,8),fR=84,fL=64,l=(-28,0,6),s=48),'inOutCubic'),
 (.62,P(torso=(8,44,0),head=(-4,-36,0),aR=(-84,-34,-36),aL=(22,0,24),fR=8,fL=34,lR=(20,0,-8),lL=(-32,0,8),sR=14,sL=38),'outExpo'),
 (1,guard))

keys('aerial_slam',30,'fight move v6','Leap skyward and drive weapon straight into ground',
 (0,guard),
 (.24,crouch),
 (.52,P(root=(0,1.45,0),torso=(-16,0,0),head=(-20,0,0),aR=(-176,0,-12),aL=(-164,0,14),fR=22,fL=28,l=(-32,0,6),s=58),'outQuad'),
 (.74,P(root=(0,-.04,0),torso=(48,14,0),head=(-26,-10,0),aR=(-52,24,-6),aL=(46,0,34),fR=10,fL=22,lR=(-88,0,-12),lL=(-18,0,14),sR=104,sL=64),'inExpo'),
 (1,guard,'outQuad'))

keys('recoil',16,'fight react v6','Sharp backward jolt from energy discharge',
 (0,guard),
 (.25,P(torso=(-22,12,0),head=(-16,-10,0),aR=(-124,0,-24),aL=(-20,0,38),fR=26,fL=42,lR=(-20,0,-6),lL=(24,0,6),sR=34,sL=16),'outExpo'),
 (1,guard,'outQuad'))

keys('relief_exhale',36,'rest react v6','Drop shoulders, tilt head gently and breathe out in relief',
 (0,P(torso=(10,0,0),head=(4,0,0),a=(-24,0,14),f=52,l=(-8,0,3),s=14)),
 (.45,P(torso=(-4,0,0),head=(-10,6,4),a=(4,0,7),f=14,l=(-2,0,2),s=6),'smooth'),
 (1,P(torso=(1,0,0),head=(-2,2,0),a=(0,0,4),f=8,l=(0,0,2),s=4),'smooth'))

# ------------------------------------------------------------------ evaluation
def smooth(x):x=max(0.,min(1.,x));return x*x*(3-2*x)
def blend(a,b,w):
    if w>=1:return b.copy()
    d=b-a;d[1:]=(d[1:]+180)%360-180;return a+d*w
def active(a,f):
    """Actor pose at frame f: layered clips, walk/wave tracks, then hand keyed bones."""
    m=CLIPS['idle'].fn((f/64+a.get('phase',0))%1)
    for c in a.get('clips',[]):
        k=CLIPS.get(c['clip'])
        if k is None:raise ValueError('Unknown clip '+c['clip']+'. Try python danger.py clips')
        t=(f-c.get('at',0))*c.get('speed',1)
        if t<0:continue
        span=c.get('length',None if k.loop else k.frames);x=t/k.frames;fade=c.get('blend',4)
        if span is not None and t>span+fade and not c.get('hold'):continue
        w=smooth((t+1e-6)/max(fade,1e-6)) if fade else 1.
        if span is not None and not c.get('hold') and t>span:w*=1-smooth((t-span)/max(fade,1e-6))
        q=k.fn((x+c.get('phase',0))%1 if k.loop else min(1,x))
        if c.get('mirror'):q=q.copy();q[[4,5,6,7,8,9,10,11]]=q[[5,4,7,6,9,8,11,10]];q[1:,1:]*=-1;q[0,0]*=-1
        m=blend(m,q,w*c.get('weight',1))
    for key,rows in a.get('bones',{}).items():
        n={'leftArm':'armL','rightArm':'armR','leftLeg':'legL','rightLeg':'legR'}.get(key,key)
        if n in I:m[I[n]]+=track(rows,f)
    for key,axis in (('headYaw',1),('headPitch',0)):
        if key in a:m[3,axis]+=track(a[key],f)[0]
    if 'walk' in a:m=blend(m,CLIPS['walk'].fn((f/19)%1),min(1,track(a['walk'],f)[0]))
    return m
def where(a,f):return track(a['position'],f)-np.array(a['position'][0][1:])
def skeleton(a,f,p=None,e=None,_no_ik=False):
    """World transforms for every bone (with v6.0 2-bone IK, Terrain Foot IK & Look-At)."""
    if a.get("_v7") is not None:
        import rig7
        return rig7.skeleton(a,f,p,e,not _no_ik)
    m=active(a,f);s=a.get('scale',1)/16;arm=3 if a.get('arms')=='slim' else 4;Y=rotation(y=radians(track(a.get('bodyYaw',[[0,0]]),f)[0]))
    LR,LL=turn(m[8]),turn(m[9]);KR,KL=LR@turn(m[10]),LL@turn(m[11]);low=0.
    for A,B in ((LR,KR),(LL,KL)):
        knee=A@[0,-6,0];low=min(low,min((knee+B@[x,-6,z])[1] for x in (-1.6,1.6) for z in (-2,2)),min((A@[0,-6,z])[1] for z in (-2,2)),-2)
    if a.get('plant',True):drop=-low-12
    else:drop=0
    base=track(a['position'],f)+Y@m[0]*a.get('scale',1)+[0,drop*s,0];R0=Y@turn(m[1]);c=base+np.array([0,13*s,0])
    at=lambda v:c+R0@((np.array(v,float)-[0,13,0])*s);hip=at([0,12,0]);T=R0@turn(m[2]);b={'body':(hip,R0),'torso':(hip,T),'head':(hip+T@[0,12*s,0],T@turn(m[3]))}
    for k,sx in (('R',-1),('L',1)):
        o=hip+T@(np.array([sx*(4+arm/2),10,0])*s);A=T@turn(m[I['arm'+k]]);e=o+A@[0,-4*s,0];B=A@turn(m[I['fore'+k]]);b['arm'+k]=(o,A);b['fore'+k]=(e,B);b['hand'+k]=(e+B@[0,-5*s,0],B);b['elbow'+k]=(e,A@turn(m[I['fore'+k]]/2))
        o=at([sx*2,12,0]);A=R0@(LR if k=='R' else LL);el=o+A@[0,-6*s,0];B=R0@(KR if k=='R' else KL);b['leg'+k]=(o,A);b['shin'+k]=(el,B);b['foot'+k]=(el+B@[0,-6*s,0],B);b['knee'+k]=(el,A@turn(m[I['shin'+k]]/2))
    if not _no_ik and (a.get('ik') or a.get('lookAt') or a.get('terrainIK')):
        import ik6
        ik6.apply(a,b,s,f,p,e)
    return b,s,m
def plain(center,half,M,tint,emit=0,gloss=0,group=0,rim=.6):return [*center,*half,*M.T.ravel(),0,0,1,1,1,0,0,-1,0,0,emit,group,*tint,0,0,rim,gloss,0,0]

# ------------------------------------------------------------------ items. Boxes in 1/16 block, grip at the origin, blade along +Y.
INK=(.022,.020,.026);STEEL=(.10,.10,.13);GOLD=(.85,.50,.10);WOOD=(.13,.06,.03);SNOWY=(.62,.80,.95)
def _blade(core,edge,grip,guard,tip=25,wide=1.7):
    return [(-.7,-3.4,-.7,.7,3,.7,grip,0,0),(-1,-4.6,-1,1,-3.4,1,core,1.6,0),(-4,3,-1,4,4.4,1,guard,0,.25),(-5,4,-.8,-3.4,6,.8,guard,0,.25),(3.4,4,-.8,5,6,.8,guard,0,.25),(-wide,4.4,-.32,-.55,tip-4,.32,edge,0,.35),(.55,4.4,-.32,wide,tip-4,.32,edge,0,.35),(-.55,4.4,-.4,.55,tip-2.5,.4,core,3.4,0),(-wide*.62,tip-4,-.3,wide*.62,tip-1.6,.3,edge,0,.35),(-.4,tip-2.4,-.28,.4,tip,.28,core,3.4,0)]
ITEMS={
 'rift_blade':(_blade((1,.018,.024),(.035,.032,.042),INK,(.06,.055,.07)),25),'frostfang':(_blade((.12,.75,1.2),SNOWY,(.05,.08,.13),(.30,.45,.62),26,2.1),26),
 'katana':([(-.55,-5,-.6,.55,3.4,.6,(.10,.012,.02),0,0),(-1.7,3.4,-1.7,1.7,4,1.7,GOLD,0,.3),(-.35,4,-.8,.35,14,.6,(.62,.64,.70),0,.5),(-.35,14,-.6,.35,24,.8,(.62,.64,.70),0,.5),(-.2,4,-1.0,.2,24,-.72,(1,.45,.62),3,0),(-.3,24,-.3,.3,26,.8,(.7,.72,.78),0,.5)],26),
 'void_staff':([(-.6,-15,-.6,.6,13,.6,(.05,.035,.08),0,.1),(-2.4,13,-.8,-1.2,17.5,.8,GOLD,0,.3),(1.2,13,-.8,2.4,17.5,.8,GOLD,0,.3),(-2.6,12,-1,2.6,13.2,1,GOLD,0,.3),(-1.35,14.4,-1.35,1.35,17.2,1.35,(.70,.16,1.3),7,0),(-.7,18.4,-.7,.7,19.8,.7,(.80,.30,1.4),7,0),(-1,-16,-1,1,-14.6,1,GOLD,0,.3)],17),
 'ember_hammer':([(-.7,-6,-.7,.7,13,.7,WOOD,0,0),(-5.5,12,-3,5.5,18,3,(.07,.06,.065),0,.15),(-5.8,13.4,-3.2,5.8,14.4,3.2,(1,.30,.03),5,0),(-5.8,15.8,-3.2,5.8,16.6,3.2,(1,.30,.03),5,0),(-1,-7,-1,1,-5.8,1,(.3,.2,.1),0,.2)],18),
 'trident':([(-.5,-12,-.5,.5,18,.5,(.05,.30,.30),0,.2),(-3.4,17,-.5,3.4,18.2,.5,(.08,.42,.42),0,.2),(-3.4,18,-.4,-2.6,24,.4,(.2,1,.95),1.6,.2),(2.6,18,-.4,3.4,24,.4,(.2,1,.95),1.6,.2),(-.5,18,-.5,.5,27,.5,(.2,1,.95),1.6,.2)],27),
 'lantern':([(-.3,-1,-.3,.3,6,.3,STEEL,0,0),(-2.2,6,-2.2,2.2,6.8,2.2,STEEL,0,.2),(-1.7,6.8,-1.7,1.7,11,1.7,(1,.55,.16),8,0),(-2.2,11,-2.2,2.2,11.8,2.2,STEEL,0,.2)],9),
 'pulse_blaster':([(-.8,-3,-1,.8,2,1,INK,0,0),(-1.1,1.4,-1.4,1.1,9,1.6,(.05,.055,.07),0,.3),(-.7,9,-.6,.7,13,.9,(.09,.10,.12),0,.3),(-1.2,3,-.2,1.2,8,.3,(.05,.9,1.1),5,0),(-.4,13,-.2,.4,13.4,.5,(.1,1,1.2),8,0)],13)}
def number(v,f):return float(track(v,f)[0]) if isinstance(v,(list,tuple)) else float(v)
def item_matrix(a,b,f,side='R'):
    """`wrist` turns the item in the hand: 74 points it ahead, 180 continues the line of the arm."""
    o,M=b['hand'+side];return o,M@rotation(x=radians(number(a.get('wrist',74),f)))
def held(a,b,s,f,group):
    out=[];power=number(a.get('charge_glow',1),f)
    for side,name in (a.get('hold') or {}).items():
        spec=ITEMS.get(name)
        if spec is None:raise ValueError('Unknown item '+name)
        o,M=item_matrix(a,b,f,'R' if side=='right' else 'L')
        for x0,y0,z0,x1,y1,z1,c,e,g in spec[0]:out.append(plain(o+M@(np.array([x0+x1,y0+y1,z0+z1])/2*s),np.array([x1-x0,y1-y0,z1-z0])/2*s,M,c,e*power,g,group,.8))
    return out
def reach(a,f,side='R'):
    """Grip and tip of the held item, or knuckles when empty. Blade trails sample this."""
    b,s,_=skeleton(a,f);name=(a.get('hold') or {}).get('right' if side=='R' else 'left')
    if not name:o,M=b['hand'+side];return o,o+M@[0,-3*s,0]
    o,M=item_matrix(a,b,f,side);return o+M@[0,5*s,0],o+M@[0,ITEMS[name][1]*s,0]
def cape(a,b,s,f,group):
    c=a['cape'];c=c if isinstance(c,dict) else {};hip,T=b['torso'];out=[];col=c.get('color',[.030,.024,.034]);trim=c.get('trim',[1,.05,.06]);n=6
    v=(track(a['position'],f+1)-track(a['position'],f-1))*12;ahead=T.T@v;push=c.get('wind',.25)*22+max(0,min(7,ahead[2]))*11+max(0,-v[1])*6;M=T@rotation(x=radians(-178+0));o=hip+T@(np.array([0,12.1,-2.35])*s);ang=5+push*.30;t=f/24
    for i in range(n):
        ang+=push*.17+sin(t*5.2-i*.85+a.get('phase',0))*(1.6+push*.10);R1=T@rotation(x=radians(min(ang,112)),z=radians(sin(t*3.1-i*.5)*1.6));L=3.1*s;e=o+R1@[0,-L,0];w=(4.1+.28*i)*s
        out.append(plain((o+e)/2,np.array([w,L/2+.12*s,.28*s]),R1,col,0,.02,group,.9))
        if i==n-1:out.append(plain(e+R1@[0,.5*s,0],np.array([w*1.01,.55*s,.36*s]),R1,trim,2.2,0,group,.5))
        if i==2:out.append(plain((o+e)/2+R1@[0,0,-.32*s],np.array([1.5*s,1.5*s,.10*s]),R1@rotation(z=radians(45)),trim,2.2,0,group,.5))
        o=e
    return out
def body(a,idx,f,p=None,e=None):
    if a.get('_v7') is not None:
        import rig7
        return rig7.body(a,idx,f,p,e)
    b,s,_=skeleton(a,f,p,e);arm=3 if a.get('arms')=='slim' else 4;old=bool(a.get('_legacy'));coat=a.get('layer',True) and not old;rows=[];rim=a.get('rim',1);tint=a.get('tint',[1,1,1]);glow=a.get('emit',0)
    def part(o,M,off,dims,uv,uv2,voff=0,head=False,mirror=False,foot=0,shrink=0):
        for k,w in enumerate((uv,uv2)):
            if w is None or (k and not coat and not(head and old)):continue
            g=(.5 if head else .26) if k else -shrink;rows.append([*(o+M@(np.array(off,float)*s)),*((np.array(dims)/2+g)*s),*M.T.ravel(),*w,*dims,k,head and not k,idx,mirror,voff,glow,idx,*tint,idx,foot and not k,rim,0,0,0])
    o,M=b['torso'];part(o,M,[0,6,0],[8,12,4],(16,16),(16,32));o,M=b['head'];part(o,M,[0,4,0],[8,8,8],(0,0),(32,0),0,True)
    for k in 'RL':
        left=k=='L' and not old;mir=k=='L' and old;A=(32,48) if left else (40,16);A2=(48,48) if left else (40,32);G=(16,48) if left else (0,16);G2=(0,48) if left else (0,32)
        o,M=b['arm'+k];part(o,M,[0,-1,0],[arm,6,4],A,A2,0,mirror=mir);o,M=b['fore'+k];part(o,M,[0,-3,0],[arm,6,4],A,A2,6,mirror=mir);o,M=b['elbow'+k];part(o,M,[0,0,0],[arm,4,4],A,None,4,mirror=mir,shrink=.03)
        o,M=b['leg'+k];part(o,M,[0,-3,0],[4,6,4],G,G2,0,mirror=mir,shrink=.01*(k=='L'));o,M=b['shin'+k];part(o,M,[0,-3,0],[4,6,4],G,G2,6,mirror=mir,foot=1,shrink=.01*(k=='L'));o,M=b['knee'+k];part(o,M,[0,0,0],[4,4,4],G,None,4,mirror=mir,shrink=.03)
    if a.get('hair') or a.get('cloth') or a.get('emotions') or a.get('blinkRate'):
        import cfx
        rows+=cfx.accessories(a,b,s,idx,f)
    if a.get('cape'):rows+=cape(a,b,s,f,200+idx)
    return rows+held(a,b,s,f,100+idx)+worn(a,b,s,f,400+idx)
def worn(a,b,s,f,group):
    """`wear`: list of names from items_plus.WEAR, attached to the head, the back or the feet."""
    from items_plus import WEAR
    out=[]
    for name in a.get('wear') or []:
        bone,motion,boxes=WEAR[name];o,M=b['torso'] if bone=='back' else b['head'] if bone=='head' else ((b['footR'][0]+b['footL'][0])/2,b['body'][1]);t=f/24
        for side in ((-1,1) if motion=='wing' else (0,)):
            R=M@rotation(y=side*(-.30-.42*sin(t*5.2)),z=side*(.10+.16*sin(t*5.2-.6))) if side else M;up=.5*sin(t*2.4) if motion=='bob' else 0
            for x0,y0,z0,x1,y1,z1,c,e,g in boxes:
                k=side or 1;out.append(plain(o+R@(np.array([(x0+x1)*k,y0+y1+2*up,z0+z1])/2*s),np.array([x1-x0,y1-y0,z1-z0])/2*s,R,c,e,g,group,.8))
    return out
def stage(p,pixels,f,e,hidden=None):
    """All actor, item and Blockbench prop rows for one instant, plus authored lights."""
    import performance
    ghost=None
    if p.get('ghost'):import ghostfilm as ghost
    rows=[r for i,a in enumerate(p['actors']) if (ghost is None or ghost.visible(a,f)) and a.get('name')!=hidden and not a.get('hidden') and a.get('from',0)<=f<a.get('until',1e9) for r in body(a,i,f,p,e)]
    for i,r in enumerate(performance.animate(p,pixels,f,e,track,rotation)):rows.append([*r[:15],0,0,1,1,1,1,0,r[28],0,0,0,300+i//12,1,1,1,0,0,.5,0,0,0])
    lamps=[list(map(float,l)) for l in e.lampdata.reshape(-1,7)] if len(e.lampdata) else []
    if ghost is not None:
        extra,lamps=ghost.build(p,f);rows+=extra
    if p.get('_v7') is not None:
        import objects7
        rows+=objects7.rows(p['_v7'],f,p,e);lamps+=[list(map(float,l)) for l in p['_v7'].v.get('lights',[])]
    if p.get("cola"):
        import cola_fx
        extra,lamps=cola_fx.build(p,f);rows+=extra
    return rows,lamps
import animations_plus,items_plus  # 2.0 clips, items and wearables
