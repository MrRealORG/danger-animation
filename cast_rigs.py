"""Local cast for HDR scenes. Read model data only, never execute embedded scripts."""
import ast,ctypes as C,hashlib,json,math,operator
from pathlib import Path
from functools import lru_cache
import numpy as np
from PIL import Image
from animations import turn,track
ROOT=Path(__file__).resolve().parent/'cast'
def load(path):return json.loads(path.read_text(encoding='utf-8-sig'))
def catalog():
    out={}
    for f in sorted(ROOT.glob('mobs/*/*.geo.json')):
        folder=f.parent
        skins=sorted(folder.rglob('*.png'),key=lambda k:(k.stem!=folder.name,len(k.name),str(k)))
        out[folder.name]=[f,skins[0]]
    for f in sorted(ROOT.glob('players/*/model.bbs.json')):
        out[f.parent.name]=[f,next(f.parent.glob('*.png'))]
    out['Alex2']=[ROOT/'Alex2/Alex.geo.json',ROOT/'Alex2/skins/Alex Minecraft 1.20.png']
    out['Yuzki']=[ROOT/'Yuzki/hair/model.bbs.json',ROOT/'Yuzki/hair/f_zangetsu_texture.png']
    out['mouth2']=[ROOT/'mouth2/mouth.bbs.json',ROOT/'mouth2/Mouth.png']
    d=ROOT/'VerityPACK'
    for key,folder,image in [('verity','verity demon','Verity Demon.png'),('verity_open','verity demon','Verity Demon Opened.png'),('verity_giant','verity-bigness-V2-BBS','*.png'),('verity_mouth','veritymouth','*.png'),('verity_ball','VerityBall','oscuro/evil.png')]:
        base=d/folder
        out[key]=[next(base.glob('*obj')),next((base/'textures').glob(image if key!='verity_mouth' else '**/*.png'))]
    return out
@lru_cache(512)
def parse(s):return ast.parse(s,mode='eval').body
def scalar(x,t,default=0):
    if isinstance(x,(int,float)):return x
    def visit(n):
        if isinstance(n,ast.Constant) and type(n.value) in (float,int):return float(n.value)
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.USub):return -visit(n.operand)
        if isinstance(n,ast.BinOp):return {ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv}[type(n.op)](visit(n.left),visit(n.right))
        if isinstance(n,ast.Attribute) and isinstance(n.value,ast.Name) and n.value.id in ('query','q') and n.attr in ('anim_time','life_time'):return t
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and isinstance(n.func.value,ast.Name) and n.func.value.id=='math':
            return {'sin':math.sin,'cos':math.cos}[n.func.attr](math.radians(visit(n.args[0])))
        raise ValueError
    try:return visit(parse(x.strip()))
    except (ArithmeticError,ValueError,AttributeError,KeyError,SyntaxError,IndexError,RecursionError):return default
def sample(keys,t,default=0):
    def value(v):
        if isinstance(v,dict):v=v.get('vector',v.get('post',v.get('pre',default)))
        if not isinstance(v,list):v=[v]*3
        return np.array([scalar(i,t,default) for i in v],float)
    if isinstance(keys,dict):
        if any(k in keys for k in ('vector','post','pre')):return value(keys)
        pairs=sorted((float(k),v) for k,v in keys.items())
    elif isinstance(keys,list) and keys and isinstance(keys[0],list):
        pairs=[(a[0],a[2:5]) for a in keys]
    else:return value(keys)
    if not pairs:return value(default)
    for (a,x),(b,y) in zip(pairs,pairs[1:]):
        if t<b:return value(x)+(value(y)-value(x))*max(0,(t-a)/(b-a))
    return value(pairs[-1][1])
