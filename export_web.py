"""Export everything the browser engine needs from the Python sources.

    python export_web.py            # writes studio/src/assets and studio/src/engine/clips.gen.ts

Worlds are generated once here and shipped as deflated voxel grids, clips are
transpiled from the Python pose functions, and materials are captured from the
exact values blocks.py hands to the native renderer. Nothing is retyped by hand.
"""
import ast,ctypes as C,inspect,json,re,textwrap,zlib
from pathlib import Path
import numpy as np
from PIL import Image
import animations,blocks,dimensions,items_plus,materials,particles,skins
ROOT=Path(__file__).resolve().parent;SRC=ROOT/'studio'/'src';OUT=SRC/'assets';PACK=ROOT/'packs'/'Fidelity-104.zip'
(OUT/'worlds').mkdir(parents=True,exist_ok=True);(OUT/'scenes').mkdir(exist_ok=True)
def num(v,k=4):
    v=round(float(v),k);return int(v) if v==int(v) else v
def clean(v):
    if isinstance(v,dict):return {k:clean(x) for k,x in v.items()}
    if isinstance(v,(list,tuple,np.ndarray)):return [clean(x) for x in v]
    return num(v) if isinstance(v,(int,float,np.floating,np.integer)) and not isinstance(v,bool) else v

# ------------------------------------------------------------------ textures: one atlas of 16 px tiles
tiles=[];where={}
def store(key,im):
    if key in where:return where[key]
    n=im.shape[0]//im.shape[1];s=im.shape[1];first=len(tiles)
    for i in range(n):
        f=im[i*s:(i+1)*s]
        if s!=16:f=np.asarray(Image.fromarray(f).resize((16,16),Image.BOX))
        tiles.append(f)
    where[key]=[first,n];return where[key]
class Probe:
    """Stands in for the native library and records what blocks.bind uploads."""
    def __init__(p):p.mats={};p.emap={}
    def material(p,i,ptr):p.mats[i]=np.ctypeslib.as_array(C.cast(ptr,C.POINTER(C.c_float)),(60,)).copy()
    def emission(p,i,slot,size,frames,ptr):p.emap[i,slot]=np.ctypeslib.as_array(C.cast(ptr,C.POINTER(C.c_uint8)),(size*frames,size,4)).copy()
lib=blocksout={};dims={}
for name,d in dimensions.REGISTRY.items():
    names=d['blocks'];pack,_=materials.load_pack(PACK,names,True);over=blocks.emissive(PACK,names);p=Probe();blocks.bind(p,names,pack,over,d['spec']);palette=[]
    for i,n in enumerate(names):
        if n=='air':palette.append('air');continue
        m=p.mats[i];custom=n in d['spec'] or n=='grass';key=f'{n}@{name}' if custom else n;palette.append(key)
        if key in blocksout:continue
        slots=[];tint=m[8:17].reshape(3,3).copy()
        for s,t in enumerate(materials.faces(n)):
            im=pack[t][0];tag=t
            if n=='grass' and s==1:  # tinted overlay is baked into the side texture
                o=pack['grass_block_side_overlay'][0];a=o[:,:,3:4]/255.;c=blocks.linear(im[:,:,:3])*(1-a)+blocks.linear(o[:,:,:3])*tint[0]*a;c=np.clip(c,0,1);c=np.where(c<=.0031308,c*12.92,1.055*c**(1/2.4)-.055);im=np.dstack([(c*255+.5).astype(np.uint8),im[:,:,3]]);tag=f'grass_side@{name}'
            slots+=store(tag,im)
        b=dict(k=int(m[0]),l=int(m[1]>0),p=[num(v) for v in m[2:8]],t=[num(v) for v in tint.ravel()],a=[num(v) for v in m[17:20]],g=[num(v,5) for v in m[20:23]],x=slots)
        if m[23]:b['b']=[num(v) for v in m[24:24+6*int(m[23])]]
        blocksout[key]=b
    w=dimensions.World(7,names);d['build'](w);g=w.g.astype(np.uint8);assert len(names)<=127;raw=zlib.compress(g.tobytes(),9);(OUT/'worlds'/f'{name}.bin').write_bytes(raw)
    dims[name]=clean(dict(title=d['title'],about=d['about'],blocks=palette,env=d['env'],view=d['view'],ambience=d['ambience'],plus=int(list(dimensions.REGISTRY).index(name)>=12)));print(f'{name:10s} {len(raw)//1024:4d}K')
