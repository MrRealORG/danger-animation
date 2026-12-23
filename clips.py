"""Animation clips for the jointed actor rig.

    "rig":"pro",
    "clips":[{"clip":"run","at":0,"speed":1.2},
             {"clip":"slash","at":40,"blend":4},
             {"clip":"wave","at":70,"layer":"upper","to":95}]

Clips on the base layer crossfade in order. Layered clips ("upper", "arms",
"head", "legs") play on top. Pose channels are degrees except x, y, z (model
pixels), air (1 switches automatic foot planting off) and stretch.

Signs, for an actor facing +Z: a negative arm X raises it forward, a negative
right-arm Z or positive left-arm Z lifts it sideways, a negative forearm X bends
the elbow, a positive shin X bends the knee, a positive torso X leans forward.
"""
import math,re
from math import sin,cos,pi
import numpy as np
BONES=['hip','torso','chest','head','armR','armL','foreR','foreL','handR','handL','legR','legL','shinR','shinL']
SCALARS=['x','y','z','air','stretch','cape','wing']
WIDTH=len(BONES)*3+len(SCALARS)
AT={b:3*i for i,b in enumerate(BONES)};AT.update({s:len(BONES)*3+i for i,s in enumerate(SCALARS)})
GROUPS={'arms':['armR','armL','foreR','foreL','handR','handL'],'head':['head'],'legs':['legR','legL','shinR','shinL','hip'],'right':['armR','foreR','handR'],'left':['armL','foreL','handL']}
GROUPS['upper']=GROUPS['arms']+['torso','chest','head']

# ---- easing --------------------------------------------------------------
def _back(u,s=1.70158):return 1+(s+1)*(u-1)**3+s*(u-1)**2
def _bounce(u):
    for lim,off,add in ((1/2.75,0,0),(2/2.75,1.5/2.75,.75),(2.5/2.75,2.25/2.75,.9375),(9,2.625/2.75,.984375)):
        if u<lim:return 7.5625*(u-off)**2+add
EASE={'linear':lambda u:u,'smooth':lambda u:u*u*(3-2*u),'smoother':lambda u:u**3*(u*(6*u-15)+10),'step':lambda u:0. if u<1 else 1.,
 'inSine':lambda u:1-cos(u*pi/2),'outSine':lambda u:sin(u*pi/2),'inOutSine':lambda u:.5-.5*cos(pi*u),
 **{n+k:f for k,p in (('Quad',2),('Cubic',3),('Quart',4),('Quint',5)) for n,f in (('in',lambda u,p=p:u**p),('out',lambda u,p=p:1-(1-u)**p),('inOut',lambda u,p=p:.5*(2*u)**p if u<.5 else 1-.5*(2-2*u)**p))},
 'inExpo':lambda u:0 if u<=0 else 2**(10*u-10),'outExpo':lambda u:1 if u>=1 else 1-2**(-10*u),'inOutExpo':lambda u:0. if u<=0 else 1. if u>=1 else 2**(20*u-11) if u<.5 else 1-2**(9-20*u),
 'inCirc':lambda u:1-math.sqrt(max(0,1-u*u)),'outCirc':lambda u:math.sqrt(max(0,1-(u-1)**2)),
 'inBack':lambda u:1-_back(1-u),'outBack':_back,'outElastic':lambda u:0. if u<=0 else 1. if u>=1 else 2**(-10*u)*sin((u*10-.75)*2*pi/3)+1,
 'inElastic':lambda u:0. if u<=0 else 1. if u>=1 else -2**(10*u-10)*sin((u*10-10.75)*2*pi/3),'outBounce':_bounce,'inBounce':lambda u:1-_bounce(1-u)}
def ease(name,u):
    u=max(0.,min(1.,u))
    if name not in EASE:raise ValueError('Unknown easing '+str(name))
    return EASE[name](u)

_cache={}
def P(text):
    """Parse 'armR -90 0 10; y 4' into a flat pose vector."""
    if text not in _cache:
        v=np.zeros(WIDTH)
        for part in filter(None,(s.strip() for s in text.split(';'))):
            name,*nums=part.split();nums=[float(n) for n in nums];v[AT[name]:AT[name]+(3 if name in BONES else 1)]=(nums+[0,0])[:3] if name in BONES else nums[0]
        _cache[text]=v
    return _cache[text]
GUARD='torso 8 -18 0; head -4 16 0; armR -48 0 -14; foreR -72 0 0; armL -56 0 12; foreL -84 0 0; legR 14 0 -7; shinR 16 0 0; legL -18 0 6; shinL 18 0 0'
READY='torso 10 -24 0; chest 4 0 0; head -8 22 0; armR -30 0 -24; foreR -58 0 0; armL -34 0 18; foreL -48 0 0; legR 24 0 -10; shinR 20 0 0; legL -26 0 8; shinL 30 0 0; cape 14'
REST='armR 3 0 -5; armL 3 0 5; foreR -9 0 0; foreL -9 0 0'

# ---- procedural cycles: f(phase 0..1, seconds) -> pose ----------------------
def V(**k):
    v=np.zeros(WIDTH)
    for name,x in k.items():
        if name in BONES:v[AT[name]:AT[name]+3]=(list(x)+[0,0])[:3] if isinstance(x,(list,tuple)) else [x,0,0]
        else:v[AT[name]]=x
    return v
