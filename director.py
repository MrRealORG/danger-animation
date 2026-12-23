"""Frame evaluation for 0.3 scenes: cameras, rigs, effects, lights and shaders.

A scene uses this path when it has a "shader" block. Everything is evaluated
from the scene file at a given frame, so frames can be rendered in any order.
"""
import ctypes as C,math
import numpy as np
from PIL import Image
import clips,materials,particles,performance,rigs,shaders,stages
from clips import ease
SIGILS={'hexagram':0,'octagram':1,'pentagram':2,'heptagram':3,'portal':10,'shockwave':11,'cracks':12,'hologram':13,'shield':20}
def P(a):return a.ctypes.data
def scratch(e,name,shape):
    """Reuse large frame buffers so each frame does not fault in fresh pages."""
    pool=e.__dict__.setdefault('pool',{})
    if name not in pool or pool[name].shape!=shape:pool[name]=np.empty(shape,np.float32)
    return pool[name]
def bind(e):
    F,I,Q=C.c_float,C.c_int,C.c_void_p
    for name,args,res in (('environment',[Q,I],None),('material',[I,F,F],None),('fx_particles',[Q,I,Q,Q,F,I,I,Q,Q,Q,F],I),('fx_beams',[Q,I,Q,F,I,I,Q,Q,F],None),('fx_ribbon',[Q,I,Q,F,I,Q,F,I,I,Q,Q,F],None),
      ('fx_sigils',[Q,I,Q,F,I,I,Q,Q,F],None),('fx_post',[Q,Q,I,I,Q,Q],None),('fx_classic',[Q,Q,I,I,F,F,F,F,F],None),('fx_bytes',[Q,I,Q],None),('fx_debris',[Q,I,I,F,F,F,F,F,F,F,Q,F,Q],I)):
        f=getattr(e,name);f.argtypes=args;f.restype=res
    sizes=(e.emitter_size(),e.beam_size(),e.sigil_size(),e.post_size())
    if sizes!=(len(particles.FIELDS),18,20,len(shaders.FIELDS)):raise ValueError('Native effect layout mismatch '+str(sizes))

# ---- one-line impacts ---------------------------------------------------------
IMPACTS={ # preset, shock colour, debris block, power
 'fire':('ground-slam',[1.9,.75,.22],'blackstone'),'frost':('frost-slam',[.5,1.2,1.9],'packed_ice'),'void':('void-slam',[1.0,.3,1.9],'obsidian'),'explosion':('explosion',[1.9,1.0,.4],'rock'),'hit':('hit',[1.9,1.5,.8],None),'blood':('crimson-hit',[1.9,.25,.2],None),'nova':('nova',[.6,1.3,1.9],None)}
def expand(p):
    """Turn "impacts" into particles, debris, screen waves, shakes and shock rings."""
    if p.get('_expanded'):return
    p['_expanded']=True
    for i,m in enumerate(p.get('impacts',[])):
        preset,color,block=IMPACTS[m.get('kind','fire')];f,at,k=m['frame'],m['at'],m.get('power',1);heavy=block is not None
        p.setdefault('particles',[]).append(dict(preset=preset,at=at,**{'from':f},scale=.7+.45*k if heavy else .8*k,seed=900+i))
        p.setdefault('waves',[]).append(dict(frame=f,at=at,strength=.045*k*(1 if heavy else .5),speed=1.5 if heavy else 1.1))
        p.setdefault('shakes',[]).append(dict(frame=f,power=.16*k*(1 if heavy else .4),life=14 if heavy else 7))
        if heavy:
            p.setdefault('sigils',[]).append(dict(kind='shockwave',at=[at[0],at[1]+.04,at[2]],radius=5.5*k,color=color,color2=[c*.4 for c in color],power=1.5,**{'from':f,'to':f+15}))
            if m.get('cracks',m.get('kind','fire')!='explosion'):p['sigils'].append(dict(kind='cracks',at=[at[0],at[1]+.025,at[2]],radius=2.9*k,color=color,color2=[c*.35 for c in color],power=1.3,grow=3,fade=22,**{'from':f,'to':f+52}))
            if m.get('debris',True):p.setdefault('debris',[]).append(dict(frame=f,at=[at[0],at[1]+.3,at[2]],block=m.get('block',block),count=int(44*k),speed=3.6*k,up=5.2*k,spread=2.2,size=.10,life=2.4))
