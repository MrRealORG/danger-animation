"""Danger 8 preview. Use 'beats plan.json -o shot.d7', 'options' or any danger7 command."""
import argparse,json,sys,os,tempfile
from pathlib import Path
import clock8

def options():
    from face7 import EXPR, LAUGHS
    info=dict(version="9.1")
    if os.getenv("DANGER_STUDIO10")=="1":
        import studio10
        info.update(version='10.1',blood_adjacency=studio10.native_topology,blood_studio=studio10.native)
    return dict(**info,blood_turbo=clock8.turbo,blood_cinema=clock8.cinema,backend='Blood 0.0.23' if clock8.lib else 'portable',fps=30,
        faces=sorted(set(EXPR)|set(LAUGHS)|{'laugh'}),
        skins=sorted(p.stem for p in (Path(__file__).parent/'assets/skins/danger').glob('*.png')),
        example={'skin':'Fuxion','beats':[[0,'calm',0,40],[20,'shock',-16,28],[42,'smirk',8,36]],'frames':64},
        fields=['frame','expression','yaw_degrees','vertical_fov'])

def direct(plan):
    opts=options()
    if set(plan)!={'skin','frames','beats'}:raise ValueError('Expected skin, frames, beats')
    skin,n,beats=plan['skin'],plan['frames'],plan['beats']
    if skin not in opts['skins']:raise ValueError('Unknown skin. See options')
    if type(n)!=int or not 2<=n<=18000 or not isinstance(beats,list) or not beats:raise ValueError('Expected 2..18000 frames and nonempty beats')
    last=-1
    for i,b in enumerate(beats):
        if not isinstance(b,list) or len(b)!=4:raise ValueError(f'beat {i}: expected {opts["fields"]}')
        t,face,yaw,fov=b
        if type(t)!=int or not last<t<n or (not i and t!=0):raise ValueError(f'beat {i}: start at zero, increase before end')
        if face not in opts['faces']:raise ValueError(f'beat {i}: unknown expression')
        if type(yaw) not in (int,float) or not -80<=yaw<=80 or type(fov) not in (int,float) or not 18<=fov<=90:
            raise ValueError(f'beat {i}: yaw -80..80, FOV 18..90')
        last=t
    lines=[f'film title="Reaction" fps=30 frames={n} size=1080x1080 dimension=void',
        'look keyColor=(.57,.44,.39) keyDir=(-.45,.4,.8) rimColor=(.34,.7,.95) rimDir=(.7,.35,-.6) ambient=(.15,.14,.18) zenith=(.04,.03,.12) horizon=(.12,.14,.24) density=.002',
        f'actor Lead skin={skin} at=(0,0,0) face=pixel',
        f'0..{n} camera static Lead.head eye=(.12,1.74,1.58) lock=eyes anchor=(.5,.45)']
    for i,(t,face,_,_) in enumerate(beats):
        end=beats[i+1][0] if i+1<len(beats) else n
        lines.append(f'{t}..{end} Lead.face {face}')
    for path,k in [('Lead.yaw',2),('camera.fov',3)]:
        keys=','.join(f'{b[0]}:{b[k]}' for b in beats)
        lines.append(f'0..{n} {path} keys=[{keys},{n}:{beats[-1][k]}] ease=settle')
    return '\n'.join(lines)+'\n'

def main():
    if sys.argv[1:2] in (["moves"],["choreo"]):
        import motion82
        return motion82.main(sys.argv[1:])
    if sys.argv[1:2]==['options']:print(json.dumps(options()));return
    if sys.argv[1:2]!=['beats']:
        import danger7
        return danger7.main()
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('plan');ap.add_argument('-o',type=Path,required=True)
    a=ap.parse_args(sys.argv[2:])
    if a.o.suffix!='.d7':raise ValueError('Output must end in .d7')
    plan=json.load(sys.stdin) if a.plan=='-' else json.loads(Path(a.plan).read_text())
    data=direct(plan)
    import danger
    with tempfile.TemporaryDirectory(dir=a.o.parent) as tmp:
        file=Path(tmp)/'check.d7';file.write_text(data)
        danger.readscene(file)
        os.replace(file,a.o)
    print(json.dumps(dict(ok=True,scene=str(a.o),frames=plan['frames'],backend=options()['backend'])))

if __name__=='__main__':
    try:main()
    except (TypeError,ValueError,RuntimeError,OSError,KeyError) as e:
        print(json.dumps(dict(ok=False,error=str(e))),file=sys.stderr);sys.exit(2)
