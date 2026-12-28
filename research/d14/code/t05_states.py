"""Risk metrics in the C12 states, matching each condition to its own observable dates."""
from t05 import market,signals,outcomes,write,aggregate,LABELS,START
from condition import market as state_market
from states import conditions,nearest
import pandas as pd
import numpy as np
from scipy.stats import binom


def describe(book,filt,eligible,h,asset,group,split,*,fixed_base=None):
    a=book[filt]
    b=book[eligible] if fixed_base is None else fixed_base
    z,y=aggregate(a),aggregate(b)
    row=dict(asset=asset,group=group,split=split,h=h,n=len(a),base_n=len(b),
             thin=0<len(a)<10,thin_dates=' '.join(a.entry.dt.strftime('%Y-%m-%d')) if len(a)<10 else '')
    for field in ['spx_med','dd_med','dd_hits','dd_rate','vix_change_med','rv_med','gap_med','gap_match_n',
                  'gap_match_med','put_n','put_med','call_med','put_mean','call_mean']:
        row[field]=z[field]
        row['base_'+field]=y[field]
    p=y['dd_rate']
    k=z['dd_hits']
    n=len(a)
    row['dd_iid_tail']=(binom.sf(k-1,n,p) if k>=n*p else binom.cdf(k,n,p)) if n else np.nan
    return row


def risk_panel():
    x=market()[0]
    flags,known,_=signals(x)
    rows=[]
    books=[]
    for h in [5,10]:
        i=np.arange(x.index.searchsorted(START),len(x)-h)
        z=outcomes(x,i,i+h,i,i+h,h)
        z.index=pd.DatetimeIndex(z.entry).rename('signal')
        books.append(z)
        for asset in ['^GSPC','^VIX']:
            p=state_market(asset)[1].shift().loc[z.index]
            for key,mask in conditions(p):
                for group in LABELS:
                    valid=mask & known.loc[z.index,group]
                    included=valid & flags.loc[z.index,group]
                    rows.append(describe(z,included,valid,h,asset,group,key))
        # Additional low-VIX control for the same A events, retaining the full calendar base in 05_summary.
        for lab,subset in [('all',flags.A.notna()),('holiday',flags.holiday),('regular',~flags.holiday),
                           ('shock',flags.shock),('no_shock',~flags.shock),('major',flags.major),('no_major',~flags.major)]:
            valid=x.VIX.lt(16)&subset
            rows.append(describe(z,flags.loc[z.index,'A']&subset.loc[z.index],valid.loc[z.index],h,'^VIX','A','below 16 / '+lab))
    write(pd.DataFrame(rows),'risk_states')
    # Include both prior states (before the triple and before the latest pair).
    by_asset=[]
    for asset in ['^GSPC','^VIX']:
        pre=state_market(asset)[1]
        p=pre.shift().loc[z.index].copy()
        p['pre']=pre.index.to_series().shift().reindex(z.index)
        for group in ['A','B','C','AB','AC','BC','ABC','two_plus','relaxed','cluster','all_dates']:
            pool=p if group=='all_dates' else p[flags.loc[z.index,group]]
            if pool.empty:
                continue
            for target in ['2026-12-22','2026-12-23']:
                hist=nearest(pool,pre.loc[target])
                hist['target_prior']=target
                hist['group']=group
                hist['asset']=asset
                hist['rank']=range(1,len(hist)+1)
                by_asset.append(hist)
    candidates=pd.concat(by_asset).rename_axis('entry').reset_index()
    paths=pd.concat(books,ignore_index=True)
    fields=['entry','h','end','spx','dd','vix_change','rv','gap','iv_match','gap_match','put','call']
    nearby=candidates.merge(paths[paths.h.isin([5,10])][fields],on='entry',how='left')
    assert len(nearby)==2*len(candidates) and nearby.h.notna().all()
    write(nearby,'risk_nearest')


if __name__=='__main__':
    risk_panel()