axes=np.array([[-1,0,0],[1,0,0],[0,-1,0],[0,1,0],[0,0,-1],[0,0,1]])
right=np.array([[0,0,1],[0,0,-1],[1,0,0],[1,0,0],[-1,0,0],[1,0,0]])
up=np.cross(axes,right)
quads=np.stack((axes-right-up,axes+right-up,axes+right+up,axes-right+up),axis=1)
def cube(c,geo,tex,mirror):
    size=np.array(c['size'],float)
    center=np.array(c['origin'] if geo else c['from'])+size/2
    pivot=np.array(c.get('pivot' if geo else 'origin',center))
    points=(center+quads*(size/2+c.get('inflate',c.get('offset',0)))-pivot)@turn(c.get('rotation' if geo else 'rotate',[0]*3)).T+pivot
    points*=([1,1,-1] if geo else [-1,1,1])
    points=points[[0,1,2,3,5,4] if geo else [1,0,2,3,4,5]]
    uv=c.get('uv' if geo else 'uvs',{})
    if isinstance(uv,list):
        u,v=uv;w,h,d=np.floor(size)
        faces=[[u,v+d,u+d,v+d+h],[u+d+w,v+d,u+2*d+w,v+d+h],[u+d+w,v+d,u+d+2*w,v],[u+d,v,u+d+w,v+d],[u+2*d+w,v+d,u+2*d+2*w,v+d+h],[u+d,v+d,u+d+w,v+d+h]]
        if c.get('mirror',mirror):
            faces[0],faces[1]=faces[1],faces[0]
            faces=[[c1,b,a,d1] for a,b,c1,d1 in faces]
    elif geo:
        faces=[]
        for k in ('west','east','down','up','south','north'):
            q=uv.get(k,{})
            a,b=q.get('uv',[0,0]);w,h=q.get('uv_size',[0,0])
            faces.append([a,b,a+w,b+h,q.get('uv_rotation',0)])
    else:faces=[uv.get(k) for k in ('right','left','bottom','top','back','front')]
    for i,q in enumerate(faces):
        if not q:continue
        a,b,x,y=q[:4]
        if a==x or b==y:continue
        st=np.array([[a,y],[x,y],[x,b],[a,b]])/tex
        if len(q)>4:st=np.roll(st,int(q[4]/90),axis=0)
        ids=[0,1,2,0,2,3]
        yield points[i][[1,0,3,2]][ids],st[ids]
def _plain_obj(text):
    """Fast path for homogeneous triangular or quad OBJ streams. Preserve fan order."""
    import re
    vertices=[]; uv=[]; faces=[]
    for line in text.splitlines():
        if line.startswith('v '):vertices.append(line[2:])
        elif line.startswith('vt '):uv.append(line[3:])
        elif line.startswith('f '):faces.append(line[2:])
        elif line.lstrip().split(None,1)[:1] in (['v'],['vt'],['f']):return
    if not faces:return
    corners=len(faces[0].split())
    if corners not in (3,4):return
    pattern=re.compile(r'\d+/\d+/\d+(?: +\d+/\d+/\d+){%d} *$'%(corners-1))
    if not all(pattern.fullmatch(line) for line in faces):return
    if not all(len(line.split())==3 for line in vertices) or not all(len(line.split())==2 for line in uv):return
    v=np.fromstring(' '.join(vertices),sep=' ')
    t=np.fromstring(' '.join(uv),sep=' ')
    idx=np.fromstring(' '.join(faces).replace('/',' '),sep=' ',dtype=np.int64)
    if len(v)!=len(vertices)*3 or len(t)!=len(uv)*2 or len(idx)!=len(faces)*corners*3:return
    ids=idx.reshape(-1,corners,3)
    if corners==4:ids=ids[:,[0,1,2,0,2,3],:]
    ids=ids.reshape(-1,3)-1
    pts=v.reshape(-1,3)[ids[:,0]]
    pts[:,1]-=pts[:,1].min()
    pts*=32/max(np.ptp(pts,axis=0))
    tex=t.reshape(-1,2)[ids[:,1]]
    tex[:,1]=1-tex[:,1]
    return pts,tex

