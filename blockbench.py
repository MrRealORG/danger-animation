"""Convert a static Blockbench cube prop with one embedded PNG to Danger's BBS subset."""
import json,base64,argparse
from pathlib import Path
from materials import png
from danger import check,emit
def convert(d):
    check(len(d['textures'])==1,'One texture required')
    source=d['textures'][0]['source']
    check(source.startswith('data:image/png;base64,'),'Embed the PNG first')
    image=base64.b64decode(source.split(',',1)[1],validate=True)
    png(image)
    def visit(g):
        if isinstance(g,str):return
        check(not any(g.get('rotation',[])) and g.get('visibility',True),'Bake group rotations and hidden groups first')
        for child in g.get('children',[]):visit(child)
    for g in d.get('outliner',[])+d.get('groups',[]):visit(g)
    names={'north':'back','east':'right','south':'front','west':'left','up':'top','down':'bottom'}
    cubes=[]
    for obj in d['elements']:
        if not obj.get('visibility',True) or not obj.get('export',True):continue
        check(obj.get('type','cube')=='cube' and not obj.get('rescale'),'Only unscaled cubes supported')
        uv={}
        for k,v in obj['faces'].items():
            if v.get('texture') is None:continue
            check(v['texture']==0 and not v.get('rotation'),'Unsupported texture index or rotated UV')
            uv[names[k]]=v['uv']
        delta=obj.get('inflate',0)
        start=[x-delta for x in obj['from']]
        size=[b+delta-a for a,b in zip(start,obj['to'])]
        check(min(size)>0,'Cuboid must have positive volume')
        cubes.append({'from':start,'size':size,'origin':obj.get('origin',[0,0,0]),'rotate':obj.get('rotation',[0,0,0]),'uvs':uv})
    check(cubes,'No visible cubes')
    res=d['resolution']
    return dict(model=dict(texture=[res['width'],res['height']],groups=dict(root=dict(origin=[0,0,0],cubes=cubes)))),image
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('model',type=Path);ap.add_argument('--out',required=True,type=Path)
    a=ap.parse_args()
    d=json.loads(a.model.read_text())
    model,im=convert(d);a.out.mkdir(parents=True,exist_ok=False)
    (a.out/'model.bbs.json').write_text(json.dumps(model,indent=2))
    (a.out/'texture.png').write_bytes(im)
    emit(directory=str(a.out),cubes=len(model['model']['groups']['root']['cubes']),ignored_animations=len(d.get('animations',[])))
