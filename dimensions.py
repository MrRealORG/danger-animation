"""Twelve procedural dimensions on the 224 x 224 x 72 film grid, plus the builder used to write them.

Every dimension keeps a clear stage around the origin with its floor at y = 0, so
an actor standing at y = 1 can be dropped into any of them without new blocking.
Add your own with @dimension and a function that edits a World.
"""
import numpy as np
S,LOW,HIGH=112,-16,56
REGISTRY={}
def dimension(name,title,about,blocks,env,view,ambience=(),spec=None):
    def deco(fn):REGISTRY[name]=dict(title=title,about=about,build=fn,blocks=blocks.split(),env=env,view=view,ambience=list(ambience),spec=spec or {});return fn
    return deco
def smooth(a,b,x):x=np.clip((x-a)/(b-a),0,1);return x*x*(3-2*x)
FONT={'D':'110 101 101 101 110','A':'010 101 111 101 101','N':'110 101 101 101 101','G':'011 100 101 101 011','E':'111 100 110 100 111','R':'110 101 110 101 101','I':'111 010 010 010 111','F':'111 100 110 100 100','T':'111 010 010 010 010'}

class World:
    def __init__(w,seed,names):
        w.seed=seed;w.ids={n:i for i,n in enumerate(names)};w.g=np.zeros((2*S,2*S,HIGH-LOW),np.uint16)
        a=np.arange(-S,S);w.X,w.Z=np.meshgrid(a,a,indexing='ij');w.Y=np.arange(LOW,HIGH);w.r=np.hypot(w.X+.5,w.Z+.5)
    def id(w,n):return w.ids[n]
    def rng(w,salt=0):return np.random.default_rng([w.seed,int(salt)&0xffffffff])
    # -- noise. Lattices are interpolated with matrix products, so a full 3D field takes milliseconds.
    def _axis(w,c,f,off):
        c=(c+off)*f;i=np.floor(c).astype(int);k=(c-i).astype(np.float32);k=k*k*(3-2*k);i-=i.min();m=np.zeros((len(c),i.max()+2),np.float32);r=np.arange(len(c));m[r,i]=1-k;m[r,i+1]=k;return m
    def noise(w,f,salt=0):
        q=w.rng(salt);a=np.arange(-S,S);A=w._axis(a,f,q.uniform(200,900));B=w._axis(a,f,q.uniform(200,900));return A@q.random((A.shape[1],B.shape[1]),np.float32)@B.T
    def fbm(w,f,o=4,salt=0):
        s=0;t=0
        for i in range(o):s=s+w.noise(f*2.07**i,salt*17+i)*.5**i;t+=.5**i
        return s/t
    def noise3(w,f,salt=0,fy=None):
        q=w.rng(salt+5000);a=np.arange(-S,S);A=w._axis(a,f,q.uniform(200,900));B=w._axis(a,f,q.uniform(200,900));C=w._axis(w.Y,fy or f,q.uniform(200,900))
        t=np.tensordot(A,q.random((A.shape[1],B.shape[1],C.shape[1]),np.float32),(1,0));t=np.tensordot(t,B,(1,1));return np.tensordot(t,C,(1,1))
    def fbm3(w,f,o=3,salt=0,fy=None):
        s=0;t=0
        for i in range(o):s=s+w.noise3(f*2.1**i,salt*13+i,fy and fy*2.1**i)*.5**i;t+=.5**i
        return s/t
    # -- editing
    def box(w,x0,y0,z0,x1,y1,z1,n,only=None):
        x0,x1=sorted((int(x0),int(x1)));y0,y1=sorted((int(y0),int(y1)));z0,z1=sorted((int(z0),int(z1)))
        v=w.g[max(0,x0+S):max(0,x1+S+1),max(0,z0+S):max(0,z1+S+1),max(0,y0-LOW):max(0,y1-LOW+1)]
        if only is None:v[...]=w.id(n)
        else:v[v==w.id(only)]=w.id(n)
    def put(w,x,y,z,n,air=False):
        x,y,z=int(x),int(y),int(z)
        if -S<=x<S and -S<=z<S and LOW<=y<HIGH and not(air and w.g[x+S,z+S,y-LOW]):w.g[x+S,z+S,y-LOW]=w.id(n)
    def get(w,x,y,z):return int(w.g[int(x)+S,int(z)+S,int(y)-LOW])
    def ground(w,h,top,mid,deep,depth=3,where=None):
        h=np.floor(h).astype(int)[:,:,None];m=w.Y<=h
        if where is not None:m=m&where[:,:,None]
        t=w.id(top) if isinstance(top,str) else top[:,:,None];w.g[m]=np.broadcast_to(np.where(w.Y==h,t,np.where(w.Y>h-depth,w.id(mid),w.id(deep))),w.g.shape)[m]
    def roof(w,h,n):w.g[w.Y>=np.floor(h).astype(int)[:,:,None]]=w.id(n)
    def flood(w,level,n):w.g[(w.g==0)&(w.Y<=level)]=w.id(n)
    def paint(w,mask,n):w.g[mask]=w.id(n)
    def solid(w,*names):return np.isin(w.g,[w.id(n) for n in names]) if names else w.g>0
    def top(w):a=np.zeros_like(w.g,bool);a[:,:,:-1]=(w.g[:,:,:-1]>0)&(w.g[:,:,1:]==0);return a
    def under(w):a=np.zeros_like(w.g,bool);a[:,:,1:]=(w.g[:,:,1:]>0)&(w.g[:,:,:-1]==0);return a
    def _span(w,lo,hi):
        lo=np.maximum(np.floor(lo).astype(int),[-S,LOW,-S]);hi=np.minimum(np.ceil(hi).astype(int),[S-1,HIGH-1,S-1])
        if (lo>hi).any():return None
        x,z,y=np.meshgrid(*[np.arange(lo[i],hi[i]+1)+.5 for i in (0,2,1)],indexing='ij');return x,y,z,w.g[lo[0]+S:hi[0]+S+1,lo[2]+S:hi[2]+S+1,lo[1]-LOW:hi[1]-LOW+1]
    def line(w,a,b,r0,r1,n,air=False):
        a=np.array(a,float);b=np.array(b,float);R=max(r0,r1)+1;q=w._span(np.minimum(a,b)-R,np.maximum(a,b)+R)
        if q is None:return
        x,y,z,g=q;d=b-a;L=max(d@d,1e-6);t=np.clip(((x-a[0])*d[0]+(y-a[1])*d[1]+(z-a[2])*d[2])/L,0,1)
        m=np.sqrt((x-a[0]-t*d[0])**2+(y-a[1]-t*d[1])**2+(z-a[2]-t*d[2])**2)<=r0+(r1-r0)*t;g[m&(g==0) if air else m]=w.id(n)
    def blob(w,c,r,n,rough=.35,air=True,salt=0,cut=None):
        r=np.array([r]*3 if np.isscalar(r) else r,float);c=np.array(c,float);q=w._span(c-r-1,c+r+1)
        if q is None:return
        x,y,z,g=q;m=((x-c[0])/r[0])**2+((y-c[1])/r[1])**2+((z-c[2])/r[2])**2+rough*(w.rng(salt+int(abs(c@[7,31,131])*10)).random(x.shape)-.5)<=1
        if cut is not None:m&=y>=cut
        g[m&(g==0) if air else m]=w.id(n)
    def disc(w,cx,cz,r,y,n,rough=0,salt=0):
        d=np.hypot(w.X-cx,w.Z-cz)+(rough*(w.noise(.5,salt+77)-.5) if rough else 0);w.g[d<=r,y-LOW]=w.id(n)
    def clear(w,x0,y0,z0,x1,y1,z1):w.box(x0,y0,z0,x1,y1,z1,'air')
    def plants(w,on,kinds,salt=0,near=5.5,where=None):
        m=np.isin(w.g[:,:,:-1],[w.id(k) for k in on.split()])&(w.g[:,:,1:]==0)&(w.r>=near)[:,:,None]
        if where is not None:m&=where[:,:,None]
        f=w.rng(salt+900).random(m.shape,np.float32);lo=0
        for n,p in kinds.items():w.g[:,:,1:][m&(f>=lo)&(f<lo+p)]=w.id(n);lo+=p
    def spots(w,on,n,salt=0,gap=6,near=10,far=106,where=None,lane=0):
        """Spaced surface positions on the given materials. `lane` keeps the camera corridor at z > 0 open."""
        m=w.top()&w.solid(*on.split());ok=m.any(2)&(w.r>near)&(w.r<far)
        if lane:ok&=~((np.abs(w.X)<lane)&(w.Z>-4))
        if where is not None:ok&=where
        y=w.g.shape[2]-1-m[:,:,::-1].argmax(2)+LOW;c=np.argwhere(ok);w.rng(salt+300).shuffle(c);out=[]
        for i,k in c:
            if all((i-a)**2+(k-b)**2>=gap*gap for a,b,_ in out):
                out.append((i,k,y[i,k]))
                if len(out)>=n:break
        return [(int(a)-S,int(t),int(b)-S) for a,b,t in out]
    # -- props shared between dimensions
    def tree(w,x,y,z,h,trunk,leaves,r=2.6,salt=0):
        w.box(x,y+1,z,x,y+h,z,trunk);q=w.rng(salt+x*31+z);w.blob((x+.5,y+h+.3,z+.5),(r,r*.8,r),leaves,.7)
        w.blob((x+.5+q.uniform(-1,1),y+h+r*.7,z+.5+q.uniform(-1,1)),(r*.66,r*.7,r*.66),leaves,.7)
    def spruce(w,x,y,z,h,leaves,cap=None):
        w.box(x,y+1,z,x,y+h,z,'spruce_log')
        for j in range(2,h+2):
            r=max(.6,(h+2-j)*.36*(1 if j%2 else .62));w.blob((x+.5,y+j+.5,z+.5),(r,.55,r),leaves,.25)
            if cap and j%2:w.blob((x+.5,y+j+1.4,z+.5),(r*.8,.5,r*.8),cap,.6)
        w.put(x,y+h+2,z,cap or leaves,True)
    def fungus(w,x,y,z,h,stem,cap,light,wide=3,salt=0):
        q=w.rng(salt+x*7+z*13);w.box(x,y+1,z,x,y+h,z,stem);t=y+h
        if h>9:w.box(x+1,y+1,z,x+1,y+h,z,stem);w.box(x,y+1,z+1,x+1,y+h,z+1,stem)
        for j,r in enumerate((wide,wide,wide-.8,wide*.5)):
            c=(x+.5,t-1+j+.5,z+.5);w.blob(c,(r+.3,.6,r+.3),cap,.55)
        for a in range(10):
            u,v=q.integers(-wide,wide+1,2)
            for k in range(q.integers(1,4)):w.put(x+u,t-2-k,z+v,cap,True) if abs(u)+abs(v)>=wide else None
        for a in range(4):u,v=q.integers(-wide+1,wide,2);w.put(x+u,t-1+q.integers(0,2),z+v,light)
    def glyphs(w,text,x,y,z,n,back=None,down=True):
        for i,ch in enumerate(text):
            for j,row in enumerate(FONT[ch].split()):
                for k,v in enumerate(row):
                    a=(x+k,y-6*i-j,z) if down else (x+4*i+k,y-j,z)
                    if v=='1':w.put(*a,n)
                    elif back:w.put(*a,back)

