"""Danger Animation 2.0 | ten more dimensions on the same 224 x 224 x 72 grid.

Same contract as dimensions.py: a clear stage around the origin with its floor at
y = 0, so an actor at y = 1 can be dropped into any of them.
"""
import numpy as np
from blocks import block,many,srgb,LEAF
from dimensions import dimension,smooth,S,LOW,HIGH
pi=np.pi

# ------------------------------------------------------------------ materials
for k,t in (('red',(.95,.10,.03)),('orange',(1.05,.31,.03)),('yellow',(1.10,.64,.08))):block('maple_'+k,'oak_leaves',kind='cut',light=False,tint=t)
block('leaf_litter','oak_leaves',kind='boxes',light=False,boxes=[(0,0,0,16,.6,16)],tint=(.95,.27,.04));block('barn','mangrove_planks');block('hay',('hay_block_top','hay_block_side','hay_block_top'))
block('regolith','light_gray_concrete_powder',tint=(.62,.62,.64));block('regolith_dark','gray_concrete_powder',tint=(1.25,1.25,1.3));block('foil','gold_block',reflect=.42,rough=.12);block('panel_white','white_concrete',reflect=.05);block('iron_block',reflect=.20,rough=.03)
block('solar','blue_concrete',reflect=.45,rough=.004,tint=(.35,.5,1.0));block('earthglass','glass',kind='cut',light=False,reflect=.10)
block('sandstone',('sandstone_top','sandstone','sandstone_bottom'));block('smooth_sandstone','sandstone_top');block('cut_sandstone',('sandstone_top','cut_sandstone','sandstone_top'));block('chiseled_sandstone',('sandstone_top','chiseled_sandstone','sandstone_top'))
many('red_wool yellow_wool blue_wool orange_wool green_wool purple_wool light_blue_wool coarse_dirt polished_andesite cobblestone cracked_stone_bricks chiseled_stone_bricks oxidized_copper cut_copper')
block('void_tile','black_concrete',reflect=.34,rough=.004);block('void_tile_b','gray_concrete',reflect=.30,rough=.004,tint=(.45,.45,.58));block('missing_a','magenta_concrete',emit=.9,glow=(.20,.01,.18),tint=(1.25,.2,1.2));block('missing_b','black_concrete',reflect=.1);block('matrix_green','lime_concrete',emit=2.2,tint=(.18,1,.22),glow=(.03,.42,.07))
block('grid_cyan','white_concrete',emit=.85,tint=(.03,.85,1),glow=(.01,.10,.12))
block('jungle_log',('jungle_log_top','jungle_log','jungle_log_top'));block('jungle_leaves',kind='cut',light=False,tint=srgb(.34,.66,.20));block('palm_leaves','jungle_leaves',kind='cut',light=False,tint=srgb(.50,.72,.24));block('fern',kind='cross',tint=srgb(.42,.74,.26));block('blue_orchid',kind='cross')
block('gold_idol','gold_block',emit=.35,reflect=.40,glow=(.22,.13,.03))
block('pumpkin',('pumpkin_top','pumpkin_side','pumpkin_top'));block('jack_o_lantern',('pumpkin_top','jack_o_lantern','pumpkin_top'),emit=5,lo=.35,hi=.7,glow=(.9,.42,.08));block('blood_glass','red_stained_glass',emit=3.0,tint=(1.6,.25,.15),glow=(.50,.05,.03));block('bone_block',('bone_block_top','bone_block_side','bone_block_top'));block('cobweb',kind='cross')
block('copper_block',reflect=.24,rough=.06);block('copper_bulb','copper_bulb_lit',emit=5,glow=(1.0,.55,.2));block('furnace_on',('blast_furnace_top','blast_furnace_front_on','blast_furnace_top'),emit=5,lo=.3,hi=.6,glow=(.7,.3,.08));block('copper_grate',kind='cut',light=False);block('hazard','yellow_concrete',reflect=.05)
block('frosting','pink_concrete_powder',tint=(1.1,.95,1.0));block('icing','white_concrete_powder',tint=(1.05,1.02,1.05));block('choco','brown_concrete',reflect=.08,rough=.02,tint=(1.2,.95,.85));block('choco_river','brown_concrete',reflect=.32,rough=.004,tint=(1.0,.8,.7));block('cane_red','red_concrete',reflect=.14);block('cane_white','white_concrete',reflect=.14);block('wafer','honeycomb_block',tint=(1,.86,.66))
for k in 'lime light_blue yellow magenta orange'.split():block('gum_'+k,k+'_concrete',reflect=.12)
block('jelly_pink','pink_stained_glass',emit=.55,tint=(1.4,.5,.9),glow=(.20,.04,.10),reflect=.15)

# ------------------------------------------------------------------ shared helpers
def topy(w,x,z):
    c=np.flatnonzero(w.g[int(np.floor(x))+S,int(np.floor(z))+S]);return int(c[-1])+LOW if len(c) else LOW
def level(w,h,*pads):
    for x,z,R,y in pads:k=smooth(R,R+7,np.hypot(w.X-x,w.Z-z));h=h*k+y*(1-k)
    return h
def flows(w,x,z,angles,start,steps,stop,q,wide,liquid='lava'):
    """Winding surface streams that start on a ring and run downhill in the given directions."""
    for n,a0 in enumerate(angles):
        a=a0;px,pz=x+np.cos(a)*start,z+np.sin(a)*start;R=wide if n<3 else 1
        for _ in range(steps):
            a+=(a0-a)*.06+q.normal()*.13;px+=np.cos(a)*.7;pz+=np.sin(a)*.7;i,j=int(np.floor(px))+S,int(np.floor(pz))+S
            if not(3<i<2*S-4 and 3<j<2*S-4) or np.hypot(px,pz)<stop:break
            for u in range(-R,R+1):
                for v in range(-R,R+1):
                    if u*u+v*v<=R*R+.4:
                        c=np.flatnonzero(w.g[i+u,j+v])
                        if len(c):w.g[i+u,j+v,c[-1]]=w.id(liquid)
def wire(w,x,y,z,s,n):
    for a in (0,s):
        for b in (0,s):w.box(x,y+a,z+b,x+s,y+a,z+b,n);w.box(x+a,y,z+b,x+a,y+s,z+b,n);w.box(x+a,y+b,z,x+a,y+b,z+s,n)
def lamp(w,x,y,z,n='lantern',h=2):
    for j in range(h):w.put(x,y+1+j,z,'post')
    w.put(x,y+1+h,z,n)

# ============================================================ 13. volcano
@dimension('volcano','Caldera','A cone in full eruption over a lake of fire, with basalt columns around the stage.',
 'air basalt polished_basalt blackstone smooth_basalt tuff magma lava obsidian crying_obsidian fire campfire lantern post chain dead_bush gilded_blackstone',
 dict(zenith=[.035,.010,.014],horizon=[.50,.12,.035],nadir=[.25,.05,.01],fog=[.24,.068,.028],density=.0058,base=0,falloff=34,ambient=[.13,.08,.08],skylight=[.17,.08,.07],sunDir=[-.42,.42,.62],sunColor=[1.7,.75,.42],sunSize=.05,sunGlow=.3,glow=.0075,gi=1.7,reach=7,clouds=.52,cloudY=64,cloudColor=[.30,.09,.055],exposure=1.16,bloom=.20,knee=.9,shimmer=.8,keyDir=[.35,.5,.8],keyColor=[.9,.5,.38],rimDir=[-.5,.35,-.7],rimColor=[1.9,.55,.2],lift=[.010,.0,.008],saturation=1.06,contrast=.22),
 [5.2,2.3,12.5,-1.0,6.2,-12,60],['cinders','ash','lava_pops'])
