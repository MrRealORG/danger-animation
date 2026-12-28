"""Danger Studio 10. Scene-linear Blood kernels and their portable equivalents."""
import ctypes as C
import math
import numpy as np
import clock8

lib = clock8.lib
native = clock8.turbo and all(hasattr(lib, "danger_"+s) for s in ("normals","inertia","film","ballistic"))
if native:
    buf = [C.c_void_p, C.c_size_t]
    lib.danger_ballistic.argtypes = buf + [C.c_double]*4 + buf
    lib.danger_ballistic.restype = C.c_size_t
    lib.danger_normals.argtypes = buf*4 + [C.c_float] + buf*2
    lib.danger_inertia.argtypes = buf + [C.c_double]*3 + buf
    lib.danger_film.argtypes = buf + [C.c_float] + buf
    lib.danger_normals.restype = lib.danger_inertia.restype = lib.danger_film.restype = C.c_size_t

def _buf(a):
    return a.ctypes.data, a.size

def enable(p):
    if p.get("studio10") is False:
        return
    p["studio10"] = True

def materials(rows,p):
    if not len(rows): return
    skin = (rows[:,22]>=0) & (rows[:,22]<64)
    valid = (rows[:,3:6].min(1)>.012) & (rows[:,25]<.5)
    width = np.clip(float(p.get('bevel10',.018)),0,.08)
    shine = np.clip(float(p.get('sheen10',.085)),0,1)
    rows[:,34] = np.where(valid, width*np.where(skin,1.,.64),0.)
    rows[:,35] = np.where(valid, shine*np.where(skin,.8,1.),0.)

native_topology=native and hasattr(lib,"danger_adjacency")
if native_topology:
    lib.danger_adjacency.argtypes=buf*5
    lib.danger_adjacency.restype=C.c_size_t

def adjacency(xyz):
    """Group canonical xyz bit patterns. Never reuse a previous pose."""
    n=len(xyz)
    if native and native_topology and 0<n<=8_000_000:
        slots=np.zeros(1<<(2*n-1).bit_length(),np.uint32)
        idx=np.empty(n,np.uint32)
        offsets=np.empty(n+1,np.uint32)
        order=np.empty(n,np.uint32)
        groups=lib.danger_adjacency(*_buf(xyz),*_buf(slots),*_buf(idx),*_buf(offsets),*_buf(order))
        if groups:return idx,offsets[:groups+1],order
    _,idx,count=np.unique(xyz.view("V12").ravel(),return_inverse=True,return_counts=True)
    idx=idx.ravel().astype(np.uint32)
    return idx,np.r_[0,count.cumsum()].astype(np.uint32),np.argsort(idx,kind="stable").astype(np.uint32)

def normals(arr,crease=55):
    """Build corner adjacency on deformed positions, independent of UV splits."""
    xyz = np.ascontiguousarray(arr[:,:9],np.float32).reshape(-1,3)
    if not len(xyz): return np.empty((0,9),np.float32)
    xyz[xyz==0]=0  # canonicalize signed zero
    limit = math.cos(math.radians(np.clip(crease,0,89.9)))
    idx,offsets,order=adjacency(xyz)
    out = np.empty_like(xyz)
    if native:
        faces = np.empty(len(xyz),np.float32)
        if lib.danger_normals(*_buf(xyz),*_buf(idx),*_buf(offsets),*_buf(order),limit,
                              *_buf(faces),*_buf(out)) != len(idx):
            raise RuntimeError("Blood rejected corner buffers")
    else:
        faces = np.cross(xyz[1::3]-xyz[::3],xyz[2::3]-xyz[::3])
        faces /= np.maximum(np.linalg.norm(faces,axis=1,keepdims=True),1e-15)
        out[:] = np.repeat(faces,3,axis=0)
        count=np.diff(offsets)
        for i in np.flatnonzero((count>1)&(count<=96)):
            ids = order[offsets[i]:offsets[i+1]]
            group = out[ids]
            out[ids] = (group @ group.T >= limit) @ group
        out /= np.maximum(np.linalg.norm(out,axis=1,keepdims=True),1e-15)
    return out.reshape(-1,9)

