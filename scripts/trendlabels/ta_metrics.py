"""Causal TL1 comparisons. Inputs are completed native observations, never public output."""
from __future__ import annotations

from itertools import groupby
import math

import numpy as np
import pandas as pd

from scripts import freshness
from technicals.signals import _wilder
from . import trendlabels as tl

# A single instrument can have different observation sources in A51 and TL1.
ALIASES = {
    "ASX200": "AS51", "N225": "NKY", "TAIEX": "TWSE", "GOLD_FUT": "GOLD",
    "SILVER_FUT": "SILVER", "JP10Y": "JGB10Y", "EU10Y": "EUR10Y_AAA",
    **{f"US{n}Y": f"UST{n}Y" for n in (2, 5, 10, 30)},
}
TECH_ID = {v: k for k, v in ALIASES.items()}
ASIA = set("CNH CNY HKD IDR INR KRW MYR PHP SGD THB TWD".split())
FX = {"g10_fx", "asia_fx", "em_fx"}
VOL = {"VIX", "VXN", "OVX", "MOVE"}
FUNDS = {"GLD", "USO", "CPER", "EWZ", "TLT"}


def group(symbol, category):
    if symbol in VOL:
        return "volatility"
    if symbol in FUNDS:
        return "other"  # do not count GLD plus gold or net a bond ETF against yields
    if category == "FX Asia/EM":
        return "asia_fx" if {symbol[:3], symbol[3:]} & ASIA else "em_fx"
    return {"FX G10": "g10_fx", "Indices": "equities", "Commodities": "commodities",
            "Metals": "commodities", "Rates": "rates"}.get(category, "other")


def spec(asset, cls):
    name = "fx" if cls in FX else ("commodities" if cls in {"other", "volatility", "ratio"} else cls)
    return {"id": asset, "cls": name}


def rank(series, window=1260, minimum=252):
    """Midrank versus *prior* observable values. Always retain the actual denominator."""
    x = np.asarray(series, dtype=float)
    if not len(x):
        return None, 0
    prior = x[-1-window:-1]
    prior = prior[np.isfinite(prior)]
    n = len(prior)
    if n < minimum or not np.isfinite(x[-1]):
        return None, n
    below, ties = np.count_nonzero(prior < x[-1]), np.count_nonzero(prior == x[-1])
    return round(float(100 * (below + 0.5 * ties) / n), 4), n


def scalar(v, dp=3):
    return round(float(v), dp) if v is not None and math.isfinite(v) else None


def ages(labels):
    """Exclude the left-censored initial run and the still-open current episode."""
    spells = [(x, sum(1 for _ in g)) for x, g in groupby(labels) if x is not None]
    if not spells:
        return None
    value, days = spells[-1]
    prior = [n for x, n in spells[1:-1] if x == value]
    pct, n = rank([*prior, days], len(prior), 5)
    return dict(days=days, pct=pct, n=n, left_censored=len(spells) == 1)


def tl_bars(frame):
    return [(d.date(), float(c), None if pd.isna(h) else float(h), None if pd.isna(l) else float(l))
            for d, c, h, l in frame[["close", "high", "low"]].itertuples(name=None)]


def states_for(asset, cls, frame):
    return tl.compute(spec(asset, cls), tl_bars(frame))[0]


def tr20(frame):
    c = frame.close
    ranged = frame.high.notna() & frame.low.notna()
    h, l = frame.high.where(ranged, c), frame.low.where(ranged, c)
    tr = pd.concat([h-l, (h-c.shift()).abs(), (l-c.shift()).abs()], axis=1).max(axis=1, skipna=False)
    return tr.rolling(20).mean().replace(0, np.nan)


def extension(frame, length=20, *, atr=None):
    x = frame.close
    value = (x - x.rolling(length).mean()) / (tr20(frame) if atr is None else atr)
    # A51 and E1 share this calculation. In whole-bp, close-only windows
    # use one final division so equal rational distances have equal ranks.
    only = frame.high.isna() | frame.low.isna()
    if only.any():
        whole = x.round().where((x - x.round()).abs() <= 1e-12)
        numerator = 20 * (length * whole - whole.rolling(length).sum())
        denominator = length * whole.diff().abs().where(only).rolling(20).sum()
        exact = numerator / denominator.replace(0, np.nan)
        value = exact.where(numerator.notna() & denominator.notna(), value)
    return value


