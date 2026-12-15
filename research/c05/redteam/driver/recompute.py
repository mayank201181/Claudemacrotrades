"""Recompute the divergence board independently on the E1 public-input panel.

Run in an assembled E5 checkout with PYTHONPATH=. after the offline combined
release replay. Arguments are CACHE (including tl1-fixed-v2), validated REPLAY
output, and SNAPSHOTS containing drivers-data. No HTTP or outbound writes.
"""

from __future__ import annotations

import argparse
from collections import Counter
import datetime as dt
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import linalg

from scripts.freshness import is_session, symbol_calendar
from scripts.trendlabels import divergence as e5
from scripts.trendlabels import ta_metrics, ta_sources


def replay(cache, release, snapshots):
    doc = json.loads((release / "trend-data/ta_summary.json").read_text())
    pinned = json.loads((cache / "tl1-fixed-v2/labels.json").read_text())
    bars = {}
    for row in pinned["rows"]:
        f = pd.read_csv(
            cache / "tl1-fixed-v2" / (row["asset"] + ".csv"),
            index_col="date",
            parse_dates=True,
            float_precision="round_trip",
        )
        bars[row["asset"]] = ta_metrics.tl_bars(f)
    panels = ta_sources.histories(release / "local", doc["as_of"], set(bars), live=False)
    frames, groups, _ = ta_sources.canonical(panels, bars, pinned)
    for p in (cache / "divergence").glob("*.csv"):
        frames[p.stem] = pd.read_csv(p, index_col="date", parse_dates=True)
    if (cache / "ratios").exists():
        # Recreate the same-date cross-market spreads from cached responses.
        from scripts.trendlabels import ratio_rows

        by_url = {
            json.loads(p.with_suffix(".json").read_bytes())["url"]: p.read_bytes()
            for p in (cache / "ratios").glob("*.bin")
        }

        def get(url):
            if url not in by_url:
                raise FileNotFoundError("No documented provider response")
            return by_url[url]

        private = dict(
            rows=[dict(r, level=bars[r["asset"]][-1][1], changes=[]) for r in pinned["rows"]],
            errors={},
            n_assets=len(bars),
        )
        ratio_rows.add_ratios(private, frames, groups, doc["as_of"], read=get)
    drivers = json.loads((snapshots / "drivers-data/drivers.json").read_bytes())
    lag = {r["asset"]: r["sessions_behind"] for r in doc["rows"]}
    d = e5.build_divergence(frames, groups, doc["as_of"], drivers=drivers, behind=lag)
    return doc, drivers, frames, groups, d


def prev(day, cal):
    p = day - dt.timedelta(days=1)
    while not is_session(cal, p):
        p -= dt.timedelta(days=1)
    return p


def data_for(asset, cls, entry, day, frames):
    # Address the primitive observations directly, including available
    # signed differential legs and the lagged New York close for local indices.
    frame = frames[asset].loc[:day]
    target = frame.close
    tags = entry["drivers"]
    factors = []
    us = asset in {"SPX", "NDX", "RTY", "EWZ"}
    equity = cls == "equities"
    aliases = {"US2Y": "UST2Y", "DIFF_JPY": "US_JP_2Y"}
    for driver in tags:
        if driver == "DIFF_EUR":
            s = frames["UST2Y"].close - frames["EU2Y"].close
        else:
            s = frames[aliases.get(driver, driver)].close
        use_prev = equity and (not us or driver not in {"US2Y", "UST10Y", "SPX", "NDX", "SOX"})
        if use_prev:
            cal = symbol_calendar("US10Y" if driver == "UST10Y" else driver, "drivers")
            obs = pd.DatetimeIndex([prev(t, cal) for t in target.index.date])
        else:
            obs = target.index
        assert entry["driver_dates"][driver] == obs[-1].date().isoformat(), asset
        factors.append(s.reindex(obs).set_axis(target.index).rename(driver))
    levels = pd.concat([target.rename("y"), *factors], axis=1).dropna()
    cal = (
        symbol_calendar({"AS51": "ASX200", "NKY": "N225", "TWSE": "TAIEX"}.get(asset, asset), "technicals")
    )
    dates = target.index.date
    discontinuity = np.array([False] + [prev(t, cal) > last for last, t in zip(dates, dates[1:])])
    steps = target.index.get_indexer(levels.index)
    skipped = discontinuity.cumsum()[steps]
    x = levels.values
    daily = np.diff(x, axis=0)
    for j, field in enumerate(levels.columns):
        if field not in {"US2Y", "UST10Y", "DIFF_EUR", "DIFF_JPY", "VIX"}:
            daily[:, j] *= 100 / x[:-1, j]
    # The mean of twenty native true ranges, without using an end-price ATR shortcut.
    valid = frame[["high", "low"]].notna().all(axis=1)
    high = frame.high.where(valid, target)
    low = frame.low.where(valid, target)
    ranges = np.maximum(high.iloc[-20:].values, target.iloc[-21:-1].values)
    ranges -= np.minimum(low.iloc[-20:].values, target.iloc[-21:-1].values)
    return x[:, 0], daily, levels.index, len(target), steps, skipped, np.mean(ranges)