def volcano(w):
    X,Z,r=w.X,w.Z,w.r;n=w.fbm(.035,4,1);m=w.fbm(.11,3,2);d=np.hypot(X-3,Z+70);a=np.arctan2(Z+70,X-3)
    h=-12+n*16+m*3+smooth(74,110,r)*26*n
    cone=np.clip(1-d/60,0,1)**1.35*70-6+m*5*smooth(8,24,d)-2.6*np.abs(np.sin(a*6+n*5))*smooth(9,20,d);h=np.maximum(h,np.minimum(cone,51));crater=d<9.5+2*m;h=np.where(crater,np.minimum(h,36),h)
    st=1-smooth(7.5,11.5,r+2.6*(m-.5));h=h*(1-st)
    w.ground(h,'basalt','smooth_basalt','blackstone',4);rock=w.solid('basalt','smooth_basalt');v=w.noise3(.14,9);w.paint(rock&(v>.74),'blackstone');w.paint(rock&(v<.2),'tuff')
    w.g[crater[:,:,None]&(w.Y>30)&(w.Y<=46)]=w.id('lava');flows(w,3,-70,(1.45,.72,2.35,1.05,1.95,2.9,.15,-.8,-2.2),9,170,12.5,w.rng(4),2)
    w.flood(-5,'lava');t=w.top();rock=w.solid('basalt','smooth_basalt','blackstone','tuff');w.paint(t&rock&(w.Y<=-3)&(w.Y>-7)&(w.noise(.35,8)>.45)[:,:,None],'magma')
    c=np.abs(w.noise(.33,18)-.5)<.03;w.g[(r<9.5)&(r>3.6)&c,-LOW]=w.id('magma');ring=np.abs(r-6.2)<.55;w.g[ring,-LOW]=w.id('polished_basalt')
    for i,(x,y,z) in enumerate(w.spots('basalt',54,3,7,14,92,where=d>34,lane=9)):
        k=w.rng(i+40);H=int(k.integers(3,13))
        for u,v,e in ((0,0,0),(2,1,-2),(-1,2,-3),(1,-2,-4),(-2,-1,-1)):w.box(x+u,y-3,z+v,x+u+1,y+max(1,H+e),z+v+1,'polished_basalt' if (u+v)%2 else 'basalt')
    for i,(x,y,z) in enumerate(w.spots('basalt blackstone',16,9,14,15,60,where=d>34,lane=8)):k=w.rng(i+90);w.line((x,y-1,z),(x+k.uniform(-3,3),y+k.uniform(7,14),z+k.uniform(-3,3)),2.0,.4,'obsidian' if i%3 else 'crying_obsidian')
    for x,z in ((-7,-6),(6,-7),(-8,3)):w.box(x,1,z,x,2,z,'polished_basalt');w.put(x,3,z,'campfire');w.put(x,4,z,'fire')
    w.clear(-5,1,-5,5,14,18)

# ============================================================ 14. lunar
@dimension('lunar','Tranquility Base','Hard sunlight on grey craters, garden domes and a blue planet hanging over the horizon.',
 'air regolith regolith_dark rock foil iron_block panel_white white_concrete black_concrete solar earthglass glass_dark sea_lantern grass dirt log leaves daisy poppy red_wool chain post window_cyan window_warm neon_red neon_cyan quartz_block red_concrete',
 dict(zenith=[.0015,.0018,.004],horizon=[.003,.0035,.007],nadir=[.01,.01,.012],fog=[.01,.012,.02],density=.0002,base=0,falloff=20,ambient=[.030,.032,.042],skylight=[.040,.045,.065],sunDir=[.62,.42,.38],sunColor=[4.7,4.5,4.2],sunSize=.012,sunGlow=.25,stars=1.5,nebula=.16,nebA=[.06,.10,.30],nebB=[.30,.14,.34],planet=1.8,planetDir=[-.20,.30,-.90],planetSize=.15,planetA=[.03,.14,.52],planetB=[.62,.74,.86],ring=0,bounce=.16,reach=5,glow=.002,exposure=1.0,bloom=.13,knee=1.1,keyDir=[.4,.5,.8],keyColor=[.35,.38,.45],rimDir=[-.5,.4,-.7],rimColor=[.5,.75,1.5],saturation=1.04,contrast=.24),
 [5.4,2.2,13.0,-1.4,4.4,-10,58],['moon_dust'])
def lunar(w):
    X,Z,r,Y=w.X,w.Z,w.r,w.Y;n=w.fbm(.03,4,1);m=w.fbm(.12,3,2);h=(n*13-5)*smooth(10,44,r)+m*1.6*smooth(8,20,r)+smooth(62,108,r)**1.3*38*w.fbm(.05,3,3);q=w.rng(2)
    for i in range(52):
        a=q.uniform(0,2*pi);D=q.uniform(20,104);R=q.uniform(3,13)*(.55+D/120);d=np.hypot(X-np.cos(a)*D,Z-np.sin(a)*D)/R;h=h+np.where(d<1,-(1-d*d)*R*.42,0)+np.exp(-((d-1.05)/.22)**2)*R*.16
    h=h*smooth(8.5,14,r);h=level(w,h,(-13,-17,8,0),(21,-31,14,0),(40,-17,10,0),(-40,-50,9,1),(30,3,9,0),(16,-9,6,0));w.ground(h,'regolith','regolith','regolith_dark',3)
    w.paint(w.top()&(w.noise(.16,5)*.6+w.noise(.5,6)*.4>.58)[:,:,None]&w.solid('regolith'),'regolith_dark')
    # lander
    x,y,z=-13,1,-17
    for j,R in enumerate((4.2,4.7,4.2)):w.disc(x,z,R,y+3+j,'foil')
    for u,v in ((-1,-1),(1,-1),(-1,1),(1,1)):w.line((x+u*3+.5,y+5,z+v*3+.5),(x+u*6.4+.5,y+.6,z+v*6.4+.5),.62,.5,'iron_block');w.box(x+u*6-1,y,z+v*6-1,x+u*6+1,y,z+v*6+1,'iron_block')
    w.blob((x+.5,y+8.6,z+.5),(3.5,3.1,3.3),'panel_white',.1);w.box(x-1,y+8,z+3,x+1,y+9,z+3,'glass_dark');w.box(x,y+1,z+5,x,y+6,z+5,'chain');w.box(x,y+12,z,x,y+15,z,'chain');w.put(x,y+16,z,'neon_red');w.box(x-3,y+7,z-1,x-3,y+8,z+1,'red_concrete')
    # domes and corridor
    for cx,cz,R in ((21,-31,12),(40,-17,8)):
        dx,dz=X-cx,Z-cz;d=np.sqrt((dx*dx+dz*dz)[:,:,None]+(Y-0.)**2);shell=(np.abs(d-R)<.62)&(Y>=0);rib=np.abs((np.arctan2(dz,dx)*8/pi+.5)%1-.5)<.10
        w.paint((d<R)&(Y>0),'air');w.paint((d<R)&(Y==0),'grass');w.paint(shell,'earthglass');w.paint(shell&rib[:,:,None],'panel_white');w.paint(shell&(Y<=1),'panel_white')
        w.tree(cx+3,0,cz-3,5 if R>9 else 3,'log','leaves',2.8 if R>9 else 1.9,3);w.tree(cx-4,0,cz+1,4 if R>9 else 2,'log','leaves',2.2 if R>9 else 1.5,4)
        for u,v in ((-2,-5),(4,4),(-5,4)):w.box(cx+u,1,cz+v,cx+u,2,cz+v,'post');w.put(cx+u,3,cz+v,'sea_lantern')
    w.box(30,1,-27,36,4,-22,'panel_white');w.clear(30,1,-26,36,3,-23);w.box(31,2,-22,35,2,-22,'window_cyan');w.plants('grass',dict(daisy=.10,poppy=.06,),3,near=16)
    # dish
    cx,cz=-40,-50;d=np.hypot(X-cx,Z-cz);hh=15+np.floor((d/12)**2*6);w.paint((d<12)[:,:,None]&(Y==hh[:,:,None]),'panel_white');w.line((cx,0,cz),(cx,15,cz),2.4,1.2,'iron_block');w.box(cx,16,cz,cx,27,cz,'chain');w.box(cx-1,28,cz-1,cx+1,28,cz+1,'iron_block');w.put(cx,29,cz,'neon_red')
    # solar field
    for k in range(3):
        for j in range(5):w.box(24+k*7,2+j,1+j,29+k*7,2+j,1+j,'solar')
        w.box(26+k*7,1,4,27+k*7,4,4,'iron_block')
    # flag and rover
    w.box(7,1,-10,7,8,-10,'iron_block');w.box(8,6,-10,11,8,-10,'red_wool');w.put(9,7,-10,'white_concrete');w.put(10,7,-10,'white_concrete')
    rx,rz=14,-9;w.box(rx,2,rz-2,rx+4,2,rz+1,'panel_white');w.box(rx,3,rz-2,rx+1,4,rz+1,'foil');w.box(rx+4,3,rz-1,rx+4,3,rz,'window_warm')
    for u in (0,2,4):w.put(rx+u,1,rz-3,'black_concrete');w.put(rx+u,1,rz+2,'black_concrete')
    w.box(rx,5,rz-1,rx,7,rz-1,'chain');w.put(rx,8,rz-1,'neon_cyan');w.clear(-5,1,-4,5,14,18)

