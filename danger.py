"""Danger Animation | standalone command-line voxel cinematography.

Three renderers share one command line. 0.2 scenes use world.cpp. Scenes with a
`shader` block are 0.3 films, driven by director.py and the effects unit fx.cpp.
hdr.py takes over for scenes with a `look` block or a named dimension: dimensions,
clips, creatures and particles.
"""
import argparse, bisect, ctypes as C, hashlib, json, math, os, platform, queue, shutil, subprocess, sys, threading, time
from pathlib import Path
import numpy as np
import clips,director,effects,materials,performance,rigs,shaders,stages,hdr,dimensions
from PIL import Image, ImageFilter
from math import sin,cos,radians,pi
ROOT=Path(__file__).resolve().parent
VERSION='7.0'
NATIVE=('world.cpp','fx.cpp')
MODULES=('danger.py','night_tape.py','director.py','clips.py','rigs.py','effects.py','shaders.py','stages.py','materials.py','performance.py')
FILM=('timeline7.py','properties7.py','engine7.py','rig7.py','face7.py','camera7.py','objects7.py','fx7.py','compile7.py','ghostfilm.py','ik6.py','shaders6.py','presets6.py','micro6.py','camera5.py','courtyard.py','cfx.py','native/gpu.cu','native/cast_trace.inl','face_decals.py','cast_rigs.py','native/cast.hpp','animations_plus.py','particles_plus.py','items_plus.py','dimensions_plus.py','creature_bridge.py','native/creatures.mjs','hdr.py','blocks.py','dimensions.py','animations.py','creatures.py','particles.py','native/world02.cpp','native/dimensions.cpp')
MATERIALS=materials.BASE
def check(ok,msg):
    if not ok:raise ValueError(msg)
def emit(**data):print(json.dumps(data),flush=True)
def smooth(x):
    u=max(0,min(1,x));return u*u*(3-2*u)
def track(keys,t,step=False):
    for (t0,*a),(t1,*b) in zip(keys,keys[1:]):
        if t<t1:
            w=0 if step else smooth((t-t0)/(t1-t0))
            return np.array(a)+(np.array(b)-a)*w
    return np.array(keys[-1][1:])
def rotation(x=0,y=0,z=0):
    return np.array([[cos(y),0,sin(y)],[0,1,0],[-sin(y),0,cos(y)]])@np.array([[cos(z),-sin(z),0],[sin(z),cos(z),0],[0,0,1]])@np.array([[1,0,0],[0,cos(x),-sin(x)],[0,sin(x),cos(x)]])
def pose(a,idx,f):
    def val(key):return track(a.get(key,[[0,0]]),f)[0]
    w=val('walk');swing=sin(f*2*pi/19)*w;wave=val('wave');arm=3 if a['arms']=='slim' else 4
    tilt=rotation(y=radians(val('bodyYaw')))
    scale=a.get('scale',1)/16
    root=track(a['position'],f)+[0,(.75*cos(swing)+.125*abs(sin(swing))-.75),0]
    eye=a.get('eyes',{});gaze=track(eye.get('gaze',[[0,0]]),f,True)[0]
    blink=any(0<=f-t<2.2 for t in eye.get('blinks',[]))
    pieces=[]
    def bone(key):
        return rotation(*np.radians(track(a.get('bones',{}).get(key,[[0,0,0,0]]),f)))
    mouth=track(a.get('mouth',[[0,0]]),f,True)[0]
    def part(pivot,offset,dims,rot,base,coat,head=False,mirror=False):
        center=root+tilt@(pivot+rot@offset)*scale
        for k,uv in enumerate((base,coat)):
            if k and (not uv or not a.get('layer',True)):continue
            half=(np.array(dims)/2+((.5 if head else .25) if k else 0))*scale
            pieces.append([*center,*half,*(tilt@rot).T.ravel(),*uv,*dims,k,head and not k,eye.get('x',9),eye.get('y',12),eye.get('height',0),gaze,blink,mirror,idx,mouth])
    old=a['_legacy']
    part([0,12,0],[0,6,0],[8,12,4],rotation(),[16,16],None if old else [16,32])
    part([0,24,0],[0,4,0],[8,8,8],rotation(radians(val('headPitch')),radians(val('headYaw'))),[0,0],[32,0],True)
    for s in [-1,1]:
        left=s==1 and not old
        part([2*s,12,0],[0,-6,0],[4,12,4],rotation(s*swing)@bone("leftLeg" if s==1 else "rightLeg"),[16,48] if left else [0,16],None if old else [0,48] if left else [0,32],mirror=s==1 and old)
        lift=s*(.071+.032*cos(f*.13))
        if s==-1:lift-=wave*(2.29+.33*sin((f-103)*.41))
        part([s*(4+arm/2),22,0],[0,-4,0],[arm,12,4],rotation(-s*swing*.94+.03*sin(.13*f),0,lift)@bone("leftArm" if s==1 else "rightArm"),[32,48] if left else [40,16],None if old else [48,48] if left else [40,32],mirror=s==1 and old)
    return pieces
