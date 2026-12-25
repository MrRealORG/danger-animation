"""Jointed actors, gear and creatures, all built from textured boxes.

Every box is one 36-float row understood by world.cpp. Actors keep their skin
and overlay layer. Limbs are split at the elbow and knee, feet plant themselves
on the ground, and a filler box hides the gap in a bent joint.
"""
import math
from functools import lru_cache
import numpy as np
from math import sin,cos,pi,radians
import clips
ROW=36
I3=np.eye(3)
def rot(x=0,y=0,z=0):
    cx,sx,cy,sy,cz,sz=cos(radians(x)),sin(radians(x)),cos(radians(y)),sin(radians(y)),cos(radians(z)),sin(radians(z))
    # Ry @ Rz @ Rx, the same order as the 0.2 engine.
    return np.array([[cy*cz,-cy*sz*cx+sy*sx,cy*sz*sx+sy*cx],[sz,cz*cx,-cz*sx],[-sy*cz,sy*sz*cx+cy*sx,-sy*sz*sx+cy*cx]])

# ---- materials: (base colour, second colour, pattern, glow) ----------------------
MATS={
 'steel':([196,206,216],[150,160,174],'edge'),'dark':([44,44,54],[28,28,36],'noise'),'black':([22,20,26],[12,11,15],'noise'),'gold':([246,196,64],[186,122,28],'edge'),'leather':([112,66,38],[78,44,26],'noise'),
 'wood':([140,98,58],[104,70,40],'grain'),'white':([236,240,246],[204,212,224],'noise'),'bone':([226,216,190],[186,172,142],'noise'),'red':([206,24,34],[138,10,22],'noise'),'blue':([44,92,200],[28,54,140],'noise'),
 'cloth-red':([176,16,28],[116,8,18],'grain'),'cloth-black':([34,32,42],[20,19,26],'grain'),'cloth-blue':([40,74,168],[24,44,112],'grain'),'fur':([148,146,150],[104,102,110],'fur'),'fur-dark':([74,68,72],[46,42,48],'fur'),'cream':([222,214,200],[190,180,164],'fur'),
 'ember':([255,150,40],[255,72,10],'glow'),'plasma':([120,240,255],[30,140,255],'glow'),'void':([210,110,255],[110,20,240],'glow'),'blood':([255,60,50],[220,8,24],'glow'),'holy':([255,240,180],[255,196,70],'glow'),'acid':([190,255,90],[80,210,20],'glow'),'pink':([255,130,220],[255,30,150],'glow'),'glowwhite':([255,255,255],[220,235,255],'glow'),
 'magma':([52,38,38],[255,110,20],'crack'),'magma-hot':([92,38,26],[255,170,50],'crack'),'frostrock':([88,122,156],[130,230,255],'crack'),'voidrock':([40,28,58],[190,70,255],'crack'),'moss':([86,96,84],[60,140,50],'noise'),'stone':([128,128,132],[96,96,102],'noise'),
 'scale-red':([170,26,28],[96,10,18],'scale'),'scale-black':([52,46,62],[26,22,34],'scale'),'scale-ice':([140,200,236],[74,130,196],'scale'),'scale-green':([64,146,70],[30,84,44],'scale'),'belly':([226,176,110],[180,124,70],'plate'),'belly-ice':([226,240,250],[170,200,226],'plate'),
 'web-red':([150,30,26],[96,12,16],'web'),'web-ice':([150,214,246],[90,150,216],'web'),'web-black':([74,42,92],[38,20,52],'web'),'chitin':([48,38,44],[26,20,26],'scale'),'slime':([110,220,90],[62,168,58],'noise'),'glass':([170,220,240],[130,190,220],'edge'),
 'circuit':([26,30,40],[60,240,255],'circuit'),'circuit-red':([30,22,28],[255,50,60],'circuit'),
}
@lru_cache(None)
def texture(name):
    base,alt,kind=MATS[name];rng=np.random.default_rng(sum(map(ord,name))*7+3);n=16;a,b=np.array(base,float),np.array(alt,float)
    k=rng.random((n,n));y,x=np.mgrid[0:n,0:n];glow=np.zeros((n,n),bool)
    if kind=='noise':m=k*.8
    elif kind=='grain':m=.35*k+.45*((x+rng.integers(0,2,(n,1)))%4==0)
    elif kind=='fur':m=.75*k*(1+.5*((x*3+y*5)%4==0))
    elif kind=='edge':m=.25*k+.55*((x+y)%8>5)
    elif kind=='scale':m=np.where((y%4==3)|((x+2*((y//4)%2))%4==0),.92,.32*k+.1*(y%4))
    elif kind=='plate':m=np.where(y%4==3,.95,.25*k)
    elif kind=='web':m=np.where((x%8==0)|(y%16==15),1.,.35*k+.25*(x%8)/8)
    elif kind=='glow':m=.9*k;glow[:]=True
    elif kind=='crack':
        walk=np.zeros((n,n),bool)
        for s in range(3):
            i,j=rng.integers(0,n,2)
            for _ in range(10):walk[i%n,j%n]=True;i+=rng.integers(-1,2);j+=rng.choice([-1,1,1])
        base2=a*(.75+.4*k[:,:,None]);img=np.where(walk[:,:,None],b*(.8+.2*k[:,:,None]),base2);return _pack(img,walk)
    elif kind=='circuit':
        w=((x%5==2)&(k>.25))|((y%7==3)&(k>.35));img=np.where(w[:,:,None],b,a*(.8+.4*k[:,:,None]));return _pack(img,w)
    else:m=k
    return _pack(a+(b-a)*np.clip(m,0,1)[:,:,None],glow)
def _pack(rgb,glow):
    im=np.zeros((16,16,4),np.uint8);im[:,:,:3]=np.clip(rgb,0,255);im[:,:,3]=np.where(glow,250,255);return np.ascontiguousarray(im)

class Frame:
    """Collects box rows and surfaces for one rendered sample."""
    def __init__(self,first):self.rows=[];self.surfaces=[];self.next=first
    def box(self,c,h,R,mat,emit=0,tint=(1,1,1),flash=0,size=None):
        if self.next>=8192:raise ValueError('Too many boxes in one frame')
        s=np.minimum(1,np.maximum(1,np.asarray(size if size is not None else np.asarray(h)*32))/16);w,l,d=s
        uv=np.array([[0,0,d,l],[0,0,d,l],[0,0,w,d],[0,0,w,d],[0,0,w,l],[0,0,w,l]],np.float32)
        tex=texture(mat) if isinstance(mat,str) else mat
        self.surfaces.append((self.next,tex,uv))
        self.rows.append([*c,*h,*R.T.ravel(),0,0,1,1,1,0,0,0,0,0,0,0,0,self.next,0,emit,*tint,0,flash]);self.next+=1
class Bones:
    """Tiny transform hierarchy. Units are model pixels until `scale`."""
    def __init__(self,frame,p,R,scale=1/16,flash=0,tint=(1,1,1)):self.f=frame;self.s=scale;self.t={'root':(np.asarray(R),np.asarray(p,float))};self.flash=flash;self.tint=tint
    def bone(self,name,parent,at,r=(0,0,0),stretch=1):
        R,p=self.t[parent];self.t[name]=(R@rot(*r),p+R@np.asarray(at,float)*self.s);return name
    def box(self,bone,c,size,mat,r=None,emit=0,tint=None):
        R,p=self.t[bone];Q=R if r is None else R@rot(*r);self.f.box(p+R@np.asarray(c,float)*self.s,np.asarray(size,float)*.5*self.s,Q,mat,emit,tint or self.tint,self.flash,size)
    def point(self,bone,off=(0,0,0)):
        R,p=self.t[bone];return p+R@np.asarray(off,float)*self.s

# ---- gear ----------------------------------------------------------------
def _blade(b,bone,mat,core,length,width,guard,emit=0,curve=0):
    b.box(bone,[0,0,-1],[1.1,1.1,5],'leather');b.box(bone,[0,0,-3.9],[1.6,1.6,1],guard);b.box(bone,[0,0,2],[1.4,4.4 if width<3 else 7,1],guard)
    n=max(3,int(length/4));step=length/n
    for i in range(n):
        k=i/(n-1);w=width*(1-.10*k) if i<n-1 else width*.55;b.box(bone,[0,curve*k*k,2.6+step*(i+.5)],[.62,w,step+.02],mat,emit=emit)
        if core and i<n-1:b.box(bone,[0,curve*k*k,2.6+step*(i+.5)],[.80,w*.34,step+.02],core,emit=.9)
def gear(b,name,t,pose,cfg):
    """Attach a named accessory. Returns points used by trails and effects."""
    kind=name if isinstance(name,str) else name['kind'];o={} if isinstance(name,str) else name;hand=o.get('hand','handR')
    a=clips.AT;wing=pose[a['wing']];cape=pose[a['cape']]
    blades={'sword':('steel',None,20,2.6,'gold',0,0),'katana':('steel','plasma',25,1.7,'black',0,2.2),'flame-blade':('ember','holy',25,3.0,'black',.5,0),'frost-blade':('plasma','glowwhite',25,3.0,'steel',.35,0),'void-blade':('void','pink',26,2.8,'black',.45,1.2),'blood-blade':('blood','ember',26,3.0,'black',.45,0),'greatsword':('dark','blood',33,5.6,'black',0,0),'energy-sword':('glowwhite','plasma',24,1.5,'dark',1.2,0)}
    if kind in blades:
        m,core,l,w,g,e,c=blades[kind];_blade(b,hand,m,core,l,w,g,e,c);return {'base':b.point(hand,[0,0,5]),'tip':b.point(hand,[0,c,l+2])}
    if kind=='scythe':
        b.box(hand,[0,0,4],[1.2,1.2,36],'dark');b.box(hand,[0,-1,21],[1.8,4,2.4],'blood',emit=.6)
        for i in range(5):b.box(hand,[0,-3-i*3.4,21.5-i*i*.55],[.7,3.7,3.4-i*.5],'steel' if i<4 else 'blood',r=[-i*8,0,0]);
        return {'base':b.point(hand,[0,-4,20]),'tip':b.point(hand,[0,-19,14])}
    if kind=='staff':
        b.box(hand,[0,0,4],[1.2,1.2,34],'wood');b.box(hand,[0,0,20],[3,3,1.4],'gold')
        q=b.bone('orb_'+hand,hand,[0,0,25],[t*70,t*90,0]);b.box(q,[0,0,0],[3.4,3.4,3.4],o.get('mat','void'),emit=1.1)
        for i in range(3):b.bone('st%d'%i,hand,[0,0,25],[0,0,t*150+i*120]);b.box('st%d'%i,[4.4,0,0],[1.1,1.1,2.4],'gold')
        return {'base':b.point(hand,[0,0,22]),'tip':b.point(hand,[0,0,25])}
    if kind=='hammer':
        b.box(hand,[0,0,4],[1.4,1.4,28],'wood');b.box(hand,[0,0,19],[7,12,7.5],'stone');b.box(hand,[0,0,19],[7.4,3,7.9],'gold');b.box(hand,[0,6.4,19],[5.6,1,6],'plasma',emit=.8);b.box(hand,[0,-6.4,19],[5.6,1,6],'plasma',emit=.8);return {'base':b.point(hand,[0,-7,19]),'tip':b.point(hand,[0,7,19])}
    if kind=='shield':
        q='foreL';b.box(q,[2.7,-3,0],[1.1,13,10],'dark',r=[0,0,0]);b.box(q,[3.2,-3,0],[1,10,7],'red');b.box(q,[3.8,-3,0],[.8,3.4,3.4],'gold');return {}
    if kind in ('demon-wings','angel-wings','energy-wings','ice-wings'):
        bone_m,web,e={'demon-wings':('black','web-red',0),'angel-wings':('white','white',0),'energy-wings':('plasma','plasma',.5),'ice-wings':('scale-ice','web-ice',.15)}[kind]
        flap=o.get('flap',1)*(18*sin(t*o.get('speed',3.4)))+10*wing;size=o.get('scale',1)
        for s in (-1,1):
            r1=b.bone('wa%d'%s,'chest',[1.6*s,4,-2.4],[0,s*(9+flap*.55),s*(27+flap*.7)]);r2=b.bone('wb%d'%s,r1,[11*s*size,0,0],[0,s*(5+flap*.4),-s*(38+flap*.35)])
            b.box(r1,[5.5*s*size,0,0],[11*size,1.5,1.5],bone_m,emit=e);b.box(r2,[7*s*size,0,0],[14*size,1.2,1.2],bone_m,emit=e)
            if kind=='angel-wings' or kind=='energy-wings':
                for i in range(5):L=(12-i*.4)*size;b.box(r1,[(1.6+i*2.2)*s*size,-L*.42,-.2*i],[2.1*size,L,.55],web,r=[0,0,s*(3+i*2)],emit=e)
                for i in range(7):L=(13-abs(i-2)*1.4)*size;b.box(r2,[(1+i*2.0)*s*size,-L*.42,-.15*i],[1.9*size,L,.5],web,r=[0,0,s*(4+i*5)],emit=e)
            else:
                for i in range(3):L=(11+i*.6)*size;b.box(r1,[(2+i*3.5)*s*size,-L*.46,0],[3.5*size,L,.32],web,emit=e)
                for i in range(4):L=(12.4-i*2.5)*size;b.box(r2,[(1.8+i*3.4)*s*size,-L*.46,0],[3.4*size,L,.32],web,r=[0,0,s*i*3],emit=e);b.box(r2,[(3.5+i*3.4)*s*size,-L*.48,0],[.6,L*1.04,.6],bone_m,r=[0,0,s*i*3],emit=e)
        return {}
    if kind=='cape':
        m=o.get('mat','cloth-red');par='chest';swing=min(82,max(3,cape*.9))
        for i in range(6):
            q=b.bone('cp%d'%i,par,[0,6.2,-2.6] if not i else [0,-3.1,0],[swing*(.42 if not i else .115)+3.4*sin(t*5.2-i*.9)*(i+1)*.22,0,1.3*sin(t*3.1-i*.7)]);b.box(q,[0,-1.6,0],[9.4+i*.42,3.5,.55],m);par=q
        return {}
    if kind=='halo':
        q=b.bone('halo','head',[0,11+.5*sin(t*2.4),0],[8,t*60,0])
        for i in range(10):b.bone('hl%d'%i,q,[0,0,0],[0,i*36,0]);b.box('hl%d'%i,[0,0,4.6],[3.1,.8,.9],o.get('mat','holy'),emit=1.2)
        return {}
    if kind=='crown':
        for i in range(8):b.bone('cr%d'%i,'head',[0,8.6,0],[0,i*45,0]);b.box('cr%d'%i,[0,1.2 if i%2 else .6,4.5],[3.8,2.6 if i%2 else 1.5,.7],'gold');
        return {}
    if kind=='horns':
        for s in (-1,1):q=b.bone('hn%d'%s,'head',[3.4*s,8,1],[-20,0,-s*24]);b.box(q,[0,1.6,0],[1.8,3.6,1.8],'black');q=b.bone('hm%d'%s,q,[0,3.2,0],[-28,0,s*30]);b.box(q,[0,1.4,0],[1.3,3.2,1.3],'blood',emit=.35)
        return {}
    if kind=='tail':
        par='hip'
        for i in range(7):q=b.bone('tl%d'%i,par,[0,1,-2] if not i else [0,0,-2.6],[(-34 if not i else 9)+5*sin(t*2.6-i*.6),7*sin(t*3.2-i*.7),0]);b.box(q,[0,0,-1.4],[1.7-i*.15,1.7-i*.15,3],'black' if i<6 else 'blood');par=q
        return {}
    if kind=='visor':b.box('head',[0,4.4,4.4],[8.8,1.7,.9],o.get('mat','plasma'),emit=.45);b.box('head',[0,4.6,0],[9.3,1.1,8.4],'black');return {}
    if kind=='headphones':
        for s in (-1,1):b.box('head',[4.9*s,4,0],[1.4,4,4],'black');b.box('head',[5.7*s,4,0],[.5,2.2,2.2],o.get('mat','pink'),emit=1)
        b.box('head',[0,9.3,0],[10.4,1,2],'black');return {}
    if kind=='jetpack':
        for s in (-1,1):b.box('chest',[2.2*s,2,-4],[3.4,9,3.4],'steel');b.box('chest',[2.2*s,-3.4,-4],[2.4,2.4,2.4],'dark')
        b.box('chest',[0,3,-3.4],[2,5,2],'red');return {'base':b.point('chest',[-2.2,-5,-4]),'tip':b.point('chest',[2.2,-5,-4])}
    if kind=='orbs':
        for i in range(o.get('count',5)):
            an=t*1.8+i*2*pi/o.get('count',5);q=b.bone('ob%d'%i,'hip',[13*cos(an),6+3*sin(an*2+t),13*sin(an)],[t*90+i*40,t*120,0]);b.box(q,[0,0,0],[2,2,2],o.get('mat','plasma'),emit=1.3)
        return {}
    raise ValueError('Unknown gear '+str(kind))
GEAR='sword katana flame-blade frost-blade void-blade blood-blade greatsword energy-sword scythe staff hammer shield demon-wings angel-wings energy-wings ice-wings cape halo crown horns tail visor headphones jetpack orbs'.split()

def between(A,B):
    """Rotation halfway between two bones."""
    U,_,V=np.linalg.svd(A+B);return U@V
# ---- jointed actor ---------------------------------------------------------
def actor(frame,a,idx,f,fps,track,legacy):
    """Build one jointed actor. Returns the bone table and gear points."""
    v=clips.pose(a.get('clips'),f,fps).copy();A=clips.AT
    val=lambda k:float(track(a.get(k,[[0,0]]),f)[0])
    for k,d in a.get('bones',{}).items():
        k={'leftArm':'armL','rightArm':'armR','leftLeg':'legL','rightLeg':'legR'}.get(k,k)
        if k in A:v[A[k]:A[k]+3]+=track(d,f)
    v[A['head']]+=val('headPitch');v[A['head']+1]+=val('headYaw')
    s=a.get('scale',1)/16;yaw=val('bodyYaw');at=track(a['position'],f);flash=val('flash') if 'flash' in a else 0;tint=tuple(a.get('tint',(1,1,1)))
    b=Bones(frame,at,rot(0,yaw,0),s,flash,tint);arm=3 if a['arms']=='slim' else 4;ang=lambda k:v[A[k]:A[k]+3]
    def solve(y):
        b.bone('hip','root',[v[A['x']],y,v[A['z']]],ang('hip'));b.bone('torso','hip',[0,0,0],ang('torso'));b.bone('chest','torso',[0,5,0],ang('chest'));b.bone('head','chest',[0,7,0],ang('head'))
        for q,m in (('R',-1),('L',1)):
            b.bone('arm'+q,'chest',[m*(4+arm/2),5,0],ang('arm'+q));b.bone('fore'+q,'arm'+q,[0,-4,0],ang('fore'+q));b.bone('hand'+q,'fore'+q,[0,-5,0],ang('hand'+q))
            b.bone('leg'+q,'hip',[m*2,0,0],ang('leg'+q));b.bone('shin'+q,'leg'+q,[0,-6,0],ang('shin'+q))
    solve(12)
    # Plant the lowest corner on the ground unless the clip is airborne.
    low=1e9;ground=at[1]
    for bone,c,h in (('shinR',[0,-3,0],[2,3,2]),('shinL',[0,-3,0],[2,3,2]),('head',[0,4,0],[4,4,4]),('chest',[0,3.5,0],[4,3.5,2]),('foreR',[0,-3,0],[2,3,2]),('foreL',[0,-3,0],[2,3,2]),('torso',[0,0,0],[4,2,2]),('legR',[0,-3,0],[2,3,2]),('legL',[0,-3,0],[2,3,2])):
        R,p=b.t[bone];low=min(low,p[1]+(R[1]@np.array(c))*s-np.abs(R[1])@np.array(h)*s)
    for q in 'RL':low=min(low,b.t['shin'+q][1][1]-np.abs(between(b.t['leg'+q][0],b.t['shin'+q][0])[1])@np.array([1.96,1.9,1.96])*s)
    air=v[A['air']];solve(12+v[A['y']]-(low-ground)/s*(1-air))
    old=a['_legacy'];eye=a.get('eyes',{});gaze=track(eye.get('gaze',[[0,0]]),f,True)[0];blink=any(0<=f-t<2.2 for t in eye.get('blinks',[]));mouth=track(a.get('mouth',[[0,0]]),f,True)[0]
    emit=val('glow') if 'glow' in a else 0
    def part(bone,c,dims,base,coat,head=False,mirror=False,cut=0,cap=None):
        R,p=b.t[bone];center=p+R@np.asarray(c,float)*s
        for k,uv in enumerate((base,coat)):
            if k and (not uv or not a.get('layer',True)):continue
            grow=(.5 if head else .25) if k else 0;half=(np.array(dims)/2+grow)*s
            if k and cut:half[1]=(dims[1]/2+(.13 if cut else 0))*s
            u,w=uv;frame.rows.append([*center,*half,*R.T.ravel(),u,w+(cap or 0),*dims,k,head and not k,eye.get('x',9),eye.get('y',12),eye.get('height',0),gaze,blink,mirror,idx,mouth,emit,*tint,w,flash])
    def joint(upper,lower,pivot,w,d,uv,mirror):
        # Half-angle filler so a bent elbow or knee has no gap.
        p=b.t[lower][1];R=between(b.t[upper][0],b.t[lower][0]);h=np.array([w/2-.04,d/2-.10,d/2-.04])*s
        frame.rows.append([*p,*h,*R.T.ravel(),uv[0],uv[1]+pivot,w,2,d,0,0,9,12,0,0,0,mirror,idx,0,emit,*tint,uv[1]+4+pivot,flash])
    part('torso',[0,2.5,0],[8,5,4],[16,16],None if old else [16,32],cut=1,cap=7);part('chest',[0,3.5,0],[8,7,4],[16,16],None if old else [16,32],cut=1)
    part('head',[0,4,0],[8,8,8],[0,0],[32,0],True)
    for q,m in (('R',-1),('L',1)):
        left=m==1 and not old;flip=m==1 and old
        leg,lcoat=([16,48],[0,48]) if left else ([0,16],None if old else [0,32]);ar,acoat=([32,48],[48,48]) if left else ([40,16],None if old else [40,32])
        part('leg'+q,[0,-3,0],[4,6,4],leg,lcoat,mirror=flip,cut=1);part('shin'+q,[0,-3,0],[4,6,4],leg,lcoat,mirror=flip,cut=1,cap=6);joint('leg'+q,'shin'+q,5,4,4,leg,flip)
        part('arm'+q,[0,-1,0],[arm,6,4],ar,acoat,mirror=flip,cut=1);part('fore'+q,[0,-3,0],[arm,6,4],ar,acoat,mirror=flip,cut=1,cap=6);joint('arm'+q,'fore'+q,5,arm,4,ar,flip)
    pts={}
    for g in a.get('gear',[]):
        cfg={} if isinstance(g,str) else g
        if 'from' in cfg and not cfg['from']<=f<cfg.get('to',1e9):continue
        pts[g if isinstance(g,str) else g['kind']]=gear(b,g,f/fps,v,cfg)
    return b,pts

# ---- creatures -------------------------------------------------------------
def dragon(b,t,m,c):
    kind=c.get('skin','red');S,B,W,E={'red':('scale-red','belly','web-red','ember'),'ice':('scale-ice','belly-ice','web-ice','plasma'),'void':('scale-black','voidrock','web-black','void'),'green':('scale-green','belly','web-red','acid')}[kind]
    w=t*(4.2 if m!='glide' else 1.1);fl=sin(w)*(1 if m!='glide' else .25);roar=c.get('roar',0);perch=m=='perch'
    if perch:fl=.15*sin(t*1.6)
    b.bone('body','root',[0,-3*fl,0],[-6 if not perch else -18,0,2*sin(t*.9)]);b.box('body',[0,0,0],[15,13,26],S);b.box('body',[0,-6,0],[11,3,24],B)
    for i in range(6):b.box('body',[0,8,10-i*4.4],[1.6,5-abs(i-2)*.5,2.4],'black',r=[-24,0,0])
    par='body'
    for i in range(6):
        q=b.bone('neck%d'%i,par,[0,2,13] if not i else [0,0,4.4],[(-20 if i<3 else 17)+3*sin(w-i*.6)+roar*3.5,3.4*sin(t*1.3-i*.5),0]);z=8.4-i*.6;b.box(q,[0,0,2.2],[z,z,5.6],S);b.box(q,[0,-z/2+.3,2.2],[z*.7,1.4,5.4],B);b.box(q,[0,z/2+1,2.2],[1.2,2.6,2],'black',r=[-24,0,0]);par=q
    b.bone('head',par,[0,1,4.4],[10+4*sin(t*1.1)+roar*4,0,0]);b.box('head',[0,1.4,4.4],[9.4,7.4,10],S);b.box('head',[0,.4,12],[6.8,4.4,7.6],S);b.box('head',[0,3,15],[4.2,1.2,1.4],'black')
    b.bone('jaw','head',[0,-2.2,2],[10+roar*26+4*sin(t*2),0,0]);b.box('jaw',[0,-.8,7],[6.4,2,12],S);b.box('jaw',[0,.4,8],[4.2,.6,9],E,emit=.4+roar)
    for s in (-1,1):
        b.box('head',[4.4*s,3,6.2],[1.2,1.8,2.6],E,emit=1.6);b.box('head',[3.2*s,6.2,-1],[1.9,1.9,9],'bone',r=[24,s*10,0]);b.box('head',[2.7*s,-2.2,14.4],[.8,2.2,.8],'white');b.box('jaw',[2.6*s,.8,12],[.8,2,.8],'white')
        f1=(54*fl+8) if not perch else 40;a1=b.bone('w1%d'%s,'body',[6.5*s,5,5],[0,s*(8-6*fl),s*f1*.62]);b.box(a1,[10*s,0,0],[21,3,3],S)
        a2=b.bone('w2%d'%s,a1,[20*s,0,0],[0,s*(12+10*sin(w-1)),s*(34*sin(w-.7)-4 if not perch else -96)]);b.box(a2,[13*s,0,0],[27,2.2,2.2],S);b.box(a2,[25*s,1.4,1],[1.4,4,1.4],'bone')
        for i in range(4):b.box(a1,[(2.6+i*5)*s,-.2,-12+i*.6],[5.05,.5,24],W)
        for i in range(6):L=26-i*3.3;b.box(a2,[(2.2+i*4.4)*s,-.2,-L/2],[4.45,.45,L],W);b.box(a2,[(4.3+i*4.4)*s,0,-L/2],[.9,.9,L*1.04],S) if i%2 else None
        for z,n in ((7,'f'),(-8,'b')):
            l=b.bone('l%s%d'%(n,s),'body',[6*s,-4,z],[(38 if not perch else -10)+5*sin(w+z),0,s*8]);b.box(l,[0,-3.6,0],[4.6,8.6,5],S);k=b.bone('k%s%d'%(n,s),l,[0,-7.4,0],[(-52 if not perch else 14),0,0]);b.box(k,[0,-3,0],[3.6,7,3.6],S);b.box(k,[0,-6.6,2],[4.6,1.6,5.6],'black')
    par='body'
    for i in range(10):
        q=b.bone('tail%d'%i,par,[0,0,-12.5] if not i else [0,0,-4.8],[3.4*sin(w-1-i*.45)+(3 if perch else -1),6*sin(t*1.7-i*.45),0]);z=9*(1-i*.085);b.box(q,[0,0,-2.4],[z,z,5.4],S);b.box(q,[0,z/2+.8,-2.4],[1.1,2.4,2],'black',r=[24,0,0]) if i<8 else None;par=q
    b.box(par,[0,0,-7],[9,1.2,7],W);b.box(par,[0,0,-7],[1.4,1.8,9],E,emit=.6)
    return {'mouth':b.point('head',[0,-1,17]),'dir':b.t['head'][0]@np.array([0,-.12,1.])}
def golem(b,t,m,c):
    M,E={'magma':('magma','ember'),'frost':('frostrock','plasma'),'void':('voidrock','void'),'moss':('moss','acid')}[c.get('skin','magma')];k=c.get('_k',0)
    s=sin(t*3.4);w=1 if m=='walk' else 0;br=sin(t*1.7);p=dict(hip=0,la=-10+18*s*w,ra=-10-18*s*w,lf=-18,rf=-18,t=6+2*br,y=0)
    if m=='slam':
        u=(t%1.5)/1.5;up=clips.ease('outCubic',min(1,u/.42)) if u<.42 else 1-clips.ease('inQuart',min(1,(u-.42)/.14));p.update(la=-24-150*up,ra=-24-150*up,lf=-30*up-8,rf=-30*up-8,t=34-54*up)
    if m=='roar':p.update(la=20,ra=20,lf=-60,rf=-60,t=-16+3*sin(t*22))
    if m=='stagger':q=max(0,1-t*.9);p.update(t=-30*q,la=-60*q,ra=-50*q,y=0)
    if m=='collapse':q=clips.ease('inQuad',min(1,t/1.0));p.update(t=62*q,la=-30*q,ra=-34*q,y=-9*q)
    b.bone('hip','root',[0,17+p['y']-abs(s)*w,0],[0,6*s*w,2*s*w]);b.box('hip',[0,1,0],[14,6,10],M);b.bone('torso','hip',[0,4,0],[p['t'],0,0]);b.box('torso',[0,4,0],[13,8,9],M);b.box('torso',[0,14,0],[26,15,15],M);b.box('torso',[0,13,7.6],[7,7,1.4],E,emit=.9+.35*br);b.box('torso',[0,22,-2],[16,4,10],M)
    b.bone('head','torso',[0,20,6],[-p['t']*.7,8*sin(t*.8),0]);b.box('head',[0,2,2],[10,9,9],M)
    for q in (-1,1):
        b.box('head',[2.5*q,3,6.6],[2.2,1.8,.8],E,emit=2);b.box('torso',[12*q,22,0],[7,5,9],M,r=[0,0,-q*14]);b.box('torso',[13*q,26,0],[3,5,3],E,r=[0,0,-q*20],emit=.5)
        n='R' if q<0 else 'L';b.bone('arm'+n,'torso',[16*q,18,0],[p['ra' if q<0 else 'la'],0,q*9]);b.box('arm'+n,[0,-6,0],[8,15,9],M);b.bone('fore'+n,'arm'+n,[0,-13,0],[p['rf' if q<0 else 'lf'],0,0]);b.box('fore'+n,[0,-7,0],[10,15,11],M);b.box('fore'+n,[0,-3,0],[10.6,1.8,11.6],E,emit=.6);b.box('fore'+n,[0,-15.5,0],[11,5,12],M)
        l=(26*s if q>0 else -26*s)*w;b.bone('leg'+n,'hip',[5*q,-1,0],[l,0,q*2]);b.box('leg'+n,[0,-4,0],[7.4,9,8],M);b.bone('shin'+n,'leg'+n,[0,-8,0],[max(0,-l)*.9,0,0]);b.box('shin'+n,[0,-4,0],[8,9,9],M);b.box('shin'+n,[0,-7.4,2],[9,2.6,12],M)
    return {'mouth':b.point('head',[0,0,7]),'dir':b.t['head'][0]@np.array([0,0,1.]),'core':b.point('torso',[0,13,8])}
def spider(b,t,m,c):
    E=c.get('glow','blood');w=t*(9 if m=='walk' else 1.5);amp=1 if m=='walk' else .15
    b.bone('body','root',[0,9+.5*sin(w*2)*amp,0],[0,0,0]);b.box('body',[0,0,2],[8,6,8],'chitin');b.bone('ab','body',[0,1,-3],[-12+4*sin(w)*amp,0,0]);b.box('ab',[0,2,-7],[13,11,14],'chitin');b.box('ab',[0,7.8,-7],[4,1,6],E,emit=.8);b.bone('head','body',[0,0,6],[4,6*sin(t*1.4),0]);b.box('head',[0,0,3.4],[8,7,7],'chitin')
    for s in (-1,1):
        for i,(x,y) in enumerate(((1.2,1.6),(3,1),(2.2,-.4),(3.4,2.6))):b.box('head',[x*s,y,7.1],[1.2 if i else 1.6,1.1 if i else 1.6,.5],E,emit=2);
        b.box('head',[1.6*s,-3.4,7],[1.2,3.4,1.4],'black',r=[-14,0,0])
        for i in range(4):
            ph=w+(i%2)*pi+(s>0)*pi;y=(38-i*26)+16*sin(ph)*amp;l=b.bone('a%d%d'%(i,s),'body',[4*s,0,4-i*2.2],[0,-s*y,s*(34+12*max(0,cos(ph))*amp)]);b.box(l,[6*s,0,0],[12.5,1.9,1.9],'chitin');k=b.bone('b%d%d'%(i,s),l,[12*s,0,0],[0,0,-s*92]);b.box(k,[8*s,0,0],[17,1.4,1.4],'black');b.box(k,[1*s,0,0],[1.6,1.8,1.8],E,emit=.4)
    return {'mouth':b.point('head',[0,-2,8]),'dir':b.t['head'][0]@np.array([0,0,1.])}
def wolf(b,t,m,c):
    F,D,E={'grey':('fur','fur-dark','holy'),'shadow':('fur-dark','black','blood'),'frost':('white','scale-ice','plasma')}[c.get('skin','grey')];sp={'run':11,'walk':6,'sit':0,'idle':0,'howl':0}.get(m,0);w=t*sp;run=m=='run';a=(46 if run else 24)*(sp>0);sit=m=='sit' or m=='howl'
    b.bone('body','root',[0,10.5+(2*abs(sin(w)) if run else 0)-(1.5 if sit else 0),0],[(8*sin(w) if run else 0)-(34 if sit else 0),0,0]);b.box('body',[0,0,-3],[6.4,6.4,11],F);b.box('body',[0,.4,4],[8.2,8,7],F);b.box('body',[0,3.8,-1],[4,1.4,14],D)
    b.bone('neck','body',[0,2,7],[(-10 if not run else 6)+(30 if sit else 0)-(46 if m=='howl' else 0),12*sin(t*.9)*(not run),0]);b.box('neck',[0,2,2],[6.4,6.4,6],F);b.box('neck',[0,1,6],[3.4,3,4.6],'cream');b.box('neck',[0,2.2,8.2],[1.6,1.2,.8],'black');b.bone('jaw','neck',[0,-.4,4],[(24 if m=='howl' else 6+5*sin(t*7)*run),0,0]);b.box('jaw',[0,-.4,2],[2.8,1,4.4],'cream')
    for s in (-1,1):
        b.box('neck',[2.2*s,6,1],[2,2.6,1.2],D);b.box('neck',[1.9*s,3,5.05],[1.3,1,.4],E,emit=.2 if E=='holy' else 1.2)
        for z,o in ((4.5,0),(-6.5,pi*.9 if run else pi)):
            q=sin(w+o+(0 if run else (s>0)*pi)+(s>0)*.35*run);back=z<0;ang=a*q if not sit else (34 if not back else -46);l=b.bone('l%d%d'%(z,s),'body',[2.4*s,-2,z],[ang,0,0]);b.box(l,[0,-2.2,0],[2.6,5.6,2.8],F);k=b.bone('k%d%d'%(z,s),l,[0,-4.6,0],[max(0,-q)*a*.9 if not sit else (0 if not back else 80),0,0]);b.box(k,[0,-2,0],[2.1,4.8,2.2],D)
    q=b.bone('t1','body',[0,2,-8],[(18 if run else -28)+(40 if sit else 0),(22 if not run else 8)*sin(t*(8 if not run else 5)),0]);b.box(q,[0,0,-3],[2.8,2.8,6.4],F);q=b.bone('t2',q,[0,0,-6],[8,14*sin(t*8-.7),0]);b.box(q,[0,0,-2],[2.4,2.4,4.6],D)
    return {'mouth':b.point('neck',[0,1,9]),'dir':b.t['neck'][0]@np.array([0,0,1.])}
def wisp(b,t,m,c):
    M,E=c.get('mat','ember'),c.get('core','holy');b.bone('core','root',[0,18+2*sin(t*2.2),0],[0,t*30,0]);b.box('core',[0,2,0],[8,8,8],M,emit=.7);b.box('core',[2,3,4.2],[1.8,1.8,.4],'glowwhite',emit=2);b.box('core',[-2,3,4.2],[1.8,1.8,.4],'glowwhite',emit=2)
    for r in range(3):
        for i in range(4):q=b.bone('r%d%d'%(r,i),'root',[0,18-r*7+1.5*sin(t*3+i+r),0],[0,(t*(150-r*36)*(-1)**r+i*90),6*sin(t*2+i)]);b.box(q,[9-r*1.4,0,0],[2.2,9,2.2],E if (i+r)%2 else M,emit=.8)
    return {'mouth':b.point('core',[0,2,5]),'dir':b.t['core'][0]@np.array([0,0,1.])}
def slime(b,t,m,c):
    u=(t*1.25)%1;j=4*u*(1-u) if m!='idle' else 0;q=1+.26*sin(2*pi*u+1.2) if m!='idle' else 1+.06*sin(t*3);h=11*q;w=12/math.sqrt(q);M=c.get('mat','slime');b.bone('b','root',[0,h/2+j*15,0]);b.box('b',[0,0,0],[w,h,w],M);b.box('b',[0,0,0],[w*.62,h*.62,w*.62],'acid')
    for s in (-1,1):b.box('b',[w*.24*s,h*.14,w/2+.1],[2.2,2.6,.6],'black');b.box('b',[w*.24*s+.4,h*.2,w/2+.35],[.8,.8,.4],'white')
    b.box('b',[0,-h*.12,w/2+.1],[2.6,.9,.5],'black');return {'mouth':b.point('b',[0,0,w/2]),'dir':np.array([0,0,1.])}
def drone(b,t,m,c):
    E=c.get('glow','plasma');b.bone('b','root',[0,1.5*sin(t*2.6),0],[8*sin(t*1.7),0,7*sin(t*1.3)]);b.box('b',[0,0,0],[9,4,9],'circuit');b.box('b',[0,2.6,0],[5,1.6,5],'dark');b.box('b',[0,-.2,4.8],[4,2.2,1],E,emit=1.8);b.box('b',[0,-2.6,0],[2,1.6,2],E,emit=1)
    for x in (-1,1):
        for z in (-1,1):b.box('b',[6*x,.6,6*z],[7,1,1.4],'dark',r=[0,-45*x*z,0]);q=b.bone('p%d%d'%(x,z),'b',[8.4*x,2,8.4*z],[0,t*1300*x*z,0]);b.box(q,[0,0,0],[8,.35,1.1],'steel');b.box('b',[8.4*x,.7,8.4*z],[1.8,2.4,1.8],'dark');b.box('b',[8.4*x,-.8,8.4*z],[1,.6,1],E,emit=1.4)
    return {'mouth':b.point('b',[0,0,6]),'dir':b.t['b'][0]@np.array([0,0,1.])}
def bat(b,t,m,c):
    f=sin(t*17+c.get('_k',0));b.bone('b','root',[0,1.4*f,0],[10,0,0]);b.box('b',[0,0,0],[3,4,3],'fur-dark');b.box('b',[0,3,1],[3.6,3.2,3.2],'fur-dark')
    for s in (-1,1):b.box('b',[1.2*s,5.2,1],[1.1,1.6,.6],'black');b.box('b',[.8*s,3.4,2.7],[.7,.7,.3],'blood',emit=2);w=b.bone('w%d'%s,'b',[1.4*s,1,0],[0,0,s*46*f]);b.box(w,[2.8*s,0,0],[5.6,3.6,.4],'web-black');w=b.bone('v%d'%s,w,[5.4*s,0,0],[0,0,s*34*sin(t*17-.9)]);b.box(w,[2.6*s,.2,0],[5.2,2.8,.35],'web-black')
    return {'mouth':b.point('b',[0,3,3]),'dir':np.array([0,0,1.])}
def koi(b,t,m,c):
    a=sin(t*3.2);par=b.bone('h','root',[0,0,0],[0,10*a,0]);E=c.get('mat','holy');b.box('h',[0,0,2],[4,4,7],'white');b.box('h',[0,2.1,2],[3,.5,5],'red')
    for i in range(4):q=b.bone('s%d'%i,par,[0,0,-1.6 if not i else -3.6],[0,15*sin(t*3.2-.8*(i+1)),0]);b.box(q,[0,0,-1.8],[3.6-i*.7,3.8-i*.6,4],'red' if i%2 else 'white');par=q
    b.box(par,[0,0,-6],[.5,6,6],E,emit=.5)
    for s in (-1,1):b.box('h',[2.1*s,.8,4],[.4,.9,.9],'black');b.box('h',[3.6*s,-1,1],[4,.4,3],E,r=[0,0,s*(16+20*a)],emit=.5)
    return {'mouth':b.point('h',[0,0,6]),'dir':b.t['h'][0]@np.array([0,0,1.])}
CREATURES=dict(dragon=dragon,golem=golem,spider=spider,wolf=wolf,wisp=wisp,slime=slime,drone=drone,bat=bat,koi=koi)
def creature(frame,c,f,fps,track):
    name=c['rig']
    if name not in CREATURES:raise ValueError('Unknown creature '+str(name))
    at=track(c['position'],f);yaw=float(track(c.get('yaw',[[0,0]]),f)[0]);pitch=float(track(c.get('pitch',[[0,0]]),f)[0]);roll=float(track(c.get('roll',[[0,0]]),f)[0])
    mode,start=c.get('anim','idle'),0
    if isinstance(mode,list):
        for k,n in mode:
            if f>=k:start,mode2=k,n
        mode=mode2
    cfg={**c,'roar':float(track(c['roar'],f)[0]) if isinstance(c.get('roar'),list) else c.get('roar',0)};flash=float(track(c['flash'],f)[0]) if 'flash' in c else 0
    b=Bones(frame,at,rot(pitch,yaw,roll),float(track(c['scale'],f)[0] if isinstance(c.get('scale'),list) else c.get('scale',1))/16,flash,tuple(c.get('tint',(1,1,1))))
    return b,CREATURES[name](b,(f-start)/fps*c.get('speed',1)+c.get('offset',0),mode,cfg)