# ============================================================ 15. autumn
@dimension('autumn','Amber Pass','A maple valley at golden hour with a covered bridge, a red barn and a slow river.',
 'air grass dirt rock water sand gravel path log dark_oak_log birch maple_red maple_orange maple_yellow leaf_litter bush daisy poppy gold barn dark_oak_planks spruce_planks white_concrete stone_bricks mossy_stone_bricks cobblestone lantern post chain hay pumpkin jack_o_lantern window_warm spruce_log spruce_leaves iron_block dead_bush',
 dict(zenith=[.12,.26,.62],horizon=[1.0,.72,.44],nadir=[.4,.3,.2],fog=[.86,.60,.38],density=.0034,base=0,falloff=18,fogSun=.05,ambient=[.16,.14,.15],skylight=[.42,.42,.50],sunDir=[-.58,.36,-.40],sunColor=[4.4,2.7,1.35],sunSize=.03,sunGlow=.8,shafts=.0022,clouds=.42,cloudY=68,cloudColor=[1.25,1.0,.86],sea=1,seaTint=[.10,.20,.18],seaClarity=.25,bounce=.13,reach=4.5,exposure=1.05,bloom=.12,knee=1.1,keyDir=[.5,.4,.8],keyColor=[.55,.42,.32],rimDir=[-.6,.4,-.6],rimColor=[1.6,1.0,.5],saturation=1.1,contrast=.2),
 [5.2,2.5,13.5,-1.6,4.2,-9,58],['maple_leaves','pollen'],spec=dict(grass=dict(tint=((.60,.46,.10),(1,1,1),(1,1,1))),bush=dict(tint=(.72,.50,.13))))
def autumn(w):
    X,Z,r=w.X,w.Z,w.r;n=w.fbm(.028,4,1);m=w.fbm(.1,3,2);river=np.abs(X+19+7*np.sin(Z*.045)+3*np.sin(Z*.12+1));ax=np.abs(X-2.2*np.sin(Z*.07))
    h=((n*21-6)*smooth(9,40,r)+m*2*smooth(8,20,r))*(.15+.85*smooth(4,24,river))+smooth(56,108,r)*n*30;h=level(w,h,(25,-32,13,1));h=h*(1-(1-smooth(2.5,7,ax))*(Z<8)*(r<60)*.8);h=np.where(river<6,np.minimum(h,-4+river*.5),h)
    w.ground(h,'grass','dirt','rock',3);w.flood(-2,'water');w.paint(w.top()&w.solid('grass')&(river<7)[:,:,None]&(w.Y<=-1),'gravel')
    p=(ax<2.1)&(Z<9)&(Z>-70);w.paint(w.top()&w.solid('grass')&p[:,:,None],'path')
    where=(river>8)&(ax>5.5)&~((np.abs(X-25)<14)&(np.abs(Z+32)<14))&~((X<0)&(X>-25)&(np.abs(Z+18)<8))
    for i,(x,y,z) in enumerate(w.spots('grass',150,5,6,14,106,where=where,lane=11)):
        k=w.rng(i+70);c=k.integers(0,5)
        if y>19:w.spruce(x,y,z,int(k.integers(7,12)),'spruce_leaves');continue
        w.tree(x,y,z,int(k.integers(5,10)),'birch' if c==4 else 'dark_oak_log' if c%2 else 'log',('maple_red','maple_orange','maple_orange','maple_red','maple_yellow')[c],k.uniform(2.7,4.0),i)
    for i,(x,z,c,H) in enumerate(((-10,-8,'maple_red',8),(11,-7,'maple_orange',7),(-13,4,'maple_yellow',7),(13,4,'maple_red',8),(6,-27,'maple_orange',9),(-6,-33,'maple_red',8))):y=topy(w,x,z);w.tree(x,y,z,H,'dark_oak_log',c,4.1,i+400);w.blob((x+.5,y+H-1,z+.5),(4.6,2.2,4.6),c,.8)
    # covered bridge
    w.box(-22,1,-21,-2,1,-16,'dark_oak_planks');w.box(-24,0,-21,-22,0,-16,'stone_bricks')
    for x in (-17,-8):w.box(x,-6,-20,x+1,0,-17,'mossy_stone_bricks')
    for x in range(-22,-1,4):
        for z in (-21,-16):w.box(x,2,z,x,5,z,'dark_oak_log')
    for z in (-21,-16):w.box(-22,2,z,-2,2,z,'barn');w.box(-22,6,z,-2,6,z,'dark_oak_log')
    for j in range(4):w.box(-23,6+j,-22+j,-1,6+j,-22+j,'barn');w.box(-23,6+j,-15-j,-1,6+j,-15-j,'barn')
    for x in (-18,-12,-6):w.put(x,7,-18,'chain');w.put(x,6,-18,'lantern')
    # barn and silo
    y=1;w.box(17,y,-39,33,y+8,-26,'barn');w.clear(18,y,-38,32,y+8,-27)
    for x in (17,33):
        for z in (-39,-26):w.box(x,y,z,x,y+8,z,'white_concrete')
    for j in range(9):w.box(16+j,y+8+j,-40,16+j,y+8+j,-25,'dark_oak_planks');w.box(34-j,y+8+j,-40,34-j,y+8+j,-25,'dark_oak_planks');w.box(17+j,y+8+j,-26,33-j,y+8+j,-26,'barn');w.box(17+j,y+8+j,-39,33-j,y+8+j,-39,'barn')
    w.box(21,y,-26,29,y+6,-26,'white_concrete');w.box(22,y,-26,28,y+5,-26,'dark_oak_planks');w.box(24,y+10,-26,26,y+12,-26,'window_warm');w.box(20,y+1,-27,30,y+3,-27,'hay')
    for j in range(17):w.disc(39,-34,3.6,y+j,'iron_block' if j%4==3 else 'white_concrete')
    w.blob((39.5,y+17,-33.5),(3.6,2.4,3.6),'barn',.05)
    # yard
    for x,z in ((15,-19),(17,-17),(14,-21)):y=topy(w,x,z);w.box(x,y+1,z,x+1,y+2,z+1,'hay')
    for i,(x,y,z) in enumerate(w.spots('grass',26,8,2,7,34,where=(X>6)&(X<34)&(Z<0)&(Z>-24))):w.put(x,y+1,z,'jack_o_lantern' if i%5==0 else 'pumpkin')
    for z in range(-54,5,3):
        for sx in (-1,1):x=int(round(2.2*np.sin(z*.07)))+sx*4;y=topy(w,x,z);w.put(x,y+1,z,'post');(z%4==0) and (w.put(x,y+2,z,'post'),w.put(x,y+3,z,'lantern'))
    w.plants('grass',dict(bush=.17,leaf_litter=.17,daisy=.008,poppy=.010,dead_bush=.006),2,near=3.4);w.clear(-3,1,-3,5,14,18)

# ============================================================ 16. dunes
def _pyramid(w,x,z,a,base,cap=4):
    for j in range(a):w.box(x-a+j,base+j,z-a+j,x+a-j,base+j,z+a-j,'gold_block' if j>=a-cap else 'cut_sandstone' if j%6==5 else 'sandstone')
    w.box(x-4,base-3,z+a-5,x+4,base+9,z+a+1,'smooth_sandstone');w.clear(x-2,base,z+a-3,x+2,base+6,z+a+1);w.box(x-2,base,z+a-4,x+2,base+6,z+a-4,'window_warm');w.box(x-1,base+8,z+a+1,x+1,base+8,z+a+1,'gold_block')
def _palm(w,x,y,z,h,q):
    l=q.uniform(-2.5,2.5,2);b=np.array([x+.5,y,z+.5]);k=b+[l[0]*.4,h*.55,l[1]*.4];t=b+[l[0],h,l[1]];w.line(b,k,.75,.6,'jungle_log');w.line(k,t,.6,.5,'jungle_log')
    for j in range(8):a=j*pi/4+q.uniform(-.2,.2);L=q.uniform(3.6,5.4);e=t+[np.cos(a)*L*.6,1.2,np.sin(a)*L*.6];w.line(t,e,.75,.65,'palm_leaves');w.line(e,t+[np.cos(a)*L,-1.4,np.sin(a)*L],.65,.35,'palm_leaves')