def relocate(p,old,new):
    def rebase(obj,key):
        if key in obj:obj[key]=os.path.relpath(old/obj[key],new)
    rebase(p,'pack')
    for actor in p['actors']:
        rebase(actor,'skin');rebase(actor.get('eyes',{}),'palette')
        for d in actor.get('decals',[]):rebase(d,'texture')
    def move_cast(entries):
        for entry in entries:
            rebase(entry,'texture')
            for frame in entry.get('textures',[]):frame[1]=os.path.relpath(old/frame[1],new)
            move_cast(entry.get('attachments',[]))
    move_cast(p.get('cast',[]))
    for obj in p.get('props',[])+p.get('bursts',[]):
        for key in ['texture','definition','model']:rebase(obj,key)
def palette(p):
    names=list(MATERIALS)+[n for n in hdr.names(p) if n not in MATERIALS]
    stage=p['world'].get('stage')
    if stage:names+=[k for k in stages.build(stage,p['world']['seed'])[0] if k not in names]
    names+=[k for k in dict.fromkeys(director.names(p)) if k not in names]
    for entry in p['world'].get('edits',[])+[op for op in p['world'].get('operations',[]) if op.get('op') in ['place','fill']]:
        mat=entry['block'] if isinstance(entry,dict) else entry[3]
        if mat not in names:names.append(mat)
    check(len(names)<=2048,'Too many materials')
    p['_names']=names
    return names
def glow_layer(actors,pixels):
    """Skin texels close to `glow.match` become light sources in the HDR renderer."""
    out=np.zeros((len(pixels),64,64,4),np.uint8)
    for a,tex,g in zip(actors,pixels,out):
        spec=a.get('glow')
        if not spec:continue
        near=np.abs(tex[:,:,:3].astype(int)-np.array(spec['match'])).max(2)<=spec.get('tolerance',40)
        g[near&(tex[:,:,3]>99)]=[*[int(v) for v in spec.get('color',spec['match'])],int(min(1,spec.get('strength',.4)/6)*255)]
    return np.ascontiguousarray(out)
