"""Two null experiments, deterministic shared random ranks and conditional max-T.

Condition on the observed number of selections in each eligible stratum. A random
rank assigned to the same auction week is reused across assets, splits and metrics.
The month experiment draws one actual December close in each selected event year.
"""
import numpy as np
import pandas as pd

B = 10000
SEED = 281220261
SPLITS = dict(week=0, month=0, ma50=0, ma200=0, y2w=0, y2m=0, rv=1,
              net=0, pctile=50, change=0, raising=0, raising_92d=0, published_time=0, since2009=0, since2015=0, hiking_ytd=0)
METRICS = ('d0 d1 d2 btc btc_vs5 pd_pct pd_pct_vs5 prior_leg_bp into_bp tu_selloff '
           'stop_minus_prior_bp proxy_tail_bp proxy_verified_clock_bp tail_above_fit_noise_bp '
           'through_beyond_fit_noise_bp close_from_stop_bp close_from_prebid_bp next_leg_bp '
           'next_from_stop_bp next_from_prebid_bp below_prior5_cover d2_dec d2_jan').split()


def variants(frame):
    yield 'all',np.ones(len(frame),bool)
    for k,threshold in SPLITS.items():
        if k not in frame:
            continue
        for op,mask in [('>',frame[k].gt(threshold)),('<=',frame[k].le(threshold))]:
            yield f'{k}{op}{threshold}',mask.fillna(False).to_numpy(bool)


def chance(marks,calendar,out):
    rows=[]
    for label,df,metrics,units in [('sales',marks,METRICS,'week_id'), ('December',calendar,['d0','d1','d2'],'date')]:
        units_id=pd.factorize(df[units])[0]
        rng=np.random.default_rng(SEED + int(label=='December'))
        rank=rng.random((B,max(units_id)+1),dtype=np.float32)
        maximum=np.full(B,-np.inf)
        raw=None
        for asset,c in df.assign(unit=units_id).groupby('asset'):
            c=c.sort_values('date').reset_index(drop=True)
            assert not c.unit.duplicated().any()
            c['since2009']=c.date.dt.year.ge(2009)
            c['since2015']=c.date.dt.year.ge(2015)
            y=c[metrics].to_numpy(float)
            signs=np.concatenate([(y>0).astype(float),(y<0).astype(float)],axis=1)
            rank_i=rank[:,c.unit.to_numpy()]
            strata=(c.month.gt(0).astype(int) if label=='sales' else c.date.dt.year).to_numpy()
            eligible=c.event_date.notna().to_numpy()
            for split,mask in variants(c):
                for cutoff in range(24,31):
                    picked=eligible & (c.event_date.dt.day>=cutoff).to_numpy() & mask
                    if not picked.any():
                        continue
                    # Same missing-data pattern means the same draws for every outcome.
                    support={}
                    for j,valid in enumerate(np.isfinite(y).T):
                        usable=valid & mask
                        if (usable & picked).sum()>0:
                            support.setdefault(usable.tobytes(),[]).extend([j,j+len(metrics)])
                    for key,cols in support.items():
                        ok=np.frombuffer(key,dtype=bool)
                        mask_obs=ok&picked
                        observed=signs[mask_obs][:,cols].sum(axis=0)
                        expected=np.zeros(len(cols))
                        variance=np.zeros(len(cols))
                        draws=np.zeros((B,len(cols)))
                        for s in np.unique(strata[mask_obs]):
                            valid_idx=np.flatnonzero(ok & (strata==s))
                            n=picked[valid_idx].sum()
                            N=len(valid_idx)
                            yy=signs[valid_idx][:,cols]
                            p=yy.mean(axis=0)
                            expected+=n*p
                            variance+=n*p*(1-p)*(N-n)/max(1,N-1)
                            if n==N:
                                draws+=yy.sum(axis=0)
                            else:
                                idx=np.argpartition(rank_i[:,valid_idx],n-1,axis=1)[:,:n]
                                draws+=yy[idx].sum(axis=1)
                        test=variance>1e-12
                        if not test.any():
                            continue
                        score=(draws[:,test]-expected[test])/np.sqrt(variance[test])
                        maximum=np.maximum(maximum,score.max(axis=1))
                        if asset=='2y' and split=='all' and cutoff==26 and 0 in cols:
                            j=cols.index(0)
                            assert test[j]
                            z=(observed[j]-expected[j])/np.sqrt(variance[j])
                            raw=draws[:,j]
                            hits=observed[j]
                        for j,col in enumerate(cols):
                            if test[j]:
                                rows.append([label,asset,cutoff,split,metrics[col%len(metrics)],'up' if col<len(metrics) else 'down',
                                             mask_obs.sum(),int(observed[j]),expected[j],variance[j],(observed[j]-expected[j])/np.sqrt(variance[j])])
        assert raw is not None
        out.append(dict(null=label,draws=B,seed=SEED+int(label=='December'),family_size=sum(r[0]==label for r in rows),
                        z=z,raw_exceed=int((raw>=hits).sum()),max_exceed=int((maximum>=z-1e-10).sum()),
                        p_raw=(1+(raw>=hits).sum())/(B+1),p_search=(1+(maximum>=z-1e-10).sum())/(B+1)))
    pd.DataFrame(rows,columns='null asset cutoff split outcome direction n hits expected variance z'.split()).to_csv(
        'tables/1_family.csv',index=False,float_format='%.9g')
    pd.DataFrame(out).to_csv('tables/1_chance.csv',index=False,float_format='%.9g')