# ============================================================ 1. nether
@dimension('nether','Nether Rift','Lava seas under a dripping ceiling, a fortress causeway and two rival fungus forests.',
 'air netherrack lava magma lamp crimson_nylium warped_nylium crimson_stem warped_stem nether_wart_block warped_wart_block shroomlight soul_sand soul_soil soul_fire fire basalt polished_basalt blackstone gilded_blackstone polished_blackstone_bricks nether_bricks red_nether_bricks chiseled_nether_bricks crimson_roots warped_roots crimson_fungus warped_fungus nether_sprouts weeping_vines obsidian crying_obsidian portal nether_quartz_ore nether_gold_ore',
 dict(zenith=[.05,.008,.004],horizon=[.13,.022,.008],nadir=[.2,.05,.01],fog=[.150,.030,.013],density=.0098,base=2,falloff=70,ambient=[.170,.078,.066],glow=.0072,gi=1.9,reach=7.5,exposure=1.18,bloom=.20,knee=.9,shimmer=1,keyDir=[.35,.5,.8],keyColor=[.95,.55,.42],rimDir=[-.6,.35,-.7],rimColor=[1.6,.42,1.9],gain=[1.03,.99,.96],lift=[.012,.0,.012],saturation=1.06,contrast=.22),
 [5.6,2.5,12.5,-1.2,4.6,-9,58],['embers','ash','lava_pops'])
def nether(w):
    X,Z,r=w.X,w.Z,w.r;n=w.fbm(.034,4,1);m=w.fbm(.10,3,2);ax=np.abs(X)
    h=-15+n*14+m*5+smooth(12,46,ax)*(9+22*n)+smooth(62,96,-Z)*24+smooth(28,60,Z)*18
    st=1-smooth(6.2,10.5,r+2.4*(m-.5));h=h*(1-st)
    w.ground(h,'netherrack','netherrack','netherrack')
    c=40+w.fbm(.045,3,4)*13-w.noise(.15,5)**5*26-w.noise(.31,6)**7*16;w.roof(np.maximum(c,np.where(r<16,24,14)),'netherrack')
    d=w.fbm3(.075,3,3);d[r<11]=0;w.g[(d>.665)&(w.Y>-7)&(w.Y<50)]=0
    rock=w.solid('netherrack');v=w.noise3(.12,9);w.paint(rock&(v>.80),'blackstone');w.paint(rock&(v<.13),'basalt')
    q=w.rng(3).random(w.g.shape,np.float32);w.paint(rock&(q<.006),'nether_gold_ore');w.paint(rock&(q>.991),'nether_quartz_ore')
    w.flood(-4,'lava');t=w.top();y=w.Y>-4
    w.paint(t&y&rock&(w.Y<34)&((X<-9+5*m)&(n+m*.4>.42))[:,:,None],'crimson_nylium');w.paint(t&y&rock&(w.Y<34)&((X>10-5*m)&(n+m*.4>.42))[:,:,None],'warped_nylium')
    w.paint(t&(w.Y<=-3)&(w.Y>-6)&rock&(w.noise(.35,8)>.62)[:,:,None],'magma')
    w.paint(t&y&rock&((w.noise(.09,12)>.6)&(ax<26))[:,:,None],'soul_sand')
    for x,Y,z in w.spots('crimson_nylium',64,1,5,9,98,lane=11):w.fungus(x,Y,z,int(w.rng(x*z+7).integers(5,15)),'crimson_stem','nether_wart_block','shroomlight',3+(x*z%2),2)
    for x,Y,z in w.spots('warped_nylium',64,2,5,9,98,lane=11):w.fungus(x,Y,z,int(w.rng(x*z+9).integers(5,15)),'warped_stem','warped_wart_block','shroomlight',3+(x*z%2),3)
    w.plants('crimson_nylium',dict(crimson_roots=.16,crimson_fungus=.03,fire=.004),1);w.plants('warped_nylium',dict(warped_roots=.14,nether_sprouts=.12,warped_fungus=.03),2);w.plants('soul_sand',dict(soul_fire=.05),3);w.plants('netherrack',dict(fire=.006),4,where=ax<60)
    u=np.argwhere(w.under()&w.solid('netherrack','blackstone','basalt')&(w.Y>18));q=w.rng(8)
    for i,k,j in u[q.choice(len(u),150,False)]:w.blob((i-S+.5,j+LOW-.3,k-S+.5),q.uniform(1,2.7),'lamp',.9,False)
    for i,k,j in u[q.choice(len(u),900,False)]:w.box(i-S,j+LOW-1-q.integers(1,6),k-S,i-S,j+LOW-1,k-S,'weeping_vines','air')
    for x,z,a in ((-21,-34,1.6),(17,-47,2.1),(4,-72,3),(33,-18,1.4),(-41,-14,1.6),(-9,-58,1.2),(46,-52,2.2)):
        w.line((x+.5,-6,z+.5),(x+.5,52,z+.5),a,a*.8,'lava')
    for x,z,a,t0 in ((-15,-15,2.3,17),(-19,-19,1.6,10),(20,-17,2.4,21),(24,-13,1.6,13),(13,-24,1.5,9),(-28,-6,2,14)):w.line((x,-10,z),(x,t0,z),a+.7,a,'basalt')
    # fortress causeway
    for x in range(-78,79,13):w.box(x-1,-14,-41,x+2,11,-38,'nether_bricks');w.box(x-3,8,-41,x+4,11,-38,'nether_bricks');w.put(x,16,-37,'fire');w.box(x,14,-37,x+1,15,-37,'chiseled_nether_bricks')
    w.box(-84,12,-43,84,13,-36,'nether_bricks');w.box(-84,14,-43,84,14,-43,'red_nether_bricks');w.box(-84,14,-36,84,14,-36,'red_nether_bricks')
    for x0 in (-34,20):
        w.box(x0,-14,-48,x0+13,29,-34,'nether_bricks');w.clear(x0+1,14,-47,x0+12,28,-35);w.box(x0-1,29,-49,x0+14,30,-33,'red_nether_bricks')
        for x in range(x0+2,x0+12,3):
            for y0 in (16,22):w.box(x,y0,-34,x+1,y0+3,-34,'shroomlight');w.box(x,y0,-34,x,y0+3,-34,'chiseled_nether_bricks')
        for x in range(x0-1,x0+15,2):w.box(x,31,-33,x,32,-33,'red_nether_bricks');w.box(x,31,-49,x,32,-49,'red_nether_bricks')
    # stage and gate
    w.clear(-6,1,-6,6,16,24);w.disc(0,0,5.4,0,'polished_blackstone_bricks');w.disc(0,0,1.7,0,'chiseled_nether_bricks');rim=(r>4.4)&(r<=5.4);g=w.noise(.7,31);w.g[rim&(g>.52),-LOW]=w.id('gilded_blackstone');w.g[(r<9)&(r>5.4)&(g>.80),-LOW]=w.id('magma')
    w.disc(0,-9,4.6,0,'blackstone');w.box(-4,1,-10,4,1,-8,'polished_blackstone_bricks');w.box(-3,2,-9,3,11,-9,'obsidian');w.box(-2,3,-9,2,10,-9,'portal')
    for a in ((-3,4),(3,7),(-3,9),(0,11),(2,2),(3,3),(-2,11)):w.put(a[0],a[1],-9,'crying_obsidian')
    for x in (-5,5):w.box(x,1,-9,x,3,-9,'polished_basalt');w.put(x,4,-9,'soul_sand');w.put(x,5,-9,'soul_fire')

# ============================================================ 2. the end
@dimension('end','The End','Obsidian spires and chorus groves on a broken island in front of a black hole.',
 'air end_stone end_stone_bricks obsidian crying_obsidian chorus_plant chorus_flower purpur_block purpur_pillar end_rod dragon_egg window_end quartz_bricks',
 dict(zenith=[.010,.006,.026],horizon=[.030,.014,.060],nadir=[.006,.003,.016],fog=[.030,.013,.058],density=.0026,base=-4,falloff=16,ambient=[.165,.125,.235],skylight=[.05,.035,.08],sunDir=[.26,.42,-.80],sunColor=[2.6,1.65,2.1],sunSize=.05,sunGlow=0,glow=.010,stars=1.15,nebula=.62,nebA=[.52,.06,.66],nebB=[.07,.16,.72],hole=1.15,holeDir=[.155,.385,-.90],holeSize=.105,holeColor=[1.55,.62,.24],reach=5,exposure=1.28,bloom=.17,knee=1.0,keyDir=[-.3,.5,.8],keyColor=[.62,.50,.80],rimDir=[.4,.3,-.8],rimColor=[2.4,1.3,.9],lift=[.010,.002,.022],saturation=1.08,contrast=.20),
 [-5.4,2.2,12.6,2.4,6.2,-9,60],['end_motes','void_dust'])