def mesh(path):
    text=path.read_text(errors='replace')
    if len(text)>1000000:
        parsed=_plain_obj(text)
        if parsed is not None:return parsed
    v=[];uv=[];tris=[]
    for line in text.splitlines():
        a=line.split()
        if not a:continue
        if a[0]=='v':v.append(list(map(float,a[1:4])))
        if a[0]=='vt':uv.append([float(a[1]),1-float(a[2])])
        if a[0]=='f':
            face=[tuple(int(i)-1 for i in k.split('/')[:2]) for k in a[1:]]
            for i in range(1,len(face)-1):tris.extend([face[0],face[i],face[i+1]])
    idx=np.array(tris)
    pts=np.asarray(v)[idx[:,0]]
    pts[:,1]-=pts[:,1].min()
    pts*=32/max(np.ptp(pts,axis=0))
    return pts,np.asarray(uv)[idx[:,1]]
def compile_rig(path):
    if path.suffix in ('.bobj','.obj'):return {'root':({},mesh(path))},{},False
    doc=load(path);geo='minecraft:geometry' in doc
    if geo:
        model=doc['minecraft:geometry'][0];desc=model['description']
        tex=[desc['texture_width'],desc['texture_height']]
        groups={g['name']:g for g in model['bones']}
        clips={}
        for f in sorted(path.parent.rglob('*.animation.json')):clips.update(load(f)['animations'])
    else:
        groups=doc['model']['groups'];tex=doc['model']['texture'];clips=doc.get('animations',{})
    data={}
    for k,g in groups.items():
        faces=[q for c in g.get('cubes',[]) for q in cube(c,geo,tex,g.get('mirror',False))]
        data[k]=(g,tuple(np.concatenate(x) for x in zip(*faces)) if faces else None)
    return data,clips,geo
def inventory():
    for name,(path,image) in catalog().items():
        clips={}
        if path.name.endswith('.geo.json'):
            for src in sorted(path.parent.rglob('*.animation.json')):
                clips.update(load(src)['animations'])
        elif path.suffix=='.json':
            clips=load(path).get('animations',{})
        folder=path.parent if name!='Yuzki' else path.parent.parent
        yield dict(rig=name,model=str(path.relative_to(ROOT)),texture=str(image.relative_to(ROOT)),
                   actions=list(clips),variants=[str(f.relative_to(ROOT)) for f in sorted(folder.rglob('*.png'))])

def prepare(p,base):
    library=catalog();rigs={};images={};digest=hashlib.sha256()
    p['_cast']=[]
    def build(item):
        name=item['rig']
        def texture(src):
            if src not in images:
                with Image.open(src) as im:
                    images[src]=np.asarray(im.convert('RGBA'))
                digest.update(src.read_bytes())
            return images[src]
        if name=='roblox':
            import face_decals
            return face_decals.prepare(item,texture)
        if name not in library:raise ValueError('Unknown cast rig '+name)
        path,image=library[name]
        if path not in rigs:
            rigs[path]=compile_rig(path)
            for src in [path,*sorted(path.parent.rglob('*.animation.json'))]:digest.update(src.read_bytes())
        if item.get('texture'):image=base/item['texture']
        frames=[(-math.inf,texture(image))]
        for key in ('textures','position','rotation','actions'):
            keys=item.get(key,[])
            if any(x[0]>=y[0] for x,y in zip(keys,keys[1:])):
                raise ValueError(name+' needs increasing frames for '+key)
        frames.extend((at,texture(base/src)) for at,src in item.get('textures',[]))
        for _,k in item.get('actions',[]):
            if k and k not in rigs[path][1]:raise ValueError(name+' has no action '+k)
        children=[]
        for child in item.get('attachments',[]):
            if child.get('bone','head') not in rigs[path][0]:
                raise ValueError('Unknown attachment bone on '+name)
            children.append(build(child))
        return rigs[path],frames,children
    p['_cast']=[build(item) for item in p['cast']]
    p['_media']['cast.digest']=digest.hexdigest()
