"""Cut several dimensions into one film: python danger.py reel --scene reels/rift-run.json --preset hd

A reel lists scenes with a frame range, a transition and an optional title. Frames are
streamed to FFmpeg one world at a time, then muxed with a score cut to the same beats.
"""
import copy,json,math,os,subprocess,sys,time
from pathlib import Path
import danger as da,hdr,soundtrack
def plan(path):
    r=json.loads(Path(path).read_text());da.check(r.get('format')=='danger.reel.1','Wrong reel format');at=0;out=[]
    for c in r['clips']:
        src=Path(path).parent/c['scene'];lo,hi=c['range'];raw=json.loads(src.read_text());da.check(0<=lo<hi<=raw['shots'][-1]['range'][1],'Clip range outside '+src.name);fps=raw.get('fps',24)
        ev=[(at+(e['frame']-lo)/fps,e['preset']) for e in raw.get('emitters',[]) if 'frame' in e and lo<=e['frame']<hi];out.append(dict(c,path=src,start=at,events=ev,fps=fps));at+=(hi-lo)/fps
    return r,out,at
def frames(clip,args,settings,fps):
    p,px,_=da.readscene(clip['path']);p['render'].update(settings,fps=fps);lo,hi=clip['range'];p['_cut']={'range':[lo,hi],'in':clip.get('in'),'out':clip.get('out')};p['titles']=p.get('titles',[])+[dict(t,frame=lo+t.get('frame',0),until=lo+t.get('until',hi-lo)) for t in clip.get('titles',[])]
    if clip.get('look'):p['look']={**p.get('look',{}),**clip['look']}
    e=da.engine(p);n=round((hi-lo)*fps/p['fps']);first=round(lo*fps/p['fps'])
    for i in range(n):yield da.evaluate(p,px,e,first+i)
def main(args):
    path=args.scene if args.scene!=da.ROOT/'scene.json' else da.ROOT/'reels'/'rift-run.json';r,clips,seconds=plan(path);s=dict(width=1280,height=720,samples=2,shutter=180,spatial=1);s.update(r.get('render',{}))
    if args.preset:s.update(zip(da.KEYS,da.PRESETS[args.preset]))
    if args.res:w,h=args.res.lower().split('x');s.update(width=int(w),height=int(h))
    for k in da.KEYS:
        if getattr(args,k) is not None:s[k]=getattr(args,k)
    fps=args.fps or r.get('fps',24);os.environ['OMP_NUM_THREADS']=str(args.threads);args.out.mkdir(parents=True,exist_ok=True);film=args.out/(Path(path).stem+'.mp4');silent=film.with_suffix('.video.mp4');wav=film.with_suffix('.wav');total=round(seconds*fps);da.emit(reel=Path(path).stem,clips=len(clips),frames=total,seconds=seconds,settings=s)
    lo,hi=args.start or 0,len(clips) if args.end is None else args.end;part=(lo,hi)!=(0,len(clips));silent=silent.with_suffix(f'.{lo}-{hi}.mp4') if part else silent;proc=subprocess.Popen(da.encoder(dict(s,fps=fps),None,True,total)[:-1]+['+faststart',str(silent)],stdin=subprocess.PIPE);t=time.monotonic();done=0
    try:
        for c in clips[lo:hi]:
            for im in frames(c,args,s,fps):proc.stdin.write(im.tobytes());done+=1
            da.emit(clip=c['path'].stem,done=done,of=total,seconds=round(time.monotonic()-t,1))
    finally:proc.stdin.close();proc.wait()
    da.check(proc.returncode==0,'FFmpeg failed')
    if part:da.emit(part=str(silent));return
    score(r,clips,seconds,wav);mux(silent,wav,film);silent.unlink();da.emit(movie=str(film),frames=done,wall_seconds=round(time.monotonic()-t,1))
def score(r,clips,seconds,wav):
    q=r.get('score',{});soundtrack.save(wav,soundtrack.compose([c['start'] for c in clips],seconds,[e for c in clips for e in c['events']],q.get('bpm',120),q.get('intro',4),q.get('outro',2)))
def mux(video,wav,film):subprocess.run([da.ffmpeg(),'-loglevel','error','-y','-i',str(video),'-i',str(wav),'-c:v','copy','-c:a','aac','-b:a','192k','-shortest','-movflags','+faststart',str(film)],check=True)
