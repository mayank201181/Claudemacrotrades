"""Close-to-close divergence for C05. All published moves are in the target's quote direction.

A 1d or 5d interval uses the Drivers slopes at its START. The intercept stays in
the residual, as in the published attribution. Earlier intervals each get their
own rolling fit. No driver is carried over a missing scheduled close.
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from urllib.error import URLError
from urllib.parse import quote

import numpy as np
import pandas as pd

from drivers_live import build as dv, laggard
from scripts.freshness import lag, prior_close, symbol_calendar

FX = {"g10_fx", "asia_fx", "em_fx"}
TARGETS = FX | {"equities", "volatility"}
NY_EQUITY = {"SPX", "NDX", "EWZ", "RTY"}
ALIAS = {"AS51": "ASX200", "NKY": "N225", "TWSE": "TAIEX", "UST10Y": "US10Y"}
KIND = dict.fromkeys(("US2Y", "UST10Y", "DIFF_EUR", "DIFF_JPY"), "bp") | {"VIX": "lvl"}
MIN_RESIDUALS = 60
SIGMA = 2.0
# Two years of eligible residuals, regression warm-up and room for local holidays.
HISTORY = laggard.FIT + dv.LONG + 150


def _clock(as_of):
    now = pd.Timestamp(as_of)
    if now.tzinfo is None:
        raise ValueError("Divergence requires an as-of timestamp with timezone")
    return now.tz_convert("UTC")


def extra_driver_frames(as_of, frames):
    """Optional semiconductor factor, using the public Drivers adapter. No second host on refusal."""
    if "SOX" in frames or not {"NKY", "USDTWD", "USDKRW"}.intersection(frames):
        return {}
    now = _clock(as_of)
    symbol = dv.YAHOO["SOX"][1]
    path = f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(symbol)}?range=5y&interval=1d&includePrePost=false"
    try:
        data = json.loads(dv.get(path, timeout=8, tries=1))["chart"]["result"][0]
        if data["meta"]["symbol"] != symbol:
            raise ValueError("SOX symbol mismatch")
        close = dv.completed_daily_series(data, "SOX", now.to_pydatetime())
    except (URLError, OSError, KeyError, IndexError, TypeError, ValueError) as exc:
        dv.log("Divergence SOX unavailable:", type(exc).__name__)
        return {}
    close.index = pd.to_datetime(close.index)
    return {"SOX": close.to_frame("close")}


def _closes(frame):
    if frame is None or "close" not in frame or frame.empty:
        return pd.Series(dtype=float)
    idx = frame.index
    if (not isinstance(idx, pd.DatetimeIndex) or idx.tz is not None or idx.hasnans or
            not idx.is_unique or not idx.is_monotonic_increasing or not idx.equals(idx.normalize())):
        return pd.Series(dtype=float)
    s = pd.to_numeric(frame["close"], errors="coerce").astype(float)
    return s.where(np.isfinite(s))


def _factors(frames):
    out = {}
    for key in ("SPX", "NDX", "SOX", "DXY", "BRENT", "WTI", "COPPER", "VIX", "USDJPY", "USDCNY", "USDCNH",
                "UST10Y", "UST2Y", "EU2Y", "US_JP_2Y"):
        close = _closes(frames.get(key))
        if not close.empty:
            out[key] = close if key.endswith(("2Y", "10Y")) else close.where(close > 0)
    if "UST2Y" in out:
        out["US2Y"] = out.pop("UST2Y")
        if "EU2Y" in out:
            # Both legs in basis points and observed on the same date.
            out["DIFF_EUR"] = out["US2Y"] - out.pop("EU2Y")
    if "US_JP_2Y" in out:
        out["DIFF_JPY"] = out.pop("US_JP_2Y")
    return out


def _spec(asset, group):
    """Explicit substitutions require a fresh fit. No cross inherits a USD pair's slopes."""
    default = ["US2Y", "SPX", "BRENT", "DXY"] if group in FX else ["UST10Y", "SPX", "BRENT", "DXY"]
    substitutes = {"UST10": "UST10Y", "SOX": "SOX|NDX", "USDCNY": "USDCNY|USDCNH", "BRENT": "BRENT|WTI"}
    return [substitutes.get(k, k).split("|") for k in dv.MODEL.get(asset, default)]


