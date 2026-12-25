"""Local assets only. Read PNGs from user-supplied folders or archives."""
from pathlib import Path
from zipfile import ZipFile
from collections import Counter
import io,json,hashlib,ctypes as C
from PIL import Image
import numpy as np
BASE='air grass dirt rock log leaves water sand path snow birch bush daisy poppy gold planks glass brick lamp'.split()
# Order is +Y, side, -Y. Source texels keep their original dimensions.
TEXTURES={
 'grass':('grass_block_top','grass_block_side','dirt'),'log':('oak_log_top','oak_log','oak_log_top'),
 'birch':('birch_log_top','birch_log','birch_log_top'),'path':('dirt_path_top','dirt_path_side','dirt'),
 'rock':'stone','leaves':'oak_leaves','water':'water_still','bush':'short_grass','daisy':'oxeye_daisy',
 'gold':'dandelion','planks':'oak_planks','brick':'bricks','lamp':'glowstone'}
class Library:
    def __init__(self,path):
        self.path=Path(path)
        self.archive=None if self.path.is_dir() else ZipFile(path)
        items=(str(f.relative_to(self.path)) for f in self.path.rglob('*') if f.is_file() and not f.is_symlink()) if self.archive is None else self.archive.namelist()
        self.files={x.replace('\\','/').strip('/'):x for x in items if not x.endswith('/') and '__MACOSX' not in x}
    def read(self,key):
        src=self.files[key]
        if self.archive:
            info=self.archive.getinfo(src)
            if info.file_size>32*1024*1024:raise ValueError('Oversize asset '+key)
            return self.archive.read(src)
        src=(self.path/src).resolve()
        if not src.is_relative_to(self.path.resolve()) or src.stat().st_size>32*1024*1024:raise ValueError('Invalid asset '+key)
        return src.read_bytes()
    def close(self):
        if self.archive:self.archive.close()
    def inspect(self):
        counts=Counter();examples={}
        for key in sorted(self.files):
            k=key.lower()
            if k.endswith('.png') and ('/block/' in '/'+k or '/blocks/' in '/'+k):kind='block PNG'
            elif k.endswith('.png') and any(v in k for v in ['face','eye','expression','mouth','blood','wound','damage']):kind='face or damage PNG'
            elif k.endswith('.json') and 'particle' in k:kind='particle JSON'
            else:kind=next((x for x in ('.bbs.json','.geo.json','.animation.json','.bbmodel','.litematic','.schem','.dat') if k.endswith(x)),Path(k).suffix or 'other')
            counts[kind]+=1;examples.setdefault(kind,key)
        return {'files':len(self.files),'counts':counts,'examples':examples}
def png(raw):
    im=Image.open(io.BytesIO(raw))
    if im.format!='PNG' or max(im.size)>8192 or im.width*im.height>16777216:raise ValueError('Expected a bounded PNG')
    return np.asarray(im.convert('RGBA'))
def faces(name):
    src=TEXTURES.get(name,name)
    return (src,src,src) if isinstance(src,str) else src
def load_pack(path,names,strict=False):
    lib=Library(path)
    try:
        files={}
        for key in sorted(lib.files,key=lambda k:(len(k),k),reverse=True):
            if not key.lower().endswith('.png'):continue
            if '/' not in key or '/block/' in '/'+key or '/blocks/' in '/'+key:
                files[Path(key).stem]=key
        if 'danger-pack.json' in lib.files:
            files.update(json.loads(lib.read('danger-pack.json')).get('tiles',{}))
        result={};missing=[]
        for key in sorted({k for name in names if name!='air' for k in faces(name)}|{'grass_block_side_overlay'}):
            if key not in files:
                if key!='grass_block_side_overlay':missing.append(key)
                continue
            raw=lib.read(files[key]);img=png(raw)
            if img.shape[0]%img.shape[1] or img.shape[1]>1024:raise ValueError('Expected square tile or vertical strip '+files[key])
            result[key]=(img,hashlib.sha256(raw).hexdigest())
        if strict and missing:raise ValueError('Missing block textures: '+', '.join(missing))
        return result,missing
    finally:lib.close()
def bind(e,p):
    e.put_tile.argtypes=[C.c_int,C.c_int,C.c_int,C.c_int,C.c_void_p];e.put_tile.restype=None
    e.tiles=p.get('_tiles',{})
    for i,name in enumerate(p.get('_names',BASE)):
        for j,key in enumerate(faces(name)):
            if key in e.tiles:
                im=e.tiles[key][0]
                e.put_tile(i,j,im.shape[1],im.shape[0]//im.shape[1],im.ctypes.data)
    if 'grass_block_side_overlay' in e.tiles:
        im=e.tiles['grass_block_side_overlay'][0]
        e.put_tile(1,3,im.shape[1],1,im.ctypes.data)
def details(path):
    lib=Library(path)
    try:
        manifest=json.loads(lib.read('danger-pack.json')) if 'danger-pack.json' in lib.files else {}
        data={k:v for k,v in manifest.items() if k!='tiles'}
        if 'pack.mcmeta' in lib.files:
            meta=json.loads(lib.read('pack.mcmeta')).get('pack',{})
            data.update({k:meta[k] for k in ('min_format','max_format','pack_format') if k in meta})
        data['blockFiles']=sum(1 for k in lib.files if k.endswith('.png') and ('/' not in k or '/block/' in '/'+k))
        return data
    finally:lib.close()
if __name__=='__main__':
    import sys
    lib=Library(sys.argv[1]);print(json.dumps(dict(lib.inspect(),metadata=details(sys.argv[1])),indent=2));lib.close()
