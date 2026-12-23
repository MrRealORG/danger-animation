"""Ready-made voxel sets. Use "world":{"dimension":"void","stage":"inferno"}.

Each builder writes blocks into a sparse canvas. Scene operations and edits
still apply afterwards, so a stage can be changed like any other world.
"""
import math
import numpy as np
S,H,D=112,72,224
class Canvas:
    def __init__(self,seed):self.g=np.full((D,H,D),-1,np.int16);self.names=['air'];self.rng=np.random.default_rng(seed);self.glow={}
    def id(self,name):
        if name not in self.names:self.names.append(name)
        return self.names.index(name)
    def fill(self,a,b,name):
        (x0,x1),(y0,y1),(z0,z1)=[(max(0,min(p,q)+o),min(m,max(p,q)+o+1)) for p,q,o,m in zip(a,b,(S,16,S),(D,H,D))]
        if x0<x1 and y0<y1 and z0<z1:self.g[x0:x1,y0:y1,z0:z1]=self.id(name)
    def put(self,x,y,z,name):self.fill((x,y,z),(x,y,z),name)
    def mask(self,fn,y0,y1,name):
        x,z=np.meshgrid(np.arange(-S,S),np.arange(-S,S),indexing='ij');m=np.broadcast_to(fn(x,z),x.shape);g=self.g[:,y0+16:y1+17];g[np.repeat(m[:,None],y1-y0+1,1)]=self.id(name)
    def ball(self,c,r,name,squash=1,rough=0,only=None):
        x,y,z=np.meshgrid(*[np.arange(int(k-r-1),int(k+r+2)) for k in c],indexing='ij');d=((x-c[0])**2+((y-c[1])/squash)**2+(z-c[2])**2)**.5+rough*self.rng.random(x.shape)
        ok=(d<=r)&(abs(x+.5)<S)&(y>=-16)&(y<56)&(abs(z+.5)<S);i=(x[ok]+S,y[ok]+16,z[ok]+S)
        if only is not None:keep=self.g[i]==(-1 if only=='empty' else self.id(only));i=tuple(k[keep] for k in i)
        self.g[i]=self.id(name)
    def line(self,a,b,name,r=0):
        n=int(max(abs(np.subtract(b,a))))*2+1
        for k in np.linspace(0,1,n):
            p=np.round(np.add(a,np.subtract(b,a)*k)).astype(int);self.fill(p-r,p+r,name)
    def result(self):
        i=np.argwhere(self.g>=0);return self.names,np.column_stack([i-[S,16,S],self.g[tuple(i.T)]]).astype(np.int32),self.glow
def smooth_noise(x,z,scale,seed):
    rng=np.random.default_rng(seed);t=rng.random((64,64));u,v=x/scale+500,z/scale+500;i,j=np.floor(u).astype(int),np.floor(v).astype(int);a,b=u-i,v-j;a,b=a*a*(3-2*a),b*b*(3-2*b);g=lambda p,q:t[p%64,q%64]
    return (g(i,j)*(1-a)+g(i+1,j)*a)*(1-b)+(g(i,j+1)*(1-a)+g(i+1,j+1)*a)*b
def grid():return np.meshgrid(np.arange(-S,S),np.arange(-S,S),indexing='ij')
def terrain(c,h,layers):
    """Fill columns up to height field h. layers = [(depth, block), ...] from the top."""
    y=np.arange(-16,56)[None,:,None];top=h[:,None,:];below=top-y
    for depth,name in reversed(layers):c.g[(below>=0)&(below<depth)]=c.id(name)