def pose(item,rig,f,fps,parent=None,sockets=None):
    groups,clips,geo=rig
    start,key=next(((t,k) for t,k in reversed(item.get('actions',[])) if t<=f),(0,None))
    if key is None and item.get('rig')=='mouth2':key='m_1'
    clip=clips.get(key,{})
    t=(f-start)*item.get('speed',1)/fps
    duration=clip.get('duration',clip.get('animation_length',0))
    if duration:t=t%duration if item.get('loop',clip.get('loop',True)) else min(t,duration)
    anim=clip.get('bones' if geo else 'groups',{})
    flip=np.array([1,1,-1] if geo else [-1,1,1])
    cache={}
    def bone(k):
        if k in cache:return cache[k]
        g=groups[k][0];a=anim.get(k,{})
        parent=g.get('parent')
        A,b=bone(parent) if parent in groups else (np.eye(3),np.zeros(3))
        pivot=np.array(g.get('pivot' if geo else 'origin',[0]*3))*flip
        rot=np.array(g.get('rotation' if geo else 'rotate',[0]*3))+sample(a.get('rotation' if geo else 'rotate',0),t)
        trans=sample(a.get('position' if geo else 'translate',0),t)*flip
        B=turn(-flip*rot)*sample(a.get('scale',1),t,1)
        cache[k]=(A@B,A@(pivot+trans-B@pivot)+b)
        return cache[k]
    pos=track(item.get('position',[[0,0,0,0]]),f)
    R=turn(track(item.get('rotation',[[0,0,0,0]]),f))*(item.get('scale',1)/16)
    if parent is not None:
        M,origin=parent
        pos=origin+M@pos
        R=M@R*16
    if sockets is not None:
        for child in item.get('attachments',[]):
            k=child.get('bone','head')
            A,b=bone(k)
            sockets[k]=(R@A,pos+R@b)
    chunks=[]
    for k,(_,data) in groups.items():
        if data is None:continue
        A,b=bone(k)
        if not A.any():continue
        xyz,uv=data
        pts=xyz@(R@A).T+R@b+pos
        chunks.append(np.hstack([pts.reshape(-1,9),uv.reshape(-1,6)]))
    if chunks:
        result=np.ascontiguousarray(np.vstack(chunks),np.float32)
        if not np.isfinite(result).all():raise ValueError('Nonfinite cast geometry')
        return result
def bind(e,p,f,hidden=None):
    e.reset_cast.restype=None;e.reset_cast()
    if not p.get('cast'):return
    e.cast_add.argtypes=[C.c_void_p,C.c_int,C.c_void_p,C.c_int,C.c_int]
    e.cast_add.restype=e.cast_ready.restype=None
    def add(item,prepared,parent=None):
        if item.get('from',0)<=f<item.get('until',1e10):
            rig,frames,children=prepared
            img=next((im for at,im in reversed(frames) if at<=f),None)
            if img is None:return
            if rig is None:rig,img=img
            sockets={}
            arr=pose(item,rig,f,p['fps'],parent,sockets)
            if arr is not None and item.get('performance'):
                import ghostfilm
                arr=np.ascontiguousarray(ghostfilm.apparition(arr,item,f),np.float32)
            if arr is not None:e.cast_add(arr.ctypes.data,len(arr),img.ctypes.data,img.shape[1],img.shape[0]*(-1 if item.get('performance') or item.get('silhouette') else 1))
            if arr is not None and p.get("studio10") and item.get("smooth", True):
                import studio10
                ns=studio10.normals(arr,item.get("crease",55))
                e.cast_normals.argtypes=[C.c_void_p,C.c_int]
                e.cast_normals.restype=None
                e.cast_normals(ns.ctypes.data,len(ns))
            for child,data in zip(item.get('attachments',[]),children):
                add(child,data,sockets[child.get('bone','head')])
    for item,data in zip(p['cast'],p['_cast']):
        if item.get('name',item['rig'])!=hidden:add(item,data)
    e.cast_ready()
