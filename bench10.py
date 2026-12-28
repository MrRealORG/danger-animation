"""Fresh, paired CPU renders. No PNG reads, encoding or startup in timings."""
import os
os.environ.setdefault('OMP_NUM_THREADS','4')
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import time, json, statistics
import numpy as np
import render7, danger, studio10 as s
from pathlib import Path

def bench():
    job=render7.setup(Path(__file__).with_name('cola.json'),size=(216,384),samples=1,spatial=2,frame_cache=0)
    p=job['p']
    engine=render7.open_engine(job)['engine']
    def draw(i,mode):
        p['studio10']=mode
        start=time.perf_counter()
        im=danger.render_base(p,job['pixels'],engine,i)
        elapsed=time.perf_counter()-start
        assert im.size==(216,384)
        return elapsed
    draw(55,False);draw(56,True)
    pairs=[]
    for j,i in enumerate([65,78,114,150,165,249]):
        order=[False,True] if j%2==0 else [True,False]
        times={mode:draw(i,mode) for mode in order}
        pairs.append(dict(frame=i,classic=times[False],studio10=times[True]))
    hdr=np.random.default_rng(123).uniform(0,4,(720,1280,3)).astype(np.float32)
    grade={}
    orig=s.native
    try:
        for backend in ([True,False] if orig else [False]):
            s.native=backend
            ts=[]
            for i in range(8):
                t=time.perf_counter()
                result=s.film(hdr)
                ts.append(time.perf_counter()-t)
            grade['blood' if backend else 'numpy']=statistics.median(ts[1:])*1000
            if backend:ref=result
            elif orig:np.testing.assert_allclose(ref,result,atol=2.e-6)
    finally:s.native=orig
    return dict(scene='Last Sip',size=[216,384],cpu_threads=os.environ['OMP_NUM_THREADS'],samples=1,spatial=2,
                fresh=True,blood=orig,seconds=pairs,totals={k:sum(p[k] for p in pairs) for k in ('classic','studio10')},
                film_720p_median_ms=grade)

if __name__=='__main__':print(json.dumps(bench(),indent=2))