def idle(p,t):
    b=sin(2*pi*p);return P(REST)+V(chest=(1.6*b,0,0),torso=(.8*b,1.5*sin(pi*p),0),head=(-1.5*b,3*sin(2*pi*p+1),0),armR=(1.6*b,0,-1.5*b),armL=(-1.2*b,0,1.5*b),cape=5+2*b)
def gait(leg,arm,knee,lean,bob,elbow,twist,roll=2,lift=0):
    def f(p,t):
        a=2*pi*p;s=sin(a);L,R=max(0,sin(a+pi/2+.35)),max(0,sin(a-pi/2+.35))
        return V(legL=(-leg*s-lean*.4,0,1),legR=(leg*s-lean*.4,0,-1),shinL=knee*L**1.4+6,shinR=knee*R**1.4+6,torso=(lean,twist*s,roll*sin(a+.6)),chest=(lean*.25,twist*.6*s,0),head=(-lean*.9,-twist*1.3*s,0),
          armL=(arm*s-4,0,6),armR=(-arm*s-4,0,-6),foreL=-elbow-elbow*.35*max(0,-s),foreR=-elbow-elbow*.35*max(0,s),y=bob*abs(sin(a))+lift*max(0,sin(2*a)),cape=lean*2.2+4*sin(2*a),hip=(0,-twist*.5*s,-roll*.6*s))
    return f
def sneak(p,t):
    a=2*pi*p;s=sin(a);return V(torso=(34,5*s,0),head=(-28,0,0),legL=(-46-16*s,0,2),legR=(-46+16*s,0,-2),shinL=62+12*s,shinR=62-12*s,armL=(-20+14*s,0,10),armR=(-20-14*s,0,-10),foreL=-46,foreR=-46,cape=8)
def zombie(p,t):
    a=2*pi*p;s=sin(a);return V(armR=(-84+4*s,6,0),armL=(-78-5*s,-4,0),foreR=-10,foreL=-6,torso=(8,3*s,5*s),head=(10,8*s,14*sin(a*.5)),legL=(-19*s,0,2),legR=(19*s,0,-2),shinL=8+12*max(0,cos(a)),shinR=8+12*max(0,-cos(a)))
def levitate(p,t):
    b=sin(2*pi*p);c=cos(2*pi*p);return V(air=1,y=7+2*b,torso=(-6+2*b,0,2*c),chest=(-6,0,0),head=(-10-3*b,3*c,0),armR=(6+3*b,0,-34-5*b),armL=(6-3*b,0,34+5*b),foreR=(-24,0,0),foreL=(-24,0,0),legR=(8+3*c,0,-4),legL=(-16-3*c,0,4),shinR=22+4*b,shinL=42+4*c,cape=16+6*b,wing=b)
def channel(p,t):
    b=sin(2*pi*p);q=sin(t*31)*.8;return V(air=1,y=5+1.5*b,torso=(-8,0,0),chest=(-8+q,0,0),head=(-16,2*b,0),armR=(-96+3*b,0,-26+q),armL=(-96-3*b,0,26-q),foreR=(-30,0,0),foreL=(-30,0,0),legR=(6,0,-6),legL=(-10,0,6),shinR=20,shinL=34,cape=26+7*b)
def fly(p,t):
    b=sin(2*pi*p);return V(air=1,y=8+b,hip=(74,0,3*b),torso=(4,0,0),head=(-58,0,0),armR=(-172,0,-6),armL=(16,0,12),foreR=-6,foreL=-8,legR=(6+3*b,0,-3),legL=(-6-3*b,0,3),shinR=8,shinL=20,cape=6+5*b)
def swim(p,t):
    a=2*pi*p;s=sin(a);return V(air=1,y=6+s,hip=(68,0,6*s),head=(-50,0,0),armR=(-180*((p+.5)%1)-20,0,-12),armL=(-180*p-20,0,12),foreR=-20,foreL=-20,legR=(18*sin(2*a),0,0),legL=(-18*sin(2*a),0,0),shinR=12,shinL=12)
def climb(p,t):
    s=sin(2*pi*p);return V(armR=(-140-26*s,0,-4),armL=(-140+26*s,0,4),foreR=-34+20*s,foreL=-34-20*s,legR=(-38+26*s,0,-3),legL=(-38-26*s,0,3),shinR=56-20*s,shinL=56+20*s,torso=(4,5*s,3*s),head=(-16,0,0),y=2*s)
def groove(p,t):
    a=2*pi*p;s=sin(a);d=abs(sin(a));return V(hip=(0,14*s,7*s),torso=(4+5*d,-12*s,-8*s),chest=(6*d,-8*s,0),head=(9*d-4,10*s,6*s),armR=(-46-30*s,0,-22),armL=(-46+30*s,0,22),foreR=-88+20*s,foreL=-88-20*s,legR=(-14*d-10*s,0,-9),legL=(-14*d+10*s,0,9),shinR=22*d+8,shinL=22*d+8,cape=8*s)
def floss(p,t):
    s=sin(2*pi*p);q=1 if sin(pi*p*1)>0 else -1;return V(hip=(0,0,11*s),torso=(3,0,-9*s),armR=(-14*s*q,0,-38*s-8),armL=(14*s*q,0,-38*s+8),foreR=-6,foreL=-6,legR=(0,0,-6-6*s),legL=(0,0,6-6*s),shinR=6+8*max(0,s),shinL=6+8*max(0,-s),head=(0,0,-5*s),x=2.4*s)
