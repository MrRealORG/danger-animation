"""HDR film pipeline: dimensions, light volume, creatures, particles, lens and grade.

A scene uses this renderer when `world.dimension` names an entry in
dimensions.REGISTRY, or when it carries a `look` block, and has no 0.3 `shader`
block. Everything else uses world.cpp (0.2 scenes) or director.py (0.3 films).
"""
import ctypes as C,hashlib,math,os,platform,subprocess
from pathlib import Path
import numpy as np
from PIL import Image
import materials,blocks,dimensions,clock8
ROOT=Path(__file__).resolve().parent
# Order and widths mirror struct Env in native/dimensions.cpp.
FIELDS=[('zenith',3),('horizon',3),('nadir',3),('fog',3),('density',1),('base',1),('falloff',1),('fogSun',1),('ambient',3),('skylight',3),('sunDir',3),('sunColor',3),('sunSize',1),('sunGlow',1),('glow',1),('shafts',1),
 ('stars',1),('nebula',1),('nebA',3),('nebB',3),('aurora',1),('auA',3),('auB',3),('clouds',1),('cloudY',1),('cloudColor',3),('moon',1),('moonDir',3),('moonSize',1),('planet',1),('planetDir',3),('planetSize',1),('planetA',3),('planetB',3),
 ('hole',1),('holeDir',3),('holeSize',1),('holeColor',3),('sea',1),('seaTint',3),('seaClarity',1),('submerged',1),('caustics',1),('keyDir',3),('keyColor',3),('rimDir',3),('rimColor',3),('bounce',1),('reach',1),('flash',1),('flashColor',3),('time',1),('steps',1),('gi',1),('mistDensity',1),('mistHeight',1),('volAniso',1),('rainStreak',1)]
POST=[('exposure',1),('bloom',1),('knee',1),('vignette',1),('aberration',1),('grain',1),('saturation',1),('contrast',1),('lift',3),('gamma',3),('gain',3),('whiteout',1),('whiteoutColor',3),('fade',1),('swirl',1),('glitch',1),('shimmer',1),('waveX',1),('waveY',1),('waveR',1),('waveW',1),('waveS',1),('streak',1),('bars',1),('clock',1),('zoom',1),('halation',1),('vibrance',1),('bokehAspect',1),('radialBlur',1),('splitShadow',3),('splitHigh',3)]
UNIT=('sunDir','moonDir','planetDir','holeDir','keyDir','rimDir')
DEFAULT=dict(zenith=[.10,.24,.66],horizon=[.62,.78,.98],nadir=[.3,.36,.42],fog=[.58,.74,.95],density=.0035,base=0,falloff=24,ambient=[.15,.18,.23],skylight=[.40,.52,.70],sunDir=[.49,.72,.57],sunColor=[3.3,2.8,2.1],sunSize=.03,sunGlow=1,clouds=0,cloudY=70,cloudColor=[1.1,1.12,1.18],
 moonDir=[0,1,0],moonSize=.04,planetDir=[0,1,0],planetSize=.1,holeDir=[0,1,0],holeSize=.1,sea=1,seaTint=[.05,.25,.32],seaClarity=.2,keyDir=[-.4,.5,.8],rimDir=[.4,.3,-.8],bounce=.1,reach=5,steps=14,gi=1,
 exposure=1,bloom=.12,knee=1,vignette=.42,aberration=.0010,grain=.010,saturation=1.05,contrast=.15,gamma=[1,1,1],gain=[1,1,1],whiteoutColor=[1,1,1],waveW=.1,flashColor=[1,1,1],mistDensity=0,mistHeight=4.5,volAniso=0,rainStreak=0,halation=0,vibrance=0,bokehAspect=1,radialBlur=0,splitShadow=[0,0,0],splitHigh=[0,0,0])

def wants(p):return p.get('shader') is None and (p['world'].get('dimension') in dimensions.REGISTRY or 'look' in p)
def names(p):
    d=dimensions.REGISTRY.get(p['world'].get('dimension'));return d['blocks'] if d else []
