"""Calendar-date inference, not a binomial count of assets.

A permutation moves the entire panel of realised paths by the same circular
calendar displacement within each year. Signal dates, missingness at formation,
matched sets and ordinary-flow labels are held fixed. Score all frozen cells.
"""
from __future__ import annotations

from functools import cached_property
import math

import numpy as np

from .prices import YEAR, GRID, BOUNDARY

N_DRAW = 2000
SEED = 20261227
ALPHA = .10
MIN_SPLIT = 10
NA = float("nan")


def finite(x):
    x = np.asarray(x)
    return x[np.isfinite(x)]


def mean(x):
    a = finite(x)
    return float(a.mean()) if len(a) else NA


def median(x):
    a = finite(x)
    return float(np.median(a)) if len(a) else NA


def up(x):
    a = finite(x)
    return float(np.mean(a > 0)) if len(a) else NA


def bh(p):
    """Benjamini–Hochberg including fixed empty cells as p=1."""
    x = np.asarray(p, float)
    p = np.where(np.isfinite(x), x, 1.)
    ids = p.argsort(kind="stable")
    q = np.ones(len(p))
    raw = p[ids]*len(p)/np.arange(1, len(p)+1)
    q[ids] = np.minimum.accumulate(np.minimum(1., raw[::-1]))[::-1]
    return q


def dates_weight(gate):
    """The sum of weights on a release day is one, including batched PSE releases."""
    labels, ids, n = np.unique(gate, return_inverse=True, return_counts=True)
    return labels, 1./n[ids]


def cluster(gate, *xs):
    if not len(gate):
        return (gate, *xs)
    if np.all(np.diff(gate) > 0):
        return (gate, *xs)
    unique, inv = np.unique(gate, return_inverse=True)
    result = []
    for x in xs:
        keep = np.isfinite(x)
        n = np.bincount(inv[keep], minlength=len(unique))
        val = np.bincount(inv[keep], x[keep], minlength=len(unique))
        result.append(np.divide(val, n, out=np.full(len(n), np.nan), where=n > 0))
    return unique, *result


class Placebo:
    """Year-blocked common circular shifts on consecutive calendar dates, including weekends."""
    def __init__(self, draws=N_DRAW, seed=SEED):
        self.draws, self.seed = draws, seed

    @cached_property
    def table(self):
        rng = np.random.default_rng(self.seed)
        table = np.empty((len(GRID), self.draws), dtype=np.int16)
        for year in np.unique(YEAR):
            i = GRID[YEAR == year]
            offset = rng.integers(1, len(i), size=self.draws)
            table[i] = i[0] + (np.arange(len(i))[:, None] + offset) % len(i)
        return table

    def chance(self, stats, actual):
        if not np.isfinite(actual):
            return NA
        # Missing draws count against rejection. Tiny floating point ties count as exceedances.
        exceed = (~np.isfinite(stats)) | (np.abs(stats) >= abs(actual)-1e-12)
        return (1 + int(exceed.sum()))/(1 + self.draws)

    def paired(self, x, a, b, actual, *, min_n=3):
        """Matched day minus control, keeping the pair together under common shifts."""
        dates, w = dates_weight(a)
        if len(dates) < min_n:
            return NA, 0
        weight = np.zeros(self.draws)
        score = np.zeros(self.draws)
        for start in range(0, len(a), 128):
            block = slice(start, start+128)
            z = x[self.table[a[block]]]
            if b is not None:
                z -= x[self.table[b[block]]]
            keep = np.isfinite(z)
            z[~keep] = 0.
            weight += (w[block, None]*keep).sum(axis=0)
            score += (w[block, None]*z).sum(axis=0)
        null = np.divide(score, weight, out=np.full(self.draws, NA),
                         where=(weight >= .8*len(dates)) & (weight >= min_n-1e-9))
        return self.chance(null, actual), int(np.isfinite(null).sum())

    def slope(self, observed, regressor, date):
        """Rotate the currency changes on the same calendar as every forward test."""
        n = len(date)
        null = np.full(self.draws, NA)
        if n < 3 or np.ptp(regressor) == 0:
            return null
        sums = np.zeros((5, self.draws))
        for j in range(0, n, 96):
            ix = slice(j, j+96)
            y = observed[self.table[date[ix]]]
            good = np.isfinite(y)
            y[~good] = 0.
            x = good*regressor[ix, None]
            sums += [good.sum(0), x.sum(0), y.sum(0), (x*y).sum(0), (x*x).sum(0)]
        m, sx, sy, sxy, sxx = sums
        denom = m*sxx - sx**2
        return np.divide(m*sxy-sx*sy, denom, out=null, where=(m >= .8*n) & (denom > 0))


