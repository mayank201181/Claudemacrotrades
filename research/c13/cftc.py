"""Replay C11's one winning group per contract at each COT release.

Use the dashboard chart and extend it with the same CFTC futures-only
reports. The extension also restores Mondays replaced on Wednesday. Keep
reports and nets in the external build cache. Only derived rows leave it.
"""
from __future__ import annotations

import datetime as dt
import json
from bisect import bisect_left
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas as pd
import requests

from analogs.markets import _calendar
from attention.forward import direction
from attention.score import report
from cftc_live import legs
from cftc_live.attention import MARKET, N, _candidate, _crowd
from cftc_live.build import (BASE, CODE, DATE, DS, GROUPS, MARKETS, S, WIN,
                            checked, counts, pct_rank, week_ago, weekly_idx)
from cftc_live.schedule import NY, SEMIWEEKLY_FROM, expected_report, release_utc
from scripts.scanner.scanner import cftc_release


def _report(ctx, name):
    """Same market codes and outright legs as cftc_live.build, from 2006."""
    codes = sorted(m[2] for m in MARKETS if name in (m[5], "legacy"))
    fields = {CODE, DATE}
    for dataset, long, short, _ in GROUPS.values():
        if dataset == name:
            fields.update((long, short))
    path = ctx.cache / "cftc" / f"{name}-{ctx.as_of}.csv"
    if path.exists():
        raw = path.read_bytes()
    else:
        start = "2006-01-01"
        where = (f"{CODE} in({','.join(map(repr, codes))}) AND "
                 f"{DATE} between '{start}T00:00:00.000' and '{ctx.as_of}T00:00:00.000'")
        params = {"$select": ",".join(sorted(fields)), "$where": where,
                  "$order": f"{DATE},{CODE}", "$limit": 50000}
        result = S.get(BASE + DS[name] + ".csv", params=params, timeout=120, allow_redirects=False)
        result.raise_for_status()
        raw = result.content
    frame = pd.read_csv(BytesIO(raw), dtype={CODE: str}, low_memory=False)
    if (frame.empty or len(frame) >= 50000 or fields - set(frame.columns)
            or set(frame[CODE]) != set(codes)):
        raise ValueError(f"Incomplete CFTC {name} response")
    frame[DATE] = pd.to_datetime(frame[DATE]).dt.strftime("%Y-%m-%d")
    frame = checked(frame[frame[DATE] <= ctx.as_of])
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=path.parent, delete=False) as f:
            f.write(raw)
        Path(f.name).replace(path)
    return {code: part.set_index(DATE).sort_index()
            for code, part in frame.groupby(CODE, sort=False)}


def _merge(chart, primary, legacy, dataset):
    """Align Legacy on the primary report calendar, preserving missing slots."""
    dates = sorted(set(chart["d"]) | set(primary.index))
    result = {"d": dates}
    for group, (source, long, short, _) in GROUPS.items():
        if source not in (dataset, "legacy"):
            continue
        frame = (legacy if source == "legacy" else primary).reindex(dates)
        published = dict(zip(chart["d"], chart.get(group, [])))
        values = []
        for d, a, b in zip(dates, counts(frame[long]), counts(frame[short])):
            net = a - b if a is not None and b is not None else None
            if d in published:
                if net is not None and published[d] not in (None, net):
                    raise ValueError("CFTC chart and history disagree")
                net = published[d]
            values.append(net)
        result[group] = values
    return result


def histories(ctx):
    """All reports by contract code, also used for the scanner CFTC flags."""
    charts = json.loads((ctx.inputs / "cftc-data" / "hist.json").read_text())
    try:
        data = {name: _report(ctx, name) for name in DS}
    except (OSError, requests.RequestException, ValueError) as exc:
        response = getattr(exc, "response", None)
        detail = f"HTTP {response.status_code}" if response is not None else type(exc).__name__
        ctx.missing.add(f"CFTC full reports ({detail}), weekly chart only")
        data = {}
    out = {}
    for key, _, code, _, _, dataset, _ in MARKETS:
        chart = charts.get(key, {"d": []})
        if data:
            history = _merge(chart, data[dataset][code], data["legacy"][code], dataset)
            end = ctx.as_of
        else:
            # A 5Y chart cannot reconstruct prior-report changes after the
            # semiweekly switch. Never treat its missing Mondays as zero.
            history = {k: v for k, v in chart.items() if k == "d" or k in GROUPS}
            end = min(ctx.as_of, (SEMIWEEKLY_FROM - dt.timedelta(days=1)).isoformat())
        size = sum(d <= end for d in history["d"])
        out[code] = {k: v[:size] for k, v in history.items()}
    return out