def readscene(path,override=None):
    import compile7
    p=compile7.load(path)
    if p.get('format')=='danger.micro.6':
        import micro6
        p=micro6.compile_scene(p)
    check(p.get('format')=='danger.scene.1','Wrong project format')
    p.setdefault('actors',[])
    if any('character' in a for a in p['actors']):
        import cfx
        p['actors']=[cfx.character(a,ROOT) for a in p['actors']]
    if 'v7' in p:p.setdefault('look',{})
    film=hdr.wants(p);modern=p.get('shader') is not None
    if film:
        p.setdefault('light',{'sun':[.4,.8,.4]});p.setdefault('pack',os.path.relpath(ROOT/'packs'/'Fidelity-104.zip',path.resolve().parent))
        p.setdefault('render',{'width':1280,'height':720,'samples':2,'shutter':180,'spatial':1})
    if modern:p.setdefault('light',{});p.setdefault('render',{});p['render']={**dict(width=1280,height=720,samples=2,shutter=180,spatial=1),**p['render']};p.setdefault('world',{});p['world'].setdefault('seed',1)
    check(1<=p['fps']<=120 and len(p['actors'])<=64 and (p['actors'] or p.get('creatures') or p.get('cast') or modern),'Invalid frame rate or actor count')
    end=0
    if override and not p['actors']:
        compatible={'alex','steve','female','baby_steve','baby_alex','Alex2'}
        actor=next((c for c in p.get('cast',[]) if c['rig'] in compatible),None)
        check(actor is not None,'--skin requires a player actor or a compatible player cast rig')
        with Image.open(override) as skin:
            check(skin.format=='PNG' and skin.size==(64,64),'Cast skin must be a 64x64 PNG')
        actor['texture']=str(Path(override).resolve())
        actor.pop('textures',None)
        for child in actor.get('attachments',[]):
            if child.get('rig')=='roblox' and not child.get('fullFace'):
                # Keep the mouth below the low eye row of custom player skins.
                child.setdefault('scale',.39)
                child.setdefault('position',[[0,0,14.83,2.84]])
    if film:
        import cfx
        cfx.prepare(p)
    elif p.get('cfx') or p.get('fractures'):
        raise ValueError('Character effects and fractures require HDR')
    for shot in p['shots']:
        lo,hi=shot['range'];check(lo==end and isinstance(hi,int) and hi>lo,'Shots must cover consecutive frames');end=hi
        if 'camera' in shot or 'timeCurve' in shot:
            import camera5
            check(film,'Camera rigs and speed curves need an HDR scene')
            camera5.retime(shot,lo)
            if 'camera' in shot:
                camera5.resolve(p,shot,lo)
                continue
        if (film or modern) and ('orbit' in shot or 'path' in shot):continue
        for key in ['from','to']:
            v=shot[key];check(len(v)==7 and 5<=v[-1]<=140 and (v[0]!=v[3] or v[2]!=v[5]),'Invalid camera')
    check(end>0,'Empty timeline')
    pixels=[]
    for i,a in enumerate(p['actors']):
        src=override if i==0 and override else path.parent/a['skin']
        im=Image.open(src);check(im.format=='PNG' and im.size in [(64,32),(64,64)],'Expected a 64×64 or 64×32 PNG')
        im=im.convert('RGBA');a['_legacy']=im.height==32
        if override and i==0:
            a['arms']='slim' if im.height==64 and im.getpixel((54,20))[3]==0 and im.getpixel((55,31))[3]==0 else 'classic'
            a.pop('eyes',None);a.pop('mouth',None);a.pop('decals',None)
        a.setdefault('arms','classic');check(a['arms'] in ['classic','slim'] and 0<a.get('scale',1)<=10,'Check arm type or scale')
        if a['_legacy']:a['arms']='classic'
        tex=np.zeros((64,64,4),np.uint8);tex[:im.height]=np.asarray(im);pixels.append(tex)
        for key in ['position','walk','bodyYaw','headYaw','headPitch','wave']:
            if key not in a:continue
            keys=a[key];check(len(keys)>0 and all(len(v)==(4 if key=='position' else 2) for v in keys) and all(x[0]<y[0] for x,y in zip(keys,keys[1:])),f'Bad track {key}')
        if modern:
            for c in a.get('clips',[]):check(c.get('clip') in clips.NAMES,'Unknown clip '+str(c.get('clip')))
            for g in a.get('gear',[]):check((g if isinstance(g,str) else g.get('kind')) in rigs.GEAR,'Unknown gear '+str(g))
        eye=a.get('eyes',{})
        check(eye.get('height',0) in [0,1,2,3] and 8<=eye.get('y',12)<=15 and 8<=eye.get('x',9)<=10,'Eye region invalid')
    if modern:
        for c in p.get('creatures',[]):check(c.get('rig') in rigs.CREATURES,'Unknown creature '+str(c.get('rig')))
        for fx in p.get('particles',[]):check(not fx.get('preset') or fx['preset'] in effects.PRESETS,'Unknown particle preset '+str(fx.get('preset')))
    palette(p)
    if film:p['_glow']=glow_layer(p['actors'],pixels)
    if p.get('pack'):p['_packpath']=str(path.parent/p['pack'])
    p['_media']=performance.prepare(p,path.parent)
    if p.get('cast'):
        import cast_rigs
        check(film,'Cast requires a named HDR dimension')
        cast_rigs.prepare(p,path.parent)
    pixels=np.ascontiguousarray(pixels) if pixels else np.zeros((1,64,64,4),np.uint8)
    if 'v7' in p:
        check(film,'v7 needs the HDR renderer: remove the 0.3 shader block')
        import engine7,fx7
        fx7.prepare(engine7.attach(p,pixels,path.parent))
    return p,pixels,end
def build_native():
    # -march=native ties the library to this processor, so the name includes its feature set.
    cpu=platform.machine()
    try:cpu+=next(l for l in Path('/proc/cpuinfo').read_text().splitlines() if l.startswith(('flags','Features')))
    except (OSError,StopIteration):pass
    lib=ROOT/('world-'+hashlib.sha256(b''.join((ROOT/f).read_bytes() for f in NATIVE)+cpu.encode()).hexdigest()[:12]+'.so')
    if not lib.exists():
        temp=lib.with_suffix(f'.{os.getpid()}.tmp');base=['g++','-std=c++17','-fopenmp','-O3','-ffast-math','-shared','-fPIC',*[str(ROOT/f) for f in NATIVE],'-o',str(temp)]
        if subprocess.run(base+['-march=native'],stderr=subprocess.DEVNULL).returncode:subprocess.run(base,check=True)
        temp.replace(lib)
    return lib