def names(p):return [d['block'] for d in p.get('debris',[])]+[m.get('block') or IMPACTS[m.get('kind','fire')][2] or 'rock' for m in p.get('impacts',[])]

# ---- where things are ------------------------------------------------------------
def entity(p,ref,f,track):
    """Transforms and gear points of an actor or creature, cached on a quarter-frame grid."""
    kind='actor' if 'actor' in ref else 'creature';i=ref[kind];f=round(f*4)/4;cache=p['_cache'];key=(kind,i,f)
    if key not in cache:
        if len(cache)>6000:cache.clear()
        fr=rigs.Frame(64);b,pts=rigs.actor(fr,p['actors'][i],i,f,p['fps'],track,None) if kind=='actor' else rigs.creature(fr,p['creatures'][i],f,p['fps'],track)
        cache[key]=(b.t,b.s,pts)
    return cache[key]
def place(p,ref,f,track):
    """World position of a point, key track or attachment at frame f."""
    if isinstance(ref,(list,tuple)):return np.asarray(track(ref,f) if isinstance(ref[0],(list,tuple)) else ref,float)
    t,s,pts=entity(p,ref,f,track)
    if 'point' in ref:return np.asarray(pts[ref['point']],float)+ref.get('offset',[0,0,0])
    if 'gear' in ref:g=pts.get(ref['gear']);return np.zeros(3)-999 if not g else g['base']+(g['tip']-g['base'])*ref.get('along',1)
    R,q=t[ref.get('bone','root')];return q+R@np.asarray(ref.get('offset',[0,0,0]),float)*s
def aim(d):
    d=np.asarray(d,float);d=d/max(1e-9,np.linalg.norm(d));x=np.cross([0,1,0],d);n=np.linalg.norm(x);x=np.array([1.,0,0]) if n<1e-5 else x/n
    return np.column_stack([x,np.cross(d,x),d])

# ---- camera --------------------------------------------------------------------
def spline(keys,f):
    k=np.asarray(keys,float);t=k[:,0]
    if f<=t[0]:return k[0,1:]
    if f>=t[-1]:return k[-1,1:]
    i=int(np.searchsorted(t,f,'right'))-1;p1,p2=k[i,1:],k[i+1,1:];h=t[i+1]-t[i];m1=(p2-k[i-1,1:])/(t[i+1]-t[i-1])*h if i else p2-p1;m2=(k[i+2,1:]-p1)/(t[i+2]-t[i])*h if i+2<len(k) else p2-p1;u=(f-t[i])/h
    return (2*u**3-3*u*u+1)*p1+(u**3-2*u*u+u)*m1+(-2*u**3+3*u*u)*p2+(u**3-u*u)*m2
