from ghostfilm import *
from math import tau
def grip(a,f):
 b=skeleton(a,f)[0]
 sip=s(f,0,17)*(1-s(f,86,111))+s(f,311,329)*(1-s(f,345,360))
 p=mix(b['handR'][0]+[.063,.026,.167],b['head'][0]+b['head'][1]@[0,.047,.283]+[-.065,-.075,.146],sip)
 M=turn([-6-59*sip+17*s(f,170,191)*(1-s(f,222,243)),4,-7-9*sip])
 return p,M,p+M@[0,.158,.02]
class Lounge(Stage):
 def soda(self,a,f):
        self.group()
        B=self.box
        p,M,tab=grip(a,f)
        def B(c,d,*args,**kwargs):self.box(c,V(d)*.85,*args,**kwargs)
        def at(q):
            return p + M @ (V(q)*.85)

        for j in range(8):
            N = M @ turn([0, 22.5 * j, 0])
            B(p, [0.046, 0.326, 0.224], red, N, e=0.128, g=0.038)
            for t in (-1, 1):
                B(
                    at([0, t * 0.169, 0]),
                    [0.042, 0.02, 0.202],
                    (0.76, 0.78, 0.81),
                    N,
                    g=0.19,
                )
        for y in [-0.113, 0.108]:
            B(at([0, y, 0.113]), [0.092, 0.009, 0.006], ivory, M, e=0.44)
        B(at([0, 0.184, 0.023]), [0.058, 0.009, 0.061], black, M)
        B(at([0, 0.188, -0.036]), [0.039, 0.01, 0.071], steel, M)
        # Curved white pixel lettering running along the can.
        for j, row in enumerate(
            [
                "01110111010000110",
                "10000101010001001",
                "10000101010001111",
                "10000101010001001",
                "01110111011101001",
            ]
        ):
            for i, c in enumerate(row):
                if c == "1":
                    B(
                        at([0.013 * (j - 2), 0.011 * (i - 8), 0.114]),
                        [0.014, 0.012, 0.006],
                        ivory,
                        M,
                        e=0.5,
                    )

 def windows(self,f,power,burst):
    B=self.box
    self.group()
    B([0,2,-1.943],[9,4,.1],(.012,.014,.054))
    for i in range(-16,17):
        x=i*.24
        B([x,2,-1.82],[.16,4,.11],(.084,.038,.027))
    B([0,2.32,-1.72],[3.65,2.88,.12],black)
    B([0,2.32,-1.64],[3.53,2.76,.08],mix((.025,.14,.48),(.73,.008,.036),power),e=.88+burst*2.5)
    for i in range(-8,9):
        h=.46+.67*(1+sin(i*17))*.5
        B([i*.2,.93+h/2,-1.55],[.2,h,.05],(.012,.016,.036))
        for j in range(2+int(h*4)):
            if (j+i)%3:B([i*.2-.04,1+j*.121,-1.51],[.032,.047,.01],ice if j%3 else bronze,e=1.8)
    for x in [-1.73,-.84,.84,1.73]:
        B([x,2.3,-1.48],[.063,2.84,.12],black)
    for y in [.93,2.73,3.68]:
        B([0,y,-1.47],[3.61,.065,.14],black)
    for i in range(5):
        B([0,3.6-i*.095,-1.4],[3.55,.055,.16],cocoa,turn([-18,0,0]))
    for sign in [-1,1]:
        x=sign*1.94
        B([x,2,-1.42],[.029,3.52,.04],(1,.35,.08),e=5)
        self.tree(sign*1.97,-.54,1.26)
    B([0,3.965,.31],[8.99,.04,5.11],(.008,.007,.012),e=.45)
    for zz in (-1.34,-.73,-.12,.49,1.10,1.71,2.32):B([0,3.92,zz],[8.97,.09,.13],(.045,.012,.012))
    B([0,3.85,-1.58],[6,.04,.08],(1,.31,.07),e=4)
    B([0,.03,1.36],[3.7,.05,2.96],(.04,.026,.04))
    for x in [-1.68,1.68]:B([x,.062,1.36],[.024,.01,2.91],bronze)
 def expression(self,a,f):
    b,sc,_=skeleton(a,f);p,M=b['head']
    def px(x,y,z,w,h,c,e=0,ang=0):
        self.box(p+M@(V([x,y,z])*sc),V([w,h,.08])*sc,c,M@turn([0,0,ang]),e,r=.26)
    if a['name']=='GamerGG19':
        smirk=s(f,130,149)*(1-s(f,175,190))+s(f,254,268)*(1-s(f,310,328))
        for t in (-1,1):
            blink=max([max(0,1-abs(f-k)/2.5) for k in (28,91,135,242,321)])
            if blink>.05:px(t*2,3-blink,4.1,2,2*blink,(.72,.44,.28))
            px(t*2,3.2+.18*t*smirk,4.56,2.18,.27,(.057,.021,.008),ang=t*(6+smirk*8))
            if 269<=f<311:px(t*1.53,2.27,4.14,.83,.48,(.12,1,.52),4)
        px(0,.48,4.11,1.55+.48*smirk,.19,black,ang=9*smirk)
        if smirk>.4:px(1,.78,4.11,.3,.3,black)
    else:
        fear=s(f,49,70)*(1-s(f,330,355))
        gasp=s(f,65,77)*(1-s(f,81,94))+.49*s(f,282,308)*(1-s(f,329,348))
        # Layered mouth just above the actual base skin, below the fringe.
        opening=.13+.14*fear+.60*gasp
        width=1.29+.53*fear-.27*gasp
        y=.56+.05*math_sway(f)
        px(0,y,4.058,width,opening,(.061,.009,.013))
        for t in (-1,1):
            px(t*width*.506,y-.031,4.07,.19,opening*.61,(.12,.025,.018))
            px(t*2,3.19+.26*fear,4.565,1.74,.25,(.058,.006,.011),ang=-t*19*fear)
        if opening>.37:
            px(0,y+opening*.32,4.106,width*.94,opening*.23,(.98,.87,.72))
            px(0,y-opening*.275,4.109,width*.65,opening*.28,(.75,.082,.091))
