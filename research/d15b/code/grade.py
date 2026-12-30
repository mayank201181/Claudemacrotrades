"""Benjamini–Hochberg on three search-adjusted figures. No pooling of claim and proxy."""
from pathlib import Path
import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parents[1]


def bh(p):
    p = np.asarray(p, dtype=float)
    assert p.shape == (3,) and np.all((p >= 0) & (p <= 1))
    order = np.argsort(p)
    raw = 3 * p[order] / np.arange(1, 4)
    q = np.minimum(1., np.minimum.accumulate(raw[::-1])[::-1])
    return q[np.argsort(order)]


def grade(fresh, beats, p, q):
    """Fresh takes -1/0/1. A tie or unidentified direction is inconclusive."""
    assert fresh in (-1, 0, 1) and 0 <= p <= 1 and 0 <= q <= 1
    if fresh < 0:
        return 'D'
    if fresh == 0:
        return 'C'
    fails = sum([not beats, p >= .05, q > .10])
    return 'ABC'[min(fails, 2)]


def main():
    vix = pd.read_csv(BASE/'vix/chance.csv').set_index('asset')
    payroll = pd.read_csv(BASE/'payroll_chance.csv').set_index('item')
    cols = ['hits', 'n', 'draws', 'raw_p', 'raw_exact', 'search_p']
    x = pd.concat([vix.loc[['VIX'], cols], payroll.loc[['yen','gold'], cols]])
    x['BH_q'] = bh(x.search_p)
    x['passes_10pct'] = x.BH_q.le(.10)
    x.index.name = 'primary'
    x.to_csv(BASE/'joint_chance.csv')
    print(x.to_string())


if __name__ == '__main__':
    main()
