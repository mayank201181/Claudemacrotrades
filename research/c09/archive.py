"""Stream every signed discovery cell into a compact public CSV and aligned inference files."""
from __future__ import annotations

import csv
from hashlib import sha256
from pathlib import Path
import json
import gzip
import subprocess
import shutil

import numpy as np
import pandas as pd

from corrections import ARCHIVE, HERE, N_B, stats, corrections, batch_ranges, D, DRAWS
from protocol import stamp, digest
from surface import nearby, expanded, conditions, correction_fields, fractions

OUTPUT=HERE/'sweep.csv.gz'
DETAIL=HERE/'inference'
RANGES=((1,3),(4,6),(7,9),(10,10),(11,12),(13,14),(15,15),(16,16))
CHUNK=80_000


def core(a,b):
    x=stats()[a:b]
    c=corrections()[a:b]
    matched=np.rint(1e6*x['expected']/np.maximum(x['n'],1)).astype(np.int32)
    return pd.DataFrame(dict(cell=np.arange(a,b),n_events=x['n_active'],n_episodes=x['n'],
                             hits=x['hits'],matched_ppm=np.where(x['n']>0,matched,-1),
                             bh_q=c['q'],rw_ge=c['rw_ex'],selection_ge=c['select_ex']))


def additional(a,b):
    x=stats()[a:b]
    c=corrections()[a:b]
    return pd.DataFrame(dict(multiyear=x['multi'],placebo_p=x['p'],t=x['t'],
                   deflated_prob=c['deflated'],shift_valid=x['rot_n'],shift_ge=x['rot_ex'],
                   state_valid=x['perm_n'],state_ge=x['perm_ex'],
                   era_ok=x['era_ok'],era_pos=x['era_pos']))


def write_chunks(path,fn,start,end):
    with path.open('wb') as f:
        for i in range(start,end,CHUNK):
            df=fn(i,min(end,i+CHUNK))
            df.to_csv(f,index=False,header=i==start,float_format='%.7g',lineterminator='\n')


def compress(path,dest,level=9,threads=2):
    """No file-name metadata. Read every compressed byte back and verify the uncompressed hash."""
    if shutil.which('pigz'):
        cmd=['pigz','-n','-p',str(threads),'-'+str(level),'-c']
        if level==11:
            cmd+=['-I','5']
        with path.open('rb') as src,dest.open('wb') as dst:
            subprocess.run(cmd,stdin=src,stdout=dst,check=True)
    else:
        with path.open('rb') as src,dest.open('wb') as f:
            with gzip.GzipFile(filename='',fileobj=f,mode='wb',mtime=0,compresslevel=9) as dst:
                shutil.copyfileobj(src,dst)
    check=sha256()
    lines=0
    with gzip.open(dest,'rb') as f:
        while data:=f.read(1<<20):
            check.update(data)
            lines+=data.count(b'\n')
    if check.hexdigest()!=digest(path):
        raise ValueError(dest)
    return dict(file=str(dest.relative_to(HERE)),rows=lines-1,sha256=digest(dest),
                csv_sha256=check.hexdigest(),compressed_bytes=dest.stat().st_size)


def export():
    DETAIL.mkdir(exist_ok=True)
    tmp=ARCHIVE/'archive'
    tmp.mkdir(exist_ok=True)
    p=tmp/'sweep.csv'
    print(stamp(),'main CSV',flush=True)
    write_chunks(p,core,0,N_B)
    record=compress(p,OUTPUT)
    print(stamp(),record,flush=True)
    if record['compressed_bytes']>=99*1024**2:
        record=compress(p,OUTPUT,11)
    assert record['compressed_bytes']<100*1024**2 and record['rows']==N_B
    rows=[dict(**record,first_cell=0,last_cell=N_B-1)]
    bounds={b:(a,end) for b,a,end in batch_ranges()}
    for first,last in RANGES:
        a,b=bounds[first][0],bounds[last][1]
        path=tmp/f'b{first:02d}-{last:02d}.csv'
        write_chunks(path,additional,a,b)
        info=compress(path,DETAIL/(path.name+'.gz'))
        assert info['rows']==b-a and info['compressed_bytes']<100*1024**2
        rows.append(dict(**info,first_cell=a,last_cell=b-1))
        print(stamp(),path.name,a,b,info['compressed_bytes'],flush=True)
    assert sum(r['rows'] for r in rows[1:])==N_B
    pd.DataFrame(rows).to_csv(HERE/'archive.csv',index=False)


if __name__=='__main__':
    export()
