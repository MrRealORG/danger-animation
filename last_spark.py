"""Render Last Spark with original, synchronized Foley from the project's sound library."""
from pathlib import Path
import argparse, json, subprocess, sys, tempfile
import numpy as np
import danger, soundtrack as fx

ROOT = Path(__file__).resolve().parent
SCENE = ROOT / 'scenes/last-spark.json'

def mix():
    scene = json.loads(SCENE.read_text())
    fps = scene['fps']
    n = round(scene['shots'][-1]['range'][1] * fx.SR / fps)
    sound = np.zeros((n, 2))
    fx.Q = np.random.default_rng(84)
    def cue(frame, sample, gain, pan=0):
        start = round(frame * fx.SR / fps)
        wave = sample[:n-start]
        wave = wave / max(1e-6, np.abs(wave).max())
        sound[start:start+len(wave)] += wave[:,None] * gain * np.sqrt([1-pan,1+pan])
    cue(0, fx.riser(1.25), .27)
    cue(14, fx.zap(), .23, -.25)
    cue(27, fx.whoosh(.53), .6, .25)
    for tick in (31,36,41):
        cue(tick, fx.kick(), .26, .4)
    for tick,pan in [(51,-.25),(69,.32)]:
        cue(tick-7,fx.whoosh(.35),.46,pan)
        cue(tick-2,fx.slice_(),.38,pan)
        cue(tick,fx.clang(),.48,-pan)
        cue(tick,fx.boom(.46),.48)
    cue(76,fx.riser(.64),.38)
    cue(87,fx.whoosh(.28,False),.53)
    cue(92,fx.thunder(),.63)
    cue(92,fx.boom(),.73)
    cue(96,fx.glass(),.35,.4)
    cue(110,fx.whoosh(.48),.22,-.4)
    sound[-11025:] *= np.linspace(1,0,11025)[:,None]
    return .9*np.tanh(sound*1.45)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--video',type=Path,help='Existing silent render of last-spark.json')
    parser.add_argument('--out',type=Path,default=Path('Last-Spark.mp4'))
    args=parser.parse_args()
    if args.video is None:
        proc=subprocess.Popen([sys.executable,str(ROOT/'danger.py'),'render','--scene',str(SCENE),'--stream'],stdout=subprocess.PIPE,text=True)
        for line in proc.stdout:
            print(line,end='',flush=True)
            if 'movie' in json.loads(line):args.video=Path(json.loads(line)['movie'])
        if proc.wait() or args.video is None:raise SystemExit('Render failed')
    with tempfile.TemporaryDirectory() as tmp:
        audio=Path(tmp)/'effects.wav'
        fx.save(audio,mix())
        subprocess.run([danger.ffmpeg(),'-v','error','-y','-i',str(args.video),'-i',str(audio),'-map','0:v','-map','1:a','-c:v','copy','-c:a','aac','-b:a','192k','-movflags','+faststart',str(args.out)],check=True)