def math_sway(f):return sin(f*.29)
def build(p,f):
 global socket
 a=p['actors'][0];socket=grip(a,f)[2]
 l=Lounge();l.sofa(3);l.soda(a,f)
 redtime=s(f,34,43)*(1-s(f,181,196))
 flash=max(0,1-abs(f-43)/6)+max(0,1-abs(f-186)/5)+max(0,1-abs(f-270)/6)
 aura=s(f,157,185)*(1-s(f,313,344))
 l.windows(f,redtime,flash)
 for actor in p['actors']:l.expression(actor,f)
 lamps=[[-1.25,2.47,2.06,2.8,2.71,3.25,5.7],[1.82,3.1,.44,6.6,3.62,1.78,5],[-1.1,2.44,-1.2,1+12*redtime,.92,6-5*redtime,5],[.72,2.34,-1.19,1+9*redtime,1.5,4-3*redtime,4]]
 if 49<f<99 or 279<f<348:lamps.append([1.21,1.94,1.25,1.1,.89,.76,2.1])
 if 36<f<229:lamps.append([-.53,3.28,.56,2.9,1.09,.62,2.68])
 if aura:lamps.append([*(socket+[0,.18,.1]),.04,.93*aura,.79*aura,1.8])
 if 165<f<239:
    l.group()
    grow=s(f,165,186)*(1-s(f,218,239))
    for strand in [-1,1]:
        last=None
        for j in range(31):
            d=j/30
            theta=12*d-.31*f
            r=(.076+d*.76)*grow
            xyz=socket+[strand*cos(theta)*r,d*grow*1.38,strand*sin(theta)*r-.47*d*grow]
            if last is not None and (j+int(f))%11!=0:
                l.beam(last,xyz,(.009+.008*(1-d))*grow,(.07,1,.76),2.75)
            last=xyz
 if 36<f<236:
    l.group()
    for i in range(38):
        t=(f-36)*.018+i*.618;t%=1
        ang=i*2.4+f*.021
        r=(.6+1.24*t)*(1-s(f,202,236))
        x,y,z=mix([0,2.5,-.72],socket,s(f,198,234))+[cos(ang)*r,sin(ang)*r,.48*t]
        l.box([x,y,z],[.023,.067,.025],(1,.054,.007) if not aura else ice,turn([f*5,i*17,ang*57]),e=3)
 return l.rows,lamps