def end(w):
    X,Z,r=w.X,w.Z,w.r;n=w.fbm(.045,4,1);m=w.fbm(.14,3,2);R=43+9*(n-.5)*2
    top=np.floor((n*5+m*2.4-3.2)*smooth(7,18,r));q=np.clip(1-(r/R)**2,0,1);low=-2-13*q**.55-m*7*q-w.noise(.23,3)**3*8*q
    w.g[(w.Y<=top[:,:,None])&(w.Y>=low[:,:,None])&(r<R)[:,:,None]]=w.id('end_stone')
    def island(cx,cy,cz,a,flat=.32):
        d=np.hypot(X-cx,Z-cz)/a+.35*(m-.5);k=np.clip(1-d*d,0,1);t=cy+np.floor(k**.4*1.6);b=cy-k**.6*a*flat*2.4-m*3*k;w.g[(w.Y<=t[:,:,None])&(w.Y>=b[:,:,None])&(d<1)[:,:,None]]=w.id('end_stone')
    for c in ((-44,9,-62,19),(38,19,-66,10),(62,4,-40,9),(-70,20,-30,8),(16,30,-86,8),(-22,-8,-84,13),(66,24,-88,12),(-88,-2,-78,14),(80,-6,8,12),(-76,2,22,10),(44,-9,-44,6),(-58,30,-92,7)):island(*c)
    for i,(x,z,a,h) in enumerate(((-17,-20,2.5,25),(16,-27,3,34),(-31,-6,2.4,19),(30,-9,2.7,23),(-9,-38,3,40),(27,-34,2.4,29),(-29,-31,2.6,31),(8,-19,1.7,13))):
        w.line((x+.5,-6,z+.5),(x+.5,h,z+.5),a+.55,a,'obsidian');s=w._span(np.array([x-4,1,z-4]),np.array([x+4,h,z+4]));g=s[3];g[(g==w.id('obsidian'))&(w.rng(i).random(g.shape)<.055)]=w.id('crying_obsidian')
        w.box(x-1,h+1,z-1,x+2,h+1,z+2,'end_stone_bricks')
        for a2,b2 in ((-1,-1),(2,-1),(-1,2),(2,2)):w.put(x+a2,h+2,z+b2,'end_rod')
    for x,y,z in w.spots('end_stone',46,4,6,9,96,lane=9,where=np.abs(X+Z*.17)>8.5):
        k=w.rng(x*91+z);todo=[(x,y+1,z,0)]
        while todo:
            a,b,c,l=todo.pop();e=int(k.integers(2,5))
            for j in range(e):w.put(a,b+j,c,'chorus_plant',True)
            if l>=3 or k.random()<.12*l:w.put(a,b+e,c,'chorus_flower',True);continue
            for u,v in k.permutation([(1,0),(-1,0),(0,1),(0,-1)])[:int(k.integers(1,4))]:
                if not w.get(np.clip(a+u,-S,S-1),min(b+e-1,HIGH-1),np.clip(c+v,-S,S-1)):w.put(a+u,b+e-1,c+v,'chorus_plant',True);todo.append((a+u,b+e,c+v,l+1))
    # end city
    def tower(cx,cz,y,a,floors,f=6):
        for i in range(floors):
            b=y+i*f;h=a+(1 if i%2 else 0);w.box(cx-h,b,cz-h,cx+h,b,cz+h,'purpur_block');w.box(cx-a,b+1,cz-a,cx+a,b+f-1,cz+a,'purpur_block');w.clear(cx-a+1,b+1,cz-a+1,cx+a-1,b+f-1,cz+a-1)
            for u in (-a,a):
                for v in (-a,a):w.box(cx+u,b+1,cz+v,cx+u,b+f-1,cz+v,'purpur_pillar');w.put(cx+u+(1 if u>0 else -1),b,cz+v,'end_rod')
            for u in range(-a+2,a-1,2):w.box(cx+u,b+2,cz+a,cx+u,b+4,cz+a,'window_end');w.box(cx+a,b+2,cz+u,cx+a,b+4,cz+u,'window_end')
        b=y+floors*f
        for j in range(4):h=a+2-j;w.box(cx-h,b+j,cz-h,cx+h,b+j,cz+h,'purpur_block' if j%2 else 'end_stone_bricks')
        w.box(cx,b+4,cz,cx,b+7,cz,'end_rod')
    tower(-46,-60,10,4,5);tower(-36,-66,10,3,3);tower(-55,-68,10,3,4);w.box(-46,27,-66,-36,27,-64,'end_stone_bricks')
    # stage
    w.clear(-6,1,-5,6,14,26);w.disc(0,0,5.4,0,'end_stone_bricks');w.g[(np.abs(r-4.3)<.55),-LOW]=w.id('obsidian');w.disc(0,0,1.2,0,'crying_obsidian')
    w.disc(-8,-9,3.2,1,'obsidian');w.disc(-8,-9,2,2,'obsidian');w.box(-8,2,-9,-8,4,-9,'obsidian');w.put(-8,5,-9,'dragon_egg')
    for x,z in ((-10,-8),(-6,-8),(-10,-11),(-6,-11)):w.put(x,2,z,'end_rod')

# ============================================================ 3. skylands
@dimension('skylands','Skylands','Floating golden groves, waterfalls into a cloud sea and a marble temple.',
 'air grass dirt rock water birch_wood gold_leaves azalea_leaves leaves log quartz_block quartz_pillar quartz_bricks chiseled_quartz gold_block cloud bush daisy gold poppy vine lantern path moss_block pink_tulip',
 dict(zenith=[.075,.225,.80],horizon=[.50,.74,1.06],nadir=[.70,.84,1.0],fog=[.60,.76,.98],density=.0030,base=-14,falloff=9,fogSun=.10,ambient=[.16,.20,.27],skylight=[.42,.56,.78],sunDir=[-.58,.60,.30],sunColor=[3.5,3.0,2.25],sunSize=.03,sunGlow=1,glow=.002,shafts=.0022,clouds=.42,cloudY=62,cloudColor=[1.15,1.17,1.22],sea=1,seaTint=[.05,.34,.42],seaClarity=.16,bounce=.10,reach=4,exposure=.86,bloom=.10,knee=1.25,keyDir=[.4,.4,.8],keyColor=[.35,.33,.30],rimDir=[-.6,.4,-.6],rimColor=[.7,.6,.42],saturation=1.12,contrast=.16,gamma=[1.02,1.02,1.0]),
 [6.2,4.2,14.5,-1.6,5.4,-14,60],['pollen','drift_petals'],spec=dict(grass=dict(tint=((.50,.86,.14),(1,1,1),(1,1,1))),bush=dict(tint=(.38,.66,.12))))
def skylands(w):
    X,Z=w.X,w.Z;m=w.fbm(.11,4,2);n=w.fbm(.06,3,3);sp=w.noise(.27,4)
    isles=((0,0,1,15,0),(-27,4,-24,12,1),(25,9,-31,13,1),(-2,15,-62,20,2),(-52,13,-56,14,1),(47,-3,-10,10,1),(-35,-5,10,9,1),(32,23,-74,10,1),(-17,25,-44,6,1),(13,-6,-20,6,1),(66,18,-60,13,1),(-70,24,-84,12,1),(-78,2,-18,11,1),(38,-8,28,9,1),(12,31,-52,4,1),(70,-6,-96,15,1),(-30,33,-88,7,1))
    for cx,cy,cz,a,k in isles:
        d=np.hypot(X-cx+.5,(Z-cz+.5)*1.08)/a+.42*(m-.5);q=np.clip(1-d*d,0,1);t=cy+np.floor((n-.35)*4*np.clip(1.2-d,0,1)*(0 if not k else 1)*q**.3+.01);b=cy-1-q**.75*a*.95-sp*sp*a*.55*q
        for name,lo,hi in (('rock',b,t-3),('dirt',np.maximum(b,t-3),t-1),('grass',t,t)):w.g[(w.Y>=lo[:,:,None])&(w.Y<=hi[:,:,None])&(d<1)[:,:,None]]=w.id(name)
    w.g[w.solid('rock')&(w.noise3(.2,5)>.66)]=w.id('moss_block')
    where=~((np.abs(X)<9)&(Z>-9))&(np.hypot(X+2,Z+62)>15)
    for i,(x,y,z) in enumerate(w.spots('grass',74,3,5,8,110,where=where)):
        k=w.rng(i);w.tree(x,y,z,int(k.integers(5,9)),'birch_wood' if i%3 else 'log',('gold_leaves','gold_leaves','azalea_leaves','leaves')[i%4],k.uniform(2.4,3.6))
    # waterfalls
    for x,y,z,u,v in ((-21,4,-17,1,1),(19,9,-24,-1,1),(-9,15,-46,0,1),(6,15,-45,0,1),(40,-3,-8,-1,0),(27,23,-66,0,1),(11,0,-7,1,0),(-46,13,-46,1,1)):
        for s in range(3):
            a,b=x+(s-1)*(v!=0),z+(s-1)*(u!=0 and v==0)
            for d in range(7):
                p,q=a+u*d,b+v*d
                if w.solid('grass')[int(p)+S,int(q)+S].any() and d<6:
                    j=np.flatnonzero(w.solid('grass')[int(p)+S,int(q)+S])[-1]+LOW;w.put(p,j,q,'water')
                else:w.box(p,LOW,q,p,y,q,'water','air');break
    # temple
    y=16
    for j,a in enumerate((12,11,10)):w.box(-2-a,y-1+j,-62-int(a*.75),-2+a,y-1+j,-62+int(a*.75),'quartz_bricks')
    y+=2
    for x in range(-11,8,3):
        for z in (-69,-56):w.box(x,y,z,x,y+9,z,'quartz_pillar');w.box(x-1,y+10,z-1,x+1,y+10,z+1,'chiseled_quartz');w.box(x-1,y-1,z-1,x+1,y-1,z+1,'chiseled_quartz')
    for z in range(-66,-57,3):
        for x in (-11,7):w.box(x,y,z,x,y+9,z,'quartz_pillar')
    w.box(-13,y+11,-71,9,y+12,-54,'quartz_block');w.box(-13,y+12,-54,9,y+12,-54,'gold_block')
    for j in range(6):w.box(-12+2*j,y+13+j,-71,8-2*j,y+13+j,-54,'quartz_block')
    w.box(-3,y,-64,-1,y+3,-62,'gold_block');w.put(-2,y+4,-63,'lantern');w.clear(-3,y,-55,-1,y+3,-54)
    # cloud sea
    c=w.fbm(.05,4,9)*.75+w.noise(.02,10)*.35;t=np.floor(-15+np.clip((c-.40)*22,-2,7));w.g[(w.g==0)&(w.Y<=t[:,:,None])]=w.id('cloud')
    b=w.fbm(.07,3,11);hi=(b>.70)&(w.r>40);w.g[(w.g==0)&hi[:,:,None]&(w.Y>=40)&(w.Y<=40+(b*12-7)[:,:,None])]=w.id('cloud')
    w.plants('grass',dict(bush=.20,daisy=.018,gold=.018,poppy=.012,pink_tulip=.02),2,near=3.4);w.clear(-5,1,-4,5,14,18)
    u=np.argwhere(w.under()&w.solid('dirt','rock','moss_block'));q=w.rng(6)
    for i,k,j in u[q.choice(len(u),900,False)]:w.box(i-S,j+LOW-q.integers(2,7),k-S,i-S,j+LOW-1,k-S,'vine','air')
    ring=(np.abs(w.r-4.6)<.6);w.g[ring&(w.noise(.8,4)>.3),-LOW]=w.id('path')

# ============================================================ 4. frost
@dimension('frost','Frostfall','A mirror-dark frozen lake, ice spires and a warm cabin under the aurora.',
 'air snow ice packed_ice blue_ice rock spruce_log spruce_leaves snowy_leaves spruce_planks snow_bricks snow_layer window_warm lantern campfire fire chain post dark_oak_log cobbled_deepslate',
 dict(zenith=[.006,.016,.050],horizon=[.030,.082,.150],nadir=[.02,.05,.09],fog=[.030,.080,.140],density=.0055,base=-1,falloff=11,ambient=[.030,.048,.088],skylight=[.070,.135,.225],sunDir=[.52,.55,-.50],sunColor=[.62,.92,1.55],sunSize=.04,sunGlow=.15,glow=.010,stars=.6,nebula=.10,nebA=[.05,.2,.5],nebB=[.1,.4,.5],aurora=1.9,auA=[.03,1.0,.42],auB=[.42,.12,1.1],moon=1.5,moonDir=[.62,.40,-.68],moonSize=.042,reach=5.5,exposure=1.45,bloom=.17,knee=.9,keyDir=[-.45,.4,.8],keyColor=[.42,.52,.72],rimDir=[.5,.35,-.7],rimColor=[.6,1.3,1.8],lift=[.0,.006,.016],saturation=1.10,contrast=.18),
 [4.2,1.7,11.5,-1.4,6.4,-12,64],['snow','frost_glitter'])
