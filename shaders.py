"""Skies and post shaders. A scene opts in with a "shader" block.

    "shader":{"look":"inferno","sky":"nether","bloom":1.2,"wet":0.6}

Any number can also be a key track: "aberration":[[0,0.2],[40,1.6],[52,0.2]].
A shot may carry its own "shader" block, which overrides the scene values.
"""
# Order matches struct Post in fx.cpp.
FIELDS=('exposure bloom bloomThreshold bloomRadius bloomR bloomG bloomB streak streakR streakG streakB rays raysX raysY raysR raysG raysB '
 'aperture focus outline aberration distort heat heatLine glitch pixelate tonemap contrast saturation vibrance temperature tint hue '
 'shadowR shadowG shadowB highR highG highB lift gamma vignette grain scanlines halftone posterize speedlines speedX speedY '
 'flash flashR flashG flashB impact impactInvert fade letterbox sharpen time mist').split()+['wave%d%s'%(i,k) for i in range(4) for k in 'XYRWA']+['rain']
INDEX={k:i for i,k in enumerate(FIELDS)}
BASE=dict(exposure=1.12,bloom=.55,bloomThreshold=.72,bloomRadius=.86,bloomR=1,bloomG=1,bloomB=1,streakR=.55,streakG=.75,streakB=1,raysR=1,raysG=.92,raysB=.78,
 tonemap=.85,contrast=1.06,saturation=1.08,gamma=1,heatLine=.45,vignette=.38,grain=.10,flashR=1,flashG=1,flashB=1,sharpen=.16)
def look(**k):return k
LOOKS={
 'clean':look(vignette=.18,grain=0,bloom=.35),
 'cinema':look(contrast=1.12,saturation=1.04,shadowB=.030,shadowG=.010,highR=.030,highG=.012,vignette=.5,grain=.16,aberration=.35,letterbox=2.39),
 'golden-hour':look(temperature=.42,exposure=1.18,bloom=.8,rays=.55,highR=.05,highG=.02,shadowB=.03,shadowR=.015,saturation=1.14,mist=.08),
 'inferno':look(temperature=.06,contrast=1.14,saturation=1.06,bloom=.72,bloomR=1.1,bloomG=.85,bloomB=.72,heat=.8,shadowR=.012,shadowB=.030,vignette=.50,aberration=.4,streak=.22,streakR=1.2,streakG=.5,streakB=.25),
 'frostbite':look(temperature=-.16,contrast=1.10,saturation=1.02,bloom=.65,bloomB=1.15,bloomR=.9,shadowB=.055,shadowG=.018,mist=.10,streak=.35,vignette=.46),
 'neon':look(contrast=1.18,saturation=1.28,bloom=.80,bloomThreshold=.70,streak=.42,streakR=.9,streakG=.45,streakB=1.2,shadowB=.055,shadowR=.018,aberration=.9,vignette=.52,grain=.2),
 'void':look(contrast=1.14,saturation=1.05,tint=.08,bloom=.60,bloomThreshold=.9,bloomR=1.0,bloomG=.8,bloomB=1.2,shadowB=.045,shadowR=.022,aberration=.7,vignette=.6,streak=.3,streakR=.8,streakG=.4,streakB=1.2),
 'sakura':look(exposure=1.2,saturation=1.12,tint=.16,temperature=.10,bloom=.8,mist=.12,contrast=1.0,lift=.012,highR=.03,highB=.015,vignette=.2,rays=.35),
 'crimson':look(contrast=1.26,saturation=.62,vibrance=.5,highR=.05,shadowR=.03,shadowG=-.015,shadowB=-.01,vignette=.66,bloomR=1.4,bloomG=.5,bloomB=.5,bloom=1,grain=.22),
 'noir':look(saturation=0,contrast=1.36,vignette=.7,grain=.42,bloom=.7),
 'vhs':look(scanlines=.75,aberration=2.4,glitch=.18,saturation=1.24,contrast=.96,lift=.03,grain=.42,bloom=.8,distort=.10,tint=.12),
 'crt':look(scanlines=1,distort=.16,bloom=1.0,vignette=.7,aberration=.8,saturation=1.2),
 'comic':look(outline=.95,posterize=6,halftone=.55,saturation=1.36,contrast=1.14,bloom=.2,vignette=.1,grain=0,tonemap=.4),
 'toon':look(outline=.85,saturation=1.24,contrast=1.05,bloom=.4,vignette=.12,grain=0,tonemap=.5),
 'dream':look(mist=.34,bloom=1.0,exposure=1.22,contrast=.92,saturation=1.1,lift=.02,tint=.12,vignette=.2),
 'retro':look(pixelate=4,posterize=9,saturation=1.24,contrast=1.1,bloom=.3,grain=0,vignette=.2),
 'toxic':look(tint=-.42,temperature=.06,contrast=1.18,saturation=1.1,bloom=.95,bloomG=1.3,bloomR=.8,bloomB=.6,shadowG=.03,vignette=.55),
 'underwater':look(temperature=-.45,tint=-.18,mist=.2,heat=1.6,heatLine=0,saturation=1.05,shadowB=.06,shadowG=.03,rays=.5,raysR=.4,raysG=.9,raysB=1.2,vignette=.5),
 'glitch':look(glitch=.8,aberration=2.2,scanlines=.35,saturation=1.3,contrast=1.16,bloom=.9),
 'impact':look(impact=1,contrast=1.1),
 'bleach':look(saturation=.42,contrast=1.34,exposure=1.08,grain=.26,vignette=.4),
}
# Order matches struct Environment in world.cpp. Colours are 0..255.
SKY_FIELDS=[('zenith',3),('horizon',3),('ground',3),('sunCol',3),('ambient',3),('fogCol',3),('cloudCol',3),('auroraA',3),('auroraB',3),
 ('sunSize',1),('stars',1),('aurora',1),('clouds',1),('nebula',1),('stripes',1),('wet',1),('low',1),('lowFall',1),('halo',1),('storm',1),('reflect',1)]
