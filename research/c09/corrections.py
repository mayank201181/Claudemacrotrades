"""One BH, stepdown, SPA, deflation and shifted-search reference for every B cell."""
from __future__ import annotations

import argparse
from functools import lru_cache
import json
import subprocess

import numpy as np
import pandas as pd

from build_sweep import STATS, ARCHIVE, compile_engine, HERE, digest, verify_grid, grid, stamp
from grid import LABELS
from inference import bh, deflate, TOL, DRAWS
from sweep_run import file, batch_ranges, kernel

RUN=ARCHIVE/'run'
RAW=ARCHIVE/'universe.bin'
ADJ=ARCHIVE/'adjusted.npy'
N_B=11_350_976
D=1000
CORRECTED=np.dtype([('q','<f8'),('deflated','<f8'),('select_ex','<u2'),
                    ('raw_boot_ex','<u2'),('remain_ex','<u2'),('rw_ex','<u2')])


@lru_cache(1)
def stats():
    return np.memmap(RAW,dtype=STATS,mode='r')


@lru_cache(1)
def corrections():
    return np.load(ADJ,mmap_mode='r')


def read_receipts():
    rows=[]
    source=kernel()
    for b,start,end in batch_ranges():
        meta=json.loads(file(RUN,b,'json').read_text())
        assert not meta['audit_only'] and meta['kernel']==source
        assert meta['first_cell']==start and meta['end_cell']==end
        assert all(digest(file(RUN,b,k))==v for k,v in meta['sha256'].items())
        assert file(RUN,b,'stats').stat().st_size==STATS.itemsize*(end-start)
        rows.append(meta)
    assert len(rows)==len(LABELS)
    return rows


def join_stats():
    with RAW.open('wb') as out:
        for b,start,end in batch_ranges():
            d=np.memmap(file(RUN,b,'stats'),mode='r',dtype=STATS)
            assert (np.isfinite(d['p'])&(d['p']>=0)&(d['p']<=1)).all()
            assert np.all((d['n']<=d['n_active'])&(d['n_active']<=d['pool']))
            assert (d['n']>=d['hits']).all() and (d['free']>=d['multi']).all()
            assert np.array_equal((d['n']>=10)&(d['multi']>=5),d['obs_qualifies'].astype(bool))
            assert (d['rot_n']>=d['rot_ex']).all() and (d['perm_n']>=d['perm_ex']).all()
            d.tofile(out)
    assert RAW.stat().st_size==N_B*STATS.itemsize


def pooled_tops():
    scores=[]; ids=[]
    for b in range(1,len(LABELS)+1):
        z=np.loadtxt(file(RUN,b,'top'))
        assert z.shape==(1001,6)
        ids.append(z[:,::2].astype(np.int64))
        scores.append(z[:,1::2])
    x=np.hstack(scores)
    keys=np.hstack(ids)
    order=np.lexsort((keys,-x),axis=1)[:,:3]
    score=np.take_along_axis(x,order,axis=1)
    cell=np.take_along_axis(keys,order,axis=1)
    score[cell<0]=0.
    return score,cell


def shifted_reference(data,adj,score,cell):
    top=score[1:,0]
    observed=score[0]
    maxima=np.sort(top)
    for _,a,b in batch_ranges():
        x=data[a:b]
        real=(x['hits']-x['expected'])/(x['n']+10)
        eligible=x['obs_qualifies'].astype(bool)
        adj['select_ex'][a:b]=np.where(eligible,D-maxima.searchsorted(real-TOL),D)
        assert (adj['select_ex'][a:b]>=x['rot_ex']).all()
        if eligible.any():
            assert real[eligible].max()<=observed[0]+TOL
    p=(1+(score[1:]>=observed-TOL).sum(axis=0))/(D+1)
    joint=(1+(score[1:].sum(1)>=observed.sum()-TOL).sum())/(D+1)
    d=pd.DataFrame({'draw':np.arange(D+1),'kind':['observed']+['shifted']*D})
    for j in range(3):
        d[f'cell_{j+1}']=cell[:,j]
        d[f'rank_{j+1}']=score[:,j]
    d['sum3']=score.sum(axis=1)
    d.to_csv(HERE/'null_top3_b.csv',index=False,float_format='%.15g')
    return dict(observed_ranks=observed.tolist(),observed_cells=cell[0].tolist(),
                rank_p=p.tolist(),joint_p=float(joint),max_p05_50_95=np.quantile(top,[.05,.5,.95]).tolist())


def rw_solve(threads):
    solver=compile_engine('stepdown')
    expected=json.loads((ARCHIVE/'prepared.json').read_text())['weights_sha256']
    assert digest(ARCHIVE/'weights.bin')==expected
    subprocess.run([solver,RUN,ARCHIVE/'weights.bin',str(len(LABELS)),ARCHIVE/'family',str(threads)],check=True)


