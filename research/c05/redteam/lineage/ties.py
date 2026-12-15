"""Check whole-bp rank ties for the four Treasury yields and three slopes.

Usage PYTHONPATH=<integrated> python ties.py CACHE/tl1-fixed-v2 REPLAY
The published wire is checked against the new kernel. The former rolling
standard deviation and ATR-normalized MA arithmetic are replayed separately.
Only counts, differences and dates are emitted.
"""

import json
import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from scripts.trendlabels import ta_metrics as metrics

TL, ROOT = map(Path, sys.argv[1:])
SUMMARY = json.loads((ROOT / "trend-data/ta_summary.json").read_text())
ROWS = {r["asset"]: r for r in SUMMARY["rows"]}
LENGTHS = (20, 100, 200)


def history(name):
    if name.startswith("UST"):
        table = pd.read_csv(TL / (name + ".csv"), index_col="date", float_precision="round_trip") * 100
    else:
        table = pd.read_csv(ROOT / "local/states" / (name + ".csv"), index_col="date")
        if ROWS[name]["cls"] == "ratio":
            # E4 removes binary subtraction noise at six decimal places.
            table["close"] = table.close.round(6)
    assert len(table) == ROWS[name]["bars"] and table.index[-1] == ROWS[name]["last_bar_date"]
    assert table.high.isna().all() and table.low.isna().all()
    assert (table.close - table.close.round()).abs().max() < 1e-12
    return table


def candidate(table):
    # Capture the actual series fed into the percentile functions, without
    # serializing the observations or duplicating the candidate calculation.
    seen = []
    lookup = metrics.rank

    def capture(series, *args, **kwargs):
        seen.append(np.asarray(series, dtype=float))
        return lookup(series, *args, **kwargs)

    with patch.object(metrics, "rank", capture):
        result = metrics.measurements(table, bp=True)
    assert len(seen) == 8
    arrays = {"rv20": seen[-1]}
    for i, n in enumerate(LENGTHS):
        arrays[n] = seen[i * 2]
        np.testing.assert_equal(arrays[n], metrics.extension(table, n).to_numpy())
    return result, arrays


def previous(close):
    atr = close.diff().abs().rolling(20).mean().replace(0, np.nan)
    return {
        "rv20": close.diff().rolling(20).std(ddof=1).to_numpy(),
        **{n: ((close - close.rolling(n).mean()) / atr).to_numpy() for n in LENGTHS},
    }


def fractions(prices, n):
    """Return integer numerators and denominators. No division before ordering."""
    changes = np.diff(prices)
    if n == "rv20":
        # Order by sum of squared deviations multiplied by 20 squared.
        # The common positive scale is immaterial to a rank.
        ix = np.arange(20, len(prices))
        windows = np.lib.stride_tricks.sliding_window_view(changes, 20)
        center = 20 * windows - windows.sum(axis=1, keepdims=True)
        return ix, (center**2).sum(axis=1), np.ones(len(ix), dtype=np.int64)
    ix = np.arange(max(20, n - 1), len(prices))
    sums = np.r_[0, prices.cumsum()]
    movement = np.r_[0, np.abs(changes).cumsum()]
    num = (n * prices[ix] - (sums[ix + 1] - sums[ix + 1 - n])) * 20
    den = n * (movement[ix] - movement[ix - 20])
    return ix, num, den


def percent(prior, current):
    return round(
        50 * (int(np.count_nonzero(prior < current)) + int(np.count_nonzero(prior <= current))) / len(prior),
        4,
    )


def inspect(asset, field, expected, old, new, wire):
    ix, num, den = expected
    assert int(max(abs(num))) * int(max(den)) < np.iinfo(np.int64).max
    out = dict(
        eligible=0,
        before=0,
        after=0,
        last60_before=0,
        latest_before=0,
        previous_before=0,
        largest_before_pp=0,
        before_threshold_changes=0,
    )
    for j in range(252, len(ix)):
        start = max(0, j - 1260)
        hist = np.arange(start, j)
        hist = hist[den[hist] != 0]
        if den[j] == 0 or len(hist) < 252:
            continue
        ref = percent(num[hist] * den[j], num[j] * den[hist])
        original = percent(old[ix[hist]], old[ix[j]])
        observed = percent(new[ix[hist]], new[ix[j]])
        out["eligible"] += 1
        if j == len(ix) - 1:
            value = wire["rv20"] if field == "rv20" else wire["extension"][str(field)]
            assert (value["pct"], value["n"]) == (ref, len(hist)), (asset, field, "wire")
        if j == len(ix) - 2 and field != "rv20":
            assert wire["extension"][str(field)]["prior_pct"] == ref
        if original != ref:
            out["before"] += 1
            out["largest_before_pp"] = max(out["largest_before_pp"], round(abs(original - ref), 4))
            out["last60_before"] += int(j >= len(ix) - 60)
            out["latest_before"] += int(j == len(ix) - 1)
            out["previous_before"] += int(j == len(ix) - 2)
            out["before_threshold_changes"] += int(
                (ref <= 5) != (original <= 5) or (ref >= 95) != (original >= 95)
            )
        out["after"] += int(observed != ref)
    assert not out["after"], (asset, field, out)
    return out


def run():
    checks = {}
    for name in ("UST2Y", "UST5Y", "UST10Y", "UST30Y", "US2Y10Y", "US5Y30Y", "US2Y30Y"):
        table = history(name)
        old = previous(table.close)
        result, new = candidate(table)
        for key in ("extension", "rv20"):
            assert result[key] == ROWS[name][key], (name, key)
        values = table.close.round().to_numpy(dtype=np.int64)
        checks[name] = {
            field: inspect(name, field, fractions(values, field), old[field], new[field], ROWS[name])
            for field in ("rv20", *LENGTHS)
        }
    totals = {}
    for label, fields in (("rv20", ("rv20",)), ("extension", LENGTHS)):
        observations = [result[f] for result in checks.values() for f in fields]
        totals[label] = {
            k: (max if k == "largest_before_pp" else sum)(obs[k] for obs in observations)
            for k in observations[0]
        }
    return dict(as_of=SUMMARY["as_of"], checks=checks, totals=totals)


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