def film(rgb,power=.78):
    """Linear-light shape-preserving curve. Zero strength bypasses the pass."""
    power = float(np.clip(power,0.,1.))
    if power == 0: return rgb
    rgb = np.ascontiguousarray(rgb,np.float32)
    if rgb.ndim != 3 or rgb.shape[-1]!=3: raise ValueError("Expected RGB")
    if native:
        out = np.empty_like(rgb)
        if lib.danger_film(*_buf(rgb),power,*_buf(out))!=rgb.size:
            raise RuntimeError("Blood rejected RGB buffer")
        return out
    def curve(a,b,da,db,t):
        u=1-t
        return np.clip(u*u*((1+2*t)*a+t*da)+t*t*((1+2*u)*b-u*db),a,b)
    y = rgb @ np.array([.2126,.7152,.0722],np.float32)
    luminance = np.where(y<.18,curve(0,.219,.32,.18,y/.18),
        np.where(y<1,curve(.219,1,.82,.738,(y-.18)/.82),1+(y-1)*.9/(1+.045*np.maximum(0,y-1))))
    return rgb*(1+power*(np.divide(luminance,y,out=np.ones_like(y),where=y>0)-1))[...,None]

def spring(history,dt,hz=4.5,damping=.58):
    h=np.ascontiguousarray(history,np.float64)
    if h.ndim!=2 or not h.size or not (0<dt<=1 and 0<hz<=30 and 0<=damping<=5):
        raise ValueError("Expected nonempty sample x channel matrix and finite spring parameters")
    result=h[0].copy()
    if native:
        if lib.danger_inertia(*_buf(h),dt,hz,damping,*_buf(result))!=result.size:
            raise RuntimeError("Blood rejected spring history")
    else:
        v=np.zeros_like(result)
        w=2*math.pi*hz
        for goal in h[1:]:
            v=(v+dt*w*w*(goal-result))/(1+2*dt*damping*w+dt*dt*w*w)
            result+=dt*v
    return result

def inertia(st,a,f,m,t,pose,indices):
    """Finite history ends at f. Rewind, shutter subframes and cuts are independent."""
    n=a['name']
    controls=[]
    for name,index in indices.items():
        if index<1: continue
        name="body" if name=="spin" else name
        path=f'{n}.{name}.inertia'
        if path in st.tracks:
            strength=st.value(path,st.time('bone:'+n+'.'+name,t),0.)
            if strength: controls.append((index,strength))
    if not controls or f<=st.cut(f):return
    ids,weights=zip(*controls)
    ids=list(ids)
    # Source poses at 60 Hz, then four implicit substeps per interval. Clamp
    # history at the edit boundary to prevent pre-cut movement leaking through.
    times=np.maximum(st.cut(f), f-np.arange(30,-1,-1)*st.fps/60)
    samples,order=np.unique(times,return_inverse=True)
    keys=np.array([pose(st,a,u)[0][ids] for u in samples])[order].reshape(len(times),-1)
    keys=np.unwrap(keys,period=360,axis=0)
    dt=np.arange(4)[None,:,None]*.25
    h=(keys[:-1,None,:]*(1-dt)+keys[1:,None,:]*dt).reshape(120,-1)
    result=spring(np.vstack((h,keys[-1])),1/240,a.get("springHz",4.5),a.get("damping",.58))
    delta=np.clip((result-keys[-1]).reshape(-1,3),-38,38)
    m[ids]+=delta*np.asarray(weights)[:,None]

def ballistic(initial,seconds,gravity=9.81,bounce=.46,friction=.24):
    state=np.array(initial,np.float64)
    if (state.shape!=(6,) or not np.isfinite(state).all() or not np.isfinite(seconds)
        or seconds<0 or not 0<gravity<=1000 or not 0<=bounce<=.94 or not 0<=friction<=1):
        raise ValueError("Invalid ballistic flight parameters")
    out=state[:3].copy()
    if native:
        if lib.danger_ballistic(*_buf(state),seconds,gravity,bounce,friction,*_buf(out))!=3:
            raise RuntimeError("Blood rejected ballistic input")
    else:
        out[1]=max(0.,out[1])
        velocity=state[3:]
        for _ in range(256):
            vy=velocity[1]
            hit=(vy+math.sqrt(vy*vy+2*gravity*out[1]))/gravity
            dt=min(seconds,hit)
            out+=velocity*dt
            out[1]=max(0.,out[1]-.5*gravity*dt*dt)
            if seconds<=hit:break
            seconds-=hit
            out[1]=0.
            velocity*=1-friction
            velocity[1]=(gravity*hit-vy)*bounce
            if velocity[1]<.035:break
    return out