def camera(p,shot,f,track):
    a,b=shot['range'];u=ease(shot.get('ease','smooth'),(f-a)/(b-a))
    if 'path' in shot:cam=spline(shot['path'],f)
    elif 'orbit' in shot:
        o=shot['orbit'];mix=lambda k,d:(lambda v:v[0]+(v[1]-v[0])*u if isinstance(v,list) else v)(o.get(k,d));c=np.asarray(o['center'],float);an=math.radians(mix('angle',[0,60]));r=mix('radius',6);cam=np.array([c[0]+r*math.sin(an),c[1]+mix('height',1.5),c[2]+r*math.cos(an),*c,mix('fov',45)])
    else:cam=np.asarray(shot['from'],float)+(np.asarray(shot['to'],float)-shot['from'])*u
    cam=np.array(cam,float)
    if 'follow' in shot:
        g=shot['follow'];q=place(p,g,f,track);w=g.get('weight',1)
        if g.get('move'):q0=place(p,g,a,track);cam[:3]+=(q-q0)*g['move'];cam[3:6]+=(q-q0)*g['move']
        cam[3:6]+=(q-cam[3:6])*w
    t=f/p['fps'];hand=shot.get('handheld',.35)*.012;amp=float(track(shot['shake'],f)[0]) if isinstance(shot.get('shake'),list) else shot.get('shake',0)
    for s in p.get('shakes',[]):
        q=f-s['frame']
        if 0<=q<s.get('life',12):amp+=s['power']*(1-q/s.get('life',12))**2
    n=lambda k,s:math.sin(t*s*1.7+k*4.1)+.6*math.sin(t*s*3.1+k*7.7)
    cam[:3]+=[hand*n(1,1.1)+amp*.42*n(2,22),hand*n(3,1.3)+amp*.42*n(4,25),hand*n(5,.9)+amp*.3*n(6,19)];cam[3:6]+=[hand*1.4*n(7,1.2)+amp*.6*n(8,24),hand*1.4*n(9,1)+amp*.6*n(10,27),0]
    roll=float(track(shot['roll'],f)[0]) if isinstance(shot.get('roll'),list) else shot.get('roll',0)
    return cam,math.radians(roll)+hand*.35*n(11,.8)+amp*.10*n(12,21)
def view(cam,roll,H):
    f=cam[3:6]-cam[:3];f=f/np.linalg.norm(f);r=np.cross(f,[0,1,0]);r/=np.linalg.norm(r);u=np.cross(r,f);c,s=math.cos(roll),math.sin(roll);r,u=r*c+u*s,u*c-r*s
    return np.array([*cam[:3],*f,*r,*u,H/(2*math.tan(math.radians(cam[6])/2))],np.float32)
def screen(v,q,W,H):
    d=np.asarray(q,float)-v[:3];z=float(d@v[3:6]);return (None if z<.1 else (v[12]*float(d@v[6:9])/z/H,-v[12]*float(d@v[9:12])/z/H,z))

# ---- effects ----------------------------------------------------------------------
def compile_emitters(p,horizon):
    out=[]
    for i,entry in enumerate(p.get('particles',[])):
        rows=np.array(particles.rows(entry,i+1,p['fps'],horizon),np.float32);I=particles.INDEX;end=entry.get('to',horizon) if any(rows[:,I['duration']]>0) else entry.get('from',entry.get('frame',0))
        life=float((rows[:,I['life']]*(1+rows[:,I['lifeVar']])).max())*p['fps'];out.append((entry,rows,life,entry.get('from',entry.get('frame',0)),end))
    return out
def emitters(p,f,track):
    I=particles.INDEX;rows,paths,used=[],[],0
    for entry,base,life,start,end in p['_emitters']:
        if f<start-1 or f>end+life+2:continue
        r=base.copy();src=entry.get('attach') or entry.get('position') or entry.get('at',[0,0,0]);moving=isinstance(src,dict) or isinstance(src[0],(list,tuple));off=np.asarray(entry.get('offset',[0,0,0]),float)
        if entry.get('at')=='camera':pts=[p['_cam'][:3]*.45+p['_cam'][3:6]*.55];t0,dt=0,0
        elif moving and not r[0,I['wrap']]:
            lo=max(start-1,math.floor(f-life)-1);hi=max(lo+1,min(math.ceil(f)+1,end+1 if end>start else start+1));step=1 if hi-lo<90 else 2;fs=np.arange(lo,hi+step,step);pts=[place(p,src,k,track)+off for k in fs];t0,dt=lo/p['fps'],step/p['fps']
        else:pts=[place(p,src,f,track)+off];t0,dt=0,0
        if entry.get('aim') is not None:
            a=entry['aim'];d=place(p,a,f,track)-pts[-1] if isinstance(a,(list,tuple)) and entry.get('aim_at') else np.asarray(a,float) if isinstance(a,(list,tuple)) else entity(p,src,f-3,track)[2]['dir']
            R=aim(d);c=[I['dx'],I['dy'],I['dz']];r[:,c]=r[:,c]@R.T
        r[:,I['path']]=used;r[:,I['pathCount']]=len(pts);r[:,I['pathStart']]=t0;r[:,I['pathStep']]=dt;used+=len(pts);paths+=pts;rows.append(r)
    if not rows:return None,None
    return np.concatenate(rows).astype(np.float32),np.asarray(paths,np.float32)
