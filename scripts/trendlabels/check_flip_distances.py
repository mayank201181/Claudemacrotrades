"""Independent next-close replay on locally collected public price files.

python -m scripts.trendlabels.check_flip_distances CACHE/tl1 CACHE/tech --sessions 60
Only derived error statistics and coverage counts are printed.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import brentq

from technicals.feeds import assets
from .flip_distances import flip_distances
from .ta_summary import guard
from .trendlabels import ASSETS


def _reference(x, model, prior):
    """Solve by appending trial next prices to the full tape, independently of the closed forms."""
    c = x.close.to_numpy()
    end = c[-1]
    if model.startswith("ma"):
        n = 35 if model == "ma5_35" else int(model[2:])

        def diff(values):
            return (np.mean(values[-5:]) if n == 35 else values[-1]) - np.mean(values[-n:])

        bound = 100 * max(abs(c[-n:]))
        root = brentq(lambda y: diff(np.append(c, y)), -bound, bound)
        eps = 1e-12 * max(abs(c[-n:]))
        before, flat = diff(c), diff(np.append(c, end))
        old = 0 if abs(before) < eps else int(np.sign(before))
        assert old == prior["sign"], "MA direction"
        return old, root, old * flat < -eps

    n = int(model.removeprefix("donchian"))
    hi, lo = x.high.to_numpy(), x.low.to_numpy()
    valid = (hi >= c) & (lo <= c) & np.isfinite(hi) & np.isfinite(lo)
    native = valid[-n:].all()
    assert prior["basis"] == ("high_low" if native else "close")
    old = 0
    for i in range(len(c)-1, n-1, -1):
        upper, lower = (hi, lo) if valid[i-n:i].all() else (c, c)
        if c[i] > max(upper[i-n:i]):
            old = 1
            break
        if c[i] < min(lower[i-n:i]):
            old = -1
            break
    assert old == prior["sign"], "channel direction"
    if not native:
        hi = lo = c
    return old, min(lo[-n:]) if old == 1 else max(hi[-n:]), False


def check(x, signed, counts, maxima, *, yield_rate=False):
    d = flip_distances(x, signed=signed, yield_rate=yield_rate)
    guard(d)
    c = x.close.to_numpy()
    last = c[-1]
    ranges = []
    for h, l, value, previous in zip(x.high.tail(20), x.low.tail(20), c[-20:], c[-21:-1]):
        if np.isnan(h) and np.isnan(l):
            h = l = value
        ranges.append(max(h, previous) - min(l, previous))
    atr = float(np.mean(ranges))

    def verify(item, delta):
        for key, scale in [("pct", np.nan if signed else last / 100), ("atr", atr)]:
            if not scale > 0:
                assert item[key] is None
                continue
            ref = delta / scale
            error = abs(item[key] - ref)
            assert np.isclose(item[key], ref, rtol=1e-8, atol=1e-8), "displaced boundary"
            maxima[key] = max(maxima[key], error)

    turns = {}
    for side, direction in [("up", 1), ("down", -1)]:
        assert d["nearest_" + side] == next(iter(d[side]), None)
        previous, cumulative = 0, 0
        for rung in d[side]:
            distance = next(v for v in (rung["atr"], rung["pct"]) if v is not None)
            assert direction * distance >= previous
            previous = direction * distance
            assert len(rung["models"]) == rung["count"]
            cumulative += rung["count"]
            assert cumulative == rung["cumulative"]
            for model in rung["models"]:
                assert model not in turns
                turns[model] = (direction, rung)
    rolling = {r["model"]: r for r in d["roll_through"]}
    excluded = {r["model"]: r for r in d["nonpositive"]}
    for prior in d["states"]:
        model = prior["model"]
        old, boundary, roll = _reference(x, model, prior)
        counts[model] += 1
        limited = not (signed or yield_rate) and last > 0
        if model.startswith("donchian") and model in excluded:
            n = int(model.removeprefix("donchian"))
            low = (x.low if prior["basis"] == "high_low" else x.close).tail(n).min()
            assert limited and low <= 0 and excluded[model]["side"] == -1
            verify(excluded.pop(model), low-last)
            if old == 1:
                continue
        elif limited and boundary <= 0:
            verify(excluded.pop(model), boundary-last)
            if not roll:
                continue
        if roll:
            item = rolling.pop(model)
            assert item["cancel_in_domain"] == (not limited or boundary > 0)
            counts["roll_through"] += 1
        elif not old or (signed and not atr):
            assert model not in turns
            continue
        else:
            direction, item = turns.pop(model)
            assert old == -direction
        verify(item, boundary - last)
    assert not turns and not rolling and not excluded
    if len(c) >= 253:
        counts["tsmom_12_1"] += 1
        ts = d["tsmom_12_1"]
        assert ts["sign"] == np.sign(x.close.diff(231).shift(21).iloc[-1])
        assert ts["next_sign"] == np.sign(x.close.diff(231).shift(20).iloc[-1])
        verify(ts, x.close.shift(230).iloc[-1] - last)
    counts["samples"] += 1


def main(folders, sessions):
    counts = Counter()
    maxima = {"atr": 0., "pct": 0.}
    rates = {a["id"] for a in ASSETS if a["cls"] == "rates"}
    rates.update(k for k, (group, _) in assets().items() if group == "Rates" and k != "TLT")
    spreads = {"US2Y10Y", "US2Y30Y", "US5Y30Y", "US_JP_2Y", "US_JP_10Y", "US_DE_10Y"}
    for folder in folders:
        for path in sorted(folder.glob("*.csv")):
            x = pd.read_csv(path, index_col="date", parse_dates=["date"])
            if len(x) < 21:
                counts["too_short"] += 1
                continue
            counts["series"] += 1
            for i in range(max(len(x)-sessions+1, 21), len(x)+1):
                try:
                    check(x.iloc[:i], path.stem in spreads, counts, maxima,
                          yield_rate=path.stem in rates - spreads)
                except (AssertionError, KeyError, StopIteration) as exc:
                    raise ValueError(f"Check failed {path.stem} on {x.index[i-1].date()}") from exc
    assert counts["series"] > 0
    print(json.dumps(dict(counts=counts, max_abs_diff=maxima), indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders", nargs="+", type=Path)
    parser.add_argument("--sessions", type=int, default=1)
    args = parser.parse_args()
    main(args.folders, args.sessions)
