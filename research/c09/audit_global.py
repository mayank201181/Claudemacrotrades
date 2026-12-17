"""Second calculation of the global stepdown from the saved influences, in sparse matrix form."""
from __future__ import annotations

import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix

from corrections import stats, corrections, RUN, file, N_B, batch_ranges, DRAWS
from sweep_run import INFLUENCE, STATS
from calendars import N_BLOCKS
from inference import weights, TOL
from protocol import HERE, stamp


def check_stepdown(chunk=1536):
    full=stats()
    adj=corrections()
    assert len(full)==len(adj)==N_B
    ref_weights=weights('B').T.copy()
    load=[]
    size=0
    index=np.zeros(N_B,dtype=np.int64)
    for b,a,z in batch_ranges():
        effects=np.memmap(file(RUN,b,'influence'),mode='r',dtype=INFLUENCE)
        index[a:z]=full['offset'][a:z]+size
        load.append(effects)
        size+=len(effects)
    all_effects=np.concatenate(load)
    del load
    t=full['t'].copy()
    n=full['n'].copy()
    ordered=np.flatnonzero(np.isfinite(t))
    ordered=ordered[np.argsort(t[ordered],kind='stable')]
    assert (n[ordered]>=2).all() and n[ordered].sum()==size
    recorded=np.zeros(len(ordered),dtype=np.int32)
    # Separate computation from the C++ loop. Sparse calendar rows are reconstituted
    # and multiplied by the complete common matrix in small consecutive t-slices.
    maxima=np.full(DRAWS,-np.inf)
    spa=np.zeros(DRAWS)
    cutoff=-np.sqrt(2*np.log(np.log(N_BLOCKS)))
    max_sum=0.
    marginal_errors=0
    for h in range(0,len(ordered),chunk):
        ix=ordered[h:h+chunk]
        ptr=np.r_[0,np.cumsum(n[ix])]
        offsets=np.repeat(index[ix]-ptr[:-1],n[ix])+np.arange(ptr[-1])
        take=all_effects[offsets]
        z=csr_matrix((take['value'],take['block'].astype(int),ptr),shape=(len(ix),N_BLOCKS))
        assert z.has_canonical_format
        max_sum=max(max_sum,float(np.abs(z.sum(axis=1)).max()))
        boot=z@ref_weights
        level=t[ix,None]
        marginal_errors+=int(((boot>=level-TOL).sum(axis=1)!=adj['raw_boot_ex'][ix]).sum())
        spa=np.maximum(spa,np.max(boot+np.where(level<cutoff,level,0.),axis=0))
        boot[0]=np.maximum(maxima,boot[0])
        np.maximum.accumulate(boot,axis=0,out=boot)
        maxima=boot[-1].copy()
        recorded[h:h+len(ix)]=(boot>=level-TOL).sum(axis=1)
        if h%(chunk*500)==0:
            print(stamp(),'sparse replay',h,'/',len(ordered),flush=True)
    # Only the last row of each identical-t group includes all tied hypotheses.
    sorted_t=t[ordered]
    ends=np.flatnonzero(np.r_[sorted_t[1:]!=sorted_t[:-1],True])
    tied=np.repeat(recorded[ends],np.diff(np.r_[-1,ends]))
    step=np.maximum.accumulate(tied[::-1])[::-1]
    errors=int((step!=adj['rw_ex'][ordered]).sum())
    remain=int((tied!=adj['remain_ex'][ordered]).sum())
    ref=pd.read_csv(HERE/'bootstrap_max_b.csv')
    deviation=float(np.max(np.abs(maxima-ref.stepdown_max)))
    drift=float(np.max(np.abs(spa-ref.spa_max)))
    assert marginal_errors==remain==errors==0 and max(deviation,drift)<1e-10 and max_sum<1e-9
    assert np.all(adj['rw_ex'][~np.isfinite(t)]==DRAWS)
    return dict(testable=len(ordered),residuals=size,draws=DRAWS,
        defined_bootstrap_scores=len(ordered)*DRAWS,tie_groups=len(ends),max_zero_sum_error=max_sum,
        marginal_mismatches=marginal_errors,remaining_mismatches=remain,stepdown_mismatches=errors,
        peak_deviation=deviation,spa_peak_deviation=drift)


def check_other():
    s,c=stats(),corrections()
    # Verify sorted raw p against the BH critical line, including every unscored test.
    p=np.sort(s['p'])
    gaps=p*N_B/np.arange(1,N_B+1)
    ix=np.argsort(s['p'],kind='stable')
    q=np.minimum(1.,np.minimum.accumulate(gaps[::-1]))[::-1]
    qerr=float(np.max(np.abs(q-c['q'][ix])))
    assert qerr<1e-12
    null=pd.read_csv(HERE/'null_top3_b.csv',float_precision='round_trip')
    ref=null.loc[null.draw>0,'rank_1'].to_numpy()
    peak=float(null.rank_1.iloc[0])
    ranks=np.flatnonzero(s['obs_qualifies'])
    score=(s['hits'][ranks]-s['expected'][ranks])/(s['n'][ranks]+10)
    assert abs(peak-score.max())<1e-12
    # Verify at all unique jumps of the 1,000-draw maximum CDF to guard against
    # accidental rank-specific inference in the public cell table.
    z=np.argsort(score)
    groups=c['select_ex'][ranks[z]].astype(int)
    assert np.all(np.diff(groups)<=0)
    jumps=np.flatnonzero(np.r_[True,groups[1:]!=groups[:-1]])
    ends=np.r_[jumps[1:]-1,len(groups)-1]
    for j in np.r_[jumps,ends]:
        assert int((ref>=score[z[j]]-TOL).sum())==groups[j]
    assert np.all(c['select_ex'][s['obs_qualifies']==0]==1000)
    sel=c['deflated']>=.95
    by_size={}
    for label,keep in [('one_to_four',s['n']<5),('five_to_nine',(s['n']>=5)&(s['n']<10)),
                       ('ten_plus',s['n']>=10),('rankable',s['obs_qualifies']==1)]:
        by_size[label]=int((sel&keep).sum())
    return dict(bh_max_abs_difference=qerr,bh10_count=int((gaps<=.1).sum()),
       rankable=len(ranks),selection_CDF_groups=len(jumps),deflated_above_95=by_size,
       score_sd=float(np.nanstd(s['sr'],ddof=1)),max_abs_score=float(np.nanmax(np.abs(s['sr']))))


if __name__=='__main__':
    a=check_other()
    b=check_stepdown()
    (HERE/'global_audit.json').write_text(json.dumps({**a,**b},indent=2,sort_keys=True)+'\n')
    print(stamp(),a,b,flush=True)
