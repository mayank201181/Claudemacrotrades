"""Attribution only. Re-use the registered screen on the original episode split."""
from hashlib import sha256
from itertools import combinations
from math import comb
from pathlib import Path
import sys

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parents[2]/'korea'
FIELDS = ['net','mae_pct','max_drawdown_pct']


def breakdown(frame, key):
    universe = frame[frame.variant.eq(key)].sort_values('date')
    filtered = frame[frame.variant.eq(key+'_slowing')].sort_values('date')
    passing = universe[universe.slowing]
    assert universe.date.is_unique
    assert universe.slowing.equals(universe.last2.lt(universe.prev2))
    cols = ['date', 'entry', 'exit'] + FIELDS
    pd.testing.assert_frame_equal(passing[cols].reset_index(drop=True), filtered[cols].reset_index(drop=True))
    assert len(universe) == 20 and len(passing) == 9
    assert universe['sample'].tolist() == ['is']*14 + ['holdout']*6
    assert universe.date.iloc[14] == '2016-01-20'
    assert filtered['sample'].tolist() == ['is']*6 + ['holdout']*3
    assert passing['sample'].tolist() == ['is']*5 + ['holdout']*4
    assert passing.date.iloc[5] == universe.date.iloc[14]
    # Preserve the number of passes separately in the earlier and later periods.
    sums = {}
    for (tag, k, n) in [('is',5,14), ('holdout',4,6)]:
        events = universe[universe['sample'] == tag]
        assert len(events) == n and events.slowing.sum() == k
        if tag == 'holdout':
            assert all(a < b for a,b in zip(events.exit.iloc[:-1],events.entry.iloc[1:]))
        choices = list(combinations(range(n),k))
        values = events[FIELDS].to_numpy()
        sums[tag] = values[np.array(choices)].sum(axis=1)
        assert sums[tag].shape == (comb(n,k), len(FIELDS))
        np.testing.assert_allclose(sums[tag].mean(axis=0)/k, values.mean(axis=0), atol=1.e-10)
    sums['main'] = (sums['is'][:,None,:] + sums['holdout'][None,:,:]).reshape(-1,len(FIELDS))
    assert len(sums['main']) == comb(14,5)*comb(6,4)
    for sample, outcomes in sums.items():
        g = universe if sample=='main' else universe[universe['sample']==sample]
        sub = g[g.slowing]
        for j, field in enumerate(FIELDS):
            a, b = g[field], sub[field]
            assert a.notna().all() and b.notna().all()
            hits = int(np.sum(outcomes[:,j] >= b.sum() - 1.e-10))
            assert 0 < hits <= len(outcomes)
            yield dict(variant=key+'_slowing', base=key, split=sample, metric=field,
                       dates='|'.join(sub.date), available=len(a), selected=len(b), base_mean=a.mean(),
                       selected_mean=b.mean(), difference_pp=b.mean()-a.mean(), base_worst=a.min(),
                       selected_worst=b.min(), allocations=len(outcomes), at_least=hits,
                       fraction=hits/len(outcomes), null_mean=outcomes[:,j].mean()/len(b))


def main():
    assert __debug__
    assert sha256((OUT/'slowing_design.md').read_bytes()).hexdigest() == '8d9e87a6e849cd217f39723784238943c2f26669561d35acea411bb06295e9fc'
    if sys.argv[1:] not in ([], ['--build']):
        raise SystemExit('Use --build or no arguments')
    d = pd.read_csv(OUT/'events.csv.gz')
    x = pd.DataFrame(row for key in ['i04_k10_h60','i04_d10_h60']
                     for row in breakdown(d[d.era.eq('main')], key))
    path = OUT/'slowing.csv'
    if sys.argv[1:]:
        x.to_csv(path, index=False, float_format='%.15g', lineterminator='\n')
    pd.testing.assert_frame_equal(pd.read_csv(path), x, atol=1e-11, rtol=1e-11)
    print('Same 14 training and six held KOSPI trades checked on both clocks, 30,030 joint allocations.')


if __name__ == '__main__':
    main()