def robot(p,t):
    k=int(p*8)%8;R=[(-90,0,0),(-90,0,0),(0,0,-90),(0,0,-90),(-170,0,0),(-90,0,0),(0,0,-10),(-40,0,0)][k];Q=[(0,0,10),(-90,0,0),(-90,0,0),(0,0,90),(0,0,90),(-170,0,0),(-90,0,0),(-40,0,0)][k]
    return V(armR=R,armL=Q,foreR=-90 if k%2 else 0,foreL=0 if k%2 else -90,head=(0,[-30,0,30,30,0,-30,0,0][k],0),torso=(0,[0,15,15,0,-15,-15,0,0][k],0),legR=(0,0,-4),legL=(0,0,4))
def headbang(p,t):
    s=sin(2*pi*p);return V(head=(26*s+8,0,4*s),torso=(18+9*s,0,0),chest=(8*s,0,0),armR=(-34,0,-16),armL=(-60+8*s,0,8),foreR=-96+10*s,foreL=-64,legR=(8,0,-10),legL=(-14,0,10),shinR=14+6*s,shinL=20+6*s)
def moonwalk(p,t):
    s=sin(2*pi*p);return V(legR=(22*s,0,-1),legL=(-22*s,0,1),shinR=30*max(0,cos(2*pi*p)),shinL=30*max(0,-cos(2*pi*p)),torso=(5,0,0),head=(12,0,0),armR=(-10*s,0,-6),armL=(-62,0,-8),foreL=-104,foreR=-20)
def spin_dance(p,t):return groove(p*2%1,t)+V(hip=(0,360*p,0),y=2*abs(sin(4*pi*p)))
def breath_heavy(p,t):
    b=sin(2*pi*p);return V(torso=(30+4*b,0,0),chest=(8*b,0,0),head=(10-5*b,0,0),armR=(-42+3*b,0,-10),armL=(-42+3*b,0,10),foreR=-26,foreL=-26,legR=(-22,0,-8),legL=(-22,0,8),shinR=32,shinL=32)
def laugh(p,t):
    s=sin(2*pi*p);return V(torso=(-10+3*s,0,0),chest=(-6+4*s,0,0),head=(-22+7*s,0,3*sin(pi*p)),armR=(-32,0,-10),armL=(-32,0,10),foreR=-92+5*s,foreL=-92+5*s)
def shiver(p,t):
    q=sin(t*47);return V(torso=(16+q*.6,q,0),head=(12,2*q,0),armR=(-44,0,22+q),armL=(-44,0,-22-q),foreR=(-86,0,0),foreL=(-86,0,0),legR=(-8,0,2+q*.5),legL=(-8,0,-2-q*.5),shinR=14,shinL=14)
CYCLES={ # name: (seconds per loop, function)
 'idle':(3.2,idle),'walk':(.95,gait(29,27,34,3,0,12,4)),'march':(.95,gait(38,36,62,-3,0,26,2)),'strut':(1.05,gait(27,20,26,-5,0,18,9,5)),'run':(.62,gait(47,48,76,15,1.6,66,8,2,.6)),'sprint':(.46,gait(60,64,96,27,2.0,84,9,2,1.0)),
 'limp':(1.3,gait(20,14,18,12,0,22,6,8)),'sneak':(1.5,sneak),'zombie':(1.4,zombie),'levitate':(3.0,levitate),'channel':(2.2,channel),'fly':(2.0,fly),'swim':(1.5,swim),'climb':(1.1,climb),'groove':(.92,groove),'floss':(.62,floss),'robot':(3.2,robot),
 'headbang':(.52,headbang),'moonwalk':(.9,moonwalk),'spin-dance':(1.8,spin_dance),'exhausted':(1.5,breath_heavy),'laugh':(.34,laugh),'shiver':(1.,shiver)}

# ---- keyed clips: (seconds, [(time 0..1, pose, easing into this key)]) ----------
K={}
def key(name,seconds,*keys,hold=False):K[name]=(seconds,[(t,P(pose),e[0] if e else 'inOutSine') for t,pose,*e in keys],hold)
key('ready',.5,(0,REST),(1,READY,'outCubic'),hold=True)
key('guard',.4,(0,REST),(1,GUARD,'outCubic'),hold=True)
key('slash',.62,(0,READY),(.34,'torso 2 -46 0; chest 0 -16 0; head -4 40 0; armR -166 0 -34; foreR -58 0 0; armL -40 0 26; foreL -50 0 0; legR 28 0 -10; shinR 24 0 0; legL -20 0 8; shinL 22 0 0; cape 10','outCubic'),
 (.56,'torso 30 42 0; chest 8 16 0; head -16 -30 0; armR -34 0 38; foreR -8 0 0; handR -20 0 0; armL 34 0 26; foreL -26 0 0; legR 34 0 -8; shinR 12 0 0; legL -48 0 6; shinL 46 0 0; z 3; cape 40','inQuart'),
 (.74,'torso 33 46 0; chest 9 18 0; head -18 -32 0; armR -22 0 44; foreR -6 0 0; armL 38 0 28; foreL -22 0 0; legR 36 0 -8; shinR 12 0 0; legL -50 0 6; shinL 48 0 0; z 3; cape 30','outSine'),(1,READY,'inOutCubic'))