def engine(p):
    if hdr.wants(p):
        if '_tiles' not in p:p['_tiles'],_=materials.load_pack(p['_packpath'],p['_names'],True)
        return hdr.Handle(p,*timeline(p))
    lib=build_native()
    if '_tiles' not in p and p.get('pack'):
        p['_tiles'],_=materials.load_pack(p['_packpath'],p['_names'],True)
    e=C.CDLL(str(lib))
    e.generate.argtypes=[C.c_uint];e.generate.restype=None
    e.patch.argtypes=[C.c_void_p,C.c_int];e.patch.restype=None
    e.paint.argtypes=[C.c_void_p,C.c_int,C.c_void_p,C.c_void_p,C.c_int,C.c_int,C.c_int,C.c_void_p,C.c_void_p];e.paint.restype=None
    performance.bind(e);director.bind(e)
    e.reset_grid.argtypes=[C.c_int];e.reset_grid.restype=None
    e.query.argtypes=[C.c_int]*3;e.query.restype=C.c_int
    e.generate(p['world']['seed'])
    materials.bind(e,p)
    if p.get('shader') is not None:
        glow={**stages.GLOW,**p['world'].get('glow',{})};gloss={**stages.GLOSS,**p['world'].get('gloss',{})}
        if p['world'].get('stage'):glow={**glow,**stages.build(p['world']['stage'],p['world']['seed'])[2],**p['world'].get('glow',{})}
        for i,name in enumerate(p['_names']):e.material(i,glow.get(name,0),gloss.get(name,0))
    e.reset_grid({'valley':0,'flat':1,'void':2,'cavern':3}[p['world'].get('dimension','valley')])
    base,events=timeline(p)
    if p['world'].get('stage'):
        local,cells,_=stages.build(p['world']['stage'],p['world']['seed']);cells=cells.copy();cells[:,3]=np.array([p['_names'].index(k) for k in local])[cells[:,3]];apply(e,cells)
    apply(e,base)
    e.queue=events
    e.cursor=0
    e.restore={pos:e.query(*pos) for _,changes in events for *xyz,k in changes for pos in [tuple(xyz)]}
    return e

def apply(e,entries):
    if not len(entries):return
    data=np.ascontiguousarray(entries,dtype=np.int32)
    check(data.shape==(len(entries),4),'Expected Nx4 voxel array')
    e.patch(data.ctypes.data,len(data))

def timeline(p):
    from itertools import product
    world=p['world']
    check(world.get('dimension','valley') in ('valley','flat','void','cavern',*dimensions.REGISTRY),'Unknown dimension')
    base=[];events=[];names=p.get('_names') or palette(p)
    def expand(xyz,end,mat):
        check(mat in names,'Unknown material '+str(mat))
        check(len(xyz)==len(end)==3,'Expected three coordinates')
        for pt in (xyz,end):
            check(all(type(k)==int for k in pt) and -112<=pt[0]<112 and -16<=pt[1]<56 and -112<=pt[2]<112,'Edit outside world')
        mid=names.index(mat)
        return [[*pos,mid] for pos in product(*(range(min(a,b),max(a,b)+1) for a,b in zip(xyz,end)))]
    for x,y,z,mat in world.get('edits',[]):base+=expand([x,y,z],[x,y,z],mat)
    for entry in world.get('operations',[]):
        kind=entry['op'];xyz=entry['at'];frame=entry.get('frame')
        check(kind in ('place','break','fill','clear'),'Unknown operation '+kind)
        changes=expand(xyz,entry['to'] if kind in ('fill','clear') else xyz,'air' if kind in ('clear','break') else entry['block'])
        if frame is None:base.extend(changes)
        else:
            check(isinstance(frame,(int,float)) and 0<=frame<p['shots'][-1]['range'][1],'Invalid edit time')
            events.append((frame,changes))
    return base,sorted(events,key=lambda v:v[0])

def seek_world(e,f):
    # Rebuild only the cells touched by animation when seeking backwards.
    if isinstance(e,hdr.Handle):return e.seek(f)
    if e.cursor and e.queue[e.cursor-1][0]>f:
        apply(e,[(*pos,k) for pos,k in e.restore.items()])
        e.cursor=0
    while e.cursor<len(e.queue) and e.queue[e.cursor][0]<=f:
        apply(e,e.queue[e.cursor][1]);e.cursor+=1
def evaluate(p,pixels,e,frame):
    image=render_base(p,pixels,e,frame)
    if not isinstance(e,hdr.Handle) and ('celforge' in p or any('celforge' in shot for shot in p['shots'])):
        import shaders6
        seconds=(frame+.5)/p['render'].get('fps',p['fps'])
        shot=next((s for s in p['shots'] if seconds*p['fps']<s['range'][1]),p['shots'][-1])
        image=shaders6.apply_celforge(image,None,shot.get('celforge',p.get('celforge',0)),seconds)
    if p.get('ghost'):
        import ghostfilm
        t=frame*p['fps']/p['render'].get('fps',p['fps']);v=p.get('_v7');image=ghostfilm.finish(image,v.scene_time(t) if v else t,v is not None)
    if 'nightTape' in p or any('nightTape' in shot for shot in p['shots']):
        import night_tape
        seconds=(frame+.5)/p['render'].get('fps',p['fps'])
        shot=next((s for s in p['shots'] if seconds*p['fps']<s['range'][1]),p['shots'][-1])
        return night_tape.apply(image,shot.get('nightTape',p.get('nightTape',0)),seconds)
    if p.get("cola"):
        from cola_edit import edit
        image=edit(image,frame*p["fps"]/p["render"].get("fps",p["fps"]))
    return image

