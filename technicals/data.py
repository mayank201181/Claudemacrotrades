"""Build private completed-session bars from the same transport/inventory as Hybrid and Vol.

python -m technicals.data --root private --mode backfill|refresh|replay
Never send raw, bars, errors or source responses to technicals-data.
"""

from __future__ import annotations
import argparse, os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from functools import lru_cache
import exchange_calendars as xc
import numpy as np
import pandas as pd
from . import feeds as f
from . import real_rates, sdr_feed, swap_calendar, swap_feed, yield_feed

OHLC = f.OHLC
CLOCKS = {
    "N225": ("Asia/Tokyo", 15, 30),
    "KOSPI": ("Asia/Seoul", 15, 30),
    "NIFTY": ("Asia/Kolkata", 15, 30),
    "TAIEX": ("Asia/Taipei", 13, 30),
    "ASX200": ("Australia/Sydney", 16, 15),
    "SET": ("Asia/Bangkok", 17, 0),
    "STI": ("Asia/Singapore", 17, 16),
    "CSI300": ("Asia/Shanghai", 15, 0),
    "BOVESPA": ("America/Sao_Paulo", 18, 0),
    "HSI": ("Asia/Hong_Kong", 16, 10),
    "HSCEI": ("Asia/Hong_Kong", 16, 10),
    "HSTECH": ("Asia/Hong_Kong", 16, 10),
    "FTXIN9": ("Asia/Shanghai", 15, 15),
    "DAX": ("Europe/Berlin", 17, 45),
    "SX5E": ("Europe/Berlin", 18, 0),
    "FTSE": ("Europe/London", 16, 40),
    "MOVE": ("America/New_York", 18, 0),
    "EU2Y": ("Europe/Berlin", 16, 30),
    "EU10Y": ("Europe/Berlin", 16, 30),
}
EXCHANGES = {
    "N225": "XTKS",
    "KOSPI": "XKRX",
    "NIFTY": "XBOM",
    "TAIEX": "XTAI",
    "ASX200": "XASX",
    "SET": "XBKK",
    "STI": "XSES",
    "CSI300": "XSHG",
    "BOVESPA": "BMF",
    "HSI": "XHKG",
    "HSTECH": "XHKG",
    "HSCEI": "XHKG",
    "FTXIN9": "XSHG",
    "FTSE": "XLON",
    "DAX": "XETR",
    "SX5E": "XETR",
    **{
        s: "XNYS"
        for s in [
            "SPX",
            "NDX",
            "RTY",
            "EWZ",
            "CPER",
            "TLT",
            "GLD",
            "USO",
            "VIX",
            "VXN",
            "OVX",
            "MOVE",
        ]
    },
}


@lru_cache(maxsize=128)
def exchange_calendar(name, year):
    # Restrict to observed years. Some Asian calendars publish holiday dates a year at a time.
    return xc.get_calendar(name, start=f"{year - 1}-01-01", end=f"{year}-12-31")


def clock(s, now):
    if s in sdr_feed.ASSETS:
        return sdr_feed.clock(s, now)
    if s in swap_feed.CLOCKS:
        return swap_calendar.fixing_clock(now, *swap_feed.CLOCKS[s])
    if s in yield_feed.BONDS:
        _, zone, hour = yield_feed.BONDS[s]
        minute = 0
    else:
        zone, hour, minute = CLOCKS.get(
            s,
            (
                "America/New_York",
                17
                if s not in f.YAHOO
                or s in f.FUTURES
                or s in ["DXY", "VIX", "VXN", "OVX"]
                else 16,
                0,
            ),
        )
    local = now.tz_convert(zone)
    edge = local.normalize().tz_localize(None)
    if (local.hour, local.minute) < (hour, minute):
        edge -= pd.Timedelta(days=1)
    while edge.weekday() > 4:
        edge -= pd.Timedelta(days=1)
    week = edge - pd.Timedelta(days=(edge.weekday() - 4) % 7)
    if s in EXCHANGES:
        try:
            cal = exchange_calendar(EXCHANGES[s], edge.year)
            edge = cal.date_to_session(edge, direction="previous")
            # Exchange holiday Fridays end the week on the prior local trading session.
            fri = edge + pd.Timedelta(days=4 - edge.weekday())
            if (
                fri.year == edge.year
                and cal.date_to_session(fri, direction="previous") == edge
            ):
                week = fri
        except (ValueError, KeyError):
            pass  # If the exchange has not published next year's schedule, retain the conservative weekday cutoff.
    return edge, week