def look(p):
    d=dimensions.REGISTRY.get(p['world'].get('dimension'));out=dict(DEFAULT)
    for k,_ in FIELDS+POST:out.setdefault(k,0)
    out.update(d['env'] if d else {});out.update(p.get('look') or {});return out
def smooth(x):x=min(1.,max(0.,x));return x*x*(3-2*x)
def value(v,f):
    """Plain values pass through. A list of [frame, ...] rows is a smoothstep track."""
    if not (isinstance(v,(list,tuple)) and v and isinstance(v[0],(list,tuple))):return v
    for a,b in zip(v,v[1:]):
        if f<b[0]:
            w=smooth((f-a[0])/(b[0]-a[0]));r=[x+(y-x)*w for x,y in zip(a[1:],b[1:])];return r if len(r)>1 else r[0]
    return v[-1][1:] if len(v[-1])>2 else v[-1][1]
def pack(fields,data,f):
    out=[]
    for k,n in fields:
        v=value(data.get(k,0),f);v=list(v) if n==3 and not np.isscalar(v) else [float(v)]*n
        if k in UNIT:q=math.sqrt(sum(a*a for a in v)) or 1;v=[a/q for a in v]
        out+=v
    return np.array(out,np.float32)

# ------------------------------------------------------------------ native library
def sources():return [ROOT/'native'/'world02.cpp',ROOT/'native'/'dimensions.cpp',ROOT/'native'/'cast.hpp',ROOT/'native'/'cast_trace.inl']
def required():return os.environ.get("DANGER_REQUIRE_GPU")=="1"
def gpu_wanted():return required() or os.environ.get('DANGER_GPU','').strip().lower() in ('1','true','yes','on')
def gpu_library():
    """CUDA build of the same library (native/gpu.cu). None when there is no nvcc or no usable GPU."""
    import shutil,sys
    nvcc=shutil.which('nvcc') or next((p for p in ('/usr/local/cuda/bin/nvcc','/usr/bin/nvcc') if os.path.exists(p)),None)
    if not nvcc:print('[gpu] nvcc not found',file=sys.stderr);return None
    src=ROOT/'native'/'gpu.cu';ver=subprocess.run([nvcc,'--version'],capture_output=True,text=True).stdout
    key=hashlib.sha256(b''.join(s.read_bytes() for s in sources()+[src])+(platform.machine()+ver).encode()).hexdigest()[:12];lib=ROOT/f'dimensions-gpu-{key}.so'
    if not lib.exists():
        temp=lib.with_suffix(f'.{os.getpid()}.tmp')
        base=[nvcc,'-O3','-std=c++17','-use_fast_math','--expt-relaxed-constexpr','-w','-shared','-Xcompiler','-fPIC,-fopenmp,-O3,-ffast-math',str(src),'-o',str(temp),'-lgomp']
        for arch in (['-arch=native'],['-arch=sm_75'],[]):
            r=subprocess.run(base[:1]+arch+base[1:],capture_output=True,text=True)
            if not r.returncode:break
        else:print('[gpu] CUDA build failed\n'+r.stderr[-3000:],file=sys.stderr);return None
        temp.replace(lib)
    try:e=C.CDLL(str(lib))
    except OSError as ex:print(f'[gpu] could not load {lib.name}: {ex}',file=sys.stderr);return None
    e.gpu_name.restype=C.c_char_p
    if not e.gpu_ok():print('[gpu] no CUDA device',file=sys.stderr);return None
    flag=lambda k:os.environ.get(k,'1').strip().lower() not in ('0','false','no','off')
    e.gpu_options.argtypes=[C.c_int,C.c_int];e.gpu_options.restype=None;e.gpu_options(int(flag('DANGER_GPU_BAKE')),int(flag('DANGER_GPU_POST')))
    P,I=C.c_void_p,C.c_int;e.render_hdr_gpu.argtypes=[P,I,P,I,P,I,P,I,I,I,I,P,P,I];e.render_hdr_gpu.restype=I
    e.resolve_t4.argtypes=[P,P,I,I,I]+[C.c_float]*4
    e.resolve_t4.restype=I
    print(f'[gpu] rendering on {e.gpu_name().decode()}',file=sys.stderr);return e