def render_base(p,pixels,e,frame):
    if isinstance(e,hdr.Handle):return hdr.evaluate(p,pixels,e,frame)
    if p.get('shader') is not None:return director.evaluate(p,pixels,e,frame,seek_world,pose,track,rotation)
    e.environment(None,0)
    r=p['render'];W,H,N=r['width'],r['height'],r['samples']
    output_fps=r.get('fps',p['fps'])
    ratio=p['fps']/output_fps
    center=(frame+.5)*ratio
    shot=next((s for s in p['shots'] if s['range'][0]<=center<s['range'][1]),p['shots'][-1])
    l=p['light'];out=director.scratch(e,'out',(H,W,3));out[:]=0
    depth=director.scratch(e,'depth',(H,W)) if p.get('bursts') or shot.get('defocus') else None
    for i in range(N):
        t0,t1=shot['range']
        f=max(t0,min(t1-1e-6,center+((i+.5)/N-.5)*r['shutter']/360*ratio))
        t=smooth((f-t0)/(t1-t0))
        seek_world(e,f)
        cam=[a+(b-a)*t for a,b in zip(shot['from'],shot['to'])]
        u=(i+.5)/N;v=((i*max(1,N-1))%N+.5)/N
        if N==3:v=[.5,.833333,.166667][i]
        sun=np.array(l['sun'])+l.get('softness',0)*np.array([u-.5,0,v-.5])
        data=np.array([*cam,*sun,l['exposure'],l['warmth'],l['intensity'],l['fog'],f/p['fps'],u,v,0],np.float32)
        props=performance.animate(p,pixels,f,e,track,rotation)
        rig=np.asarray(director.pad([v for j,a in enumerate(p['actors']) for v in pose(a,j,f)]+props),np.float32)
        check(rig.shape[1]==rigs.ROW and len(data)==18 and np.isfinite(rig).all() and np.isfinite(data).all(),'Invalid geometry or camera')
        buffer=np.zeros_like(out) if p.get('bursts') and N>1 else out
        e.paint(rig.ctypes.data,len(rig),pixels.ctypes.data,data.ctypes.data,W,H,r['spatial'],buffer.ctypes.data,depth.ctypes.data if depth is not None else None)
        if p.get('bursts'):
            performance.effects(p,f,cam,buffer,depth)
            if buffer is not out:out+=buffer
    focus=shot.get('focus',float(np.linalg.norm(np.subtract(cam[:3],cam[3:6]))))
    e.fx_classic(out.ctypes.data,depth.ctypes.data if depth is not None else None,W,H,1/N,shot.get('defocus',0)*H/720,focus,l.get('bloom',0),max(1,W/290))
    # Small drifting shafts of pollen. Particles stay fixed in world space.
    fx=p.get('pollen')
    if fx:
        rng=np.random.default_rng(p['world']['seed'])
        points=rng.uniform([-6,1,-5],[6,5,3],(fx['count'],3))
        t=center/p['fps'];points[:,0]+=.22*t;points[:,1]+=.13*np.sin(t*1.3+points[:,2])
        camvec=np.asarray(cam);forward=camvec[3:6]-camvec[:3];forward/=np.linalg.norm(forward)
        right=np.cross(forward,[0,1,0]);right/=np.linalg.norm(right);up=np.cross(right,forward)
        rel=points-camvec[:3];focal=H/(2*math.tan(math.radians(cam[-1])*.5))
        for j,(u,v,z) in enumerate(rel@np.array([right,up,forward]).T):
            if not 1.2<z<10:continue
            x,y=int(W/2+focal*u/z),int(H/2-focal*v/z)
            if not 9<x<W-9 or not 9<y<H-9 or abs(x-W*.5)<.11*W:continue
            a=(.5+.5*sin(t*2+j))**2*fx['glow']*min(1,z-1.2,10-z)
            if a<=0:continue
            k=max(1,min(3,int(focal*.007/z)))
            out[y-k:y+k,x-k:x+k]+=np.array([142,110,51],np.float32)*a
            out[y-4:y+4,x-4:x+4]+=np.array([34,25,14],np.float32)*a
    img=np.empty((H,W,3),np.uint8);e.fx_bytes(out.ctypes.data,out.size,img.ctypes.data)
    return Image.fromarray(img)