def frost(w):
    X,Z,r=w.X,w.Z,w.r;n=w.fbm(.03,4,1);m=w.fbm(.09,3,2);lake=np.hypot(X/25.,(Z+9)/24.)+.28*(m-.5)
    h=np.where(lake<1,-3,0)+smooth(1.,1.7,lake)*(1+n*9+m*2)+smooth(48,96,r)*(n*34+6)
    w.ground(h,'snow','snow','rock',4);w.g[(lake<1)[:,:,None]&(w.Y<=0)&(w.Y>=-2)]=w.id('ice')
    cr=np.abs(w.noise(.17,21)-.5)<.022;w.g[(lake<1)&cr,-LOW]=w.id('packed_ice');sn=(lake<1)&(w.noise(.13,22)*.6+w.noise(.4,23)*.4>.62)&(r>4);w.g[sn,1-LOW]=w.id('snow_layer')
    for x,z,a,t,dx,dz in ((-17,-31,4.2,29,2,1),(-7,-41,5.4,43,-2,-2),(14,-36,4.8,35,1,2),(23,-26,3.6,22,3,0),(31,-47,6,49,-3,1),(-31,-41,5,34,-1,2),(-26,-22,2.6,14,-2,1),(5,-32,2.2,13,0,1),(-46,-57,6,40,3,1),(50,-34,4.6,30,1,1),(12,-60,6,47,2,-1),(-14,-24,1.7,9,1,1),(18,-19,1.6,8,1,0),(-68,-34,5,32,2,2),(64,-66,7,44,-2,0)):
        w.line((x,-3,z),(x+dx,t,z+dz),a,.35,'packed_ice');w.line((x,-3,z),(x+dx*.62,t*.62,z+dz*.62),a*.55,.3,'blue_ice')
        for k in range(3):u=w.rng(x*7+k).uniform(-1,1,2)*a*1.7;w.line((x+u[0],-2,z+u[1]),(x+u[0]*1.5,t*.33,z+u[1]*1.5),a*.42,.25,'packed_ice' if k%2 else 'blue_ice')
    v=w.solid('packed_ice')&(w.noise3(.3,7)>.72);w.paint(v,'blue_ice')
    ok=(lake>1.12)&~((np.abs(X+25)<9)&(np.abs(Z+3)<9))
    for i,(x,y,z) in enumerate(w.spots('snow',150,5,5,14,108,where=ok,lane=9)):w.spruce(x,y,z,int(w.rng(i).integers(7,15)),'spruce_leaves','snowy_leaves')
    # cabin on the shore
    cx,cz=-25,-3;y=int(max(1,h[cx-3+S:cx+5+S,cz-3+S:cz+4+S].max()));w.box(cx-5,y-4,cz-5,cx+5,y,cz+5,'snow');w.clear(cx-6,y+1,cz-6,cx+9,y+13,cz+6)
    w.box(cx-4,y+1,cz-4,cx+4,y+4,cz+4,'spruce_planks');w.clear(cx-3,y+1,cz-3,cx+3,y+4,cz+3)
    for u in (-4,4):
        for v2 in (-4,4):w.box(cx+u,y+1,cz+v2,cx+u,y+5,cz+v2,'dark_oak_log')
    for v2 in (-2,1):w.box(cx+4,y+2,cz+v2,cx+4,y+3,cz+v2+1,'window_warm');w.box(cx+v2,y+2,cz+4,cx+v2+1,y+3,cz+4,'window_warm')
    for j in range(6):w.box(cx-5,y+5+j,cz-5+j,cx+5,y+5+j,cz+5-j,'dark_oak_log' if j<5 else 'snow');w.box(cx-5,y+6+j,cz-5+j,cx+5,y+6+j,cz-5+j,'snow_layer','air');w.box(cx-5,y+6+j,cz+5-j,cx+5,y+6+j,cz+5-j,'snow_layer','air')
    w.box(cx-2,y+7,cz-2,cx-2,y+12,cz-2,'cobbled_deepslate');w.put(cx+6,y+1,cz+3,'post');w.put(cx+6,y+2,cz+3,'post');w.put(cx+6,y+3,cz+3,'lantern')
    w.clear(-5,1,-4,5,14,20);w.g[(lake<1)&(r<5.5),1-LOW]=0
    w.put(-7,1,-4,'campfire');w.put(-7,2,-4,'fire')
    for x,z in ((7,-7),(9,2),(-9,3)):w.put(x,1,z,'post');w.put(x,2,z,'post');w.put(x,3,z,'lantern')

# ============================================================ 5. blossom
@dimension('blossom','Blossom Shrine','Sunset through cherry canopies, a vermilion gate and a pagoda below a snow peak.',
 'air grass dirt rock snow water sand cherry_log cherry_leaves petals wildflowers bush red_terracotta red_concrete black_concrete stone_bricks mossy_stone_bricks smooth_stone lantern red_lantern post white_terracotta deepslate_tiles window_warm gold_block dark_oak_planks moss_block pink_tulip chain gravel',
 dict(zenith=[.13,.17,.46],horizon=[1.02,.50,.40],nadir=[.6,.3,.22],fog=[.70,.38,.40],density=.0036,base=0,falloff=12,fogSun=.03,ambient=[.21,.165,.215],skylight=[.46,.37,.50],sunDir=[-.46,.27,-.72],sunColor=[4.0,1.95,1.05],sunSize=.03,sunGlow=.55,glow=.004,shafts=.0024,clouds=.36,cloudY=66,cloudColor=[1.25,.62,.50],sea=1,seaTint=[.10,.20,.20],seaClarity=.22,bounce=.13,reach=4.5,exposure=1.10,bloom=.14,knee=1.1,keyDir=[.5,.45,.8],keyColor=[.62,.46,.48],rimDir=[-.5,.35,-.7],rimColor=[1.8,.85,.4],lift=[.012,.0,.014],saturation=1.12,contrast=.14),
 [5.4,2.5,14.5,-1.2,4.7,-10,54],['petals','fireflies_day'],spec=dict(grass=dict(tint=((.42,.52,.13),(1,1,1),(1,1,1))),bush=dict(tint=(.46,.56,.16))))
def blossom(w):
    X,Z,r=w.X,w.Z,w.r;n=w.fbm(.032,4,1);m=w.fbm(.1,3,2);ax=np.abs(X+.5);path=smooth(4,12,ax)
    h=(n*11-3)*smooth(9,34,r)*(.25+.75*path);river=np.abs(Z+21+2.5*np.sin(X*.11));h=np.where(river<4.6,np.minimum(h,-3+river*.35),h);h=np.where((river<8)&(river>=4.6),np.minimum(h,(river-4.6)*1.2),h)
    peak=np.clip(1-np.hypot(X-26,Z+112)/70,0,1);mt=peak**1.45*66+w.fbm(.09,3,7)*8*peak;h=np.maximum(h,mt-2)
    w.ground(np.minimum(h,54),'grass','dirt','rock');w.g[(w.g>0)&((mt>15)&(mt>h-3))[:,:,None]&(w.Y>12)]=w.id('rock');w.g[(w.g>0)&(w.Y>28+m[:,:,None]*13)]=w.id('snow');w.flood(-1,'water')
    w.g[(river<4.6)[:,:,None]&w.solid('grass')&(w.Y<=0)]=w.id('sand')
    # path, bridge and lights
    p=(ax<2.3)&(Z<6)&(Z>-46);k=w.noise(.9,6)
    for name,c in (('stone_bricks',k>.45),('mossy_stone_bricks',(k<=.45)&(k>.2)),('smooth_stone',k<=.2)):
        q=p&c&(river>5.4);t=w.top()&q[:,:,None]&(w.Y<9);w.paint(t,name)
    for z in range(-28,-14):
        y=int(round(2.4*np.sin((z+28)/13*np.pi)));w.box(-3,y,z,2,y,z,'dark_oak_planks');w.clear(-3,y+1,z,2,y+6,z)
        for x in (-4,3):w.box(x,y,z,x,y+1,z,'red_concrete');w.put(x,y+2,z,'red_concrete') if z%4==0 else None
    # torii
    for x in (-6,5):w.box(x,1,-9,x,11,-9,'red_concrete');w.box(x,1,-9,x,1,-9,'black_concrete');w.box(x-0,0,-10,x,0,-8,'stone_bricks')
    w.box(-7,8,-9,6,8,-9,'red_concrete');w.box(-9,11,-9,8,11,-9,'red_concrete');w.box(-10,12,-9,9,12,-9,'black_concrete');w.put(-10,13,-9,'black_concrete');w.put(9,13,-9,'black_concrete');w.box(-1,9,-9,0,10,-9,'gold_block')
    for x in (-4,3):w.put(x,7,-9,'red_lantern')
    # trees
    where=(river>7)&(ax>6.5)&~((ax<17)&(Z<-32)&(Z>-62));fixed=[(-14,-5),(14,-7),(-15,-15),(15,-16),(-13,7),(14,6)]
    def top(x,z):return int(np.flatnonzero(w.solid('grass','dirt','rock','stone_bricks')[x+S,z+S])[-1])+LOW
    spots=[(x,top(x,z),z) for x,z in fixed]+w.spots('grass',46,8,8,19,84,where=where,lane=15)
    for i,(x,y,z) in enumerate(spots):
        k=w.rng(i+50);H=k.uniform(5,8.5) if i>=6 else k.uniform(6.5,8.5);base=np.array([x+.5,y+1,z+.5]);lean=k.uniform(-1.4,1.4,2);mid=base+[lean[0],H*.55,lean[1]];w.line(base,mid,1.0,.75,'cherry_log')
        for b in range(4):
            a=b*1.57+k.uniform(0,1.2);R=k.uniform(2.2,4.2);e=mid+[np.cos(a)*R,H*.45+k.uniform(-.6,1.2),np.sin(a)*R];w.line(mid,e,.7,.4,'cherry_log');w.blob(e+[0,.8,0],(k.uniform(2.6,3.7),k.uniform(1.5,2.2),k.uniform(2.6,3.7)),'cherry_leaves',.8)
            for d in range(5):u=k.uniform(-2.6,2.6,2);w.box(e[0]+u[0],e[1]-k.integers(1,4),e[2]+u[1],e[0]+u[0],e[1],e[2]+u[1],'cherry_leaves','air')
        w.blob(mid+[0,H*.55+1,0],(3.2,2,3.2),'cherry_leaves',.8)
    # pagoda
    y=2;cz=-47;w.box(-13,-2,cz-13,12,y,cz+13,'stone_bricks')
    for z in range(-34,-30):w.box(-3,-2,z,2,y-(z+34),z,'smooth_stone')
    for i in range(4):
        a=8-int(i*1.6);b=y+1+i*8
        w.box(-a-1,b,cz-a,a,b+4,cz+a,'white_terracotta');w.clear(-a,b,cz-a+1,a-1,b+4,cz+a-1)
        for x in range(-a-1,a+1,3):w.box(x,b,cz+a,x,b+4,cz+a,'red_terracotta');w.box(x+1,b+1,cz+a,x+1,b+3,cz+a,'window_warm') if abs(x+1)>1 or i else None
        for z in range(cz-a,cz+a+1,3):w.box(a,b,z,a,b+4,z,'red_terracotta');w.box(-a-1,b,z,-a-1,b+4,z,'red_terracotta')
        for j,e in enumerate((4,3,2,1)):w.box(-a-1-e,b+5+j*(j<3)+(j==3)*2,cz-a-e,a+e,b+5+j*(j<3)+(j==3)*2,cz+a+e,'deepslate_tiles')
        for sx in (-a-5,a+4):
            for sz in (cz-a-4,cz+a+4):w.box(sx,b+5,sz,sx,b+6,sz,'deepslate_tiles');w.put(sx,b+4,sz,'red_lantern')
    w.clear(-2,3,cz+8,1,6,cz+8);w.box(-1,y+33,cz,0,y+38,cz,'gold_block')
    for z in (-3,3,-14,-31):
        for x in (-4,3):
            if z>-12:w.box(x,1,z,x,1,z,'stone_bricks');w.put(x,2,z,'lantern')
    w.plants('grass',dict(bush=.16,wildflowers=.10,pink_tulip=.02,petals=.30),3,near=4);w.clear(-3,1,-3,2,14,20)
    for x,z in ((-4,-3),(3,-3),(-4,3),(3,3)):w.put(x,1,z,'stone_bricks');w.put(x,2,z,'lantern')

