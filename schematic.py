"""Import Sponge v2/v3 or Litematica regions as static voxel edits. No external NBT library."""
import argparse, gzip, io, json, struct, sys, os
from pathlib import Path
from danger import relocate,MATERIALS, check, emit
MAP={'grass_block':'grass','smooth_stone':'rock','stone':'rock','stone_bricks':'brick','snow_bricks':'snow','spruce_leaves':'leaves','spruce_log':'log','stripped_spruce_log':'log','spruce_planks':'planks','light_blue_concrete':'glass','polished_calcite':'snow','cyan_concrete':'glass','oxidized_copper':'glass','orange_concrete':'brick','shroomlight':'sand','black_concrete':'log','yellow_concrete':'sand','gray_concrete':'rock','oak_log':'log','oak_planks':'planks','oak_leaves':'leaves','birch_log':'birch','dandelion':'gold','oxeye_daisy':'daisy','dirt_path':'path','snow_block':'snow'}
def nbt(path):
    with gzip.open(path,'rb') as gz:raw=gz.read(16*1024*1024+1)
    check(len(raw)<=16*1024*1024,'Schematic exceeds 16 MiB decoded')
    f=io.BytesIO(raw)
    def read(n):
        check(0<=n<=len(raw),'Invalid byte count')
        b=f.read(n);check(len(b)==n,'Truncated NBT');return b
    def num(k):return int.from_bytes(read(k),'big')
    def text():return read(num(2)).decode('utf8','replace')
    def parse(t,depth=0):
        check(depth<=48,'NBT too deep')
        if t in range(1,7):return struct.unpack('>'+['','b','h','i','q','f','d'][t],read([0,1,2,4,8,4,8][t]))[0]
        if t in [7,11,12]:return read(num(4)*{7:1,11:4,12:8}[t])
        if t==8:return text()
        if t==9:
            kind=num(1);n=num(4);check(n<=100000,'List too long')
            return [parse(kind,depth+1) for _ in range(n)]
        if t==10:
            result={}
            while (kind:=num(1)):
                name=text();result[name]=parse(kind,depth+1)
            return result
        raise ValueError('Unknown NBT tag')
    check(num(1)==10,'Expected root compound');text()
    return parse(10)
def decode(path):
    root=nbt(path)
    if 'Regions' in root:return root
    root=root.get('Schematic',root)
    check(root['Version'] in [2,3],'Expected Sponge v2/v3 or Litematica')
    if root['Version']==2:
        root['Blocks']={'Palette':root['Palette'],'Data':root['BlockData'],'BlockEntities':root.get('BlockEntities',[])}
    return root
def resolve(name,strict,fallback,textures=()):
    base=name.split('[')[0].removeprefix('minecraft:')
    if base in MATERIALS:key=base
    elif base in textures and not any(x in base for x in ['leaves','water','grass','flower','fern','vine']):key=base
    elif not strict and base in MAP:key=MAP[base]
    else:raise ValueError('No material for '+name+' (add a MAP entry or supply a compatible block)')
    if base!=key or '[' in name:
        if strict:raise ValueError('Approximation refused '+name)
        fallback.append([name,key])
    return key

def litematic(root,origin,air,strict,textures=()):
    edits=[];fallback=[]
    for label,region in root['Regions'].items():
        size=[region['Size'][axis] for axis in 'xyz']
        offset=[origin[j]+region['Position'][axis]+min(0,size[j]+1) for j,axis in enumerate('xyz')]
        w,h,l=map(abs,size)
        check(0<w<=224 and 0<h<=72 and 0<l<=224,'Region exceeds world bounds')
        palette=[]
        for state in region['BlockStatePalette']:
            name=state['Name']
            if state.get('Properties'):name+='['+','.join(k+'='+v for k,v in state['Properties'].items())+']'
            palette.append(resolve(name,strict,fallback,textures))
        check(palette,'Empty palette')
        bits=max(2,(len(palette)-1).bit_length());mask=(1<<bits)-1
        raw=region['BlockStates']
        check(len(raw)%8==0 and len(raw)*8>=bits*w*h*l,'Truncated Litematica region '+label)
        longs=struct.unpack('>'+str(len(raw)//8)+'Q',raw)
        for i in range(w*h*l):
            j,shift=divmod(i*bits,64)
            value=longs[j]>>shift
            if shift+bits>64:value|=longs[j+1]<<(64-shift)
            key=palette[value&mask]
            if key=='air' and not air:continue
            x=offset[0]+i%w;y=offset[1]+i//(w*l);z=offset[2]+i//w%l
            check(-112<=x<112 and -112<=z<112 and -16<=y<56,'Placement crosses world boundary')
            edits.append([x,y,z,key])
    return edits,fallback

def convert(root,origin,air,strict,textures=()):
    if 'Regions' in root:return litematic(root,origin,air,strict,textures)
    w,h,l=[root[k] for k in ['Width','Height','Length']]
    check(0<w<=224 and 0<l<=224 and 0<h<=72,'Build too large')
    b=root['Blocks'];palette={};fallback=[]
    for name,index in b['Palette'].items():
        palette[index]=resolve(name,strict,fallback,textures)
    raw=iter(b['Data']);edits=[]
    for i in range(w*l*h):
        idx=0
        for shift in range(0,35,7):
            v=next(raw);idx|=(v&127)<<shift
            if v<128:break
        else:raise ValueError('Invalid varint')
        mat=palette[idx]
        if mat=='air' and not air:continue
        x=origin[0]+i%w;y=origin[1]+i//(w*l);z=origin[2]+i//w%l
        check(-112<=x<112 and -112<=z<112 and -16<=y<56,'Placement crosses world boundary')
        edits.append([x,y,z,mat])
    check(next(raw,None)==None,'Extra block data')
    return edits,fallback
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('map',type=Path);ap.add_argument('--scene',type=Path,default=Path('scene.json'));ap.add_argument('--origin',nargs=3,type=int,default=[-18,0,-14]);ap.add_argument('--dimension',choices=['flat','void','valley','cavern']);ap.add_argument('--air',action='store_true');ap.add_argument('--strict',action='store_true');ap.add_argument('--out',type=Path,required=True)
    a=ap.parse_args()
    try:
        import catalog
        p=json.loads(a.scene.read_text())
        direct=catalog.scan(a.scene.parent/p['pack'])['direct'] if p.get('pack') else {}
        root=decode(a.map);edits,mapping=convert(root,a.origin,a.air,a.strict,direct)
        p['world'].setdefault('edits',[]).extend(edits)
        if a.dimension:p['world']['dimension']=a.dimension
        relocate(p,a.scene.parent,a.out.parent)
        with a.out.open('x') as f:json.dump(p,f)
        regions=list(root.get('Regions',{}).values()) or [root]
        emit(output=str(a.out),placed=len(edits),approximated=mapping,regions=len(regions),
             ignored_entities=sum(len(reg.get('Entities',[])) for reg in regions),
             ignored_block_entities=sum(len(reg.get('Blocks',reg).get('BlockEntities',reg.get('TileEntities',[]))) for reg in regions))
    except (OSError,ValueError,KeyError,StopIteration,TypeError,IndexError,struct.error,EOFError) as e:emit(error=str(e));sys.exit(1)