raw_out=lambda name,a:(OUT/name).write_bytes(zlib.compress(np.ascontiguousarray(a).tobytes(),9))
raw_out('tiles.bin',np.stack(tiles));print('tiles',len(tiles))

# ------------------------------------------------------------------ particle sprites and skins
cells,stats=particles.atlas()
raw_out('sprites.bin',cells)
CAST=[('fuxion','Fuxion','slim',dict(match=[255,0,0],tolerance=60,strength=.45)),('rime','Rime','classic',dict(match=[120,236,255],tolerance=30,strength=.5)),('vex','Vex','slim',dict(match=[255,60,230],tolerance=30,strength=.6)),('volt','Volt','slim',dict(match=[40,240,255],tolerance=30,strength=.55)),('kori','Kori','slim',None),
 ('ember','Ember','slim',dict(match=[255,206,70],tolerance=36,strength=.5)),('nova','Nova','classic',dict(match=[40,150,255],tolerance=30,strength=.6)),('hollow','Hollow','classic',dict(match=[90,255,226],tolerance=30,strength=.9)),('sable','Sable','classic',None),('aurum','Aurum','classic',None),('moss','Moss','slim',dict(match=[196,255,96],tolerance=30,strength=.6))]
strip=np.zeros((64*len(CAST),64,4),np.uint8)
for i,(k,*_) in enumerate(CAST):strip[i*64:i*64+64]=np.asarray(Image.open(ROOT/'assets'/('fuxion.png' if k=='fuxion' else f'skins/{k}.png')).convert('RGBA'))
raw_out('skins.bin',strip)

# ------------------------------------------------------------------ clips: Python pose functions to TypeScript
class JS(ast.NodeVisitor):
    OPS={ast.Add:'+',ast.Sub:'-',ast.Mult:'*',ast.Div:'/',ast.Mod:'%',ast.Pow:'**'};FN=dict(sin='Math.sin',cos='Math.cos',abs='Math.abs',max='Math.max',min='Math.min',int='Math.floor')
    def matrix(v,n):return (isinstance(n,ast.Call) and getattr(n.func,'id','')=='P') or (isinstance(n,ast.Name) and n.id in ('guard','REST','crouch')) or (isinstance(n,ast.BinOp) and (v.matrix(n.left) or v.matrix(n.right)))
    def x(v,n):
        if isinstance(n,ast.Constant):return repr(n.value)
        if isinstance(n,ast.Name):return 'Math.PI' if n.id=='pi' else f'POSE.{n.id}' if n.id in ('guard','REST','crouch') else n.id
        if isinstance(n,(ast.Tuple,ast.List)):return '['+','.join(v.x(e) for e in n.elts)+']'
        if isinstance(n,ast.UnaryOp):return '(-'+v.x(n.operand)+')' if isinstance(n.op,ast.USub) else v.x(n.operand)
        if isinstance(n,ast.BinOp):
            if v.matrix(n):return f'add({v.x(n.left)},{v.x(n.right)})'
            return f'({v.x(n.left)}{v.OPS[type(n.op)]}{v.x(n.right)})'
        if isinstance(n,ast.IfExp):return f'({v.x(n.test)}?{v.x(n.body)}:{v.x(n.orelse)})'
        if isinstance(n,ast.Compare):return f"({v.x(n.left)}{dict(Lt='<',Gt='>',LtE='<=',GtE='>=',Eq='===')[type(n.ops[0]).__name__]}{v.x(n.comparators[0])})"
        if isinstance(n,ast.Subscript):return f'{v.x(n.value)}[{v.x(n.slice)}]'
        if isinstance(n,ast.Call):
            f=n.func.id
            if f=='P':return 'P({'+','.join(f'{k.arg}:{v.x(k.value)}' for k in n.keywords)+'})'
            return f"{v.FN[f]}({','.join(v.x(a) for a in n.args)})"
        raise ValueError(ast.dump(n))
    def body(v,fn):
        d=ast.parse(textwrap.dedent(inspect.getsource(fn))).body[0];out=[]
        for s in d.body:
            if isinstance(s,ast.Assign):out.append(f'const {s.targets[0].id}={v.x(s.value)};')
            elif isinstance(s,ast.Return):out.append(f'return {v.x(s.value)};')
            else:raise ValueError(ast.dump(s))
        return ''.join(out)