# ============================================================ 6. deep dark
@dimension('deepdark','Deep Dark','A drowned-quiet city of sculk and soul light around a gate that hums.',
 'air deepslate cobbled_deepslate deepslate_bricks deepslate_tiles chiseled_deepslate polished_deepslate reinforced_deepslate sculk sculk_catalyst sculk_sensor sculk_shrieker soul_lantern soul_fire soul_sand chain rift gray_wool tuff basalt polished_basalt dark_oak_planks',
 dict(zenith=[.001,.005,.008],horizon=[.003,.016,.022],nadir=[.001,.004,.006],fog=[.0035,.020,.027],density=.0125,base=0,falloff=40,ambient=[.017,.030,.038],glow=.016,gi=1.12,reach=6,exposure=1.75,bloom=.22,knee=.7,keyDir=[-.4,.5,.8],keyColor=[.30,.40,.46],rimDir=[.3,.3,-.9],rimColor=[.15,1.7,1.7],lift=[.0,.006,.012],saturation=1.10,contrast=.18),
 [-4.4,2.0,12.0,1.6,5.4,-10,58],['sculk_souls','spores_cyan'])
def deepdark(w):
    X,Z,r=w.X,w.Z,w.r;n=w.fbm(.04,4,1);m=w.fbm(.11,3,2);ax=np.abs(X+.5);hall=1-smooth(9,20,ax)
    h=(n*9-3.4+m*2)*(1-hall)*smooth(8,16,r+0)+smooth(40,70,ax)*26+smooth(74,100,-Z)*40+smooth(34,60,Z)*30
    w.ground(h,'deepslate','deepslate','deepslate');c=31+w.fbm(.05,3,4)*13-w.noise(.17,5)**5*26*(1-hall*.8)-w.noise(.4,6)**8*13;w.roof(np.maximum(c,10),'deepslate')
    rock=w.solid('deepslate');v=w.noise3(.13,8);w.paint(rock&(v>.76),'tuff');w.paint(rock&(v<.16),'cobbled_deepslate')
    # boulevard
    road=(ax<7)&(Z<10)&(Z>-66);k=w.noise(.8,9);w.g[road[:,:,None]&(w.Y<=0)&(w.Y>-3)]=w.id('deepslate_tiles');w.g[(ax<7)&(ax>5)&(Z<10)&(Z>-66),-LOW]=w.id('polished_deepslate');w.g[(ax<2.2)&(Z<6)&(Z>-60)&(k>.25),-LOW]=w.id('gray_wool')
    for z in range(-60,8,11):
        for x in (-10,8):
            if z>-7:continue
            t=17+int(w.rng(x*z).integers(-6,4));w.box(x,1,z,x+1,t,z+1,'polished_basalt');w.box(x-1,1,z-1,x+2,1,z+2,'deepslate_bricks');w.box(x-1,t,z-1,x+2,t,z+2,'chiseled_deepslate');a=1 if x<0 else -1
            w.box(x+(2 if a>0 else -1),t-3,z,x+(3 if a>0 else -2),t-3,z,'dark_oak_planks');lx=x+(3 if a>0 else -2);w.box(lx,t-6,z,lx,t-4,z,'chain');w.put(lx,t-7,z,'soul_lantern')
    # ruined halls on both sides
    q=w.rng(11)
    for sx in (-1,1):
        for z in (-16,-34,-52):
            x0=sx*17;x1=sx*(17+int(q.integers(9,15)));a=int(q.integers(8,14));w.box(x0,-3,z-6,x1,0,z+6,'deepslate_bricks');lo,hi=sorted((x0,x1))
            for x in range(lo,hi+1):
                for zz in (z-6,z+6):
                    t=int(a*(.45+.55*q.random()));w.box(x,1,zz,x,t,zz,'deepslate_bricks')
            for zz in range(z-6,z+7):
                if abs(zz-z)>1:w.box(x0,1,zz,x0,int(a*(.5+.5*q.random())),zz,'deepslate_tiles')
            for zz in (z-5,z+5):w.box(x0-sx,1,zz,x0-sx,a+2,zz,'polished_deepslate');w.put(x0-sx,a+3,zz,'soul_lantern')
            w.put(x0+sx*4,1,z,'soul_sand');w.put(x0+sx*4,2,z,'soul_fire')
    # the gate
    z=-44;w.box(-14,1,z-4,13,2,z+4,'deepslate_bricks');w.box(-12,3,z-3,11,3,z+3,'polished_deepslate')
    for x in (-13,-12,11,12):w.box(x,3,z-1,x,24,z+1,'reinforced_deepslate')
    w.box(-13,22,z-1,12,24,z+1,'reinforced_deepslate');w.box(-11,4,z,10,21,z,'rift')
    for x in (-15,14):w.box(x,1,z-1,x,28,z+1,'chiseled_deepslate');w.put(x,29,z,'soul_sand');w.put(x,30,z,'soul_fire')
    for i in range(5):w.box(-4,1,z+5+i,3,max(1,3-i),z+5+i,'deepslate_tiles') if i<3 else None
    # sculk growth
    s=w.fbm3(.085,3,12);t=w.top();u=w.under();grow=(s>.535)&(r>6)[:,:,None]&(w.g>0)&~w.solid('rift','reinforced_deepslate','soul_lantern','soul_fire','chain','polished_basalt','gray_wool');edge=t|u|np.roll(w.g==0,1,0)|np.roll(w.g==0,-1,0)|np.roll(w.g==0,1,1)|np.roll(w.g==0,-1,1);w.paint(grow&edge,'sculk')
    w.plants('sculk',dict(sculk_sensor=.045,sculk_catalyst=.020,sculk_shrieker=.010),5,near=7);w.clear(-5,1,-5,4,14,22)
    w.disc(0,0,4.8,0,'deepslate_tiles');w.g[np.abs(r-3.7)<.5,-LOW]=w.id('chiseled_deepslate')
    for x,zz in ((-6,-4),(5,-4),(-6,5),(5,5)):w.box(x,1,zz,x,2,zz,'polished_deepslate');w.put(x,3,zz,'soul_lantern')

# ============================================================ 7. geode
@dimension('geode','Crystal Hollow','Inside a mountain-sized geode, light falls on towering crystals and still water.',
 'air rock smooth_basalt calcite amethyst_block amethyst_cluster large_amethyst_bud crystal_violet crystal_rose crystal_azure crystal_ember crystal_jade water tuff polished_tuff moss_block glow_vine',
 dict(zenith=[.8,.9,1.2],horizon=[.05,.03,.09],nadir=[.02,.01,.04],fog=[.030,.018,.060],density=.0060,base=0,falloff=30,ambient=[.055,.045,.090],sunDir=[.12,.93,.10],sunColor=[4.2,3.7,3.4],sunSize=.03,glow=.011,shafts=.0095,sea=.5,seaTint=[.10,.07,.30],seaClarity=.10,bounce=.10,reach=6,exposure=1.22,bloom=.19,knee=.85,keyDir=[-.4,.5,.8],keyColor=[1.05,.85,1.35],rimDir=[.5,.4,-.7],rimColor=[2.6,1.0,2.6],lift=[.008,.0,.018],saturation=1.10,contrast=.18),
 [6.0,2.6,12.5,-1.8,6.0,-12,62],['crystal_dust','sparkle_field'])
def geode(w):
    X,Z,r=w.X,w.Z,w.r;w.g[:]=w.id('rock');y=w.Y[None,None,:];b=w.fbm3(.06,3,1);d=np.sqrt((X/40.)**2+((Z+12)/42.)**2)[:,:,None]
    e=np.sqrt(d**2+((y-9)/31.)**2)+.30*(b-.5)
    w.g[e<1.26]=w.id('smooth_basalt');w.g[e<1.14]=w.id('calcite');w.g[e<1.06]=w.id('amethyst_block');w.g[(e<1.)&(y>0)]=0
    fl=w.fbm(.08,3,2);h=np.floor((fl*7-2.4)*smooth(7,15,r)+smooth(20,40,np.hypot(X,Z+12))*7);w.g[(y<=h[:,:,None])&(e<1.04)]=w.id('calcite');w.g[(y==h[:,:,None])&(e<1.04)]=w.id('amethyst_block')
    pool=np.hypot((X+1)/11.5,(Z+17)/8.5)+.35*(fl-.5);w.g[(pool<1.12)[:,:,None]&(y>=0)&(y<4)&(e<1)]=0;w.g[(pool<1)[:,:,None]&(y<=0)&(y>-4)]=w.id('water');w.g[(pool<1.12)[:,:,None]&(y==-4)]=w.id('calcite');w.g[(pool>=1)&(pool<1.12),-LOW]=w.id('calcite')
    hole=np.hypot(X+1,Z+15)+4*(fl-.5);w.g[(hole<6.5)[:,:,None]&(y>20)]=0;hole=np.hypot(X-22,Z+30)+4*(fl-.5);w.g[(hole<3.6)[:,:,None]&(y>18)]=0
    cols=('crystal_violet','crystal_rose','crystal_azure','crystal_violet','crystal_ember','crystal_jade')
    def spire(a,b,r0,c):
        a=np.array(a,float);b=np.array(b,float);w.line(a,a+(b-a)*.82,r0,r0*.8,c);w.line(a+(b-a)*.82,b,r0*.8,.1,c);w.line(a,a+(b-a)*.25,r0+.9,r0+.4,'amethyst_block')
    for i,(x,z,t,dx,dz,a) in enumerate(((-14,-20,21,5,2,2.2),(-18,-15,14,3,5,1.6),(13,-22,24,-4,3,2.4),(18,-18,15,-2,5,1.6),(9,-31,29,2,2,2.6),(-7,-33,27,-3,2,2.4),(24,-8,17,-6,1,1.9),(-25,-4,18,7,-2,2.0),(-2,-37,19,1,3,1.7),(27,-26,22,-5,2,2.0),(-27,-26,24,4,3,2.2),(17,-3,8,-2,1,1.0),(-15,-6,9,3,-1,1.1),(5,-27,11,1,3,1.1),(-9,-26,10,-1,3,1.0),(12,-11,6,-1,1,.8),(-10,-10,5,1,0,.8))):
        spire((x,-2,z),(x+dx,t,z+dz),a,cols[i%6])
        for k in range(4):q=w.rng(i*9+k);u=q.uniform(-1,1,2)*a*1.9;spire((x+u[0],-1,z+u[1]),(x+u[0]*2.3,t*q.uniform(.22,.5),z+u[1]*2.3),a*.42,cols[(i+k)%6])
    q=w.rng(5);u=np.argwhere(w.under()&w.solid('amethyst_block')&(w.Y>16))
    for j,(i,k,l) in enumerate(u[q.choice(len(u),46,False)]):
        t=q.uniform(3,12);spire((i-S+.5,l+LOW+1,k-S+.5),(i-S+.5+q.uniform(-1.5,1.5),l+LOW-t,k-S+.5+q.uniform(-1.5,1.5)),q.uniform(.6,1.5),cols[j%6])
    w.plants('amethyst_block',dict(amethyst_cluster=.11,large_amethyst_bud=.10),3,near=5.5);w.plants('calcite',dict(amethyst_cluster=.04),4,near=6)
    w.clear(-6,1,-5,6,12,24);w.disc(0,0,5,0,'polished_tuff');w.g[np.abs(r-4.2)<.55,-LOW]=w.id('amethyst_block');w.disc(0,0,1.2,0,'crystal_violet')

