"""Colab and Linux batch runner. Render locally and stream full-resolution RGB into FFmpeg."""
import argparse,json,subprocess,sys
from pathlib import Path
import numpy as np
from PIL import Image

ROOT=Path(__file__).resolve().parent

def run(command,scene,*args):
    cmd=[sys.executable,'-u','danger.py',command,'--scene',str(scene),*map(str,args)]
    last={}
    with subprocess.Popen(cmd,cwd=ROOT,stdout=subprocess.PIPE,text=True) as process:
        for line in process.stdout:
            try: event=json.loads(line)
            except ValueError:
                print(line.strip());continue
            if 'project' in event: print(event['settings'],event['frames'],'frames',flush=True)
            if 'frame' in event or 'movie' in event or 'error' in event:print(event,flush=True)
            last=event
        if process.wait():raise RuntimeError(last.get('error','Render failed. See log above.'))
    return last

def compare(scene,frame,out):
    # Use the identical scene, sample count and frame for both backends.
    out=Path(out)
    args=['--out',out,'--frame',frame,'--res','320x180','--samples',3,'--spatial',2]
    results=[]
    for backend in ('--cpu','--require-gpu'):
        result=run('frame',scene,backend,*args)
        with Image.open(ROOT/result['file']) as im:results.append(np.array(im,dtype=np.float32))
    error=np.abs(results[0]-results[1])
    mae=float(error.mean())
    print(f'{scene} | CPU vs CUDA mean absolute channel error {mae:.2f}/255')
    if mae>8 or results[1].std()<3:raise RuntimeError('Inspect the comparison PNGs before rendering. CUDA quality check failed.')
    return mae

def resolution(render,short_side):
    w,h=render['width'],render['height']
    scale=short_side/min(w,h)
    return f'{2*round(w*scale/2)}x{2*round(h*scale/2)}'

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('command',choices=['verify','preview','render'])
    ap.add_argument('--scene',type=Path,default=Path('scenes/cast-show.json'))
    ap.add_argument('--out',type=Path,default=Path('output/colab'))
    ap.add_argument('--size',type=int,choices=[720,1080,1440,2160],default=1080)
    ap.add_argument('--fps',type=int,choices=[24,30,60,120])
    ap.add_argument('--samples',type=int,default=4)
    ap.add_argument('--spatial',type=int,default=2,choices=[1,2,4])
    ap.add_argument('--frame',type=int,default=0)
    ap.add_argument('--music',type=Path)
    ap.add_argument('--music-delay',type=float,default=0)
    ap.add_argument('--music-gain',type=float,default=-7.1)
    a=ap.parse_args()
    scene=a.scene.resolve();out=a.out.resolve()
    if a.command=='verify':
        compare('scenes/expressions.json',13,out)
        compare('scenes/villains.json',16,out)
        return
    render=json.loads(scene.read_text(encoding='utf-8-sig')).get('render',{})
    args=['--require-gpu','--out',out,'--res',resolution(dict({'width':1280,'height':720},**render),a.size),
          '--samples',a.samples,'--spatial',a.spatial]
    if a.fps:args+=['--fps',a.fps]
    if a.command=='preview':
        result=run('frame',scene,*args,'--frame',a.frame)
        print(result['file'])
    else:
        if a.music:args+=['--music',a.music.resolve(),'--music-delay',a.music_delay,'--music-gain',a.music_gain]
        result=run('render',scene,*args,'--stream')
        print(result['movie'])

if __name__=='__main__':main()
