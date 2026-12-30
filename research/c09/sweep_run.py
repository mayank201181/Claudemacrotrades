"""Run the sealed B grid. Every completed batch has a hash and its own UTC interval."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import subprocess
from time import monotonic

import numpy as np
import pandas as pd

from build_sweep import (STATS, ARCHIVE, HERE, DATA, BINARY, compile_engine,
                         digest, grid, stamp, verify, verify_grid)
from inference import weights


INFLUENCE=np.dtype([('value','<f8'),('block','u1')])
AUDIT=np.dtype([('cell','<i4'),('shift','<f8',(1000,)),('state','<f8',(1000,))])
PATHS=('stats','influence','top','audit')


def file(directory,batch,suffix):
    return directory/f'b{batch:02}.{suffix}'


def execute(directory,b,threads,test,first,end):
    receipt=file(directory,b,'json')
    if receipt.exists():
        info=json.loads(receipt.read_text())
        if (info['first_cell']!=first or info['end_cell']!=end or info['audit_only']!=test or
                any(digest(file(directory,b,k))!=v for k,v in info['sha256'].items()) or
                info['kernel']!=kernel()):
            raise ValueError('Changed batch '+str(b))
        return
    begin,clock=stamp(),monotonic()
    prefix=str(file(directory,b,'x').with_suffix(''))
    subprocess.run([str(BINARY),str(DATA),str(b),prefix,str(threads),str(int(test))],check=True)
    paths={key:file(directory,b,key) for key in PATHS}
    if paths['stats'].stat().st_size!=STATS.itemsize*(end-first):
        raise ValueError('Unexpected cell count')
    elapsed=monotonic()-clock
    info=dict(start=begin,end=stamp(),seconds=round(elapsed,3),batch=b,first_cell=first,end_cell=end,
              audit_only=test,kernel=kernel(),sha256={k:digest(v) for k,v in paths.items()})
    with receipt.open('x') as fh:
        json.dump(info,fh,sort_keys=True,indent=2)
        fh.write('\n')
    print(stamp(),b,round(elapsed,2),'seconds',flush=True)


def kernel():
    return {f:digest(HERE/f) for f in ('run_grid.cpp','c09_core.hpp','panels_b.py','build_sweep.py')}


def batch_ranges():
    for k,d in grid().groupby('batch'):
        yield int(k),int(d.first_cell.iloc[0]),int(d.first_cell.iloc[-1]+d['size'].iloc[-1])


def samples(directory,out_stem):
    w=weights('B')
    samples=[]
    for batch,first,end in batch_ranges():
        st=np.memmap(file(directory,batch,'stats'),mode='r',dtype=STATS)
        audit=np.fromfile(file(directory,batch,'audit'),dtype=AUDIT)
        compressed=np.memmap(file(directory,batch,'influence'),mode='r',dtype=INFLUENCE)
        for r in audit:
            s=st[int(r['cell'])-first]
            boot=np.full(2000,np.nan)
            if np.isfinite(s['t']):
                pos=int(s['offset'])
                eff=compressed[pos:pos+int(s['n'])]
                assert len(eff)==s['n']
                boot=w[:,eff['block']]@eff['value']
            samples.append((int(r['cell']),r['shift'],boot,r['state'],np.array(s,dtype=STATS)))
    samples.sort(key=lambda x:x[0])
    ids,shift,boot,state,records=zip(*samples)
    assert list(ids)==sorted(pd.read_csv(HERE/'audit_cells.csv').cell)
    np.savez(out_stem.with_suffix('.npz'),cell=ids,shift=shift,boot=boot,state=state)
    tab=pd.DataFrame.from_records(np.stack(records))
    tab.insert(0,'cell',ids)
    tab.to_csv(out_stem.with_suffix('.csv'),index=False)
    print(stamp(),'audit rows',len(samples),flush=True)


def run(test,threads):
    verify()
    verify_grid()
    prep=json.loads((ARCHIVE/'prepared.json').read_text())
    assert digest(DATA)==prep['input_sha256'] and digest(HERE/'grid_receipt.json')==prep['grid_receipt']
    compile_engine('run_grid')
    directory=ARCHIVE/('audit_run' if test else 'run')
    directory.mkdir(exist_ok=True)
    for b,first,end in batch_ranges():
        execute(directory,b,threads,test,first,end)
    samples(directory,ARCHIVE/('audit_sample' if test else 'sample'))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit-only',action='store_true')
    parser.add_argument('--threads',type=int,default=4)
    args=parser.parse_args()
    run(args.audit_only,args.threads)
