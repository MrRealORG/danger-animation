"""Procedural creatures and set pieces built from tinted boxes. No textures needed.

{"kind":"dragon","path":[[0,x,y,z],[48,x,y,z]],"scale":1.2} flies along the path and faces its motion.
"""
import math
import numpy as np
from math import sin,cos,pi,radians,atan2
from animations import rotation,plain,track
def catmull(path,f):
    k=np.array(path,float);t=k[:,0]
    if len(k)<2 or f<=t[0]:return k[0,1:]
    if f>=t[-1]:return k[-1,1:]
    i=int(np.searchsorted(t,f,'right')-1);u=(f-t[i])/(t[i+1]-t[i]);q=[k[max(0,min(len(k)-1,j)),1:] for j in (i-1,i,i+1,i+2)]
    return .5*(2*q[1]+(q[2]-q[0])*u+(2*q[0]-5*q[1]+4*q[2]-q[3])*u*u+(-q[0]+3*q[1]-3*q[2]+q[3])*u**3)
class Rig:
    def __init__(r,o,M,s,group):r.o=np.array(o,float);r.M=M;r.s=s;r.rows=[];r.group=group
    def at(r,o,M,v):return o+M@(np.array(v,float)*r.s)
    def box(r,o,M,c,h,tint,emit=0,gloss=0):r.rows.append(plain(r.at(o,M,c),np.array(h,float)*r.s,M,tint,emit,gloss,r.group,.7))
def heading(d,f,bank=0):
    path=d.get('path') or [[0,*d.get('at',[0,6,-10])]];p=catmull(path,f);v=catmull(path,f+1)-catmull(path,f-1);w=catmull(path,f+4)-catmull(path,f+2)
    if np.linalg.norm(v)<1e-4:return p,rotation(y=radians(d.get('yaw',0)))
    yaw=atan2(v[0],v[2]);turn=(atan2(w[0],w[2])-yaw+pi)%(2*pi)-pi if np.linalg.norm(w)>1e-4 else 0;return p,rotation(y=yaw)@rotation(x=-atan2(v[1],math.hypot(v[0],v[2])))@rotation(z=max(-.7,min(.7,-turn*bank)))
