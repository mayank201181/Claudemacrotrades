"""One matched sign check on every unshortlisted, transferable counterpart.

Never use the private projection rows to create a candidate. Only the prespecified
counts and distributions leave the workspace. The locked 20 use separate panels.
"""
from __future__ import annotations

from dataclasses import replace
from functools import lru_cache
import gc
import json
from pathlib import Path
import subprocess

import numpy as np
import pandas as pd

from calendars import blocks, days, DAY, START, CUT, phase
from signals import US, FIRST, RATES, DISCOVERY, HOLDOUT, catalogue, ARCHIVE
from folds import clocks, supplemental
from protocol import HERE, WORK, stamp, digest
from grid import TARGETS, DOLLARS, ISO_MAP, LABELS, grid, lookup, verify_grid
from build_sweep import DATA, MAGIC, STATE_NAMES, compile_engine, ints, matrix
from panels_b import (check_lock, strata, event_panel, months_phase, state_symbol, state_values,
                      forecast)
from counterparts import (map_leg, map_target, required_state, target_path, early_events,
                          ODD, SPOT, early_state, retimed, frame_for, joint_history)
from corrections import stats, N_B, batch_ranges, TOL
from surface import expanded, CHOICES

ROOT=WORK/'confirmation'
TEST=ARCHIVE/'identity'
RESULT=np.dtype([('expected','<f8'),('blocks','<u8',(3,)),('active','<i4'),('n','<i4'),
                 ('hits','<i4'),('multi','<i4'),('mapped','<u2'),('covered','<u2'),
                 ('observed','<u2'),('positive','<u2')])
assert RESULT.itemsize==56


@lru_cache(None)
def requests():
    plan=grid()
    year=catalogue().discovery_start.str[:4].astype(int).to_numpy()
    begin=np.maximum(year[plan.signal],np.where(plan.confirm>=0,year[plan.confirm],1900))
    begin=np.maximum(begin,np.where(plan.state.str.startswith('slope_'),1976,1900))
    jobs=np.unique(np.c_[plan.menu.to_numpy(),(plan.batch==6).to_numpy(dtype=int),begin],axis=0)
    mapping=set()
    for menu,spill,floor in jobs:
        for tid in lookup()[menu]:
            mapping.add((int(spill),tid,max(int(floor),TARGETS[tid].start.year)))
    return sorted(mapping)


def target_registry(role,iso):
    """Expand only slots present in the frozen discovery ledger."""
    projections={}
    route=[]
    for spill,tid,yr in requests():
        t=TARGETS[tid]
        floor=pd.Timestamp(yr,1,1)
        start,end=floor,CUT
        if role=='early':
            if t.economy!=US:
                continue
            dest=t
            start,end=START,floor-DAY
        elif role=='geographic':
            dest=map_target(t,iso,spillover=bool(spill))
        elif role=='direct':
            if spill or t.instrument not in DOLLARS:
                continue
            dest=map_target(t,iso,direct=True)
        elif role=='identity':
            dest=t
        else:
            raise ValueError(role)
        if dest is None:
            continue
        key=dest,start,end
        k=projections.setdefault(key,len(projections))
        route.append((spill,tid,yr,k))
    return projections,route


def clocks_to_replace(role):
    if role in ('identity','direct'):
        return []
    all_clocks=[*clocks().values(),*supplemental().values()]
    if role=='early':
        return [s for s in all_clocks if s.start in (FIRST,RATES)]
    return [s for s in all_clocks if s.iso not in (US,'WLD')]


def panel_wire(f,t,start,end):
    if t.mode=='event':
        panel=early_events(t,end) if end<CUT else event_panel(t)
        keep=panel.dates>=start
        dates=panel.dates[keep]
        st=panel.status[keep]
        success=panel.is_event[keep]
        ints(f,1,len(dates),0)
        matrix(f,days(dates),dates.year,blocks(dates),strata(dates,st),success,dates.year)
        return
    p=target_path(t,start,end)
    dates=p.dates
    labels=months_phase(t.economy,start,end)
    y=np.where(np.isfinite(p.change),p.change*t.sign>0,-1)
    status=np.full((len(STATE_NAMES),len(dates)),-1,dtype='i1')
    status[0]=1
    if start>=FIRST or end<CUT:
        for i,state in enumerate(STATE_NAMES[1:],1):
            if state.startswith('slope_') and start==FIRST:
                continue
            status[i]=required_state(state,t,start,end)
    ints(f,0,len(dates),len(status))
    matrix(f,days(dates),dates.year,blocks(dates),strata(dates,labels),y,p.stop.year.fillna(9999))
    status.tofile(f)


def write_panel(role,iso,path):
    if role!='identity':
        check_lock()
    projections,mapping=target_registry(role,iso)
    tape=clocks_to_replace(role)
    with path.open('xb') as f:
        ints(f,MAGIC,len(tape))
        for s in tape:
            start=START if role=='early' else s.start
            end=s.start-DAY if role=='early' else CUT
            alias=map_leg(s,iso,start,end)
            c=alias.clock
            assert c.available.is_unique and c.available.is_monotonic_increasing
            assert c.available.between(start,end).all()
            ints(f,s.id,s.start.year,len(c))
            matrix(f,days(c.available),c.direction)
        ints(f,len(projections))
        for key in projections:
            panel_wire(f,*key)
        ints(f,len(mapping))
        np.asarray(mapping,dtype='<i4').tofile(f)
        ints(f,MAGIC)
    for fn in (retimed,frame_for,joint_history):
        fn.cache_clear()
    gc.collect()
    return dict(role=role,iso=iso,targets=len(projections),slots=len(mapping),
                replacement_clocks=len(tape),sha256=digest(path))


