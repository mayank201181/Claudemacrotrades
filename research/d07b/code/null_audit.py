"""Audit the same two held-out nulls independently of their random seeds.

The frozen 1,000 draws continue to determine grades. For small products count
the full tail. For large products bound it by rounding each net return down
and up by at most 0.001 percentage point, then convolving without replacement.
"""
from __future__ import annotations

from itertools import combinations, product
from math import comb, prod
import os
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.signal import fftconvolve

from family import PRIMARY, read
from inference import ROOT, export

STEP = .001  # percentage points
TOL = 1e-10


def cell_size(x, k):
    # Sampling with replacement for short cells. All ordered draws have equal weight.
    return len(x) ** k if k > len(x) else comb(len(x), k)


def exact_tail(groups, threshold):
    """Count subset sums using two balanced halves and binary search."""
    halves = [np.zeros(1), np.zeros(1)]
    for x, k in sorted(groups, key=lambda pair: -cell_size(*pair)):
        options = product(x, repeat=k) if k > len(x) else combinations(x, k)
        sums = np.fromiter(map(sum, options), dtype=float, count=cell_size(x, k))
        i = int(len(halves[1]) < len(halves[0]))
        halves[i] = np.add.outer(halves[i], sums).ravel()
    a, b = halves
    a.sort()
    ge = np.searchsorted(a, threshold - TOL - b)
    return int((len(a) - ge).sum())


def mass(p):
    """Only round-off may produce negative probability."""
    assert np.isfinite(p).all() and abs(p.sum() - 1) < 1e-9 and p[p < 0].sum() > -1e-9
    p = np.maximum(p, 0.)
    return p / p.sum()


def distribution(bins, k):
    """PMF for a sum of k uniform distinct dates with integer-valued payoffs.

    Coefficients of the elementary symmetric functions of z**bin are counts
    of subsets with a given payoff. Newton's identities express them via
    histograms of j * bin. Divide by C(n,k) at each stage for numerical stability.
    """
    n = len(bins)
    lo = bins.min()
    offsets = bins - lo
    freq = np.bincount(offsets)
    if k > n:
        pmf = np.ones(1)
        for _ in range(k):
            pmf = mass(fftconvolve(pmf, freq/n))
        return k*lo, pmf
    laws = [np.ones(1)]
    for r in range(1, k+1):
        pmf = np.zeros(r * offsets.max() + 1)
        for j in range(1, r+1):
            coeff = (-1)**(j-1) * comb(n, r-j) / (r * comb(n, r))
            powers = freq if j == 1 else np.bincount(j * offsets)
            pmf += coeff * fftconvolve(laws[r-j], powers)
        laws.append(mass(pmf))
    return k * lo, laws[-1]


def grid_tail(groups, threshold):
    n = sum(k for _, k in groups)
    offset, pmf = 0, np.ones(1)
    for x, k in groups:
        low, component = distribution(np.floor(x / STEP).astype(int), k)
        pmf = mass(fftconvolve(pmf, component))
        offset += low
    lower = int(np.ceil((threshold + TOL) / STEP)) - offset
    upper = int(np.ceil((threshold - TOL) / STEP)) - offset - n
    return float(pmf[max(0, lower):].sum()), float(pmf[max(0, upper):].sum())


def audit(item, key, folder):
    panel = pd.read_csv(folder / (key+'.csv'), parse_dates=['date'], dtype={'stratum': str})
    assert not panel.duplicated(['stratum', 'date']).any()
    panel['month'] = panel.date.dt.month
    panel['weekday'] = panel.date.dt.weekday
    held = panel[panel.event]
    summary = read(item, 'summary')
    s, = summary.query("variant == @key and sample == 'holdout'").itertuples()
    assert s.n == len(held) and abs(held.net.mean() - s.mean) < TOL
    assert panel.date.min() >= pd.Timestamp(s.control_boundary)
    cells = pd.read_csv(ROOT / item / 'cells.csv', dtype={'stratum': str})
    for kind in ('matched', 'shuffle'):
        sub = cells.query("variant == @key and sample == 'holdout' and null == @kind")
        groups = []
        for cell in sub.itertuples():
            x = panel[panel.stratum.eq(cell.stratum)]
            if kind == 'matched':
                x = x[(x.month == cell.month) & (x.weekday == cell.weekday)]
            assert x.event.sum() == cell.events and (~x.event).sum() == cell.non_events
            if kind == 'matched':
                x = x[~x.event]
            assert len(x) == cell.pool > 0 and cell.replacement == (cell.pool < cell.events)
            groups.append((x.net.to_numpy(), cell.events))
        assert sum(k for _, k in groups) == s.n
        possible = prod(cell_size(*g) for g in groups)
        null_mean = sum(x.mean()*k for x, k in groups)/s.n
        threshold = held.net.sum()
        exact = possible <= 50_000_000
        if exact:
            count = exact_tail(groups, threshold)
            low = high = count/possible
        else:
            count = None
            low, high = grid_tail(groups, threshold)
        mc = getattr(s, kind + '_p')
        assert getattr(s, kind + '_draws') == 1000
        yield dict(item=item, variant=key, null=kind, n=s.n, net_mean_pct=s.mean,
                   null_mean_pct=null_mean, possible=str(possible), exact=exact,
                   at_least=str(count) if exact else '', p_lower=low, p_upper=high,
                   mc_p=mc, mc_pass=mc <= .05, finite_pool_pass=high <= .05,
                   resolved=high <= .05 or low > .05)


if __name__ == '__main__':
    folder = Path(os.environ['D07_WORK']).resolve() / 'pools'
    all_rows = [rec for item, key in PRIMARY.items() for rec in audit(item, key, folder)]
    result = pd.DataFrame(all_rows)
    gold, = read('i03', 'matched_exact').itertuples()
    assert abs(result.iloc[4].p_lower - gold.exact_p) < TOL
    export(result, ROOT / 'null_audit.csv')
    print(result[['variant', 'null', 'null_mean_pct', 'p_lower', 'p_upper', 'mc_p']].to_string(index=False))
