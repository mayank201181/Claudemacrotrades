"""Frozen 8,800-rule grid for Korea. By design no new rule can replace D07b's primary."""
from __future__ import annotations

from itertools import product
from math import ceil
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import stdtr

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "korea"
AGES = tuple(range(5, 16))
DELAYS = (0, 1, 2, 5)
HORIZONS = (5, 10, 20, 40, 50, 60, 70, 80, 100, 120)
PAIRS = (*product((40, 50, 60), (150, 200, 250)), (0, 0))
PRIMARY = "i04_k10_h60"
COST = .02  # percentage points per round trip for a fixed notional, as in D07b


def write(frame, name):
    df = pd.DataFrame(frame)
    zipped = {"method": "gzip", "mtime": 0} if name.endswith(".gz") else None
    df.to_csv(OUT / name, index=False, float_format="%.15g", date_format="%Y-%m-%d",
              lineterminator="\n", compression=zipped)


def states(price: pd.Series, flow: pd.Series) -> pd.DataFrame:
    """Use observed price sessions. Missing flows break runs. All averages end at t−1."""
    assert price.index.is_unique and price.index.is_monotonic_increasing
    assert price.gt(0).all() and flow.index.is_unique
    assert not len(flow.index.difference(price.index))
    f = flow.reindex(price.index)
    s = pd.DataFrame({"date": price.index, "price": price, "flow": f,
                      "prior": price.shift(1), "pre": price.index.to_series().shift(1),
                      "w": (price.shift(1) / price.shift(6) - 1) * 100})
    sell = f.lt(0)
    s["age"] = sell.groupby((~sell).cumsum()).cumsum().astype(int)
    # Two disjoint sums. This test is only used where all four observations were sales.
    s["last2"] = -f.rolling(2).sum()
    s["prev2"] = s.last2.shift(2)
    s["slowing"] = s.age.ge(4) & s.last2.lt(s.prev2)
    for window in (40, 50, 60, 150, 200, 250):
        ma = price.rolling(window).mean().shift(1)
        s[f"avg{window}"] = ma
        s[f"ma{window}"] = s.prior.gt(ma).astype(float).where(ma.notna())
    s["weak"] = s.ma50.eq(0) & s.ma200.eq(0)
    return s


def key(age, delay, horizon, fast=50, slow=200, slowing=False):
    clock = {0: "k", 1: "d", 2: "l2_", 5: "l5_"}[delay]
    name = f"i04_{clock}{age}_h{horizon}"
    if (fast, slow) != (50, 200):
        name += f"_ma{fast}_{slow}"
    return name + ("_slowing" if slowing else "")


def lag(horizon):
    return max(35, ceil(horizon * 5 / 3))


def anchors(s):
    """Only the Korean main panel feeds the grid. The wide ledger keeps every checkpoint."""
    mask = s.date.ge("2005-01-03") & s.age.isin(AGES)
    cols = ["date", "age", "slowing", "last2", "prev2", "prior", "pre", "w",
            "avg40", "avg50", "avg60", "avg150", "avg200", "avg250"]
    frames = []
    for delay in DELAYS:
        z = s.loc[mask, cols].copy()
        z["delay"] = delay
        z["start"] = s.index[s.index.get_indexer(z.index) - z.age.to_numpy() + 1]
        z["entry"] = s.date.shift(-delay)
        z["level"] = s.price.shift(-delay)
        for h in HORIZONS:
            z[f"exit{h}"] = s.date.shift(-delay - h)
            z[f"end{h}"] = s.price.shift(-delay - h)
        frames.append(z)
    return pd.concat(frames, ignore_index=True)


