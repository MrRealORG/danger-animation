"""Matched 1080p v8.1 vs v8.2. Two persistent processes, alternating AB/BA."""
import argparse,json,os,statistics,subprocess,sys,tempfile,time
from pathlib import Path
import numpy as np
from bench8 import cases,request

def worker():
    sys.path.insert(0,os.getcwd())
    import render7
    gpu=os.environ['DANGER_REQUIRE_GPU']=='1'
    for line in sys.stdin:
        op,a,path=json.loads(line)
        if op=='load':
            job=render7.setup(a,size=(1920,1080),samples=2,spatial=2,adaptive=False,scale=1.,threads=4,cpu=not gpu)
            render7.open_engine(job)
            if tuple(job['core'])!=(1920,1080):raise RuntimeError('Not native resolution')
            print('@'+job['device'],flush=True)
        else:
            start=time.perf_counter()
            image=render7.frame(job,a)
            ms=(time.perf_counter()-start)*1000
            if gpu!=bool(getattr(job['engine'].lib,'gpu',False)):raise RuntimeError('Unexpected rendering backend')
            if image.size!=(1920,1080):raise RuntimeError('Incorrect image size')
            if path:np.save(path,np.asarray(image))
            print('@'+str(ms),flush=True)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('baseline81',type=Path)
    ap.add_argument('--gpu',action='store_true')
    ap.add_argument('--repeats',default=2,type=int)
    ap.add_argument('--case',choices=list(cases))
    a=ap.parse_args()
    if a.repeats<2 or a.repeats%2:ap.error('Use an even repeat count >=2')
    mode=str(int(a.gpu));ps=[]
    try:
        for folder in (a.baseline81,Path(__file__).resolve().parent):
            ps.append(subprocess.Popen([sys.executable,str(Path(__file__).resolve()),'worker'],cwd=folder,
              stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,
              env={**os.environ,'OMP_NUM_THREADS':'4','OPENBLAS_NUM_THREADS':'1','DANGER_GPU':mode,'DANGER_REQUIRE_GPU':mode}))
        with tempfile.TemporaryDirectory() as tmp:
            for name,(scene,frames) in cases.items():
                if a.case and a.case!=name:continue
                devices=[]
                for p in ps:
                    devices.append(request(p,'load',scene))
                    request(p,'frame',frames[0])
                runs=[[],[]];diffs=[]
                files=[tmp+'/a.npy',tmp+'/b.npy']
                for rep in range(a.repeats):
                    for k,f in enumerate(frames):
                        for i in ([0,1] if (rep+k)%2==0 else [1,0]):
                            runs[i].append(float(request(ps[i],'frame',f,files[i] if rep==0 else None)))
                        if not rep:
                            old,new=map(np.load,files)
                            if min(old.std(),new.std())<2:raise RuntimeError('Nearly blank frame')
                            d=np.abs(old.astype(np.int16)-new)
                            diffs.append(dict(frame=f,maximum=int(d.max()),mean=float(d.mean()),channels_over_1=int((d>1).sum())))
                x,y=map(statistics.median,runs)
                print(json.dumps(dict(scene=name,size=[1920,1080],devices=devices,samples=[2,2],frames=frames,
                    median_ms=[round(x,2),round(y,2)],speedup=round(x/y,3),differences=diffs,
                    times_ms=[[round(t,2) for t in r] for r in runs])),flush=True)
    finally:
        for p in ps:p.stdin.close();p.wait()

if __name__=='__main__':
    if sys.argv[1:2]==['worker']:worker()
    else:main()