def library(cpu_only=False):
    # Avoid busy-spinning during Python pose generation and small post passes.
    # Explicit OpenMP policy supplied by the user always wins.
    os.environ.setdefault("OMP_WAIT_POLICY","PASSIVE")
    e=gpu_library() if not cpu_only and gpu_wanted() else None
    if e is not None:return bind(e,True)
    if required() and not cpu_only:raise ValueError('CUDA unavailable. Select a GPU runtime with nvcc and check the build log.')
    cpu='';info=Path('/proc/cpuinfo')
    if info.exists():cpu=next((l for l in info.read_text().splitlines() if l.startswith(('flags','Features'))),'')
    key=hashlib.sha256(b''.join(s.read_bytes() for s in sources())+(platform.machine()+cpu).encode()).hexdigest()[:12];lib=ROOT/f'dimensions-{key}.so'
    if not lib.exists():
        temp=lib.with_suffix(f'.{os.getpid()}.tmp');base=['g++','-std=c++17','-fopenmp','-O3','-ffast-math','-shared','-fPIC',str(sources()[1]),'-o',str(temp)]
        if subprocess.run(base[:4]+['-march=native']+base[4:],stderr=subprocess.DEVNULL).returncode:subprocess.run(base,check=True)
        temp.replace(lib)
    return bind(C.CDLL(str(lib)),False)
def bind(e,gpu):
    P,I,F=C.c_void_p,C.c_int,C.c_float
    for name,args in dict(set_env=[P,I],material=[I,P],emission=[I,I,I,I,P],load_grid=[P],read_grid=[P],edit=[P,I],bake=[I,I],generate=[C.c_uint],reset_grid=[I],put_tile=[I,I,I,I,P],surface=[I,I,I,P,P],lights=[I,P],
        render_hdr=[P,I,P,P,P,I,I,I,I,P,P],render_hdr_adaptive=[P,I,P,P,P,I,I,I,I,P,P,F],render_hdr_budget=[P,I,P,P,P,I,I,I,I,P,P,F,P,P],splat=[P,I,P,P,P,I,I,P,P,F,F],bokeh=[P,P,I,I,F,F,F],bokeh_v6=[P,P,I,I,F,F,F,F],finish=[P,P,I,I,P,P],probe=[F,F,F,P]).items():
        fn=getattr(e,name);fn.argtypes=args;fn.restype=None
    e.query.argtypes=[I]*3;e.query.restype=I
    e.raycast_solid.argtypes=[F]*7;e.raycast_solid.restype=F
    if e.env_size()!=sum(n for _,n in FIELDS) or e.post_size()!=sum(n for _,n in POST):raise RuntimeError('Environment layout mismatch between hdr.py and native/dimensions.cpp')
    e.gpu=gpu;return e

