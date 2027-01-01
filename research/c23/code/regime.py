"""C23 addendum 8. Align each historical regime to the close at entry.

Settlement is a five-close condition computed *before* carrying as of a
market close. Value, mean and source date are the last known source print.
Regime filters are descriptive. See evidence_sources.md for cutoffs and
retrospective method limitations of the basket and volatility indices.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

if __package__:
    from .regime_data import inputs
else:
    from regime_data import inputs

ROOT = Path(__file__).resolve().parents[1]
WORK = Path(os.environ.get("C23_WORK", "/workspace/scratch/c23")).resolve()
ASOF = "2026-12-24"
KEYS = ("vix", "dollar", "dxy", "curve_level", "curve_slope")
NAMES = dict(vix="VIX", dollar="dollar", dxy="DXY", curve_level="curve", curve_slope="curve")
COLUMNS = (("date",) + KEYS + tuple(k+"_date" for k in KEYS) +
           tuple(k+"_source" for k in KEYS) + ("curve_base_date",))
MAX_AGE = np.timedelta64(4, "D")
EPS = 1e-10


def _days(frame):
    days = frame.date.to_numpy("datetime64[D]")
    if np.isnat(days).any() or np.any(days[1:] <= days[:-1]):
        raise ValueError("Expected unique ordered market sessions")
    return days


def _settled(x, source):
    """Last five closes must each clear their own inclusive rolling mean."""
    average = x.rolling(50).mean()
    gap = x-average
    side = pd.Series(np.sign(np.where(gap.abs() <= EPS, 0., gap)), index=x.index)
    score = side.rolling(5).sum()
    state = np.select([score == 5, score == -5, score.notna()],
                      ["above", "below", "just crossed"], default="")
    return pd.DataFrame(dict(value=x, average=average, state=state, source=source))


def _curve(x, source):
    change = x.diff(63)
    level = np.select([x < 0, x <= 50], ["inverted", "flat"], default="steep")
    slope = np.select([change > EPS, change < -EPS, change.notna()],
                      ["steeper", "flatter", "flat"], default="")
    tags = pd.DataFrame(dict(value=x, average=np.nan, state=level, source=source))
    base = x.index.to_series().shift(63).dt.strftime("%Y-%m-%d").fillna("")
    rates = pd.DataFrame(dict(value=change, average=np.nan, state=slope, source=source,
                              base_date=base, baseline=x.shift(63)))
    return tags, rates


def _tapes(data, audit=False):
    """Use native source calendars. Do not mix VXO and VIX in a mean."""
    x = data["VIXCLS"]
    volatility = _settled(x, np.select(
        [x.index < "2003-09-22", x.index <= data["VIXCLS_end"]],
        ["VIXCLS (backcast)", "VIXCLS"], default="Yahoo ^VIX"))
    old = _settled(data["VXOCLS"], "VXOCLS (VXO backcast)")
    basket = _settled(data["basket"], "our dollar basket")
    dxy = _settled(data["DXY"], "Yahoo DX-Y.NYB")
    x = data["T10Y2Y"]
    level, slope = _curve(x, np.where(x.index <= data["T10Y2Y_end"], "T10Y2Y", "Treasury 10Y less 2Y"))
    if audit:
        _comparison(old, volatility, basket, dxy)
    tapes = dict(vix=pd.concat([old.loc[:"1989-12-31"], volatility.loc["1990-01-01":]]),
                 dollar=basket, dxy=dxy, curve_level=level, curve_slope=slope)
    for tape in tapes.values():
        tape["stamp"] = tape.index.strftime("%Y-%m-%d")
    return tapes


def _comparison(vxo, vix, basket, dxy):
    """Same observation dates only. Count all tags, then the both-settled subset."""
    comparisons = []
    for x, y, a, b in [(vxo, vix, "VXO", "VIX"), (basket, dxy, "our dollar basket", "DXY")]:
        both = pd.concat([x.state.rename(a), y.state.rename(b)], axis=1, join="inner")
        both = both.loc[(both[a] != "") & (both[b] != "")]
        same = both[a].eq(both[b])
        settled = both[a].isin(["above", "below"]) & both[b].isin(["above", "below"])
        for label in ("all", "since_1999", "since_2000"):
            use = np.ones(len(both), bool) if label == "all" else both.index.year >= int(label[-4:])
            valid = both.index[use]
            if not len(valid):
                continue
            n = int((settled & use).sum())
            agree = int((same & settled & use).sum())
            comparisons.append(dict(
                series=a, comparison=b, period=label, start=valid[0].date(), end=valid[-1].date(),
                common=len(valid), same_tag=int((same & use).sum()), settled_both=n,
                same_side=agree, different_side=n-agree, agreement_pct=round(100*agree/n, 4) if n else None))
        if b == "DXY":
            diff = both.assign(both_settled=settled).loc[~same]
            diff.to_csv(ROOT / "dollar_differences.csv", index_label="date")
    pd.DataFrame(comparisons).to_csv(ROOT / "regime_overlap.csv", index=False)


def _align(market, days, clocks, tapes):
    """Join at the market's own cut. DXY and basket use the same cutoff."""
    result = {"date": days.astype(str)}
    for key in COLUMNS[1:]:
        result[key] = np.full(len(days), "", dtype=object)
    for key, tape in tapes.items():
        if tape.empty:
            continue
        same = np.zeros(len(days), bool)
        if key == "vix":
            same |= (market == "VIX") | (clocks == "FX")
        elif key.startswith("curve"):
            same |= market == "US2Y10Y"
        source_days = tape.index.to_numpy("datetime64[D]")
        cutoff = days - (~same).astype("timedelta64[D]")
        pos = source_days.searchsorted(cutoff, side="right")-1
        states = tape.state.to_numpy()
        valid = (pos >= 0) & (days-source_days[pos] <= MAX_AGE) & (states[pos] != "")
        selected = pos[valid]
        if np.any(source_days[selected] > cutoff[valid]):
            raise AssertionError("Source day after cutoff")
        result[key][valid] = states[selected]
        result[key+"_date"][valid] = tape.stamp.to_numpy()[selected]
        result[key+"_source"][valid] = tape.source.to_numpy()[selected]
        if key == "curve_slope":
            result["curve_base_date"][valid] = tape.base_date.to_numpy()[selected]
    return pd.DataFrame(result, columns=COLUMNS)