def window(d,f,grow=8,fade=8):
    """0..1 reveal and strength of a timed effect."""
    a,b=d.get('from',0),d.get('to',1e9)
    if not a<=f<b:return 0,0
    return ease('outCubic',(f-a+.5)/max(1e-6,d.get('grow',grow))),min(1,(b-f)/max(1e-6,min(d.get('fade',fade),b-a)))
def level(v,f,track,d=1):return d if v is None else float(track(v,f)[0]) if isinstance(v,list) else v
def sigils(p,f,track):
    out=[]
    for i,s in enumerate(p.get('sigils',[])):
        show,k=window(s,f)
        if k<=0:continue
        kind=SIGILS[s.get('kind','hexagram')];src=s.get('attach') or s.get('position') or s['at'];at=place(p,src,f,track)+np.asarray(s.get('offset',[0,0,0]));R=rigs.rot(*s.get('rot',[0,0,0]));rad=level(s.get('radius'),f,track,2);t=f/p['fps']
        if kind==11:show=ease('outCubic',(f-s['from']+.5)/(s['to']-s['from']));k=1
        elif not s.get('reveal',True):show=1
        out.append([*at,*(R[:,0]*rad),*(R[:,2]*rad*s.get('aspect',1)),kind,math.radians(s.get('spin',24))*t,*s.get('color',[1.9,.5,.3]),*s.get('color2',s.get('color',[1.9,.5,.3])),level(s.get('power'),f,track)*k,show*(2.5 if kind==20 else 1.08 if kind!=11 else 1),i*37])
    return np.asarray(out,np.float32)
def beams(p,f,track):
    out=[]
    for i,s in enumerate(p.get('beams',[])):
        show,k=window(s,f,3,3)
        if k<=0:continue
        a,b=place(p,s['start'],f,track),place(p,s['end'],f,track);laser=s.get('style','lightning')!='lightning'
        if laser:b=a+(b-a)*show
        out.append([*a,*b,s.get('width',.05),0 if laser else s.get('jitter',1),2 if laser else s.get('segments',22),s.get('rate',18),0 if laser else s.get('branches',4),*s.get('color',[.6,1.2,1.9]),level(s.get('power'),f,track)*k,s.get('seed',i*13+1),int(laser),s.get('taper',.1 if laser else .3)])
    return np.asarray(out,np.float32)
def trails(p,f,track):
    out=[]
    for s in p.get('trails',[]):
        life=s.get('life',7);a,b=s.get('from',0),s.get('to',1e9)
        if not a<=f<b+life:continue
        ts=np.arange(min(f,b),max(a,f-life),-.25)
        if len(ts)<3:continue
        g=s.get('gear');pts=[]
        for t in ts:
            if g:
                q=entity(p,s,t,track)[2].get(g)
                if not q:break
                pts.append([*(q['base']+(q['tip']-q['base'])*s.get('inner',.35)),*q['tip']])
            else:q=place(p,s,t,track);w=np.array([0,s.get('width',.12),0]);pts.append([*(q-w),*(q+w)])
        if len(pts)>=3:
            q=np.asarray(pts,np.float32);age=(f-ts[0])/life;keep=max(3,int(len(q)*(1-max(0,age)))) if age>0 else len(q)
            out.append((np.ascontiguousarray(q[:keep]),np.asarray(s.get('color',[1.9,.5,.2]),np.float32),s.get('power',1.),{'solid':0,'fire':1,'digital':2}[s.get('style','solid')]))
    return out
