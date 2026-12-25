"""Scene assets and keyframed performances. Imported expressions are never executed."""
import json, ctypes as C, math
import numpy as np
from PIL import Image
from materials import png

def prepare(p, root):
    media={}
    def load(key):
        if key not in media:
            raw=(root/key).read_bytes()
            media[key]=json.loads(raw) if key.endswith('.json') else png(raw)
        return media[key]
    for actor in p['actors']:
        if 'palette' in actor.get('eyes',{}):
            palette=load(actor['eyes']['palette'])
            if palette.shape[0]<12 or palette.shape[1]<2:raise ValueError('Eye sheet too small')
        for d in actor.get('decals',[]):
            load(d['texture'])
            x,y,w,h=d.get('rect',[0,0,8,8])
            if not (x>=0 and y>=0 and w>=.0625 and h>=.0625 and x+w<=8 and y+h<=8):raise ValueError('Face decal outside head')
    for prop in p.get('props',[]):
        m=load(prop['model'])['model']
        load(prop['texture'])
        for g in m['groups'].values():
            if g.get('parent') or g.get('meshes'):raise ValueError('Only flat BBS cube groups supported')
            for c in g.get('cubes',[]):
                if min(c['size'])<=0:raise ValueError('Invalid BBS cube')
                for v in c['uvs'].values():
                    if len(v)!=4:raise ValueError('Expected four coordinates per UV')
    for fx in p.get('bursts',[]):
        load(fx['texture'])
        load(fx['definition'])['particle_effect']['components']['minecraft:particle_appearance_billboard']['uv']['flipbook']
    return media

