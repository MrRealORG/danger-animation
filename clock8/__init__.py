"""Native Bloodshot clock, with portable reference math for machines without Blood."""
import ctypes as C
import os,platform
from pathlib import Path
lib=None
path=Path(__file__).with_name('libdanger8.so')
if platform.system()=="Linux" and platform.machine()=="x86_64" and path.exists() and not os.getenv('DANGER8_PORTABLE'):
    try:
        lib=C.CDLL(str(path))
        for symbol in ('settle','hit','spring','impulse','recoil','beat'):
            getattr(lib, 'danger_'+symbol)
    except (OSError, AttributeError):
        lib=None
if lib is not None:
    lib.danger_settle.argtypes=[C.c_float]
    lib.danger_hit.argtypes=[C.c_uint64]*3
    lib.danger_settle.restype=lib.danger_hit.restype=C.c_float

def settle(u):
    if lib:return lib.danger_settle(u)
    x=max(0.,min(1.,u))
    return x*x*x*(x*(6*x-15)+10)

def hit(t,start,duration):
    if min(t,start)<0 or duration<=0:raise ValueError("Invalid hit timing")
    if lib:return lib.danger_hit(t,start,duration)
    return 0 if t<start else max(0.,1-(t-start)/duration)**3

import math
native_motion = lib is not None and hasattr(lib,'danger_impulse')
if native_motion:
    F,U,D=C.c_float,C.c_uint64,C.c_double
    for name,args,ret in [('danger_recoil',[U,U,F],F),('danger_impulse',[U,U,F,F,F,F],F),
                          ('danger_spring',[F,F,F],F),('danger_beat',[D,D],D)]:
        fn=getattr(lib,name)
        fn.argtypes,fn.restype=args,ret

def beat_seconds(beat,bpm):
    if not 0 < bpm <= 1000 or not math.isfinite(beat):raise ValueError('Invalid beat clock')
    return lib.danger_beat(beat,bpm) if native_motion else beat*60/bpm

def impulse(t,amp=1.,decay=20.,omega=38.,duration=.22):
    if t<=0 or t>=duration:return 0.
    if native_motion:
        return lib.danger_impulse(round(t*1e9),0,amp,decay,omega,duration)
    tail=1-settle((t-duration*.62)/(duration*.38))
    return amp*math.exp(-decay*t)*math.sin(omega*t)*tail

def recoil(t,amp):
    if t<=0 or t>=.22:return 0.
    if native_motion:return lib.danger_recoil(round(t*1e9),0,amp)
    return impulse(t,amp)

def spring(t,hz=3.,damping=.55):
    """Unit step, underdamped through overdamped. Time in seconds."""
    if hz<=0 or damping<=0:raise ValueError('Positive frequency and damping required')
    if t<=0:return 0.
    if native_motion:return lib.danger_spring(t,hz,damping)
    x,z=math.tau*hz*t,damping
    if z<.9999:
        k=math.sqrt(1-z*z)
        return 1-math.exp(-z*x)*(math.cos(k*x)+z*math.sin(k*x)/k)
    if z>1.0001:
        k=math.sqrt(z*z-1);a,b=z-k,z+k
        return 1-(b*math.exp(-a*x)-a*math.exp(-b*x))/(2*k)
    return 1-(1+x)*math.exp(-x)

# v9 uses bounded, disjoint slices at the Blood ABI boundary.
from functools import lru_cache

cinema = lib is not None and all(hasattr(lib, 'danger_'+n) for n in ('curves','grade','budget'))
if cinema:
    lib.danger_curves.argtypes = [U, C.c_void_p, C.c_size_t]
    lib.danger_grade.argtypes = [C.c_void_p, C.c_size_t, F, F, F]
    lib.danger_budget.argtypes = [C.c_void_p, C.c_size_t]*2+[U,C.c_void_p,C.c_size_t]
    lib.danger_curves.restype = lib.danger_grade.restype = lib.danger_budget.restype = U

@lru_cache(maxsize=4)
def tables(fps):
    if not cinema:
        return None
    if fps not in (24,30,60,120):
        raise ValueError('Invalid motion sampling rate')
    n = fps*3//2 + 1
    out = (F*(3*n))()
    if lib.danger_curves(fps,out,len(out)) != n:
        raise RuntimeError('Blood failed to generate spring tables')
    return tuple(tuple(out[i:i+n]) for i in range(0,len(out),n))

def studio(image):
    """Grade a contiguous scene-linear RGB frame before the display transform."""
    import numpy as np
    if (image.dtype != np.float32 or image.ndim != 3 or image.shape[-1] != 3
            or not image.flags.c_contiguous or not image.flags.writeable or not image.flags.aligned):
        raise ValueError('Expected writable packed float32 RGB')
    if cinema:
        if lib.danger_grade(image.ctypes.data,image.size,0.14,0.975,0.94) != image.size:
            raise RuntimeError('Blood HDR grade failed')
        return
    image *= 2**0.14
    y = np.maximum(0, image @ np.array([.2126,.7152,.0722],np.float32))
    warm = y/(y+.45)
    for i,bal in enumerate((.95+.1*warm,1,1.1-.16*warm)):
        image[...,i] = ((y-.18)*.975+.18+(image[...,i]-y)*.94)/(1+.105*y)*bal

turbo = cinema and all(hasattr(lib, 'danger_'+n) for n in ('tiles','pose','chain','finish'))
if turbo:
    _slice = [C.c_void_p,C.c_size_t]
    lib.danger_pose.argtypes = _slice*2 + [D,C.c_uint32] + _slice
    lib.danger_chain.argtypes = _slice + [D]*7 + _slice
    lib.danger_tiles.argtypes = _slice*2 + [U] + _slice
    lib.danger_finish.argtypes = _slice*2 + [U,F,F] + _slice
    lib.danger_pose.restype = lib.danger_chain.restype = U
    lib.danger_tiles.restype = lib.danger_finish.restype = U

def pose(times, seq, fps, reduced):
    import numpy as np
    ts = np.array(times,np.float64)
    cues = np.array([[t,*values,kick] for t,_,values,kick in seq],np.float64)
    result = np.empty((len(times),6),np.float64)
    if lib.danger_pose(ts.ctypes.data,ts.size,cues.ctypes.data,cues.size,fps,reduced,
                       result.ctypes.data,result.size) != len(times):
        raise RuntimeError('Blood pose buffer rejected')
    return result.T.tolist()

def chain(history, t, offset, wind, gust, stiffness, drag, collide):
    data = (D*51)(*history)
    result = (D*2)()
    if lib.danger_chain(data,len(data),t,offset,wind,gust,stiffness,drag,
                         .05 if collide else -.2,result,2) != 2:
        raise RuntimeError('Blood chain buffer rejected')
    return result

def finish(rgb, depth, denoise, light):
    import numpy as np
    if not turbo:
        raise RuntimeError('Blood Turbo library required for denoise/contact lighting')
    if not (rgb.ndim==3 and rgb.shape[2]==3 and rgb.shape[:2]==depth.shape
            and all(x.dtype==np.float32 and x.flags.c_contiguous and x.flags.aligned for x in (rgb,depth))
            and 0<=denoise<=1 and 0<=light<=1):
        raise ValueError('Expected packed float32 RGB, matching depth and weights in [0,1]')
    out=np.empty_like(rgb)
    if lib.danger_finish(rgb.ctypes.data,rgb.size,depth.ctypes.data,depth.size,
                         depth.shape[1],denoise,light,out.ctypes.data,out.size)!=depth.size:
        raise RuntimeError('Blood HDR filter failed')
    return out
