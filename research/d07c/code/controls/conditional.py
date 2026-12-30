"""Exact stress tests for the fixed D07b holdout dates, conditional on other finals."""
from __future__ import annotations

from itertools import combinations
from math import comb
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parents[2] / "controls"


def labels(x):
    y = x.copy()
    y["month"] = y.date.dt.month
    y["ca_sign"] = np.sign(y.ca_surprise_bn)
    y["ca_size"] = np.select([y.ca_surprise_bn.ge(5), y.ca_surprise_bn.gt(0),
                              y.ca_surprise_bn.le(0)], [2, 1, 0], default=np.nan)
    y["ff_sign"] = np.sign(y.ff_surprise_bn)
    y["ff_size"] = np.select([y.ff_surprise_bn.ge(5), y.ff_surprise_bn.gt(0),
                              y.ff_surprise_bn.le(0)], [2, 1, 0], default=np.nan)
    return y


def enumerate_labels(pool, columns, which, feed):
    cols = ["clock", "summer", "quarter_end", *columns]
    tgt = pool[pool.revision_pp.gt(0)]
    assert len(tgt) == 7 and tgt[cols].notna().all().all()
    observed = tgt.net.mean()
    sums = np.zeros(1)
    support = used = fixed = 0
    cells = []
    for key, group in tgt.groupby(cols, sort=True):
        match = pool[pool[cols].eq(pd.Series(dict(zip(cols, key, strict=True)))).all(axis=1)]
        k, n = len(group), len(match)
        assert set(group.date).issubset(set(match.date))
        each = np.fromiter((sum(v) for v in combinations(match.net, k)), float, count=comb(n, k))
        sums = (sums[:, None] + each[None, :]).ravel()
        support += n
        used += k
        fixed += k if n == k else 0
        cells.append(dict(feed=feed, condition=which, **dict(zip(cols, key, strict=True)), selected=k,
                          available=n, combinations=comb(n, k), dates=" ".join(match.date.dt.strftime("%F"))))
    assert used == len(tgt)
    mu = sums / used
    ties = np.isclose(mu, observed, atol=1e-11, rtol=1e-12)
    assert ties.any()
    tail = ((mu > observed) | ties).sum()
    return dict(feed=feed, condition=which, n=used, support=support, fixed_events=fixed,
                observed=observed, null_mean=mu.mean(), excess=observed-mu.mean(),
                assignments=len(mu), ties=ties.sum(), ge=tail, exact_p=tail/len(mu)), cells


def run():
    prices = pd.read_csv(OUT / "finals.csv.gz", parse_dates=["date"])
    rows, margins = [], []
    for feed, final in prices.groupby("feed"):
        pool = labels(final[final.date.ge("2021-01-01") & final.net.notna()])
        assert len(pool) == 23
        for series in [[], ["ca_sign"], ["ca_size"], ["ff_sign"], ["ff_size"]]:
            for month in [[], ["month"]]:
                cols = month + series
                row, cells = enumerate_labels(pool, cols, "clock_BST_QE" + "".join("_" + k for k in cols), feed)
                rows.append(row)
                margins.extend(cells)
    pd.DataFrame(rows).to_csv(OUT / "conditional.csv", index=False, float_format="%.12g")
    pd.DataFrame(margins).to_csv(OUT / "support.csv", index=False, float_format="%.12g")


if __name__ == "__main__":
    run()