def _prior_market(asset, group, factor):
    # Local equity sessions in Asia, Europe and Brazil finish before the NY
    # closes. NY cash equities also precede 17:00 FX, VIX and commodity marks.
    # Treasury par observations are sampled at approximately 15:30 ET.
    return group == "equities" and (
        asset not in NY_EQUITY or factor not in {"SPX", "NDX", "SOX", "UST10Y", "US2Y"}
    )


def _align(asset, group, close, factors):
    levels = {asset: close}
    dates = {}
    lagged = []
    for choice in _spec(asset, group):
        for key in choice:
            if key not in factors or key in levels:
                continue
            previous = _prior_market(asset, group, key)
            if previous:
                market = symbol_calendar(ALIAS.get(key, key), "drivers")
                when = pd.DatetimeIndex([prior_close(d, market, "daily") for d in close.index.date])
            else:
                when = close.index
            s = factors[key].reindex(when).set_axis(close.index)
            if not s.iloc[-2:].isna().any() and s.count() >= dv.LONG + 2:
                levels[key] = s
                dates[key] = when[-1].date().isoformat()
                if previous:
                    lagged.append(key)
                break
        else:
            return None
    keys = list(levels)
    kinds = {k: KIND.get(k, "px") for k in keys}
    return dv.aligned(levels, kinds, keys), dates, lagged


def _published(drivers, target, keys, start, oldest, as_of, local_slopes):
    """Accept a matching pre-window vintage only. A later fit includes the move itself."""
    if not isinstance(drivers, dict) or drivers.get("schema") != 1:
        return None
    try:
        built = _clock(drivers["built_at"])
        if drivers["windows"]["long"] != dv.LONG or built > as_of:
            return None
        rows = [x for x in drivers["targets"] if x["key"] == target]
        if len(rows) != 1 or rows[0]["unit"] != "%" or rows[0]["last_date"] < start:
            return None
        model = rows[0]["model"]
        if not model or model["drivers"] != keys or not start <= model["to"] <= built.date().isoformat():
            return None
        if any(drivers["input_dates"].get(k, "") < model["to"] for k in [target, *keys]):
            return None
        fx = any(dv.YAHOO.get(k, ("", ""))[1].endswith("=X") for k in [target, *keys])
        parts = model["parts"]
        if [(v["key"], v["unit"]) for v in parts] != [(k, dv.DRIVER_UNIT[KIND.get(k, "px")]) for k in keys]:
            return None
        values = ([v["beta"] for v in parts] if model["to"] == start
                  else model.get("prior_fits", {}).get(start))
        if not isinstance(values, list) or len(values) != len(keys):
            return None
        if not all(type(v) in (int, float) and np.isfinite(v) for v in values):
            return None
        if fx:
            # Old releases lack the first date. Use one only if the all-hourly
            # replication matches the published four-decimal slopes exactly.
            if oldest.date() < dv.FX_NATIVE_FROM:
                return None
            if "fit_first" in model:
                first = date.fromisoformat(model["fit_first"])
                if not dv.FX_NATIVE_FROM <= first < date.fromisoformat(start):
                    return None
                if (date.fromisoformat(model["to"]) - first).days < dv.LONG:
                    return None
            elif model["to"] != start or values != [dv.rnd(x, 4) for x in local_slopes]:
                # Legacy releases had no pre-window vectors. An orphaned
                # prior_fits object cannot attest to all-hourly FX coverage.
                return None
        return np.asarray(values, dtype=float)
    except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
        # A bad or unavailable optional snapshot always selects a labelled local fit.
        return None


