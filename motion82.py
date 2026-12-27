"""Compile beat cues into ordinary, editable Danger tracks."""
import argparse, json, math, os, re, sys, tempfile
from pathlib import Path
import clock8
from danger8 import options

EXAMPLE = Path(__file__).parent / 'plans/pulse.json'
CHANNELS = ('yaw','body.rotation.z','torso.rotation.y','armR.rotation.x',
            'armL.rotation.x','head.rotation.x')
# expression, pose in CHANNELS order, lens kick
MOVES = {
    'ready': ('determined', (-12,0,15,-38,-48,6),0),
    'dodge': ('suspicion', (20,23,32,18,-64,14),0),
    'strike': ('rage', (5,-6,-29,-91,-12,4),-11),
    'hit': ('shock', (-21,-15,-15,-9,19,-22),9),
    'guard': ('fear', (0,4,0,-78,-84,17),0),
    'recover': ('relief', (9,3,5,-6,-8,12),0),
    'grin': ('smirk', (-9,0,0,-4,-3,-6),0),
    'wave': ('smile', (7,-5,6,-155,-3,-4),0),
}

def number(x,low,high):
    if type(x) not in (int,float) or not low <= x <= high:
        raise ValueError(f'Expected number in [{low}, {high}]')
    return x

def track(path, samples, n):
    points = [(t,round(v,4)) for t,v in samples]
    keys = ','.join(f'{t}:{v}' for i,(t,v) in enumerate(points)
                    if i in (0,len(points)-1) or not points[i-1][1]==v==points[i+1][1])
    return f'0..{n} {path} keys=[{keys}] ease=auto'

def compile_plan(plan, reduced=False):
    if not isinstance(plan,dict) or set(plan) != {'actors','beats','bpm','fps','cues'}:
        raise ValueError('Expected actors, beats, bpm, fps, cues')
    bpm = number(plan['bpm'],30,300)
    fps = plan['fps']
    if type(fps)!=int or fps not in (24,30,60,120):
        raise ValueError('Use 24, 30, 60 or 120 fps')
    beats = number(plan['beats'],1,128)
    frame = lambda b: round(clock8.beat_seconds(b,bpm)*fps,4)
    n = math.ceil(frame(beats))
    actors = plan['actors']
    if not isinstance(actors,dict) or len(actors) not in (1,2):
        raise ValueError('Supply one or two actors')
    skins = options()['skins']
    events = {}
    for name,skin in actors.items():
        if not re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,23}',name) or skin not in skins:
            raise ValueError('Invalid actor or skin')
        events[name] = []
    kicks = []
    if not isinstance(plan['cues'],list):
        raise ValueError('Expected a cue list')
    for cue in plan['cues']:
        if not isinstance(cue,list) or len(cue)!=3:
            raise ValueError('Expected [beat, actor, move]')
        at,name,move = cue
        t = frame(number(at,0,beats))
        seq = events[name]
        if at>=beats or (seq and t-seq[-1][0]<1) or (not seq and t!=0):
            raise ValueError('Start each actor at zero and separate cues by at least one frame within the shot')
        face,pose,kick = MOVES[move]
        seq.append((t,face,pose,kick))
        if kick:
            kicks.append((t,kick))
    duet = len(actors)==2
    lines = [f'film title="Pulse" fps={fps} frames={n} size=1920x1080 dimension=blossom']
    for i,(name,skin) in enumerate(actors.items()):
        x = (-.64 if i==0 else .64) if duet else 0
        lines.append(f'actor {name} skin={skin} at=({x},1,0) face=pixel')
    lines.append(f'0..{n} camera static {next(iter(actors))}.head eye=(0,2.54,{2.85 if duet else 2.42}) lock=eyes anchor=({.31 if duet else .5},.415)')
    times = sorted(set(range(n+1)).union(t for seq in events.values() for t,*_ in seq))
    tables = None if clock8.turbo else clock8.tables(fps)
    lens = []
    for t in times:
        kick = 0 if reduced else sum(clock8.recoil((t-start)/fps,k) for start,k in kicks if 0<t-start<.22*fps)
        lens.append((t,39+kick))
    lines.append(track('camera.fov',lens,n))
    for name,seq in events.items():
        if not seq:
            raise ValueError('Missing initial cue')
        for i,(t,face,*_) in enumerate(seq):
            end = seq[i+1][0] if i+1<len(seq) else n
            lines.append(f'{t}..{end} {name}.face {face}')
        if clock8.turbo:
            poses = clock8.pose(times,seq,fps,reduced)
            # Preserve legacy integer key formatting outside spring intervals.
            from bisect import bisect_left, bisect_right
            for j,(start,_,pose,_) in enumerate(seq):
                first=bisect_left(times,start) if j==0 else bisect_right(times,start+fps*1.5)
                stop=bisect_left(times,seq[j+1][0]) if j+1<len(seq) else len(times)
                if first<stop:
                    for i in range(6 if reduced else 3):
                        poses[i][first:stop]=[pose[i]]*(stop-first)
            for i,vals in enumerate(poses):
                lines.append(track(name+'.'+CHANNELS[i],zip(times,vals),n))
            continue
        curves = [[] for _ in CHANNELS]
        idx = 0
        for t in times:
            while idx+1<len(seq) and seq[idx+1][0]<=t:
                idx += 1
            values = list(seq[idx][2])
            # Sum step responses so a new cue never resets an unfinished swing.
            for j in range(idx,0,-1):
                start,_,pose,kick = seq[j]
                dt = (t-start)/fps
                if dt>1.5:
                    break
                delta = t-start
                k = int(delta)
                if tables and k == delta:
                    primary = tables[1 if kick else 0][k]
                    follow = tables[2][k]
                else:
                    primary = clock8.spring(dt,6 if kick else 3.6,.72)
                    follow = clock8.spring(dt-.03,4,.58)
                for c,value in enumerate(pose):
                    weight = follow if c==5 else primary
                    values[c] += (weight-1)*(value-seq[j-1][2][c])
                if kick and not reduced:
                    values[5] -= clock8.impulse(dt,kick,7,20,.65)
            if not reduced:
                breath = math.sin(4*t/fps)
                values[3] += 1.6*breath
                values[4] -= 1.6*breath
                values[5] += .8*math.sin(4*t/fps-.5)
            for curve,value in zip(curves,values):
                curve.append((t,value))
        lines.extend(track(name+'.'+p,c,n) for p,c in zip(CHANNELS,curves))
    return '\n'.join(lines)+'\n'

def main(argv):
    if argv[0]=='moves':
        print(json.dumps(dict(moves=list(MOVES),example=json.loads(EXAMPLE.read_text()),
                              native_motion=clock8.native_motion,skins=options()['skins'])))
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('plan')
    parser.add_argument('-o',type=Path,required=True)
    parser.add_argument('--reduced-motion',action='store_true')
    args = parser.parse_args(argv[1:])
    if args.o.suffix!='.d7':
        raise ValueError('Expected .d7 output')
    plan = json.load(sys.stdin) if args.plan=='-' else json.loads(Path(args.plan).read_text())
    data = compile_plan(plan,args.reduced_motion)
    import danger
    with tempfile.TemporaryDirectory(dir=args.o.parent) as tmp:
        file = Path(tmp)/'check.d7'
        file.write_text(data)
        danger.readscene(file)
        os.replace(file,args.o)
    print(json.dumps(dict(ok=True,scene=str(args.o),native_motion=clock8.native_motion)))
