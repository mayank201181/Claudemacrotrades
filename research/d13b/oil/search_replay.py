"""Additional all-asset permutation audit of D13 T01, conditional on its split counts.

Replay the archived code's outcome formulas and split masks. Preserve every
original comparison denominator, including the special same-condition ones.
Require agreement on the four original counts per row before grouping. Never
replace the original grading bound with this supplemental calculation.
"""
from collections import defaultdict
import io
import json
from unittest.mock import patch

import numpy as np
import pandas as pd
from scipy.stats import hypergeom

from replay_inputs import common, states, scan, quotes, DETAIL, OIL, source

SEED = 20261227017
DRAWS = 20000
TARGET = ('Brent','gap ≥ 1% vs same condition','half_tue')


def prepare():
    census = pd.concat([pd.read_csv(DETAIL/f't01_{s}splits.csv') for s in ('','quote_')])
    census = census.set_index(['asset','split','metric'],verify_integrity=True)
    assert census.threshold.eq(0).all() and len(census)==2425
    events = pd.read_csv(io.BytesIO(source('d13/data/oil_events.csv')),
                         parse_dates=['monday']).set_index('monday').sort_index()
    prices = pd.concat([pd.read_csv(DETAIL/f't01_{s}.csv',parse_dates=['monday','pre'])
                        for s in ('oil','asia')])
    core = {}
    for asset, sub in prices.groupby('asset'):
        # Only the 78 report-date states enter the D13 splits. Reuse these
        # directly rather than refitting a state from a revised macro history.
        panel = sub.set_index('pre')[list(states.THRESH)].copy()
        panel.loc[pd.Timestamp('2026-12-24')] = np.nan
        core[asset] = panel.sort_index()
    return census, events, core


def collect(census, events, panels):
    records = {}
    conditional = {asset: iter(list(dict.fromkeys(group for a,group,m in census.index
                        if a==asset and group.endswith(' vs same condition')))) for asset in scan.SYMS}

    def capture(rows, base, windows, asset, extras=None):
        if asset in scan.SYMS and extras is None:
            groups = [(next(conditional[asset]),pd.Series(True,index=rows.index))]
        else:
            groups = [('all',pd.Series(True,index=rows.index)),*states.conditions(rows)]
            groups += list((extras or {}).items())
        for metric in windows:
            y = base[metric].dropna().sort_index()
            assert y.index.is_unique and y.index.isin(scan.MON).all()
            for name,mask in groups:
                label = (asset,name,metric)
                assert label not in records
                selected = y.index.isin(rows.index[mask])
                records[label] = (y,selected)
        # Only the masks are used. The callers also request a summary table.
        return pd.DataFrame([dict(split='all', metric='', n=0, above=0, median=0,
                                  base_n=0, base_above=0, base_median=0)])

    for asset in [*scan.SYMS,*scan.ASIA]:
        # Bypass neighbour estimation and the state-only daily currency call.
        # Outcome clocks, session cuts and all conditional denominators stay as in D13.
        with patch.object(scan,'panel',return_value=panels[asset]), \
             patch.object(scan,'nearest',return_value=None), \
             patch.object(scan,'usd_cross',return_value=None), \
             patch.object(scan,'splits',capture):
            func=scan.oil if asset in scan.SYMS else scan.asia
            func(asset,events)
        print('Rebuilt',asset,flush=True)
    for asset in ('Brent','WTI','Gold'):
        with patch.object(quotes,'splits',capture), patch('builtins.print'):
            quotes.run(asset,events)
        print('Rebuilt',asset,'quotes',flush=True)
    return records


