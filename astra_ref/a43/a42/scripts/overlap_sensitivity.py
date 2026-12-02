"""Recalculate reported alert percentiles after removing overlapping neighbors.

Use --raw for the normalized directory including crosses, and --results for
the published monitor directory. Return-window intervals that touch only at
one endpoint have no shared return increments and are allowed as neighbors.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path
import json

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

if __package__:
    from . import engine
else:
    import engine


FIELDS = ("group", "a", "b", "months", "end", "n", "rarity_pct",
          "nonoverlap_rarity_pct", "nonoverlap_outer_5pct")


def valid_cloud(left, right, months):
    shared, li, ri = np.intersect1d(left.dates, right.dates, assume_unique=True,
                                    return_indices=True)
    ends = pd.DatetimeIndex(shared.astype("datetime64[D]"))
    target = (ends - pd.DateOffset(months=months)).to_numpy("datetime64[D]").astype(int)
    idx = np.maximum(shared.searchsorted(target, side="right") - 1, 0)
    starts = shared[idx]
    aligned = ((starts <= target) & (target - starts <= engine.MAX_DATE_LAG)
               & (starts >= engine.STUDY_START))
    _, za, left_valid = engine.get_window(left, li[idx], li, months)
    _, zb, right_valid = engine.get_window(right, ri[idx], ri, months)
    valid = aligned & left_valid & right_valid
    return starts[valid], shared[valid], np.column_stack((za[valid], zb[valid]))


def nonoverlap_score(starts, ends, cloud, months):
    """Compare current distance with historic distances using the same exclusion."""
    history = cloud[:-1]
    if len(history) < engine.MIN_HIST:
        return None
    tree = cKDTree(history)
    # On a daily calendar, all overlapping neighbors must end within at most
    # one tenor plus the anchor-date tolerance on either side of the test end.
    day_bound = 31 * months + engine.MAX_DATE_LAG
    k = min(len(history), 2 * day_bound + 1 + engine.NEIGHBORS)
    scores = np.empty(len(cloud))
    for first in range(0, len(cloud), 512):
        block = slice(first, first + 512)
        distance, neighbor = tree.query(cloud[block], k=k)
        disjoint = ((ends[neighbor] <= starts[block, None]) |
                    (starts[neighbor] >= ends[block, None]))
        if np.any(disjoint.sum(axis=1) < engine.NEIGHBORS):
            return None
        kth_col = np.argmax(np.cumsum(disjoint, axis=1) == engine.NEIGHBORS, axis=1)
        scores[block] = distance[np.arange(len(kth_col)), kth_col]
    historical, current = scores[:-1], scores[-1]
    pct = (np.count_nonzero(historical < current) + np.count_nonzero(historical == current) / 2)
    return engine.rounded(100 * pct / len(historical))


def run(raw, results, out):
    with (results/"comove.json").open(encoding="utf-8") as f:
        dashboard = json.load(f)
    cutoff = dashboard["as_of"]
    with (results/"sources.csv").open(encoding="utf-8", newline="") as f:
        sources = {row["symbol"]: row for row in csv.DictReader(f)}
    with (results/"unusual_now.csv").open(encoding="utf-8", newline="") as f:
        alerts = list(csv.DictReader(f))
    requests = [("unusual_now", r["a"], r["b"], int(r["months"]), float(r["rarity_pct"])) for r in alerts]
    if "AUDUSD" in sources and "USDCNH" in sources:
        requests.append(("desk_example", "AUDUSD", "USDCNH", 1, None))
    assets = {sym: engine.load_series(raw, sources[sym], cutoff)
              for sym in sorted({s for _, a, b, _, _ in requests for s in (a,b)})}
    rows = []
    for group, a, b, months, published in requests:
        starts, ends, cloud = valid_cloud(assets[a], assets[b], months)
        if len(cloud) < engine.MIN_HIST + 1:
            raise ValueError(f"Insufficient qualifying history for {a}/{b} at {months}M.")
        baseline = engine.dense_rarity(cloud[:, 0], cloud[:, 1])
        if published is not None and baseline != published:
            raise ValueError(f"{a}/{b} at {months}M did not reproduce the published percentile. "
                             "Use matching normalized observations and results.")
        alternative = nonoverlap_score(starts, ends, cloud, months)
        rows.append(dict(group=group, a=a, b=b, months=months, end=engine.iso(ends[-1]),
                         n=len(ends)-1, rarity_pct=baseline, nonoverlap_rarity_pct=alternative,
                         nonoverlap_outer_5pct=None if alternative is None else alternative >= 95))
    engine.write_csv(out, FIELDS, rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    run(args.raw, args.results, args.out)