PRESETS={'draft':(640,360,1,0,1),'hd':(1280,720,2,160,1),'fullhd':(1920,1080,3,180,1),'4k':(3840,2160,3,180,1)}
KEYS=('width','height','samples','shutter','spatial')
def setup(args):
    p,pixels,duration=readscene(args.scene,args.skin)
    r=p['render']
    if args.preset:r.update(zip(KEYS,PRESETS[args.preset]))
    if args.res:
        w,h=args.res.lower().split('x')
        r.update(width=int(w),height=int(h))
    for k in KEYS:
        if getattr(args,k)!=None:r[k]=getattr(args,k)
    r['fps']=args.fps or p['fps']
    n=max(1,math.floor(duration*r['fps']/p['fps']+.5))
    check(all(type(r[k]) is int and 64<=r[k]<=8192 and r[k]%2==0 for k in ['width','height']) and 0<=r['shutter']<=360 and 1<=r['samples']<=32 and r['spatial'] in [1,2,4],'Use even dimensions 64–8192 and valid shutter/sample count')
    names=p['_names']
    tiles={};missing=[]
    if not args.pack and p.get('pack'):
        args.pack=args.scene.parent/p['pack'];args.strict=True
    if args.pack:
        tiles,missing=materials.load_pack(args.pack,names,args.strict)
        emit(pack=str(args.pack),textures=len(tiles),missing=missing,metadata=materials.details(args.pack))
        if args.audit:
            with args.audit.open('w') as audit:
                json.dump(dict(pack=str(args.pack),metadata=materials.details(args.pack),missing=missing,
                  tiles={key:dict(sha256=digest,width=im.shape[1],height=im.shape[0]) for key,(im,digest) in tiles.items()}),audit,indent=2)
    elif args.strict:raise ValueError('Supply --pack with --strict')
    for name in names[len(MATERIALS):]:
        check(all(k in tiles for k in materials.faces(name)),'Missing cube texture '+name)
    timeline(p)
    if hdr.required():check(hdr.wants(p),'CUDA requires an HDR dimension or look, without a legacy shader block')
    signature=hashlib.sha256(json.dumps({k:v for k,v in p.items() if not k.startswith('_')},sort_keys=True).encode()+pixels.tobytes())
    if 'nightTape' in p or any('nightTape' in shot for shot in p['shots']):
        import night_tape
        signature.update(night_tape.source().encode() if night_tape.PACK.exists() else b'analog')
    signature.update(b'cuda-strict' if hdr.required() else b'auto' if hdr.gpu_wanted() else b'cpu')
    for k,v in p['_media'].items():
        signature.update(k.encode())
        signature.update(v.tobytes()+str(v.shape).encode() if isinstance(v,np.ndarray) else json.dumps(v).encode())
    for key,(_,digest) in tiles.items():signature.update((key+digest).encode())
    p['_tiles']=tiles
    for file in [*MODULES,*NATIVE,*(FILM if hdr.wants(p) else ())]:
        if (ROOT/file).exists():signature.update((ROOT/file).read_bytes())
    dst=args.out/signature.hexdigest()[:16]
    return p,pixels,n,dst
def ffmpeg():
    """FFmpeg from PATH, or the static build that ships with the imageio-ffmpeg package."""
    found=os.environ.get('DANGER_FFMPEG') or shutil.which('ffmpeg')
    if found:return found
    try:
        import imageio_ffmpeg;return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:raise ValueError('FFmpeg not found. Install it or run: python -m pip install imageio-ffmpeg')
def encoder(r,dst,stream,n):
    input_options=['-f','rawvideo','-pix_fmt','rgb24','-s',f"{r['width']}x{r['height']}"] if stream else []
    return [ffmpeg(),'-loglevel','error','-y',*input_options,'-framerate',str(r['fps']),'-i','pipe:0' if stream else str(dst/'%05d.png'),'-frames:v',str(n),'-c:v','libx264','-threads','3','-preset','veryfast','-crf','15','-pix_fmt','yuv420p','-movflags','+faststart']
def listing(kind):
    """Print the built-in libraries as JSON lines."""
    import animations,creatures,particles
    if kind=='dimensions':
        for k,d in dimensions.REGISTRY.items():emit(dimension=k,title=d['title'],about=d['about'],ambience=d['ambience'],view=d['view'])
    if kind=='particles':
        for k,d in particles.PRESETS.items():emit(preset=k,kind=d.get('kind','burst'),about=d['about'])
    if kind=='clips':
        for k,c in animations.CLIPS.items():emit(clip=k,frames=c.frames,loop=c.loop,tags=c.tags.split(),about=c.about)
        emit(items=list(animations.ITEMS),easings=list(animations.EASE))
    if kind=='creatures':
        for k,c in creatures.KINDS.items():emit(creature=k,about=(c.__doc__ or k).strip())