def design(census, records):
    assert set(records)==set(census.index), (set(census.index)-set(records),set(records)-set(census.index))
    by_pool = defaultdict(dict)
    results = []
    target = None
    for key, prior in census.iterrows():
        y, chosen = records[key]
        pos = (y>0).to_numpy()
        original = [int(prior[k]) for k in ('n','above','base_n','base_above')]
        reproduced = [int(chosen.sum()),int(pos[chosen].sum()),len(y),int(pos.sum())]
        if reproduced != original:
            raise ValueError((key, original, reproduced))
        # One run of consecutive qualifying 2026 dates counts once in each
        # comparison. Exclude later dates from both numerator and reference.
        dates = y.index[chosen & (y.index.year==2026)]
        kept = ~y.index.isin(dates.intersection(dates+pd.Timedelta(days=7)))
        flag, outcome = chosen[kept], pos[kept]
        pool = tuple(scan.MON.get_indexer(y.index[kept]).tolist())
        n, m = int(flag.sum()),len(flag)
        k, h = int(outcome[flag].sum()),int(outcome.sum())
        variable = 0<n<m and 0<h<m
        row = dict(asset=key[0],split=key[1],metric=key[2],d13_n=original[0],
                   d13_above=original[1],d13_base_n=original[2],d13_base_above=original[3],
                   linked=int((~kept).sum()),n=n,above=k,base_n=m,base_above=h,
                   variable=variable, tail=np.nan)
        if variable:
            vals = np.arange(n+1)
            tails = np.minimum(hypergeom.sf(vals-1,m,h,n),hypergeom.cdf(vals,m,h,n))
            row['tail'] = tails[k]
            # Identical vectors have identical tails in every permutation.
            identity = (np.packbits(flag).tobytes(),np.packbits(outcome).tobytes())
            by_pool[pool][identity] = (np.flatnonzero(flag),outcome,tails)
        if key==TARGET:
            assert (n,k,m,h)==(9,8,54,25) and original==[10,9,55,26]
            target = float(hypergeom.sf(k-1,m,h,n))
        results.append(row)
    assert target is not None
    return pd.DataFrame(results), by_pool, target


def replay(by_pool, threshold):
    # Global date keys. Within every eligible universe, shuffle labels without
    # replacement in the order induced by those same keys. Preserve correlations
    # between outcomes and overlap of the observed labels in identical pools.
    rng = np.random.default_rng(SEED)
    minima = np.ones(DRAWS)
    prepared = []
    for pool, cells in by_pool.items():
        rank = np.full(len(scan.MON),-1,dtype=np.int32)
        rank[list(pool)] = np.arange(len(pool))
        prepared.append((rank,len(pool),list(cells.values())))
    for start in range(0,DRAWS,400):
        b = min(400,DRAWS-start)
        perm = np.argsort(rng.random((b,len(scan.MON))),axis=1)
        block = minima[start:start+b]
        for rank,m,cells in prepared:
            eligible = rank[perm]
            order = eligible[eligible>=0].reshape(b,m)
            for loc, y, tail in cells:
                hits = y[order[:,loc]].sum(axis=1)
                np.minimum(block,tail[hits],out=block)
    k = int((minima<=threshold+1e-12).sum())
    return dict(draws=DRAWS,seed=SEED,raw_reference=threshold,extreme=k,search_p=(k+1)/(DRAWS+1))


def main():
    census,events,panels = prepare()
    records = collect(census,events,panels)
    cells,pools,target = design(census,records)
    out = replay(pools,target)
    out.update(rows=len(cells),testable=int(((cells.d13_n>0)&(cells.d13_n<cells.d13_base_n)).sum()),
               variable=int(cells.variable.sum()),unique_vectors=sum(map(len,pools.values())),pools=len(pools))
    assert out['testable']==2245
    print(out)
    cells.to_csv(OIL/'search_replay.csv',index=False,float_format='%.12g')
    (OIL/'search_replay.json').write_text(json.dumps(out,indent=2)+'\n')
    rows = []
    for f in sorted(common.CACHE.glob('*.json')):
        receipt = json.loads(f.read_text())
        if 'sha256' in receipt:
            rows.append(dict(file=f.stem,**receipt))
    pd.DataFrame(rows).to_csv(OIL/'search_sources.csv',index=False)


if __name__=='__main__':
    main()