def warp(result,item,f):
 q=result[:,:9].copy().reshape(-1,3)
 if item['rig']=='verity_ball':
    r=.143*(1-s(f,254,268))+.012
    q=(q-[0,1,0])@turn([0,180+sin(f*.3)*19,11*sin(f*.41)]).T*r
    q+=grip(HERO,f)[2]+[0,.05+.22*(1-s(f,238,266)),0]
 else:
    x,y,z=q.T.copy()
    # Bend the arms around the elbow. Keep the fingers free of elbow compression.
    def weight(a):
        u=np.clip(a,0,1)
        return u*u*(3-2*u)
    side=np.sign(x)
    arm=weight((abs(x)-.195+.063*weight((y-.78)/.68))/.035)*weight((1.5-y)/.37)*weight((y-.15)/.09)
    hand=arm*weight((.63-y)/.18)
    lower=arm*weight((1.30-y)/.88)
    neck=weight((y-1.54)/.21)
    rise=s(f,36,56)
    claw=s(f,43,69)
    reach=s(f,89,107)*(1-s(f,117,151))+.6*s(f,175,188)
    bend=side*.05*sin(f*.15)
    q[:,0]=x*(2.76+neck*1.26)+neck*(.096*sin(f*.13)+.55*(y-1.75)*sin(f*.087))+side*arm*.25
    q[:,1]=y*2.02-.51+neck*(y-1.81)*1.23-2.49*(1-rise)+neck*(.036*sin(f*.22)-.38*z)
    q[:,2]=z*(2.3+neck*.76)-1.07+.12*sin(.095*f)+neck*(.14+.28*s(f,95,118))
    wx=np.where(x>0,.303,-.285)
    wz=np.where(x>0,.085,.095)
    q[:,0]+=hand*((x-wx)*2.61+side*(-.14*reach+.054*sin(.14*f)))+arm*.06*side
    q[:,1]+=lower*(1.44+.73*claw+.13*reach+bend)+hand*((y-.45)*1.65+.39*(z-wz))
    q[:,2]+=lower*(.34+.33*claw+.62*reach)+hand*((z-wz)*2.76+(.45-y)*1.12)
    # Keep the arm length in the camera plane while the forearm reaches forward.
    # Radial thickness tapers at the wrist and then flares into the palm.
    center=np.interp(y,[.3,.5,.7,.85,1.,1.2,1.4],[.30,.303,.277,.251,.238,.215,.183])
    center-=np.where(x<0,.019,0.)
    center_z=np.interp(y,[.32,.55,.7,.87,1.05,1.3],[.094,.078,.067,.050,.04,.03])
    center_z+=np.where(x<0,.018,0.)
    # Map original cross sections onto the shoulder, elbow and wrist path.
    wrist=weight((.65-y)/.20)
    lift=weight((1.42-y)/.38)*arm
    u=np.clip((1.39-y)/.50,0,1)
    v=np.clip((.89-y)/.43,0,1)
    armX=.51+.49*u+(.015-.19*reach+.048*sin(.14*f))*v
    armY=2.30-.53*u+(-.13+1.08*claw+.15*reach+bend)*v
    armZ=-.99+.28*u+(.25+.32*claw+.57*reach)*v
    armX+=(abs(x)-center)*(4.9+.6*wrist)
    armY+=np.minimum(0,y-.46)*3.61
    armZ+=(z-center_z)*(4.35+1.08*wrist)+np.maximum(.46-y,0)*1.18
    q[:,0]+=lift*(side*armX-q[:,0])
    q[:,1]+=lift*(armY-2.49*(1-rise)-q[:,1])
    q[:,2]+=lift*(armZ-q[:,2])
    t=s(f,185,231)
    if t:
        dest=grip(HERO,f)[2]
        u=np.clip(t+t*(1-t)*(1.7-y)*1.48,0,1)[:,None]
        q=q*(1-u)+dest*u
        q[:,0]-=.47*np.sin(u[:,0]*pi)
        q[:,2]+=.43*np.sin(u[:,0]*pi)
 result[:,:9]=q.reshape(-1,9)
 return result
import json
from pathlib import Path
HERO=json.loads(Path(__file__).with_name('cola.json').read_text())['actors'][0]