# ============================================================ 8. neon
@dimension('neon','Neon Sprawl','A rain-soaked megacity canyon where every sign bleeds into the street.',
 'air road kerb lane black_concrete gray_concrete cyan_terracotta blue_terracotta deepslate_tiles polished_deepslate window_dark glass_dark window_warm_city window_cyan window_pink window_white neon_red neon_cyan neon_pink neon_violet neon_yellow neon_green neon_white chain netherite',
 dict(zenith=[.012,.012,.040],horizon=[.110,.040,.150],nadir=[.02,.01,.03],fog=[.055,.026,.088],density=.0088,base=0,falloff=30,ambient=[.030,.028,.055],skylight=[.030,.030,.070],glow=.010,gi=1.0,moon=1.1,moonDir=[-.05,.30,-.95],moonSize=.10,stars=.25,reach=5.5,exposure=1.30,bloom=.15,knee=1.1,streak=.22,keyDir=[-.35,.4,.8],keyColor=[1.25,1.05,1.55],rimDir=[.5,.3,-.8],rimColor=[1.0,4.2,5.4],lift=[.006,.0,.022],saturation=1.12,contrast=.20,aberration=.0016),
 [2.6,1.5,13.5,-.6,6.6,-12,64],['rain','splashes','sky_traffic'])