def _snapshot(key, tape, date):
    """As of the completed US publication day. No stale values as current."""
    if date not in tape.index or not tape.at[pd.Timestamp(date), "state"]:
        return dict(value=None, average=None, date=None, source=None,
                    state=f"no {NAMES[key]} reading")
    row = tape.loc[date]
    reading = dict(value=round(float(row.value), 5), average=None, date=date,
                   state=row.state, source=row.source)
    if key.startswith("curve"):
        reading["unit"] = "bp"
        if key == "curve_slope":
            reading.update(base_date=row.base_date, baseline=round(float(row.baseline), 5))
    else:
        reading.update(average=round(float(row.average), 5), window=50, consecutive_required=5)
    return reading


def build_regimes(frames, meta):
    """Write all rows to scratch and return aligned frames plus EOD snapshot."""
    if WORK.is_relative_to(ROOT.parents[1]):
        raise ValueError("Use an external scratch directory for regime tapes")
    if meta.at["US2Y10Y", "unit"] != "bp":
        raise ValueError("Curve must be 10Y less 2Y in basis points")
    folder = WORK / "regimes"
    folder.mkdir(parents=True, exist_ok=True)
    tapes = _tapes(inputs(frames, meta), audit=True)
    current = {key: _snapshot(key, tape, ASOF) for key, tape in tapes.items()}
    current["vix"]["desk_date_check"] = _snapshot("vix", tapes["vix"], "2026-12-23")
    views = {}
    for market, frame in frames.items():
        days = _days(frame)
        clocks = frame.clock.to_numpy()
        if not np.isin(clocks, ["ASIA", "EUROPE", "US", "FX"]).all():
            raise ValueError("Unknown market closing clock")
        if np.any(days > np.datetime64(ASOF)):
            raise ValueError("Market tape crosses the replay date")
        if not market.isidentifier():
            raise ValueError("Invalid market ID")
        result = _align(market, days, clocks, tapes)
        views[market] = result
        result.to_csv(folder / f"{market}.csv", index=False)
    (folder / "current.json").write_text(json.dumps(current, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    return views, current


if __name__ == "__main__":
    manifest = pd.read_csv(ROOT / "data_sources.csv").set_index("market")
    frames = {m: pd.read_csv(WORK / "bars" / f"{m}.csv", parse_dates=["date"])
              for m, row in manifest.iterrows() if row.status in ("use", "range_only")}
    build_regimes(frames, manifest)
