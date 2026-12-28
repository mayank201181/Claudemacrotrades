"""One release, one vote. Family-wise max statistic on synchronized random ranks.

Within each endpoint's eligible release set, a common random ordering reallocates
conditions, preserving their sizes and overlap. Responses and ties stay intact.
"""
from pathlib import Path
import sys

import numpy as np
import pandas as pd

sys.path.insert(0,str(Path('.cache/d14/code').resolve()))
from states import conditions  # D14 cutoffs, including state and positioning
from minutes import D, SYMBOL, save

B = 20_000
SEED = 2026122803
LABELS = {**SYMBOL, 'SPX':'^GSPC', 'DXY':'DX-Y.NYB'}


def masks(cal, sym):
    # Mirror D14/t08_stats.groups. Apply the D14 state splits as a conservative
    # superset, including combinations absent from the displayed shortlist.
    d=cal.december
    h=cal.hike
    official=cal.status.eq('official')
    groups={
        'all':np.ones(len(cal),dtype=bool),'ordinary':~cal.selected,'selected':cal.selected,
        'December':d,'hike':h,'two or more dissents':cal.two_plus,'December hike':d&h,
        'unanimous December hike':d&h&cal.n_dissent.eq(0),'26-31 December':cal.holiday,
        'hike confirmed clock':h&official,'December hike confirmed clock':d&h&official,
        'hawkish vs chair':cal.chair_comparison.eq('hawkish'),
        'other vs chair':cal.chair_comparison.isin(['flat','dovish']),
        'hold':cal.action_bp.eq(0),'cut':cal.action_bp.lt(0),
        'since 2012':cal.index.year>=2012,'hikes since 2012':h&(cal.index.year>=2012)
    }
    a = pd.read_csv(D/'08_state_paths.csv',parse_dates=['anchor'])
    states=a[a.asset.eq(sym)].drop_duplicates('anchor').set_index('anchor').reindex(cal.index)
    controls={'all':np.ones(len(cal),dtype=bool),**dict(conditions(states))}
    return pd.DataFrame({f'{g} / {z}':np.asarray(u)&np.asarray(v)
                         for g,u in groups.items() for z,v in controls.items()},index=cal.index)


def responses(a,x):
    out={}
    for col in ['m30','m60','release_close','release_next','next_leg','D0','next_day']:
        out['positive '+col]=a[col].gt(0).astype(float).where(a[col].notna())
    for col in [c for c in a if c.startswith('keep_')]:
        out[col]=a[col]
    for col in ['release_close','release_next']:
        out['extend '+col]=(a.m30*(a[col]-a.m30)).gt(0).astype(float).where(
                           a.m30.notna()&a.m30.ne(0)&a[col].notna())
    if x is not None:
        out['second half']=x.hit
        out['next session']=x.next_hit
        for w in [15,30,45]:
            for t in [0,.25,.5,1.]:
                sel=x[f'hit{w}']
                if t:
                    sel=sel.where(x[f'first{w}'].abs()>t*x[f'usual{w}'])
                out[f'{w}m threshold {t}']=sel
    return out


def shuffle(panel,cal,marks):
    rng=np.random.default_rng(SEED)
    ranks=rng.random((B,len(cal)))
    maxima=np.zeros(B)
    details=[]
    raw=None
    for asset,sym in LABELS.items():
        labels=masks(cal,sym)
        a=marks[marks.asset.eq(asset)].reindex(cal.index)
        x=panel[panel.asset.eq(asset)].set_index('date').reindex(cal.index) if asset in SYMBOL else None
        for name,series in responses(a,x).items():
            ok=series.notna().to_numpy()
            y=series.to_numpy(dtype=float)[ok]
            n=len(y)
            if n<2 or np.std(y)==0:
                continue
            # Mean and SD under SRS without replacement, including each eligible
            # case in the reference pool. No asymptotic p-value is used.
            flags=labels.to_numpy(dtype=float)[ok]
            k=flags.sum(axis=0)
            valid=(k>0)&(k<n)
            p=y.mean()
            sd=np.sqrt(k*(n-k)/(n-1)*p*(1-p))
            z=(y-p)@flags/np.where(valid,sd,1.)
            primary=(asset=='TU' and name=='second half')
            ix=labels.columns.get_loc('hike / all')
            if primary:
                assert valid[ix]
                observed=z[ix]
                n_hike=int(k[ix])
                hits=int(y@flags[:,ix])
                base=p
            # Consolidate numerically identical masks within an endpoint.
            weights=np.unique(flags[:,valid].T,axis=0).T
            counts=weights.sum(axis=0)
            w=np.ascontiguousarray(weights/np.sqrt(counts*(n-counts)/(n-1)*p*(1-p)))
            order=np.argsort(ranks[:,ok],axis=1)
            shuffled=y[order]-p
            if primary:
                primary_z=shuffled@flags[:,ix]/sd[ix]
                raw=(1+np.count_nonzero(primary_z>=observed-1e-10))/(B+1)
            for i in range(0,B,1000):
                # Two-sided max gives credit to the scan for looking either way.
                zsim=shuffled[i:i+1000]@w
                maxima[i:i+1000]=np.maximum(maxima[i:i+1000],np.max(np.abs(zsim),axis=1))
            details.append(dict(asset=asset,endpoint=name,eligible=n,base=p,
                                splits=int(valid.sum()),distinct_splits=len(counts)))
    assert raw is not None
    search=(1+np.count_nonzero(maxima>=observed-1e-10))/(B+1)
    assert search+1e-12>=raw
    save(pd.DataFrame(details),'family')
    save(pd.DataFrame([dict(shuffles=B,seed=SEED,n=n_hike,hits=hits,base=base,
                         z=observed,p_raw=raw,p_search=search,
                         max_z_95=np.quantile(maxima,.95))]),'chance')