@dimension('dunes','Sunken Sands','Pyramids and seated kings half buried in gold light, with an oasis beside the stage.',
 'air sand sandstone smooth_sandstone cut_sandstone chiseled_sandstone gold_block water grass dirt jungle_log palm_leaves bush daisy blue_orchid dead_bush bone_block blue_wool window_warm campfire fire lantern post red_wool terracotta',
 dict(zenith=[.14,.30,.66],horizon=[1.12,.72,.42],nadir=[.5,.35,.2],fog=[.95,.64,.40],density=.0036,base=0,falloff=16,fogSun=.06,ambient=[.20,.15,.14],skylight=[.44,.42,.50],sunDir=[-.50,.40,-.20],sunColor=[4.6,2.9,1.5],sunSize=.025,sunGlow=.9,shafts=.0010,clouds=.22,cloudY=70,cloudColor=[1.3,1.0,.8],sea=.6,seaTint=[.05,.32,.30],seaClarity=.2,bounce=.16,reach=4.5,exposure=.98,bloom=.11,knee=1.2,shimmer=.5,keyDir=[.5,.4,.8],keyColor=[.60,.45,.32],rimDir=[-.6,.4,-.6],rimColor=[1.7,1.1,.55],saturation=1.06,contrast=.2),
 [5.0,2.2,13.0,-.6,5.4,-12,58],['sand_drift','dust'])
def dunes(w):
    X,Z,r=w.X,w.Z,w.r;f=w.fbm(.02,3,1);g=w.fbm(.045,3,2);rg=(1-np.abs(2*f-1))**3;h=(rg*21-7+g*4)*smooth(9,38,r)*(.35+.65*smooth(8,26,np.abs(X)));oas=np.hypot(X-25,Z+9);h=level(w,h,(6,-76,40,0),(-20,-32,9,0),(20,-34,9,0));h=np.where(oas<14,h*smooth(9,14,oas),h);h=np.where(oas<9,np.minimum(h,-3+oas*.25),h)
    w.ground(h,'sand','sand','sandstone',5);w.g[(oas<9.5)[:,:,None]&(w.g==0)&(w.Y<=-1)&(w.Y>=-4)]=w.id('water');w.paint(w.top()&w.solid('sand')&((oas>8)&(oas<12.5+3*g))[:,:,None],'grass')
    _pyramid(w,6,-78,34,1,5);_pyramid(w,-50,-88,21,topy(w,-50,-67)-1,3);_pyramid(w,62,-66,17,topy(w,62,-49)-1,3)
    for x in (-10,9):
        for z in (-10,-20,-30):y=topy(w,x,z);w.box(x-1,y-2,z-1,x+1,y+1,z+1,'cut_sandstone');w.box(x,y+2,z,x,y+10,z,'chiseled_sandstone');w.put(x,y+11,z,'gold_block')
    for x in (-20,20):
        y,z,B=1,-32,'smooth_sandstone'
        for b in ((-4,0,-5,4,2,6),(-4,3,-5,4,8,-2),(-3,3,-1,-1,8,4),(1,3,-1,3,8,4),(-3,9,-5,3,15,-2),(-5,9,-4,-4,14,-2),(4,9,-4,5,14,-2),(-5,9,-1,-4,9,3),(4,9,-1,5,9,3),(-2,16,-4,2,20,-1)):w.box(x+b[0],y+b[1],z+b[2],x+b[3],y+b[4],z+b[5],B)
        for j in range(8):w.box(x-3,y+14+j,z-5,x+3,y+14+j,z-4,'gold_block' if j%2 else 'blue_wool')
        for u in (-3,3):
            for j in range(6):w.box(x+u,y+15+j,z-4,x+u,y+15+j,z-2,'gold_block' if j%2 else 'blue_wool')
        w.box(x-1,y+21,z-3,x+1,y+22,z-2,'gold_block');w.put(x-1,y+18,z-1,'window_warm');w.put(x+1,y+18,z-1,'window_warm');w.box(x,y+13,z-1,x,y+15,z-1,'blue_wool')
    for i in range(8):
        z=-7+i*3;s=1-abs(i-3.5)*.11
        for u in (-1,1):w.line((-25,-1,z),(-25+u*5.4*s,5.5*s,z),.75,.65,'bone_block');w.line((-25+u*5.4*s,5.5*s,z),(-25+u*1.4,10.5*s,z),.65,.45,'bone_block')
    w.line((-25,0,-10),(-25,.4,17),1.0,.7,'bone_block');w.box(-28,0,-16,-22,5,-11,'bone_block');w.clear(-27,2,-16,-26,3,-15);w.clear(-24,2,-16,-23,3,-15)
    for i,(x,y,z) in enumerate(w.spots('grass',15,3,4,8,60)):_palm(w,x,y+1,z,w.rng(i+5).uniform(7,11),w.rng(i+25))
    for i,(x,y,z) in enumerate(w.spots('sand',16,4,18,20,90,lane=12)):_palm(w,x,y+1,z,w.rng(i+55).uniform(6,9),w.rng(i+75))
    w.plants('grass',dict(bush=.35,daisy=.04,blue_orchid=.05),2);w.plants('sand',dict(dead_bush=.0035),3,near=8);c=(np.abs(r-5.6)<.5);w.g[c,-LOW]=w.id('chiseled_sandstone');w.g[(r<5)&(r>3.9),-LOW]=w.id('cut_sandstone')
    for x,z in ((-7,-5),(7,-5)):w.box(x,1,z,x,2,z,'cut_sandstone');w.put(x,3,z,'campfire');w.put(x,4,z,'fire')
    w.clear(-5,1,-4,5,14,18)

# ============================================================ 17. glitch
@dimension('glitch','Null Sector','A broken simulation: wireframe gates, missing textures, data towers and an island cut into slices.',
 'air void_tile void_tile_b grid_cyan missing_a missing_b matrix_green neon_pink neon_violet neon_cyan neon_white window_cyan grass dirt rock log leaves black_concrete white_concrete',
 dict(zenith=[.004,.004,.012],horizon=[.02,.05,.09],nadir=[.012,.022,.05],fog=[.02,.06,.10],density=.0042,base=0,falloff=34,ambient=[.040,.046,.070],skylight=[.055,.075,.125],sunDir=[.3,.7,.4],sunColor=[.40,.50,.85],glow=.009,gi=1.6,reach=6.5,stars=.6,exposure=1.14,bloom=.19,knee=.9,aberration=.0022,keyDir=[.35,.5,.8],keyColor=[.4,.7,.9],rimDir=[-.5,.35,-.7],rimColor=[1.7,.3,1.6],saturation=1.06,contrast=.22),
 [5.0,2.4,13.0,-.8,6.4,-12,60],['code_rain','glitch_bits'])