def check(asset, cls, record, d, frames, published, comparison):
    h = int(d[0])
    item = record[d]
    prices, changes, days, count, pos, missing, atr = data_for(
        asset, cls, item, record["last_bar_date"], frames
    )
    last = len(prices) - 1
    stop = last - h
    assert days[stop].date().isoformat() == item["fit_to"]
    assert pos[last] - pos[stop] == h and missing[last] == missing[stop]
    assert pos[last] == count - 1
    ref = []
    for i in range(stop + 1):
        # q is the terminal observation of a historical h-session move.
        if i < 60 + h or pos[i] < count - h - 504 or pos[i] - pos[i - h] != h or missing[i] != missing[i - h]:
            continue
        mid = i - h
        fit = changes[mid - 60 : mid]
        fit = fit - fit.mean(axis=0)
        b, _, rank, _ = linalg.lstsq(fit[:, 1:], fit[:, 0], lapack_driver="gelsy")
        if rank < len(b):
            continue
        net = np.dot(prices[mid:i], changes[mid:i, 1:] @ b) / prices[mid]
        residual = 100 * (prices[i] - prices[mid]) / prices[mid] - net
        ref.append(residual)
    fit = changes[stop - 60 : stop]
    fit = fit - fit.mean(axis=0)
    b = linalg.lstsq(fit[:, 1:], fit[:, 0], lapack_driver="gelsy")[0]
    if item["beta_source"] == "drivers-data":
        model = next(r["model"] for r in published["targets"] if r["key"] == asset)
        b = np.array(
            [v["beta"] for v in model["parts"]]
            if model["to"] == item["fit_to"]
            else model["prior_fits"][item["fit_to"]]
        )
    assert len(ref) == item["n"], (asset, d, len(ref), item["n"])
    contribution = b * (prices[stop:last] @ changes[stop:last, 1:]) / prices[stop]
    actual = 100 * (prices[last] - prices[stop]) / prices[stop]
    residual = actual - sum(contribution)
    values = dict(
        actual_pct=actual,
        implied_pct=sum(contribution),
        residual_pct=residual,
        residual_atr=residual * prices[stop] / (100 * atr),
        mean_pct=np.mean(ref),
        sigma_pct=np.std(ref, ddof=1),
    )
    if len(ref) >= 60 and values["sigma_pct"] > 1e-8:
        z = (residual - values["mean_pct"]) / values["sigma_pct"]
        values["z"] = z
        assert item["flag"] == bool(abs(z) > 2)
    else:
        assert item["z"] is item["flag"] is None
    for k, v in values.items():
        comparison[k] = max(comparison[k], abs(float(v) - item[k]))
    for k, v in zip(item["drivers"], contribution, strict=True):
        comparison["attribution_pct"] = max(
            comparison["attribution_pct"], abs(float(v) - item["contributions_pct"][k])
        )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("cache", "replay", "snapshots"):
        p.add_argument(key, type=Path)
    a = p.parse_args()
    doc, drivers, frames, classes, records = replay(a.cache, a.replay, a.snapshots)
    # Match the actual wire fields, including suppressions applied by the E1
    # assembler. No local target acquires a later New York driver by accident.
    rows = {r["asset"]: r for r in doc["rows"]}
    target_classes = {"g10_fx", "asia_fx", "em_fx", "equities", "volatility"}
    assert {k for k, r in rows.items() if r["cls"] in target_classes} == set(records)
    assert {k for k, r in rows.items() if r["divergence"] is not None} == set(records)
    status = Counter()
    masked = Counter()
    windows = Counter()
    signs = Counter()
    sources = Counter()
    error = Counter()
    for asset, record in records.items():
        row = rows[asset]
        effective = row["divergence"]
        assert effective["as_of"] == row["as_of"] == doc["as_of"]
        thin = (row.get("bar_note") or "").startswith("thin FX,")
        if thin or row["last_bar_date"] != record["last_bar_date"]:
            code = "thin_close" if thin else "clock_mismatch"
            assert effective == dict(record, status=code, flag=None, **{"1d": None, "5d": None})
            masked[code] += sum(record[k] is not None for k in ("1d", "5d"))
        else:
            assert effective == record, asset
        status[effective["status"]] += 1
        flags = [effective[k] and effective[k]["flag"] for k in ("1d", "5d")]
        assert effective["flag"] is (True if any(flags) else None if None in flags else False)
        if record["sessions_behind"] != 0:
            assert record["flag"] is None and record["1d"] is record["5d"] is None
        for d in ("1d", "5d"):
            if record[d] is None:
                continue
            if effective[d] is not None:
                windows[d] += 1
                signs["positive" if effective[d]["residual_atr"] > 0 else "nonpositive"] += 1
            sources[record[d]["beta_source"]] += 1
            check(asset, classes[asset], record, d, frames, drivers, error)
    assert len(signs) == 2
    assert sum(sources.values()) == sum(windows.values()) + sum(masked.values())
    assert sum(windows.values()) > 30
    for field, v in error.items():
        assert v <= (5.01e-5 if field in ("residual_atr", "z") else 5.01e-6), field
    print(
        json.dumps(
            dict(
                as_of=doc["as_of"],
                drivers_built=drivers["built_at"],
                n=len(records),
                statuses=status,
                tested_sources=sources,
                published_horizons=windows,
                both_directions=len(signs) == 2,
                masked_horizons=masked,
                field_error=error,
            ),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
