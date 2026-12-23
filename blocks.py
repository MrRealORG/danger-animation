"""Materials for the HDR renderer: shapes, emission, reflection, tints and face textures.

Every entry names textures from the active pack. When a pack ships an emissive
companion (`lava_still_e.png`), only those texels glow. Without one, `lo` and
`hi` select bright texels instead, so any block pack works.
"""
import io,json
from pathlib import Path
import numpy as np
import materials
KIND=dict(cube=1,cut=2,cross=3,water=4,boxes=5)
SPEC={}
def srgb(*c):return tuple(float(v)**2.2 for v in c)
def block(name,tex=None,kind='cube',light=None,emit=0,glow=None,lo=0,hi=.01,reflect=0,rough=0,wet=0,tint=(1,1,1),boxes=()):
    """Register a material. `tex` is one stem or (top, side, bottom). `emit` is linear HDR strength."""
    if tex is not None:materials.TEXTURES[name]=tex
    SPEC[name]=dict(kind=kind,light=kind=='cube' if light is None else light,emit=emit,glow=glow,lo=lo,hi=hi,reflect=reflect,rough=rough,wet=wet,tint=tint,boxes=boxes)
def many(names,**k):
    for n in names.split():block(n,**k)
LEAF=srgb(.50,.76,.30);TURF=(srgb(.55,.80,.30),(1,1,1),(1,1,1))
# ---- the original palette
block('grass',tint=TURF);many('dirt rock log sand path snow birch planks brick');block('snow',tint=(.93,.97,1.02))
block('leaves',kind='cut',light=False,tint=LEAF);block('bush',kind='cross',tint=srgb(.52,.80,.30))
many('daisy poppy gold',kind='cross');block('glass',kind='cut',light=False,reflect=.08);block('water',tex=('water_still','water_flow','water_still'),kind='water',light=False)
block('lamp',emit=5)
# ---- fire and brimstone
block('lava','lava_still',emit=5.5);block('magma','magma',emit=1.9);block('netherrack');block('nether_bricks');block('red_nether_bricks');block('chiseled_nether_bricks')
for k in ('crimson','warped'):
    block(k+'_nylium',(k+'_nylium',k+'_nylium_side','netherrack'));block(k+'_stem',(k+'_stem_top',k+'_stem',k+'_stem_top'),emit=2.2)
    block(k+'_roots',kind='cross');block(k+'_fungus',kind='cross');block(k+'_planks')