def rubble(p,frame,f,e,track):
    buf=np.zeros((512,14),np.float32)
    for i,d in enumerate(p.get('debris',[])):
        age=(f-d['frame'])/p['fps']
        if not 0<=age<d.get('life',2)*1.4:continue
        at=np.asarray(d['at'],np.float32);push=np.asarray(d.get('push',[0,0,0]),np.float32);n=e.fx_debris(P(at),min(512,d.get('count',30)),d.get('seed',i+5),age,d.get('speed',3),d.get('up',3.5),d.get('gravity',15),d.get('life',2),d.get('size',.11),d.get('bounce',.32),P(push),d.get('spread',1),P(buf))
        key=materials.faces(d['block'])[1];im=e.tiles[key][0];w=im.shape[1];step=5/16
        for j in range(n):
            q=buf[j];r=(j*7919+i*13)%121/121*(1-step);z=(j*104729+i*7)%113/113*(1-step)*w/im.shape[0];uv=np.tile(np.array([r,z,r+step,z+step*w/im.shape[0]],np.float32),(6,1))
            if frame.next>=8192:return
            frame.surfaces.append((frame.next,im,uv));frame.rows.append([*q[:3],q[12],q[12],q[12],*q[3:12],0,0,1,1,1,0,0,0,0,0,0,0,0,frame.next,0,0,1,1,1,0,0]);frame.next+=1
def pad(rows):
    """Legacy 30-float rows gain neutral glow, tint, cap and flash columns."""
    return [[*r,0,1,1,1,r[16],0] if len(r)==30 else r for r in rows]
def prepare(p,horizon):
    if p.get('_ready'):return
    p['_cache']={};expand(p);p['_emitters']=compile_emitters(p,horizon);p['_ready']=True