def measurements(frame, bp=False):
    x, atr = frame.close, tr20(frame)
    ext = {}
    for length in (20, 100, 200):
        e = extension(frame, length, atr=atr)
        pct, n = rank(e)
        ext[str(length)] = dict(atr=scalar(e.iloc[-1]), pct=pct, n=n)
        ext[str(length)]["prior_pct"] = rank(e.iloc[:-1])[0]
    delta = x.diff()
    gain, loss = _wilder(delta.clip(lower=0), 14), _wilder((-delta).clip(lower=0), 14)
    # A51 follows the TA-Lib zero-total convention. A49 uses 50.
    rsi = (100 * gain / (gain + loss)).mask((gain + loss).eq(0), 0)
    # Absolute changes for yields/spreads. Never take the log of a signed series.
    moves = delta if bp else delta / x.shift().abs().replace(0, np.nan)
    rv = moves.rolling(20).std(ddof=1)
    if bp:
        # A rolling floating-point variance can split ties between windows
        # of identical dispersion. Whole-bp observations admit exact integer
        # moments. Leave fractional fixings on the original scale and path.
        whole = x.round().where((x - x.round()).abs() <= 1e-8).diff()
        total, squares = whole.rolling(20).sum(), whole.pow(2).rolling(20).sum()
        exact = np.sqrt((20 * squares - total.pow(2)) / (20 * 19))
        rv = exact.fillna(rv)
    rp, rn = rank(rsi)
    vp, vn = rank(rv)
    return dict(extension=ext, rsi14=dict(pct=rp, n=rn),
                rv20=dict(pct=vp, n=vn, basis="bp" if bp else "return"))


def catalyst_metrics(frames, rows):
    """Publish C14 turns, exceptional moves and peer correlations. No levels or paths.

    Countries and CFTC quote the currency long vs USD, so calculate the
    reciprocal crosses and volatility separately where the screen quotes USD first.
    """
    from itertools import combinations

    signals, returns = {}, {}
    for row in rows:
        asset = row["asset"]
        if row["status"] != "fresh" or row["sessions_behind"] or row.get("bar_note"):
            continue
        closes = frames[asset].close.tail(91)
        if len(closes) < 21 or closes.index[-1].date().isoformat() != row["last_bar_date"]:
            continue
        # Keep the uninterrupted tail, including holiday gaps but never a long outage.
        gaps = np.flatnonzero(np.diff(closes.index) > np.timedelta64(14, "D"))
        if len(gaps):
            closes = closes.iloc[gaps[-1] + 1:]
        if len(closes) < 21:
            continue
        bp = row["rv20"]["basis"] == "bp"
        series = {asset: closes}
        if row["cls"] in FX and asset.startswith("USD") and len(asset) == 6 and (closes > 0).all():
            series[asset[3:] + "USD"] = 1 / closes
        for symbol, x in series.items():
            subset = x.tail(10).to_numpy(dtype=float)
            distance = subset[4:] - np.lib.stride_tricks.sliding_window_view(subset, 5).mean(axis=1)
            # Match the C13 rate-book tolerance for an exact tie.
            distance[np.abs(distance) <= 1e-12] = 0
            a, b = distance[:-1], distance[1:]
            turns = np.select([(a <= 0) & (b > 0), (a >= 0) & (b < 0)], [1, -1], 0)
            recent = next((int(v) for v in turns[::-1] if v), 0)
            daily = x.diff().round(10) if bp else 100 * x.diff() / x.shift().abs().replace(0, np.nan)
            move = x.iloc[-1] - x.iloc[-6]
            if bp:
                move = round(move, 10)
            else:
                move = 100 * move / abs(x.iloc[-6]) if x.iloc[-6] else np.nan
            sd = daily.tail(20).std(ddof=1, skipna=False)
            z = move / (sd * math.sqrt(5)) if sd > 1e-12 else np.nan
            signals[symbol] = dict(asset=asset, turn=int(turns[-1]), recent=recent,
                                   ma_side=int(np.sign(distance[-1])),
                                   run5_sd=scalar(z, 6) if abs(z) >= 1.5 else None, peers={})
            returns[symbol] = daily
    # Exactly the last 60 overlapping observations. Different holidays
    # cannot be filled with zero returns or aligned by row number.
    panel = pd.DataFrame(returns).sort_index()
    values = {name: panel[name].to_numpy() for name in panel}
    for left, right in combinations(sorted(values), 2):
        a, b = values[left], values[right]
        common = np.flatnonzero(np.isfinite(a) & np.isfinite(b))[-60:]
        if (len(common) < 60 or np.diff(panel.index[common]).max() > np.timedelta64(14, "D")
                or (panel.index[-1] - panel.index[common[-1]]).days > 7):
            continue
        x, y = a[common], b[common]
        x, y = x - x.mean(), y - y.mean()
        scale = math.sqrt((x @ x) * (y @ y))
        if scale and x @ y >= .5 * scale:
            rho = scalar((x @ y) / scale, 6)
            signals[left]["peers"][right] = rho
            signals[right]["peers"][left] = rho
    return signals