key('slash-back',.58,(0,'torso 24 40 0; head -14 -28 0; armR -30 0 50; foreR -20 0 0; armL 26 0 24; foreL -30 0 0; legR 30 0 -8; shinR 12 0 0; legL -40 0 6; shinL 40 0 0'),
 (.42,'torso 8 -52 0; chest 0 -18 0; head -4 46 0; armR -92 0 -74; foreR -4 0 0; armL -28 0 30; foreL -56 0 0; legR 26 0 -14; shinR 22 0 0; legL -30 0 10; shinL 34 0 0; cape 34','inQuart'),(.62,'torso 8 -58 0; chest 0 -20 0; head -4 50 0; armR -86 0 -88; foreR 0 0 0; armL -26 0 32; foreL -56 0 0; legR 26 0 -14; shinR 22 0 0; legL -30 0 10; shinL 34 0 0','outSine'),(1,READY))
key('thrust',.55,(0,READY),(.36,'torso 0 -44 0; head 0 40 0; armR 22 0 -20; foreR -104 0 0; armL -64 0 8; foreL -20 0 0; legR 34 0 -8; shinR 34 0 0; legL -16 0 8; shinL 20 0 0; z -2','outCubic'),(.54,'torso 24 34 0; head -14 -26 0; armR -96 0 6; foreR 0 0 0; armL 36 0 22; foreL -20 0 0; legR 44 0 -8; shinR 6 0 0; legL -60 0 6; shinL 56 0 0; z 6; cape 46','inQuart'),(.74,'torso 24 34 0; head -14 -26 0; armR -94 0 6; foreR 0 0 0; armL 36 0 22; foreL -20 0 0; legR 44 0 -8; shinR 6 0 0; legL -60 0 6; shinL 56 0 0; z 6'),(1,READY))
key('spin-slash',.85,(0,READY),(.22,'hip 0 60 0; torso 12 40 0; head 0 0 0; armR -70 0 40; foreR -30 0 0; armL 20 0 40; legR 10 0 -14; shinR 40 0 0; legL -20 0 12; shinL 46 0 0','outCubic'),(.72,'hip 0 -330 0; torso 10 -30 0; head -6 24 0; armR -84 0 -86; foreR -2 0 0; armL -10 0 70; foreL -20 0 0; legR 24 0 -16; shinR 26 0 0; legL -34 0 12; shinL 40 0 0; cape 70','inOutCubic'),(1,'hip 0 -360 0; '+READY,'outSine'))
key('slam',1.05,(0,READY),(.24,'torso 26 0 0; head -10 0 0; armR 30 0 -20; armL 30 0 20; foreR -30 0 0; foreL -30 0 0; legR -52 0 -8; legL -52 0 8; shinR 88 0 0; shinL 88 0 0','outCubic'),(.46,'air 1; y 22; torso -24 0 0; chest -14 0 0; head -6 0 0; armR -186 0 14; armL -186 0 -14; foreR -34 0 0; foreL -34 0 0; legR 28 0 -6; legL -34 0 6; shinR 74 0 0; shinL 60 0 0; cape 50','outCubic'),(.60,'torso 52 0 0; chest 12 0 0; head -34 0 0; armR -58 0 14; armL -58 0 -14; foreR -4 0 0; foreL -4 0 0; legR -72 0 -12; legL -86 0 12; shinR 100 0 0; shinL 104 0 0; cape 90','inQuart'),(.82,'torso 50 0 0; chest 10 0 0; head -30 0 0; armR -56 0 14; armL -56 0 -14; foreR -6 0 0; foreL -6 0 0; legR -70 0 -12; legL -84 0 12; shinR 98 0 0; shinL 102 0 0; cape 20'),(1,READY))
key('jab',.36,(0,GUARD),(.42,'torso 12 26 0; head -6 -22 0; armL -96 0 -4; foreL 0 0 0; armR -44 0 -16; foreR -96 0 0; legR 22 0 -7; shinR 12 0 0; legL -26 0 6; shinL 26 0 0; z 2','inCubic'),(1,GUARD))
key('cross',.42,(0,GUARD),(.44,'torso 16 46 0; chest 0 14 0; head -8 -48 0; armR -98 0 8; foreR 0 0 0; armL -52 0 14; foreL -98 0 0; legR 38 0 -7; shinR 14 0 0; legL -32 0 6; shinL 32 0 0; z 3','inCubic'),(1,GUARD))
key('uppercut',.7,(0,GUARD),(.32,'torso 24 -34 0; head -14 28 0; armR 20 0 -14; foreR -84 0 0; armL -56 0 12; foreL -90 0 0; legR -34 0 -8; shinR 70 0 0; legL -46 0 8; shinL 74 0 0','outCubic'),(.54,'air 1; y 9; torso -16 32 0; chest -8 10 0; head -14 -26 0; armR -172 0 10; foreR -28 0 0; armL -30 0 20; foreL -60 0 0; legR 20 0 -6; shinR 26 0 0; legL -14 0 6; shinL 38 0 0; cape 30','inCubic'),(.8,'torso -4 14 0; head -8 -12 0; armR -120 0 0; foreR -40 0 0; armL -40 0 14; foreL -80 0 0; legR 12 0 -8; shinR 16 0 0; legL -20 0 8; shinL 24 0 0'),(1,GUARD))
key('roundhouse',.8,(0,GUARD),(.3,'hip 0 -50 0; torso 0 -20 0; head 0 60 0; armR -40 0 -30; foreR -70 0 0; armL -50 0 20; foreL -80 0 0; legR -50 0 -30; shinR 92 0 0; legL 0 0 4; shinL 14 0 0','outCubic'),(.52,'hip 0 74 0; torso -8 -20 16; head 0 -46 0; armR 20 0 -50; foreR -40 0 0; armL -50 0 40; foreL -80 0 0; legR -24 0 -96; shinR 4 0 0; legL 4 0 8; shinL 8 0 0; cape 40','inCubic'),(.66,'hip 0 104 0; torso -8 -20 14; head 0 -70 0; armR 20 0 -50; foreR -40 0 0; armL -50 0 40; foreL -80 0 0; legR -10 0 -84; shinR 20 0 0; legL 4 0 8; shinL 10 0 0'),(1,GUARD,'inOutCubic'))
key('jump',.95,(0,REST),(.22,'torso 26 0 0; head -14 0 0; armR 40 0 -10; armL 40 0 10; foreR -20 0 0; foreL -20 0 0; legR -48 0 -4; legL -48 0 4; shinR 84 0 0; shinL 84 0 0','outSine'),(.5,'air 1; y 18; torso -6 0 0; head -6 0 0; armR -150 0 -20; armL -150 0 20; foreR -20 0 0; foreL -20 0 0; legR 14 0 -3; legL -30 0 3; shinR 30 0 0; shinL 60 0 0; cape 34','outQuad'),(.76,'torso 22 0 0; head -12 0 0; armR -30 0 -30; armL -30 0 30; foreR -30 0 0; foreL -30 0 0; legR -48 0 -5; legL -48 0 5; shinR 80 0 0; shinL 80 0 0; cape 60','inQuad'),(1,REST))
key('backflip',1.0,(0,REST),(.2,'torso 32 0 0; head -14 0 0; armR 50 0 -10; armL 50 0 10; legR -56 0 -4; legL -56 0 4; shinR 96 0 0; shinL 96 0 0','outSine'),(.36,'air 1; y 13; hip -60 0 0; torso -12 0 0; head -14 0 0; armR -170 0 -12; armL -170 0 12; legR -14 0 -3; legL -14 0 3; shinR 28 0 0; shinL 28 0 0; cape 30','outQuad'),(.56,'air 1; y 25; hip -200 0 0; torso 30 0 0; head 18 0 0; armR -70 0 -8; armL -70 0 8; foreR -70 0 0; foreL -70 0 0; legR -104 0 -3; legL -104 0 3; shinR 118 0 0; shinL 118 0 0','linear'),(.76,'air 1; y 7; hip -350 0 0; torso 14 0 0; head -6 0 0; armR -60 0 -30; armL -60 0 30; legR -36 0 -5; legL -36 0 5; shinR 44 0 0; shinL 44 0 0; cape 60','inOutSine'),(.86,'hip -360 0 0; torso 34 0 0; head -20 0 0; armR -34 0 -40; armL -34 0 40; foreR -20 0 0; foreL -20 0 0; legR -62 0 -8; legL -62 0 8; shinR 96 0 0; shinL 96 0 0'),(1,'hip -360 0 0; '+REST))
key('frontflip',.95,(0,REST),(.2,'torso 30 0 0; armR 46 0 -10; armL 46 0 10; legR -52 0 -4; legL -52 0 4; shinR 92 0 0; shinL 92 0 0','outSine'),(.36,'air 1; y 16; hip 40 0 0; armR -168 0 -12; armL -168 0 12; legR 14 0 -3; legL 8 0 3; shinR 30 0 0; shinL 30 0 0','outQuad'),(.56,'air 1; y 23; hip 200 0 0; torso 40 0 0; head 24 0 0; armR -64 0 -8; armL -64 0 8; foreR -76 0 0; foreL -76 0 0; legR -108 0 -3; legL -108 0 3; shinR 120 0 0; shinL 120 0 0','linear'),(.78,'air 1; y 5; hip 350 0 0; torso 10 0 0; armR -40 0 -34; armL -40 0 34; legR -40 0 -5; legL -30 0 5; shinR 44 0 0; shinL 40 0 0'),(.88,'hip 360 0 0; torso 34 0 0; head -20 0 0; armR -34 0 -40; armL -34 0 40; legR -62 0 -8; legL -62 0 8; shinR 96 0 0; shinL 96 0 0'),(1,'hip 360 0 0; '+REST))
key('roll',.8,(0,REST),(.22,'torso 60 0 0; head 30 0 0; armR -80 0 -6; armL -80 0 6; foreR -40 0 0; foreL -40 0 0; legR -80 0 -3; legL -80 0 3; shinR 110 0 0; shinL 110 0 0'),(.72,'hip 340 0 0; torso 64 0 0; head 34 0 0; armR -70 0 -6; armL -70 0 6; foreR -80 0 0; foreL -80 0 0; legR -112 0 -3; legL -112 0 3; shinR 124 0 0; shinL 124 0 0','linear'),(1,'hip 360 0 0; '+REST))
key('dodge',.6,(0,GUARD),(.4,'hip 0 0 24; torso 6 20 22; head 0 0 -20; armR -40 0 -30; foreR -80 0 0; armL -50 0 40; foreL -70 0 0; legR -10 0 -28; shinR 14 0 0; legL -44 0 12; shinL 70 0 0; x 7','outCubic'),(1,GUARD))
key('cast',.9,(0,REST),(.36,'torso -8 -34 0; head 0 30 0; armR 30 0 -36; foreR -92 0 0; armL -60 0 12; foreL -34 0 0; legR 20 0 -8; shinR 20 0 0; legL -14 0 8; shinL 14 0 0','outCubic'),(.52,'torso 14 30 0; head -8 -24 0; armR -98 0 4; foreR -2 0 0; handR 30 0 0; armL 24 0 20; foreL -40 0 0; legR 32 0 -8; shinR 10 0 0; legL -36 0 8; shinL 38 0 0; cape 40','inQuart'),(.8,'torso 13 30 0; head -8 -24 0; armR -96 0 4; foreR -4 0 0; handR 30 0 0; armL 22 0 20; foreL -40 0 0; legR 32 0 -8; shinR 10 0 0; legL -36 0 8; shinL 38 0 0; cape 26'),(1,REST))
key('power-up',1.6,(0,REST),(.3,'torso 28 0 0; head 14 0 0; armR -20 0 -20; armL -20 0 20; foreR -104 0 0; foreL -104 0 0; legR -20 0 -14; legL -20 0 14; shinR 38 0 0; shinL 38 0 0','outCubic'),(.62,'torso 30 0 0; head 16 0 0; armR -22 0 -22; armL -22 0 22; foreR -108 0 0; foreL -108 0 0; legR -24 0 -15; legL -24 0 15; shinR 44 0 0; shinL 44 0 0'),(.72,'torso -14 0 0; chest -14 0 0; head -26 0 0; armR 16 0 -54; armL 16 0 54; foreR -34 0 0; foreL -34 0 0; legR -8 0 -18; legL -8 0 18; shinR 20 0 0; shinL 20 0 0; cape 60','inQuart'),(1,'torso -12 0 0; chest -12 0 0; head -24 0 0; armR 16 0 -50; armL 16 0 50; foreR -34 0 0; foreL -34 0 0; legR -8 0 -18; legL -8 0 18; shinR 20 0 0; shinL 20 0 0; cape 40'),hold=True)
key('hit',.5,(0,REST),(.28,'torso -22 12 0; chest -10 0 0; head 18 -10 8; armR -50 0 -30; armL -44 0 34; foreR -30 0 0; foreL -36 0 0; legR 14 0 -6; legL -20 0 6; shinR 20 0 0; shinL 26 0 0; z -4','outQuart'),(1,REST))
key('knockback',1.1,(0,REST),(.16,'air 1; y 6; hip -26 0 0; torso 20 0 0; head 20 0 0; armR -84 0 -14; armL -84 0 14; legR -50 0 -6; legL -40 0 6; shinR 20 0 0; shinL 24 0 0','outQuart'),(.44,'hip -88 0 0; torso 6 0 0; head 18 0 0; armR -150 0 -40; armL -150 0 40; legR -20 0 -10; legL -8 0 10; shinR 30 0 0; shinL 10 0 0','inQuad'),(1,'hip -88 0 0; torso 2 0 0; head 4 0 8; armR -160 0 -50; armL -130 0 54; legR -4 0 -10; legL -2 0 12; shinR 8 0 0; shinL 4 0 0','outSine'),hold=True)
key('death',1.5,(0,REST),(.25,'torso -14 0 0; head -20 0 0; armR -30 0 -24; armL -30 0 24; legR 6 0 -4; legL -14 0 4; shinR 20 0 0; shinL 30 0 0','outCubic'),(.5,'torso 24 0 0; head 34 0 0; armR -14 0 -8; armL -14 0 8; legR -6 0 -6; legL -6 0 6; shinR 100 0 0; shinL 100 0 0','inQuad'),(.8,'hip 86 0 0; torso 6 0 0; head -14 40 0; armR -120 0 -40; armL -30 0 30; legR 4 0 -8; legL 2 0 8; shinR 6 0 0; shinL 10 0 0','inCubic'),(1,'hip 88 0 0; torso 2 0 0; head -10 50 0; armR -130 0 -46; armL -26 0 30; legR 2 0 -8; legL 2 0 8; shinR 2 0 0; shinL 4 0 0','outSine'),hold=True)
key('get-up',1.2,(0,'hip 88 0 0; head -10 50 0; armR -130 0 -46; armL -26 0 30; legR 2 0 -8; legL 2 0 8'),(.4,'hip 50 0 0; torso 30 0 0; head -40 0 0; armR -130 0 -10; armL -130 0 10; foreR -10 0 0; legR -80 0 -6; legL -40 0 6; shinR 110 0 0; shinL 100 0 0'),(.72,'torso 30 0 0; head -20 0 0; armR -40 0 -10; armL -50 0 10; legR -70 0 -4; legL -10 0 4; shinR 80 0 0; shinL 80 0 0'),(1,REST))
key('kneel',.7,(0,REST),(1,'torso 14 0 0; head 20 0 0; armR -34 0 -10; foreR -40 0 0; armL -36 0 14; foreL -56 0 0; legL -86 0 6; shinL 88 0 0; legR 4 0 -4; shinR 92 0 0','inOutCubic'),hold=True)
key('sit',.7,(0,REST),(1,'torso -4 0 0; head 4 0 0; armR -14 0 -14; foreR -34 0 0; armL -14 0 14; foreL -34 0 0; legR -88 0 -6; legL -88 0 6; shinR 6 0 0; shinL 4 0 0','inOutCubic'),hold=True)
key('meditate',.9,(0,REST),(1,'air 1; y -6; torso -2 0 0; head 8 0 0; armR -34 0 -22; armL -34 0 22; foreR -40 0 0; foreL -40 0 0; legR -84 0 -40; legL -84 0 40; shinR 100 0 40; shinL 100 0 -40','inOutCubic'),hold=True)
key('wave',1.3,(0,REST),(.2,'armR -10 0 -148; foreR 0 0 -24; head 0 -10 6; torso 0 0 3','outBack'),(.36,'armR -10 0 -148; foreR 0 0 24; head 0 -10 6; torso 0 0 3'),(.52,'armR -10 0 -148; foreR 0 0 -28; head 0 -10 6; torso 0 0 3'),(.68,'armR -10 0 -148; foreR 0 0 24; head 0 -10 6; torso 0 0 3'),(.82,'armR -10 0 -148; foreR 0 0 -20; head 0 -10 6; torso 0 0 3'),(1,REST))
key('salute',1.2,(0,REST),(.28,'armR -70 0 -56; foreR -118 20 0; head -4 0 0; chest -6 0 0; armL 2 0 4','outBack'),(.76,'armR -70 0 -56; foreR -118 20 0; head -4 0 0; chest -6 0 0; armL 2 0 4'),(1,REST))
key('point',1.0,(0,REST),(.3,'armR -92 0 4; foreR 0 0 0; torso 4 18 0; head -2 -14 0; armL 6 0 10; legL -10 0 4; shinL 8 0 0','outBack'),(1,'armR -90 0 4; foreR 0 0 0; torso 4 18 0; head -2 -14 0; armL 6 0 10; legL -10 0 4; shinL 8 0 0'),hold=True)
key('clap',.42,(0,'armR -66 0 26; armL -66 0 -26; foreR -46 0 0; foreL -46 0 0; head -4 0 0'),(.5,'armR -66 0 -4; armL -66 0 4; foreR -52 0 0; foreL -52 0 0; head -6 0 0'),(1,'armR -66 0 26; armL -66 0 -26; foreR -46 0 0; foreL -46 0 0; head -4 0 0'))
key('dab',1.1,(0,REST),(.24,'torso 14 0 -14; head 34 40 0; armR -96 40 40; foreR -100 0 0; armL -26 0 128; foreL 0 0 0; legR 0 0 -10; legL 0 0 12; shinL 12 0 0','outBack'),(.78,'torso 14 0 -14; head 34 40 0; armR -96 40 40; foreR -100 0 0; armL -26 0 128; foreL 0 0 0; legR 0 0 -10; legL 0 0 12; shinL 12 0 0'),(1,REST))
key('victory',1.2,(0,REST),(.24,'torso 16 0 0; armR 24 0 -10; armL 24 0 10; legR -36 0 -5; legL -36 0 5; shinR 62 0 0; shinL 62 0 0'),(.46,'air 1; y 11; torso -8 0 0; chest -8 0 0; head -20 0 0; armR -172 0 -18; foreR -20 0 0; armL -172 0 18; foreL -20 0 0; legR -30 0 -8; legL 16 0 8; shinR 70 0 0; shinL 40 0 0','outQuad'),(.68,'torso 10 0 0; head -10 0 0; armR -150 0 -24; armL -150 0 24; legR -28 0 -6; legL -28 0 6; shinR 48 0 0; shinL 48 0 0','inQuad'),(1,'torso -6 0 0; chest -4 0 0; head -14 0 0; armR -168 0 -22; armL 4 0 40; foreL -96 0 0; foreR -10 0 0; legR 0 0 -8; legL 0 0 8'),hold=True)
key('throw',.8,(0,REST),(.4,'torso -10 -44 0; head 0 40 0; armR -150 0 -40; foreR -80 0 0; armL -80 0 10; legR 24 0 -8; shinR 26 0 0; legL -40 0 6; shinL 40 0 0','outCubic'),(.58,'torso 34 40 0; head -20 -34 0; armR -50 0 20; foreR 0 0 0; armL 30 0 20; legR 40 0 -8; shinR 10 0 0; legL -40 0 6; shinL 46 0 0','inQuart'),(1,REST))
key('bow',1.0,(0,REST),(.4,'torso 4 -66 0; head -2 64 0; armL -92 66 0; foreL 0 0 0; armR -88 60 0; foreR -120 0 0; legR 16 0 -12; legL -16 0 10; shinR 10 0 0; shinL 12 0 0','outCubic'),(.8,'torso 4 -66 0; head -2 64 0; armL -92 66 0; armR -84 44 0; foreR -136 0 0; legR 16 0 -12; legL -16 0 10; shinR 10 0 0; shinL 12 0 0'),(.86,'torso 0 -70 0; head -2 66 0; armL -94 66 0; armR -70 10 -20; foreR -100 0 0; legR 16 0 -12; legL -16 0 10; shinR 10 0 0; shinL 12 0 0','outExpo'),(1,REST))
key('block',.35,(0,GUARD),(1,'torso 16 -12 0; head 8 10 0; armR -74 0 24; foreR -96 0 0; armL -80 0 -22; foreL -92 0 0; legR 22 0 -10; shinR 36 0 0; legL -32 0 8; shinL 48 0 0','outBack'),hold=True)
key('taunt',1.3,(0,READY),(.25,'torso -4 -12 0; head -14 14 8; armR -92 0 -6; foreR -10 0 0; armL 4 0 26; foreL -70 0 0; legR 4 0 -10; legL -8 0 9','outBack'),(.42,'torso -4 -12 0; head -8 14 8; armR -92 0 -6; foreR -86 0 0; armL 4 0 26; foreL -70 0 0; legR 4 0 -10; legL -8 0 9'),(.58,'torso -4 -12 0; head -14 14 8; armR -92 0 -6; foreR -14 0 0; armL 4 0 26; foreL -70 0 0; legR 4 0 -10; legL -8 0 9'),(.74,'torso -4 -12 0; head -8 14 8; armR -92 0 -6; foreR -86 0 0; armL 4 0 26; foreL -70 0 0; legR 4 0 -10; legL -8 0 9'),(1,READY))
key('look-around',2.4,(0,REST),(.25,REST+'; head -4 46 0; torso 0 12 0'),(.45,REST+'; head -4 46 0; torso 0 12 0'),(.7,REST+'; head -2 -48 0; torso 0 -12 0'),(.88,REST+'; head -2 -48 0; torso 0 -12 0'),(1,REST))
key('nod',.8,(0,REST),(.3,REST+'; head 22 0 0'),(.5,REST+'; head -6 0 0'),(.72,REST+'; head 18 0 0'),(1,REST))
key('fall',.6,(0,'air 1; hip 14 0 0; armR -150 0 -40; armL -140 0 44; foreR -30 0 0; foreL -30 0 0; legR -20 0 -10; legL 14 0 10; shinR 40 0 0; shinL 50 0 0; cape 80'),(.5,'air 1; hip 18 0 6; armR -120 0 -60; armL -160 0 34; foreR -40 0 0; foreL -20 0 0; legR 10 0 -10; legL -20 0 10; shinR 50 0 0; shinL 40 0 0; cape 90'),(1,'air 1; hip 14 0 0; armR -150 0 -40; armL -140 0 44; foreR -30 0 0; foreL -30 0 0; legR -20 0 -10; legL 14 0 10; shinR 40 0 0; shinL 50 0 0; cape 80'))
key('hero-land',1.1,(0,'air 1; y 16; torso 10 0 0; armR -150 0 -30; armL -130 0 40; legR -30 0 -8; legL 10 0 8; shinR 60 0 0; shinL 40 0 0; cape 90'),(.18,'torso 46 0 0; head 10 0 0; armR -60 0 6; foreR 0 0 0; armL 40 0 60; foreL -20 0 0; legL -84 0 20; shinL 96 0 0; legR 14 0 -16; shinR 84 0 0; cape 100','inQuad'),(.62,'torso 42 0 0; head -6 0 0; armR -56 0 6; foreR 0 0 0; armL 36 0 56; foreL -20 0 0; legL -84 0 20; shinL 92 0 0; legR 14 0 -16; shinR 84 0 0; cape 16','outSine'),(1,READY,'inOutCubic'))
key('t-pose',.4,(0,REST),(1,'armR 0 0 -90; armL 0 0 90'),hold=True)
NAMES=sorted(set(CYCLES)|set(K))

