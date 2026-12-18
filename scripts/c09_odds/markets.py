"""C09 panels_b and the two 63-session joint predictors. Levels stay in memory."""
from __future__ import annotations

from datetime import date
from math import floor
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

import exchange_calendars as xc
import numpy as np
import pandas as pd

TICKERS = {"SPX": "^GSPC", "DXY": "DX-Y.NYB", "NDX": "^NDX", "RUT": "^RUT", "VIX": "^VIX"}
NY = ZoneInfo("America/New_York")
FLAGS = {"SPX": ("bull", "dd10", "high_rv"), "VIX": ("vix_high",), "slope_close": ("slope_pos",),
         **{k: (k + "_above_ma",) for k in ("NDX", "DXY", "RUT")}}
PHASES = ("CLI", "IP", "PMI", "EQ", "CB", "")
POLICY = {"hiking", "cutting", "pause"}
CYCLE = {name + sign for name in PHASES[:4] for sign in "+-"} | {"CB_" + k for k in POLICY} | {""}


def yahoo(result, name, day, now):
    m = result["meta"]
    if (m["symbol"] != TICKERS[name] or m["instrumentType"] != "INDEX"
            or m["dataGranularity"] != "1d"):
        raise ValueError("Wrong Yahoo symbol, instrument or interval")
    idx = pd.to_datetime(result["timestamp"], unit="s", utc=True)
    idx = idx.tz_convert(m["exchangeTimezoneName"]).tz_localize(None).normalize()
    x = pd.Series(result["indicators"]["quote"][0]["close"], index=idx, dtype=float).dropna()
    x = x[~x.index.duplicated(keep="last")].sort_index().loc["1970-01-01":str(day)]
    x = x[(x.index.weekday < 5) & np.isfinite(x) & (x > 0)]
    local = now.astimezone(NY)
    # C08 takes DX-Y.NYB on its own clock. The evening bar may be tomorrow's
    # session under today's date. Never promote that candle out of a cache.
    if name == "DXY":
        x = x[x.index.date < local.date()]
    period = m.get("currentTradingPeriod", {}).get("regular", {})
    if period.get("start") and period.get("end", 0) > now.timestamp():
        live = pd.Timestamp(period["start"], unit="s", tz="UTC").tz_convert(m["exchangeTimezoneName"])
        x = x[x.index.date != live.date()]
    if len(x) and x.index[-1].date() == local.date():
        bell = xc.get_calendar("XNYS").session_close(x.index[-1])
        if name == "VIX":
            bell += pd.Timedelta(minutes=15)
        if not bell.timestamp() <= m.get("regularMarketTime", 0) <= now.timestamp():
            x = x.iloc[:-1]
    # C08's cash reader excludes the third and later identical consecutive closes.
    return x[x.groupby(x.ne(x.shift()).cumsum()).cumcount() < 2]


def treasury(raw):
    slopes = {}
    for item in ElementTree.fromstring(raw).iterfind(".//{*}properties"):
        long, short = item.findtext("{*}BC_10YEAR"), item.findtext("{*}BC_2YEAR")
        if long and short:
            d = date.fromisoformat(item.findtext("{*}NEW_DATE")[:10])
            slopes[d] = float(long) - float(short)
    if not slopes or not np.isfinite(list(slopes.values())).all():
        raise ValueError("No valid Treasury pairs")
    return slopes


def segment(x, day):
    """Restart all running statistics after a gap longer than seven calendar days."""
    x = x.loc[:str(day)]
    gaps = np.flatnonzero(np.diff(x.index.values.astype("datetime64[D]")).astype(int) > 7)
    return x.iloc[gaps[-1] + 1:] if len(gaps) else x


def high(x):
    if len(x) < 253:
        return None
    return bool(x.iloc[-1] > x.iloc[-253:-1].quantile(.8))


def flags(prices, slopes, day):
    daily = {k: segment(prices.get(k, pd.Series(index=pd.DatetimeIndex([]), dtype=float)), day)
             for k in TICKERS}
    seen = {k: x.index[-1].date().isoformat() if len(x) else None for k, x in daily.items()}
    if seen["SPX"] != str(day):
        raise ValueError(f"No completed SPX close for {day}")
    spx = daily["SPX"]
    result = dict(seen)
    for name in ("SPX", "DXY", "RUT", "NDX"):
        x = daily[name]
        good = len(x) >= 200 and (day - x.index[-1].date()).days <= 7
        result["bull" if name == "SPX" else name + "_above_ma"] = (
            bool(x.iloc[-1] > x.iloc[-200:].mean()) if good else None)
    # Price states are strict comparisons except for the inclusive drawdown.
    result["dd10"] = bool(1 - spx.iloc[-1] / spx.max() >= .1 - 1e-12)
    rv = np.log(spx).diff().rolling(20).std(ddof=1).dropna()
    result["high_rv"] = high(rv)
    result["vix_high"] = high(daily["VIX"]) if seen["VIX"] == str(day) else None
    stamp = max((t for t in slopes if t < day), default=None)  # T+1 calendar day
    result["slope_close"] = str(stamp) if stamp else None
    result["slope_pos"] = bool(slopes[stamp] > 0) if stamp and (day - stamp).days <= 8 else None
    return result