def neon(w):
    X,Z=w.X,w.Z;w.g[:,:,:-LOW]=w.id('gray_concrete');ax=np.abs(X+.5);w.g[:,:,-LOW]=w.id('kerb');w.g[ax<6,-LOW]=w.id('road');w.g[(ax<1)&(Z%8<4),-LOW]=w.id('lane');w.g[(ax<6)&(Z>-9)&(Z<-5)&(X%2==0),-LOW]=w.id('lane')
    q=w.rng(4);wall=('black_concrete','gray_concrete','cyan_terracotta','blue_terracotta','deepslate_tiles','polished_deepslate','glass_dark');win=('window_warm_city','window_cyan','window_pink','window_white','window_warm_city','window_cyan');neo=('neon_red','neon_cyan','neon_pink','neon_violet','neon_yellow','neon_green')
    def tower(x0,x1,z0,z1,h,sx,near):
        a,b=sorted((x0,x1));base=wall[q.integers(len(wall))];c=win[q.integers(len(win))];c2=win[q.integers(len(win))];w.box(a,1,z0,b,h,z1,base)
        v=w.g[max(a,-S)+S:min(b,S-1)+S+1,max(z0,-S)+S:min(z1,S-1)+S+1];n=v.shape;xs,zs=np.meshgrid(np.arange(n[0]),np.arange(n[1]),indexing='ij');edge=(xs==0)|(xs==n[0]-1)|(zs==0)|(zs==n[1]-1)
        ys=np.arange(6,h-1);style=q.integers(3);run=np.where((zs==0)|(zs==n[1]-1),xs,zs)
        mask=((run%3!=0) if style==0 else (run%2==1) if style==1 else (run%5!=0))[:,:,None]&((ys%4!=0) if style!=2 else (ys%3==1));mask&=edge[:,:,None];corner=((xs==0)|(xs==n[0]-1))&((zs==0)|(zs==n[1]-1));mask&=~corner[:,:,None]
        lit=q.random((n[0]//3+1,n[1]//3+1,len(ys)//3+1)).repeat(3,0).repeat(3,1).repeat(3,2)[:n[0],:n[1],:len(ys)];p=.40 if near else .30;sub=v[:,:,6-LOW:h-1-LOW];sub[mask]=w.id('window_dark');sub[mask&(lit<p)]=w.id(c);sub[mask&(lit>1-p*.28)]=w.id(c2)
        w.box(a-1,h,z0-1,b+1,h,z1+1,base) if near else None
        if q.random()<.65:k=neo[q.integers(6)];w.box(a,h+1,z1,b,h+1,z1,k);w.box(a if sx<0 else a,h+1,z0,a,h+1,z1,k);w.box(b,h+1,z0,b,h+1,z1,k)
        if q.random()<.5:cx,cz=(a+b)//2,(z0+z1)//2;t=int(q.integers(4,11));w.box(cx,h+1,cz,cx,min(h+t,54),cz,'netherite');w.put(cx,min(h+t+1,55),cz,'neon_red')
        return base
    for sx in (-1,1):
        z=44
        while z>-108:
            L=int(q.integers(9,16));h=int(q.integers(16,40)) if z>-60 else int(q.integers(26,52));x0=sx*9-(sx<0)*1;x1=x0+sx*int(q.integers(9,15));z0=z-L;tower(x0,x1,z0,z,h,sx,True);f=x0-sx
            k=neo[q.integers(6)];k2=neo[q.integers(6)]
            # shopfront, awning, ribbons
            for zz in range(z0+1,z):w.box(x0,1,zz,x0,3,zz,(win[(zz//4+z)%6]) if (zz-z0)%5 else 'black_concrete')
            w.box(f,4,z0+1,f,4,z-1,'black_concrete');w.box(f,5,z0+1,f,5,z-1,k) if q.random()<.6 else None
            for yy in (h-3,) if q.random()<.5 else ():w.box(f,yy,z0,f,yy,z,k2)
            # vertical blade sign facing the camera
            if z<14 and q.random()<.9:
                top=int(min(h-2,q.integers(17,30)));hgt=int(q.integers(9,15));zz=int(q.integers(z0+2,z-1));xs=[f-sx*i for i in range(5)];a,b=min(xs),max(xs)
                w.box(a,top-hgt,zz,b,top,zz,'black_concrete');w.box(a,top-hgt,zz,a,top,zz,k2);w.box(b,top-hgt,zz,b,top,zz,k2);w.box(a,top,zz,b,top,zz,k2);w.box(a,top-hgt,zz,b,top-hgt,zz,k2)
                for j in range((hgt-1)//4):
                    g=q.random((3,2))<.62
                    for u in range(3):
                        for v in range(3):
                            if g[v,abs(u-1)]:w.put(a+1+u,top-2-j*4-v,zz,k)
            z=z0-int(q.integers(1,4))
        z=36
        while z>-108:
            L=int(q.integers(12,22));x0=sx*int(q.integers(27,32));tower(x0,x0+sx*int(q.integers(12,20)),z-L,z,int(q.integers(28,54)),sx,False);z-=L+int(q.integers(2,6))
        z=30
        while z>-108:
            L=int(q.integers(14,26));x0=sx*int(q.integers(56,66));tower(x0,x0+sx*22,z-L,z,int(q.integers(24,50)),sx,False);z-=L+int(q.integers(3,9))
    # landmark sign
    w.box(-9,5,-15,-5,43,-15,'black_concrete');w.box(-9,5,-15,-9,43,-15,'neon_white');w.box(-5,5,-15,-5,43,-15,'neon_white');w.box(-9,43,-15,-5,43,-15,'neon_white');w.box(-9,5,-15,-5,5,-15,'neon_white');w.glyphs('DANGER',-8,41,-15,'neon_red','black_concrete')
    # skybridges and cables
    for y0,z in ((15,-26),(24,-49),(18,-74)):
        w.box(-9,y0,z-2,8,y0+4,z+1,'glass_dark');w.box(-9,y0+1,z+1,8,y0+3,z+1,'window_dark');w.box(-9,y0,z+1,8,y0,z+1,'neon_cyan' if z>-60 else 'neon_pink')
        for x in range(-8,8,3):w.box(x,y0+1,z+1,x+1,y0+3,z+1,'window_white' if z%2 else 'window_cyan')
    for z in (-3,-20,-38,8):
        for x in (-7,6):w.box(x,1,z,x,6,z,'netherite');w.put(x+(1 if x<0 else -1),6,z,'neon_white')
    w.clear(-6,1,-4,5,30,30);w.clear(-5,1,-60,4,13,0)

# ============================================================ 9. storm
@dimension('storm','Stormwrack','Lightning over black water, a lighthouse that will not go out and a ship that did.',
 'air rock mossy_cobblestone cobbled_deepslate deepslate water white_concrete red_concrete window_warm lamp neon_white dark_oak_planks dark_oak_log spruce_planks white_wool stone_bricks mossy_stone_bricks lantern post sand gravel prismarine netherite',
 dict(zenith=[.016,.026,.044],horizon=[.085,.125,.160],nadir=[.012,.02,.026],fog=[.062,.090,.115],density=.0062,base=0,falloff=15,ambient=[.040,.056,.078],skylight=[.066,.094,.128],glow=.014,clouds=.78,cloudY=58,cloudColor=[.040,.052,.070],sea=2.6,seaTint=[.018,.060,.075],seaClarity=.5,reach=6,exposure=1.55,bloom=.18,knee=.9,flashColor=[1.9,2.3,3.4],keyDir=[-.4,.5,.8],keyColor=[.42,.48,.60],rimDir=[.5,.35,-.7],rimColor=[.9,1.3,1.8],lift=[.0,.006,.014],saturation=.96,contrast=.20),
 [5.8,2.3,13.0,-2.0,6.4,-12,60],['storm_rain','sea_spray'],spec={k:dict(tint=t) for k,t in dict(rock=(.40,.45,.54),mossy_cobblestone=(.36,.44,.46),cobbled_deepslate=(.7,.75,.85),stone_bricks=(.44,.49,.58),mossy_stone_bricks=(.36,.44,.46)).items()})
def storm(w):
    X,Z,r=w.X,w.Z,w.r;n=w.fbm(.05,4,1);m=w.fbm(.13,3,2);w.ground(-13+n*7,'gravel','deepslate','deepslate')
    def crag(cx,cz,a,t,flat=False):
        d=np.hypot(X-cx,Z-cz)/a+.6*(m-.5);k=np.clip(1-d,0,1);h=t*(np.minimum(1,k*3.2) if flat else k**.75)-9*(1-np.minimum(1,k*4));g=(d<1.25);w.ground(np.where(g,h,-16),'rock','rock','deepslate',2,where=g&(h>-14))
    crag(0,-1,12,0,True);w.g[(r<8.5)&(w.g[:,:,-LOW-1]==0),-LOW-1]=w.id('rock')
    for c in ((-21,-30,17,6,True),(22,-52,9,17),(32,-20,6,11),(42,-60,12,24),(-46,-14,10,15),(-60,-60,16,30),(8,-78,10,16),(66,-34,12,21),(-10,-15,4,3),(12,-13,4,4),(17,-40,4,7),(-34,8,7,9),(30,8,5,7)):crag(*c)
    w.flood(-2,'water');t=w.top();rk=w.solid('rock');v=w.noise(.3,8);w.paint(t&rk&(v>.62)[:,:,None],'mossy_cobblestone');w.paint(rk&(w.Y<1)&(w.noise3(.25,4)>.6),'cobbled_deepslate')
    # lighthouse
    cx,cz=-20,-31;b=int(np.flatnonzero(w.solid('rock','mossy_cobblestone')[cx+S,cz+S])[-1])+LOW;w.disc(cx,cz,6.4,b,'stone_bricks')
    for j in range(31):
        a=4.6-j*.055;d=np.hypot(X-cx,Z-cz);w.g[(d<=a)&(d>a-1.4),b+1+j-LOW]=w.id('red_concrete' if (j//5)%2 else 'white_concrete')
        if j%10 in (6,7):w.put(cx,b+1+j,cz+int(a),'window_warm');w.put(cx+int(a),b+1+j,cz,'window_warm')
    y=b+32;w.disc(cx,cz,5.2,y,'netherite');w.disc(cx,cz,2.2,y+1,'neon_white');w.disc(cx,cz,2.2,y+2,'neon_white');w.disc(cx,cz,2.2,y+3,'neon_white');w.disc(cx,cz,4.4,y+4,'red_concrete');w.disc(cx,cz,2.8,y+5,'red_concrete');w.disc(cx,cz,1,y+6,'red_concrete')
    for a in np.arange(0,6.28,.52):w.box(cx+round(4*np.cos(a)),y+1,cz+round(4*np.sin(a)),cx+round(4*np.cos(a)),y+3,cz+round(4*np.sin(a)),'netherite') if int(a/.52)%2 else None
    # wreck
    for i in range(-13,14):
        a=max(0,4.2*(1-(abs(i)/14)**2.2));x=17+i*.86;z=-25-i*.42;lift=i*.36
        for u in np.arange(-a,a+.1,.5):
            dep=-4.4*(1-(abs(u)/max(a,.3))**2.4);q=w.rng(i*50+int(u*10)).random()
            if q>.13:w.put(x+u*.45,1+lift+dep,z+u*.95,'dark_oak_planks')
            if abs(u)>a-.6 and q>.2:w.box(x+u*.45,1+lift,z+u*.95,x+u*.45,2+lift+(i>7)*2,z+u*.95,'spruce_planks')
            elif i%3 and q>.45:w.put(x+u*.45,1+lift,z+u*.95,'spruce_planks')
    for i,h in ((-4,16),(4,19)):
        x,z=17+i*.86,-25-i*.42;w.line((x,0,z),(x-5,h+i*.36,z+1),.6,.4,'dark_oak_log');w.line((x-6,h*.7,z-4),(x-1,h*.72,z+6),.45,.4,'dark_oak_log')
        for k in range(9):
            for l in range(-4,6):
                if w.rng(k*31+l+i).random()>.32+k*.03:w.put(x-3-k*.1,h*.68-k,z+l,'white_wool',True)
    # pier and stage
    w.clear(-6,1,-5,6,14,26);w.disc(0,0,5.2,0,'stone_bricks');w.g[(r<5.2)&(m>.5),-LOW]=w.id('mossy_stone_bricks')
    for z in range(5,24):w.box(-2,0,z,2,0,z,'dark_oak_planks' if z%3 else 'spruce_planks')
    for x,z in ((-5,-4),(5,-4),(-5,3),(5,3)):w.box(x,1,z,x,2,z,'post');w.put(x,3,z,'lantern')

# ============================================================ 10. sporewild
@dimension('sporewild','Glowshroom Vale','Giant luminous fungi over dark pools, lit by spores and a low moon.',
 'air moss_block mycelium podzol dirt rock water mushroom_stem cap_teal cap_violet cap_rose cap_amber gill_teal gill_violet gill_rose gill_amber red_mushroom brown_mushroom glow_vine firefly_bush bush seagrass shroomlight path dark_oak_log leaves',
 dict(zenith=[.006,.016,.040],horizon=[.024,.075,.110],nadir=[.01,.03,.04],fog=[.018,.062,.085],density=.0068,base=0,falloff=12,ambient=[.085,.120,.150],skylight=[.11,.17,.23],sunDir=[-.42,.5,-.55],sunColor=[.42,.66,1.0],sunSize=.05,sunGlow=.1,glow=.015,gi=1.1,stars=.9,nebula=.22,nebA=[.05,.35,.40],nebB=[.35,.10,.5],moon=1.25,moonDir=[-.38,.27,-.88],moonSize=.075,sea=.6,seaTint=[.015,.11,.12],seaClarity=.35,reach=6,exposure=1.52,bloom=.20,knee=.8,keyDir=[.4,.5,.8],keyColor=[.72,.72,.70],rimDir=[-.5,.35,-.7],rimColor=[.8,1.9,1.9],lift=[.0,.007,.015],saturation=1.12,contrast=.16),
 [5.2,2.0,12.5,-1.4,5.8,-11,60],['fireflies','glow_spores'],spec=dict(bush=dict(tint=(.06,.42,.36)),leaves=dict(tint=(.05,.36,.34)),moss_block=dict(tint=(.45,.95,.85))))
def sporewild(w):
    X,Z,r=w.X,w.Z,w.r;n=w.fbm(.04,4,1);m=w.fbm(.11,3,2);h=np.floor((n*12-4.6+m*2)*smooth(7,17,r)*np.where(Z>-3,smooth(9,17,np.abs(X)),1)+smooth(60,100,r)*14);w.ground(h,'moss_block','dirt','rock');v=w.noise(.12,3);t=w.top();w.paint(t&(v>.62)[:,:,None],'mycelium');w.paint(t&(v<.27)[:,:,None],'podzol');w.flood(-1,'water')
    kinds=('teal','violet','rose','teal','amber','violet')
    def shroom(x,y,z,H,R,k,lean=(0,0),bell=False):
        top=(x+.5+lean[0],y+H,z+.5+lean[1]);w.line((x+.5,y-1,z+.5),top,max(.7,R*.24),max(.55,R*.16),'mushroom_stem');ry=R*(.95 if bell else .58);c=(top[0],top[1]-.2,top[2])
        q=w._span(np.array(c)-R-1,np.array(c)+R+1)
        if q is None:return
        a,b,cc,g=q;d=np.hypot(a-c[0],cc-c[2]);dome=(d/R)**2+((b-c[1])/ry)**2;out=(dome<=1)&(b>=c[1]-.6);inner=(d/(R-1.1))**2+((b-c[1])/(ry-1.1))**2<=1
        g[out&~inner&(g==0)]=w.id('cap_'+k);g[out&(b<c[1]+.5)&(d<R-.9)&(d>R*.2)]=w.id('gill_'+k)
        if bell:g[(np.abs(d-R+.4)<.75)&(b<c[1]-.5)&(b>c[1]-R*.45)&(g==0)]=w.id('cap_'+k)
        for j in range(int(R*3)):
            u=w.rng(int(x*77+z*5+j)).uniform(0,6.28);px,pz=c[0]+np.cos(u)*(R-1.2),c[2]+np.sin(u)*(R-1.2);w.box(px,c[1]-2-(j%4),pz,px,c[1]-1,pz,'glow_vine','air') if j%2 else None
    for i,(x,z,H,R,lx,lz) in enumerate(((-13,-14,15,7.5,1.5,1),(14,-19,20,9,-2,1),(-4,-31,25,10.5,1,1),(-25,-24,21,8.5,2,0),(26,-33,27,10,-2,2),(9,-9,7,3.6,.5,0),(-9,-7,5,2.8,-.4,0),(20,-5,11,5.2,-1,0),(-22,-3,12,5.6,1,0),(5,-47,31,11,0,0),(-39,-42,29,11,2,1),(43,-18,22,8.5,-2,0),(-44,-10,19,7.6,1,0),(44,-52,33,12,-1,0),(-20,-60,34,12,0,2),(24,-68,36,13,0,0))):
        y=int(max(h[x+S,z+S],-2));shroom(x,y,z,H,R,kinds[i%6],(lx,lz),i%4==3)
    for i,(x,y,z) in enumerate(w.spots('moss_block mycelium podzol',120,5,5,8,104,lane=8)):k=w.rng(i+9);shroom(x,y,z,k.uniform(2.5,9),k.uniform(1.6,4.2),kinds[int(k.integers(6))],k.uniform(-.8,.8,2),k.random()<.3)
    w.plants('moss_block mycelium podzol',dict(bush=.15,red_mushroom=.02,brown_mushroom=.02,firefly_bush=.035),4,near=4.6);w.clear(-5,1,-4,5,12,22)
    ring=np.abs(r-4.4)<.6;w.g[ring,-LOW]=w.id('path');q=w.rng(3)
    for a in np.arange(0,6.28,.7):x,z=round(5.7*np.cos(a)),round(5.7*np.sin(a));(w.put(x,1,z,'red_mushroom' if int(a*10)%2 else 'brown_mushroom') if z<3 else None)

# ============================================================ 11. red expanse
@dimension('expanse','Red Expanse','Banded mesas and a stone arch under a ringed giant, with dust devils walking the dunes.',
 'air red_sand red_sandstone terracotta orange_terracotta yellow_terracotta white_terracotta red_terracotta brown_terracotta light_gray_terracotta dead_bush crystal_azure polished_deepslate netherite neon_cyan white_concrete gray_concrete window_cyan',
 dict(zenith=[.17,.13,.20],horizon=[.95,.48,.27],nadir=[.55,.25,.13],fog=[.66,.33,.21],density=.0019,base=0,falloff=17,fogSun=.06,ambient=[.13,.095,.085],skylight=[.30,.22,.20],sunDir=[-.66,.40,.22],sunColor=[4.5,2.8,1.65],sunSize=.025,sunGlow=.8,glow=.003,shafts=.0012,stars=.5,nebula=0,planet=1.25,planetDir=[.07,.44,-.90],planetSize=.22,planetA=[.86,.42,.24],planetB=[.98,.80,.56],bounce=.13,reach=4.5,exposure=1.12,bloom=.11,knee=1.2,keyDir=[.5,.35,.8],keyColor=[.50,.32,.24],rimDir=[-.6,.3,-.6],rimColor=[1.2,.65,.35],lift=[.012,.003,.010],saturation=1.10,contrast=.28),
 [-5.6,2.4,14.0,2.6,6.6,-12,58],['dust','dust_devils'])
def expanse(w):
    X,Z,r=w.X,w.Z,w.r;n=w.fbm(.022,4,1);m=w.fbm(.08,4,2);du=np.abs(np.sin(X*.10+Z*.055+4*n));h=(n*7-3+du*2.6)*smooth(6,20,r)
    q=n*.62+w.noise(.034,8)*.55;mesa=smooth(.60,.68,q-.05*(m-.5))*(14+q*24)+smooth(.67,.74,q)*8;mesa*=smooth(23,33,np.hypot(X*.95,Z+4)+6*(m-.5))
    for cx,cz,a,t in ((-33,-34,9,29),(33,-42,12,36),(-14,-64,8,24),(56,-20,9,27),(-58,-12,11,32),(20,-88,14,38),(-52,-76,16,42),(-22,-20,3.4,16),(23,-20,2.8,13)):mesa=np.maximum(mesa,t*np.clip((1.12-(np.hypot(X-cx,Z-cz)/a+.45*(m-.5)))*4.5,0,1))
    top=np.where(mesa>3,np.maximum(h,mesa+m*3),h);w.ground(np.minimum(top,54),'red_sand','red_sandstone','red_sandstone')
    bands=['terracotta','orange_terracotta','red_terracotta','orange_terracotta','yellow_terracotta','terracotta','brown_terracotta','orange_terracotta','white_terracotta','terracotta','light_gray_terracotta','red_terracotta'];k=w.rng(6).integers(0,12,80);wob=np.floor(w.fbm(.05,2,9)*4).astype(int)
    ids=np.array([w.id(b) for b in bands]);layer=ids[k[(np.arange(HIGH-LOW)[None,None,:]//1+wob[:,:,None])//2%80]];cliff=(mesa>3)[:,:,None]&(w.g>0)&(w.Y>1);w.g[cliff]=layer[cliff]
    # natural arch
    for a in np.linspace(0,np.pi,64):
        x=-3+16*np.cos(a);y=-2+21*np.sin(a);R=3.1+1.5*abs(np.cos(a))+.5*np.sin(a*9);w.blob((x,y,-34+2*np.sin(a*3)),(R,R*.9,R*1.15),'terracotta',.25,False)
    v=w.solid('terracotta')&(np.abs(Z+34)<9)[:,:,None]&(np.abs(X+3)<24)[:,:,None];w.g[v]=layer[v]
    # downed lander
    x,z=13,-13;y=int(np.floor(h[x+S,z+S]));w.blob((x,y+3,z),(4.6,3.4,4.6),'white_concrete',.05,False);w.blob((x,y+3,z),(3.4,2.4,3.4),'gray_concrete',.05,False);w.box(x-5,y+2,z-5,x+5,y+2,z+5,'netherite','white_concrete');w.box(x-2,y+3,z+4,x+1,y+4,z+4,'window_cyan');w.line((x,y+6,z),(x+1,y+12,z),.5,.4,'netherite');w.put(x+1,y+12,z,'neon_cyan')
    for a in (.7,2.3,3.9,5.5):w.line((x+3*np.cos(a),y+2,z+3*np.sin(a)),(x+6.5*np.cos(a),y-1,z+6.5*np.sin(a)),.5,.5,'netherite')
    for i,(x,y,z) in enumerate(w.spots('red_sand',13,4,12,12,60,lane=9)):w.line((x,y-1,z),(x+w.rng(i).uniform(-2,2),y+w.rng(i).uniform(2,5),z+1),.9,.2,'crystal_azure')
    w.plants('red_sand',dict(dead_bush=.012),2,near=6);w.clear(-6,1,-5,6,12,24)

# ============================================================ 12. abyss
@dimension('abyss','The Abyss','Sunken prismarine halls, coral gardens and swaying kelp in shafts of green light.',
 'air sand gravel rock mossy_cobblestone prismarine prismarine_bricks dark_prismarine sea_lantern gold_block tube_coral_block brain_coral_block bubble_coral_block fire_coral_block horn_coral_block tube_coral brain_coral bubble_coral fire_coral horn_coral kelp kelp_top seagrass moss_block',
 dict(zenith=[.07,.42,.52],horizon=[.012,.115,.165],nadir=[.003,.03,.05],fog=[.005,.066,.112],density=.0185,base=-20,falloff=400,ambient=[.030,.090,.115],skylight=[.05,.17,.20],sunDir=[.26,.90,-.16],sunColor=[.42,1.02,1.02],sunSize=.05,glow=.008,shafts=.0110,submerged=1,caustics=.85,seaTint=[.10,.75,.80],bounce=.12,reach=5.5,exposure=1.16,bloom=.17,knee=.85,shimmer=.5,keyDir=[-.4,.5,.8],keyColor=[.32,.46,.46],rimDir=[.4,.5,-.7],rimColor=[.5,1.6,1.6],lift=[.0,.008,.016],saturation=1.10,contrast=.16),
 [5.2,2.2,12.5,-1.6,6.0,-12,60],['bubbles','marine_snow','fish_school'],spec=dict(sand=dict(tint=(.80,.92,.86))))
def abyss(w):
    X,Z,r=w.X,w.Z,w.r;n=w.fbm(.04,4,1);m=w.fbm(.12,3,2);h=(n*9-3.6+m*1.5)*smooth(7,18,r)+smooth(38,74,np.abs(X)+8*(m-.5))*30+smooth(74,102,-Z)*30;w.ground(np.minimum(h,50),'sand','sand','rock',2)
    w.g[(h>6)[:,:,None]&w.solid('sand')]=w.id('rock');v=w.noise3(.12,4);w.paint(w.solid('rock')&(v>.66),'mossy_cobblestone');w.paint(w.top()&(w.noise(.16,5)>.70)[:,:,None]&w.solid('sand'),'gravel')
    # temple
    z=-46;w.box(-20,-4,z-14,19,2,z+13,'prismarine');w.box(-18,3,z-12,17,4,z+11,'prismarine_bricks')
    for x in range(-17,18,6):
        for zz in (z+9,z-10):
            t=22 if (x*zz)%5 else 13;w.box(x-1,5,zz-1,x,t,zz,'prismarine_bricks');w.box(x-2,5,zz-2,x+1,5,zz+1,'dark_prismarine');w.put(x-1,9,zz,'sea_lantern');w.put(x,15,zz,'sea_lantern')
            if t>20:w.box(x-2,t,zz-2,x+1,t,zz+1,'dark_prismarine')
    w.box(-19,23,z-13,-2,25,z+12,'dark_prismarine');w.box(8,23,z-13,18,25,z+12,'dark_prismarine');w.clear(-16,23,z-6,-6,25,z+6)
    for j in range(8):w.box(-19+2*j,26+j,z-13,-3-j,26+j,z+12,'prismarine');w.box(9+j,26+j,z-13,18-2*min(j,4),26+j,z+12,'prismarine') if j<4 else None
    w.box(-9,5,z-4,8,16,z-3,'dark_prismarine')
    for x in range(-7,8,3):w.box(x,7,z-2,x,14,z-2,'sea_lantern')
    w.blob((-.5,13,z),(4,4,1.6),'gold_block',.05,False);w.blob((-.5,13,z+1),(1.8,1.8,1.4),'sea_lantern',.05,False)
    for x,zz,t,l in ((-12,-15,11,2),(11,-17,14,-3),(-18,-24,17,1),(17,-27,9,0)):w.line((x,-1,zz),(x+l,t,zz),1.5,1.4,'prismarine_bricks');w.put(x+l*.4,t*.5,zz+1,'sea_lantern');w.box(x-2,0,zz-2,x+2,0,zz+2,'dark_prismarine')
    # coral gardens
    kinds='tube brain bubble fire horn'.split();q=w.rng(7)
    for i,(x,y,zz) in enumerate(w.spots('sand gravel',105,3,6,8,80,lane=9)):
        k=kinds[int(q.integers(5))]+'_coral_block'
        if i%3==0:w.blob((x,y+1.5,zz),(q.uniform(1.6,3.6),q.uniform(1.3,2.8),q.uniform(1.6,3.6)),k,.5)
        elif i%3==1:
            for a in range(int(q.integers(3,7))):u=q.uniform(-2.6,2.6,2);w.line((x+u[0]*.4,y,zz+u[1]*.4),(x+u[0],y+q.uniform(3,8),zz+u[1]),.85,.5,k)
        else:
            t=int(q.integers(3,8));w.box(x,y+1,zz,x,y+t,zz,k);w.blob((x+.5,y+t+.5,zz+.5),(q.uniform(2,3.6),.7,q.uniform(2,3.6)),k,.3)
    blocks=' '.join(k+'_coral_block' for k in kinds);w.plants(blocks,{k+'_coral':.09 for k in kinds},4,near=6);w.plants('sand gravel moss_block',dict(seagrass=.12,tube_coral=.006,fire_coral=.006,horn_coral=.006),5,near=5)
    for i,(x,y,zz) in enumerate(w.spots('sand gravel rock mossy_cobblestone',240,6,3,11,74,lane=9)):
        t=int(q.integers(6,24));w.box(x,y+1,zz,x,min(y+t,50),zz,'kelp','air');w.put(x,min(y+t+1,51),zz,'kelp_top',True)
    w.clear(-6,1,-5,6,16,24);w.disc(0,0,4.8,0,'prismarine_bricks');w.g[np.abs(r-3.6)<.5,-LOW]=w.id('dark_prismarine');w.disc(0,0,.9,0,'sea_lantern')
import dimensions_plus  # 2.0 dimensions

@dimension('aftershock','Aftershock Station','Rain over a sunken platform and an amber station yard.',
 'air brick stone_bricks dirt grass leaves azalea_leaves smooth_stone white_concrete black_concrete iron_block red_concrete quartz_block gray_concrete gold_block glass window_warm cut_copper',
 dict(zenith=[.042,.073,.125],horizon=[.32,.42,.57],fog=[.19,.27,.36],density=.013,
      ambient=[.12,.16,.22],skylight=[.28,.42,.58],sunColor=[1.1,1.4,1.9],sunDir=[-.24,.68,-.61],
      keyColor=[.62,.51,.44],rimColor=[1.6,.88,.45],exposure=1.23,bloom=.19,clouds=.86),
 [2,2.6,6,0,2,0,47],['storm_rain'])
def aftershock(w):
    from courtyard import layout
    palette=dict(soil='dirt',sod='grass',leaf1='leaves',leaf2='azalea_leaves',sandstone='smooth_stone',
                 concrete='white_concrete',tar='black_concrete',iron='iron_block',rust='red_concrete',
                 tile='quartz_block',trim='gray_concrete',yellow='gold_block',glass1='glass',
                 warm='window_warm',ochre='cut_copper')
    for op in layout():
        x,y,z=op['at']
        a,b,c=op['to']
        w.box(x,y+1,z,a,b+1,c,palette[op['block']])