many('nether_wart_block warped_wart_block soul_sand soul_soil nether_quartz_ore nether_gold_ore')
block('shroomlight',emit=5);block('soul_fire','soul_fire_0',kind='cross',emit=5,glow=(.05,.42,.55));block('fire','fire_0',kind='cross',emit=5,glow=(.7,.28,.05))
block('basalt',('basalt_top','basalt_side','basalt_top'));block('polished_basalt',('polished_basalt_top','polished_basalt_side','polished_basalt_top'))
block('blackstone',('blackstone_top','blackstone','blackstone_top'),reflect=.02);block('gilded_blackstone',emit=1.4,lo=.35,hi=.6)
block('polished_blackstone_bricks',reflect=.07,rough=.03);block('polished_blackstone',reflect=.09,rough=.02)
many('nether_sprouts weeping_vines twisting_vines',kind='cross')
block('obsidian',reflect=.10,rough=.05);block('crying_obsidian',emit=5,reflect=.08,rough=.05)
block('portal','portal',kind='boxes',light=False,emit=2.6,glow=(.34,.06,.62),boxes=[(0,0,6,16,16,10)])
block('rift','water_still',kind='boxes',light=False,emit=1.25,glow=(.04,.62,.68),tint=(.03,1.5,1.6),boxes=[(0,0,6,16,16,10)])
# ---- the end
many('end_stone end_stone_bricks purpur_block');block('purpur_pillar',('purpur_pillar_top','purpur_pillar_side','purpur_pillar_top'))
block('end_rod','sea_lantern',kind='boxes',emit=7,glow=(.62,.52,.66),boxes=[(7,0,7,9,16,9),(6,0,6,10,1,10)])
block('chorus_plant',kind='boxes',light=False,boxes=[(3,0,3,13,16,13)]);block('chorus_flower',kind='boxes',light=False,emit=3.2,boxes=[(1,1,1,15,15,15)])
block('dragon_egg',kind='boxes',emit=1.4,lo=.02,hi=.10,boxes=[(3,0,3,13,2,13),(1,2,1,15,9,15),(3,9,3,13,13,13),(5,13,5,11,16,11)])
block('window_end','magenta_stained_glass',emit=4.5,tint=(1,.7,1.2))
# ---- stone, quartz, timber
for k in ('quartz_block',):block(k,('quartz_block_top','quartz_block_side','quartz_block_bottom'),reflect=.05)
block('quartz_pillar',('quartz_pillar_top','quartz_pillar_side','quartz_pillar_top'),reflect=.04);block('chiseled_quartz',('chiseled_quartz_block_top','chiseled_quartz_block','chiseled_quartz_block_top'),reflect=.04)
many('quartz_bricks stone_bricks mossy_stone_bricks mossy_cobblestone smooth_stone calcite tuff polished_tuff moss_block snow_bricks spruce_planks cherry_planks dark_oak_planks oak_planks white_wool gray_wool')
for k in ('spruce','cherry','dark_oak','pale_oak'):block(k+'_log',(k+'_log_top',k+'_log',k+'_log_top'))
block('gold_block',reflect=.38,rough=.05);block('cloud','white_concrete_powder',light=False,tint=(1.15,1.18,1.25))
block('gold_leaves','yellow_poplar_leaves',kind='cut',light=False);block('cherry_leaves',kind='cut',light=False);block('spruce_leaves',kind='cut',light=False,tint=srgb(.42,.62,.46))
block('snowy_leaves','spruce_leaves',kind='cut',light=False,tint=(2.1,2.5,2.7));block('azalea_leaves','flowering_azalea_leaves',kind='cut',light=False)
block('vine',kind='cross',tint=LEAF);block('petals','cherry_leaves',kind='boxes',light=False,boxes=[(0,0,0,16,.6,16)]);block('wildflowers',kind='cross');block('pink_tulip','red_tulip',kind='cross',tint=(1,.6,1.1))
block('snow_layer','snow',kind='boxes',light=False,boxes=[(0,0,0,16,3,16)],tint=(.93,.97,1.02))
# ---- ice
block('ice',tex='packed_ice',reflect=.30,rough=.006,tint=(.34,.52,.70));block('packed_ice',reflect=.10,rough=.05,tint=(.80,.95,1.06));block('blue_ice',reflect=.20,rough=.04,emit=.10,glow=(.004,.02,.035))
# ---- lamps and windows
block('window_warm','ochre_froglight_side',emit=3.4,tint=(1.1,.72,.34));block('lantern','shroomlight',kind='boxes',light=False,emit=8,glow=(1.0,.46,.12),tint=(1,.75,.45),boxes=[(5,1,5,11,8,11),(6,8,6,10,10,10),(7,10,7,9,16,9)])
block('soul_lantern','sea_lantern',kind='boxes',light=False,emit=8,glow=(.05,.62,.74),tint=(.16,.95,1.1),boxes=[(5,1,5,11,8,11),(6,8,6,10,10,10),(7,10,7,9,16,9)])
block('red_lantern','red_wool',kind='boxes',light=False,emit=9,glow=(1.0,.16,.04),tint=(1.2,.5,.3),boxes=[(3,2,3,13,14,13),(6,14,6,10,16,10)])
block('chain','netherite_block',kind='boxes',light=False,boxes=[(7,0,7,9,16,9)]);block('post','dark_oak_log',kind='boxes',light=False,boxes=[(6,0,6,10,16,10)])
block('birch_wood',('birch_log_top','birch_log','birch_log_top'));block('netherite','netherite_block',reflect=.12,rough=.03);block('window_warm_city','sea_lantern',emit=.80,tint=(1,.62,.26),glow=(.10,.062,.026),reflect=.1)
block('campfire','dark_oak_log',kind='boxes',light=False,boxes=[(1,0,2,5,4,14),(11,0,2,15,4,14),(2,3,1,14,7,5),(2,3,11,14,7,15)])
# ---- the deep
block('deepslate',('deepslate_top','deepslate','deepslate_top'));many('cobbled_deepslate deepslate_bricks chiseled_deepslate');block('deepslate_tiles',reflect=.07,rough=.03);block('polished_deepslate',reflect=.10,rough=.02)
block('sculk',emit=5,lo=.10,hi=.30,glow=(.0,.018,.024));block('sculk_catalyst',('sculk_catalyst_top_bloom','sculk_catalyst_side_bloom','sculk_catalyst_bottom'),emit=5,glow=(.01,.20,.24))
block('sculk_sensor',('sculk_sensor_top','sculk_sensor_side','sculk_sensor_bottom'),kind='boxes',light=False,emit=5,glow=(.0,.10,.13),boxes=[(0,0,0,16,8,16)])
block('sculk_shrieker',('sculk_shrieker_top','sculk_shrieker_side','sculk_shrieker_bottom'),kind='boxes',light=False,emit=4,glow=(.0,.08,.10),boxes=[(0,0,0,16,8,16),(1,8,1,15,15,15)])
block('reinforced_deepslate',('reinforced_deepslate_top','reinforced_deepslate_side','reinforced_deepslate_bottom'),emit=4)
# ---- crystals
block('amethyst_block',reflect=.12,rough=.05);block('smooth_basalt');block('amethyst_cluster',kind='cross',emit=4.5,glow=(.16,.06,.26));block('large_amethyst_bud',kind='cross',emit=4,glow=(.08,.03,.14))
for k,t,g in (('violet',(1.0,.55,1.5),(.30,.10,.62)),('rose',(1.7,.42,1.05),(.62,.08,.32)),('azure',(.30,.95,1.9),(.06,.30,.66)),('ember',(2.0,.75,.22),(.70,.22,.03)),('jade',(.32,1.7,.85),(.05,.50,.20))):
    block('crystal_'+k,'amethyst_block',emit=1.05,glow=g,tint=t,reflect=.16,rough=.05)
