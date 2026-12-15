"""E6 red-team checks for the E1 base universe on the repaired public captures.

Run from the C05 integrated checkout after verify_pipeline.py --fixed.

    PYTHONPATH=. python research/c05/redteam/context.py CACHE REPLAY

CACHE holds the collected public histories. REPLAY is the temporary directory
used by verify_pipeline.py. Only hashes, counts and test outcomes are emitted.

Each context observation is independently reconstructed from the underlying
daily history. Use exact integer weights for the pooled quantiles. Recompute
intervals on the first eligible cell of each scope, sign and horizon. The
separate c05_context_replay.py checks every interval on the TL1 capture.

The sidecar accepts prevalidated inputs. The accepts_* checks deliberately
bypass the caller to document which checks E1 must provide. A different
tercile in e1_vs_tl1_tercile_differences means that E1 rolling arithmetic on
the normalized frame and TL1 arithmetic on native units gave different
midrank buckets. The audit asserts the frozen TL1 definition independently.
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
from bisect import bisect_left, bisect_right, insort
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from scripts.trendlabels import state_context as sc
from scripts.trendlabels import ta_metrics as m
from scripts.trendlabels import ta_sources as sources
from scripts.trendlabels import ta_summary as ta


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inputs(cache, work):
    """Read exactly the TL1 histories and local Technicals data assembled by the fixed replay."""
    src = cache / "tl1-fixed-v2"
    labels = json.loads((src / "labels.json").read_text())
    comp = json.loads((work / "technicals-data/ta_comparisons.json").read_text())
    now = max(pd.Timestamp(labels["generated_utc"]), pd.Timestamp(comp["as_of"]))
    labels["generated_utc"] = now.isoformat()
    observations = {}
    for r in labels["rows"]:
        path = src / (r["asset"] + ".csv")
        frame = pd.read_csv(path, index_col="date", parse_dates=True, float_precision="round_trip")
        observations[r["asset"]] = m.tl_bars(frame)
    tech = sources.histories(work / "local", labels["generated_utc"], set(observations), live=False)
    panel = ta.Panel.from_inputs(labels, observations, tech, {})
    by_id = {r["asset"]: r for r in labels["rows"]}
    rows = [ta.row_for(panel, a, by_id.get(a)) for a in sorted(panel.classes)]
    lags = {r["asset"]: r["sessions_behind"] for r in rows}
    # E1 retains label histories in the original TL1 units for exact band
    # comparisons. Preserve the normalized frames only for the precision probe.
    canonical = panel.frames.copy()
    for asset, bars in panel.native.items():
        frame = pd.DataFrame(bars, columns=["date", "close", "high", "low"])
        frame.index = pd.to_datetime(frame.pop("date"))
        panel.frames[asset] = frame.astype(float)
    return panel, lags, canonical


SEED = 20261215
GRID = tuple(itertools.product((-1, 1), ("low", "middle", "high"), (5, 20)))
DRAWS = 1000


def audit_states(asset, group, frame, states, canonical):
    short = None
    c = frame.close.tolist()
    hi = frame.high.fillna(frame.close).tolist()
    lo = frame.low.fillna(frame.close).tolist()
    true_ranges = [None] + [max(hi[i], c[i - 1]) - min(lo[i], c[i - 1]) for i in range(1, len(c))]
    prev = []
    events = defaultdict(list)
    dates = frame.index.date
    e1ext = m.extension(canonical).to_numpy()
    b = 0.5 if group.endswith("_fx") or asset == "DXY" else 0.25
    _, atr2, short2, tercile2 = sc._states(asset, group, frame, states)
    mismatch = 0
    current_diff = False
    checks = Counter()
    ext = []
    for i, day in enumerate(dates):
        if i < 20:
            ext.append(None)
            continue
        atr = sum(true_ranges[i - 19 : i + 1]) / 20
        assert math.isclose(atr, atr2[i], rel_tol=1e-13, abs_tol=1e-13), (asset, day, "atr")
        checks["atr"] += 1
        val = (c[i] - sum(c[i - 19 : i + 1]) / 20) / atr if atr > 0 else None
        ext.append(val)
        if i >= 34:
            d = sum(c[i - 4 : i + 1]) / 5 - sum(c[i - 34 : i + 1]) / 35
            if short is None:
                short = 1 if d >= 0 else -1
            elif d < -b * atr:
                short = -1
            elif d > b * atr:
                short = 1
            assert short == short2[i], (asset, day, "short")
            checks["short"] += 1
        if i > 1260 and ext[i - 1261] is not None:
            prev.pop(bisect_left(prev, ext[i - 1261]))
        if val is not None and len(prev) >= 252:
            twice_rank = bisect_left(prev, val) + bisect_right(prev, val)
            bucket = 0 if twice_rank * 3 < 2 * len(prev) else 2 if twice_rank * 3 > 4 * len(prev) else 1
        else:
            bucket = -1
        assert bucket == tercile2[i], (asset, day, "tercile")
        checks["tercile"] += 1
        if bucket >= 0:
            y = e1ext[max(0, i - 1260) : i]
            y = y[np.isfinite(y)]
            rank = (np.count_nonzero(y < e1ext[i]) + 0.5 * np.count_nonzero(y == e1ext[i])) / len(y)
            e1bucket = 0 if rank < 1 / 3 else 2 if rank > 2 / 3 else 1
            if e1bucket != bucket:
                mismatch += 1
                current_diff = day == dates[-1]
            for h in (5, 20):
                if i + h >= len(c):
                    continue
                events[short, ("low", "middle", "high")[bucket], h].append(
                    (day, dates[i + h], asset, (c[i + h] - c[i]) / atr)
                )
        if val is not None:
            insort(prev, val)
    return events, checks, mismatch, current_diff


def candidate_rows(groups, cutoff):
    bystart = defaultdict(list)
    for result in groups:
        if result[1] <= cutoff:
            bystart[result[0]].append(result[1:])
    sched = []
    names = set()
    last = None
    for start, ob in sorted(bystart.items()):
        if last is not None and start < last:
            continue
        sched.append([q[2] for q in ob])
        names.update(q[1] for q in ob)
        last = max(q[0] for q in ob)
    return sched, len(names)


def stats(clusters, direction, full=False):
    """Exact integer weights prevent counting active symbols as independent dates."""
    n = len(clusters)
    unit = math.lcm(*map(len, clusters))
    data = sorted((v, i, unit // len(cs)) for i, cs in enumerate(clusters) for v in cs)
    mass = n * unit

    def sample(counts=None, allq=False):
        cdf = []
        x = []
        hits = 0
        cum = 0
        for v, i, w in data:
            if counts is not None:
                w *= int(counts[i])
            if not w:
                continue
            cum += w
            cdf.append(4 * cum)
            x.append(v)
            if v * direction > 0:
                hits += w
        assert cum == mass

        def quantile(k):
            return 0.5 * (x[bisect_left(cdf, k * mass)] + x[bisect_right(cdf, k * mass)])

        pieces = (quantile(1), quantile(3)) if allq else ()
        return quantile(2), 100 * hits / mass, *pieces

    med, hit, q1, q3 = sample(allq=True)
    result = {"median_atr": med, "hit_pct": hit, "p25_atr": q1, "p75_atr": q3}
    if full:
        rng = np.random.Generator(np.random.PCG64(SEED))
        samples = []
        for _ in range(DRAWS):
            starts = rng.integers(n, size=math.ceil(n / 5))
            times = [(start + offset) % n for start in starts for offset in range(5)][:n]
            samples.append(sample(np.bincount(times, minlength=n)))
        ci = np.quantile(samples, [0.05, 0.95], axis=0, method="linear")
        result.update(median_ci90_atr=ci[:, 0], hit_ci90_pct=ci[:, 1])
    return result


def replay(panel, ages, canonical):
    result = sc.build_context(
        panel.frames, panel.classes, panel.as_of, states=panel.states, sessions_behind=ages
    )
    ta.guard(result)
    json.dumps(result, allow_nan=False)
    assert {r["asset"] for r in result["rows"]} == set(panel.classes)
    assert len(result["rows"]) == len(panel.classes)
    assert result["seed"] == SEED and result["bootstrap_draws"] == DRAWS
    assert result["min_dates"] == 40 and result["block_dates"] == 5
    stats_counts = Counter()
    byname = {}
    mismatch = Counter()
    current_differences = []
    for asset, f in panel.frames.items():
        events, checks, e1mis, current = audit_states(
            asset, panel.classes[asset], f, panel.states[asset], canonical[asset]
        )
        byname[asset] = events
        stats_counts.update(checks)
        if e1mis:
            mismatch[asset] = e1mis
        if current:
            current_differences.append(asset)
    tested = set()
    for r in [*result["rows"], *result["pools"].values()]:
        if "asset" in r:
            asset = r["asset"]
            assets = [asset]
            scope = "asset"
            assert r["sessions_behind"] == ages.get(asset)
            frame = panel.frames.get(asset)
            date = frame.index[-1].date().isoformat() if frame is not None else None
            assert r["last_bar_date"] == date
            assert r["n_bars"] == (len(frame) if frame is not None else 0)
            assert r["pool_key"] == (r["cls"] + "@" + date if date else None)
        else:
            scope = "class"
            assets = [a for a, c in panel.classes.items() if c == r["cls"]]
            assert r["n_members"] == len(assets)
            lags = [
                ages.get(a)
                for a in assets
                if a in panel.frames and panel.frames[a].index[-1].date().isoformat() == r["last_bar_date"]
            ]
            assert r["sessions_behind"] == (None if None in lags else max(lags))
        assert r["as_of"] == panel.as_of
        assert len(r["cells"]) == len(GRID)
        cutoff = pd.Timestamp(r["last_bar_date"]).date() if r["last_bar_date"] else None
        for cell, key in zip(r["cells"], GRID, strict=True):
            assert (cell["short"], cell["tercile"], cell["horizon"]) == key
            for prop in ("as_of", "last_bar_date", "sessions_behind"):
                assert cell[prop] == r[prop]
            assert cell["label"] == "CONTEXT ONLY" and cell["verdict"] == "A58/C01: no tradable edge"
            rows = (evt for a in assets if a in byname for evt in byname[a].get(key, []))
            clusters, active = candidate_rows(rows, cutoff)
            status = "ok" if len(clusters) >= 40 else "too few"
            assert (cell["n"], cell["n_moves"], cell["n_assets"], cell["status"]) == (
                len(clusters),
                sum(map(len, clusters)),
                active,
                status,
            )
            stats_counts[f"{scope}.{status}"] += 1
            if status == "too few":
                assert all(
                    k not in cell
                    for k in (
                        "p25_atr",
                        "p75_atr",
                        "median_atr",
                        "hit_pct",
                        "median_ci90_atr",
                        "hit_ci90_pct",
                    )
                )
            else:
                sample = (scope, key[0], key[2])
                full = sample not in tested
                for k, v in stats(clusters, key[0], full).items():
                    assert np.allclose(v, cell[k], atol=5.01e-7, rtol=0), (scope, key, k)
                    stats_counts[k] += 1
                tested.add(sample)
    return {
        "definitions_sha256": sc.DEFINITIONS_SHA256,
        "checks": stats_counts,
        "e1_vs_tl1_tercile_differences": mismatch,
        "current_tercile_differences": sorted(current_differences),
        "as_of": panel.as_of,
        "histories": len(panel.frames),
        "n_assets": len(panel.classes),
        "n_pools": len(result["pools"]),
        "n_cells": sum(stats_counts[x] for x in ("asset.ok", "asset.too few", "class.ok", "class.too few")),
        "candidate_sha256": sha(Path(sc.__file__)),
        "verifier_sha256": sha(Path(__file__)),
    }


def hostile():
    out = {}
    rng = np.random.default_rng(SEED)
    frame = pd.DataFrame(
        {"close": rng.normal(size=1800).cumsum()}, index=pd.bdate_range(pd.Timestamp(0), periods=1800)
    )
    recent = frame.index[-1]
    frame["close"] += 2 - frame.close.min()
    frame = frame.assign(high=frame.close + 1, low=frame.close - 1)
    stamp = recent.tz_localize("America/New_York").replace(hour=15).isoformat()
    kwargs = {"classes": {"EURUSD": "g10_fx"}, "as_of": stamp, "sessions_behind": {"EURUSD": 0}}

    def result(f, hist=None):
        return sc.build_context({"EURUSD": f}, **kwargs, states=hist)

    def accepted(f, hist=None):
        try:
            result(f, hist)
        except (TypeError, ValueError, KeyError):
            return False
        return True

    out["accepts_unfinished_same_day_fx_if_caller_misclips"] = accepted(frame)
    kwargs.update(as_of=recent.tz_localize("America/New_York").replace(hour=18).isoformat())
    bad = frame.copy()
    bad.iloc[-1, bad.columns.get_loc("high")] = bad.close.iloc[-1] - 0.25
    out["accepts_high_below_close"] = accepted(bad)
    cached = m.states_for("EURUSD", "g10_fx", frame)
    state = [dict(row) for row in cached]
    state[-1]["ma20"] = np.nan
    out["accepts_invalid_ma20_in_cache"] = accepted(frame, {"EURUSD": state})
    # Zero ATR across an entire history must leave all outcomes suppressed.
    flat = frame.assign(close=0, high=0, low=0)
    zero = result(flat)["rows"][0]
    assert zero["tercile"] is None and all(c["n"] == 0 and c["status"] == "too few" for c in zero["cells"])
    out["zero_atr_cells_suppressed"] = True
    # All incomplete end dates must be ignored, even with arbitrarily extreme future data.
    older = frame.iloc[:-100]
    later = frame.copy()
    altered = later.copy()
    altered.iloc[len(older) :] *= 10000
    kwargs.update(
        classes={"EURUSD": "g10_fx", "GBPUSD": "g10_fx"}, sessions_behind={"EURUSD": 100, "GBPUSD": 0}
    )

    def compare(peer):
        return sc.build_context({"EURUSD": older, "GBPUSD": peer}, **kwargs)

    a, c = compare(later), compare(altered)
    old_key = "g10_fx@" + older.index[-1].date().isoformat()
    assert a["pools"][old_key] == c["pools"][old_key]
    out["stale_pool_future_perturbation_invariant"] = True
    before = sc._states("GBPUSD", "g10_fx", later, None)
    after = sc._states("GBPUSD", "g10_fx", altered, None)
    for x, y in zip(before, after, strict=True):
        assert np.array_equal(x[: len(older)], y[: len(older)], equal_nan=True)
    out["full_prefix_invariant"] = True
    # Variable peer count sizes spanning realistic G10 class widths. Include ties and zero.
    clusters = [rng.integers(-5, 6, size=1 + i % 46).tolist() for i in range(47)]
    values = np.concatenate(clusters).astype(float)
    ids = np.repeat(np.arange(len(clusters)), list(map(len, clusters)))
    for sign in (-1, 1):
        expected = stats(clusters, sign, full=True)
        got = sc._estimates(values, ids, sign)
        assert all(np.allclose(v, got[k], atol=5.01e-7, rtol=0) for k, v in expected.items())
    out["max_width_hits_bootstrap_and_quantiles"] = True
    # Thresholds count dates even when each date has many correlated moves.
    examples = [(i * 5, (i + 1) * 5, a, 0.0) for i in range(40) for a in range(4)]
    grid = {key: np.array(examples, dtype=sc._EVENT) for key in GRID}
    for n in (39, 40):
        cells = sc._cells(grid, 5 * n, {})
        for row in cells:
            assert row["n"] == n and row["n_moves"] == 4 * n
            assert row["status"] == ("too few" if n < 40 else "ok")
            assert row.get("hit_pct") == (None if n < 40 else 0)
    out["threshold_and_zero_move_hit"] = True
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("replay", type=Path)
    args = parser.parse_args()
    research = Path(__file__).resolve().parents[1]
    receipt = json.loads((research / "definitions.sha256.json").read_text())
    assert sha(research / "definitions.md") == receipt["sha256"] == sc.DEFINITIONS_SHA256
    assert receipt["seed"] == SEED
    controls = hostile()
    actual = replay(*inputs(args.cache, args.replay))
    actual["labels_sha256"] = sha(args.cache / "tl1-fixed-v2/labels.json")
    actual["manifest_sha256"] = sha(args.replay / "local/coverage.csv")
    print(json.dumps({"seed": SEED, "negative_controls": controls, "real": actual}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
