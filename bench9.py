"""Alternate two warmed CPU workers on identical Pulse frames, no encoding or I/O timed."""
import argparse, json, os, statistics, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def worker():
    sys.path.insert(0,os.getcwd())
    import render7, motion82, clock8
    for line in sys.stdin:
        op,arg = json.loads(line)
        if op == 'load':
            job=render7.setup('scenes/v82/pulse.d7',size=(480,270),cpu=True,threads=4,**arg)
            assert job['core']==(480,270)
            render7.open_engine(job)
            render7.frame(job,22)
            result=[job['device'],clock8.native_motion,getattr(clock8,'cinema',False),getattr(clock8,'turbo',False)]
        elif op == 'motion':
            plan=json.loads(motion82.EXAMPLE.read_text())
            plan['fps']=120
            fn=motion82.compile_plan
            fn(plan)
            start=time.perf_counter()
            for _ in range(20):
                fn(plan)
            result=(time.perf_counter()-start)*50
        else:
            start=time.perf_counter()
            image=render7.frame(job,arg[0])
            result=(time.perf_counter()-start)*1000
            if arg[1]:
                image.save(arg[1])
        print('@'+json.dumps(result),flush=True)

def request(proc,op,arg):
    print(json.dumps([op,arg]),file=proc.stdin,flush=True)
    for line in proc.stdout:
        if line.startswith('@'):
            return json.loads(line[1:])
    raise RuntimeError('Benchmark worker exited early')

def main():
    import numpy as np
    from PIL import Image
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('baseline',type=Path)
    ap.add_argument('--frames',type=Path,default=Path('output/bench9'))
    ap.add_argument('--repeat',type=int,default=2)
    ap.add_argument('--clip',action='store_true',help='Compare 60 consecutive frames and save both PNG sequences')
    a=ap.parse_args()
    if a.repeat<2 or a.repeat%2:ap.error('Use a positive even repeat count')
    out=a.frames.resolve()
    out.mkdir(parents=True,exist_ok=True)
    runs=[]
    try:
        for folder in (a.baseline,ROOT):
            runs.append(subprocess.Popen([sys.executable,'-B',str(Path(__file__).resolve()),'worker'],
                cwd=folder,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,
                env={**os.environ,'OMP_NUM_THREADS':'4','OPENBLAS_NUM_THREADS':'1','OMP_WAIT_POLICY':'PASSIVE',
                     'DANGER_GPU':'0','DANGER_REQUIRE_GPU':'0','DANGER8_PORTABLE':''}))
        fixed=dict(samples=2,spatial=3,adaptive=False)
        for case,settings in [
            ('fixed',[fixed,fixed]),('adaptive',[dict(fixed,adaptive=True),dict(quality='studio')]),
            ('studio',[fixed,dict(quality='studio',look='studio')]),
            ('swift',[fixed,dict(quality='swift',look='studio')]),('motion120',None)]:
            if a.clip and case!='studio':
                continue
            rows=[[],[]]; errors=[]; devices=[]
            if settings:
                devices=[request(p,'load',s) for p,s in zip(runs,settings)]
                if not devices[1][2]:raise RuntimeError('Blood v9 library required for comparison')
            for rep in range(1 if a.clip else a.repeat):
                for j,f in enumerate(range(12,72) if a.clip else [24,32,46,65]):
                    names=[out/f'{case}-{i}-{f}.png' for i in range(2)]
                    for i in ([1,0] if (j+rep)%2 else [0,1]):
                        ms=request(runs[i],'frame',[f,str(names[i]) if not rep else None]) if settings else request(runs[i],'motion',None)
                        rows[i].append(round(ms,4))
                    if not rep and settings:
                        diff=np.abs(np.asarray(Image.open(names[0]),dtype=int)-np.asarray(Image.open(names[1]),dtype=int))
                        errors.append([round(float(diff.mean()),3),int(diff.max())])
            print(json.dumps(dict(case=case,settings=settings,workers=devices,times_ms=rows,
                medians_ms=[round(statistics.median(r),3) for r in rows],
                total_ratio=round(sum(rows[0])/sum(rows[1]),3),rgb_mean_max=errors)),flush=True)
    finally:
        for p in runs:
            p.stdin.close()
            p.wait()

if __name__=='__main__':
    if sys.argv[1:]==['worker']:worker()
    else:main()