# CFTC Historical Special Announcements. The back histories first became
# available on these dates. Omit corrected reports whose first print is
# missing. Use the scanner's holiday rule and shutdown / ION exclusions.
# https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalSpecialAnnouncements/index.htm
_HISTORY_FROM = {"tff": dt.date(2010, 12, 3), "disagg": dt.date(2010, 5, 7)}
_LATE = {"2014-12-23": dt.date(2014, 12, 30), "2018-12-04": dt.date(2018, 12, 10),
         "2025-01-07": dt.date(2025, 1, 13)}


@lru_cache(maxsize=None)
def release_date(day, report="tff"):
    """Earliest estimated New York date the report and its history were public."""
    d = dt.date.fromisoformat(day)
    scheduled = release_utc(d)
    if scheduled is None or day in ("2012-11-27", "2017-03-28", "2019-03-26"):
        return None
    release = _LATE.get(day) or cftc_release(day)
    if release is None or release < _HISTORY_FROM[report]:
        return None
    return max(scheduled.date(), release)


def _shortlist(series):
    """Skip impossible flags only when every report is a distinct week.

    C11 adds two explicit FLIPs to the usual extremes and moves. Screen
    both here, then let the native builder settle the signal and score.
    From the cadence change onward test *every* report and group.
    """
    from .screen import candidates

    days = series["d"]
    old = bisect_left(days, SEMIWEEKLY_FROM.isoformat())
    if len(weekly_idx(days[:old])) != old:
        old = 0
    masks = {}
    for group in series.keys() & GROUPS.keys():
        net = pd.Series(series[group][:old], dtype=float)
        # Average rank including today equals midrank vs N-1 prior reports.
        rank = 100 * (net.rolling(N).rank() - 1) / (N - 1)
        flip = (net * net.shift() < 0) | (rank.round(1).map(_crowd) != rank.shift().map(_crowd))
        masks[group] = candidates(net, lookback=N-1, lags=(1, 4), min_n=N-1, forced=flip)
    for i in range(N-1, len(days)):
        groups = {k: series[k] for k, mask in masks.items() if i >= old or mask[i]}
        if groups:
            yield i, {"d": days, **groups}


def _winner(key, series, i, release):
    """Rebuild the table fields and weekly chart using only the i-th prefix."""
    # A 15:30 NY release is already on the next Singapore date.
    as_of = (release + dt.timedelta(days=1)).isoformat()
    expected, _ = expected_report(dt.datetime.combine(release, dt.time(15, 30), NY))
    dates = series["d"][:i+1]
    weekly = weekly_idx(dates)[-WIN["5y"]:]
    if len(weekly) < N:
        return None
    w = week_ago(dates)
    m = dict(key=key, d=dates[-1], prev=dates[-2], wk_ago=dates[w] if w is not None else None)
    h = {"d": [dates[j] for j in weekly]}
    rows = []
    for group in series.keys() & GROUPS.keys():
        raw = series[group]
        values = h[group] = [raw[j] for j in weekly]
        if any(v is None for v in values[-N:]):
            continue
        if alternate := legs.replaced(dates, raw, weekly):
            h.setdefault("same_weekday", {})[group] = alternate
        g = dict(net=raw[i], p3y=pct_rank(values[-N:]),
                 chg=raw[i]-raw[w] if w is not None and raw[w] is not None else None)
        rows.append(_candidate(m, h, group, g, as_of, expected))
    winners = report(rows, as_of)["rows"]
    return winners[0] if winners else None


