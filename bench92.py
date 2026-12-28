"""Fresh CPU timing, independent worlds, matching samples, alternating order."""
import sys,os,json,argparse,subprocess,time
from pathlib import Path
from bench9 import request
import numpy as np
from PIL import Image

def worker():
    sys.path.insert(0,os.getcwd())
    import render7
    for line in sys.stdin:
        op,arg=json.loads(line)
        t=time.perf_counter()
        if op=='load':
            job=render7.setup(arg,size=(480,270),threads=4,quality='studio',look='studio',frame_cache=0)
            render7.open_engine(job)
            assert job['core']==(480,270) and job['device'].startswith('CPU')
        else:
            frame=render7.frame(job,arg[0])
        ms=1000*(time.perf_counter()-t)
        if op!='load': frame.save(arg[1])
        print('@'+str(round(ms,3)),flush=True)

def run():
    # Make both workers use the same logical CPUs, including the main thread.
    allowed=sorted(os.sched_getaffinity(0))
    if len(allowed)<4:raise RuntimeError('Requires four CPU cores')
    os.sched_setaffinity(0,allowed[:4])
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline",type=Path)
    parser.add_argument("--frames",type=int,default=12)
    parser.add_argument("--out",type=Path,default=Path("output/compare92"))
    a=parser.parse_args()
    if not 2<=a.frames<=60: parser.error("Use 2 to 60 frames")
    a.out=a.out.resolve()
    a.out.mkdir(exist_ok=True,parents=True)
    procs=[]
    try:
        for path in (a.baseline,Path(__file__).resolve().parent):
            proc=subprocess.Popen([sys.executable,'-B',str(Path(__file__).resolve()),'worker'],cwd=path,
                stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,env={**os.environ,
                'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'4','OMP_WAIT_POLICY':'PASSIVE','OMP_PROC_BIND':'true','OMP_PLACES':",".join("{%d}"%i for i in allowed[:4]),
                'DANGER_GPU':'0','DANGER_REQUIRE_GPU':'0','DANGER8_PORTABLE':''})
            procs.append(proc)
        for scene in ('v7/face-closeup','v82/pulse'):
            times=[[],[]];diff=[];setup=[]
            for p in procs: setup.append(request(p,'load','scenes/'+scene+'.d7'))
            for i in range(a.frames):
                paths=[a.out/f'{Path(scene).name}-{v}-{i:03}.png' for v in range(2)]
                for v in ([1,0] if i%2 else [0,1]):
                    times[v].append(request(procs[v],'frame',[26+i,str(paths[v])]))
                x,y=[np.asarray(Image.open(p),dtype=int) for p in paths]
                diff.append([int(abs(x-y).max()),int(np.any(x!=y,axis=2).sum())])
            total=[setup[i]+sum(times[i]) for i in range(2)]
            print(json.dumps(dict(scene=scene,first=26,size=[480,270],quality='studio',threads=4,cpus=allowed[:4],
                setup_ms=setup,times_ms=times,total_ms=total,speedup=total[0]/total[1],
                after_first_ratio=sum(times[0][1:])/sum(times[1][1:]),rgb_peak_pixels=diff)),flush=True)
    finally:
        for p in procs:
            p.stdin.close()
            p.wait()

if __name__=='__main__':
    if sys.argv[1:]==['worker']:worker()
    else:run()
