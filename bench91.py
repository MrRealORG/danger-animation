"""v9 vs 9.1. Separate processes, identical CPU jobs, alternating frame order."""
import sys, os, subprocess, json, argparse, statistics
from pathlib import Path
from bench9 import request,worker
import numpy as np
from PIL import Image

def compare():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('baseline',type=Path)
    ap.add_argument('--frames',type=int,default=30)
    ap.add_argument('--out',type=Path,default=Path('output/bench91'))
    a=ap.parse_args()
    if not 2<=a.frames<=70:ap.error('Use 2..70 frames')
    out=a.out.resolve()
    out.mkdir(exist_ok=True,parents=True)
    procs=[]; devices=[]; times=[[],[]]; motion=[[],[]]; differences=[]
    try:
        for root in (a.baseline,Path(__file__).resolve().parent):
            p=subprocess.Popen([sys.executable,'-B',str(Path(__file__).resolve()),'worker'],
                cwd=root,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,
                env={**os.environ,'OMP_NUM_THREADS':'4','OPENBLAS_NUM_THREADS':'1','OMP_WAIT_POLICY':'PASSIVE',
                     'DANGER_GPU':'0','DANGER_REQUIRE_GPU':'0','DANGER8_PORTABLE':''})
            procs.append(p)
            devices.append(request(p,'load',dict(quality='studio',look='studio')))
        if devices[0][3] or not devices[1][3]:raise RuntimeError("Require v9 baseline and native Blood Turbo candidate")
        for i in range(a.frames):
            paths=[out/f'{v}-{i:03d}.png' for v in range(2)]
            for v in ([0,1] if i%2==0 else [1,0]):
                times[v].append(round(request(procs[v],'frame',[20+i,str(paths[v])]),3))
            delta=np.abs(np.asarray(Image.open(paths[0]),dtype=int)-np.asarray(Image.open(paths[1]),dtype=int))
            differences.append([int(delta.max()),int(np.any(delta,axis=2).sum())])
        for i in range(10):
            for v in ([0,1] if i%2==0 else [1,0]):
                motion[v].append(round(request(procs[v],'motion',None),4))
        print(json.dumps(dict(workers=devices,scene='Pulse',first=20,count=a.frames,quality='studio',
            dimensions=[480,270],times_ms=times,motion120_ms=motion,
            rgb_peak_and_pixels_changed=differences,total_ms=list(map(sum,times)),
            render_ratio=sum(times[0])/sum(times[1]),motion_ratio=statistics.median(motion[0])/statistics.median(motion[1]))))
    finally:
        for p in procs:
            p.stdin.close()
            p.wait()

if __name__=='__main__':
    if sys.argv[1:]==['worker']:worker()
    else:compare()
