"""Run in the v8 tree with a pristine v7 checkout as the sole argument."""
import sys,os,statistics,json,time,subprocess,tempfile
from pathlib import Path
import numpy as np

cases={'wrong-floor':('films/wrong-floor/wrong-floor-v7.d7',[21,262,421]),
       'face':('scenes/v7/face-closeup.d7',[14,50,106]),
       'locks':('scenes/v7/scale-lock.d7',[10,47,74])}

def worker():
    sys.path.insert(0,os.getcwd())
    import render7
    for line in sys.stdin:
        op,a,path=json.loads(line)
        if op=='load':
            job=render7.setup(a,size=(360,360),samples=2,spatial=2,adaptive=False,threads=4)
            print('@ready',flush=True)
        else:
            start=time.perf_counter()
            image=render7.frame(job,a)
            ms=(time.perf_counter()-start)*1000
            if path:np.save(path,np.asarray(image))
            print('@'+str(ms),flush=True)

def request(proc,op,value,path=None):
    proc.stdin.write(json.dumps([op,value,path])+'\n');proc.stdin.flush()
    for line in proc.stdout:
        if line.startswith('@'):return line[1:].strip()
    raise RuntimeError('Worker stopped')

def main():
    ps=[]
    try:
        for folder in (sys.argv[1],Path(__file__).resolve().parent):
            ps.append(subprocess.Popen([sys.executable,str(Path(__file__).resolve()),'worker'],cwd=folder,
              stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,
              env={**os.environ,'OMP_NUM_THREADS':'4','OPENBLAS_NUM_THREADS':'1','DANGER_GPU':'0'}))
        with tempfile.TemporaryDirectory() as tmp:
            for name,(scene,frames) in cases.items():
                for p in ps:
                    request(p,'load',scene)
                    for f in frames:request(p,'frame',f)
                runs=[[],[]];diffs=[]
                files=[tmp+'/a.npy',tmp+'/b.npy']
                for rep in range(4):
                    for k,f in enumerate(frames):
                        for i in ([0,1] if (rep+k)%2==0 else [1,0]):
                            runs[i].append(float(request(ps[i],'frame',f,files[i] if rep==0 else None)))
                        if not rep:diffs.append(abs(np.load(files[0]).astype(int)-np.load(files[1])))
                x,y=map(statistics.median,runs)
                print(json.dumps(dict(scene=name,frames=frames,median_ms=[round(x,2),round(y,2)],speedup=round(x/y,3),
                  max_delta=int(np.max(diffs)),mean_delta=float(np.mean(diffs)),times_ms=[[round(t,2) for t in r] for r in runs])),flush=True)
    finally:
        for p in ps:p.stdin.close();p.wait()

if __name__=='__main__':
    if sys.argv[1]=='worker':worker()
    else:main()