def sky(zenith,horizon,ground,sunCol,ambient,fogCol,**k):
    d=dict(zenith=zenith,horizon=horizon,ground=ground,sunCol=sunCol,ambient=ambient,fogCol=fogCol,cloudCol=[255,252,242],auroraA=[40,255,150],auroraB=[170,60,255],sunSize=0,stars=0,aurora=0,clouds=0,nebula=0,stripes=0,wet=0,low=0,lowFall=.6,halo=.05,storm=0,reflect=1,
      sun=[.49,.72,.57],intensity=1,fog=.016);d.update(k);return d
SKIES={
 'day':sky([72,146,238],[196,222,246],[150,170,180],[255,238,205],[.62,.68,.78],[186,210,236],sunSize=.05,clouds=.62,intensity=.92,halo=.02),
 'morning':sky([96,156,232],[255,214,170],[180,170,160],[255,206,140],[.58,.60,.72],[244,212,178],sunSize=.055,clouds=.5,sun=[.62,.30,.60],intensity=1.05,fog=.02),
 'sunset':sky([58,62,140],[255,132,66],[110,62,60],[255,146,70],[.44,.38,.52],[238,136,92],sunSize=.075,clouds=.55,cloudCol=[255,170,130],sun=[-.55,.20,-.80],intensity=1.15,fog=.022,stars=.2),
 'night':sky([9,13,38],[30,42,86],[12,16,30],[130,160,230],[.27,.31,.47],[24,34,66],sunSize=.04,stars=1,sun=[-.45,.62,-.55],intensity=.42,fog=.018,halo=.10),
 'aurora':sky([7,14,40],[26,58,92],[14,22,40],[140,180,240],[.44,.48,.62],[34,58,92],sunSize=0,stars=1.1,aurora=.95,sun=[-.45,.62,.45],intensity=.46,fog=.014,halo=.10),
 'nether':sky([26,10,20],[96,36,28],[80,24,14],[255,150,96],[.60,.45,.46],[72,30,32],sun=[.3,.8,.4],intensity=.22,fog=.026,low=.05,lowFall=.35,halo=.13),
 'end':sky([10,5,24],[46,22,78],[8,4,18],[190,150,255],[.46,.38,.62],[36,20,64],stars=1,nebula=1.1,sun=[.35,.75,.45],intensity=.40,fog=.008,halo=.12),
 'synthwave':sky([18,6,54],[236,60,150],[36,8,66],[255,110,190],[.46,.34,.64],[116,36,120],sunSize=.19,stripes=1,stars=.9,sun=[0,.15,-1],intensity=.50,fog=.012,halo=.09),
 'storm':sky([28,34,46],[74,84,100],[40,44,52],[150,165,190],[.40,.44,.53],[70,80,96],clouds=.9,cloudCol=[62,70,84],intensity=.22,fog=.030,halo=.12,wet=.7),
 'city-night':sky([8,9,28],[58,34,92],[20,14,40],[110,120,220],[.34,.32,.52],[44,30,76],stars=.35,intensity=.18,sun=[.4,.7,.3],fog=.020,halo=.15,wet=.85),
 'blood-moon':sky([20,3,8],[104,14,18],[34,4,8],[255,70,50],[.42,.25,.30],[74,12,18],sunSize=.10,stars=.7,sun=[-.35,.42,-.85],intensity=.60,fog=.018,halo=.11),
 'sakura':sky([112,170,240],[255,214,226],[196,170,180],[255,232,214],[.70,.68,.76],[250,216,226],sunSize=.05,clouds=.6,cloudCol=[255,238,244],sun=[.5,.62,.6],intensity=.86,fog=.018,halo=.03),
 'space':sky([2,2,8],[8,8,26],[2,2,6],[255,244,230],[.30,.32,.42],[6,6,18],stars=1.5,nebula=1.3,sunSize=.045,sun=[.5,.4,-.6],intensity=1.1,fog=.001,halo=.08),
 'toxic':sky([20,40,18],[126,160,54],[40,58,20],[210,240,120],[.28,.36,.20],[96,128,48],clouds=.7,cloudCol=[92,116,50],intensity=.4,fog=.03,halo=.1,low=.04),
}

def value(v,t,track):
    return float(track(v,t)[0]) if isinstance(v,(list,tuple)) and v and isinstance(v[0],(list,tuple)) else v

def resolve(scene,shot,t,track):
    """Merge look, sky, scene and shot settings at scene frame t."""
    s=dict(scene.get('shader') or {});own=dict(shot.get('shader') or {})
    lookname=own.pop('look',s.pop('look','cinema'));skyname=own.pop('sky',s.pop('sky','day'))
    if lookname not in LOOKS:raise ValueError('Unknown look '+str(lookname))
    if skyname not in SKIES:raise ValueError('Unknown sky '+str(skyname))
    post={**BASE,**LOOKS[lookname]};env=dict(SKIES[skyname])
    for block in (s,own):
        for k,v in block.items():
            v=value(v,t,track)
            if k in ('flash','impact') and k in INDEX:post[k]=v
            elif k in ('sunDir',):env['sun']=v
            elif k in env:env[k]=v
            elif k in INDEX:post[k]=v
            else:raise ValueError('Unknown shader setting '+k)
    return post,env
