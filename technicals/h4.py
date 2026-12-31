"""4-hour frame for the Technicals and Trend tabs (owner's ask, 15 Dec 2026, from his work screens).

Standalone and price-free on output: Yahoo 60m bars (up to 730 days) are grouped into 4-hour bars on the New York
17:00 grid (17-21, 21-01, 01-05, 05-09, 09-13, 13-17 New York time), only completed 4-hour bars are kept, and the
same 23 studies as the daily frame are evaluated on them. Published per asset: the confluence tally (same function
as D and W), the TL1 trend states on 4-hour bars (MA20/MA100 primary, MA5/MA35 short, momentum), and clocks.

Freshness checks the gap to the last trade, the market's quiet allowance and, for cash indices
and ETFs, the latest due local session. A stopped feed must not look like an overnight closure.

Run: python -m technicals.h4 --out DIR   (writes DIR/h4.json)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
import urllib.parse
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from .indicator_publish import attention_scanner, confluence, pack_cell
import numpy as np

from .indicators import CATALOG, Tape, _down, _latest_cell, _up, evaluate

RAW = "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/technicals-data/indicators.json"
UA = {"User-Agent": "MacroDesk/Technicals-4H"}
SKIP_GROUPS = {"Rates"}
SLACK = pd.Timedelta(hours=5)


# Spot metals have no Yahoo 60m series; the front COMEX future stands in (labelled in "source").
OVERRIDES = {"XAUUSD": "GC=F", "XAGUSD": "SI=F"}


def ticker(asset_id):
    from .feeds import yahoo_ticker
    return OVERRIDES.get(asset_id) or yahoo_ticker(asset_id)


def get_json(url, tries=3):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                return json.loads(r.read())
        except Exception as exc:  # noqa: BLE001
            if _refused(exc) or k == tries - 1:
                raise
            time.sleep(2 + 3 * k)


def _refused(exc):
    return isinstance(exc, urllib.error.HTTPError) and exc.code in (401, 403, 429, 451)


def hourly(sym, *, volume=False, span="730d"):
    from .feeds import yahoo_matches

    q = urllib.parse.urlencode({"interval": "60m", "range": span, "includePrePost": "false"})
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?{q}"
    d = get_json(url, tries=1) if volume else get_json(url)
    res = d["chart"]["result"][0]
    meta, ts = res["meta"], res.get("timestamp") or []
    # Yahoo can return JPY=X for USDJPY=X. Accept that only with the matching pair name.
    if meta.get("dataGranularity") not in ("1h", "60m") or not (
        meta.get("symbol") == sym or (sym.endswith("=X") and yahoo_matches(sym[:-2], meta))
    ):
        raise ValueError("Unexpected hourly instrument or cadence")
    qd = res["indicators"]["quote"][0]
    df = pd.DataFrame({"open": qd["open"], "high": qd["high"], "low": qd["low"], "close": qd["close"]},
                      index=pd.to_datetime(ts, unit="s", utc=True)).dropna()
    df = df[(df.close > 0) | (df.close < 0)]
    if volume:
        # Keep OHLC eligibility identical even when the venue omits volume.
        if not ts or df.empty:
            raise ValueError("Empty hourly response")
        df["volume"] = pd.Series(qd.get("volume") or [0] * len(ts),
                                 index=pd.to_datetime(ts, unit="s", utc=True)).fillna(0)
    last_trade = pd.Timestamp(meta.get("regularMarketTime", ts[-1] if ts else 0), unit="s", tz="UTC")
    return df, last_trade, meta.get("symbol", sym)


def _finished_hours(df, now, fx):
    if df.empty:
        return df
    ends = df.index + pd.Timedelta(hours=1)
    df = df[ends <= now]
    if df.empty:
        return df
    zone = "America/New_York"
    if fx:
        # Match TL1's hourly FX cut. Yahoo sometimes includes flat Friday
        # post-close quotes and irregular ticks outside the hourly tape.
        local = df.index.tz_convert(zone).tz_localize(None)
        df = df[((local + pd.Timedelta(hours=7)).weekday < 5) & (local == local.floor("h"))]
    return df


def four_hour(df, now, *, fx=False):
    """Group hourly candles into completed 4-hour bars on the New York 17:00 grid.

    Each source candle is placed by its END (start + 1 hour), so an offset candle such as a US index's 12:30-13:30
    goes to the 13:00-17:00 bar, never into the 09:00-13:00 bar it would overrun (Codex P1 on #543). Candles not yet
    closed are dropped, and a bar is kept only once its grid end has passed, so every candle in it has closed."""
    df = _finished_hours(df, now, fx)
    if df.empty:
        return df
    zone = "America/New_York"
    hour = pd.Timedelta(hours=1)
    # Only hour duration is elapsed time. Build the 01/05/.../21 grid in
    # New York wall time so Sunday's DST switch cannot shift Monday's bars.
    local_end = (df.index + hour).tz_convert(zone).tz_localize(None)
    grid = (local_end - hour).ceil("4h") + hour
    g = df.groupby(grid.tz_localize(zone, ambiguous=False).tz_convert("UTC"))
    bars = pd.DataFrame({"open": g.open.first(), "high": g.high.max(), "low": g.low.min(), "close": g.close.last()})
    return bars[bars.index <= now]


# How long a source may go without a trade before its 4-hour reading stops being current (Codex P1 on #543): the
# distance between Yahoo's last trade and the last bar is not enough, since a stopped or cached feed keeps both old.
# FX and metals trade round the clock on weekdays; commodity futures have session breaks; equity indices close
# overnight and at weekends. Holidays can show as not current, which fails safe.
MAX_QUIET = {"fx": pd.Timedelta(hours=3), "commodities": pd.Timedelta(hours=20), "equities": pd.Timedelta(hours=80)}


def weekend(now):
    """Friday 17:00 to Sunday 19:00 New York (the Sunday 17:00 open plus 2 hours to print)."""
    ny = now.tz_convert("America/New_York")
    d, h = ny.weekday(), ny.hour
    return (d == 4 and h >= 17) or d == 5 or (d == 6 and h < 19)


def is_current(cls, now, last_trade, last_end, asset_id=None):
    from .data import CLOCKS, EXCHANGES, clock

    if last_trade - last_end >= SLACK:
        return False
    if asset_id in EXCHANGES:
        zone = CLOCKS.get(asset_id, ("America/New_York",))[0]
        if last_trade.tz_convert(zone).date() < clock(asset_id, now)[0].date():
            return False
    if cls in ("fx", "commodities") and weekend(now):
        ny = now.tz_convert("America/New_York")
        fri_close = (ny - pd.Timedelta(days=(ny.weekday() - 4) % 7)).normalize() + pd.Timedelta(hours=17)
        return last_trade >= fri_close.tz_convert("UTC") - pd.Timedelta(hours=3)
    return now - last_trade <= MAX_QUIET.get(cls, MAX_QUIET["fx"])


def trend_states(bars, cls, *, history=None):
    from scripts.trendlabels import trendlabels as tl
    rows = [(t.to_pydatetime(), float(c), float(h), float(l)) for t, c, h, l in
            zip(bars.index, bars.close, bars.high, bars.low)]
    if len(rows) < 140:
        return None
    hist, _ = tl.compute({"cls": cls}, rows)
    if history is not None:
        history.extend(hist)
    r, prev = hist[-1], hist[-2]
    return dict(p=r["primary"], s=r["short"], s_bars=r["short_days"], m=r["mom"], prev_m=prev["mom"],
                momentum=tl.mom_label(r["short"], r["mom"]), spread_atr=round(r["spread_atr"], 2),
                flipped=r["short"] != prev["short"], turned=r["mom"] == -2 * r["short"] and prev["mom"] != r["mom"])


def h4_readings(bars, *, keep=None):
    """Daily-frame studies on 4-hour bars, leaving technicals/indicators.py (and its proof hash) untouched.

    Every study is bar-count based except two: the prior-year range is already time based ("364D"), and the
    12-month momentum shift is re-cut here as about one year of 4-hour bars (6 a day x 252 days)."""
    tapes = evaluate(bars, "D")[1]
    change = bars.close - bars.close.shift(1512)
    signed = np.sign(change)
    tapes["momentum12"] = Tape(signed, signed, dict(positive=_up(change), negative=_down(change)))
    if keep is not None:
        keep.update(tapes)
    return {info["id"]: _latest_cell(info, tapes.get(info["id"])) for info in CATALOG}


def _reversal_window(asset, symbol, hours, bars, depth=36):
    """Guard only C4. A missing hour can move a prior turn across the COT release.

    Two adjacent TL1 states require at least 36 bars for MA35. Check
    scheduled hourly starts, allowing cash half-hours and exchange breaks.
    """
    from .data import WEEK_CALENDARS, exchange_calendar
    from .h4_calendar import HOUR, _schedule

    venue = "FX" if symbol.endswith("=X") else WEEK_CALENDARS.get(asset)
    if not venue or len(bars) < depth or hours.index.has_duplicates or not hours.index.is_monotonic_increasing:
        return False
    first, last = bars.index[-depth] - 4 * HOUR, bars.index[-1]
    closes = _schedule(venue, last.year, "VIX" if asset == "VIX" else None)
    closes = closes[(closes > first) & (closes <= last + 24 * HOUR)]
    if venue == "FX":
        opens = closes - 24 * HOUR
    else:
        opens = exchange_calendar(venue, last.year).schedule.open.loc[closes.index]
        if asset == "VIX":  # The C1 feed is on the hour, unlike the cash indices.
            opens = opens.dt.floor("h")
    required = {t for a, b in zip(opens, closes) for t in pd.date_range(a, b, freq="h", inclusive="left")
                if first < t + HOUR <= last}
    actual = hours.loc[hours.index + HOUR > first]
    if (not np.isfinite(actual[["high", "low", "close"]]).all().all()
            or not actual.close.between(actual.low, actual.high).all()):
        return False
    observed = set(actual.index)
    if venue == "FX":
        # Yahoo need not print until Sunday 19:00 NY (see weekend).
        # Every regular hour, including that grid's close, is required.
        return (len(required) == depth * 4 and observed <= required
                and all(weekend(t) for t in required - observed))
    if venue == "XNYS":
        for bell in closes:
            # On half days the cash tape can use the bell itself in
            # place of the short final candle starting at 12:30 ET.
            if bell.tz_convert("America/New_York").hour == 13 and bell in observed:
                required.discard(bell - HOUR / 2)
    if not required <= observed:
        return False
    # Do not infer an overnight or pre-market turn from an isolated print.
    return all(any(end - 4 * HOUR < t + HOUR <= end for t in required) for end in bars.index[-2:])


def one(asset, now, *, scanner=None):
    from .h4_calendar import compare

    sym = ticker(asset["id"])
    df, last_trade, got = hourly(sym)
    bars = four_hour(df, now, fx=sym.endswith("=X"))
    if len(bars) < 60:
        raise RuntimeError(f"only {len(bars)} 4-hour bars")
    cells = {}
    keep = {} if scanner else None
    readings = h4_readings(bars, keep=keep)
    for study in CATALOG:
        cells.setdefault(study["id"], {})["H4"] = pack_cell(study, readings[study["id"]])
    conf = confluence(cells, "H4")
    last_end = bars.index[-1]
    cls = {"FX G10": "fx", "FX Asia/EM": "fx", "Metals": "commodities", "Commodities": "commodities",
           "Indices": "equities"}.get(asset.get("group"), "fx")
    try:
        history = []
        trend = trend_states(bars, cls, history=history)
    except Exception:  # noqa: BLE001
        trend = None
    # Keep this diagnostic separate from the fixed 1,512-bar vote and its rank.
    hours = _finished_hours(df, last_end, sym.endswith("=X"))
    year = compare(asset["id"], sym, hours, bars, readings["momentum12"]["state"], now)
    if year.get("blocked"):
        conf["without_family"] = {}
    row = dict(id=asset["id"], calendar_year=year, underlying=sym, source=f"Yahoo {got} 60m -> 4h NY grid", last_bar_end_utc=last_end.isoformat(),
                prior_bar_end_utc=bars.index[-2].isoformat(),
                last_hour_end_utc=(hours.index[-1] + pd.Timedelta(hours=1)).isoformat() if len(hours) else None,
                last_trade_utc=last_trade.isoformat(), current=bool(is_current(cls, now, last_trade, last_end, asset["id"])), bars=len(bars),
                confluence={k: v for k, v in conf.items() if not k.endswith("_studies")},
                bull_studies=conf["bull_studies"], bear_studies=conf["bear_studies"],
                fresh_studies=conf["fresh_studies"], trend=trend)
    if trend:
        try:
            from attention.squeeze import QUOTES
            from scripts.trendlabels.ta_metrics import ALIASES
            if ALIASES.get(asset["id"], asset["id"]) in QUOTES:
                from scripts.trendlabels.squeeze import tl1_window
                depth = tl1_window(history, cls) if trend["turned"] else 36
                row["reversal_window_ok"] = _reversal_window(asset["id"], sym, hours, bars, depth)
        except Exception:  # Keep the existing H4 vote and clock if C4 cannot verify this venue.
            row["reversal_window_ok"] = False
    if scanner:
        scanner.observe(row, "H4", bars, keep, now.isoformat())
    return row


def build(now=None, assets=None, workers=6, *, scanner=None):
    now = pd.Timestamp(now or dt.datetime.now(dt.timezone.utc))
    if assets is None:
        idx = get_json(RAW)
        assets = [a for a in idx["assets"] if a.get("group") not in SKIP_GROUPS]
    out, errors = {}, {}

    def run(a):
        try:
            return a["id"], one(a, now, scanner=scanner), None
        except Exception as e:  # noqa: BLE001
            return a["id"], None, "source_blocked" if _refused(e) else type(e).__name__

    with ThreadPoolExecutor(workers) as ex:
        for aid, row, err in ex.map(run, assets):
            if row:
                out[aid] = row
            else:
                errors[aid] = err
    return dict(schema=1, frame="H4", generated_utc=now.isoformat(), n_assets=len(assets), n_rows=len(out),
                n_current=sum(r["current"] for r in out.values()), grid="New York 17:00, 4-hour bars, completed only",
                assets=out, errors=errors)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=".")
    ap.add_argument("--attention", action="store_true")
    a = ap.parse_args(argv)
    tracker = attention_scanner() if a.attention else None
    doc = build(scanner=tracker)
    Path(a.out).mkdir(parents=True, exist_ok=True)
    Path(a.out, "h4.json").write_text(json.dumps(doc, separators=(",", ":")), encoding="utf-8")
    if tracker:
        tracker.publish(Path(a.out), doc)
    print(f"h4: {doc['n_rows']}/{doc['n_assets']} rows, {doc['n_current']} current, {len(doc['errors'])} errors")
    return 0 if doc["n_rows"] else 1


if __name__ == "__main__":
    sys.exit(main())