def glitch(w):
    X,Z,r=w.X,w.Z,w.r;q=w.rng(3);n=w.noise(.16,4);slab=(r<32+16*w.fbm(.05,3,1))&~((r>14)&(n>.72));grid=(X%8==0)|(Z%8==0);chk=(X//4+Z//4)%2==0
    for d in range(1,13):w.g[slab&(w.noise(.3,9)>.12+d*.06),-d-LOW]=w.id('void_tile')
    w.g[slab&chk,-LOW]=w.id('void_tile');w.g[slab&~chk,-LOW]=w.id('void_tile_b');w.g[slab&grid&(r>5),-LOW]=w.id('grid_cyan')
    for s,c in ((30,'neon_pink'),(22,'neon_violet'),(14,'neon_cyan')):wire(w,-s//2,18-s//2,-46-s//2,s,c)
    w.blob((0,18,-46),(3.4,3.4,3.4),'window_cyan',0)
    for i in range(300):
        a=q.uniform(0,2*pi);D=q.uniform(17,106);x,z=int(np.cos(a)*D),int(np.sin(a)*D);y=int(q.integers(-12,47));s=int((1,1,2,2,3,4,6)[q.integers(0,7)]);c=q.random()
        if (abs(x)<13 and z>-26 and y<26) or (abs(x)<18 and -64<z<-28):continue
        if c<.30:
            e=max(1,s)
            for u in range(-LOW and e+1):
                for v in range(e+1):
                    for t in range(e+1):w.put(x+u,min(y+v,HIGH-1),z+t,'missing_a' if (u//2+v//2+t//2)%2 else 'missing_b')
        elif c<.55:wire(w,x,min(y,HIGH-9),z,s+1,('neon_cyan','neon_pink','neon_violet','neon_white')[i%4])
        else:w.box(x,y,z,x+s,min(y+s,HIGH-1),z+s,('void_tile','void_tile_b','white_concrete','black_concrete')[i%4])
    for i,(x,z) in enumerate(((-21,-22),(20,-20),(-34,-40),(33,-42),(-46,-20),(47,-24),(-24,-62),(27,-64),(-58,-54),(58,-58),(-13,-78),(14,-80),(-31,8),(31,6))):
        H=int(q.integers(16,46));w.box(x-3,-13,z-3,x+3,H,z+3,'void_tile');k=w.rng(i+9)
        for y in range(-8,H):
            for u in range(-3,4):
                for p in ((x+u,y,z+3),(x+3,y,z+u),(x-3,y,z+u)):
                    if k.random()<.17:w.put(*p,'matrix_green')
    for j in range(-9,7):
        o=int(q.normal()*4) if q.random()<.45 else 0;R=max(1.5,11*np.sqrt(max(.02,(j+10)/16)));w.disc(-27+o,-37,R,11+j,'grass' if j==6 else 'dirt' if j>3 else 'rock')
    w.tree(-29,17,-38,5,'log','leaves',2.8,1);w.tree(-22,17,-35,4,'log','leaves',2.3,2);w.clear(-5,1,-4,5,14,18)

# ============================================================ 18. graveyard
@dimension('graveyard','Hollow Moon','A ruined church under a blood moon, crooked graves and lanterns in the ground fog.',
 'air podzol coarse_dirt dirt rock gravel cobbled_deepslate deepslate_bricks deepslate_tiles cracked_stone_bricks mossy_cobblestone smooth_stone polished_andesite bone_block dark_oak_log dark_oak_planks blood_glass soul_lantern lantern soul_fire soul_soil jack_o_lantern pumpkin post chain dead_bush cobweb brown_mushroom gold_block fire campfire',
 dict(zenith=[.012,.010,.030],horizon=[.16,.055,.075],nadir=[.05,.03,.05],fog=[.080,.052,.082],density=.010,base=0,falloff=7,fogSun=.02,ambient=[.085,.080,.125],skylight=[.135,.120,.195],sunDir=[-.30,.46,-.52],sunColor=[1.75,.72,.60],sunSize=.05,sunGlow=.12,glow=.010,stars=.5,planet=1.6,planetDir=[-.36,.36,-.80],planetSize=.115,planetA=[.95,.16,.07],planetB=[.55,.06,.04],ring=0,clouds=.40,cloudY=66,cloudColor=[.10,.055,.075],reach=5.5,gi=1.5,exposure=1.28,bloom=.17,knee=.9,keyDir=[.4,.5,.8],keyColor=[.42,.40,.60],rimDir=[-.4,.4,-.7],rimColor=[1.5,.35,.3],lift=[.006,.0,.012],saturation=1.05,contrast=.22),
 [5.2,2.3,13.0,-1.6,6.0,-12,60],['grave_mist','ghost_wisps','ash'])
def graveyard(w):
    X,Z,r=w.X,w.Z,w.r;n=w.fbm(.032,4,1);m=w.fbm(.11,3,2);ax=np.abs(X+.5);h=(n*13-5)*smooth(12,46,r)*smooth(3,14,ax)+m*1.4*smooth(9,16,r)+smooth(70,110,r)*n*24;h=level(w,h,(0,-52,19,0))
    w.ground(h,'podzol','dirt','rock',3);w.paint(w.top()&(w.noise(.2,5)>.6)[:,:,None]&w.solid('podzol'),'coarse_dirt');p=(ax<2.4)&(Z<9)&(Z>-34);k=w.noise(.9,6);t=w.top();w.paint(t&(p&(k>.4))[:,:,None],'cobbled_deepslate');w.paint(t&(p&(k<=.4))[:,:,None],'gravel')
    B='deepslate_bricks';w.box(-8,-2,-68,7,14,-42,B);w.clear(-7,1,-67,6,14,-43)
    for z in range(-65,-45,5):
        for x in (-8,7):w.box(x,4,z,x,11,z+1,'blood_glass');w.box(x+(1 if x>0 else -1),1,z+3,x+(1 if x>0 else -1),12,z+3,'cobbled_deepslate')
    for j in range(9):w.box(-9+j,14+j,-69,-9+j,14+j,-42,'deepslate_tiles');w.box(8-j,14+j,-69,8-j,14+j,-42,'deepslate_tiles')
    w.g[w.solid('deepslate_tiles')&(w.noise3(.2,8)>.62)]=0
    w.box(-5,-2,-42,4,30,-34,B);w.clear(-4,1,-41,3,29,-35);w.clear(-2,1,-34,1,5,-34);w.clear(-1,6,-34,0,6,-34);w.box(-3,1,-34,-3,6,-34,'bone_block');w.box(2,1,-34,2,6,-34,'bone_block');w.box(-2,7,-34,1,7,-34,'bone_block')
    for u in range(-3,4):
        for v in range(-3,4):
            if (u+.5)**2+v*v<=10:w.put(u,15+v,-34,'blood_glass')
    for x,z in ((-5,-39),(4,-39)):w.box(x,14,z,x,19,z+1,'blood_glass')
    for z in (-42,-34):w.clear(-3,22,z,2,27,z)
    for x in (-5,4):w.clear(x,22,-40,x,27,-36)
    w.box(-1,24,-39,0,26,-38,'gold_block');w.box(-1,27,-39,0,29,-38,'chain')
    for j in range(15):a=5-j*.34;w.box(-a-.5,31+j,-38-a,a-.5,31+j,-38+a,'deepslate_tiles')
    w.box(-1,46,-38,-1,51,-38,'bone_block');w.box(-3,49,-38,1,49,-38,'bone_block');w.g[w.solid(B)&(w.noise3(.35,12)>.70)]=w.id('cobbled_deepslate')
    w.box(-2,1,-41,1,1,-41,'soul_soil');w.box(-2,2,-41,1,2,-41,'soul_fire')
    q=w.rng(2)
    for gx in range(-40,41,5):
        for gz in range(-34,8,5):
            x,z=gx+int(q.integers(-1,2)),gz+int(q.integers(-1,2));y=topy(w,x,z);k=int(q.integers(0,5));s=('smooth_stone','cobbled_deepslate','mossy_cobblestone','polished_andesite')[q.integers(0,4)];c=q.random()
            if abs(x)<6 or np.hypot(x,z)<11 or (abs(x)<15 and z>-6) or (abs(x)<13 and z<-31) or y<-4 or y>7 or q.random()<.12:continue
            w.box(x-1,y,z+1,x+1,y,z+3,'coarse_dirt')
            if k==0:w.box(x,y+1,z,x,y+4,z,s);w.box(x-1,y+3,z,x+1,y+3,z,s)
            elif k==1:w.box(x-1,y+1,z,x+1,y+3,z,s);w.put(x,y+4,z,s)
            elif k==2:w.box(x-1,y+1,z-1,x+1,y+1,z+1,s);w.box(x,y+2,z,x,y+6,z,s)
            elif k==3:w.box(x-1,y+1,z,x+1,y+1,z,s);w.put(x-1,y+2,z,s)
            else:w.box(x,y+1,z,x+1,y+2,z,s)
            if c<.10:w.put(x+2,y+1,z+1,'soul_lantern')
            elif c<.17:w.put(x-2,y+1,z+1,'jack_o_lantern')
    for i,(x,y,z) in enumerate(w.spots('podzol coarse_dirt',34,4,9,13,98,where=(ax>8)&~((ax<14)&(Z<-30)&(Z>-74)),lane=9)):
        k=w.rng(i+80);b=np.array([x+.5,y,z+.5]);t=b+[k.uniform(-2.4,2.4),k.uniform(7,14),k.uniform(-2.4,2.4)];w.line(b,t,1.15,.5,'dark_oak_log')
        for _ in range(7):u=k.uniform(.3,.95);o=b+(t-b)*u;a=k.uniform(0,6.28);L=k.uniform(2.4,5)*(1.25-u*.5);e=o+[np.cos(a)*L,L*.5,np.sin(a)*L];w.line(o,e,.55,.36,'dark_oak_log');w.line(e,e+[np.cos(a+.8)*L*.4,L*.35,np.sin(a+.8)*L*.4],.4,.3,'dark_oak_log')
    for z in range(-30,5,6):
        for x in (-4,3):lamp(w,x,topy(w,x,z),z,'soul_lantern' if (z//6)%2 else 'lantern')
    w.plants('podzol coarse_dirt',dict(dead_bush=.035,cobweb=.004,brown_mushroom=.012),2,near=6);w.clear(-3,1,-3,3,14,18)

# ============================================================ 19. colosseum
@dimension('colosseum','Arena of Kings','A sand arena ringed by a roaring crowd, banners, braziers and one collapsed wall.',
 'air sand sandstone smooth_sandstone cut_sandstone chiseled_sandstone quartz_block quartz_pillar grass dirt rock red_wool yellow_wool blue_wool orange_wool green_wool white_wool purple_wool terracotta white_terracotta orange_terracotta gold_block campfire fire black_concrete chain red_sand bush post dead_bush',
 dict(zenith=[.10,.26,.66],horizon=[.86,.80,.74],nadir=[.4,.35,.3],fog=[.80,.72,.62],density=.0022,base=0,falloff=22,fogSun=.04,ambient=[.19,.17,.16],skylight=[.42,.46,.56],sunDir=[.50,.66,.34],sunColor=[4.3,3.4,2.3],sunSize=.025,sunGlow=.8,shafts=.0010,clouds=.34,cloudY=68,cloudColor=[1.3,1.2,1.1],bounce=.16,reach=4.5,exposure=1.0,bloom=.10,knee=1.2,keyDir=[.5,.4,.8],keyColor=[.45,.38,.30],rimDir=[-.6,.4,-.6],rimColor=[1.4,1.1,.7],saturation=1.08,contrast=.2),
 [5.0,2.2,13.0,-1.0,6.4,-14,62],['dust','confetti_field'])
def colosseum(w):
    X,Z,r,Y=w.X,w.Z,w.r,w.Y;a=np.arctan2(Z+.5,X+.5);n=w.noise(.12,7);h=(w.fbm(.03,4,1)*26-5)*smooth(62,84,r)-(r<62)*1.;w.ground(h,'grass','dirt','rock');w.g[(r<62)[:,:,None]&(Y<=0)&(Y>-7)]=w.id('sandstone');w.g[(r<27)[:,:,None]&(Y<=0)&(Y>-4)]=w.id('sand')
    off=np.abs((a+.95+pi)%(2*pi)-pi);ruin=1-smooth(.16,.44,off+.25*(n-.5));tier=np.clip((r-28)//3,0,9);H=np.where((r>=27)&(r<57),6+tier*2,0);H=np.where(ruin>.02,H*(1-ruin)+ruin*(3+9*n),H);H=np.where((r>=27)&(r<57),H,0);H=np.floor(H).astype(int);st=((r>=27)&(r<57))[:,:,None]
    w.g[st&(Y>0)&(Y<=H[:,:,None])]=w.id('cut_sandstone');w.g[st&(Y==H[:,:,None])]=w.id('smooth_sandstone');aisle=((a*16/pi)%1<.12)&(ruin<.02);w.g[st&aisle[:,:,None]&(Y==H[:,:,None])]=w.id('chiseled_sandstone')
    ring=(r>=57)&(r<61);W=np.where(ruin>.02,34-ruin*(30-14*n),34);u=np.abs((a*30/pi)%1-.5);yy=(Y-1)%11;w.g[ring[:,:,None]&(Y>0)&(Y<=W[:,:,None])]=w.id('sandstone');w.g[ring[:,:,None]&(Y<=W[:,:,None])&(yy==10)&(Y>0)]=w.id('smooth_sandstone')
    arch=((u[:,:,None]<.30)&(yy<7))|((u[:,:,None]<.18)&(yy<9));w.g[ring[:,:,None]&arch&(Y>0)&(yy>0)]=0
    q=w.rng(5);crowd=(ring==0)&(r>=30)&(r<57)&~aisle&(ruin<.02)&(q.random(r.shape)<.46)&(np.abs(X)>7+(Z>0)*0)|((r>=30)&(r<57)&~aisle&(ruin<.02)&(Z>0)&(q.random(r.shape)<.46));C=np.array([w.id(k) for k in ('red_wool','yellow_wool','blue_wool','orange_wool','green_wool','white_wool','purple_wool','red_wool')])[q.integers(0,8,r.shape)];F=np.array([w.id(k) for k in ('white_terracotta','terracotta','orange_terracotta')])[q.integers(0,3,r.shape)]
    for d,v in ((1,C),(2,F)):
        i,k=np.nonzero(crowd);y=H[i,k]+d-LOW;ok=y<HIGH-LOW;w.g[i[ok],k[ok],y[ok]]=v[i[ok],k[ok]]
    for t in range(16):
        b=t*pi/8+pi/16;x,z=np.cos(b)*26.4,np.sin(b)*26.4
        if abs((b+.95+pi)%(2*pi)-pi)<.5:continue
        c='red_wool' if t%2 else 'yellow_wool';d=np.hypot(X+.5-x,Z+.5-z)<1.5;w.g[(d&(r>=26))[:,:,None]&(Y>=1)&(Y<=6)]=w.id(c);X2,Z2=np.cos(b)*57.6,np.sin(b)*57.6;w.box(X2,35,Z2,X2,44,Z2,'post');w.box(X2,39,Z2,X2+3,43,Z2,c)
    # royal box over the gate
    w.box(-7,1,-38,6,9,-27,'quartz_block');w.box(-7,10,-38,6,10,-27,'smooth_sandstone')
    for x in (-7,6):
        for z in (-38,-27):w.box(x,11,z,x,16,z,'quartz_pillar')
    w.box(-8,17,-39,7,17,-26,'red_wool');w.box(-8,16,-26,7,16,-26,'yellow_wool');w.box(-8,18,-38,7,18,-27,'gold_block');w.box(-1,11,-36,0,14,-36,'gold_block');w.box(-1,11,-35,0,11,-34,'gold_block');w.box(-7,11,-27,6,11,-27,'gold_block');w.clear(-4,1,-30,3,6,-27);w.box(-4,1,-31,3,6,-31,'black_concrete')
    for x in range(-4,4):w.box(x,1,-28,x,6,-28,'chain') if x%2 else None
    for x in (-6,5):w.box(x,2,-26,x,8,-26,'red_wool')
    for t in range(8):b=t*pi/4+pi/8;x,z=int(np.cos(b)*20),int(np.sin(b)*20);w.box(x-1,1,z-1,x+1,1,z+1,'cut_sandstone');w.box(x,2,z,x,3,z,'chiseled_sandstone');w.put(x,4,z,'campfire');w.put(x,5,z,'fire')
    for R in (5.2,11.5,17):w.g[(np.abs(r-R)<.5),-LOW]=w.id('red_sand')
    w.clear(-5,1,-4,5,14,16)

# ============================================================ 20. jungle
@dimension('jungle','Emerald Ruins','A stepped temple swallowed by the forest, light shafts, hanging vines and a waterfall.',
 'air grass dirt rock water sand moss_block mossy_cobblestone mossy_stone_bricks stone_bricks cracked_stone_bricks chiseled_stone_bricks jungle_log jungle_leaves vine fern bush blue_orchid poppy gold gold_block gold_idol campfire fire lantern post black_concrete glow_vine red_mushroom',
 dict(zenith=[.16,.34,.46],horizon=[.62,.80,.60],nadir=[.1,.2,.1],fog=[.32,.47,.33],density=.0042,base=0,falloff=26,fogSun=.05,ambient=[.12,.15,.12],skylight=[.36,.48,.38],sunDir=[-.30,.76,-.22],sunColor=[4.2,3.6,2.1],sunSize=.03,sunGlow=.6,shafts=.0034,clouds=.3,cloudY=68,cloudColor=[1.1,1.15,1.05],sea=1,seaTint=[.05,.26,.20],seaClarity=.22,bounce=.12,reach=4.5,glow=.004,exposure=1.18,bloom=.13,knee=1.0,keyDir=[.5,.4,.8],keyColor=[.42,.46,.34],rimDir=[-.5,.4,-.6],rimColor=[1.1,1.3,.7],saturation=1.08,contrast=.2),
 [5.2,2.4,13.0,-2.0,6.0,-12,60],['jungle_mist','butterflies','pollen'],spec=dict(grass=dict(tint=((.20,.52,.07),(1,1,1),(1,1,1))),bush=dict(tint=(.22,.58,.09)),vine=dict(tint=(.20,.50,.07))))
def jungle(w):
    X,Z,r=w.X,w.Z,w.r;n=w.fbm(.03,4,1);m=w.fbm(.1,3,2);s=np.abs(X-15-5*np.sin(Z*.07));h=(n*22-7)*smooth(9,40,r)+m*2*smooth(9,18,r)+smooth(60,108,r)*n*30;h=np.maximum(h,(24+n*20)*smooth(-74,-84,Z));h=level(w,h,(-4,-48,23,0));h=np.where((s<6)&(Z>-82),np.minimum(h,-3+s*.4),h)
    w.ground(h,'grass','dirt','rock',3);w.flood(-1,'water');w.paint(w.top()&w.solid('grass')&(w.noise(.14,5)>.60)[:,:,None],'moss_block');w.box(11,-2,-83,18,34,-81,'water')
    cx,cz=-4,-48
    for i in range(6):a=20-3*i;w.box(cx-a,1+4*i,cz-a,cx+a,4+4*i,cz+a,'stone_bricks');w.box(cx-a,4+4*i,cz-a,cx+a,4+4*i,cz+a,'chiseled_stone_bricks')
    for y in range(1,25):z=cz+24-int((y-1)*.75);w.box(cx-3,y,cz,cx+3,y,z,'stone_bricks');w.box(cx-4,y,cz,cx-4,y+1,z,'mossy_stone_bricks');w.box(cx+4,y,cz,cx+4,y+1,z,'mossy_stone_bricks')
    w.clear(cx-5,25,cz-5,cx+5,40,cz+5)
    for u in (-5,-2,2,5):
        for v in (-5,5):w.box(cx+u,25,cz+v,cx+u,30,cz+v,'chiseled_stone_bricks')
    for v in (-2,2):
        for u in (-5,5):w.box(cx+u,25,cz+v,cx+u,30,cz+v,'chiseled_stone_bricks')
    for j in range(4):w.box(cx-6+j,31+j,cz-6+j,cx+6-j,31+j,cz+6-j,'stone_bricks')
    w.box(cx-1,25,cz-1,cx+1,28,cz+1,'gold_idol');w.box(cx,29,cz,cx,29,cz,'gold_idol')
    for u in (-6,6):w.box(cx+u,1,cz+25,cx+u,3,cz+25,'stone_bricks');w.put(cx+u,4,cz+25,'campfire');w.put(cx+u,5,cz+25,'fire');w.put(cx+u,25,cz+4,'campfire');w.put(cx+u,26,cz+4,'fire')
    b=w.solid('stone_bricks');v=w.noise3(.3,8);w.paint(b&(v>.56),'mossy_stone_bricks');w.paint(b&(v<.30),'cracked_stone_bricks');t=w.top()&w.solid('mossy_stone_bricks','chiseled_stone_bricks');w.paint(t&(w.rng(4).random(w.g.shape,np.float32)<.30),'moss_block')
    where=(s>8)&~((np.abs(X-cx)<25)&(np.abs(Z-cz)<27))&(np.abs(X)>7)
    for i,(x,y,z) in enumerate(w.spots('grass moss_block',46,5,11,16,104,where=where,lane=13)):
        k=w.rng(i+60);H=k.uniform(15,27);o=np.array([x+.5,y,z+.5]);T=o+[k.uniform(-2,2),H,k.uniform(-2,2)];w.line(o,T,1.7,1.0,'jungle_log')
        for j in range(4):a=j*pi/2+k.uniform(0,1);w.line(o+[np.cos(a)*3,0,np.sin(a)*3],o+[0,4.5,0],.9,.6,'jungle_log')
        for j in range(5):a=j*1.257+k.uniform(0,1);R=k.uniform(3.5,6);e=T+[np.cos(a)*R,k.uniform(-4,1),np.sin(a)*R];w.line(o+(T-o)*.72,e,.7,.45,'jungle_log');w.blob(e+[0,1,0],(k.uniform(3.4,5),k.uniform(1.6,2.4),k.uniform(3.4,5)),'jungle_leaves',.8)
        w.blob(T+[0,1.5,0],(5.6,2.8,5.6),'jungle_leaves',.8)
    for i,(x,y,z) in enumerate(w.spots('grass moss_block',50,15,6,12,80,where=where,lane=10)):w.tree(x,y,z,int(w.rng(i+300).integers(2,5)),'jungle_log','jungle_leaves',w.rng(i+330).uniform(2,2.9),i)
    u=np.argwhere(w.under()&w.solid('jungle_leaves'));q=w.rng(6)
    for i,k,j in u[q.choice(len(u),1500,False)]:w.box(i-S,j+LOW-q.integers(2,10),k-S,i-S,j+LOW-1,k-S,'glow_vine' if q.random()<.06 else 'vine','air')
    for x,z,f in ((12,-15,1),(-15,-13,-1)):
        y=topy(w,x,z)+1;w.box(x-2,y-2,z-2,x+2,y+5,z+2,'mossy_stone_bricks');w.box(x-3,y+6,z-3,x+3,y+6,z+3,'chiseled_stone_bricks');w.box(x-1,y+2,z+3,x-1 if f>0 else x-1,y+4,z+3,'air')
        for e in (-1,1):w.put(x+e,y+4,z+2,'black_concrete')
        w.box(x,y+2,z+3,x,y+4,z+3,'mossy_stone_bricks');w.box(x-1,y+1,z+2,x+1,y+1,z+2,'black_concrete')
    p=(np.abs(X+1.5+np.sin(Z*.2))<2)&(Z>-24)&(Z<8);w.paint(w.top()&p[:,:,None]&w.solid('grass','moss_block'),'mossy_cobblestone');w.plants('grass moss_block',dict(fern=.20,bush=.16,blue_orchid=.012,poppy=.008,red_mushroom=.004),2,near=4);w.clear(-3,1,-3,5,14,18)

# ============================================================ 21. candy
@dimension('candy','Sugar Peaks','Frosting hills, striped canes, giant lollipops and a sundae the size of a mountain.',
 'air frosting icing wafer choco choco_river cane_red cane_white gum_lime gum_light_blue gum_yellow gum_magenta gum_orange jelly_pink window_warm lantern red_wool gold_block',
 dict(zenith=[.30,.46,.95],horizon=[1.10,.80,.96],nadir=[.8,.6,.7],fog=[.98,.76,.90],density=.0030,base=0,falloff=20,ambient=[.24,.21,.25],skylight=[.48,.48,.60],sunDir=[.46,.66,.36],sunColor=[3.4,2.8,2.5],sunSize=.03,sunGlow=.7,clouds=.46,cloudY=66,cloudColor=[1.35,1.08,1.25],bounce=.15,reach=4.5,exposure=.96,bloom=.11,knee=1.2,keyDir=[.5,.4,.8],keyColor=[.42,.38,.42],rimDir=[-.5,.4,-.6],rimColor=[1.3,.9,1.2],saturation=1.1,contrast=.14),
 [5.0,2.3,13.0,-.8,5.6,-12,60],['sugar','sparkle_field'])
def candy(w):
    X,Z,r,Y=w.X,w.Z,w.r,w.Y;n=w.fbm(.03,4,1);m=w.fbm(.1,3,2);rv=np.abs(Z+23+4*np.sin(X*.09));h=(n*23-7)*smooth(9,38,r)*(.2+.8*smooth(3,14,rv))+smooth(60,108,r)*n*24;h=level(w,h,(-22,-13,8,1),(8,-74,24,2));h=np.where(rv<5,np.minimum(h,-3+rv*.4),h)
    w.ground(h,'frosting','frosting','wafer',4);w.flood(-1,'choco_river');H=np.floor(h).astype(int)[:,:,None];cap=(9+m*7)[:,:,None];w.paint((w.g>0)&(H>cap)&(Y>H-2-(w.noise(.5,8)*5)[:,:,None])&(Y<=H),'icing')
    G=('gum_lime','gum_light_blue','gum_yellow','gum_magenta','gum_orange')
    # sundae
    cx,cz=8,-76
    for j in range(20):w.disc(cx,cz,12+j*.62,2+j,'wafer' if (j//3)%2 else 'choco')
    w.blob((cx-8,29,cz+4),(14,12,14),'frosting',.12,False);w.blob((cx+10,30,cz-2),(14,12,14),'icing',.12,False);w.blob((cx+1,40,cz),(13,11,13),'choco',.12,False);w.blob((cx+1,50,cz),(7,3.6,7),'icing',.2,False);w.blob((cx+1,53,cz),(2.8,2.6,2.8),'cane_red',0,False);w.line((cx+14,30,cz-4),(cx+24,52,cz-12),2.0,2.0,'wafer')
    for i,(x,y,z) in enumerate(w.spots('frosting icing',34,4,10,12,92,where=(rv>7)&(np.hypot(X-cx,Z-cz)>27),lane=9)):
        k=w.rng(i+20);T=int(k.integers(8,17));t=i%3
        if t==0:
            for j in range(T):w.box(x,y+1+j,z,x+1,y+1+j,z+1,'cane_red' if (j//2)%2 else 'cane_white')
            for j in range(9):a=j*pi/8;w.box(x+3-np.cos(a)*3,y+T+np.sin(a)*3,z,x+4-np.cos(a)*3,y+T+1+np.sin(a)*3,z+1,'cane_red' if j%3==0 else 'cane_white')
        elif t==1:
            w.box(x,y+1,z,x,y+T,z,'cane_white');R=k.uniform(3.2,5.0);c=G[i%5];cy=y+T+int(R)
            for u in range(-6,7):
                for v in range(-6,7):
                    d=np.hypot(u,v)
                    if d<=R:
                        s=(np.arctan2(v,u)/(2*pi)*2+d*.30)%1<.5
                        for e in (0,1):w.put(x+u,cy+v,z+e,c if s else 'cane_white')
        else:w.blob((x+.5,y+.5,z+.5),(k.uniform(2.5,4.5),k.uniform(3,5),k.uniform(2.5,4.5)),G[(i//3)%5] if i%2 else 'jelly_pink',.05)
    # gingerbread house
    x,z,y=-22,-13,1;w.box(x-5,y,z-5,x+5,y+6,z+5,'wafer');w.clear(x-4,y,z-4,x+4,y+6,z+4)
    for j in range(7):w.box(x-7+j,y+6+j,z-6,x-7+j,y+6+j,z+6,'icing');w.box(x+7-j,y+6+j,z-6,x+7-j,y+6+j,z+6,'icing');w.box(x-5+j,y+6+j,z+5,x+5-j,y+6+j,z+5,'choco');w.box(x-5+j,y+6+j,z-5,x+5-j,y+6+j,z-5,'choco')
    w.box(x-1,y,z+5,x+1,y+3,z+5,'choco');w.box(x-4,y+2,z+5,x-3,y+3,z+5,'window_warm');w.box(x+3,y+2,z+5,x+4,y+3,z+5,'window_warm');w.box(x+5,y+2,z-1,x+5,y+3,z+1,'window_warm')
    for i in range(7):w.put(x-6+i,y+6+i,z+7,G[i%5]);w.put(x+6-i,y+6+i,z+7,G[(i+2)%5])
    for u in (-5,5):
        for j in range(7):w.put(x+u,y+j,z+6,'cane_red' if j%2 else 'cane_white')
    p=(np.abs(X-1.5*np.sin(Z*.12))<2.1)&(Z>-19)&(Z<9);w.paint(w.top()&p[:,:,None]&w.solid('frosting'),'wafer')
    for x in (-3,3):
        for z in range(-28,-17,1):w.put(x,1 if -26<z<-20 else 0,z,'cane_red' if z%2 else 'cane_white')
    w.box(-2,0,-28,2,0,-18,'choco');w.clear(-5,1,-4,5,14,18)

# ============================================================ 22. foundry
def _gear(w,x,y,z,R,teeth,n,axis='z'):
    for u in range(-R-2,R+3):
        for v in range(-R-2,R+3):
            d=np.hypot(u,v);a=np.arctan2(v,u)
            if (R-3<d<R) or (d<R+1.6 and d>=R and (a*teeth/(2*pi))%1<.5) or d<2.6 or (d<R and np.abs(np.sin(a*3))<.9/max(d,1)):
                w.put(x+u,y+v,z,n) if axis=='z' else w.put(z,y+v,x+u,n)
@dimension('foundry','Iron Works','A cathedral of copper and steel with rivers of molten metal, giant gears and a pouring crucible.',
 'air blackstone polished_deepslate deepslate_tiles deepslate_bricks copper_block cut_copper oxidized_copper copper_grate copper_bulb iron_block lava magma hazard black_concrete chain window_warm furnace_on dark_oak_planks dark_oak_log lantern gold_block',
 dict(zenith=[.02,.012,.01],horizon=[.04,.02,.012],nadir=[.04,.02,.01],fog=[.15,.070,.032],density=.0080,base=0,falloff=44,ambient=[.235,.185,.170],glow=.0090,gi=2.7,reach=8,exposure=1.42,bloom=.20,knee=.9,shimmer=.7,keyDir=[.35,.5,.8],keyColor=[.85,.55,.42],rimDir=[-.6,.35,-.7],rimColor=[1.7,.75,.3],lift=[.008,.002,.006],saturation=1.05,contrast=.22),
 [5.2,2.4,13.0,-1.0,6.6,-14,62],['forge_sparks','ash','steam_floor'])
def foundry(w):
    X,Z,r=w.X,w.Z,w.r;w.g[:]=w.id('blackstone');w.clear(-30,1,-86,30,40,40);w.g[(np.abs(X)<=30)&(Z>=-86)&(Z<=40),-LOW]=w.id('polished_deepslate');w.g[(np.abs(X)<=30)&(Z>=-86)&(Z<=40)&((X%6==0)|(Z%6==0)),-LOW]=w.id('deepslate_tiles')
    for s in (-1,1):
        w.clear(s*14,-1,-80,s*19,0,34);w.box(s*14,-3,-80,s*19,-2,34,'lava')
        for z in range(-80,35):
            for x in (s*13,s*20):w.put(x,0,z,'hazard' if (z//2)%2 else 'black_concrete')
        for z in range(-70,30,17):w.box(s*13,0,z,s*20,0,z+3,'copper_grate')
        for z in range(-84,41,10):
            w.box(s*30,1,z,s*28,40,z+1,'cut_copper')
            for u in range(0,31):y=40-int((u/30)**2*13);w.box(s*u,y,z,s*u,y+1,z+1,'copper_block')
            if z<40:w.box(s*30,13,z+4,s*30,26,z+6,'window_warm');w.box(s*30,2,z+3,s*30,4,z+7,'furnace_on');w.box(s*29,1,z+3,s*29,1,z+7,'iron_block')
        for x,y,R,n in ((26,9,1.5,'copper_block'),(26,28,2.0,'oxidized_copper'),(23,34,1.2,'copper_block')):w.line((s*x+.5,y,-86),(s*x+.5,y,40),R,R,n)
        for z in range(-80,40,20):w.line((s*26+.5,9,z),(s*26+.5,28,z),1.2,1.2,'copper_block')
        w.box(s*22,12,-84,s*25,12,38,'copper_grate');w.box(s*22,13,-84,s*22,13,38,'iron_block')
        for z in range(-80,38,8):w.box(s*22,1,z,s*22,11,z,'iron_block');w.box(s*21,7,z,s*21,8,z,'copper_bulb')
        for z in range(-66,30,14):w.box(s*7,22,z,s*7,39,z,'chain');w.box(s*7,20,z,s*7+1,21,z+1,'copper_bulb')
        _gear(w,-46,22,s*29,9,14,'copper_block','x');_gear(w,-31,27,s*29,6,10,'cut_copper','x');_gear(w,-8,22,s*29,8,12,'copper_block','x')
    w.box(-30,1,-86,30,40,-86,'deepslate_bricks');_gear(w,-15,22,-85,11,16,'copper_block');_gear(w,4,31,-85,6,10,'cut_copper');_gear(w,17,20,-85,9,14,'copper_block');_gear(w,0,14,-85,5,8,'cut_copper')
    for j in range(11):
        d=np.hypot(X+.5,Z+62);R=6.4+.12*j;m=(d<R)&((d>R-1.3)|(j<2));w.g[m,18+j-LOW]=w.id('iron_block')
        if 2<=j<10:w.g[(d<=R-1.3),18+j-LOW]=w.id('lava')
    w.box(-2,27,-56,1,29,-54,'iron_block');w.box(-1,28,-57,0,29,-53,'lava');w.box(-1,1,-53,0,29,-52,'lava')
    for x in (-7,6):w.box(x,26,-63,x,40,-62,'chain')
    d=np.hypot(X+.5,Z+51.5);w.g[(d<8),1-LOW]=w.id('deepslate_bricks');w.g[(d<6.6),1-LOW]=w.id('lava');w.g[(d<8)&(d>=6.6),2-LOW]=w.id('deepslate_bricks')
    for x,z,s in ((9,-7,2),(10,-10,1),(-9,-8,2),(-11,-5,1),(9,4,1)):w.box(x,1,z,x+s,1+s,z+s,'dark_oak_planks');w.box(x,1,z,x,1+s,z,'dark_oak_log')
    w.box(-10,1,1,-9,1,2,'iron_block');w.g[(np.abs(r-6)<.5),-LOW]=w.id('hazard');w.clear(-5,1,-4,5,14,18)