class Handle:
    """Loaded world plus the native library. Mirrors the attributes danger.seek_world expects."""
    def __init__(h,p,base,events,sweeps=26):
        h.lib=library();h.p=p;h.look=look(p);h.fresh=False;h.sun=None;h.sweeps=sweeps;w=p['world'];dim=w.get('dimension','valley');h.names=p['_names'];tiles=p.get('_tiles') or {}
        spec=dimensions.REGISTRY[dim]['spec'] if dim in dimensions.REGISTRY else {}
        if dim in dimensions.REGISTRY:
            b=dimensions.World(w.get('seed',7),h.names);dimensions.REGISTRY[dim]['build'](b);h.grid=np.ascontiguousarray(b.g);h.lib.load_grid(h.grid.ctypes.data)
        else:h.lib.generate(w.get('seed',7));h.lib.reset_grid({'valley':0,'flat':1,'void':2,'cavern':3}[dim]);h.grid=None
        h._tiles(tiles);over=blocks.emissive(p['_packpath'],h.names) if p.get('_packpath') else {};blocks.bind(h.lib,h.names,tiles,over,spec|{k:v for k,v in (w.get('materials') or {}).items()})
        if len(base):h.apply(base)
        if h.grid is None:
            g=np.empty((224,224,72),np.uint16);h.lib.read_grid(g.ctypes.data);h.lib.load_grid(g.ctypes.data)
        # No contribution from the volume if the entire unchanging shot setup
        # has zero GI, sky, sun, flash and air scattering. Keep dynamic scenes
        # on the original bake path, including any possible lightning triggers.
        h.direct_only = (not h.lib.gpu and not events and "v7" not in p and dim not in dimensions.REGISTRY
            and not any(p.get(k) for k in ("particles","ambience","emitters","_emit","weather","grade","ghost","cfx","creatures"))
            and not any(sh.get("look") or sh.get("grade") for sh in p["shots"])
            and all(np.asarray(h.look[k]).ndim<=1 and not np.any(np.asarray(h.look[k])) for k in ("sunColor","gi","skylight","flash","rainStreak","shafts","glow")))
        h.queue=events;h.cursor=0;h.restore={pos:h.lib.query(*pos) for _,ch in events for *xyz,k in ch for pos in [tuple(xyz)]}
    def _tiles(h,tiles):
        h.tiles=tiles
        for i,n in enumerate(h.names):
            for j,key in enumerate(materials.faces(n)):
                if key in tiles:im=tiles[key][0];h.lib.put_tile(i,j,im.shape[1],im.shape[0]//im.shape[1],im.ctypes.data)
        if 'grass_block_side_overlay' in tiles:im=tiles['grass_block_side_overlay'][0];h.lib.put_tile(1,3,im.shape[1],1,im.ctypes.data)
    def apply(h,entries):
        if len(entries):d=np.ascontiguousarray(entries,np.int32);h.lib.edit(d.ctypes.data,len(d));h.fresh=False
    def query(h,x,y,z):return h.lib.query(x,y,z)
    def seek(h,f):
        if h.cursor and h.queue[h.cursor-1][0]>f:h.apply([(*pos,k) for pos,k in h.restore.items()]);h.cursor=0
        while h.cursor<len(h.queue) and h.queue[h.cursor][0]<=f:h.apply(h.queue[h.cursor][1]);h.cursor+=1
    def light(h,env,sun):
        """Rebake the light volume after edits or when the sun has moved noticeably."""
        h.lib.set_env(env.ctypes.data,len(env));moved=h.sun is None or np.abs(sun-h.sun).max()>.012
        if h.direct_only:
            return
        if not h.fresh or moved:h.lib.bake(h.sweeps if h.sun is None else 8,h.sun is not None);h.fresh=True;h.sun=sun

# ------------------------------------------------------------------ camera
def noise1(t,seed):
    i=math.floor(t);k=t-i;k=k*k*(3-2*k);r=lambda n:math.sin(n*127.1+seed*311.7)*43758.5453%1*2-1;return r(i)*(1-k)+r(i+1)*k
def camera(p,shot,f,h=None):
    v=p.get('_v7')
    if v is None:cam,roll=camera6(p,shot,f,h)
    else:
        import camera7
        cam,roll=camera7.resolve(p,shot,f,h,lambda:camera6(p,shot,f,h))
    k=p.get('_fovscale',1)
    if k!=1:cam=np.array(cam,float);cam[6]=math.degrees(2*math.atan(math.tan(math.radians(cam[6])/2)*k))
    return cam,roll
def camera6(p,shot,f,h=None):
    """from/to, a Catmull-Rom `path`, or an `orbit`. Adds v6.0 collision avoidance, follow, handheld drift, shake hits and roll."""
    import animations
    a,b=shot['range'];u=(f-a)/max(b-a,1e-6);u=animations.EASE[shot.get('ease','smooth')](u);roll=0.
    if 'camera' in shot:
        import camera5
        cam,roll=camera5.resolve(p,shot,f,h=h)
    elif 'orbit' in shot:
        o=shot['orbit'];c=o['center'];at=lambda k,d:(lambda v:v if np.isscalar(v) else v[0]+(v[1]-v[0])*u)(o.get(k,d));t=math.radians(at('angle',[0,40]));r=at('radius',8);cam=[c[0]+r*math.sin(t),c[1]+at('height',2),c[2]+r*math.cos(t),*c,at('fov',50)]
    elif 'path' in shot:
        k=np.array([list(v)+[0]*(8-len(v)) for v in shot['path']],float);n=len(k)-1;x=min(u*n,n-1e-6);i=int(x);t=x-i;q=[k[max(0,min(n,j))] for j in (i-1,i,i+1,i+2)]
        cam=.5*((2*q[1])+(-q[0]+q[2])*t+(2*q[0]-5*q[1]+4*q[2]-q[3])*t*t+(-q[0]+3*q[1]-3*q[2]+q[3])*t**3);roll=cam[7];cam=list(cam[:7])
    else:cam=[x+(y-x)*u for x,y in zip(shot['from'],shot['to'])]
    cam=np.array(cam,float);roll+=value(shot.get('roll',0),f)
    if shot.get('follow'):
        actor=next(v for v in p['actors'] if v['name']==shot['follow']);cam[:3]+=(d:=animations.where(actor,f));cam[3:6]+=d
    t=f/p['fps'];h=shot.get('handheld',.0)
    if h:cam[3:6]+=[noise1(t*1.1,1)*h,noise1(t*1.3,2)*h*.7,noise1(t*.9,3)*h];cam[:3]+=[noise1(t*.8,4)*h*.6,noise1(t*.7,5)*h*.4,noise1(t*.9,6)*h*.5];roll+=noise1(t*.7,7)*h*6
    for hit in shot.get('shake',[]):
        d=(f-hit['frame'])/p['fps']
        if d>=0:
            s=hit.get('strength',.3)*math.exp(-d*hit.get('decay',4))
            if s>.002:cam[3:6]+=[noise1(d*19,11)*s,noise1(d*23,12)*s,noise1(d*17,13)*s];roll+=noise1(d*15,14)*s*14;cam[6]+=noise1(d*13,15)*s*5
    return cam,roll

# ------------------------------------------------------------------ frame
def screen(cam,W,H,at):
    f=cam[3:6]-cam[:3];f=f/np.linalg.norm(f);r=np.cross(f,[0,1,0]);r/=np.linalg.norm(r);u=np.cross(r,f);d=np.asarray(at,float)-cam[:3];z=d@f
    if z<.2:return None
    k=H/(2*math.tan(math.radians(cam[6])/2))/z;return d@r*k/W,-(d@u)*k/H,z
def transition(shot,f,post):
    a,b=shot['range']
    for side,name in (('in',shot.get('in')),('out',shot.get('out'))):
        if not name:continue
        name,n=(name,6) if isinstance(name,str) else (name[0],name[1]);w=1-(f-a)/n if side=='in' else 1-(b-f)/n
        if w<=0:continue
        w=w*w*(3-2*w)
        if name=='fade':post['fade']=max(post['fade'],w)
        elif name=='flash':post['whiteout']+=2.6*w*w;post['zoom']+=w*.5
        elif name=='rift':post['swirl']+=w*1.1;post['whiteout']+=1.9*w**3;post['whiteoutColor']=[1.0,.42,1.5];post['zoom']+=w*.8
        elif name=='glitch':post['glitch']+=w
        elif name=='zoom':post['zoom']+=w*2.2;post['whiteout']+=.5*w**3
def trace(e,rig,pixels,glow,view,W,H,spp,first,hdr,z,batch=0,adaptive=False):
    """Primary image. Supports CUDA GPU or v6.0 2-pass adaptive CPU supersampling."""
    g=glow.ctypes.data if glow is not None else None
    if getattr(e,'gpu',False):
        if e.render_hdr_gpu(rig.ctypes.data,len(rig),pixels.ctypes.data,pixels.nbytes,g,glow.nbytes if glow is not None else 0,view.ctypes.data,W,H,spp,first,hdr.ctypes.data,z.ctypes.data if not batch or batch&1 else None,batch):return
        if required():raise ValueError('CUDA trace failed. Check GPU memory and the device log.')
        import sys;print('[gpu] device error, continuing on the CPU',file=sys.stderr);e.gpu=False
    if adaptive == 'blood' and spp>1 and clock8.cinema:
        e.render_hdr_budget(rig.ctypes.data,len(rig),pixels.ctypes.data,g,view.ctypes.data,W,H,spp,first,
                            hdr.ctypes.data,z.ctypes.data,0.065,C.cast(clock8.lib.danger_budget,C.c_void_p),
                            C.cast(clock8.lib.danger_tiles,C.c_void_p) if clock8.turbo else None)
    elif adaptive and spp>1:
        e.render_hdr_adaptive(rig.ctypes.data,len(rig),pixels.ctypes.data,g,view.ctypes.data,W,H,spp,first,hdr.ctypes.data,z.ctypes.data,0.065)
    else:
        e.render_hdr(rig.ctypes.data,len(rig),pixels.ctypes.data,g,view.ctypes.data,W,H,spp,first,hdr.ctypes.data,z.ctypes.data)
def device_lens(p):
    # These three effects need host HDR and depth before the lens stage.
    r=p['render']
    return (required() and os.environ.get('DANGER_T4')=='1'
            and not (r.get('denoise') or r.get('contact') or p.get('ghost')))

def evaluate(p,pixels,h,frame,extra=None):
    """Render one v6.0 graded frame with collision-avoiding camera, 2-bone IK, volumetric atmosphere,
    anamorphic bokeh, CineGlow 6.0 & CelForge 6.0 shaders, and adaptive supersampling."""
    import animations,creatures,particles,performance,camera5,cfx,shaders6
    r=p['render'];W,H,N=r['width'],r['height'],r['samples'];ratio=p['fps']/r.get('fps',p['fps']);center=(frame+.5)*ratio;e=h.lib;v7=p.get('_v7')
    if v7 is not None:
        import camera7,fx7
        center=v7.scene_time(center)
    shot=next((s for s in p['shots'] if s['range'][0]<=center<s['range'][1]),p['shots'][-1]);t0,t1=shot['range']
    data=dict(h.look)
    grade_name=shot.get('grade',p.get('grade'))
    if grade_name:data=shaders6.apply_grade(data,grade_name)
    data.update(shot.get('look') or {})
    if v7 is not None:data.update({k[5:]:(x if np.isscalar(x:=v7.value(k,center,value(data.get(k[5:],0),center))) else [float(q) for q in x]) for k in v7.tracks if k.startswith('look.')})
    hdr=np.zeros((H,W,3),np.float32);depth=np.empty((H,W),np.float32);order=sorted(range(N),key=lambda i:abs((i+.5)/N-.5));keep=None
    adaptive=r.get('adaptive',False)
    defer=device_lens(p)
    for n,i in enumerate(order):
        f=center+((i+.5)/N-.5)*r['shutter']/360*ratio if v7 is None else fx7.skip_time(v7,v7.scene_time((frame+.5)*ratio+((i+.5)/N-.5)*r['shutter']/360*ratio));f=max(t0,min(t1-1e-6,f));f=camera5.retime(shot,f);h.seek(f);cam,roll=camera(p,shot,f,h=h);ctx=particles.Context(p,h,f,cam)
        env=pack(FIELDS,data|dict(time=f/p['fps'],flash=value(data['flash'],f)+ctx.flash),f);sun=pack([('sunDir',3),('sunColor',3)],data,f);h.light(env,sun)
        import cast_rigs
        cast_rigs.bind(e,p,f,camera5.hidden(shot))
        rows,lamps=animations.stage(p,pixels,f,e,camera5.hidden(shot))
        if p.get('fractures'):rows+=cfx.debris(p,f,h=h)
        rows+=creatures.stage(p,f,len(rows));lamps=np.array(lamps+ctx.lamps,np.float32).reshape(-1,7);e.lights(len(lamps),lamps.ctypes.data)
        # Studio material controls are appended after all rig and prop rows.
        rig=np.array(rows,np.float32).reshape(-1,36);focus=camera5.focus_distance(p,shot,cam,f)
        if p.get("studio10"):
            import studio10
            studio10.materials(rig,p)
        if v7 is not None:focus=camera7.focus(v7,p,f,focus,h,cam)
        view=np.array([*cam,roll,0,focus,(i+.5)/N,((i*7+3)%N+.5)/N],np.float32);glow=p.get('_glow');z=depth if not n else np.empty((H,W),np.float32)
        batch=(4 | int(n==0) | (2 if n==N-1 else 0)) if required() else 0
        if defer:batch |= 8
        trace(e,rig,pixels,glow,view,W,H,r['spatial'],i*r['spatial'],hdr,z,batch,adaptive=adaptive)
        if not n:keep=(f,cam,view,focus,rig,roll)
    if not defer:hdr/=N
    f,cam,view,focus,rig,roll=keep;blur=value(shot.get('blur',0),f)
    if v7 is not None:blur=v7.value('camera.aperture',f,blur)
    if r.get('denoise') or r.get('contact'):
        hdr=clock8.finish(hdr,depth,r.get('denoise',0),r.get('contact',0))
    if p.get('ghost'):
        import ghostfilm
        ghostfilm.edge_light(hdr,depth,f,focus)
    if p.get('studio9') and 'blur' not in shot and (v7 is None or 'camera.aperture' not in v7.tracks):
        blur=.008
    aspect=float(value(shot.get('bokehAspect',data.get('bokehAspect',1.0)),f)) if blur else 1.
    if defer:
        if not e.resolve_t4(hdr.ctypes.data,depth.ctypes.data,W,H,N,focus,blur,.022,aspect):
            raise RuntimeError('CUDA lens resolve failed')
    elif blur:
        e.bokeh_v6(hdr.ctypes.data,depth.ctypes.data,W,H,focus,blur,.022,aspect)
    sprites=particles.collect(p,h,f,cam,shot,r['shutter']/360*ratio/p['fps'])
    if p.get('titles'):import titles
    if len(sprites):a,s=particles.atlas();e.splat(sprites.ctypes.data,len(sprites),a.ctypes.data,s.ctypes.data,view.ctypes.data,W,H,hdr.ctypes.data,depth.ctypes.data,focus,blur*.8)
    post={k:value(data.get(k,0),f) for k,_ in POST};post['clock']=f/p['fps'];transition(p.get('_cut') or shot,f,post)
    for t in p.get('titles',[]):titles.draw(hdr,t,f,post)
    for w in p.get('warps',[])+particles.warps(p,f):
        d=(f-w['frame'])/p['fps'];life=w.get('life',.7);q=screen(cam,W,H,w['at'])
        if 0<=d<life and q:post.update(waveX=q[0],waveY=q[1],waveR=w.get('speed',6)*d*(H/(2*math.tan(math.radians(cam[6])/2)))/q[2]/H,waveW=.05+.10*d/life,waveS=w.get('strength',.05)*(1-d/life)**1.5)
    if p.get('cfx'):cfx.composite(p,f,hdr,depth,view,rig,post,e)
    # Shader 1: CineGlow 6.0 (operates natively in linear HDR + depth space!)
    cg=shot.get('cineglow',p.get('cineglow',0))
    if cg:shaders6.apply_cineglow(hdr,depth,cg,f/p['fps'])
    if extra:post.update(extra)
    if p.get("studio9"):clock8.studio(hdr)
    if p.get("studio10"):
        import studio10
        hdr=studio10.film(hdr,p.get("film10",.78))
    out=np.empty((H,W,3),np.uint8);q=pack(POST,post,f);e.finish(hdr.ctypes.data,depth.ctypes.data,W,H,q.ctypes.data,out.ctypes.data)
    im=Image.fromarray(out)
    # Shader 2: CelForge 6.0 (stylized depth+luma outline, cel quantization & hatch shader!)
    cf=shot.get('celforge',p.get('celforge',0))
    if cf:im=shaders6.apply_celforge(im,depth,cf,f/p['fps'])
    if v7 is not None and v7.events and not p.get('_nofx'):im=fx7.composite(p,v7,shot,v7.scene_time(frame*ratio),im,dict(depth=depth,rig=rig,view=view,cam=cam,roll=roll,e=e,f=f,hidden=camera5.hidden(shot),pixels=pixels,h=h))
    return im