def _atr20(frame):
    """Daily TL1 true range. On a close-only bar the absolute close move survives."""
    if len(frame) < 21:
        return None
    bars = frame.tail(21)
    try:
        c = bars["close"].to_numpy(dtype=float)
        high, low = bars.reindex(columns=["high", "low"]).to_numpy(dtype=float)[1:].T
    except (ValueError, TypeError):
        return None
    if (np.any(high < c[1:]) or np.any(low > c[1:]) or np.any(low <= 0) or np.any(c <= 0)
            or np.isinf(high).any() or np.isinf(low).any()):
        return None
    # As in ta_metrics.tr20, both extremes are required to use a range.
    missing = np.isnan(high) | np.isnan(low)
    high, low = np.where(missing, c[1:], high), np.where(missing, c[1:], low)
    atr = np.mean(np.maximum(high, c[:-1]) - np.minimum(low, c[:-1]))
    return float(atr) if np.isfinite(atr) and atr > 0 else None


def _rolling_inputs(ch):
    """One beta vector per START date. The weight ratio resets notional at each interval's start."""
    a = ch.to_numpy()
    n = len(a)
    slopes = np.full((n, a.shape[1] - 1), np.nan)
    for stop in range(dv.LONG, n):
        sample = a[stop - dv.LONG:stop]
        b, _, full = dv.fit_model(sample[:, 0], sample[:, 1:])
        if full:
            slopes[stop] = b[1:]
    weights = dv.linked_weights(ch.iloc[:, 0]).to_numpy()
    linked = np.vstack([np.zeros(a.shape[1]), np.cumsum(weights[:, None] * a, axis=0)])
    return slopes, weights, linked


def _positions(close, ch, calendar):
    """Session numbers on the target clock, including gaps in its own observations."""
    days = close.index.date
    missed = [False] + [prior_close(d, calendar, "daily") > p for p, d in zip(days, days[1:])]
    positions = np.arange(len(days)) + np.cumsum(missed)
    return positions[close.index.get_indexer(ch.index)]


def _horizon(ch, dates, lagged, close, atr, inputs, drivers, now, positions, h):
    # Each point must be h consecutive target sessions. A common holiday or
    # skipped driver print must not silently turn a 1-session change into 2.
    start = len(ch) - h
    if start < dv.LONG or ch.index[-1] != close.index[-1] or positions[-1] - positions[-h-1] != h:
        return None
    slopes, weights, linked = inputs
    if not np.isfinite(slopes[start]).all():
        return None
    asset, *keys = ch.columns
    fit_to = ch.index[start - 1].date().isoformat()
    b = None if lagged else _published(drivers, asset, keys, fit_to, ch.index[max(0, start-dv.LONG-1)],
                                        now, slopes[start])
    source = "drivers-data" if b is not None else "drivers_live refit"
    if b is None:
        b = slopes[start]
    moves = (linked[h:] - linked[:-h]) / weights[:start+1, None]
    contributions = b * moves[-1, 1:]
    actual = float((close.iloc[-1] / close.iloc[-h-1] - 1) * 100)
    implied = float(contributions.sum())
    residual = actual - implied
    if not np.isfinite(residual):
        return None
    # Every reference move uses its own pre-move slopes. Exclude windows
    # overlapping today's move, even partially, from both mean and sigma.
    residuals = moves[:, 0] - np.sum(moves[:, 1:] * slopes[:start+1], axis=1)
    valid = positions[h:] - positions[:-h] == h
    ref = pd.Series(residuals[1:], index=ch.index[h:]).where(valid)
    n, mean, sigma = laggard.residual_stats(ref.reindex(close.index[:-h]))
    z = (residual - mean) / sigma if n >= MIN_RESIDUALS and sigma > 1e-8 else None
    return dict(actual_pct=dv.rnd(actual, 5), implied_pct=dv.rnd(implied, 5), residual_pct=dv.rnd(residual, 5),
                residual_atr=dv.rnd(residual * close.iloc[-h-1] / (100 * atr), 4),
                z=dv.rnd(z, 4), n=n, flag=None if z is None else bool(abs(z) > SIGMA),
                drivers=keys, contributions_pct={k: dv.rnd(x, 5) for k, x in zip(keys, contributions, strict=True)},
                driver_dates=dates, beta_source=source, fit_to=fit_to, mean_pct=dv.rnd(mean, 5),
                sigma_pct=dv.rnd(sigma, 5))


