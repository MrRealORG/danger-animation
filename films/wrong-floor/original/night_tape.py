"""Headless display pass for the user's local NightTape 1.0 shader."""
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import re
from PIL import Image

PACK=Path(__file__).resolve().parent/'packs/NightTape-1.0.zip'
DIGEST='132631f9a040b144a31df1f93857609bf8cb864e82c075942e2d84a0392b0ee7'
LIMITS=dict(mode=(0,6),pitch=(1,4),pixels=(0,16),snow=(0,1000),tint=(0,150),
            **{k:(0,200) for k in 'curve lines noise drift fringe borders'.split()})

def options(settings):
    opts={'mode':2,**settings} if isinstance(settings,dict) else {'mode':settings}
    for key,v in opts.items():
        if key not in LIMITS or type(v)!=int or not LIMITS[key][0]<=v<=LIMITS[key][1]:
            raise ValueError(f'Invalid NightTape option {key}={v}')
    return tuple(sorted(opts.items()))

@lru_cache(1)
def source():
    if not PACK.exists():raise FileNotFoundError(f'Place your original NightTape-1.0.zip at {PACK}')
    with ZipFile(PACK) as z:
        data=z.read('shaders/lib/nightTape.glsl')
    if sha256(data).hexdigest()!=DIGEST:raise ValueError('Expected NightTape 1.0 display shader')
    return data.decode()

@lru_cache(1)
def context():
    import moderngl
    return moderngl.create_standalone_context(require=330,backend='egl')

@lru_cache(8)
def program(opts):
    src=source()
    for k,v in opts:
        src=re.sub(r'(#define VCR_'+k.upper()+r' )\d+',lambda m:m[1]+str(v),src)
    ctx=context()
    p=ctx.program(vertex_shader="""#version 330
        void main(){
            vec2 pt=vec2((gl_VertexID<<1)&2,gl_VertexID&2);
            gl_Position=vec4(pt*2.-1.,0.,1.);
        }""",fragment_shader="""#version 330
        #define texture2D texture
        uniform vec2 view;
        uniform float frameTimeCounter;
        uniform sampler2D colortex3;
        out vec4 result;
        """+src+"""
        void main(){
            float edge,loss;
            vec2 uv=tapeUV(gl_FragCoord.xy/view,edge,loss);
            vec3 rgb=tapeFringe(texture(colortex3,uv).rgb,uv);
            result=vec4(tapeFinish(rgb,edge,loss),1.);
        }""")
    return p,ctx.vertex_array(p,[])

@lru_cache(1)
def buffers(size):
    ctx=context()
    tex=ctx.texture(size,3)
    tex.repeat_x=tex.repeat_y=False
    return tex,ctx.simple_framebuffer(size,components=3)

def apply(image,settings,seconds):
    opts=options(settings)
    if not dict(opts)['mode']:return image
    if not PACK.exists():return analog(image,dict(opts)['mode'],seconds)
    p,quad=program(opts)
    tex,fb=buffers(image.size)
    fb.use()
    tex.write(image.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes(),alignment=1)
    tex.use(0)
    p['view'].value=image.size
    if 'frameTimeCounter' in p:p['frameTimeCounter'].value=seconds
    quad.render(vertices=3)
    return Image.frombytes('RGB',image.size,fb.read(components=3,alignment=1),'raw','RGB',0,-1)

def analog(image,mode,seconds):
    """Independent CPU display looks for machines without an external shader pack."""
    import numpy as np
    w,h=image.size
    rgb=np.asarray(image,dtype=np.float32)
    tick=int(seconds*30)
    noise=np.random.default_rng(tick&0xffffffff)
    y,x=np.ogrid[:h,:w]
    if mode in (2,4,6):
        slip=np.rint(2*np.sin(y*.12+tick/4)+noise.normal(0,.58,(h,1))).astype(int)
        rgb=rgb[y,np.clip(x+slip,0,w-1)]
        rgb[:,:,0]=np.roll(rgb[:,:,0],max(1,w//330),axis=1)
        rgb[:,:,2]=np.roll(rgb[:,:,2],-max(1,w//330),axis=1)
    if mode in (3,4):
        gray=rgb@[.299,.587,.114]
        rgb=gray[:,:,None]*np.array([.78,1,.85] if mode==4 else [1,1,1])
    if mode in (5,6):
        rgb=(rgb//24)*24
        rgb*=np.where(x%3==0,.8,1)[:,:,None]
    rgb*=np.where(y%2,.8,1)[:,:,None]
    rgb+=noise.normal(0,3+mode,(h,w,1))
    return Image.fromarray(np.clip(rgb,0,255).astype('uint8'))