def dragon(d,f,fps,g):
    """Winged wyrm. `roar` opens the jaw, `pitch` rears it up with the wings spread and the neck craned down."""
    t=f/fps*d.get('rate',1)+d.get('phase',0);o,M=heading(d,f,3.5);rear=radians(d.get('pitch',0));M=M@rotation(x=-rear);crane=(rear+radians(d.get('gaze',18 if rear else 0)))/6;s=d.get('scale',1);hide=d.get('color',(.080,.062,.112));belly=d.get('belly',(.27,.22,.34));skin=d.get('membrane',(.27,.075,.36));eye=d.get('glow',(1,.18,1.35));roar=float(np.ravel(track(d['roar'],f))[0]) if 'roar' in d else 0
    flap=2*pi*t*1.05;lift=.32*sin(flap-1.2);r=Rig(o,M,s,g);o=o+M@np.array([0,lift*s,0]);r.box(o,M,(0,0,0),(1.05,.92,2.1),hide,0,.05);r.box(o,M,(0,-.72,.1),(.8,.36,1.9),belly);r.box(o,M,(0,.05,2.0),(.8,.72,.55),hide)
    for i in range(5):r.box(o,M,(0,1.02,1.6-.85*i),(.09,.34-.02*i,.24),belly)
    for x in (-1,1):
        for z in (1.2,-1.3):A=M@rotation(x=.9+.12*sin(flap+z));q=r.at(o,M,(x*.72,-.7,z));r.box(q,A,(0,-.5,0),(.26,.62,.3),hide);B=A@rotation(x=-1.5);r.box(r.at(q,A,(0,-1.0,0)),B,(0,-.42,0),(.2,.5,.2),hide);r.box(r.at(q,A,(0,-1.0,0)),B,(0,-.92,.16),(.26,.12,.36),belly)
    q=r.at(o,M,(0,.3,2.3));A=M@rotation(x=-.36)
    for i in range(6):A=A@rotation(x=crane+.085*sin(flap*.5-i*.6)+(.12 if i>2 else -.02),y=.06*sin(t*1.7-i*.5));r.box(q,A,(0,0,.38),(.46-.03*i,.44-.03*i,.46),hide);r.box(q,A,(0,.52-.03*i,.38),(.07,.2,.16),belly);q=r.at(q,A,(0,0,.74))
    A=A@rotation(x=.12);r.box(q,A,(0,.08,.5),(.58,.42,.66),hide);r.box(q,A,(0,.02,1.5),(.40,.24,.56),hide);r.box(q,A,(0,.30,1.75),(.30,.10,.2),hide);J=A@rotation(x=.10+.55*roar);r.box(r.at(q,A,(0,-.30,.5)),J,(0,-.05,.75),(.38,.12,.82),belly)
    if roar>.05:r.box(q,A,(0,-.18,1.1),(.26,.10,.5),eye,7*roar)
    for x in (-1,1):r.box(q,A,(x*.50,.22,.86),(.11,.10,.2),eye,8);H=A@rotation(x=-.55,z=-x*.16);r.box(r.at(q,A,(x*.36,.42,.05)),H,(0,.42,0),(.11,.5,.12),belly)
    rows=r.rows;tail=Rig(o,M,s,g+1);q=r.at(o,M,(0,.1,-2.0));A=M@rotation(y=pi)
    for i in range(11):A=A@rotation(x=.05*sin(flap*.5-i*.55)+.012-rear*.05,y=.13*sin(t*1.5-i*.5));w=.62*(1-i/12.5);tail.box(q,A,(0,0,.4),(w,w*.85,.47),hide);tail.box(q,A,(0,w*.85+.12,.4),(.06,.18,.16),belly);q=tail.at(q,A,(0,0,.78))
    tail.box(q,A,(0,0,.3),(.62,.07,.5),belly);rows+=tail.rows
    for x in (-1,1):
        w=Rig(o,M,s,g+2+(x>0));a1=.52*sin(flap)+.12;a2=-.55*sin(flap-.95)-.22;a3=-.40*sin(flap-1.7)-.15;q=w.at(o,M,(x*.95,.62,1.0));A=M@rotation(z=x*a1,y=x*.10)
        for i,(L,ch,an) in enumerate(((3.5,3.7,a2),(3.6,3.3,a3),(2.9,2.3,0))):
            w.box(q,A,(x*L/2,0,0),(L/2,.17-.03*i,.2-.03*i),hide);w.box(q,A,(x*L/2,-.03,-ch/2),(L/2,.035,ch/2),skin,.05);w.box(q,A,(x*L,-.02,-ch*.46),(.07,.07,ch*.5),belly);q=w.at(q,A,(x*L,0,0));A=A@rotation(z=x*an,y=x*.09)
        rows+=w.rows
    return rows
def whale(d,f,fps,g):
    """Sky whale that carries a garden on its back."""
    t=f/fps;o,M=heading(d,f,1.2);s=d.get('scale',1);back=d.get('color',(.060,.125,.235));belly=(.66,.72,.78);moss=(.10,.24,.05);r=Rig(o,M,s,g);prof=(1.7,2.5,3.0,3.1,2.8,2.2,1.5,.95,.6);q=o+M@(np.array([0,0,7.4])*s);A=M@rotation(y=pi)
    for i,w in enumerate(prof):
        A=A@rotation(x=.034*sin(t*1.5-i*.55));L=2.0;r.box(q,A,(0,0,L/2),(w,w*.78,L/2+.1),back,0,.03);r.box(q,A,(0,-w*.62,L/2),(w*.86,w*.34,L/2+.08),belly)
        for k in (-.5,0,.5):r.box(q,A,(k*w,-w*.98,L/2),(.09,.06,L/2),back)
        if 1<=i<=5:
            r.box(q,A,(0,w*.82,L/2),(w*.72,.22,L/2+.06),moss);k=np.random.default_rng(i)
            for j in range(3):x,z,h=k.uniform(-w*.5,w*.5),k.uniform(.2,1.8),k.uniform(.5,1.5);r.box(q,A,(x,w*.95+h/2,z),(.13,h/2,.13),(.16,.09,.05));r.box(q,A,(x,w*.95+h+.35,z),(.62,.5,.62),((.95,.42,.62) if (i+j)%2 else (.85,.50,.08)))
        if i==1:
            for x in (-1,1):
                r.box(q,A,(-x*w*1.0,-.35,.9),(.08,.17,.2),(.9,.95,1),1.2);F=A@rotation(z=-x*(.38+.24*sin(t*1.5)),y=x*.35);b=q+A@(np.array([x*w*.9,-w*.45,2.4])*s);r.box(b,F,(x*1.9,0,.5),(1.9,.14,.85),back);r.box(b,F,(x*4.3,0,.95),(.9,.11,.6),back)
        q=q+A@(np.array([0,0,L])*s)
    for x in (-1,1):F=A@rotation(y=-x*.45,z=.0);r.box(q,F,(x*1.7,0,.7),(1.7,.13,.8),back)
    return r.rows