def inferno(c):
    x,z=grid();r=np.hypot(x,z);n=smooth_noise(x,z,9,1)+.5*smooth_noise(x,z,4,2)
    c.mask(lambda x,z:r<92,-4,-3,'lava_still')
    c.mask(lambda x,z:r<14.4+n*1.2,-6,-1,'blackstone');c.mask(lambda x,z:r<14.2,0,0,'polished_blackstone_bricks')
    c.mask(lambda x,z:(r<14.2)&(smooth_noise(x,z,1.7,9)>.66),0,0,'cracked_polished_blackstone_bricks')
    c.mask(lambda x,z:(abs(r-10.2)<.62),0,0,'gilded_blackstone');c.mask(lambda x,z:(r<9.6)&((np.abs(x)==np.abs(z))|((x==0)|(z==0)))&(r>3.2),0,0,'magma');c.mask(lambda x,z:(abs(r-3)<.6),0,0,'magma');c.mask(lambda x,z:r<2.4,0,0,'chiseled_polished_blackstone')
    for i in range(10):
        a=i*math.tau/10+.31;px,pz=round(13*math.cos(a)),round(13*math.sin(a));h=int(c.rng.integers(5,11));c.fill((px,-5,pz),(px+1,h,pz+1),'basalt_side');c.fill((px-1,1,pz-1),(px+2,1,pz+2),'polished_blackstone_bricks');c.fill((px-1,h,pz-1),(px+2,h,pz+2),'chiseled_polished_blackstone');c.fill((px,h+1,pz),(px+1,h+1,pz+1),'magma')
    h=np.floor(-6+np.clip(r-25,0,60)*.62+n*9*(r>24)+smooth_noise(x,z,15,4)*16*(r>30)).astype(int);h[r<24]=-16;h=np.clip(h,-16,44);keep=c.g.copy();terrain(c,h,[(2,'netherrack'),(60,'netherrack')]);c.g[keep>=0]=keep[keep>=0];
    c.mask(lambda x,z:(r>26)&(smooth_noise(x,z,6,12)>.72)&(h<8)&(h>-4),-3,-3,'magma')
    for a in (.35,1.5,2.6,3.9,5.2):
        px,pz=int(31*math.cos(a)),int(31*math.sin(a));t=int(c.rng.integers(18,30));c.fill((px-1,-3,pz-1),(px+1,t,pz+1),'lava_still');c.ball((px,t+1,pz),4,'netherrack',.6,1.2)
    for i in range(26):
        a=c.rng.random()*math.tau;d=c.rng.uniform(19,40);px,pz=int(d*math.cos(a)),int(d*math.sin(a));t=int(c.rng.integers(2,13));c.ball((px,-3,pz),2.6,'blackstone',1,1);c.fill((px,-4,pz),(px,t,pz),'basalt_side')
    for i in range(34):
        a=c.rng.random()*math.tau;d=c.rng.uniform(15,46);px,pz=int(d*math.cos(a)),int(d*math.sin(a));y=int(c.rng.integers(27,40));c.ball((px,y,pz),c.rng.uniform(3,7),'netherrack',.7,1.5);c.ball((px,y-3,pz),1.7,'glowstone',1.2,.8)
def frost(c):
    x,z=grid();r=np.hypot(x,z);n=smooth_noise(x,z,14,3)*4+smooth_noise(x,z,6,4)*2;m=np.clip((r-26)/46,0,1)**1.35;ridge=1-np.abs(2*smooth_noise(x,z,22,8)-1)
    h=np.floor(n*np.clip((r-11)/12,0,1)+m*(ridge*40+smooth_noise(x,z,9,6)*9)).astype(int);lake=r<12.5+smooth_noise(x,z,5,2)*2.4;h[lake]=0;h=np.clip(h,0,50)
    terrain(c,h,[(2,'snow'),(4,'packed_ice'),(70,'rock')]);steep=(np.abs(np.roll(h,1,0)-h)+np.abs(np.roll(h,1,1)-h))>4;ys=np.arange(-16,56)[None,:,None];c.g[(ys<=h[:,None])&(ys>h[:,None]-3)&steep[:,None]]=c.id('rock')
    c.mask(lambda x,z:lake,-3,-1,'blue_ice');c.mask(lambda x,z:lake,0,0,'packed_ice');c.mask(lambda x,z:lake&(smooth_noise(x,z,3.1,7)>.55),0,0,'blue_ice');c.mask(lambda x,z:lake&(smooth_noise(x,z,2.3,17)>.78),0,0,'snow')
    for i in range(20):
        a=i*math.tau/20+c.rng.uniform(-.1,.1);d=c.rng.uniform(14,20);px,pz=int(d*math.cos(a)),int(d*math.sin(a));t=c.rng.uniform(3,11);c.line((px,0,pz),(px+c.rng.uniform(-3,3),t,pz+c.rng.uniform(-3,3)),'blue_ice' if i%3 else 'packed_ice');c.line((px+1,0,pz),(px+1,t*.55,pz+1),'packed_ice');c.line((px,0,pz+1),(px,t*.4,pz+1),'packed_ice')
    for i in range(150):
        a=c.rng.random()*math.tau;d=c.rng.uniform(20,62);px,pz=int(d*math.cos(a)),int(d*math.sin(a));y=int(h[px+S,pz+S])
        if y>22:continue
        t=int(c.rng.integers(6,11));c.fill((px,y,pz),(px,y+t,pz),'spruce_log')
        for k in range(2,t+2):
            w=max(0,(t+2-k)/2.6-(k%2)*.8);c.mask_disc(px,y+k,pz,w,'spruce_leaves');
            if k%2==0:c.mask_disc(px,y+k+1,pz,max(0,w-.7),'snow',True)
