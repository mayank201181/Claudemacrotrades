"""Build a deterministic research archive, with a payload hash ledger."""
from __future__ import annotations
import argparse
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
NAME = 'astra_A37_hps_rebuild_audit.zip'
OMIT = {'__pycache__','.pytest_cache','.git','.cache','node_modules','raw','cache'}
OMIT_FILES = {'manifest.json','boe_london.csv','boe_direct.csv','boe_triangle.csv'}
INCLUDE_DIRS = {'hps','scripts','tests','config','data','fixtures','reference','vendor','parity','reference_ts'}
ALLOWED = {'.md','.py','.ts','.js','.mjs','.json','.csv','.gz','.toml','.txt','.yml','.yaml','.npz','.xz'}

def payload(root: Path):
    for f in sorted(root.rglob('*')):
        if not f.is_file():
            continue
        rel = f.relative_to(root)
        if any(x in OMIT or x.startswith('.') for x in rel.parts):
            continue
        if len(rel.parts)>1 and rel.parts[0] not in INCLUDE_DIRS:
            continue
        if f.name in OMIT_FILES or f.suffix not in ALLOWED:
            continue
        yield rel.as_posix(),f.read_bytes()

def count(name: str, content: bytes):
    if name.endswith('.csv.gz'):
        content=gzip.decompress(content)
        name=name[:-3]
    if name.endswith('.csv'):
        return max(0,sum(1 for _ in csv.reader(io.StringIO(content.decode('utf-8-sig'))))-1),'data records excluding header'
    if name.endswith('.json'):
        v=json.loads(content)
        return len(v) if isinstance(v,(dict,list)) else 1,'top-level entries'
    try:
        return len(content.decode('utf-8-sig').splitlines()),'text lines'
    except UnicodeDecodeError:
        return None,'binary'

def put(z: ZipFile,name: str,data: bytes):
    entry=ZipInfo(name,date_time=(2026,12,2,0,0,0))
    entry.create_system=3
    entry.external_attr=0o100644 << 16
    z.writestr(entry,data,compress_type=ZIP_DEFLATED,compresslevel=9)

def build(root: Path,output: Path):
    items=list(payload(root))
    records=[]
    for name,content in items:
        rows,meaning=count(name,content)
        records.append(dict(path=name,sha256=hashlib.sha256(content).hexdigest(),
                            size_bytes=len(content),row_count=rows,row_definition=meaning))
    manifest=dict(hash_algorithm='sha256',files=records,
                  scope='Every member except manifest.json itself; use the separately reported ZIP SHA-256 for the whole archive.')
    serialized=(json.dumps(manifest,indent=2,sort_keys=True)+'\n').encode()
    (root/'manifest.json').write_bytes(serialized)
    output.parent.mkdir(parents=True,exist_ok=True)
    with ZipFile(output,'w') as z:
        for name,content in items:
            put(z,name,content)
        put(z,'manifest.json',serialized)
    with ZipFile(output) as z:
        if z.testzip() is not None:
            raise RuntimeError('ZIP CRC failure')
        for rec in records:
            if hashlib.sha256(z.read(rec['path'])).hexdigest()!=rec['sha256']:
                raise RuntimeError(rec['path'])
    if output.stat().st_size>=9_000_000:
        raise ValueError(f'archive exceeds delivery limit: {output.stat().st_size:,} bytes')
    return hashlib.sha256(output.read_bytes()).hexdigest(),output.stat().st_size

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,default=ROOT)
    parser.add_argument('--output',type=Path,default=ROOT.parent/NAME)
    args=parser.parse_args()
    print(*build(args.root,args.output))