def year_range(x):
    """52 calendar weeks including the current session, most recent ties win."""
    start = x.index[-1] - pd.Timedelta(weeks=52)
    if x.index[0] > start:
        return None
    h, l = x.high, x.low
    # Avoid mixing an old intraday extreme with a newer close-only observation.
    close_only = h.loc[start:].isna().any() or l.loc[start:].isna().any()
    if close_only:
        h = l = x.close
    today = x.index[-1]
    history = (x.index >= start) & (x.index < today)
    if not history.any():
        return None
    hi, lo = h[x.index > start], l[x.index > start]
    width = hi.max() - lo.min()
    pct = 100 * (x.close.iloc[-1] - lo.min()) / width if width else None
    return dict(pct=scalar(pct, 2), days_high=int(hi.iloc[::-1].argmax()),
                days_low=int(lo.iloc[::-1].argmin()), basis="close" if close_only else "high_low",
                new_high=bool(h.iloc[-1] > h[history].max()), new_low=bool(l.iloc[-1] < l[history].min()))


def calendar_for(asset):
    key = TECH_ID.get(asset, asset)
    return freshness.symbol_calendar(key, "technicals")


def _periods(frame, cal, rule):
    """Work in actual session dates. Weekends are part of the week that just ended."""
    start = frame.index[0].to_period(rule).start_time
    end = frame.index[-1].to_period(rule).end_time.normalize()
    days = pd.date_range(start, end)
    expected = days[[freshness.is_session(cal, d) for d in days.date]]
    x = frame.reindex(expected)[["high", "low", "close"]].copy()
    # No interpolation, no partial H/L or future observations. Date the latest
    # missing expected session even when enough older periods remain to compute.
    x["session"] = expected
    x["complete"] = np.isfinite(x.close)
    x["ranged"] = (np.isfinite(x.high) & np.isfinite(x.low)
                   & (x.high >= x.close) & (x.low <= x.close))
    x["missing"] = x.session.where(~x.complete)
    bars = x.groupby(expected.to_period(rule)).agg(
        high=("high", "max"), low=("low", "min"), close=("close", "last"),
        session=("session", "last"), complete=("complete", "all"),
        ranged=("ranged", "all"), any_range=("ranged", "any"), missing=("missing", "last"))
    bars = bars.set_index("session").loc[:frame.index[-1]]
    due, last_missing = (bars.index[-1] if len(bars) else None), bars.missing.max()
    full = bars.loc[bars.complete].copy()
    # On a mixed period use the close-only convention, never extrema
    # gathered from an incomplete set of sessions.
    full.loc[~full.ranged, ["high", "low"]] = np.nan
    basis = ("high_low" if full.ranged.all() else "mixed" if full.any_range.any() else "close")
    coverage = dict(periods=len(full), skipped=len(bars)-len(full), basis=basis if len(full) else None,
                    due=due.date().isoformat() if due is not None else None,
                    last_missing=None if pd.isna(last_missing) else last_missing.date().isoformat())
    return full, coverage


def agreement(asset, cls, frame, state, *, calendar=None):
    """TL1 5/35 on completed periods. Missing latest due period suppresses that horizon."""
    result = {"daily": state, "weekly": None, "monthly": None, "score": None}
    if frame.empty:
        return result
    cal = calendar or ("FX" if cls in FX else calendar_for(asset))
    for rule, field in (("W-SUN", "weekly"), ("M", "monthly")):
        bars, coverage = _periods(frame, cal, rule)
        result[field + "_coverage"] = coverage
        if len(bars) < 35 or bars.index[-1].date().isoformat() != coverage["due"]:
            continue
        result[field] = states_for(asset, cls, bars)[-1]["short"]
        result[field + "_date"] = coverage["due"]
    values = [result[k] for k in ("daily", "weekly", "monthly")]
    if None not in values:
        result["score"] = sum(values)
    return result


def label_fields(asset, cls, hist, existing=None):
    if not hist:
        return {}
    a = spec(asset, cls)
    r = hist[-1]
    p, s, m = r["primary"], r["short"], r["mom"]
    primary = {1: "Up", -1: "Down", 0: "Flat", None: None}[p]
    short = "Trend up" if s > 0 else "Trend down"
    momentum = tl.mom_label(s, m)
    tag = tl.read_tag(a, r) if p is not None else None
    if existing and (primary, short, m, tag) != tuple(
            existing[k] for k in ("primary", "short", "mom_state", "read")):
        raise ValueError(f"{asset} summary and TL1 disagree")
    return dict(primary=primary, short=short, momentum=momentum, mom_state=m, read=tag,
                ages=dict(primary=ages(x["primary"] for x in hist),
                          short=ages(x["short"] for x in hist),
                          mom_state=ages(x["mom"] for x in hist),
                          momentum=ages(tl.mom_label(x["short"], x["mom"]) for x in hist),
                          read=ages(tl.read_tag(a, x) if x["primary"] is not None else None for x in hist)))