def length(name):return CYCLES[name][0] if name in CYCLES else K[name][0]
def sample(name,seconds):
    """Pose vector of a clip after `seconds`."""
    if name in CYCLES:
        T,f=CYCLES[name];return f((seconds/T)%1,seconds)
    if name not in K:raise ValueError('Unknown clip '+str(name))
    T,keys,hold=K[name];u=seconds/T
    if u>=1:
        if hold or name in ('spin-slash','backflip','frontflip','roll'):u=1.
        else:u%=1
    for (a,p,_),(b,q,e) in zip(keys,keys[1:]):
        if u<=b:return p+(q-p)*ease(e,(u-a)/(b-a))
    return keys[-1][1]
def pose(entries,frame,fps):
    """Blend a clip list at a scene frame."""
    base=sample('idle',frame/fps)
    if not entries:return base
    out=None
    for c in sorted((c for c in entries if not c.get('layer')),key=lambda c:c.get('at',0)):
        at=c.get('at',0)
        if frame<at and out is not None:break
        v=sample(c['clip'],max(0,frame-at)/fps*c.get('speed',1)+c.get('offset',0))
        amp=c.get('amount',1)
        if amp!=1:v=v*amp
        w=1. if out is None else ease(c.get('ease','inOutSine'),(frame-at)/max(1e-6,c.get('blend',5)))
        out=v if out is None else out+(v-out)*w
    out=base if out is None else out
    for c in entries:
        group=c.get('layer')
        if not group:continue
        at,end,b=c.get('at',0),c.get('to',1e9),max(1e-6,c.get('blend',5));w=min(ease('inOutSine',(frame-at)/b),ease('inOutSine',(end-frame)/b))
        if w<=0:continue
        v=sample(c['clip'],max(0,frame-at)/fps*c.get('speed',1));out=out.copy()
        for bone in GROUPS[group]:
            i=AT[bone];out[i:i+3]+=(v[i:i+3]-out[i:i+3])*w*c.get('amount',1)
    return out
