"""Daily TL1 and TM1 replay on public, completed OHLC and official curve data.

The production scanner uses at most 1,260 prior venue sessions. Longer
historical inputs can give it more depth than a short live vendor download.
Never fill an absent exchange observation or synthesize an intraday range.
"""
import csv
from datetime import date
from hashlib import sha256

import numpy as np
import pandas as pd
import requests

from scripts.freshness import is_session
from scripts.trendlabels import attention_strip as strip, ratio_rows as ratios, ta_metrics, trendlabels as tl
from .analogs import _published
from .prices import yahoo
from .screen import candidates


def _tm1(asset, cls, bars):
    if asset not in strip.TM1:
        return {}
    # TM1 logs prices. It rejects the entire input if any price is
    # nonpositive. A future negative WTI close must not erase earlier votes.
    if cls != "rates":
        stop = next((i for i, bar in enumerate(bars) if bar[1] <= 0), len(bars))
        bars = bars[:stop]
    return strip.tm1_ensemble(bars, cls == "rates") if bars else {}


def rows(asset, bars):
    """Cache causal TL1 states once, then use the same C11 measurement routine."""
    if len(bars) < 140:  # tl.make_row requires 140 completed bars
        return
    cls = strip.NATIVE[asset]["cls"] if asset in strip.NATIVE else "ratio"
    cal = ratios.SPECS[asset].calendar if cls == "ratio" else ta_metrics.calendar_for(asset)
    if (any(a[0] >= b[0] for a, b in zip(bars, bars[1:]))
            or not all(np.isfinite(b[1]) for b in bars)):
        raise ValueError(f"Invalid Trend sessions for {asset}")
    row = dict(asset=asset, cls=cls, stale=False)
    hist = {h["date"]: h for h in tl.compute(row, bars)[0]}
    if len(hist) < 61:
        return
    dates = [d for d in pd.date_range(bars[0][0], bars[-1][0]).date if is_session(cal, d)]
    slots = [hist.get(d) for d in dates]
    tm = _tm1(asset, cls, bars)
    possible = {
        name: candidates([fn(h) if h else None for h in slots], lookback=1260, min_n=252)
        for name, fn in strip.DISTANCES.items() if (name == "vix") == (asset == "VIX")
    }
    for i, (day, state) in enumerate(zip(dates, slots)):
        if not i or day < bars[139][0] or not state or state["primary"] is None:
            continue
        eligible = {name for name, mask in possible.items() if mask[i]}
        row["momentum"] = tl.mom_label(state["short"], state["mom"])
        window = slice(max(0, i - 1260), i + 1)
        # _measurements always scores explicit flips, including TM1 changes.
        result = strip._measurements(row, dates[window], slots[window], tm, day, 0, day, eligible)
        if result:
            yield result


def _read(ctx, url):
    """Only TL1's public total-return pair and official Japanese two-year leg."""
    if not url.startswith((ratios.YAHOO_ROOT, ratios.MOF_ROOT)):
        raise ValueError("Unexpected Trend source")
    cache = ctx.cache / "trend" / ctx.as_of
    cache.mkdir(parents=True, exist_ok=True)
    path = cache / sha256(url.encode()).hexdigest()
    if not path.exists():
        response = requests.get(url, headers=tl.UA, timeout=25, allow_redirects=False)
        if response.status_code != 200:
            raise OSError(f"Trend source HTTP {response.status_code}")
        path.write_bytes(response.content)
    return path.read_bytes()


def _synthetic(ctx, asset, frames):
    """Same-date official spreads and price ratios, as in ratio_rows._synthetic."""
    spec = ratios.SPECS[asset]
    due = date.fromisoformat(ctx.as_of)

    def leg(symbol):
        if symbol == "JGB2Y":
            series = ratios._mof2(lambda url: _read(ctx, url))
        elif symbol == "BUND10Y":
            if ctx.units.get("DE10Y") != "bp":
                raise KeyError("DE10Y")
            series = ctx.prices["DE10Y"]
        elif symbol in {"SP500TR", "UTEN_TR"}:
            ticker = "^SP500TR" if symbol == "SP500TR" else "UTEN"
            series = ratios._yahoo_total(lambda url: _read(ctx, url), ticker, due)
        else:
            series = frames[symbol].close
        return ratios._clean(series, due, spec.calendar)

    if asset == "VIX":
        return frames[asset].loc[leg(asset).index]
    a, b = leg(spec.left).align(leg(spec.right), join="inner")
    if spec.kind == "spread":
        value = (a - b).round(6)
    else:
        if a.le(0).any() or b.le(0).any():
            raise ValueError("Invalid ratio leg")
        value = a / b
    return value.rename("close").to_frame().reindex(columns=["open", "high", "low", "close"])


def _available(asset, obs):
    if asset == "JGB10Y" or asset.startswith("US_JP_"):
        return _published("JP", date.fromisoformat(obs))
    if asset == "EUR10Y_AAA":
        return _published("EU", date.fromisoformat(obs))
    return obs


