"""Rebuild A49 offline. Invoke from the repo root as python -m technicals.study --help.

The only decisions used for labels are the preregistered primary trade and its
global BH adjustment. Supplemental forward horizons and stops never compete.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import multiprocessing as mp
import pickle
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 20261204
DRAWS = 1000
SPLITS = {
    "is": ("2000-01-01", "2014-12-31"),
    "oos": ("2015-01-01", "2026-12-31"),
    "recent": ("2020-01-01", "2026-12-31"),
}
PRIMARY = "atr2"
TSTAT = ("n", "hit", "mean", "net", "win", "loss", "mae", "mfe")


def stable_rng(*identity):
    digest = hashlib.sha256(repr((SEED, *identity)).encode()).digest()
    return np.random.default_rng(int.from_bytes(digest[:8], "big"))


def verify_freeze(root):
    manifest = json.loads((root / "manifest.json").read_text())
    raw = (root / "technicals" / "definitions.md").read_bytes()
    if hashlib.sha256(raw).hexdigest() != manifest["definitions_sha256"]:
        raise RuntimeError("Definition hash differs from the signed freeze")
    if not manifest.get("definitions_frozen_utc"):
        raise RuntimeError("Missing freeze timestamp")


def separated(indices, spacing):
    # Exact same pair of chronological steps for all assets, folds and directions.
    selected, next_allowed = [], -1
    for i in indices:
        if i >= next_allowed:
            selected.append(i)
            next_allowed = i + spacing
    return np.asarray(selected, dtype=int)


def leading(a, h):
    out = np.full(len(a), np.nan)
    if len(a) > h:
        out[:-h] = a[h:]
    return out


def enabled_directions(meta):
    allowed = meta.get("directions", (-1, 1))
    return [
        d for d in (1, -1) if d in allowed or ("long" if d > 0 else "short") in allowed
    ]


def reference(bars, atr, cost, direction, horizon, pattern, multiple):
    """Vector of trades entered at t+1, indexed by signal t. Stop has priority."""
    op, hi, lo, cl = (bars[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    entry = leading(op, 1)
    if pattern:
        stop = lo - 0.1 * atr if direction > 0 else hi + 0.1 * atr
        risk = direction * (entry - stop)
    else:
        risk = atr.copy()
    risk = np.where(np.isfinite(risk) & (risk > 0), risk, np.nan)
    active = np.isfinite(risk + entry) & np.isfinite(leading(cl, horizon))
    gain, mae, mfe = (np.full(len(bars), np.nan) for _ in range(3))
    mae[active] = 0.0
    mfe[active] = 0.0
    for step in range(1, horizon + 1):
        opening, high, low, close = (leading(a, step) for a in (op, hi, lo, cl))
        invalid = active & ~np.isfinite(opening + high + low + close)
        active[invalid] = False
        gap = direction * (opening - entry) / risk
        adverse = direction * ((low if direction > 0 else high) - entry) / risk
        favorable = direction * ((high if direction > 0 else low) - entry) / risk
        mae[active] = np.maximum(mae[active], -adverse[active])
        mfe[active] = np.maximum(mfe[active], favorable[active])
        exit_value = np.select(
            [gap <= -1, gap >= multiple, adverse <= -1, favorable >= multiple],
            [gap, multiple, -1.0, multiple],
            default=direction * (close - entry) / risk if step == horizon else np.nan,
        )
        done = active & np.isfinite(exit_value)
        gain[done] = exit_value[done]
        active[done] = False
    valid = np.isfinite(gain)
    return np.column_stack(
        (
            gain,
            gain - cost * atr / risk,
            np.where(valid, mae, np.nan),
            np.where(valid, mfe, np.nan),
        )
    )


@dataclass
class Tape:
    asset: str
    group: str
    tf: str
    dates: pd.DatetimeIndex
    stage: dict
    flags: dict
    strata: np.ndarray
    signed: dict


def tape(asset, group, tf, bars):
    from .costs import round_trip_atr
    from .signals import catalogue, compute

    bars = bars.copy()
    bars.attrs.update(asset=asset, asset_class="ETF" if asset == "TLT" else group)
    ind, flags = compute(bars, tf)
    atr = ind["atr20"].to_numpy(float)
    atr = np.where(atr > 0, atr, np.nan)
    cost = np.asarray(round_trip_atr(asset, group, bars, ind), dtype=float)
    horizons = (1, 5, 10, 20) if tf == "D" else (1, 4, 8)
    hold = 10 if tf == "D" else 6
    cl, op = (bars[k].to_numpy(float) for k in ("close", "open"))
    signed = {}
    for d in (1, -1):
        fw = {}
        for h in horizons:
            end = leading(cl, h)
            fw["c" + str(h)] = d * (end - cl) / atr
            fw["o" + str(h)] = d * (end - leading(op, 1)) / atr
        trades = {
            f"{kind}{mult}": reference(bars, atr, cost, d, hold, kind == "bar", mult)
            for kind in ("atr", "bar")
            for mult in (1, 2)
        }
        signed[d] = {
            "fw": fw,
            "trade": trades,
            "scale": ind["vol_scale"].to_numpy(float),
        }
    stage = {}
    for fold, (a, b) in SPLITS.items():
        i = bars.index.searchsorted(a)
        j = bars.index.searchsorted(b, side="right")
        stage[fold] = (i, j)
    tr = pd.to_numeric(ind["trend_state"], errors="coerce").to_numpy(
        dtype=float, na_value=np.nan
    )
    vol = pd.to_numeric(ind["atr_tercile"], errors="coerce").to_numpy(
        dtype=float, na_value=np.nan
    )
    strata = np.where(
        np.isfinite(tr + vol) & (vol >= 1) & (vol <= 3), (tr + 1) * 3 + vol, -1
    ).astype(int)
    return Tape(
        asset,
        group,
        tf,
        bars.index,
        stage,
        {s: flags[s].to_numpy() for s in catalogue(tf)},
        strata,
        signed,
    )


def inference(t, signal, direction, fold):
    hold = 10 if t.tf == "D" else 6
    start, finish = t.stage[fold]
    last = finish - hold - 1
    r = t.signed[direction]["trade"][PRIMARY][:, 0]
    eligible = np.isfinite(r) & (t.strata >= 0)
    subset = np.arange(start, max(start, last + 1), dtype=int)
    events = subset[(t.flags[signal][subset] == direction) & eligible[subset]]
    events = separated(separated(events, 5), hold)
    n = len(events)
    if not n:
        return events, None, None
    # For event i and i+1 reserve the full T-bar embargo. Split all other slack
    # between their local randomization intervals. Thus every individual draw
    # contains distinct, non-overlapping trades with exactly the observed strata.
    right = events[:-1] + (np.diff(events) - hold) // 2
    lo, hi = np.r_[start, right + hold], np.r_[right, last]
    rng = stable_rng(
        "placebo", t.asset, t.tf, direction, fold, events.astype("<i8").tobytes()
    )
    expected = np.empty(n)
    draws = np.zeros(DRAWS)
    for k, (a, b, i) in enumerate(zip(lo, hi, events)):
        ix = np.arange(a, b + 1)
        control = r[ix[(t.strata[ix] == t.strata[i]) & eligible[ix]]]
        if len(control) == 1:
            expected[k] = control[0]
            draws += control[0]
        else:
            expected[k] = control.mean()
            draws += control[rng.integers(0, len(control), DRAWS)]
    return events, draws / n, expected


def describe_forward(values, weights):
    ok = np.isfinite(values)
    x, w = values[ok], weights[ok]
    if not len(x):
        return (0,) + (np.nan,) * 5
    w = w / w.sum()
    if np.all(w == w[0]):
        lo, median, hi = np.quantile(x, [0.1, 0.5, 0.9])
    else:
        o = np.argsort(x, kind="stable")
        # Equal-asset empirical distribution, midpoint interpolation.
        wq = np.cumsum(w[o]) - 0.5 * w[o]
        lo, median, hi = np.interp([0.1, 0.5, 0.9], wq, x[o])
    return (len(x), np.dot(w, x > 0), np.dot(w, x), median, lo, hi)


def describe_trade(values, weights):
    ok = np.isfinite(values[:, 0])
    x, w = values[ok], weights[ok]
    if not len(x):
        return (0,) + (np.nan,) * 7
    w = w / w.sum()
    r, net, mae, mfe = x.T

    def conditional(z, a):
        return np.average(z[a], weights=w[a]) if a.any() else np.nan

    return (
        len(x),
        np.dot(w, r > 0),
        np.dot(w, r),
        conditional(net, np.isfinite(net)),
        conditional(r, r > 0),
        conditional(r, r < 0),
        np.dot(w, mae),
        np.dot(w, mfe),
    )


def combine(parts, ndim=1):
    active = [p for p in parts if len(p)]
    if not active:
        return (np.empty((0, 4)) if ndim == 2 else np.empty(0), np.empty(0))
    if len(active) == 1:
        return active[0], np.ones(len(active[0]))
    return np.concatenate(active), np.concatenate(
        [np.full(len(p), 1 / len(p)) for p in active]
    )


def pack(series):
    # Numerical precision applies only to descriptive CSV reporting. All
    # selection and bootstrap operations use float64 before presentation.
    return " ".join("" if not np.isfinite(x) else f"{x:.8g}" for x in series)


def primary_summary(tapes, signal, direction, fold, inference_cache):
    parts, placebo, by_asset = [], [], []
    for t in tapes:
        key = (t.asset, t.tf, signal, direction, fold)
        if key not in inference_cache:
            inference_cache[key] = inference(t, signal, direction, fold)
        ix, draws, expect = inference_cache[key]
        if len(ix):
            v = t.signed[direction]["trade"][PRIMARY][ix]
            parts.append(v)
            placebo.append(draws)
            by_asset.append((t.dates[ix], (v[:, 0] - expect) / len(ix)))
    raw = describe_trade(*combine(parts, 2))
    rdict = dict(zip(TSTAT, raw))
    obs = rdict["mean"]
    sims = np.mean(placebo, axis=0) if placebo else None
    # Make ties robust to floating point summation-order differences.
    bands = np.quantile(sims, [0.05, 0.95]) if sims is not None else (np.nan, np.nan)
    p = (
        (1 + np.count_nonzero(sims >= obs - 1e-12)) / (DRAWS + 1)
        if sims is not None and rdict["n"] >= 30
        else np.nan
    )
    excess = np.mean([e.sum() for _, e in by_asset]) if by_asset else np.nan
    rdict.update(p=p, p05=bands[0], p95=bands[1], matched=obs - excess, excess=excess)
    return rdict, by_asset


def supplemental(tapes, signal, direction, fold, meta, drift_cache):
    parts_fw, parts_trade, parts_drift = {}, {}, {}
    hold = 10 if tapes[0].tf == "D" else 6
    for t in tapes:
        a, b = t.stage[fold]
        idx = separated(np.flatnonzero(t.flags[signal][a:b] == direction) + a, 5)
        data = t.signed[direction]
        for name, x in data["fw"].items():
            h = int(name[1:])
            ix = idx[idx + h < b]
            sample = x[ix]
            if meta.get("scaled"):
                sample = sample * data["scale"][ix]
            sample = sample[np.isfinite(sample)]
            parts_fw.setdefault(name, []).append(sample)
            # Unconditional samples share the direction, fold, forward horizon,
            # scaling and asset composition of the corresponding conditional row.
            if len(sample):
                parts_drift.setdefault(name, []).append(t)
        for name, x in data["trade"].items():
            if name.startswith("bar") and not meta["bar_pattern"]:
                continue
            ix = idx[idx + hold < b]
            sample = x[ix]
            parts_trade.setdefault(name, []).append(sample[np.isfinite(sample[:, 0])])
    result = {}
    for name, x in parts_fw.items():
        result[fold + "_" + name] = pack(describe_forward(*combine(x)))
        bases = parts_drift.get(name, [])
        drift_key = (
            fold,
            direction,
            name,
            bool(meta.get("scaled")),
            tuple(t.asset for t in bases),
        )
        if drift_key not in drift_cache:
            baseline_parts = []
            for t in bases:
                a, b = t.stage[fold]
                data = t.signed[direction]
                end = max(a, b - int(name[1:]))
                baseline = data["fw"][name][a:end]
                if meta.get("scaled"):
                    baseline = baseline * data["scale"][a:end]
                baseline_parts.append(baseline[np.isfinite(baseline)])
            v, w = combine(baseline_parts)
            drift_cache[drift_key] = pack((np.average(v, weights=w),)) if len(v) else ""
        result[fold + "_drift_" + name] = drift_cache[drift_key]
    for name, x in parts_trade.items():
        result[fold + "_" + name] = pack(describe_trade(*combine(x, 2)))
    return result


def family_rc(class_rows, contributions):
    # Group members by family, with daily and weekly outcomes on the very same
    # weekly bootstrap draws. Zero represents the no-edge benchmark.
    by_family = {}
    for row in class_rows:
        if row["is_n"] >= 30:
            k = (row["timeframe"], row["signal"], row["direction"])
            seq = contributions.get(k)
            if seq:
                by_family.setdefault(row["family"], []).append(seq)
    calendar = pd.date_range("2000-01-07", "2014-12-26", freq="W-FRI").union(
        pd.DatetimeIndex(["2015-01-02"])
    )
    n = len(calendar)
    result = {}
    for family, rules in by_family.items():
        table = np.zeros((n, len(rules)))
        for j, parts in enumerate(rules):
            for dates, ret in parts:
                weeks = dates.to_period("W-FRI").end_time.normalize()
                ix = calendar.get_indexer(weeks)
                if (ix < 0).any():
                    raise ValueError("Bootstrap timestamp out of IS range")
                np.add.at(table[:, j], ix, ret / len(parts))
        original = table.sum(axis=0)
        benchmark = max(0.0, float(original.max()))
        rng = stable_rng("rc", class_rows[0]["asset_class"], family)
        # Draw counts enable a single matrix multiply while preserving the exact
        # shared stationary bootstrap calendar across candidate signals.
        counts = np.zeros((DRAWS, n))
        pos = rng.integers(0, n, DRAWS)
        rows = np.arange(DRAWS)
        for step in range(n):
            if step:
                reset = rng.random(DRAWS) < 1 / 8
                pos = np.where(reset, rng.integers(0, n, DRAWS), (pos + 1) % n)
            counts[rows, pos] += 1
        bootstrap = counts @ table - original
        mx = np.maximum(0.0, bootstrap.max(axis=1))
        result[family] = (1 + np.count_nonzero(mx >= benchmark - 1e-12)) / (DRAWS + 1)
    return result


def rows_for_tapes(tapes, cache, pooled):
    from .signals import catalogue

    result, contrib = [], {}
    drift_cache = {}
    tf = tapes[0].tf
    group = tapes[0].group
    asset = "@" + group if pooled else tapes[0].asset
    for signal, meta in catalogue(tf).items():
        for d in enabled_directions(meta):
            direction = "long" if d > 0 else "short"
            row = {
                "asset": asset,
                "asset_class": group,
                "signal": signal,
                "family": meta["family"],
                "timeframe": tf,
                "direction": direction,
            }
            for fold in SPLITS:
                stats, by_asset = primary_summary(tapes, signal, d, fold, cache)
                row.update({fold + "_" + k: v for k, v in stats.items()})
                if pooled and fold == "is":
                    contrib[(tf, signal, direction)] = by_asset
                row.update(supplemental(tapes, signal, d, fold, meta, drift_cache))
            result.append(row)
    return result, contrib


def read_bars(bars_dir, info):
    path = bars_dir / (info["asset"] + ".csv")
    df = pd.read_csv(path, parse_dates=["date"]).set_index("date").sort_index()
    df.attrs.update(asset=info["asset"], asset_class=info["asset_class"])
    if not df.index.is_unique:
        raise ValueError("Duplicate session dates: " + info["asset"])
    last = info.get("last_week")
    if not last or pd.isna(last):
        raise ValueError("Missing completed week cutoff: " + info["asset"])
    from .data import weekly_bars

    return [("D", df), ("W", weekly_bars(df, last))]


def group_task(args):
    group, items, bars_dir, work = args
    out = Path(work)
    all_rows, all_pool, all_contrib = [], [], {}
    for tf in ("D", "W"):
        cache = {}
        tapes = []
        for info in items:
            for name, bars in read_bars(bars_dir, info):
                if name == tf:
                    t = tape(info["asset"], group, tf, bars)
                    asset_rows, _ = rows_for_tapes([t], cache, False)
                    all_rows.extend(asset_rows)
                    if not (group == "Rates" and info["asset"] == "TLT"):
                        tapes.append(t)
        if tapes:
            aggregate, contrib = rows_for_tapes(tapes, cache, True)
            all_pool.extend(aggregate)
            all_contrib.update(contrib)
    all_rows.extend(all_pool)
    family_ps = family_rc(all_pool, all_contrib) if all_pool else {}
    for row in all_rows:
        row["rc_p"] = (
            np.nan if row["asset"] == "TLT" else family_ps.get(row["family"], np.nan)
        )
    dest = out / (group.replace("/", "-") + ".pickle")
    dest.write_bytes(pickle.dumps(all_rows, protocol=5))
    return str(dest)


def adjust(rows):
    tested = [r for r in rows if np.isfinite(r["is_p"])]
    tested.sort(key=lambda r: r["is_p"])
    size = len(tested)
    acc = 1
    for i in reversed(range(size)):
        r = tested[i]
        acc = min(acc, r["is_p"] * size / (i + 1))
        r["q"] = acc
    for r in rows:
        q = r.setdefault("q", np.nan)
        positive = r["is_mean"] > 0 and r["oos_mean"] > 0
        if (
            positive
            and q < 0.1
            and r["oos_n"] >= 30
            and r["oos_net"] > 0
            and r["oos_mean"] > r["oos_p95"]
        ):
            r["label"] = "PASS"
        elif positive and ((q < 0.1 and 0 < r["oos_n"] < 30) or 0.1 <= q < 0.2):
            r["label"] = "WATCH"
        else:
            r["label"] = "NO EDGE"


def save_results(rows, out):
    adjust(rows)
    df = pd.DataFrame(rows).sort_values(
        ["asset_class", "asset", "timeframe", "signal", "direction"], kind="stable"
    )
    out.mkdir(exist_ok=True, parents=True)
    (out / "technicals").mkdir(exist_ok=True)
    cols = [
        "asset",
        "asset_class",
        "signal",
        "family",
        "timeframe",
        "direction",
        "is_n",
        "is_hit",
        "is_mean",
        "q",
        "oos_n",
        "oos_hit",
        "oos_mean",
        "label",
        "rc_p",
        "oos_net",
    ]
    df.to_csv(
        out / "cells.csv",
        index=False,
        columns=cols + sorted(set(df.columns) - set(cols)),
        float_format="%.8g",
    )
    df[cols].to_csv(
        out / "technicals" / "base_rates.csv", index=False, float_format="%.8g"
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--coverage", type=Path, required=True)
    p.add_argument("--bars", type=Path, required=True)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--out", type=Path, default=Path("."))
    p.add_argument("--root", type=Path, default=Path("."))
    p.add_argument("--jobs", type=int, default=3)
    args = p.parse_args()
    verify_freeze(args.root)
    args.work.mkdir(parents=True, exist_ok=True)
    coverage = pd.read_csv(args.coverage)
    if "bar_type" in coverage:
        coverage = coverage[coverage["bar_type"].eq("ohlc")]
    active = coverage[
        (coverage.rows.fillna(0) > 0)
        & coverage.asset.map(lambda x: (args.bars / (x + ".csv")).is_file())
    ]
    active = active.sort_values(["asset_class", "asset"], kind="stable")
    tasks = [
        (key, subset.to_dict("records"), args.bars, args.work)
        for key, subset in active.groupby("asset_class", sort=True)
    ]
    if not tasks:
        raise ValueError("No eligible input tape")
    if args.jobs > 1:
        with mp.get_context("fork").Pool(args.jobs) as pool:
            shards = list(pool.imap_unordered(group_task, tasks))
    else:
        shards = [group_task(t) for t in tasks]
    rows = []
    for shard in sorted(shards):
        rows.extend(pickle.loads(Path(shard).read_bytes()))
    save_results(rows, args.out)


if __name__ == "__main__":
    main()