def crystal(d,f,fps,g):
    """Spinning core inside a counter-rotating frame."""
    t=f/fps+d.get('phase',0);o,_=heading(d,f);s=d.get('scale',1);c=d.get('color',(1,.30,1.1));o=o+[0,.28*sin(t*2)*s,0];r=Rig(o,np.eye(3),s,g);A=rotation(y=t*1.6)@rotation(x=.955)@rotation(y=.785);B=rotation(y=-t*2.3)@rotation(z=.955)@rotation(y=.785);r.box(o,B,(0,0,0),(.34,.34,.34),c,d.get('power',8));frame=(.55,.60,.72)
    for i in range(3):
        for u in (-1,1):
            for v in (-1,1):p=[0,0,0];h=[.055]*3;p[(i+1)%3]=u*.78;p[(i+2)%3]=v*.78;h[i]=.83;r.box(o,A,p,h,frame,.25,.3)
    return r.rows
def jelly(d,f,fps,g):
    """Pulsing jellyfish with trailing tentacles, for seas and skies."""
    t=f/fps+d.get('phase',0);o,M=heading(d,f);s=d.get('scale',1);c=np.array(d.get('color',(.20,.85,1.0)));k=.5+.5*sin(t*2.3);o=o+[0,.5*sin(t*1.15)*s,0];M=rotation(y=t*.25);r=Rig(o,M,s,g)
    for i,(w,h) in enumerate(((1.0,.16),(.92,.2),(.74,.2),(.46,.16))):w*=1+.13*(k-.5)*(2-i*.6);r.box(o,M,(0,.22*i+.05*k,0),(w,h,w),c*(.30+.08*i),.9);
    r.box(o,M,(0,-.02,0),(.45,.12,.45),c,5)
    for j in range(7):
        a=j*.898;q=r.at(o,M,(.68*cos(a),-.1,.68*sin(a)));A=M
        for n in range(5):A=A@rotation(x=.20*sin(t*2.1-n*.8+j),z=.20*cos(t*1.8-n*.7+j));r.box(q,A,(0,-.24,0),(.055,.25,.055),c*(.8-.1*n),1.2-.18*n);q=r.at(q,A,(0,-.46,0))
    return r.rows
def car(d,f,fps,g):
    """Hover car with underglow."""
    o,M=heading(d,f,2);s=d.get('scale',1);c=d.get('color',(.05,.05,.07));n=d.get('neon',(.05,.9,1.1));r=Rig(o,M,s,g);o=o+[0,.06*sin(f/fps*3+d.get('phase',0)),0];r.box(o,M,(0,0,0),(.95,.24,2.1),c,0,.25);r.box(o,M,(0,.38,-.25),(.74,.22,1.05),(.02,.03,.05),0,.45);r.box(o,M,(0,-.28,0),(.8,.05,1.8),n,5);r.box(o,M,(0,.05,2.1),(.8,.07,.05),(1,.95,.85),12);r.box(o,M,(0,.05,-2.1),(.85,.06,.05),(1,.05,.05),10)
    for x in (-1,1):r.box(o,M,(x*1.02,-.05,-1.2),(.14,.2,.6),c,0,.2);r.box(o,M,(x*1.02,-.05,-1.85),(.10,.14,.08),n,9)
    return r.rows