# Reuse the dashboard's exact futures, ETFs and NY-roll FX when available.
# Other futures use the vendor front (roll gaps retained). US-listed equity
# ETFs are price proxies, with distributions excluded.
_TARGETS = {
    **{k: k + "USD" for k in ("EUR", "JPY", "GBP", "CHF", "CAD", "AUD", "NZD", "MXN", "BRL", "ZAR")},
    "DXY": "DXY", "UST2": "ZT=F", "UST5": "ZF=F", "UST10": "ZN=F", "ULTRA10": "TN=F",
    "BOND": "ZB=F", "ULTRA": "UB=F", "SOFR3": "ZQ=F", "FF": "ZQ=F",
    "SPX": "SPY", "NDX": "QQQ", "DJIA": "DIA", "RTY": "IWM",
    "NKY": "NKD=F", "NKY_JPY": "NIY=F", "MSEM": "EEM", "MSEAFE": "EFA", "VIX": "VIXY",
    "WTI": "WTI", "BRENT": "BRENT", "RBOB": "RB=F", "ULSD": "HO=F", "NATGAS": "NATGAS",
    "GOLD": "GOLD", "SILVER": "SILVER_FUT", "PLAT": "PL=F", "PALL": "PA=F", "COPPER": "COPPER",
}
_US_ETFS = {"SPY", "QQQ", "DIA", "IWM", "EEM", "EFA", "VIXY"}


def _target(ctx, key, asset):
    from .prices import yahoo

    symbol = _TARGETS[key]
    if symbol not in ctx.prices and (symbol.endswith("=F") or symbol in _US_ETFS):
        frame = yahoo(ctx, symbol)
        if not frame.empty:
            ctx.add_price(symbol, frame["close"], "%", "Yahoo " + symbol)
    if asset == "FX":
        note = "long USD basket" if key == "DXY" else f"long {key} vs USD"
        if symbol == "BRLUSD" or "fix" in ctx.sources.get(symbol, "").lower():
            note += ", first fixing after release"
    elif key == "SOFR3":
        # SR3=F returned a quote without any completed daily history.
        note = "Fed funds futures proxy for 3M SOFR, different tenor and basis"
    elif symbol in _US_ETFS:
        note = "US ETF price proxy" if key != "VIX" else "short-term VIX futures ETF proxy"
    else:
        note = "long futures price, first settlement after release"
    return symbol, note


@lru_cache(maxsize=None)
def is_early_close(release):
    """US cash half-day, when the 15:30 ET release follows the market close."""
    calendar = _calendar("XNYS", release.year)
    return calendar is None or pd.Timestamp(release) in calendar.early_closes


def _available(release, target, asset, source=""):
    # COT due at 15:30 ET. Commodity / rates settlements precede it.
    # FX and the dollar index close at 17:00. US funds normally close at
    # 16:00 but can close early in July and around the year-end holidays.
    ny_roll = asset == "FX" and target != "BRLUSD" and "fix" not in source.lower()
    if ny_roll or (target in _US_ETFS and not is_early_close(release)):
        return release.isoformat()
    return (release + dt.timedelta(days=1)).isoformat()


def replay(ctx):
    history = histories(ctx)
    for key, _, code, asset, _, dataset, _ in MARKETS:
        series = history[code]
        target, note = _target(ctx, key, asset)
        ctx.map(dict(tab="cftc", id=key, x=dict(instrument=MARKET.get(key, key))), target, note=note)
        for i, possible in _shortlist(series):
            release = release_date(series["d"][i], dataset)
            if release is None or release.isoformat() > ctx.as_of:
                continue
            row = _winner(key, possible, i, release)
            if row and not row["stale"]:
                start = _available(release, target, asset, ctx.sources.get(target, ""))
                # A settlement can be later than the public report. Freeze
                # the volatility split at publication, before the entry roll.
                row["x"]["public_day"] = release.isoformat()
                ctx.emit(row, target, available=start, note=note,
                         direction=direction(row) if row["signal"] == "FLIP" else None)
