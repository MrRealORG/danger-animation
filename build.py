"""Create a new scene with a timber house or keyframe a block operation."""
import argparse,os,json
from pathlib import Path
from danger import relocate,check,emit,timeline,MATERIALS
def house(at):
    x,y,z=at;ops=[]
    def fill(a,b,k):
        ops.append(dict(op='fill' if k!='air' else 'clear',at=[x+a[0],y+a[1],z+a[2]],to=[x+b[0],y+b[1],z+b[2]],block=k))
    fill((-1,0,-1),(9,10,7),'air')
    fill((0,-1,0),(8,0,6),'rock')
    fill((1,0,1),(7,0,5),'planks')
    for i in [0,8]:
        fill((i,1,1),(i,4,5),'planks')
        fill((i,2,2),(i,3,4),'glass')
        for j in [0,6]:fill((i,1,j),(i,5,j),'log')
    for j in [0,6]:
        fill((1,1,j),(7,4,j),'planks')
        for i in (1,6):fill((i,2,j),(i+1,3,j),'glass')
    fill((4,1,6),(4,2,6),'air')
    for i in range(6):
        if i<5:fill((i,5+i,0),(8-i,5+i,6),'log')
        for k in [-1+i,9-i]:fill((k,5+i,-1),(k,5+i,7),'brick')
    fill((1,5,1),(1,9,1),'rock')
    return ops
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('op',choices=['house','place','break','fill','clear'])
    ap.add_argument('--scene',default=Path('scene.json'),type=Path)
    ap.add_argument('--at',nargs=3,type=int,required=True)
    ap.add_argument('--to',nargs=3,type=int)
    ap.add_argument('--block',help='Material name or texture stem from the active pack')
    ap.add_argument('--frame',type=float)
    ap.add_argument('--out',required=True,type=Path)
    args=ap.parse_args()
    if args.op in ('fill','clear') and not args.to:ap.error('Supply --to X Y Z')
    if args.op in ('place','fill') and not args.block:ap.error('Supply --block NAME')
    p=json.loads(args.scene.read_text())
    changes=house(args.at) if args.op=='house' else [dict(op=args.op,at=args.at,to=args.to,block=args.block)]
    if args.frame is not None:
        for change in changes:change['frame']=args.frame
    p['world'].setdefault('operations',[]).extend(changes)
    relocate(p,args.scene.parent,args.out.parent)
    timeline(p)
    with args.out.open('x') as f:json.dump(p,f,indent=2)
    emit(output=str(args.out),operations=len(changes))