def golem(d,f,fps,g):
    """Walking stone golem with a lit core."""
    t=f/fps;o,M=heading(d,f);s=d.get('scale',1);c=d.get('color',(.09,.085,.10));e=d.get('glow',(1,.32,.04));r=Rig(o,M,s,g);w=sin(t*2.6) if len(d.get('path',[]))>1 else .12*sin(t*1.5);o=o+[0,(2.5+.08*abs(w))*s,0];r.box(o,M,(0,1.1,0),(1.25,.95,.75),c);r.box(o,M,(0,1.15,.70),(.42,.42,.1),e,5);r.box(o,M,(0,-.1,0),(.75,.45,.55),c);r.box(o,M,(0,2.35,.25),(.5,.42,.48),c)
    for x in (-1,1):
        r.box(o,M,(x*.22,2.4,.72),(.12,.08,.05),e,8);A=M@rotation(x=x*w*.55-d.get('raise',0)*2.6,z=x*.10);q=r.at(o,M,(x*1.65,1.75,0));r.box(q,A,(0,-.6,0),(.38,.72,.4),c);r.box(q,A,(0,-1.75,.08),(.5,.62,.52),c);r.box(q,A,(0,-1.2,.05),(.42,.07,.44),e,4);B=M@rotation(x=-x*w*.5);q=r.at(o,M,(x*.5,-.4,0));r.box(q,B,(0,-.95,0),(.4,1.0,.45),c);r.box(q,B,(0,-1.95,.12),(.48,.18,.6),c)
    return r.rows
def shard_ring(d,f,fps,g):
    """Floating debris that orbits a point, for summons and gates."""
    t=f/fps;o,_=heading(d,f);s=d.get('scale',1);r=Rig(o,np.eye(3),s,g);n=d.get('count',14);R=d.get('radius',3);k=float(np.ravel(track(d.get('spread',[[0,1]]),f))[0])
    for i in range(n):q=np.random.default_rng(i+d.get('seed',0));a=i*2*pi/n+t*d.get('spin',.8);h=q.uniform(-.8,.8)*d.get('height',1.4);w=q.uniform(.10,.30);A=rotation(q.uniform(0,6)+t*q.uniform(.5,2),q.uniform(0,6)+t,0);r.box(o,np.eye(3),(0,0,0),(1e-4,1e-4,1e-4),(0,0,0)) if k<.01 else r.rows.append(plain(o+np.array([cos(a)*R*k,h+.2*sin(t*2+i),sin(a)*R*k])*s,np.array([w,w*1.4,w])*s*min(1,k*2),A,d.get('color',(.05,.045,.06)) if i%3 else d.get('glow',(.7,.2,1.3)),0 if i%3 else 2.4,.1,g,.7))
    return r.rows
KINDS=dict(dragon=dragon,whale=whale,crystal=crystal,jelly=jelly,car=car,golem=golem,shard_ring=shard_ring)
from creature_bridge import draw as studio_rig
for key in ['dragon', 'whale', 'crystal', 'jelly', 'car', 'golem', 'shard_ring', 'phoenix', 'serpent', 'spider', 'wolf', 'steed', 'stag', 'ghost', 'mech', 'drone', 'ufo', 'airship', 'manta', 'bats', 'butterflies', 'slime', 'turret', 'meteor', 'snowman', 'train', 'chest', 'gate', 'drums', 'throne', 'anvil']:KINDS.setdefault(key,studio_rig)
def stage(p,f,start=0):
    rows=[];g=1000
    for d in p.get('creatures',[]):
        if d['kind'] not in KINDS:raise ValueError('Unknown creature '+d['kind'])
        if d.get('from',0)<=f<d.get('until',1e9):rows+=KINDS[d['kind']](d,f,p['fps'],g)
        g+=8
    return rows
