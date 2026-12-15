"""Independent public-data check. No raw levels go into Git or logs.

From the repo root run
PYTHONPATH=. python tests/c05_divergence_spot.py CACHE_DIR RELEASE_DIR [--fetch-sox]
CACHE_DIR contains tl1/ and tech/ CSV files from research/c05. RELEASE_DIR
contains the corresponding trend-data, technicals-data and drivers-data trees.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import statistics

import numpy as np
import pandas as pd

from scripts.freshness import prior_close, symbol_calendar
from drivers_live import build
from scripts.trendlabels.divergence import build_divergence, extra_driver_frames

ALIAS = {"N225": "NKY", "ASX200": "AS51", "TAIEX": "TWSE", "US2Y": "UST2Y", "US10Y": "UST10Y"}


def verify(frames, asset, row, h, drivers, errors):
    """Use explicit windows, wealth ratios, normal equations and scalar standard deviation."""
    rec = row[f"{h}d"]
    day = row["last_bar_date"]
    raw = frames[asset].loc[:day]
    target = raw["close"]
    dates = target.index
    aligned = pd.DataFrame({"y": target})
    for key in rec["drivers"]:
        source = ALIAS.get(key, key)
        if key == "DIFF_EUR":
            series = frames["UST2Y"]["close"] - frames["EU2Y"]["close"]
        elif key == "DIFF_JPY":
            series = frames["US_JP_2Y"]["close"]
        else:
            series = frames[source]["close"]
        early = asset == "NKY" or asset in ("SPX", "NDX") and key in ("VIX", "DXY", "BRENT", "WTI")
        if early:
            market = symbol_calendar("US10Y" if key == "UST10Y" else key, "drivers")
            source_days = pd.DatetimeIndex([prior_close(t, market, "daily") for t in dates.date])
            assert source_days[-1] < dates[-1]
        else:
            source_days = dates
        assert rec["driver_dates"][key] == source_days[-1].date().isoformat()
        aligned[key] = series.reindex(source_days).values
    aligned = aligned.dropna()
    t = aligned.index
    pos = dates.get_indexer(t)
    assert t[-1] == dates[-1] and t[-h-1].date().isoformat() == rec["fit_to"]
    close = aligned["y"].to_numpy()
    y = np.diff(close) / close[:-1] * 100
    x = []
    for key in rec["drivers"]:
        v = aligned[key].to_numpy()
        additive = key in ("US2Y", "UST10Y", "VIX", "DIFF_EUR", "DIFF_JPY")
        x.append(np.diff(v) if additive else np.diff(v) / v[:-1] * 100)
    x = np.column_stack(x)
    # Match the instrument's native holiday set (including the INR market).
    cal = symbol_calendar("N225" if asset == "NKY" else asset, "technicals")
    gaps = np.array([u > v for u, v in zip([prior_close(t, cal, "daily") for t in dates.date[1:]], dates.date[:-1])])
    history = []
    for end in range(h + 60, len(t)):
        base = end - h
        if pos[end] < len(dates) - h - 504 or pos[end] - pos[base] != h or gaps[pos[base]:pos[end]].any():
            continue
        if end == len(t)-1 and rec["beta_source"] == "drivers-data":
            source = next(v["model"] for v in drivers["targets"] if v["key"] == asset)
            assert source["drivers"] == rec["drivers"]
            b = ([v["beta"] for v in source["parts"]] if source["to"] == rec["fit_to"]
                 else source["prior_fits"][rec["fit_to"]])
        else:
            a = x[base-60:base]
            a = a - a.mean(axis=0)
            v = y[base-60:base]
            b = np.linalg.solve(a.T @ a, a.T @ (v - v.mean()))
        actual = (close[end] / close[base] - 1) * 100
        parts = b * (close[base:end] @ x[base:end]) / close[base]
        implied = sum(parts)
        resid = actual - implied
        if pos[end] < len(dates) - h:
            history.append(resid)
    assert len(history) == rec["n"], (asset, h, len(history), rec["n"], cal)
    mean, sigma = statistics.mean(history), statistics.stdev(history)
    z = (resid - mean) / sigma
    assert rec["flag"] == bool(abs(z) > 2)
    atr = statistics.mean(
        max(bar.high, prev) - min(bar.low, prev) if pd.notna(bar.high) and pd.notna(bar.low)
        else abs(bar.close - prev)
        for bar, prev in zip(raw.tail(20).itertuples(), target.iloc[-21:-1], strict=True)
    )
    values = dict(actual_pct=actual, implied_pct=implied, residual_pct=resid,
                  residual_atr=resid * close[-h-1] / 100 / atr, z=z, mean_pct=mean, sigma_pct=sigma)
    for key, value in values.items():
        errors[key] = max(errors[key], abs(value - rec[key]))
    for key, part in zip(rec["drivers"], parts, strict=True):
        errors["contributions_pct"] = max(errors["contributions_pct"], abs(part - rec["contributions_pct"][key]))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cache", type=Path)
    ap.add_argument("release", type=Path)
    ap.add_argument("--fetch-sox", action="store_true")
    args = ap.parse_args()
    drivers = json.loads((args.release / "drivers-data/drivers.json").read_text())
    now = json.loads((args.release / "trend-data/labels.json").read_text())["generated_utc"]
    tech = json.loads((args.release / "technicals-data/index.json").read_text())
    cls = {"FX G10": "g10_fx", "FX Asia/EM": "asia_fx", "Indices": "equities"}
    groups = {ALIAS.get(t["id"], t["id"]): "volatility" if t["instrumentType"] == "volatility_index"
              else cls.get(t["group"], "other") for t in tech["assets"] if t["id"] != "EWZ"}
    frames = {}
    for folder in ("tech", "tl1"):
        for path in sorted((args.cache / folder).glob("*.csv")):
            frame = pd.read_csv(path, parse_dates=["date"], index_col="date")
            if folder == "tl1" and path.stem.startswith("UST"):
                frame *= 100  # Treasury par percent -> bp
            frames[ALIAS.get(path.stem, path.stem)] = frame
    sox = args.cache / "divergence/SOX.csv"
    if sox.is_file():
        frames["SOX"] = pd.read_csv(sox, parse_dates=["date"], index_col="date")
    elif args.fetch_sox:
        if sox.resolve().is_relative_to(Path.cwd().resolve()):
            ap.error("Keep the raw cache outside the checkout")
        frames.update(extra_driver_frames(now, frames))
        if "SOX" in frames:
            sox.parent.mkdir(parents=True, exist_ok=True)
            frames["SOX"].to_csv(sox)
    result = build_divergence(frames, groups, now, drivers)
    # Check new pre-move slope fields against a public hourly-FX replay,
    # independently of what the corresponding Drivers release already contains.
    levels = {k: frames[ALIAS.get(k, k)]["close"] for k in ("GBPUSD", "US2Y", "SPX", "BRENT")}
    kinds = {k: "bp" if k == "US2Y" else "px" for k in levels}
    ch = build.aligned(levels, kinds, list(levels))
    replay = build.prior_fits(ch)
    assert replay, "No all-hourly pre-window fit in the real sample"
    for day, slopes in replay.items():
        observations = ch.loc[:day].tail(60).to_numpy()
        x = observations - observations.mean(axis=0)
        expected = np.linalg.solve(x[:, 1:].T @ x[:, 1:], x[:, 1:].T @ x[:, 0])
        np.testing.assert_allclose(slopes, expected, rtol=0, atol=5.1e-9)
    counts = Counter(r["status"] for r in result.values())
    sources = Counter()
    errors = defaultdict(float)
    for asset, row in result.items():
        if row["sessions_behind"] != 0:
            assert row["flag"] is None
        if asset in ("GBPUSD", "EURUSD", "USDJPY", "USDCAD", "AUDJPY", "USDINR", "NDX", "NKY", "SPX"):
            if row["status"] == "ok":
                for h in (1, 5):
                    verify(frames, asset, row, h, drivers, errors)
                    sources[row[f"{h}d"]["beta_source"]] += 1
    assert sum(sources.values()) >= 6, "Need three assets and both horizons for a useful live check"
    for key, value in errors.items():
        assert value <= (5.1e-5 if key in ("residual_atr", "z") else 5.1e-6), (key, value)
    print(json.dumps(dict(as_of=now, coverage=counts, checked_horizons=sources,
                          replayed_prior_fits=len(replay), max_abs_diff=errors),
                     indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
