"""Adjudicate long/short Treasury Bollinger percentile ties using exact rational numbers.

From an assembled tree, PYTHONPATH=. python band_ties.py REPLAY. The comparison file is taken
from the replay. Both candidate and baseline rankings are reconstructed.
Recover the variance by summing pair differences, compare signed squared
standardized displacements, order with rational comparisons. No public levels.
"""
from __future__ import annotations

from bisect import bisect_left, bisect_right, insort
from collections import Counter
import csv
from fractions import Fraction
import json
from pathlib import Path
import sys

import numpy as np

from technicals import comparisons, indicators
from technicals.publish import load_frames

UST = {"US2Y", "US5Y", "US10Y", "US30Y", "US2Y10Y", "US2Y30Y", "US5Y30Y"}


def exact(series):
    # (20 x_last - sum(x))^2 / sum_{i<j}(x_i - x_j)^2, signed.
    c = [round(x) for x in series]
    assert all(abs(x-y) < 1e-8 for x, y in zip(c, series))
    position, width = [None] * 19, [None] * 19
    for end in range(20, len(c)+1):
        window = c[end-20:end]
        diff = sum(window[-1] - x for x in window)
        scale = sum((x-y)**2 for j, x in enumerate(window) for y in window[:j])
        position.append(Fraction(diff * abs(diff), scale) if scale else None)
        width.append(Fraction(scale, sum(window)**2) if sum(window) else None)
    return position, width


def rolling(values, n, minimum, inclusive=False):
    past, out = [], []
    for i, x in enumerate(values):
        if not inclusive:
            if x is None or len(past) < minimum:
                out.append(None)
            else:
                out.append(50 * (bisect_left(past, x) + bisect_right(past, x)) / len(past))
        if x is not None:
            insort(past, x)
        if i >= n and values[i-n] is not None:
            past.pop(bisect_left(past, values[i-n]))
        if inclusive:
            out.append(50 * (bisect_left(past, x) + bisect_right(past, x) + 1) / n
                       if len(past) == n else None)
    return out


def audit(folder):
    stats, endpoints = Counter(different_after=0, recent_after=0, squeeze_threshold_diffs=0), []
    with (folder / "local/coverage.csv").open() as source:
        ledger = {r["asset"]: r for r in csv.DictReader(source)}
    public = json.loads((folder / "technicals-data/ta_comparisons.json").read_bytes())
    for symbol in sorted(UST):
        for tf, f in load_frames(folder / "local", ledger[symbol]).items():
            study = indicators.evaluate(f, tf)[1]["bollinger"]
            xs = f.close
            p, w = exact(xs)
            n, m = (1260, 252) if tf == "D" else (260, 52)
            target = rolling(p, n, m)
            raw = study.reading.where(study.reading.abs() <= 1e6)
            def ranks(values):
                return rolling([v if np.isfinite(v) else None for v in values], n, m)
            before = ranks(raw)
            after = ranks(comparisons.band_order(f, raw)) if hasattr(comparisons, "band_order") else before
            for i, (x, y, z) in enumerate(zip(target, before, after)):
                if x is None:
                    stats["ineligible"] += 1
                    stats["unexpected_after"] += int(z is not None)
                    continue
                stats["eligible"] += 1
                for name, value in (("before", y), ("after", z)):
                    if x != value:
                        stats["different_" + name] += 1
                        stats["recent_" + name] += int(i >= len(f)-60)
                        if value is not None:
                            stats["max_pp_" + name] = max(stats["max_pp_" + name], abs(x - value))
                            stats["tail_changed_" + name] += int((x <= 5, x >= 95) != (value <= 5, value >= 95))
            observed = public["rows"][symbol][tf]["ranks"]["bollinger"][0]
            if abs(target[-1] - observed) > .000050001:
                endpoints.append(dict(asset=symbol, tf=tf, error_pp=abs(target[-1] - observed),
                                      prior_ties=sum(v == p[-1] for v in p[-(n+1):-1])))
            # The existing squeeze uses the inclusive 250-bar rank on both charts.
            truth = rolling(w, 250, 250, True)
            mid = xs.rolling(20).mean()
            sigma = xs.rolling(20).std(ddof=0)
            width = ((mid+2*sigma) - (mid-2*sigma)) / mid.abs().replace(0, np.nan)
            original = (100*width.rolling(250).rank(pct=True)).to_numpy()
            for expected, recorded in zip(truth, original):
                if expected is not None and np.isfinite(recorded):
                    stats["squeeze_checked"] += 1
                    if (expected <= 10) != (recorded <= 10):
                        stats["squeeze_threshold_diffs"] += 1
    return dict(as_of=public["as_of"], totals=stats, endpoint_exceptions=sorted(endpoints, key=str))


if __name__ == "__main__":
    print(json.dumps(audit(Path(sys.argv[1])), indent=2))
