"""Same scene, same settings, same machine: compare two engine folders.
python bench7.py OLD_ENGINE SCENE_IN_OLD NEW_SCENE LABEL FRAMES [--size 1080] [--samples 2] [--spatial 2]"""
import argparse, json, subprocess, sys, os, time
from pathlib import Path
RUN = r'''
import sys,time,json,resource,os;sys.path.insert(0,sys.argv[1]);import danger,numpy as np;from pathlib import Path;from PIL import Image
size,sa,sp=map(int,sys.argv[4:7]);fr=json.loads(sys.argv[3]);p,t,n=danger.readscene(Path(sys.argv[2]));p["render"].update(width=size,height=size,samples=sa,spatial=sp);p["render"].pop("adaptive",None);e=danger.engine(p);danger.evaluate(p,t,e,fr[0]);T=[]
for i in range(2):
  for f in fr:
    a=time.perf_counter();im=danger.evaluate(p,t,e,f);T.append(time.perf_counter()-a)
    if not i:im.save(f"{sys.argv[7]}-{f}.png")
print("@@"+json.dumps(dict(median_ms=round(float(np.median(T))*1000),p95_ms=round(float(np.percentile(T,95))*1000),peak_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss//1024,evaluations=len(T))))
'''
def run(engine, scene, frames, size, sa, sp, tag):
    o = subprocess.run([sys.executable, "-c", RUN, str(engine), str(scene), json.dumps(frames), str(size), str(sa), str(sp), tag], capture_output=True, text=True, env={**os.environ, "DANGER_GPU": "0"})
    if o.returncode: raise SystemExit(o.stderr[-2000:])
    return json.loads(o.stdout.split("@@")[1])
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); [ap.add_argument(x) for x in ("old", "old_scene", "new_scene", "label", "frames")]; ap.add_argument("--size", type=int, default=1080); ap.add_argument("--samples", type=int, default=2); ap.add_argument("--spatial", type=int, default=2); ap.add_argument("--tmp", default="/tmp/bench7"); a = ap.parse_args(); Path(a.tmp).mkdir(exist_ok=True); fr = [int(x) for x in a.frames.split(",")]; here = Path(__file__).resolve().parent
    A = run(a.old, a.old_scene, fr, a.size, a.samples, a.spatial, f"{a.tmp}/{a.label}-old"); B = run(here, a.new_scene, fr, a.size, a.samples, a.spatial, f"{a.tmp}/{a.label}-new")
    import numpy as np; from PIL import Image
    d = [np.abs(np.asarray(Image.open(f"{a.tmp}/{a.label}-old-{f}.png"), int) - np.asarray(Image.open(f"{a.tmp}/{a.label}-new-{f}.png"), int)) for f in fr]
    print(json.dumps(dict(label=a.label, size=a.size, samples=a.samples, spatial=a.spatial, frames=fr, old=A, new=B, speedup=round(A["median_ms"] / B["median_ms"], 2), mean_abs_difference=round(float(np.mean([x.mean() for x in d])), 4), max_difference=int(max(x.max() for x in d)))))
