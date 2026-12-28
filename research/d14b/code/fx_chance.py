"""One calendar vote, common random priorities, maximum over the topic search."""
import numpy as np
import pandas as pd
from scipy.stats import hypergeom
from fx import read, save, H, CUTS, MA, chosen
from t12 import masks, states
from states import conditions

DRAWS = 10000
SEED = 2026122802


def choices(f,lagged):
    # The confirmation grid, including the primary, and D14 timing.
    for label,g in [('closing',f),('lagged',lagged)]:
        for cut in CUTS:
            for ma in MA:
                for h in H:
                    subset = chosen(g,cut,ma)
                    base = g[g.location.le(cut)&g.move.lt(0)&g['gap'+str(ma)].notna()]
                    yield (f'{label}|FX|{cut}|{ma}|{h}',subset,base,'r'+str(h))
    # Actual D14 T12 search, reconstructed from the pinned formation, path and pre-state tables.
    full = read('formation').merge(read('paths')[['date','asset','d5','d20']],on=['date','asset'],validate='1:1')
    pre = read('pre').rename(columns={'month':'mom21'})
    full = full.merge(pre,on=['date','asset'],validate='1:1')
    main = ['all','equity','FX','bond','bond abroad','commodity','bitcoin','metals','non-equity']
    for group,g in masks(full):
        for label,q in states(g):
            for h in (5,20):
                # For the December-only comparison shuffle the state among low baskets,
                # or the low tag among all December baskets where state=all.
                donors = g if label=='all' else g[g.low]
                yield f'D14|{group}|{label}|{h}',q[q.low],donors,'d'+str(h)
        if group in main:
            for label,flag in conditions(g.assign(month=g.mom21)):
                for h in (5,20):
                    yield f'pre|{group}|{label}|{h}',g[flag&g.low],g[g.low],'d'+str(h)
    for symbol,g in full.groupby('symbol'):
        for h in (5,20):
            yield f'asset|{symbol}|{h}',g[g.low],g,'d'+str(h)
        # Per-series pre-state splits as well as the pooled ones.
        for label,flag in conditions(g.assign(month=g.mom21)):
            for h in (5,20):
                yield f'pre asset|{symbol}|{label}|{h}',g[flag&g.low],g[g.low],'d'+str(h)


def pools(f,lagged):
    for name,selected,base,ret in choices(f,lagged):
        allmonths = selected.groupby('month')[ret].mean().dropna()
        target = allmonths[allmonths.index.str.endswith('-12')]
        if target.empty:
            continue
        yield 'months',name,allmonths,target.index
        # At mixed-clock dates retain the exact selected names in target years.
        # Unselected years use the same low/down mandate without the dollar condition.
        dec = base[base.dec].groupby('month')[ret].mean().dropna()
        dec = target.combine_first(dec)
        yield 'years',name,dec,target.index


def randomize(f,lagged):
    gen = np.random.default_rng(SEED)
    month = pd.period_range('1990-01','2026-11',freq='M').astype(str)
    priorities = gen.random((DRAWS,len(month)))
    maxima = {label:np.zeros(DRAWS) for label in ['months','years']}
    detail = []
    # Reuse rankings for overlapping and duplicate test cells. Limit in-memory cache to the last.
    previous,order = None,None
    for pool,name,x,target in pools(f,lagged):
        n,k = len(x),len(target)
        if n<=k:
            continue
        ix = month.get_indexer(x.index)
        assert ix.min()>=0
        key = (ix.tobytes(),k)
        principal = name in ('closing|FX|10|50|5','lagged|FX|10|50|5')
        for sign in (1,-1):
            hit = (sign*x<0).to_numpy(dtype=np.int8)
            if sign==-1 and not (x==0).any():
                continue  # no ties, complementary statistic included by absolute value
            total = int(hit.sum())
            obs = int(hit[x.index.isin(target)].sum())
            mu = k*total/n
            sd = (k*(total/n)*(1-total/n)*(n-k)/(n-1))**.5
            if sd==0 and not principal:
                continue
            if key!=previous:
                order = np.argpartition(priorities[:,ix], k-1, axis=1)[:,:k].copy()
                previous = key
            counts = hit[order].sum(axis=1)
            z = (obs-mu)/sd if sd else 0.
            if sd:
                maxima[pool] = np.maximum(maxima[pool],abs(counts-mu)/sd)
            detail.append(dict(pool=pool,test=name,side='lower' if sign==1 else 'higher',k=k,n=n,
                               observed=obs,total=total,z=z,draws=DRAWS,
                               raw=(1+int((counts>=obs).sum()))/(DRAWS+1),
                               exact=hypergeom.sf(obs-1,n,total,k)))
    out = pd.DataFrame(detail)
    save(out,'search_family')
    results = out[out.test.isin(['closing|FX|10|50|5','lagged|FX|10|50|5'])&out.side.eq('lower')].copy()
    results['maxT'] = [(1+int((maxima[r.pool]>=r.z-1e-11).sum()))/(DRAWS+1) for r in results.itertuples()]
    results['trials'] = results.pool.map(out.groupby('pool').size())
    results['seed'] = SEED
    save(results,'chance')
