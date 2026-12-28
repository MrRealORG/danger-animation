"""Run from a Linux PC or Colab. Defaults to a fresh native portrait UHD film."""
import os, argparse
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
p=argparse.ArgumentParser()
p.add_argument('--gpu',action='store_true',help='require CUDA, T4 device lens')
p.add_argument('--size',default='portrait4k')
p.add_argument('--quality',default='studio',choices=['draft','balanced','studio','master'])
p.add_argument('--fps',type=int,default=30,choices=[30,60])
p.add_argument('--still',type=int,help='Only render this output frame number as a PNG')
p.add_argument('--out',default='Last-Sip-IMI-4K.mp4')
p.add_argument('--resume',action='store_true',help='Reuse complete one-second video chunks from interrupted export')
p.add_argument('--audio',default='imitadora-edit.wav',help='Optional local audio file')
a=p.parse_args()
if a.gpu:os.environ.update(DANGER_REQUIRE_GPU='1',DANGER_T4='1')
os.environ.setdefault('OMP_NUM_THREADS',str(os.cpu_count() or 4))
import render7
job=render7.setup('cola.json',size=render7.size_of(a.size),fps=a.fps,quality=a.quality,cpu=not a.gpu,frame_cache=0)
job['fresh']=not a.resume
import beat_cola
import studio10
studio10.enable(job['p'])
beat_cola.install(job)
if a.still is not None:
 if not 0<=a.still<job['frames']:p.error('Still outside film')
 render7.frame(job,a.still).save(f'Last-Sip-{a.still}.png')
else:
 render7.render(job,a.out,codec='x264',crf=15,audio=a.audio if Path(a.audio).is_file() else None,gain=.99,log=lambda x:print(x,flush=True),keep=a.resume)