WEEK_CALENDARS = {
    **EXCHANGES,
    **{s: "XSIF" for s in real_rates.SYMBOLS},
    **{s: "CMES" for s in f.FUTURES},  # BZ=F is the NYMEX financial contract.
    "DXY": "ICE",
    "HUF5YIRS": "MNB_VIBER",
}


@lru_cache(maxsize=96)
def scheduled_dates(name, first_year, last_year):
    first = pd.Timestamp(year=first_year, month=1, day=1) - pd.Timedelta(days=7)
    last = pd.Timestamp(year=last_year, month=12, day=31)
    if name and name.startswith("SDR:"):
        return pd.DatetimeIndex(sdr_feed.sdr_calendars.business_dates(name[4:], first.date(), last.date()))
    if name == "XSIF":
        return pd.DatetimeIndex([d for d in pd.bdate_range(first, last) if real_rates.is_session(name, d.date())])
    if name == "MNB_VIBER":
        return swap_calendar.sessions(first, last)
    if name:
        try:
            return xc.get_calendar(name, start=first, end=last).sessions
        except (KeyError, ValueError):
            pass
    return pd.bdate_range(first, last)


def weekly_bars(daily_df, last_week):
    daily = daily_df.copy()
    if "date" in daily:
        daily = daily.set_index(pd.to_datetime(daily.pop("date")))
    if daily.empty or not last_week:
        return daily.iloc[:0].copy()
    daily.index = pd.DatetimeIndex(daily.index)
    daily = daily.sort_index().loc[: pd.Timestamp(last_week)]
    # Exclude the first week if the vendor history begins mid-week and hence is left censored.
    if len(daily) and daily.index[0].weekday() != 0:
        daily = daily[
            daily.index.to_period("W-FRI") != daily.index[0].to_period("W-FRI")
        ]
    bars = daily.resample("W-FRI").agg(
        dict(open="first", high="max", low="min", close="last")
    )
    counts = daily.close.resample("W-FRI").count()
    is_fx = (
        str(daily_df.attrs.get("asset_class", "")).startswith("FX")
        and daily_df.attrs.get("asset") != "DXY"
    )
    if is_fx:
        return bars[counts.eq(5)].dropna()
    if daily.empty:
        return bars.iloc[:0].copy()
    # Missing any scheduled session suppresses the week: a Thursday observation cannot become
    # the weekly close on a week when Friday traded. True holiday-shortened weeks are usable.
    symbol = daily_df.attrs.get("asset")
    calendar = WEEK_CALENDARS.get(symbol)
    if symbol in sdr_feed.ASSETS:
        calendar = "SDR:" + sdr_feed.currency(symbol)
    expected = scheduled_dates(
        calendar,
        daily.index.min().year,
        daily.index.max().year,
    )
    expected = expected[
        (expected >= bars.index.min() - pd.Timedelta(days=4))
        & (expected <= bars.index.max())
    ]
    complete = (
        pd.Series(expected.isin(daily.index), index=expected, dtype=bool)
        .resample("W-FRI")
        .agg(["all", "size"])
    )
    full = complete["all"].reindex(bars.index, fill_value=False) & complete[
        "size"
    ].reindex(bars.index, fill_value=0).gt(0)
    if not daily[["open", "high", "low"]].isna().any().any():
        return bars[full].dropna()
    last_scheduled = pd.Series(expected, index=expected).resample("W-FRI").last()
    close_known = last_scheduled.isin(daily.index).reindex(bars.index, fill_value=False)
    fully_observed = (
        daily[["open", "high", "low"]]
        .notna()
        .all(axis=1)
        .resample("W-FRI")
        .min()
        .fillna(False)
        .astype(bool)
    )
    bars.loc[
        ~(full & fully_observed.reindex(bars.index, fill_value=False)),
        ["open", "high", "low"],
    ] = np.nan
    # Judge each week independently. A later close-only fixing must not
    # resurrect a previously incomplete week of native candles. A week
    # containing a fixing still has a close if its final session is observed.
    eligible = close_known & (full | ~fully_observed)
    return bars.loc[eligible].dropna(subset=["close"])


def record(log, s, indices, action, reason):
    log.extend((s, str(idx), action, reason) for idx in indices)


# Farther than this from the median of the prior 61 closes is not a price the pair traded at (RUB's
# 2022 spike was ~1.8x); seen as Brent-valued USDCNH highs in Dukascopy, Dec 2025 to Jan 2026.
FX_SANE_BAND = 2.0