def _ny_bars(hours, thin):
    """TL1 FX roll from uncarried hourly observations.

    Unlike Technicals, TL1 retains valid 17:00 closes with gaps earlier in
    the session. For INR, IDR and BRL it also keeps the last post-noon quote
    in the trailing history. A thin close can never initiate an event.
    """
    observed = hours.loc[hours.close.gt(0) & np.isfinite(hours.close)].sort_index()
    wall = observed.index.tz_convert(tl.NY).tz_localize(None)
    day = (wall + pd.Timedelta(hours=7)).normalize()
    valid = (day.weekday < 5) & (wall == wall.floor("h"))
    late = valid & (wall.hour >= (12 if thin else 16)) & (wall.hour < 17)
    daily = observed.loc[valid].groupby(day[valid]).agg(
        dict(open="first", high="max", low="min", close="last"))
    return daily.loc[daily.index.isin(day[late])]


def _frames(ctx):
    frames = {ta_metrics.ALIASES.get(k, k): v.loc[:ctx.as_of] for k, v in ctx.bars.items()}
    for asset, cfg in strip.NATIVE.items():
        key = "tech:" + ta_metrics.TECH_ID.get(asset, asset)
        if cfg["src"] in {"yahoo", "csi300"}:
            # TL1 keeps valid zero-range settlements. A51 filters those bars
            # from its study, but the full close tape also governs this replay.
            daily = yahoo(ctx, cfg["sym"])
            valid = daily.index.weekday < 5
            if cfg["cls"] != "commodities":
                valid &= daily.close > 0
            frames[asset] = daily.loc[valid]
            if asset == "CSI300" or key not in ctx.prices:
                # TL1's constant multiple of 510300.SS cancels in the
                # distances, TM1 votes and percentage returns.
                key = "trend:" + asset
                source = ("TL1 CSI300 proxy · " if asset == "CSI300" else "") + "Yahoo " + cfg["sym"]
                if not frames[asset].empty:
                    ctx.add_price(key, frames[asset].close, "%", source)
        elif cfg["src"] == "yahoo_fx" and asset in ctx.hourly and key in ctx.prices:
            daily = _ny_bars(ctx.hourly[asset], cfg["sym"] in {"INR=X", "IDR=X", "BRL=X"})
            frames[asset] = daily.loc[daily.index.isin(ctx.prices[key].index)]
        yield asset, key, frames.get(asset)
    for asset, spec in ratios.SPECS.items():
        key = "trend:" + asset
        try:
            frame = _synthetic(ctx, asset, frames)
            if not frame.empty:
                unit = "bp" if spec.kind == "spread" else "%"
                source = spec.source if asset != "US_DE_10Y" else ratios.UST + " and " + ctx.sources["DE10Y"]
                ctx.add_price(key, frame.close, unit, source)
        except (OSError, ValueError, KeyError, TypeError, IndexError, OverflowError, csv.Error) as exc:
            ctx.missing.add(f"Trend {asset} needs {spec.source} ({type(exc).__name__})")
            frame = None
        yield asset, key, frame


def _final_hours(hours):
    """Never promote a quiet-hour carry or TL1 thin-market fallback into a signal."""
    if hours is None or hours.empty:
        return set()
    valid = hours.close.gt(0) & np.isfinite(hours.close)
    wall = hours.index[valid].tz_convert(tl.NY)
    last = wall[(wall.weekday < 5) & (wall.hour == 16) & (wall.minute == 0) & (wall.second == 0)]
    return set(last.strftime("%Y-%m-%d"))


def replay(ctx):
    for asset, key, frame in _frames(ctx):
        note = "TL1 and TM1. FLIP follows the state change in the price or yield quote."
        final = None
        if strip.NATIVE.get(asset, {}).get("src") == "yahoo_fx":
            note += " Signals require an observed last hour of the NY roll."
            if "A49 quiet hours" in ctx.sources.get(key, ""):
                note += " Outcome closes include A49 quiet hours."
            final = _final_hours(ctx.hourly.get(asset))
            if not final:
                ctx.missing.add(f"Trend {asset} observed NY final hour")
        if asset == "VIX":
            note = "VIX rank. Combined FLIP has no single direction, so up is favourable."
        if asset in {"JGB10Y", "EUR10Y_AAA"} or asset.startswith("US_JP_"):
            note += " Entry waits for the next publisher session."
        if asset == "US_DE_10Y":
            note += " US Treasury 10Y minus German 10Y yield in bp."
        if asset == "WTI":
            note += " No TM1 after a nonpositive price in the prefix."
        ctx.map(dict(tab="trend", id=asset, x=dict(instrument=asset)), key, note=note)
        if frame is None or frame.empty:
            ctx.missing.add(f"Trend {asset} completed observations")
            continue
        # TL1 native yields are in percentage points. Outcome tapes and
        # close-only cross-market spreads are in bp.
        if strip.NATIVE.get(asset, {}).get("cls") == "rates":
            frame = frame / 100
        for row in rows(asset, ta_metrics.tl_bars(frame)):
            if final is not None and row["obs_date"] not in final:
                continue
            available = _available(asset, row["obs_date"])
            if available:
                ctx.emit(row, key, available=available, direction=row["x"].get("direction"), note=note)