# ---- the city
block('road','black_concrete',reflect=.42,wet=1,rough=.004,tint=(1.3,1.3,1.5));block('kerb','gray_concrete',reflect=.14,wet=.5,rough=.01);block('lane','white_concrete',reflect=.3,wet=1,emit=.25)
many('black_concrete gray_concrete cyan_terracotta blue_terracotta white_concrete red_concrete',reflect=.03)
block('window_dark','black_concrete',reflect=.36,tint=(1,1.4,2.2));block('glass_dark','blue_concrete',reflect=.3,tint=(.18,.2,.3))
for k,t,g in (('warm',(1,.62,.26),.10),('cyan',(.18,.82,1.0),.10),('pink',(1,.22,.66),.10),('white',(.86,.93,1.0),.10)):block('window_'+k,'sea_lantern',emit=.70,tint=t,glow=tuple(g*.8*v for v in t),reflect=.1)
for k,t in (('red',(1,.045,.05)),('cyan',(.03,.85,1)),('pink',(1,.06,.55)),('violet',(.42,.08,1)),('yellow',(1,.62,.05)),('green',(.10,1,.30)),('white',(1,.95,.9))):
    block('neon_'+k,'white_concrete',emit=2.6,tint=t,glow=tuple(.34*v for v in t))
# ---- fungi
block('mycelium',('mycelium_top','mycelium_side','dirt'));block('podzol',('podzol_top','podzol_side','dirt'));block('mushroom_stem',tint=(.75,.82,.9))
many('red_mushroom brown_mushroom',kind='cross');block('glow_vine','cave_vines_lit',kind='cross',emit=1.7,glow=(.30,.15,.03));block('firefly_bush','firefly_bush',kind='cross',emit=3,lo=.3,hi=.6)
for k,t,g in (('teal',(.12,1.05,.95),(.02,.34,.32)),('violet',(.62,.26,1.35),(.15,.05,.40)),('rose',(1.3,.24,.62),(.42,.05,.18)),('amber',(1.45,.72,.16),(.46,.20,.03))):
    block('cap_'+k,'red_mushroom_block' if k!='amber' else 'brown_mushroom_block',tint=tuple(v*1.15 for v in t),emit=.32);block('gill_'+k,'mushroom_block_inside',tint=t,emit=1.15,glow=g)