def clean(frame, s, log, fx=False):
    x = frame[OHLC].copy().apply(pd.to_numeric, errors="coerce")
    x.index = pd.DatetimeIndex(x.index).tz_localize(None).normalize()
    x = x.sort_index(kind="stable")
    mask = x.index.duplicated(keep="first")
    record(log, s, x.index[mask], "drop", "duplicate_date")
    x = x[~mask]

    def remove(mask, reason):
        nonlocal x
        record(log, s, x.index[mask], "drop", reason)
        x = x[~mask]

    remove(~np.isfinite(x).all(axis=1), "missing_or_nonfinite_ohlc")
    remove(
        (x.high < x[["open", "close"]].max(axis=1))
        | (x.low > x[["open", "close"]].min(axis=1)),
        "inconsistent_ohlc",
    )
    remove(x.high.eq(x.low), "zero_range")
    if fx:
        # Causal (prior closes only), so cleaning a prefix never depends on later bars.
        ref = x.close.shift().rolling(61, min_periods=5).median()
        remove(
            x[OHLC].gt(ref * FX_SANE_BAND, axis=0).any(axis=1)
            | x[OHLC].lt(ref / FX_SANE_BAND, axis=0).any(axis=1),
            "fx_price_outside_2x_prior_61_close_median",
        )
    remove(x.index.weekday > 4, "weekend")
    if s == "MOVE":
        remove(
            x.index < pd.Timestamp("2026-09-29"),
            "native_feed_pre_intraday_extrema_body_only_regime",
        )
    inception = {"HSTECH": "2020-07-27", "CSI300": "2005-04-08"}.get(s)
    if inception:
        remove(x.index < pd.Timestamp(inception), "pre_launch_backcalculated_index")
    runs = x.close.ne(x.close.shift()).cumsum()
    remove(x.groupby(runs).cumcount().ge(2), "stale_third_equal_close_or_later")
    prev = x.close.shift()
    tr = pd.concat(
        [x.high - x.low, (x.high - prev).abs(), (x.low - prev).abs()], axis=1
    ).max(axis=1, skipna=False)
    mask = x.close.diff().abs().gt(8 * tr.rolling(20).mean().shift())
    record(log, s, x.index[mask], "flag", "abs_close_move_gt_8_prior_ATR20")
    return x.rename_axis("date")


def ny_daily(hourly, s, now, log):
    x = hourly[OHLC].copy().sort_index()
    duplicate = x.index.duplicated(keep="last")
    record(log, s, x.index[duplicate], "drop", "duplicate_hourly_timestamp")
    x = x[~duplicate]
    x = x[x.index + pd.Timedelta(hours=1) <= now]
    valid = (
        x.notna().all(axis=1)
        & (x.low > 0)
        & (x.low <= x[["open", "close"]].min(axis=1))
        & (x.high >= x[["open", "close"]].max(axis=1))
        & (x.index.minute == 0)
        & (x.index.second == 0)
    )
    record(log, s, x.index[~valid], "drop", "invalid_or_inactive_hour")
    x = x[valid]
    loc = x.index.tz_convert("America/New_York").tz_localize(None)
    x["session"] = (loc + pd.Timedelta(hours=7)).normalize()
    trading = x.session.dt.weekday.lt(5)
    x = x[trading].copy()
    loc = loc[trading]
    x["start"] = loc.hour == 17
    x["end"] = loc.hour == 16
    g = x.groupby("session")
    b = g.agg(dict(open="first", high="max", low="min", close="last"))
    n = g.close.count()
    valid = g.start.any() & g.end.any() & n.eq(24)
    record(
        log,
        s,
        b.index[~valid],
        "drop",
        "incomplete_roll_24_distinct_hours_and_both_endpoints_required",
    )
    return b[valid].rename_axis("date")


