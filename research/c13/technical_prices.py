"""Public completed candles for Technicals, Trend and the two legacy feeds.

The public Technicals editions contain study summaries only. Use the desk's
public intraday feeds for ranges. Never manufacture highs/lows from the
Analogs close series, substitute a future for spot or use daily Yahoo FX.
All caches belong outside the checkout.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import date
from threading import Event

import numpy as np
import pandas as pd

from hybrid import market_sources, official_yields, transport
from technicals import data, feeds, fixing_feed
from .prices import yahoo

START = "2000-01-01"  # technicals.data.get
NY = "America/New_York"


def _stop_denied(_, reason):
    if getattr(reason, "code", None) in (401, 403, 429, 451):
        raise reason


def _register(ctx, asset, group, daily, source, unit="%", *, closes=None):
    daily = daily.loc[START:ctx.as_of].dropna(subset=["close"]).copy()
    if daily.empty:
        return
    daily.index.name = "date"
    daily.attrs.update(asset=asset, asset_class="ETF" if asset == "TLT" else group)
    ctx.bars[asset] = daily
    # A zero-range bar can have a valid settlement. Keep the native study
    # filter for A51 but never let it advance a 2/5/10-day horizon.
    if closes is None:
        closes = daily.close
    else:
        closes = closes.loc[START:ctx.as_of].dropna()
        closes = daily.close.combine_first(closes.loc[closes.index.weekday < 5])
    ctx.add_price("tech:" + asset, closes, unit, source)


def _official(ctx, asset):
    """Restore absolute bp for A51 bandwidth and rounded whole-bp ties.

    Analogs publishes rebased changes. Using its zero (the last level) as
    the denominator of historical Bollinger widths would look ahead.
    """
    root = ctx.cache / "technical"
    root.mkdir(parents=True, exist_ok=True)
    now = pd.Timestamp(ctx.as_of, tz="UTC")
    path = root / f"{asset}-{ctx.as_of}.csv"
    source = {"JP10Y": "Japan MoF", "AU10Y": "RBA F2", "UK10Y": "BoE IUDMNPY",
              **dict.fromkeys(feeds.ECB_CURVE, "ECB AAA zero curve")}.get(asset, "US Treasury par curve")
    if path.is_file():
        closes = pd.read_csv(path, index_col=0, parse_dates=True, float_precision="round_trip").close
    else:
        with transport.SHARED.on_backoff(_stop_denied):
            if asset in feeds.ECB_CURVE or asset in feeds.SLOPES:
                closes, _ = fixing_feed.get_closes(asset, root, now, "backfill")
            else:
                first = date.fromisoformat(START)
                if asset == "UK10Y":
                    rows, _ = market_sources._boe(first, now.date())
                elif asset in official_yields.US:
                    rows, _ = fixing_feed.treasury_leg(asset, root, now, first, now.date())
                else:
                    rows, _ = official_yields.observed(asset, first, now.date())
                closes = pd.Series(rows, dtype=float) * 100
                closes.index = pd.to_datetime(closes.index)
        if not closes.empty:
            data.atomic_csv(closes.rename("close"), path, index=True)
    closes = closes.sort_index().dropna()
    if closes.empty or closes.index.has_duplicates:
        raise ValueError("No unique official curve dates")
    return closes.rename("close").to_frame().reindex(columns=data.OHLC), source + " · close only"


def rates(ctx):
    """C11 close-only path, preserving missing ranges."""
    denied = set()
    for asset in sorted(official_yields.SUPPORTED | feeds.SLOPES):
        if "tech:" + asset in ctx.prices:
            continue
        host = asset[:2]
        try:
            if host in denied:
                raise ValueError("Publisher unavailable")
            daily, source = _official(ctx, asset)
        except (OSError, KeyError, RuntimeError, ValueError) as exc:
            if getattr(exc, "code", None) in (401, 403, 429, 451):
                denied.add(host)
            ctx.missing.add(f"Official Technicals yield {asset} ({type(exc).__name__})")
            continue
        _register(ctx, asset, "Rates", daily, source, "bp")


def _local_day(asset, hours):
    """Require a full cash-session grid including the closing candle.

    The upstream daily endpoint for these two indices gives metadata only.
    Avoid applying this to SET and FTXIN9, where the last hour need not
    contain the cash auction. Short holiday sessions are excluded.
    """
    slots = {"CSI300": 6, "HSTECH": 7}[asset]
    wall = hours.index.tz_convert(data.CLOCKS[asset][0]).tz_localize(None)
    minutes = wall.hour * 60 + wall.minute
    grid = 570 + 60 * np.arange(slots)
    grouped = hours.loc[np.isin(minutes, grid)].groupby(wall[np.isin(minutes, grid)].normalize())
    day = grouped.agg(dict(open="first", high="max", low="min", close="last"))
    return day.loc[grouped.size().eq(slots)]


def _cper(daily):
    """Reject implausible untraded CPER marks using only previous closes.

    On 2014-12-04 and 2015-02-02 Yahoo reports one flat price on zero
    volume, down 33% and 29% while copper futures moved less than 2%.
    Neither futures nor an index should be screened for ETF volume.
    """
    previous = None
    drop = []
    for bar in daily.itertuples():
        if (previous is not None and bar.volume == 0 and bar.open == bar.high == bar.low == bar.close
                and abs(bar.close - previous) > .20 * abs(previous)):
            drop.append(bar.Index)
        else:
            previous = bar.close
    return daily.drop(index=drop)[data.OHLC]


def exchanges(ctx):
    """Same-ticker exchange OHLC, with the H4 entry tape kept separate."""
    groups = feeds.assets()
    for asset, ticker in sorted(feeds.YAHOO.items()):
        # Technicals rejects ^MOVE because of the provider's identity problem.
        if asset == "MOVE" or asset in ctx.bars:
            continue
        group = groups[asset][0]
        source = f"Yahoo {ticker} · exchange daily"
        if asset == "CPER":
            daily = _cper(yahoo(ctx, ticker, volume=True))
            source += " · excludes flat zero-volume jumps >20%"
        else:
            daily = yahoo(ctx, ticker)
        if group != "Rates":
            hours = yahoo(ctx, ticker, "1h")
            if not hours.empty:
                ctx.hourly[asset] = hours
                if daily.empty and asset in {"CSI300", "HSTECH"}:
                    daily = _local_day(asset, hours)
                    source = f"Yahoo {ticker} · full hourly grid through local cash close"
        if daily.empty:
            ctx.missing.add(f"Technicals {asset} daily cash close")
            continue
        bars = data.clean(daily, asset, [], fx=(asset == "DXY"))
        _register(ctx, asset, group, bars, source, closes=daily.close)


def _metal_day(hours):
    """Require all 23 active spot hours after the New York maintenance break."""
    wall = hours.index.tz_convert(NY).tz_localize(None)
    days = (wall + pd.Timedelta(hours=7)).normalize()
    active = (days.weekday < 5) & (wall.hour != 17)
    grouped = hours.loc[active].groupby(days[active])
    day = grouped.agg(dict(open="first", high="max", low="min", close="last"))
    return day.loc[grouped.size().eq(23)]


def _ny_closes(hours):
    """An observed 16:00–17:00 NY candle can close a day with missing ranges."""
    wall = hours.index.tz_convert(NY).tz_localize(None)
    active = (wall.weekday < 5) & (wall.hour == 16) & (wall == wall.floor("h"))
    close = hours.close.loc[active].set_axis(wall[active].normalize())
    median = close.shift().rolling(61, min_periods=5).median()
    band = data.FX_SANE_BAND
    return close.loc[(close > 0) & (median.isna() | close.between(median / band, median * band))]


def _duka(ctx, asset, stop):
    """Dashboard BID candles. Stop a refused publisher and retain no bad rows."""
    root = ctx.cache / "technical"
    end = pd.Timestamp(ctx.as_of, tz="UTC") + pd.Timedelta(days=1)
    if stop.is_set():
        return None
    try:
        with transport.SHARED.on_backoff(_stop_denied):
            feeds.fetch_duka(asset, root, end, "backfill")
        return feeds.duka_frame(asset, root).dropna()
    except (ValueError, RuntimeError, KeyError, OSError) as exc:
        if getattr(exc, "code", None) in (401, 403, 429, 451):
            stop.set()
            ctx.missing.add(f"Dukascopy BID hourly HTTP {exc.code}")
        elif not isinstance(exc, ValueError):
            ctx.missing.add(f"Dukascopy BID {asset} ({type(exc).__name__})")
        return None


def _spot(ctx, asset, group, stop):
    """Choose one verified provider for each raw hourly / daily pair.

    Prefer the long, single-source Dukascopy NY roll when available. Apply
    Technicals' cross-check against Yahoo and fall back to the complete
    Yahoo tape when Dukascopy is absent, mismatched or has stopped trading.
    """
    end = pd.Timestamp(ctx.as_of + " 17:00", tz=NY).tz_convert("UTC")
    native = _duka(ctx, asset, stop)
    if native is not None:
        native = native[(native.index + pd.Timedelta(hours=1) <= end) &
                        (native.index >= pd.Timestamp(START, tz="UTC"))]
    if asset in feeds.FX_METALS:
        if native is None or native.empty:
            ctx.missing.add(f"Dukascopy {asset} 23h spot session")
            return
        day = data.clean(_metal_day(native), asset, [])
        _register(ctx, asset, group, day, "Dukascopy spot BID · 23 hourly bars to 17:00 NY",
                  closes=_ny_closes(native))
        return

    ticker = feeds.yahoo_ticker(asset)
    alt = yahoo(ctx, ticker, "1h")
    if native is not None and not alt.empty:
        overlap = pd.concat([native.close, alt.close], axis=1, join="inner").dropna()
        if len(overlap) >= 20 and (overlap.iloc[:, 0] / overlap.iloc[:, 1] - 1).abs().median() > .01:
            native = None
            ctx.missing.add(f"Dukascopy {asset} failed Technicals same-hour identity check")
    hours, day = native, None
    source = "Dukascopy BID"
    if native is not None and not native.empty:
        day = data.ny_daily(native, asset, end, [])
    if day is None or day.empty or day.index[-1] < pd.Timestamp(ctx.as_of) - pd.Timedelta(days=7):
        if not alt.empty:
            fallback = data.ny_daily(feeds.fill_quiet_hours(alt), asset, end, [])
            if not fallback.empty and (day is None or day.empty or fallback.index[-1] > day.index[-1]):
                hours, day = alt, fallback
                source = f"Yahoo {ticker} (A49 quiet hours)"
    if day is None or day.empty:
        ctx.missing.add(f"Technicals {asset} NY 17:00 hourly session")
        return
    daily = data.clean(day, asset, [], fx=True)
    _register(ctx, asset, group, daily, source + " · hourly to NY 17:00", closes=_ny_closes(hours))
    ctx.hourly[asset] = hours  # No carried hours in the H4 study.


def spots(ctx):
    stop = Event()
    assets = [(a, g) for a, (g, _) in feeds.assets().items()
              if (g.startswith("FX") and a != "DXY" or a in feeds.FX_METALS) and a not in ctx.bars]
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(_spot, ctx, a, g, stop) for a, g in assets]
        for job in jobs:
            job.result()


def load(ctx):
    rates(ctx)
    exchanges(ctx)
    spots(ctx)