js=JS();cyc=[];keyed={};meta={}
def pose(m):return {b:[num(v,2) for v in m[i]] for i,b in enumerate(animations.BONES) if np.abs(m[i]).max()>1e-6}
for k,c in animations.CLIPS.items():
    free=dict(zip(c.fn.__code__.co_freevars,[x.cell_contents for x in c.fn.__closure__]));meta[k]=[c.frames,int(c.loop),c.tags,c.about,int(k in animations.CLIPS and list(animations.CLIPS).index(k)>=69)]
    if 'rows' in free:keyed[k]=[[num(u),e,pose(m)] for u,m,e in free['rows']]
    else:cyc.append(f'  {k}: (S, C, u) => {{ void S; void C; void u; {js.body(free["fn"])} }},')
ts='''// Generated by engine/export_web.py from animations.py and animations_plus.py. Do not edit.
/* eslint-disable */
import { P, add, POSE, type Pose } from "./pose";
export const CYCLES: Record<string, (S: number, C: number, u: number) => Pose> = {
'''+'\n'.join(cyc)+'\n};\n'
(SRC/'engine').mkdir(exist_ok=True);(SRC/'engine'/'clips.gen.ts').write_text(ts);print('clips',len(meta),'cycles',len(cyc),'keyed',len(keyed))

# ------------------------------------------------------------------ one library file
library=dict(blocks=blocksout,dims=dims,clips=meta,keyed=keyed,items={k:dict(tip=num(t),plus=int(i>=8),boxes=clean([list(b[:6])+list(b[6])+list(b[7:]) for b in v])) for i,(k,(v,t)) in enumerate(animations.ITEMS.items())},
 wear={k:dict(bone=b,motion=m,boxes=clean([list(x[:6])+list(x[6])+list(x[7:]) for x in v])) for k,(b,m,v) in items_plus.WEAR.items()},presets={k:dict(clean(v),plus=int(i>=86)) for i,(k,v) in enumerate(particles.PRESETS.items())},base=clean(particles.base),
 sprites=particles.NAMES,stats=clean(stats),cast=[dict(id=k,name=n,arms=a,glow=g,plus=int(i>=5)) for i,(k,n,a,g) in enumerate(CAST)])
(OUT/'library.json').write_text(json.dumps(library,separators=(',',':')));print('library',(OUT/'library.json').stat().st_size//1024,'K')
for f in sorted((ROOT/'scenes').glob('*.json')):
    s=json.loads(f.read_text())
    for a in s['actors']:a['skin']=Path(a['skin']).stem
    (OUT/'scenes'/f.name).write_text(json.dumps(s,separators=(',',':')))
used={}
for f in (ROOT/'scenes').glob('*.json'):
    s=json.loads(f.read_text());used.setdefault('scene',set()).update(s);used.setdefault('world',set()).update(s['world'])
    for a in s['actors']:used.setdefault('actor',set()).update(a)
    for e in s.get('emitters',[]):used.setdefault('emitter',set()).update(e)
    for x in s['shots']:used.setdefault('shot',set()).update(x)
    for c in s.get('creatures',[]):used.setdefault('creature',set()).update(c)
print({k:sorted(v) for k,v in used.items()})