def _target_cut(asset, group, now):
    from technicals.data import CLOCKS

    key = ALIAS.get(asset, asset)
    zone, hh, mm = CLOCKS.get(key, ("America/New_York", 16 if asset in NY_EQUITY else 17, 0))
    local = now.tz_convert(zone)
    boundary = local.date() + timedelta(days=int((local.hour, local.minute) >= (hh, mm)))
    # The cutoff is the NY roll for all FX. A local holiday can still be
    # a non-session, as in the package TL1 and Technicals market clock.
    calendar = symbol_calendar(key, "technicals")
    return calendar, prior_close(boundary, calendar, "daily")


def build_divergence(frames, classes, as_of, drivers=None, *, behind=None):
    """Return rows keyed by asset. Input frames are dated by session, *all yields/spreads in bp*.

    Pass the E1 freshness counts and parsed drivers-data/drivers.json. Optional
    inputs are never fetched here. Unknown comparisons and flags remain null.
    """
    now = _clock(as_of)
    factors = _factors(frames)
    out = {}
    for asset, group in classes.items():
        if group not in TARGETS:
            continue
        row = out[asset] = dict(as_of=as_of if isinstance(as_of, str) else now.isoformat(),
                                last_bar_date=None, sessions_behind=None,
                                status="missing", flag=None, **{"1d": None, "5d": None})
        frame = frames.get(asset)
        close = _closes(frame)
        if close.empty:
            continue
        try:
            calendar, due = _target_cut(asset, group, now)
        except ValueError:
            row["status"] = "unknown_calendar"
            continue
        close = close.loc[:pd.Timestamp(due)].tail(HISTORY)
        if close.empty:
            continue
        last = close.index[-1].date()
        measured = lag(calendar, last, due)
        count = (behind or {}).get(asset, measured)
        if count is not None:
            # Clipping may have removed a newer, ineligible observation. A
            # supplied zero cannot make an older remaining close current.
            count = max(measured, count)
        row.update(last_bar_date=last.isoformat(), sessions_behind=int(count) if count is not None else None)
        if count != 0:
            row["status"] = "stale" if count is not None else "unknown_age"
            continue
        atr = _atr20(frame.loc[close.index])
        if atr is None or len(close) < dv.LONG + 2 or close.tail(21).isna().any() or (close <= 0).any():
            row["status"] = "insufficient_bars"
            continue
        aligned = _align(asset, group, close, factors)
        if aligned is None or len(aligned[0]) < dv.LONG + 1 or not np.isfinite(aligned[0].to_numpy()).all():
            row["status"] = "driver_gap"
            continue
        ch, dates, lagged = aligned
        try:
            inputs = _rolling_inputs(ch)
        except np.linalg.LinAlgError:
            row["status"] = "unstable_fit"
            continue
        positions = _positions(close, ch, calendar)
        flags = []
        for h in (1, 5):
            val = _horizon(ch, dates, lagged, close, atr, inputs, drivers, now, positions, h)
            row[f"{h}d"] = val
            if val and val["flag"] is not None:
                flags.append(val["flag"])
        row["flag"] = True if any(flags) else False if len(flags) == 2 else None
        row["status"] = "ok" if len(flags) == 2 else "partial" if flags else "unscored"
    return out