def atomic_csv(df, path, index=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    df.to_csv(tmp, index=index)
    os.replace(tmp, path)


def get(s, root, now, mode):
    root = Path(root)
    log = []
    src = ""
    reason = ""
    cat, name = f.assets()[s]
    target, week = clock(s, now)
    swap = s in swap_feed.SWAPS
    prints = s in sdr_feed.ASSETS
    fixing_only = s in real_rates.SYMBOLS or prints or swap or s in f.ECB_CURVE or s in f.CASH_ENERGY or s in f.SLOPES
    state_start = state_last = ""
    state_rows = 0
    try:
        if fixing_only:
            from .fixing_feed import get_closes

            if s in real_rates.SYMBOLS:
                loader = real_rates.get_closes
            elif prints:
                loader = sdr_feed.get_closes
            elif swap:
                loader = swap_feed.get_closes
            else:
                loader = get_closes
            closes, src = loader(s, root, now, mode)
            daily = (
                pd.to_numeric(closes, errors="coerce")
                .rename("close")
                .to_frame()
                .reindex(columns=OHLC)
            )
            if prints:
                reason = "Indicators use qualifying daily print medians. ATR and candle studies require observed intraday extrema."
            else:
                reason = "Only observed daily closes are available. ATR, candle patterns and intrabar trade outcomes require a true OHLC range."
        elif s in yield_feed.BONDS:
            daily, src = yield_feed.get_bars(s, root, now, mode)
        elif s in f.FX_METALS:
            src = "Investing.com native OTC spot metal daily OHLC"
            daily = f.spot_metals(s, root, mode, now)
        elif s in f.YAHOO:
            src = "Yahoo chart | " + f.yahoo_ticker(s) + " exchange daily OHLC"
            if mode != "replay":
                try:
                    f.fetch_yahoo(s, root, now, mode, False)
                except Exception as exc:
                    reason = str(exc)
            try:
                daily, zone = f.yahoo_frame(s, root, False)
                if daily.attrs.get("tail_note"):
                    src += " | " + daily.attrs["tail_note"]
            except Exception as exc:
                reason += f"; daily chart rejected ({type(exc).__name__})"
                daily = pd.DataFrame(columns=OHLC, index=pd.DatetimeIndex([]))
            if (
                target in daily.index
                and pd.isna(daily.loc[target, "close"])
                and s in f.market_sources.INDEX
            ):
                try:
                    value = f.verified_last_close(s, root, target, mode, as_of=now)
                    if value is not None:
                        daily.loc[target, "close"] = value
                        src += "; last cash quote verified vs same-date Investing close"
                except Exception as exc:
                    reason += f"; missing latest close verification: {exc}"
            if mode == "refresh" and s in f.market_sources.INDEX:
                try:
                    if f.previous_cash_bar(s, root, target, daily):
                        reason += "; prior completed same-session index candle"
                except (OSError, KeyError, TypeError, ValueError) as exc:
                    reason += f"; prior candle check unavailable ({type(exc).__name__})"
            if (s == "MOVE" or len(daily) < 100) and s in f.market_sources.INDEX:
                try:
                    primary = f.investing_index(s, root, now, mode)
                    if s == "MOVE" or len(primary) > len(daily):
                        daily = primary
                        src = (
                            "Investing.com | "
                            + f.market_sources.INDEX[s][2]
                            + " native cash-index OHLC"
                        )
                except Exception as exc:
                    if s == "MOVE":
                        raise ValueError(
                            f"Yahoo MOVE identity mismatch; verified ICE index source unavailable: {exc}"
                        )
                    reason += (
                        f" Yahoo returned {len(daily)} rows; Investing fallback: {exc}"
                    )
        else:
            if mode != "replay":
                try:
                    f.fetch_duka(s, root, now, mode)
                except Exception as exc:
                    reason = "Dukascopy " + str(exc)
                # Independent Yahoo 60m verifies identity; also used when Dukascopy rejects a pair.
                try:
                    f.fetch_yahoo(s, root, now, mode, True)
                except Exception as exc:
                    reason += "; Yahoo " + str(exc)
            try:
                y = f.yahoo_frame(s, root, True)[0]
                # Yahoo can interpret range=730d as trading days. Limit fallback candle history to the requested 730 calendar days.
                y = y.loc[now - pd.Timedelta(days=730) : now]
            except Exception as exc:
                reason += f"; hourly chart rejected ({type(exc).__name__})"
                y = pd.DataFrame(columns=OHLC, index=pd.DatetimeIndex([], tz="UTC"))
            try:
                d = f.duka_frame(s, root)
            except Exception as exc:
                reason += f"; Dukascopy chart rejected ({type(exc).__name__})"
                d = pd.DataFrame(columns=OHLC, index=pd.DatetimeIndex([], tz="UTC"))
            src = "Dukascopy BID hourly -> 17:00 America/New_York"
            # Guard the chart service returning a foreign or stale instrument for an unsupported symbol.
            if not d.empty and not y.empty:
                overlap = pd.concat([d.close, y.close], axis=1, join="inner").dropna()
                if len(overlap) >= 20 and (
                    (overlap.iloc[:, 0] / overlap.iloc[:, 1] - 1).abs().median() > 0.01
                ):
                    reason += "; Dukascopy/Yahoo median same-hour discrepancy >1%, chart rejected"
                    d = d.iloc[:0]
            if not d.empty:
                daily = ny_daily(d, s, now, log)
            else:
                src = "Yahoo chart 60m -> 17:00 America/New_York"
                daily = ny_daily(y, s, now, log)
            if (
                not d.empty
                and (daily.empty or daily.index[-1] < target - pd.Timedelta(days=7))
            ) and not y.empty:
                fallback = ny_daily(y, s, now, log)
                if not fallback.empty and (
                    daily.empty or fallback.index[-1] > daily.index[-1]
                ):
                    last_native = (
                        str(daily.index[-1].date()) if not daily.empty else "none"
                    )
                    reason += f"; native Dukascopy path ends {last_native}; using continuous single-source Yahoo history"
                    daily = fallback
                    src = "Yahoo chart 60m -> 17:00 America/New_York"
        if "date" in daily:
            daily = daily.set_index(pd.to_datetime(daily.pop("date")))
        daily = daily.loc[
            (daily.index <= target) & (daily.index >= pd.Timestamp("2000-01-01"))
        ]
        if fixing_only:
            sessions = swap_calendar.observed_sessions(daily.index) if swap else daily.index.weekday < 5
            if prints:
                # The source adapter has already restricted these observations to
                # its underlying currency's business calendar, including work weekends.
                sessions = np.ones(len(daily), dtype=bool)
            d = (
                daily.loc[np.isfinite(daily.close) & sessions]
                .sort_index()
                .rename_axis("date")
            )
            d = d[~d.index.duplicated(keep="last")]
        else:
            d = clean(daily, s, log, fx=cat.startswith("FX"))
        if d.empty:
            raise ValueError(
                (
                    "Neither native Dukascopy nor Yahoo 60m supplied a complete 24-hour NY-roll session with usable OHLC"
                    if cat.startswith("FX") and s != "DXY"
                    else "No valid completed OHLC bars"
                )
                + ("; " + reason if reason else "")
            )
        status = "fresh" if d.index[-1] == target else "stale"
        if status == "stale":
            if prints:
                if closes.attrs["covered_day"] < target:
                    reason += f" UTC report coverage ends {closes.attrs['last_report']}. No full local report for {target.date()}."
                else:
                    reason += f" Qualifying print count on {target.date()} was {closes.attrs['latest_count']}. Three are required."
            else:
                reason += f"; observed {d.index[-1].date()}, expected weekday {target.date()} (holidays can also explain gaps)"
        path = root / ("states" if fixing_only else "bars") / (s + ".csv")
        atomic_csv(d, path, index=True)
        if s == "MOVE":
            # Preserve historical closes while masking the distributor's synthetic endpoint-only ranges.
            closes = daily.loc[
                np.isfinite(daily.close) & (daily.index.weekday < 5), ["close"]
            ].sort_index()
            panel = closes.reindex(columns=OHLC)
            panel.update(d)
            panel.index.name = "date"
            atomic_csv(panel, root / "states" / (s + ".csv"), index=True)
            state_start, state_last, state_rows = (
                str(panel.index[0].date()),
                str(panel.index[-1].date()),
                len(panel),
            )
        else:
            state_start, state_last, state_rows = (
                str(d.index[0].date()),
                str(d.index[-1].date()),
                len(d),
            )
        # Track weekly eligibility independently of daily; holidays may end on Thursday.
        eligible = (
            str(week.date())
            if prints or swap or d.index[-1] >= week - pd.Timedelta(days=3)
            else str(
                (
                    d.index[-1] - pd.Timedelta(days=(d.index[-1].weekday() - 4) % 7)
                ).date()
            )
        )
        row = dict(
            asset=s,
            asset_class=cat,
            name=name,
            source=src,
            first=str(d.index[0].date()),
            last=str(d.index[-1].date()),
            rows=len(d),
            status=status,
            reason=reason.strip("; "),
            expected=str(target.date()),
            last_week=eligible,
        )
    except Exception as exc:
        if (
            mode != "replay"
            and (root / ("states" if fixing_only else "bars") / (s + ".csv")).exists()
        ):
            row, old_log = get(s, root, now, "replay")
            if row["rows"]:
                row["reason"] = (
                    "Refresh failed; retained recorded observations: "
                    + str(exc)
                    + "; "
                    + row["reason"]
                )
                return row, old_log
        row = dict(
            asset=s,
            asset_class=cat,
            name=name,
            source=src,
            first="",
            last="",
            rows=0,
            status="unavailable",
            reason=str(exc),
            expected=str(target.date()),
            last_week=str(week.date()),
        )
    if prints:
        kind, unit = "sdr_print_median", "bp"
    elif swap:
        kind, unit = "par_swap_rate", "bp"
    elif s in yield_feed.BONDS:
        kind, unit = "yield", "bp"
    elif s in f.SLOPES or s in (real_rates.SPREAD, "T10YIE"):
        kind, unit = "curve_spread", "bp"
    elif s in f.ECB_CURVE or s == "DFII10":
        kind, unit = "fitted_yield", "bp"
    elif s in f.CASH_ENERGY:
        kind, unit = "spot_fixing", "USD/MMBtu" if s == "NATGAS_SPOT" else "USD/bbl"
    elif s in {"TLT", "GLD", "USO", "EWZ", "CPER"}:
        kind, unit = "etf", "USD/share"
    elif s in f.FUTURES:
        kind, unit = (
            "continuous_front_future",
            {
                "GOLD_FUT": "USD/troy oz",
                "SILVER_FUT": "USD/troy oz",
                "COPPER": "USD/lb",
                "WTI": "USD/bbl",
                "BRENT": "USD/bbl",
                "NATGAS": "USD/MMBtu",
            }[s],
        )
    elif s in f.FX_METALS:
        kind, unit = "spot_metal", "USD/troy oz"
    elif s not in f.YAHOO:
        kind, unit = "spot_fx", f"{s[3:]}/{s[:3]}"
    elif s in {"VIX", "OVX", "VXN", "MOVE"}:
        kind, unit = "volatility_index", "index points"
    else:
        kind, unit = "index", "index points"
    row.update(
        instrument_type=kind,
        unit=unit,
        bar_type=("close-only" if fixing_only else "ohlc")
        if row["rows"]
        else "unavailable",
        state_first=state_start,
        state_last=state_last,
        state_rows=state_rows,
    )
    return row, log


def run(root, now, mode, symbols=None, workers=6):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    symbols = symbols or sorted(f.assets())
    logs = []
    rows = []
    prints = [s for s in symbols if s in sdr_feed.ASSETS or s == real_rates.SPREAD]
    refresh = bool(prints and mode != "replay")
    with ThreadPoolExecutor(workers + int(refresh)) as pool:
        # Fetch new cumulative reports just once while the independent assets refresh.
        warming = pool.submit(sdr_feed.prepare, root, now, mode=mode) if refresh else None

        def collect(symbol):
            if symbol not in prints or warming is None:
                return get(symbol, root, now, mode)
            error = warming.exception()
            row, log = get(symbol, root, now, mode if symbol == real_rates.SPREAD else "replay")
            if error is not None:
                row["reason"] = f"DTCC refresh failed ({type(error).__name__}); " + row["reason"]
            return row, log

        ordered = [s for s in symbols if s not in prints] + prints
        results = dict(zip(ordered, pool.map(collect, ordered)))
    for symbol in symbols:
        row, log = results[symbol]
        rows.append(row)
        logs.extend(log)
    prefix = "" if set(symbols) == set(f.assets()) else "partial_"
    atomic_csv(pd.DataFrame(rows), root / (prefix + "coverage.csv"))
    atomic_csv(
        pd.DataFrame(logs, columns=["asset", "date", "action", "reason"]),
        root / (prefix + "cleaning_log.csv"),
    )
    return rows


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--mode", choices=["replay", "refresh", "backfill"], required=True)
    p.add_argument("--as-of")
    p.add_argument("--symbols", nargs="+")
    p.add_argument("--workers", type=int, default=6)
    args = p.parse_args()
    now = pd.Timestamp(args.as_of) if args.as_of else pd.Timestamp.now(tz="UTC")
    if now.tz is None:
        raise ValueError("--as-of must include timezone")
    rows = run(args.root, now, args.mode, args.symbols, args.workers)
    print(pd.DataFrame(rows).groupby(["asset_class", "status"]).size().to_string())
    if not any(r["status"] == "fresh" for r in rows):
        raise SystemExit(2)


if __name__ == "__main__":
    main()
