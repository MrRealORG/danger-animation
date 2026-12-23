"""Inventory direct PNG matches for a local Java resource pack against the pinned release."""
import json,argparse
from pathlib import Path
from materials import Library,details

def scan(pack):
    index=json.loads(Path(__file__).with_name('index.json').read_text())
    info=details(pack)
    expected=index['version']['resource_pack_version']
    def major(n):return n[0] if isinstance(n,list) else n
    lo=major(info.get('min_format',info.get('pack_format')))
    hi=major(info.get('max_format',info.get('pack_format')))
    match=lo<=expected<=hi if lo is not None and hi is not None else None
    lib=Library(pack)
    try:
        files={Path(k).stem:k for k in lib.files if k.endswith('.png') and ('/block/' in '/'+k or '/' not in k)}
        if 'danger-pack.json' in lib.files:
            files.update(json.loads(lib.read('danger-pack.json')).get('tiles',{}))
        names=sorted(index['blocks'])
        direct={k:files[k] for k in names if k in files}
        return dict(release=index['version']['id'],required_format=expected,format_in_range=match,
          declared=info,registry_count=len(names),direct_names=len(direct),
          note='Filename matches only. This does not establish game artwork, geometry, block states or visual equivalence.',
          recent={k:files.get(k) for k in index['added']['block']},direct=direct,other=[k for k in names if k not in direct])
    finally:lib.close()
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('pack',type=Path,nargs='?',default=Path('packs/Fidelity-104.zip'))
    ap.add_argument('--out',type=Path);ap.add_argument('--require-current',action='store_true')
    a=ap.parse_args()
    data=scan(a.pack)
    if a.out:a.out.write_text(json.dumps(data,indent=2))
    print(json.dumps({k:v for k,v in data.items() if k not in ('direct','other')}))
    if a.require_current and data['format_in_range'] is not True:raise SystemExit(2)
