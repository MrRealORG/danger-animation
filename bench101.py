"""Run from v10.1 with a path to an unpacked, unmodified Danger10."""
import os,sys,time,subprocess,json,hashlib,statistics
from pathlib import Path
def worker():
    sys.path.insert(0,os.getcwd())
    import render7,danger,studio10,hdr
    hdr.library(cpu_only=True) # exclude compiler
    start=time.perf_counter()
    job=render7.setup('cola.json',size=(216,384),samples=1,spatial=2,frame_cache=0)
    studio10.enable(job['p'])
    e=render7.open_engine(job)['engine']
    result={'load':time.perf_counter()-start,'seconds':[],'rgb':[]}
    for i in [65,78,114,150,165,249]:
        t=time.perf_counter()
        im=danger.render_base(job['p'],job['pixels'],e,i)
        result['seconds'].append(time.perf_counter()-t)
        result['rgb'].append(hashlib.sha256(im.tobytes()).hexdigest())
    print(json.dumps(result))
if __name__=='__main__':
    if sys.argv[1]=='worker':worker()
    else:
        paths=[Path(sys.argv[1]).resolve(),Path(__file__).parent.resolve()]
        env=dict(os.environ,OMP_NUM_THREADS='8',OPENBLAS_NUM_THREADS='1')
        data=[[],[]]
        for k in [0,1,1,0]:
            r=json.loads(subprocess.check_output([sys.executable,str(Path(__file__).resolve()),'worker'],cwd=paths[k],env=env))
            data[k].append(r)
            assert r['rgb']==data[0][0]['rgb']
        summary={}
        for label,fn in [('cold_6',lambda x:sum(x['seconds'])),('frames_2_to_6',lambda x:sum(x['seconds'][1:])),('including_load',lambda x:x['load']+sum(x['seconds']))]:
            a,b=[statistics.mean(map(fn,r)) for r in data]
            summary[label]=dict(v10=a,v101=b,speedup=a/b)
        print(json.dumps(dict(summary=summary,raw=data),indent=2))