def metrics(days, start, end, values, bandwidth):
    """D07b holdout, calendar-day Bartlett HAC and disjoint count on sorted arrays."""
    n_all = len(values)
    cut = n_all * 7 // 10
    h = values[cut:]
    n = len(h)
    t = p = se = np.nan
    m = float(h.mean()) if n else np.nan
    starts, exits = start[cut:], end[cut:]
    bw = max(bandwidth, int((exits - starts).max())) if n else bandwidth
    if n > 1 and h.max() > h.min():
        w = np.maximum(0., 1 - np.abs(starts[:, None] - starts) / (1 + bw))
        v = h - m
        se = np.sqrt(max(0., v @ w @ v) / (n * (n - 1)))
        if se > 0:
            t = m / se
            p = stdtr(n - 1, -t)
    last, disjoint = -np.inf, 0
    for i in np.argsort(exits, kind="stable"):
        if starts[i] > last:
            disjoint += 1
            last = exits[i]
    return dict(n_all=n_all, hits_all=int((values > 0).sum()),
                mean_all=values.mean() if n_all else np.nan,
                median_all=np.median(values) if n_all else np.nan,
                n_train=cut, mean_train=values[:cut].mean() if cut else np.nan,
                hits_train=int((values[:cut] > 0).sum()),
                n=n, hits=int((h > 0).sum()), disjoint=disjoint,
                first=days[cut] if n else "", last=days[-1] if n else "",
                mean=m, median=np.median(h) if n else np.nan,
                lag_days=bw, se=se, t=t, p=p,
                p_for_bh=p if n >= 3 and np.isfinite(p) else 1.)


def as_days(series):
    return series.to_numpy(dtype="datetime64[D]").astype(int)


def sweep(a):
    """All combinations, including rules without enough history to test."""
    rows = []
    for (age, delay), g in a.groupby(["age", "delay"], sort=True):
        start = as_days(g.entry)
        dates = g.date.astype(str).to_numpy()
        level = g.level.to_numpy()
        masks = {}
        for fast, slow in PAIRS:
            if fast:
                gate = (g.prior.le(g[f"avg{fast}"]) & g.prior.le(g[f"avg{slow}"])).to_numpy()
            else:
                gate = np.ones(len(g), dtype=bool)
            masks[(fast, slow, False)] = gate
            masks[(fast, slow, True)] = gate & g.slowing.to_numpy()
        for horizon in HORIZONS:
            end = as_days(g[f"exit{horizon}"])
            net = 100 * (g[f"end{horizon}"].to_numpy() / level - 1) - COST
            complete = np.isfinite(net)
            for (fast, slow, slowing), mask in masks.items():
                variant = key(age, delay, horizon, fast, slow, slowing)
                local = (age in (9, 10, 11) and delay in (0, 1) and horizon in (50, 60, 70)
                         and fast != 0 and not slowing and variant != PRIMARY)
                take = complete & mask
                rows.append(dict(variant=variant, market="KOSPI", instrument="cash", direction=1,
                                 unit="%", age=age, delay=delay, horizon=horizon, fast=fast, slow=slow,
                                 slowing=slowing, primary=variant == PRIMARY, neighbor=local,
                                 excluded=int((mask & ~complete).sum()),
                                 **metrics(dates[take], start[take], end[take], net[take], lag(horizon))))
    result = pd.DataFrame(rows)
    assert len(result) == 8800 and result.neighbor.sum() == 161
    return result


def external_variant(frame, variant, market, instrument, delay, horizon, slowing, excluded):
    """Identical split and p-value rule for transfers and option structures."""
    q = frame.rename_axis(None).sort_values("date")
    return dict(variant=variant, market=market, instrument=instrument, direction=1,
                unit="%", age=10, delay=delay, horizon=horizon, fast=50, slow=200,
                slowing=slowing, primary=False, neighbor=False, excluded=int(excluded),
                **metrics(q.date.astype(str).to_numpy(), as_days(q.entry), as_days(q.exit),
                          q.net.to_numpy(float), lag(60) if horizon == 60 else 35))


def neighborhood(a, grid):
    """Count shared histories, not just parameter combinations. Never re-split after deletion."""
    eligible = grid[grid.primary | grid.neighbor]
    for r in eligible.itertuples():
        q = a[a.age.eq(r.age) & a.delay.eq(r.delay) & a[f"exit{r.horizon}"].notna()]
        q = q[q.prior.le(q[f"avg{r.fast}"]) & q.prior.le(q[f"avg{r.slow}"])].tail(r.n)
        pay = 100 * (q[f"end{r.horizon}"] / q.level - 1) - COST
        assert len(q) == r.n and abs(pay.mean() - r.mean) < 1e-9
        yield dict(variant=r.variant, primary=r.primary, held=r.n, net_mean=pay.mean(),
                   mean_drop_best=pay.drop(pay.idxmax()).mean(),
                   origins=" ".join(q.start.dt.strftime("%Y-%m-%d")),
                   entry_marks=" ".join(q.entry.dt.strftime("%Y-%m-%d")),
                   exit_marks=" ".join(q[f"exit{r.horizon}"].dt.strftime("%Y-%m-%d")))
