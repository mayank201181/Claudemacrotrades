"""Independent finite-pool check of the primary holdout's matched placebo.

The shared 1,000 draws determine the grade. Counting the same possible draws
exactly checks Monte Carlo noise without altering that decision.
"""
from itertools import combinations
from math import comb, prod

import numpy as np
import pandas as pd

from common import price
from i03.market_gold import round_trip


def matched_counts(annual, result):
    gold = price('Gold')
    held = result.events.query("sample == 'holdout'")
    support = result.cells.query("sample == 'holdout' and null == 'matched'")
    summary = result.summary.query("sample == 'holdout'").iloc[0]
    assert not support.replacement.any()
    n, observed = len(held), held.net.mean()
    # Build the eligible non-event returns again straight from price dates.
    entry_dates = set(annual.date)
    years = range(held.date.min().year, annual.date.max().year + 1)
    toll = 2 * round_trip()
    groups, alternatives, overlap = [], set(), set()
    expected = 0.
    for bucket in support.itertuples():
        width = int(bucket.stratum.removesuffix('d'))
        other = []
        for i, dt in enumerate(gold.index[:-width]):
            if dt in entry_dates or dt.year not in years:
                continue
            if dt.month != bucket.month or dt.weekday() != bucket.weekday:
                continue
            other.append(100 * (gold.iat[i + width] - gold.iat[i] - toll) / gold.iat[i])
            alternatives.add(dt)
            if ((held.entry <= gold.index[i + width]) & (held.exit >= dt)).any():
                overlap.add(dt)
        assert len(other) == bucket.non_events
        k = bucket.events
        expected += k * np.mean(other)
        groups.append(np.array([sum(values) for values in combinations(other, k)]))
        assert len(groups[-1]) == comb(len(other), k)
    assert n == support.events.sum() and len(groups) == 4

    # The final bucket contributes pairs. Keep that set separate and count
    # every possible complement via binary searches rather than a 24m-row file.
    groups.sort(key=len)
    right = groups.pop()
    left = np.zeros(1)
    for a in groups:
        left = (left[:, None] + a).ravel()
    left.sort()
    total = len(left) * len(right)
    assert total == prod(comb(t.non_events, t.events) for t in support.itertuples())

    def below(x):
        thresholds = np.asarray(x)[..., None] * n - right
        return np.searchsorted(left, thresholds, side='left').sum(axis=-1)

    at_least = total - below(observed)
    assert below(observed - 1e-10) == below(observed + 1e-10)
    p = at_least / total
    se = np.sqrt(p * (1 - p) / summary.matched_draws)
    assert abs(p - summary.matched_p) < 6 * se
    extremes = (left[[0, -1]] + np.array([right.min(), right.max()])) / n
    edges = np.arange(np.floor(extremes.min()), np.ceil(extremes.max()) + .25, .25)
    # Keep all equal-width histogram bars except the two around the exact tail cutoff.
    edges[np.argmin(abs(edges - observed))] = observed
    histogram = pd.DataFrame(dict(lower=edges[:-1], upper=edges[1:], count=np.diff(below(edges))))
    assert histogram['count'].sum() == total
    assert histogram.loc[histogram.lower >= observed, 'count'].sum() == at_least
    record = dict(first_year=min(years), last_year=max(years), n=n,
                  dates=len(alternatives), dates_overlapping_holdout=len(overlap),
                  combinations=total, at_least=at_least, mean_pct=observed,
                  exact_null_mean_pct=expected / n, exact_p=p, mc_p=summary.matched_p,
                  mc_se=se, mc_draws=summary.matched_draws)
    return pd.DataFrame([record]), histogram