def rw_results(data,adj):
    result=np.memmap(ARCHIVE/'family.rw',mode='r',dtype='<u2').reshape(-1,3)
    assert result.shape==(N_B,3) and result.max()<=DRAWS
    for j,name in enumerate(('raw_boot_ex','remain_ex','rw_ex')):
        adj[name]=result[:,j]
    del result
    maxima=np.loadtxt(ARCHIVE/'family.max')
    pd.DataFrame({'draw':np.arange(1,DRAWS+1),'stepdown_max':maxima[:,0],
                  'spa_max':maxima[:,1]}).to_csv(HERE/'bootstrap_max_b.csv',index=False,float_format='%.15g')
    top=float(np.nanmax(data['t']))
    p=(1+(maxima[:,1]>=max(top,0.)-TOL).sum())/(DRAWS+1)
    high=float((1+(maxima[:,0]>=top-TOL).sum())/(DRAWS+1))
    got=float((1+adj['rw_ex'].min())/(DRAWS+1))
    assert abs(got-high)<1e-12
    order=np.argsort(data['t'],kind='stable')
    order=order[np.isfinite(data['t'][order])]
    assert (np.diff(adj['rw_ex'][order].astype(int))<=0).all()
    return dict(max_t=top,spa_p=float(p),minimum_rw_p=got,
        t_estimable=int(np.isfinite(data['t']).sum()),
        bootstrap_max_p05_50_95=np.quantile(maxima[:,0],[.05,.5,.95]).tolist())


def stage_stats(s,c):
    rank=s['obs_qualifies'].astype(bool)
    sel=c['select_ex']<50
    rw=c['rw_ex']<200
    q=c['q']<=.1
    positive=(s['hits']-s['expected'])>s['n']*TOL
    measurable=(s['n']>=2)&(s['multi']>=1)
    return dict(nonempty=int((s['n']>0).sum()),measurable=int(measurable.sum()),
            better=int((positive&measurable).sum()),rankable=int(rank.sum()),
            rankable_better=int((rank&positive).sum()),matched_05=int((s['p']<.05).sum()),
            bh_10=int(q.sum()),rw_10=int(rw.sum()),selection_05=int(sel.sum()),
            selection_and_rw=int((sel&rw).sum()),all_three=int((q&sel&rw).sum()),
            deflated_95=int((c['deflated']>=.95).sum()),
            perm_rankable_positive=int(((s['perm_n']>0)&rank&positive).sum()))


def export_log(receipts,data,adj):
    meta=json.loads((HERE/'grid.json').read_text())['batches']
    rows=[]
    for receipt,design in zip(receipts,meta,strict=True):
        b=receipt['batch']; a=receipt['first_cell']; end=receipt['end_cell']
        assert design['cells']==end-a and design['batch']==b
        rows.append(dict(start_utc=receipt['start'],end_utc=receipt['end'],seconds=receipt['seconds'],
                         **design,first_cell=a,cumulative_cells=end,
                         **stage_stats(data[a:end],adj[a:end]),top_sha256=receipt['sha256']['top']))
    pd.DataFrame(rows).to_csv(HERE/'sweep_log.csv',index=False)


def solve(threads):
    g=verify_grid()
    receipts=read_receipts()
    assert g['cells']==N_B
    print(stamp(),'checking the complete family',flush=True)
    join_stats()
    rw_solve(threads)
    data=stats()
    adj=np.lib.format.open_memmap(ADJ,mode='w+',dtype=CORRECTED,shape=(N_B,))
    top,ids=pooled_tops()
    shifted=shifted_reference(data,adj,top,ids)
    print(stamp(),'reading global maxima',flush=True)
    rw=rw_results(data,adj)
    adj['q']=bh(data['p'])
    print(stamp(),'deflating all scores',flush=True)
    obstacle,adj['deflated']=deflate(data['sr'],data['skew'],data['kurt'],data['n'],N_B)
    adj.flush()
    export_log(receipts,data,adj)
    counts=stage_stats(data,adj)
    info=dict(cells=N_B,**counts,selection=shifted,common_bootstrap=rw,
              deflated_score_hurdle=float(obstacle),deflated_scores=int(np.isfinite(adj['deflated']).sum()),
              minimum_bh=float(adj['q'].min()),minimum_selection=float((1+adj['select_ex'].min())/1001),
              minimum_matched=float(data['p'].min()),kernel=kernel(),stepdown_sha256=digest(HERE/'stepdown.cpp'))
    (HERE/'corrections_b.json').write_text(json.dumps(info,indent=2,sort_keys=True)+'\n')
    print(stamp(),info,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--threads',type=int,default=4)
    solve(parser.parse_args().threads)
