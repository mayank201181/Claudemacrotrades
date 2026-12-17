"""Finite-stratum randomisation and common calendar-block inference for C09."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.special import ndtr, ndtri
from scipy.stats import hypergeom

from calendars import N_BLOCKS, rng, turning

TOL = 1e-12
DRAWS = 2000


@dataclass
class Match:
    actual: np.ndarray
    expected: np.ndarray
    distribution: np.ndarray
    random_hits: np.ndarray
    variance: float
    extra: int
    free: int
    multiyear: int

    def properties(self):
        n = len(self.actual)
        h = int(self.actual.sum())
        assert len(self.expected) == n
        if n == 0:
            return dict(hits=0, hit_rate=np.nan, matched=np.nan, lift_pp=np.nan,
                        placebo_p=np.nan, mc_p=np.nan, mc_matched=np.nan,
                        controls=0, free=0, multiyear=0)
        assert abs(self.distribution.sum() - 1.) < 1e-10
        assert abs(self.distribution @ np.arange(n+1) - self.expected.sum()) < 1e-8
        return dict(hits=h, hit_rate=h/n, matched=self.expected.mean(),
                    lift_pp=100*(h/n - self.expected.mean()),
                    placebo_p=min(1., self.distribution[h:].sum()),
                    mc_p=(1 + np.count_nonzero(self.random_hits >= h)) / (1+len(self.random_hits)),
                    mc_matched=self.random_hits.mean()/n,
                    controls=self.extra, free=self.free, multiyear=self.multiyear)


def matched(dates, states, flag, actual, *seed):
    """The sorted row universe already respects all coverage and phase requirements."""
    flag, actual = np.asarray(flag, dtype=bool), np.asarray(actual, dtype=bool)
    states = np.asarray(states, dtype=str)
    assert dates.is_monotonic_increasing and dates.is_unique
    assert len(dates) == len(states) == len(flag) == len(actual) and np.all(states != '')
    months = dates.month.to_numpy()
    expected = np.zeros(len(dates), dtype=float)
    law = np.ones(1, dtype=float)
    draws = np.zeros(1000, dtype=np.int64)
    variance = 0.
    extra = free = multiyear = 0
    gen = rng('dates', *seed)
    for state, month in sorted(set(zip(states[actual], months[actual]))):
        pool = np.flatnonzero((states == state) & (months == month))
        active = pool[actual[pool]]
        size, successes, n = len(pool), int(flag[pool].sum()), len(active)
        p = successes / size
        expected[active] = p
        pmf = hypergeom.pmf(np.arange(n+1), size, successes, n)
        law = np.convolve(law, pmf)
        draws += flag[pool[turning.sample_index(gen, size, n)]].sum(axis=1)
        if size > n:
            free += n
            extra += size - n
            variance += n * p * (1-p) * (size-n) / (size-1)
        if len(set(dates[pool].year)) > 1:
            multiyear += n
    return Match(flag[actual], expected[actual], law, draws, variance, extra, free, multiyear)


def pooled(matches):
    """Average across episodes, retaining country strata and the exact marginal law."""
    out = Match(np.array([], bool), np.array([]), np.ones(1), np.zeros(1000, int), 0., 0, 0, 0)
    for m in matches:
        out = Match(np.r_[out.actual, m.actual], np.r_[out.expected, m.expected],
                    np.convolve(out.distribution, m.distribution), out.random_hits + m.random_hits,
                    out.variance + m.variance, out.extra + m.extra, out.free + m.free, out.multiyear + m.multiyear)
    return out


def weights(name):
    count = rng(name).multinomial(N_BLOCKS, np.full(N_BLOCKS, 1/N_BLOCKS), size=DRAWS)
    assert np.all(count.sum(axis=1) == N_BLOCKS)
    return count - 1


def uncertainty(m, labels, w):
    """Cluster contribution for the t-statistic and error under common resampling."""
    diff = m.actual - m.expected
    n = len(diff)
    if n < 2:
        return np.nan, np.nan, np.zeros(DRAWS), np.nan, np.nan
    contrib = np.bincount(labels, weights=diff - diff.mean(), minlength=N_BLOCKS) / n
    se = max(np.linalg.norm(contrib), np.sqrt(m.variance) / n)
    errors = w @ contrib
    lo, hi = np.quantile(diff.mean() + errors, [.05, .95])
    if se < TOL:
        return np.nan, np.nan, np.zeros(DRAWS), np.nan, np.nan
    return se, diff.mean() / se, errors / se, lo, hi


def bh(p):
    p = np.nan_to_num(np.asarray(p, dtype=float), nan=1.)
    ix = np.argsort(p, kind='stable')
    raw = p[ix] * len(ix) / np.arange(1, len(ix)+1)
    q = np.ones(len(ix))
    q[ix] = np.minimum(1., np.minimum.accumulate(raw[::-1])[::-1])
    return q


def stepdown(t, boot):
    """One-sided joint test. Remove exact ties as a group."""
    t = np.asarray(t)
    order = np.flatnonzero(np.isfinite(t))
    order = order[np.argsort(-t[order], kind='stable')]
    adjusted = np.ones(len(t))
    if len(order) == 0:
        return adjusted, 1.
    cut = -np.sqrt(2*np.log(np.log(N_BLOCKS)))
    maxima = np.full(boot.shape[1], -np.inf)
    spa = np.zeros_like(maxima)
    edges = np.r_[0, np.flatnonzero(np.diff(t[order]))+1, len(order)]
    for start, end in reversed(list(zip(edges[:-1], edges[1:]))):
        same = order[start:end]
        level = t[same[0]]
        current = boot[same].max(axis=0)
        maxima = np.maximum(maxima, current)
        spa = np.maximum(spa, current + (level if level < cut else 0.))
        adjusted[same] = (1 + (maxima >= level - TOL).sum()) / (1+len(maxima))
    adjusted[order] = np.maximum.accumulate(adjusted[order])
    spa_p = (1 + (spa >= max(0., t[order[0]]) - TOL).sum()) / (1+len(spa))
    return adjusted, spa_p


def moments(x):
    """Unannualised dimensionless score on hit indicators less their matched chances."""
    if len(x) < 2 or x.std(ddof=1) < TOL:
        return (np.nan,)*3
    z = (x - x.mean()) / x.std()
    return x.mean()/x.std(ddof=1), (z**3).mean(), (z**4).mean()


def deflate(sr, skew, kurtosis, n, trials):
    """Selection hurdle for a hit-score diagnostic. Not a financial Sharpe ratio."""
    scale = np.nanstd(sr, ddof=1)
    hurdle = scale * ((1 - np.euler_gamma) * ndtri(1-1/trials)
                      + np.euler_gamma * ndtri(1-1/(trials*np.e)))
    var = 1 - skew*sr + (kurtosis-1)*sr*sr/4
    with np.errstate(invalid='ignore', divide='ignore'):
        prob = ndtr((sr-hurdle)*np.sqrt((n-1)/np.where(var > 0, var, np.nan)))
    return hurdle, prob