def catalogue():
    import animations,creatures,particles
    print('\n'.join(f'{k} ({len(v)}): '+', '.join(v) for k,v in {'particle presets':sorted(effects.PRESETS),'animation clips':clips.NAMES,'easings':list(clips.EASE),'creatures':list(rigs.CREATURES),'gear':rigs.GEAR,
      'Roblox mouths':[str(i) for i in range(2,111,2)],
      'NightTape modes ('+('local ZIP found' if (ROOT/'packs/NightTape-1.0.zip').exists() else 'requires local ZIP')+')':list('123456'),
      'looks':list(shaders.LOOKS),'skies':list(shaders.SKIES),'stages':list(stages.STAGES),'sigils':list(director.SIGILS),'impacts':list(director.IMPACTS),
      'dimensions':list(dimensions.REGISTRY),'film particles':sorted(particles.PRESETS),'film clips':list(animations.CLIPS),'film creatures':list(creatures.KINDS)}.items()))
def bench(p,pixels,n):
    r=p['render'];e=engine(p);times=[]
    for f in np.linspace(0,n-1,min(n,12)).astype(int):
        evaluate(p,pixels,e,int(f)) if not times else None
        start=time.perf_counter();evaluate(p,pixels,e,int(f));times.append(time.perf_counter()-start)
    lib=getattr(e,'lib',None);device=lib.gpu_name().decode() if getattr(lib,'gpu',False) else 'cpu'
    emit(benchmark=f"{r['width']}x{r['height']}",device=device,samples=r['samples'],threads=int(os.environ['OMP_NUM_THREADS']),median_ms=round(float(np.median(times))*1000,1),fps=round(1/float(np.median(times)),2))
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('command',choices=['cast','check','frame','render','encode','preview','list','bench','reel','dimensions','particles','clips','creatures','compile','tokens'])
    ap.add_argument('--scene',type=Path,default=ROOT/'scene.json');ap.add_argument('--skin',type=Path)
    ap.add_argument('--out',type=Path,default=Path('output'));ap.add_argument('--frame',type=int,default=0)
    ap.add_argument('--preset',choices=PRESETS);ap.add_argument('--res',help='WIDTHxHEIGHT e.g. 3840x2160')
    ap.add_argument('--fps',type=int,choices=[24,30,60,120])
    ap.add_argument('--pack',type=Path,help='User-provided ZIP or folder of block textures')
    ap.add_argument('--audit',type=Path,help='Write a report of PNG hashes for the selected pack')
    ap.add_argument('--strict',action='store_true',help='Reject missing texture slots')
    ap.add_argument('--stream',action='store_true',help='Pipe RGB frames into FFmpeg and skip PNG writing')
    ap.add_argument('--require-gpu',action='store_true',help='Require CUDA HDR tracing and accumulate shutter samples on device')
    ap.add_argument('--gpu',action='store_true',help='Trace on a CUDA GPU (same as DANGER_GPU=1); falls back to the CPU when none is found')
    ap.add_argument('--cpu',action='store_true',help='Force the CPU renderer even when DANGER_GPU is set')
    ap.add_argument('--fast',action='store_true',help='Enable v6.0 2-pass adaptive spatial supersampling on CPU')
    ap.add_argument('--threads',type=int,default=min(16,len(os.sched_getaffinity(0)) if hasattr(os,'sched_getaffinity') else os.cpu_count() or 4))
    for k in [*KEYS,'start','end']:ap.add_argument('--'+k,type=int)
    ap.add_argument('--music',type=Path,help='Local audio file, mixed into a separate MP4')
    ap.add_argument('--music-delay',type=float,default=0,help='Manual start offset in seconds')
    ap.add_argument('--music-gain',type=float,default=-7.1,help='Track gain in dB')
    args=ap.parse_args()
    if args.music:
        check(args.command in ('render','encode','preview'),'--music requires a movie')
        check(args.music.is_file(),'Audio file not found')
    if args.command=='cast':
        import cast_rigs
        print(json.dumps(list(cast_rigs.inventory()),indent=2))
        return
    if args.command=='list':return catalogue()
    if args.command=='compile':
        import micro6
        raw=json.loads(args.scene.read_text());compiled=micro6.compile_scene(raw)
        dst_file=args.out if str(args.out).endswith('.json') else args.out/'compiled.json'
        dst_file.parent.mkdir(parents=True,exist_ok=True);dst_file.write_text(json.dumps(compiled,indent=2))
        t_in,t_out=micro6.estimate_tokens(raw),micro6.estimate_tokens(compiled)
        emit(compiled=str(dst_file),micro_tokens=t_in,full_tokens=t_out,saved_pct=round((1-t_in/max(1,t_out))*100,1));return
    if args.command=='tokens':
        import micro6
        raw=json.loads(args.scene.read_text());compiled=micro6.compile_scene(raw)
        t_in,t_out=micro6.estimate_tokens(raw),micro6.estimate_tokens(compiled)
        emit(scene=str(args.scene),format=raw.get('format'),micro_tokens=t_in,full_tokens=t_out,saved_pct=round((1-t_in/max(1,t_out))*100,1));return
    if args.command in ('dimensions','particles','clips','creatures'):return listing(args.command)
    if args.command=='reel':
        import reel;return reel.main(args)
    if args.command=='preview':
        args.preset=args.preset or 'draft';args.stream=True
    check(1<=args.threads<=128,'Invalid thread count')
    os.environ['OMP_NUM_THREADS']=str(args.threads)
    if args.require_gpu:
        check(not args.cpu,'Choose either --require-gpu or --cpu')
        os.environ['DANGER_REQUIRE_GPU']='1'
    if args.gpu:os.environ['DANGER_GPU']='1'
    if args.cpu:os.environ['DANGER_GPU']='0'
    p,pixels,n,dst=setup(args);r=p['render']
    if getattr(args,'fast',False):r['adaptive']=True
    emit(project=dst.name,frames=n,seconds=n/r['fps'],settings=r,actors=[a['name'] for a in p['actors']],folder=str(dst))
    if args.command=='check':return
    if args.command=='bench':return bench(p,pixels,n)
    dst.mkdir(exist_ok=True,parents=True)
    lo=0 if args.start==None else args.start;hi=n if args.end==None else args.end
    if args.command=='frame':lo=args.frame;hi=lo+1;args.stream=False
    check(0<=lo<hi<=n,'Frame range outside project')
    partial=lo!=0 or hi!=n
    movie=dst/(f'film-{lo}-{hi}.mp4' if partial else 'film.mp4')
    tmp=movie.with_suffix(f'.{os.getpid()}.part.mp4');start=time.monotonic()
    def deliver(cached):
        output=movie
        if args.music:
            import audio_export
            output=movie.with_stem(movie.stem+'-mix')
            audio_export.mix(ffmpeg(),movie,args.music,output,lo/r['fps'],(hi-lo)/r['fps'],
                             args.music_delay,args.music_gain)
        emit(movie=str(output),frames=hi-lo,wall_seconds=round(time.monotonic()-start,3),cached=cached)
    if args.stream and movie.is_file():
        deliver(True);return
    if args.command!='encode':
        e=engine(p)
        proc=None
        if args.stream:
            # Encoding runs beside rendering. A short queue keeps memory bounded.
            proc=subprocess.Popen(encoder(r,dst,True,hi-lo)+[str(tmp)],stdin=subprocess.PIPE);line=queue.Queue(4);broken=[]
            def feed():
                for data in iter(line.get,None):
                    try:proc.stdin.write(data)
                    except OSError as ex:broken.append(ex)
            writer=threading.Thread(target=feed,daemon=True);writer.start()
        try:
            for f in range(lo,hi):
                file=dst/f'{f:05}.png'
                if not proc and file.exists():
                    if args.command=='frame':emit(frame=f,file=str(file),cached=True)
                    continue
                im=evaluate(p,pixels,e,f)
                if proc:
                    check(not broken,'FFmpeg stopped reading frames');line.put(im.tobytes())
                else:
                    temp=file.with_suffix(f'.{os.getpid()}.tmp');im.save(temp,format='PNG',compress_level=1);temp.replace(file)
                if f==lo or (f+1)%r['fps']==0 or f==hi-1:emit(frame=f,seconds=round(time.monotonic()-start,3),file=str(file) if not proc else None)
        finally:
            if proc:
                line.put(None);writer.join()
                try:proc.stdin.close()
                finally:proc.wait()
        if proc:check(proc.returncode==0,'FFmpeg stream encoding failed')
        elif args.command=='frame' or partial:return
    else:check(not partial and not args.stream,'encode takes a full PNG sequence')
    if not args.stream:
        check(all((dst/f'{i:05}.png').is_file() for i in range(n)),'Missing frames')
        subprocess.run(encoder(r,dst,False,n)+[str(tmp)],check=True)
    tmp.replace(movie)
    deliver(False)
if __name__=='__main__':
    try:main()
    except (ValueError,KeyError,OSError,StopIteration,TypeError,IndexError,subprocess.CalledProcessError) as ex:emit(error=str(ex));sys.exit(1)
