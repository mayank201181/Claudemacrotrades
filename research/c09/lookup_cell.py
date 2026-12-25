"""Read signed questions, estimates and adjusted probabilities without source data or dependencies.

Example from the project root:
    python research/c09/lookup_cell.py 45691 92478 328
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent


def rows(path):
    with (gzip.open if path.suffix=='.gz' else open)(path,'rt',encoding='utf-8',newline='') as f:
        yield from csv.DictReader(f)


def seek_rows(path,want):
    """The archive is sorted. Read each compressed stream at most once for any number of IDs."""
    ids=sorted(want)
    if not ids:
        return {}
    j=0
    result={}
    with gzip.open(path,'rt',encoding='utf-8',newline='') as f:
        fields=f.readline().rstrip('\r\n').split(',')
        for k,line in enumerate(f):
            if k==ids[j]:
                result[k]=dict(zip(fields,next(csv.reader([line])),strict=True))
                j+=1
                if j==len(ids):
                    return result
    raise ValueError('Missing cell in '+path.name)


def records(ids):
    case=sorted(set(ids))
    info=json.loads((HERE/'grid.json').read_text())
    if not case or case[0]<0 or case[-1]>=info['cells']:
        raise ValueError('Specify at least one valid cell ID')
    targets=list(rows(HERE/'targets.csv'))
    signals=list(rows(HERE/'signals.csv'))
    menus={(int(r['menu']),int(r['slot'])):int(r['target']) for r in rows(HERE/'menus.csv')}
    config={}
    j=0
    for r in rows(HERE/'grid.csv.gz'):
        first=int(r['first_cell'])
        while j<len(case) and first<=case[j]<first+int(r['size']):
            cell=case[j]
            k=menus[int(r['menu']),cell-first]
            legs=[]
            for key,side in (('signal','side'),('confirm','side2')):
                if int(r[key])>=0:
                    signal=signals[int(r[key])]
                    leg={f:signal[f] for f in ('series','economy','transform','rule')}
                    leg['side']=int(r[side])
                    legs.append(leg)
            config[cell]=dict(batch=int(r['batch']),legs=legs,state=r['state'],
                window_and_min_reports=info['windows'][int(r['window'])],target=targets[k])
            j+=1
        if j==len(case):
            break
    core=seek_rows(HERE/'sweep.csv.gz',case)
    for record in rows(HERE/'archive.csv'):
        if record['file']=='sweep.csv.gz':
            continue
        start,end=int(record['first_cell']),int(record['last_cell'])
        want=[k-start for k in case if start<=k<=end]
        for i,part in seek_rows(HERE/record['file'],want).items():
            core[i+start].update(part)
    for cell in case:
        r=core[cell]
        assert int(r['cell'])==cell
        n=int(r['n_episodes'])
        hit=int(r['hits'])
        level=int(r['matched_ppm'])/1e6 if n else None
        h=hit/n if n else None
        out=dict(cell=cell,**config[cell],n_events=int(r['n_events']),n_episodes=n,hits=hit,
            hit_rate=h,matched=level,lift_pp=100*(h-level) if n else None,multiyear=int(r['multiyear']),
            placebo_p=float(r['placebo_p']),bh_q=float(r['bh_q']),rw_p=(1+int(r['rw_ge']))/2001,
            selection_p=(1+int(r['selection_ge']))/1001,shift_valid=int(r['shift_valid']),
            state_valid=int(r['state_valid']),state_ge=int(r['state_ge']),
            t=float(r['t']) if r['t'] else None,
            deflated_score_prob=float(r['deflated_prob']) if r['deflated_prob'] else None)
        yield out


if __name__=='__main__':
    cmd=argparse.ArgumentParser(description=__doc__)
    cmd.add_argument('cells',nargs='+',type=int)
    print(json.dumps(list(records(cmd.parse_args().cells)),indent=2))