def evaluate(p,pixels,e,frame,seek,legacy_pose,track,rotation):
    prepare(p,p['shots'][-1]['range'][1]);r=p['render'];W,H,N=r['width'],r['height'],r['samples'];ratio=p['fps']/r.get('fps',p['fps']);center=(frame+.5)*ratio
    shot=next((s for s in p['shots'] if s['range'][0]<=center<s['range'][1]),p['shots'][-1]);a,b=shot['range'];light=p.get('light',{});out=scratch(e,'out',(H,W,3));out[:]=0;buf=scratch(e,'buf',(H,W,3)) if N>1 else out;depth=scratch(e,'depth',(H,W))
    for i in range(N):
        f=max(a,min(b-1e-6,center+((i+.5)/N-.5)*r['shutter']/360*ratio));t=f/p['fps'];seek(e,f);cam,roll=camera(p,shot,f,track);p['_cam']=cam;post,env=shaders.resolve(p,shot,f,track)
        u=(i+.5)/N;v=((i*max(1,N-1))%N+.5)/N
        if N==3:v=[.5,.833333,.166667][i]
        sun=np.array(env['sun'],float)+light.get('softness',.03)*np.array([u-.5,0,v-.5]);sun/=np.linalg.norm(sun)
        data=np.array([*cam,*sun,1,0,env['intensity'],env['fog'],t,u,v,roll],np.float32);world=np.array([x for k,n in shaders.SKY_FIELDS for x in (env[k] if n==3 else [env[k]])],np.float32);e.environment(P(world),len(world))
        fr=rigs.Frame(64);fr.rows=pad(performance.animate(p,pixels,f,e,track,rotation));fr.next+=len(fr.rows)
        for j,act in enumerate(p['actors']):
            if act.get('from',0)<=f<act.get('to',1e9):
                if act.get('rig')=='pro':rigs.actor(fr,act,j,f,p['fps'],track,None)
                else:fr.rows+=pad(legacy_pose(act,j,f))
        for c in p.get('creatures',[]):
            if c.get('from',0)<=f<c.get('to',1e9):rigs.creature(fr,c,f,p['fps'],track)
        rubble(p,fr,f,e,track)
        for index,tex,uv in fr.surfaces:e.surface(index,tex.shape[1],tex.shape[0],tex.ctypes.data,uv.ctypes.data)
        lamps=[list(map(float,l)) for l in np.asarray(e.lampdata,float).reshape(-1,7)] if getattr(e,'lampdata',None) is not None and e.lampdata.size else []
        for entry in p.get('particles',[]):
            if entry.get('preset') in particles.LAMPS or entry.get('preset') in particles.FLASHES:
                src=entry.get('attach') or entry.get('position') or entry.get('at');q=place(p,src,f,track)+np.asarray(entry.get('offset',[0,0,0]))+[0,.35,0];l=particles.lamps(entry,f,p['fps'],p['shots'][-1]['range'][1],q)
                if l:lamps.append(l)
        for l in p.get('lamps',[]):
            show,k=window(l,f,4,4)
            if k>0:q=place(p,l.get('attach') or l.get('position') or l['at'],f,track);lamps.append([*q,*(np.array(l.get('color',[1.5,1,.6]))*level(l.get('power'),f,track)*k*show*(1-l.get('flicker',0)*(.5+.5*math.sin(t*23+q[0])))),l.get('radius',6)*(1 if l.get('halo') else -1)])
        lamps=np.asarray(sorted(lamps,key=lambda l:np.sum((np.array(l[:3])-cam[3:6])**2))[:24],np.float32).reshape(-1,7);e.lampdata=lamps;e.lights(len(lamps),P(lamps))
        rig=np.asarray(fr.rows,np.float32).reshape(-1,rigs.ROW)
        if not (np.isfinite(rig).all() and np.isfinite(data).all()):raise ValueError('Invalid geometry or camera')
        buf[:]=0;e.paint(P(rig),len(rig),P(pixels),P(data),W,H,r['spatial'],P(buf),P(depth));vw=view(cam,roll,H)
        s=sigils(p,f,track)
        if len(s):e.fx_sigils(P(s),len(s),P(vw),t,W,H,P(buf),P(depth),1.)
        for q,c,power,style in trails(p,f,track):e.fx_ribbon(P(q),len(q),P(c),power,style,P(vw),t,W,H,P(buf),P(depth),1.)
        em,paths=emitters(p,f,track)
        if em is not None:amb=np.clip(np.array(env['ambient'])*1.15+np.array(env['sunCol'])/255*env['intensity']*.4,0,1.5).astype(np.float32);e.fx_particles(P(em),len(em),P(paths),P(vw),t,W,H,P(amb),P(buf),P(depth),1.)
        s=beams(p,f,track)
        if len(s):e.fx_beams(P(s),len(s),P(vw),t,W,H,P(buf),P(depth),1.)
        if buf is not out:out+=buf
    if N>1:out/=N
    post['time']=t
    if post.get('rays',0)>0:
        q=screen(vw,cam[:3]+np.array(env['sun'])*100,W,H)
        if q and abs(q[0])<1.6 and abs(q[1])<1.2:post['raysX'],post['raysY']=q[0]*H/W+.5,q[1]+.5;post['rays']*=max(0,1-max(0,abs(q[0])-.7))
        else:post['rays']=0
    blur=shot.get('aperture',0) if not isinstance(shot.get('aperture'),list) else float(track(shot['aperture'],f)[0])
    if blur:post['aperture']=blur;fo=shot.get('focus');post['focus']=float(np.linalg.norm(place(p,fo,f,track)-cam[:3])) if isinstance(fo,dict) else level(fo,f,track,float(np.linalg.norm(cam[3:6]-cam[:3])))
    n=0
    for s in p.get('waves',[]):
        age=(f-s['frame'])/p['fps'];life=s.get('life',.75)
        if 0<=age<life and n<4:
            q=screen(vw,s['at'],W,H)
            if q:zoom=min(2.5,6/q[2]);post.update({'wave%dX'%n:q[0],'wave%dY'%n:q[1],'wave%dR'%n:age*s.get('speed',1.4)*zoom,'wave%dW'%n:.07*zoom+.05*age,'wave%dA'%n:s.get('strength',.04)*(1-age/life)**1.5*zoom});n+=1
    params=np.array([post.get(k,0) for k in shaders.FIELDS],np.float32);img=np.empty((H,W,3),np.uint8);e.fx_post(P(out),P(depth),W,H,P(params),P(img))
    return Image.fromarray(img)