def face(actor,skin,t,assets,track):
    eyes=actor.get('eyes',{})
    # Keep every original texel outside the selected regions.
    front=np.repeat(np.repeat(skin[8:16,8:16],16,axis=1),16,axis=0)
    if 'palette' in eyes:
        sheet=assets[eyes['palette']][:,1]
        gaze=np.clip(track(eyes.get('gaze',[[0,0]]),t)[0],-1,1)
        duration=eyes.get('duration',4)
        blink=max([0]+[math.sin(math.pi*(t-k)/duration)**2 for k in eyes.get('blinks',[]) if k<=t<k+duration])
        for side in [0,1]:
            x=(eyes['x']-8 if not side else 14-eyes['x'])*16
            y=(eyes['y']-8)*16;h=eyes['height']*16
            if h<1 or y+h>128:raise ValueError('Invalid eye area')
            region=front[y:y+h,x:x+32]
            region[:]=sheet[4];region[:h//2,:,:3]=(sheet[4,:3]*.84).astype('uint8')
            a=round(8+(4 if not side else -4)+gaze*4)
            region[:,a:a+16]=sheet[2];region[:h//2,a:a+16]=sheet[1]
            lid=min(h-2,round(1.21*blink*(h-2)))
            if lid:
                region[:lid]=sheet[11];region[lid:lid+2]=sheet[6]
    for d in actor.get('decals',[]):
        amount=np.clip(track(d.get('opacity',[[0,1]]),t)[0],0,1)
        if amount<=0:continue
        im=Image.fromarray(assets[d['texture']])
        if d.get('crop'):im=im.crop(im.getbbox())
        x,y,w,h=[round(k*16) for k in d.get('rect',[0,0,8,8])]
        layer=np.asarray(im.resize((w,h),Image.Resampling.NEAREST))
        cell=front[y:y+h,x:x+w,:3];alpha=amount*layer[:,:,3:4]/255
        cell[:]=cell*(1-alpha)+layer[:,:,:3]*alpha
    return front

def bind(e):
    e.surface.argtypes=[C.c_int,C.c_int,C.c_int,C.c_void_p,C.c_void_p];e.surface.restype=None
    e.lights.argtypes=[C.c_int,C.c_void_p];e.lights.restype=None

def animate(p,skins,t,e,track,rotation):
    media=p.get('_media',{})
    e.buffers=[]
    def bind_image(index,img,uv=None):
        e.buffers.append((img,uv))
        e.surface(index,img.shape[1],img.shape[0],img.ctypes.data,uv.ctypes.data if uv is not None else None)
    for j,actor in enumerate(p['actors']):
        if actor.get('decals') or actor.get('eyes',{}).get('palette'):
            bind_image(j,face(actor,skins[j],t,media,track))
        else:e.surface(j,0,0,None,None)
    props=[]
    for prop in p.get('props',[]):
        model=media[prop['model']]['model'];tex=media[prop['texture']]
        for key,g in model['groups'].items():
            pivot=np.array(g.get('origin',[0,0,0]))
            R=rotation(*np.radians(track(prop.get('groups',{}).get(key,[[0,0,0,0]]),t)))
            for cube in g.get('cubes',[]):
                a=np.array(cube.get('origin',[0,0,0]));half=np.array(cube['size'])/2
                Q=rotation(*np.radians(cube.get('rotate',[0,0,0])))
                c=a+Q@(cube['from']+half-a)
                scale=prop.get('scale',1)/16
                center=track(prop['position'],t)+(pivot+R@(c-pivot))*scale
                uv=np.array([cube['uvs'].get(k,[0]*4) for k in ('left','right','bottom','top','back','front')],np.float32)
                uv/=np.tile(model['texture'],2)
                index=64+len(props)
                if index>=4096:raise ValueError('Too many prop cubes')
                bind_image(index,tex,uv)
                props.append([*center,*half*scale,*(R@Q).T.ravel(),0,0,1,1,1,1,0,0,0,0,0,0,0,index,0])
    lamps=[]
    for l in p['light'].get('points',[]):
        energy=track(l['power'],t)[0]
        if energy>0:lamps.append([*track(l['position'],t),*(np.array(l['color'])*energy),l['radius']])
    e.lampdata=np.asarray(lamps,np.float32)
    if lamps and e.lampdata.shape!=(len(lamps),7):raise ValueError('Invalid light')
    e.lights(len(lamps),e.lampdata.ctypes.data)
    return props

def effects(p,t,cam,out,depth):
    H,W=depth.shape
    fwd=np.subtract(cam[3:6],cam[:3],dtype=float);fwd/=np.linalg.norm(fwd)
    right=np.cross(fwd,[0,1,0]);right/=np.linalg.norm(right)
    up=np.cross(right,fwd);lens=H/(2*math.tan(math.radians(cam[6])/2))
    draws=[]
    for fx in p.get('bursts',[]):
        age=(t-fx['frame'])/p['fps']
        if age<0:continue
        assets=p['_media'];sheet=assets[fx['texture']]
        c=assets[fx['definition']]['particle_effect']['components']
        uv=c['minecraft:particle_appearance_billboard']['uv']['flipbook']
        lifetime=float(fx.get('life',c['minecraft:particle_lifetime_expression']['max_lifetime']))
        if age>lifetime+fx.get('spread',0):continue
        w,h=map(int,uv['size_UV']);sx,sy=map(int,uv['step_UV'])
        rng=np.random.default_rng(fx.get('seed',32))
        for j in range(fx['count']):
            delay,dx,dy,dz,size,row,theta=rng.uniform(size=7)
            a=age-delay*fx.get('spread',0);k=a/lifetime
            if not 0<=k<1:continue
            pos=np.array(fx['at'])+np.array([dx-.5,dy-.36,dz-.5])*(fx.get('radius',.2)+a*fx['speed'])
            pos[1]+=fx.get('lift',0)*a-fx.get('gravity',0)*a*a*.5
            rel=pos-cam[:3];z=fwd@rel
            if z<.15:continue
            n=int(k*int(uv['max_frame']))
            x=sx*n;y=sy*n+(int(row*(len(sheet)//h))*h if not sy else 0)
            sprite=sheet[y:y+h,x:x+w]
            if not sprite.size:continue
            scale=lens/z;side=max(1,round(scale*fx['size']*(.6+size*.65)))
            u=round(W/2+scale*(rel@right)-side/2);v=round(H/2-scale*(rel@up)-side/2)
            if u>=W or v>=H or u+side<=0 or v+side<=0:continue
            draws.append((z,u,v,side,np.rot90(sprite,int(theta*4)),fx,k))
    for z,x,y,n,img,fx,k in sorted(draws,key=lambda d:-d[0]):
        i,j=max(0,x),max(0,y);r,b=min(W,x+n),min(H,y+n)
        src=img[(np.arange(j,b)-y)[:,None]*img.shape[0]//n,(np.arange(i,r)-x)*img.shape[1]//n].astype(np.float32)
        a=src[:,:,3:4]*(min(1,4*(1-k))*fx.get('opacity',1)/255)*(depth[j:b,i:r,None]>z)
        color=src[:,:,:3]*np.array(fx.get('color',[1,1,1]),np.float32)
        tile=out[j:b,i:r]
        if not fx.get('add'):tile*=1-a
        tile+=color*color*a