def grade(row):
    """Two-sided. A reversal with ten observations on both sides takes precedence."""
    n = row["n"]
    low, high = row["pre_excess"], row["late_excess"]
    split = min(row["pre_n"], row["late_n"]) >= MIN_SPLIT
    stable = split and low * high > 0 and high * row["excess"] > 0
    beat = (n >= MIN_SPLIT and abs(row["excess"]) > row["cost"]
            and row["excess"] * row["median_difference"] > 0
            and row["excess"] * row["mean"] > 0)
    passes = n >= MIN_SPLIT and row["q"] <= ALPHA
    score = int(stable) + int(beat) + int(passes)
    reversed_ = split and low*high < 0
    row.update(cut=int(passes), both=int(stable), beats=int(beat))
    row["grade"] = "D" if reversed_ else "A" if score == 3 else "B" if score == 2 else "C"
    if row["grade"] in ("A", "B"):
        row["read"] = ""
        return
    u = row["unit"]
    def fmt(x):
        return f"{x:+.3f}{u}" if np.isfinite(x) else "unobserved"
    if not n:
        if row["raw_n"]:
            row["read"] = (f"The unpaired mean was {fmt(row['raw_mean'])} on {row['raw_n']} dates. "
                           "No eligible matched pair survived. Only the observed path remains.")
        else:
            row["read"] = (f"{row['signals']} dates met the screen. No complete forward path survived. "
                           "There is no measured edge.")
        return
    if reversed_:
        why = f"The early difference of {fmt(low)} became {fmt(high)} after 2018"
    elif n < MIN_SPLIT:
        why = f"Only {n} matched dates survived"
    elif not passes:
        why = f"Chance remains plausible at q={row['q']:.4f}"
    elif not split:
        why = f"The two periods supplied {row['pre_n']} and {row['late_n']} matched dates"
    else:
        why = f"The paired median was {fmt(row['median_difference'])} against a {row['cost']:.3f}{u} cost"
    if beat:
        evidence = "The median agrees and the mean gap exceeds cost"
    elif stable:
        evidence = "Both periods still point the same way"
    elif row["median_difference"]*row["excess"] > 0:
        evidence = f"The median gap still agrees at {fmt(row['median_difference'])}"
    else:
        evidence = f"The median gap of {fmt(row['median_difference'])} gives no support"
    row["read"] = f"The mean gap was {fmt(row['excess'])}. {why}. {evidence}."


def stress(years, excess):
    """Leave out the two calendar years contributing most to the full signed effect."""
    total = mean(excess)
    if not len(years):
        return dict(drop_years="", drop2_n=0, drop2=NA, no_crises_n=0, no_crises=NA)
    direction = 1 if total >= 0 else -1
    by_year = [(float(excess[years == y].sum())*direction, int(y)) for y in np.unique(years)]
    omit = [y for v, y in sorted(by_year, reverse=True)[:2]]
    keep = ~np.isin(years, omit)
    safe = ~np.isin(years, (2008, 2020))
    return dict(drop_years="|".join(str(y) for y in sorted(omit)), drop2_n=int(keep.sum()),
                drop2=mean(excess[keep]), no_crises_n=int(safe.sum()), no_crises=mean(excess[safe]))


def slope_hac(x, y, lag):
    """OLS with an intercept and Bartlett HAC on consecutive matched observations."""
    if len(x) < 3 or np.ptp(x) == 0:
        return NA, NA
    delta = x-x.mean()
    ss = delta@delta
    beta = float((delta@y)/ss)
    u = (y-y.mean()-beta*delta)*delta
    cov = float(u@u)
    for j in range(1, min(lag+1, len(u))):
        cov += 2*(1-j/(lag+1))*float(u[:-j]@u[j:])
    return beta, math.sqrt(max(cov, 0.))/ss