def project(role,countries,root,omitted,threads=3):
    if role!='identity':
        check_lock()
    root.mkdir(exist_ok=True,parents=True)
    solver=compile_engine('validation_grid')
    receipt=[]
    paths=[]
    for country in countries:
        path=root/(role+'_'+country+'.wire')
        receipt.append(write_panel(role,country,path))
        paths.append(path)
        print(stamp(),role,country,'counterparts staged',flush=True)
    excluded=root/(role+'_reserved.txt')
    excluded.write_text(''.join(str(i)+'\n' for i in omitted))
    dest=root/(role+'.totals')
    if dest.exists():
        raise FileExistsError('Committed projection role cannot be overwritten')
    subprocess.run([solver,DATA,excluded,dest,str(threads),*paths],check=True)
    assert dest.stat().st_size==N_B*RESULT.itemsize
    raw=np.memmap(dest,dtype=RESULT,mode='r')
    assert not raw['mapped'][omitted].any()
    assert (raw['positive']<=raw['observed']).all() and (raw['observed']<=raw['covered']).all()
    assert (raw['covered']<=raw['mapped']).all()
    assert (raw['hits']<=raw['n']).all() and (raw['n']<=raw['active']).all()
    return raw,receipt


def audit_identity(folder):
    """Run the confirmation code on discovery inputs only, as a full integration test."""
    verify_grid()
    exclude=pd.read_csv(CHOICES).cell.to_numpy()
    data,receipt=project('identity',['discovery'],folder,exclude)
    eligible=np.ones(N_B,dtype=bool)
    eligible[exclude]=False
    observed=stats()
    assert np.all(data['mapped'][eligible]==1)
    fields={}
    for a,b in [('active','n_active'),('n','n'),('hits','hits'),('multi','multi')]:
        fields[a]=int(((data[a]!=observed[b])&eligible).sum())
    max_diff=float(np.max(np.abs(data['expected']-observed['expected'])[eligible]))
    result=dict(against='discovery inputs only',checked=int(eligible.sum()),
                omitted=int(len(exclude)),mismatches=fields,max_abs_expected_diff=max_diff,
                projection=receipt)
    print(stamp(),result,flush=True)
    assert not any(fields.values()) and max_diff<1e-10
    (HERE/'projection_audit.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')


def popcount(x):
    parts=x.copy().view('u1').reshape(len(x),-1)
    count=np.unpackbits(np.arange(256,dtype='u1').reshape(-1,1),axis=1).sum(axis=1).astype('u1')
    return count[parts].sum(axis=1)


def aggregate(role,x,excluded):
    """No named hypotheses in this output. Each row is a predeclared family."""
    foreground=stats()
    reserved=np.zeros(N_B,dtype=bool)
    reserved[excluded]=True
    tg=expanded()[1]
    kind=np.array([t.mode=='event' for t in TARGETS])[tg]
    rows=[]
    for b,a,z in batch_ranges():
        segment=x[a:z]
        ok=~reserved[a:z]
        observed=segment['n']>0
        count=popcount(segment['blocks'])
        eligible=observed&(segment['n']>=10)&(segment['multi']>=5)&(count>=5)
        lifts=(segment['hits']-segment['expected'])*100/np.where(observed,segment['n'],np.nan)
        s=foreground[a:z]
        discovery=(s['obs_qualifies']>0)&(s['hits']-s['expected']>TOL*s['n'])
        win=lifts>TOL*100
        for mode,subset in [('event',kind[a:z]),('forward',~kind[a:z])]:
            keep=ok&subset
            if not keep.any():
                continue
            positive_both=keep&eligible&discovery
            def distribution(mask):
                if not mask.any():
                    return [np.nan]*3
                return np.quantile(lifts[mask],[.25,.5,.75])
            p25,med,p75=distribution(positive_both)
            rows.append(dict(role=role,batch=b,family=LABELS[b-1],mode=mode,questions=int(keep.sum()),
                counterpart=int((keep&(segment['mapped']>0)).sum()),
                covered=int((keep&(segment['covered']>0)).sum()),episodes_observed=int((keep&observed).sum()),
                episodes_10_multi_5_blocks_5=int((keep&eligible).sum()),
                enough_and_positive=int((keep&eligible&win).sum()),rankable_positive_discovery=int((keep&discovery).sum()),
                rankable_positive_with_support=int(positive_both.sum()),
                also_positive=int((positive_both&win).sum()),
                same_sign_share=win[positive_both].mean() if positive_both.any() else np.nan,
                transfer_lift_p25=p25,transfer_lift_median=med,transfer_lift_p75=p75))
    assert sum(r['questions'] for r in rows)==N_B-len(excluded)
    return rows


def run_broad(threads=3):
    check_lock()
    rows,proof=[],[]
    omitted=pd.read_csv(HERE/'shortlist.csv').cell.to_numpy()
    for title,role,countries in [('odd','geographic',ODD),('early','early',[US]),
                                 ('AUD','direct',['AUS']),('JPY','direct',['JPN'])]:
        where=ROOT/title
        x,receipt=project(role,countries,where,omitted,threads)
        rows.extend(aggregate(title,x,omitted))
        proof.append(dict(test=title,panels=receipt,aggregate_sha256=digest(where/(role+'.totals')),
                          locked_omitted=len(omitted),grid_rows=N_B))
        del x
    with (HERE/'holdout_surface.csv').open('x') as f:
        pd.DataFrame(rows).to_csv(f,index=False,float_format='%.12g')
    with (HERE/'projection_receipt.json').open('x') as f:
        json.dump(proof,f,indent=2,sort_keys=True)
        f.write('\n')


if __name__=='__main__':
    audit_identity(TEST)
