"""Exact conditional search on the existing 2017–25 calendar. See gold/search_design.md."""
from hashlib import sha256
from itertools import combinations, permutations
from math import comb, factorial, lcm
from pathlib import Path
import sys

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parents[2]/'gold'
N = 9
MIN_K = 3
YEAR = np.arange(2017, 2026)
# Express every attainable tail as an integer over the same denominator. No rank-rounding ties.
SCALE = lcm(*(comb(n, k) for n in range(MIN_K+1, N+1) for k in range(MIN_K, n)))
POW = 2**np.arange(N, dtype=np.int16)
ALL = np.arange(2**N, dtype=np.int16)
BIT = (ALL[:,None] & POW) != 0
K = BIT.sum(axis=1)
NAMES = ('fixed', 'yield_only', 'yield_and_timing', 'full_grid')
TOL = 1e-10


def mask(which):
    return int(np.asarray(which) @ POW)


def fractions(passed, y):
    """For every assignment of one yield mask, score relative to this price screen."""
    score = np.full(2**N, SCALE, dtype=np.int32)
    sums = BIT @ y
    n = int(K[passed])
    for k in range(MIN_K, n):
        candidates = np.flatnonzero(((ALL & passed) == ALL) & (K == k))
        values = sums[candidates]
        m = comb(n, k)
        assert len(candidates) == m and SCALE % m == 0
        rank = m - np.searchsorted(np.sort(values), values - TOL)
        score[candidates] = rank * (SCALE//m)
    return score[ALL & passed]


def brute(y, support, selected):
    """Direct enumeration, independently of bit masks or lookup tables."""
    pool = y[support]
    k = int(selected.sum())
    if k < MIN_K or k == len(pool):
        return 1.
    cutoff = sum(y[selected])
    return sum(sum(p) >= cutoff - TOL for p in combinations(pool, k)) / comb(len(pool), k)


def data():
    x = pd.read_csv(OUT/'variants.csv.gz')
    x = x.loc[x.family.eq('grid')].copy()
    v = pd.read_csv(OUT/'windows.csv.gz')
    v = v.loc[v.year.ge(YEAR[0])]
    assert x.variant.is_unique and len(x) == 6125 and len(v) == 35*N
    info = []
    # The same yield mask receives the same new years on every timing and price screen.
    best = np.full((len(NAMES), 2**N, 2**N), SCALE, dtype=np.int32)
    counts = np.zeros(len(NAMES), dtype=int)
    for (shift, horizon), rows in x.groupby(['shift','horizon'], sort=False):
        p = v[(v['shift'] == shift) & (v.horizon == horizon)].sort_values('year')
        assert np.array_equal(p.year, YEAR) and not p[['net','w5','z21']].isna().any().any()
        y = p.net.to_numpy()
        screens = dict(none=np.ones(N, dtype=bool), z_high=p.z21.to_numpy() > 1,
                       z_other=p.z21.to_numpy() <= 1, w_up=p.w5.to_numpy() > 0,
                       w_other=p.w5.to_numpy() <= 0)
        rates = {int(k): p[f'bp{int(k)}'].to_numpy() for k in rows.lag.unique()}
        assert all(np.isfinite(a).all() for a in rates.values())
        scores = {key: fractions(mask(v), y) for key, v in screens.items()}
        for r in rows.itertuples():
            pure = r.screen == 'none'
            menus = (r.primary, pure and shift == 0 and horizon == 'jan_end', pure, True)
            raw = rates[int(r.lag)] > r.cutoff
            original = mask(raw)
            support = screens[r.screen]
            chosen = raw & support
            assert r.n_since17 == chosen.sum()
            assert '|'.join(map(str, YEAR[chosen])) == '|'.join(
                z for z in str(r.years).split('|') if z >= '2017' and z.isdigit())
            if chosen.any():
                assert abs(y[chosen].mean() - r.mean_since17) < 1e-9
            table = scores[r.screen]
            actual = table[original]/SCALE
            assert abs(brute(y, support, chosen) - actual) < 1e-12
            info.append(dict(variant=r.variant, price_years=int(support.sum()),
                             yield_years=int(raw.sum()), selected=int(chosen.sum()),
                             informative=MIN_K <= chosen.sum() < support.sum(),
                             local_tail=actual, score_numerator=table[original], denominator=SCALE))
            for i, use in enumerate(menus):
                if use:
                    counts[i] += 1
                    np.minimum(best[i,original], table, out=best[i,original])
    assert counts.tolist() == [1, 35, 1225, 6125]
    return pd.DataFrame(info), best, counts


def solve(best):
    # Permutation vector maps original year i to its destination year j.
    a = np.asarray(list(permutations(range(N))), dtype=np.int16)
    assert len(a) == factorial(N) and (a[0] == np.arange(N)).all()
    rotations = np.all((a-np.arange(N)) % N == a[:,0,None], axis=1)
    assert rotations.sum() == N
    destinations = POW[a]
    result = np.full((len(NAMES), len(a)), SCALE, dtype=np.int32)
    for j in np.flatnonzero((best < SCALE).any(axis=(0,2))):
        shifted = destinations @ BIT[j].astype(np.int16)
        assert shifted[0] == j and (K[shifted] == K[j]).all()
        for i in range(len(NAMES)):
            if best[i,j].min() < SCALE:
                np.minimum(result[i], best[i,j][shifted], out=result[i])
    assert (np.diff(result, axis=0) <= 0).all()
    primary = result[0,0]
    assert primary*126 == 5*SCALE
    # Each five-of-nine subset has the same 5! 4! preimages under full permutation.
    assert np.sum(result[0] <= primary) == 5*factorial(5)*factorial(4)
    assert np.sum(result[0,rotations] <= primary) == 1
    return result, rotations


def summaries(info, best, counts):
    out, hist = [], []
    result, rotations = solve(best)
    for i, tag in enumerate(NAMES):
        r = result[i]
        for mode, distribution in [('all',r), ('rotate',r[rotations])]:
            def count(cut):
                return int((distribution <= cut).sum())
            hits = count(result[0,0])
            peak = count(r[0])
            out.append(dict(menu=tag, trials=counts[i], method=mode, assignments=len(distribution),
                            fixed_tail=result[0,0]/SCALE, min_observed=r[0]/SCALE,
                            as_good_as_fixed=hits, fixed_adjusted=hits/len(distribution),
                            as_good_as_best=peak, best_adjusted=peak/len(distribution)))
            for value, total in zip(*np.unique(distribution, return_counts=True)):
                hist.append(dict(menu=tag, method=mode, numerator=value, denominator=SCALE,
                                 tail=value/SCALE, assignments=total))
    assert info.local_tail.min() == out[-1]['min_observed']
    return pd.DataFrame(out), pd.DataFrame(hist)


def calls():
    a = pd.read_csv(OUT/'options.csv')
    out = []
    for name, z in a.loc[a.year >= YEAR[0]].groupby('asset'):
        z = z.sort_values('year')
        assert np.array_equal(z.year, YEAR) and z.up.sum() == 5
        y = z.pnl_pct.to_numpy()
        use = z.up.to_numpy()
        cap = np.isclose(z.intrinsic_pct, 4.)
        exposure = list(combinations(range(N), 5))
        assert len(exposure) == 126
        payoff = np.array([y[list(s)].sum() for s in exposure])
        ge = (payoff >= y[use].sum() - TOL).sum()
        assert abs(ge/126 - brute(y, np.ones(N, dtype=bool), use)) < 1e-12
        out.append(dict(variant='gold_'+name+'_call_up', years=N, n=use.sum(), capped=cap.sum(),
                        selected_capped=cap[use].sum(), filtered_net=y[use].mean(), all_net=y.mean(),
                        choices=len(exposure), as_good=ge, fixed_tail=ge/len(exposure)))
    assert len(out) == 2
    return pd.DataFrame(out)


def main():
    assert __debug__
    assert sha256((OUT/'search_design.md').read_bytes()).hexdigest() == 'dc214e763fd753752306f90ea249d281297423b59fff34e15a6c09a64dce0d56'
    if sys.argv[1:] not in ([], ['--build']):
        raise SystemExit('Use --build or no arguments')
    info, best, n = data()
    summary, hist = summaries(info, best, n)
    for f, table in [('yield_trials.csv.gz',info), ('yield_search.csv',summary),
                     ('yield_counts.csv',hist), ('yield_spreads.csv',calls())]:
        path = OUT/f
        if sys.argv[1:]:
            table.to_csv(path, index=False, float_format='%.15g', lineterminator='\n',
                         compression=dict(method='gzip', mtime=0) if f.endswith('.gz') else None)
        pd.testing.assert_frame_equal(pd.read_csv(path), table, check_dtype=False, atol=1e-11, rtol=1e-11)
    print(f'Gold conditional diagnostic verified {len(info):,} rules over {factorial(N):,} assignments.')


if __name__ == '__main__':
    main()