# ---- mesas
many('red_sand terracotta orange_terracotta yellow_terracotta white_terracotta red_terracotta brown_terracotta light_gray_terracotta');block('red_sandstone',('red_sandstone_top','red_sandstone','red_sandstone_bottom'));block('dead_bush',kind='cross')
# ---- reefs
block('prismarine',reflect=.04);block('prismarine_bricks',reflect=.05);block('dark_prismarine',reflect=.05);block('sea_lantern',emit=4.5);block('gravel')
CORAL='tube brain bubble fire horn'.split()
for k in CORAL:block(k+'_coral_block');block(k+'_coral',kind='cross')
block('kelp','kelp_plant',kind='cross',tint=(.8,1.1,.6));block('kelp_top','kelp',kind='cross',tint=(.8,1.1,.6));block('seagrass',kind='cross',tint=(.7,1.1,.7))

def linear(a):
    a=np.asarray(a,np.float32)/255;return np.where(a<=.04045,a/12.92,((a+.055)/1.055)**2.4)
def emissive(path,names):
    """Load `<texture>_e.png` companions for glowing materials that use them."""
    lib=materials.Library(path);found={}
    try:
        files={Path(k).stem:k for k in lib.files if k.lower().endswith('.png')}
        for n in names:
            if n in SPEC and SPEC[n]['emit']:
                for key in materials.faces(n):
                    if key+'_e' in files and key not in found:
                        im=materials.png(lib.read(files[key+'_e']))
                        if im.shape[0]%im.shape[1]==0:found[key]=im
    finally:lib.close()
    return found
def bind(e,names,tiles,overlays,overrides=None,gain=.055):
    """Upload material parameters. Average colours drive sun bounce and block light."""
    e.keep=[]
    for i,n in enumerate(names):
        if n=='air':continue
        s=dict(SPEC.get(n) or dict(kind='cube',light=True,emit=0,glow=None,lo=0,hi=.01,reflect=0,rough=0,wet=0,tint=(1,1,1),boxes=()));s.update((overrides or {}).get(n,{}))
        t=np.array(s['tint'],np.float32);t=np.tile(t,(3,1)) if t.ndim==1 else t
        avg=np.zeros(3);glow=np.zeros(3);keys=materials.faces(n)
        for slot,key in enumerate(keys):
            if key not in tiles:continue
            im=tiles[key][0];rgb=linear(im[:,:,:3]);a=im[:,:,3:4]/255.
            mean=(rgb*a).sum((0,1))/max(a.sum(),1);avg+=mean*t[slot]/3
            if s['emit']:
                if key in overlays:
                    o=overlays[key];e.keep.append(o);e.emission(i,slot,o.shape[1],o.shape[0]//o.shape[1],o.ctypes.data)
                    lum=(linear(o[:,:,:3])*(o[:,:,3:4]/255.)).mean((0,1))
                else:
                    m=np.clip((rgb.max(2,keepdims=True)-s['lo'])/max(s['hi']-s['lo'],1e-3),0,1);lum=(rgb*m*a).mean((0,1))
                glow+=lum*t[slot]*s['emit']/3
        glow=np.array(s['glow'],np.float32)*gain*9 if s['glow'] is not None else glow*gain
        boxes=[v for b in s['boxes'][:6] for v in b]
        data=np.array([KIND[s['kind']],s['light'],s['reflect'],s['rough'],s['wet'],s['emit'],s['lo'],s['hi'],*t.ravel(),*np.minimum(avg,.95),*glow,len(s['boxes'][:6]),*boxes,*[0]*(36-len(boxes))],np.float32)
        e.material(i,data.ctypes.data)