def checked(day, row):
    """Only observation dates, ternary flags and the two context labels belong in the public cache."""
    names = set(FLAGS) | {k for keys in FLAGS.values() for k in keys} | {"prior_day_phase", "fed_phase"}
    if set(row) != names or row["SPX"] != str(day):
        raise ValueError("Invalid cached close")
    if row["fed_phase"] not in POLICY | {"unknown"} or row["prior_day_phase"] not in CYCLE:
        raise ValueError("Invalid cached context")
    for key, keys in FLAGS.items():
        if row[key] is not None:
            stamp = date.fromisoformat(row[key])
            if stamp > day or (key == "slope_close" and stamp == day):
                raise ValueError("Unpublished close in cache")
        for k in keys:
            if row[k] is not None and (not isinstance(row[k], bool) or not row[key]):
                raise ValueError("Invalid cached market state")
    return row


def keep_best(previous, row):
    """Retry the same cut without losing a better close or its associated flags on an outage."""
    if previous:
        for key, keys in FLAGS.items():
            if previous[key] and (not row[key] or previous[key] > row[key]):
                for name in (key, *keys):
                    row[name] = previous[name]
            elif previous[key] == row[key]:
                for name in keys:
                    if row[name] is None:
                        row[name] = previous[name]
        if row["fed_phase"] == "unknown":
            row["fed_phase"] = previous["fed_phase"]
        def priority(r):
            return next(i for i, name in enumerate(PHASES) if r["prior_day_phase"].startswith(name))

        if priority(previous) < priority(row):
            row["prior_day_phase"] = previous["prior_day_phase"]
    return row


def moves(frame):
    """C08 common-calendar coverage and matured percentage changes, no calendar fill."""
    if len(frame) <= 63:
        return frame.index[:0], frame.to_numpy()[:0]
    d = frame.index.values.astype("datetime64[D]")
    epoch = np.r_[0, (np.diff(d).astype(int) > 7).cumsum()]
    good = ((epoch[63:] == epoch[:-63])
            & (5 * 64 >= 4 * np.busday_count(d[:-63], d[63:] + np.timedelta64(1, "D"))))
    x = frame.to_numpy()
    return frame.index[63:][good], ((x[63:] - x[:-63]) / x[:-63] * 100)[good]


def strike(y, target):
    """Hybrid evolving._calibrate with the C09 non-rate settings."""
    levels = np.sort(y if (y >= .01).sum() >= (y <= -.01).sum() else -y)

    def rate(k):
        return (len(levels) - levels.searchsorted(k)) / len(levels)

    if rate(.01) <= target:
        return .01
    lo, hi = 0., 30.
    for _ in range(20):
        mid = (lo + hi) / 2
        p = rate(mid)
        if p > target:
            lo = mid
        else:
            hi = mid
        if abs(p - target) < .01:
            break
    return floor((hi + lo) * 5 + .5) / 10


def joint(spx, other, name, start, day):
    """Only Q17 (J) and Q19 (I). Fit the second leg through the *prior* month."""
    width = 756 if name == "DXY" else 252
    native, a = moves(spx)
    expiry, pair = moves(pd.concat([spx, other], axis=1, join="inner"))
    if len(expiry) < width:
        return {}
    result = {}
    for month in pd.period_range(start, pd.Period(day, "M") - 1, freq="M"):
        end = month.to_timestamp("M")
        prior = (month - 1).to_timestamp("M")
        n = expiry.searchsorted(end, side="right")
        train = expiry.searchsorted(prior, side="right")
        native_n = native.searchsorted(prior, side="right")
        if (n < width or min(train, native_n) < 252 or (end - expiry[n-1]).days > 7
                or (np.diff(expiry[n-width:n].values.astype("datetime64[D]")).astype(int) > 7).any()):
            continue
        k = strike(pair[:train, 1], (a[:native_n] >= 5).mean())
        x, y = pair[n-width:n].T
        ha, hb = x >= 5, y >= k
        value = ((ha & hb).mean() if name == "DXY"
                 else int(ha.sum()) * int(hb.sum()) / width**2)
        result[month] = ((month + 1).start_time.date(), value)
    return result
