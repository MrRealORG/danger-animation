"""Native Bloodshot clock, with portable reference math for machines without Blood."""
import ctypes as C
import os,platform
from pathlib import Path
lib=None
path=Path(__file__).with_name('libdanger8.so')
if platform.system()=="Linux" and platform.machine()=="x86_64" and path.exists() and not os.getenv('DANGER8_PORTABLE'):
    lib=C.CDLL(str(path))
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