def _disc(self,x,y,z,r,name,empty=False):
    k=int(r)+1
    for i in range(-k,k+1):
        for j in range(-k,k+1):
            if i*i+j*j<=r*r+.3 and -S<=x+i<S and -S<=z+j<S and -16<=y<56 and (not empty or self.g[x+i+S,y+16,z+j+S]<0):self.put(x+i,y,z+j,name)
Canvas.mask_disc=_disc
def neon(c):
    c.glow.update({'cyan_concrete':2.6,'magenta_concrete':1.8,'yellow_concrete':1.6,'red_concrete':2.4,'lime_concrete':1.7,'orange_concrete':1.6,'white_concrete':.8})
    roof=(-9,-9,9,9);c.fill((-9,-16,-9),(9,-1,9),'gray_concrete');c.fill((-9,0,-9),(9,0,9),'black_concrete');c.mask(lambda x,z:(abs(x)<=9)&(abs(z)<=9)&((x%5==0)|(z%5==0)),0,0,'polished_blackstone')
    for a,b in (((-9,1,-9),(9,1,-9)),((-9,1,9),(-3,1,9)),((3,1,9),(9,1,9)),((-9,1,-9),(-9,1,9)),((9,1,-9),(9,1,9))):c.fill(a,b,'polished_blackstone_bricks')
    c.fill((-9,2,-9),(9,2,-9),'cyan_concrete');c.fill((-9,2,-9),(-9,2,9),'magenta_concrete');c.fill((9,2,-9),(9,2,9),'magenta_concrete')
    c.fill((4,1,-8),(8,4,-5),'iron_block');c.fill((5,5,-7),(7,5,-6),'black_concrete');c.fill((-8,1,-8),(-6,3,-6),'gray_concrete');c.fill((-8,4,-8),(-6,4,-6),'orange_concrete')
    c.fill((-4,1,-8),(-4,9,-8),'iron_block');c.fill((2,1,-8),(2,9,-8),'iron_block');c.fill((-6,5,-8),(5,11,-8),'black_concrete')
    glyph=["11111","10000","11110","10000","10000"];
    for j,row in enumerate(glyph[::-1]):
        for i,k in enumerate(row):
            if k=='1':c.put(-4+i,6+j,-8,'red_concrete')
    for i in range(5):c.put(-1+i+1,6+i,-8,'cyan_concrete');c.put(4-i,6+i,-8,'cyan_concrete')
    c.mask(lambda x,z:True,-16,-15,'black_concrete')
    neon_colors=['cyan_concrete','magenta_concrete','yellow_concrete','red_concrete','lime_concrete','orange_concrete']
    for gx in range(-8,9):
        for gz in range(-8,9):
            if abs(gx)<=1 and abs(gz)<=1:continue
            x,z=gx*12,gz*12;d=math.hypot(gx,gz);w=int(c.rng.integers(7,10));h=int(np.clip(c.rng.normal(6+d*3.1,8),-6,54));wall=['gray_concrete','black_concrete','polished_blackstone_bricks','blue_concrete','cyan_terracotta'][int(c.rng.integers(5))]
            a,b=(x-w//2,-16,z-w//2),(x-w//2+w-1,h,z-w//2+w-1);c.fill(a,b,wall)
            lit=c.rng.random((w,h+17,4))<(.30 if d<5 else .2);warm='white_concrete' if c.rng.random()<.45 else 'ochre_froglight_side' if c.rng.random()<.6 else 'sea_lantern'
            for y in range(-12,h-1):
                if y%3==0:continue
                for i in range(1,w-1):
                    if i%3==0:continue
                    for side in range(4):
                        if lit[i//2*2,y//2+8,side]:
                            q=[(a[0]+i,y,a[2]),(a[0]+i,y,b[2]),(a[0],y,a[2]+i),(b[0],y,a[2]+i)][side];c.put(*q,warm)
            t=neon_colors[int(c.rng.integers(6))]
            if c.rng.random()<.75:
                for q in ((a[0],a[2]),(b[0],b[2]),(a[0],b[2]),(b[0],a[2])):c.fill((q[0],h-int(c.rng.integers(4,14)),q[1]),(q[0],h,q[1]),t)
            if c.rng.random()<.6:c.fill((a[0],h,a[2]),(b[0],h,a[2]),t);c.fill((a[0],h,b[2]),(b[0],h,b[2]),t);c.fill((a[0],h,a[2]),(a[0],h,b[2]),t);c.fill((b[0],h,a[2]),(b[0],h,b[2]),t)
            if c.rng.random()<.4:
                s=int(c.rng.integers(5,10));y=max(-4,h-14);t2=neon_colors[int(c.rng.integers(6))];face=int(c.rng.integers(4));e={0:((x-1,y,a[2]-1),(x+1,y+s,a[2]-1)),1:((x-1,y,b[2]+1),(x+1,y+s,b[2]+1)),2:((a[0]-1,y,z-1),(a[0]-1,y+s,z+1)),3:((b[0]+1,y,z-1),(b[0]+1,y+s,z+1))}[face];c.fill(*e,t2)
            if h>16 and c.rng.random()<.7:c.fill((x,h,z),(x,min(55,h+int(c.rng.integers(4,10))),z),'iron_block');c.put(x,min(55,h+9),z,'red_concrete')
def rift(c):
    c.glow.update({'pearlescent_froglight_side':1.0});x,z=grid();r=np.hypot(x,z);n=smooth_noise(x,z,7,3)*3+smooth_noise(x,z,3,5)
    for y in range(-14,1):c.mask(lambda x,z,y=y:r+n*.8<17.5*max(0,(y+15)/15)**.55+1,y,y,'end_stone')
    c.mask(lambda x,z:r<9.4,0,0,'end_stone_bricks');c.mask(lambda x,z:abs(r-9)<.62,0,0,'purpur_block');c.mask(lambda x,z:abs(r-5.6)<.6,0,0,'obsidian');c.mask(lambda x,z:r<4.6,0,0,'polished_blackstone_bricks');c.mask(lambda x,z:abs(r-4)<.55,0,0,'crying_obsidian')
    for i in range(8):
        a=i*math.tau/8+math.pi/8;px,pz=round(12*math.cos(a)),round(12*math.sin(a));t=[7,10,8,12,9,11,7,13][i];c.fill((px-1,-2,pz-1),(px+1,1,pz+1),'end_stone_bricks');c.fill((px,1,pz),(px,t,pz),'obsidian');c.fill((px,3,pz),(px,3,pz),'crying_obsidian');c.fill((px,t-2,pz),(px,t-2,pz),'crying_obsidian');c.fill((px-1,t,pz),(px+1,t,pz),'obsidian');c.fill((px,t,pz-1),(px,t,pz+1),'obsidian');c.put(px,t+1,pz,'amethyst_block');c.put(px,t+2,pz,'pearlescent_froglight_side')
    for i in range(46):
        a=c.rng.random()*math.tau;d=c.rng.uniform(24,95);px,pz=int(d*math.cos(a)),int(d*math.sin(a));y=int(c.rng.uniform(-10,34));s=c.rng.uniform(2.4,8.5);c.ball((px,y,pz),s,'end_stone',.45,1.3)
        if s>4.5:t=int(c.rng.integers(4,13));c.fill((px,y,pz),(px,min(54,y+t),pz),'obsidian' if i%2 else 'purpur_block');c.put(px,min(55,y+t+1),pz,'pearlescent_froglight_side')
        elif i%3==0:c.ball((px,y+1,pz),1.6,'amethyst_block',1.4,.6)
def cherry(c,x,y,z,h,s=4.6):
    r=c.rng;b=(x+r.uniform(-2,2),y+h,z+r.uniform(-2,2));c.line((x,y,z),b,'cherry_log')
    for k in range(4):a=k*1.57+r.random();e=(b[0]+math.cos(a)*s*.7,b[1]+r.uniform(0,2),b[2]+math.sin(a)*s*.7);c.line(b,e,'cherry_log');c.ball(e,s*.62,'cherry_leaves',.62,1.5,'empty')
    c.ball((b[0],b[1]+2,b[2]),s*.8,'cherry_leaves',.6,1.4,'empty')
def sakura(c):
    c.glow.update({'ochre_froglight_side':.8});x,z=grid();r=np.hypot(x,z);n=smooth_noise(x,z,13,3)*5+smooth_noise(x,z,6,8)*2;h=np.floor(n*np.clip((r-9)/16,0,1)+np.clip((r-34)/40,0,1)**1.3*(12+22*smooth_noise(x,z,19,5))).astype(int);stream=np.abs(x-9-3.4*np.sin(z*.12))<3.1;h[stream&(r<60)]=-1;h=np.clip(h,-1,44)
    terrain(c,h,[(1,'grass'),(3,'dirt'),(70,'rock')]);c.mask(lambda x,z:stream&(r<60),-2,-2,'sand');c.mask(lambda x,z:stream&(r<60),-1,-1,'water')
    c.mask(lambda x,z:(np.abs(x+.6*np.sin(z*.4))<1.9)&(z<26)&(z>-24)&(h==0),0,0,'path');c.mask(lambda x,z:(r<4.4)&(h==0),0,0,'polished_andesite');c.mask(lambda x,z:abs(r-4)<.5,0,0,'stone_bricks')
    c.mask(lambda x,z:(smooth_noise(x,z,2.6,4)>.60)&(h==0)&(r<34)&(r>5)&~stream&(np.abs(x)>3),0,0,'pink_wool')
    for s in (-1,1):c.fill((4*s,1,-11),(4*s,8,-11),'red_concrete');c.fill((4*s,1,-11),(4*s,1,-11),'black_concrete')
    c.fill((-6,8,-11),(6,8,-11),'red_concrete');c.fill((-7,9,-11),(7,9,-11),'black_concrete');c.put(-7,10,-11,'black_concrete');c.put(7,10,-11,'black_concrete');c.fill((-4,6,-11),(4,6,-11),'red_concrete')
    for px,pz in ((-4,3),(4,-4),(-4,-7),(-4,11)):c.fill((px,1,pz),(px,1,pz),'stone_bricks');c.put(px,2,pz,'ochre_froglight_side');c.put(px,3,pz,'chiseled_stone_bricks')
    for px,pz,t in ((-10,-4,6),(-8,7,5),(15,-8,7),(16,5,6),(-14,-15,8),(3,-19,7),(-17,3,7),(21,-18,8),(-9,-22,7),(14,-25,7)):cherry(c,px,int(h[px+S,pz+S]),pz,t)
    for i in range(70):
        a=c.rng.random()*math.tau;d=c.rng.uniform(26,75);px,pz=int(d*math.cos(a)),int(d*math.sin(a));y=int(h[px+S,pz+S])
        if y>=0 and y<34:cherry(c,px,y,pz,int(c.rng.integers(5,8)),4.2)
    for i in range(420):
        a=c.rng.random()*math.tau;d=c.rng.uniform(5,30);px,pz=int(d*math.cos(a)),int(d*math.sin(a));y=int(h[px+S,pz+S])
        if y>=0 and abs(px)>2 and c.g[px+S,y+17,pz+S]<0 and c.g[px+S,y+16,pz+S]==c.id('grass'):c.put(px,y+1,pz,['bush','bush','daisy','poppy'][i%4])
def crystal(c):
    x,z=grid();r=np.hypot(x,z);floor=np.floor(-1+np.clip(r-9,0,99)*.18+smooth_noise(x,z,8,3)*5*np.clip((r-8)/8,0,1)).astype(int);roof=np.floor(24-np.clip(r-10,0,99)*.42+smooth_noise(x,z,9,6)*7).astype(int);ys=np.arange(-16,56)[None,:,None]
    solid=(ys<=floor[:,None])|(ys>=roof[:,None]);solid&=(r<66)[:,None];c.g[solid]=c.id('deepslate_tiles');c.g[(ys==floor[:,None])&(smooth_noise(x,z,4,9)>.5)[:,None]&solid]=c.id('sculk');c.g[solid&(ys>=roof[:,None])&(smooth_noise(x,z,5,10)>.55)[:,None]]=c.id('tuff_bricks')
    c.mask(lambda x,z:(r<8.2)&(floor<=0),-1,0,'deepslate_bricks');c.mask(lambda x,z:(np.abs(r-7)<.6),0,0,'amethyst_block')
    for i in range(80):
        a=c.rng.random()*math.tau;d=c.rng.uniform(9,40);px,pz=int(d*math.cos(a)),int(d*math.sin(a));up=c.rng.random()<.6;y=int(floor[px+S,pz+S]) if up else int(roof[px+S,pz+S]);t=c.rng.uniform(2,9)*(1 if up else -1);c.line((px,y,pz),(px+c.rng.uniform(-2.5,2.5),y+t,pz+c.rng.uniform(-2.5,2.5)),['amethyst_block','amethyst_block','diamond_block','pearlescent_froglight_side'][int(c.rng.integers(4))],1 if abs(t)>6 else 0)
    c.glow.update({'amethyst_block':.9,'diamond_block':.8,'sculk':.9})
def synth(c):
    c.glow.update({'magenta_concrete':2.8,'cyan_concrete':2.6});c.mask(lambda x,z:True,-1,-1,'black_concrete');c.mask(lambda x,z:True,0,0,'black_concrete');c.mask(lambda x,z:(x%8==0)|(z%8==0),0,0,'magenta_concrete');c.mask(lambda x,z:(abs(x)<=3),0,0,'polished_blackstone');c.mask(lambda x,z:(abs(x)==4),0,0,'cyan_concrete')
    for i in range(42):
        s=-1 if i%2 else 1;px=int(s*c.rng.uniform(18,78));pz=int(-105+i*4.4);t=int(c.rng.integers(6,24))
        for k in range(t):c.fill((px-t+k,k+1,pz-(t-k)//2),(px+t-k,k+1,pz+(t-k)//2),'black_concrete');[c.put(px+q*(t-k),k+1,pz+(t-k)//2,'cyan_concrete' if i%3 else 'magenta_concrete') for q in (-1,1)]
def studio(c):
    c.fill((-60,-1,-60),(60,0,60),'gray_concrete');c.mask(lambda x,z:((x//2+z//2)%2==0)&(abs(x)<60)&(abs(z)<60),0,0,'polished_blackstone');c.mask(lambda x,z:np.abs(np.hypot(x,z)-6)<.6,0,0,'black_concrete')
def islands(c):
    x,z=grid()
    def isle(px,py,pz,R,trees):
        d=np.hypot(x-px,z-pz)+smooth_noise(x,z,4,int(R*7))*3
        for y in range(int(py-R*.95),py+1):c.mask(lambda x,z,y=y:d<R*max(0,(y-py+R*.95)/(R*.95))**.6,y,y,'grass' if y==py else 'dirt' if y>py-3 else 'rock')
        for _ in range(trees):
            a,q=c.rng.random()*math.tau,R*c.rng.uniform(.45,.78);tx,tz=int(px+q*math.cos(a)),int(pz+q*math.sin(a));t=int(c.rng.integers(4,7));c.fill((tx,py+1,tz),(tx,py+t,tz),'log');c.ball((tx,py+t+1,tz),2.7,'leaves',.85,.9,'empty')
    isle(0,0,0,15,6)
    for i in range(26):a=c.rng.random()*math.tau;d=c.rng.uniform(26,96);isle(int(d*math.cos(a)),int(c.rng.uniform(-6,26)),int(d*math.sin(a)),c.rng.uniform(4,12),int(c.rng.integers(1,5)))
    for px,pz in ((13,2),(-11,-7)):c.fill((px,-16,pz),(px+1,0,pz+1),'water')
STAGES=dict(inferno=inferno,frost=frost,neon=neon,rift=rift,sakura=sakura,crystal=crystal,synth=synth,studio=studio,islands=islands)
_built={}
def build(name,seed):
    if name not in STAGES:raise ValueError('Unknown stage '+str(name))
    if (name,seed) not in _built:c=Canvas(seed);STAGES[name](c);_built[name,seed]=c.result()
    return _built[name,seed]

# ---- surface response, used when a scene has a shader block ---------------------
GLOW={'lava_still':2.0,'magma':1.7,'glowstone':1.7,'lamp':1.7,'sea_lantern':1.5,'shroomlight':1.7,'ochre_froglight_side':1.9,'pearlescent_froglight_side':1.9,'verdant_froglight_side':1.9,'redstone_lamp_on':1.8,'crying_obsidian':1.5,'beacon':2.0,'gilded_blackstone':.5,'sculk':.6,'amethyst_block':.22}
GLOSS={'packed_ice':.42,'blue_ice':.62,'packed_ice_bricks':.4,'obsidian':.42,'crying_obsidian':.35,'polished_blackstone':.32,'polished_blackstone_bricks':.16,'gold_block':.6,'iron_block':.45,'diamond_block':.55,'emerald_block':.5,'netherite_block':.42,'glass':.4,'amethyst_block':.35,'black_concrete':.30,'quartz_block_side':.2,'polished_andesite':.12,'lapis_block':.2,'purpur_block':.1,'end_stone_bricks':.06,'deepslate_tiles':.15}
