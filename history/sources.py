"""Keyless History adapters. Only the caller can publish a series.

Feeds are pinned per instrument. A second feed can check the primary or supply
a named close-only prefix. It is never an outage fallback for a daily bar.
"""
from __future__ import annotations

import csv
import io
import json
import math
import re
import tempfile
import threading
from concurrent.futures import Future
from datetime import date, datetime, time, timedelta
from pathlib import Path
from statistics import median
from urllib.parse import quote, urlencode
from zoneinfo import ZoneInfo

import pandas as pd

from hybrid import fx_sources, market_sources as market, ny_fx, official_yields, transport
from technicals import data, feeds, swap_feed, yield_feed
from technicals.chart_archive import native_rows, private_dir
from vol import cboe, source_bars
from .investing import WindowQueue
from .replacements import local_comparisons

DAY = timedelta(days=1)
H10 = fx_sources.H10 | fx_sources.H10_EXTRA
NY = ZoneInfo(ny_fx.NY)


class Context:
    """One run, one download per shared input, including concurrent requests."""

    def __init__(self, specs, start, end, full):
        self.specs = {row["id"]: row for row in specs}
        self.fx_cuts = {}
        self.fx_evidence = {}
        self.start, self.end, self.full = start, end, full
        self.now = pd.Timestamp.now(tz="UTC")
        self.lock = threading.Lock()
        self.pending = {}
        self.rejected = {}
        self.investing = WindowQueue()

    def once(self, key, loader):
        with self.lock:
            create = key not in self.pending
            fut = self.pending.setdefault(key, Future())
        if create:
            try:
                fut.set_result(loader())
            except Exception as exc:
                fut.set_exception(exc)
        return fut.result()


def prepare(universe, start, end, full):
    if isinstance(universe, dict):
        universe = universe.values()
    ctx = Context(universe, start, end, full)
    if any(s["feed"] in {"dtcc", "sdr"} for s in ctx.specs.values()):
        from .feed_tapes import load_tapes
        ctx.tapes = load_tapes(ctx)
    return ctx


def _closes(rows, scale=1):
    return [[str(day)[:10], None, None, None, float(v) * scale]
            for day, v in sorted(rows.items()) if v is not None and math.isfinite(float(v))]


def _raw(day, values, *, signed=False, scale=1, close_only=False):
    """Retain a genuine closing print even when the range is unusable."""
    built = source_bars.bar(*values, allow_nonpositive=signed)
    if not built:
        return None
    o, h, l, c = built
    if close_only or h == l:
        o = h = l = None
    return [day, *(v * scale if v is not None else None for v in (o, h, l, c))]


FUTURES_CLOSE = ("America/New_York", 17, 0)  # CME Globex daily halt; ICE US softs and Brent end earlier


def _futures_clock(ticker, meta):
    """Futures and the ICE dollar index (DX-Y.NYB, an INDEX on ICE Futures US) share the 17:00 New York halt."""
    meta = meta or {}
    return ticker.upper().endswith("=F") or meta.get("instrumentType") == "FUTURE" or meta.get("exchangeName") == "NYB"


def _forming(ticker, meta, zone, now):
    """The session date still trading at fetch time, or None.

    Yahoo gives futures a whole calendar day (00:00-23:59 New York) as the regular period, so its own
    clock calls the session open for seven hours after the 17:00 New York halt. Use the halt instead.
    """
    fetched = int(now.timestamp())
    reg = ((meta or {}).get("currentTradingPeriod") or {}).get("regular") or {}
    start, end = reg.get("start"), reg.get("end")
    if _futures_clock(ticker, meta) and start and end and end - start >= 20 * 3600:
        tz, hour, minute = FUTURES_CLOSE
        day = datetime.fromtimestamp(start, ZoneInfo(tz)).date()
        halt = datetime.combine(day, time(hour, minute), ZoneInfo(tz))
        if fetched >= halt.timestamp():
            return None
        return pd.Timestamp(datetime.fromtimestamp(start, zone).date())
    return feeds.forming_day(meta, zone, fetched)


def _settlements(symbols):
    """{symbol: its last settlement}. Yahoo measures a quote from it, and moves on once the next session trades."""
    url = market.YAHOO.replace("/chart/", "/spark?range=1d&interval=1h&symbols=") + quote(",".join(symbols))
    got = json.loads(transport.get_bytes(url, timeout=20))
    return {k: v["previousClose"] for k, v in got.items() if v and v.get("previousClose")}


def _same(a, b):
    return a is not None and b is not None and math.isclose(a, b, rel_tol=1e-6)


def _settle(meta, day, prices, before, settlement, apart, now):
    """The last session's bar of a future, closed on its settlement. No close when that is not known.

    Yahoo's older bars are settlements, but its newest one follows the quote: until the 18:00 New York reopening it is
    the day's last trade. From then on the next session's bar comes under the old date (apart), and the day's own has no
    close, with the evening's open, high and low. A future that seldom trades gets the evening's bar alone.
    """
    clock = lambda hour, on=day: datetime.combine(on, time(hour), NY)  # noqa: E731
    stamp, now = meta.get("regularMarketTime"), now.astimezone(NY)
    after = type(stamp) is int and stamp >= clock(FUTURES_CLOSE[1] + 1).timestamp()
    if prices[3] is None or after and not apart and _same(meta.get("regularMarketPrice"), prices[3]):
        prices = [None] * 4
    if settlement is None or now >= clock(11, day + DAY * (3 if day.weekday() == 4 else 1)):
        return prices  # by then it can be the next session's
    # Until Yahoo moves on it is still the one of the session before, which this one can repeat. Two hours after the
    # reopening it has moved on.
    moved = after and now.hour not in (18, 19) or before is not None and not _same(settlement, before)
    return [*prices[:3], settlement] if moved else prices


def _settled_close(meta, zone, day):
    """Yahoo blanks the last daily close once its trading period rolls to the next session (Asian indices,
    overnight). Its meta still carries that session's final regular print. Use it only when the quote time is on
    the same exchange date and Yahoo has already moved on to a later session, so the print cannot be intraday."""
    price, stamp = meta.get("regularMarketPrice"), meta.get("regularMarketTime")
    start = (((meta.get("currentTradingPeriod") or {}).get("regular")) or {}).get("start")
    if not all(type(v) in (int, float) and not isinstance(v, bool) for v in (price, stamp, start)):
        return None
    if not math.isfinite(price) or start <= stamp or datetime.fromtimestamp(stamp, zone).date() != day:
        return None
    return float(price)


def _yahoo_daily(ticker, start, end, now, settlement=None):
    if ticker.upper().endswith("=X"):
        raise ValueError("Daily FX is forbidden")
    query = dict(period1=market._epoch(max(start - DAY, date(1900, 1, 1))),
                 period2=market._epoch(end + 2 * DAY), interval="1d")
    url = market.YAHOO + quote(ticker, safe="") + "?" + urlencode(query)
    r = json.loads(transport.get_bytes(url, timeout=30))["chart"]["result"][0]
    meta = r["meta"]
    if (meta["symbol"].upper() != ticker.upper() or meta["dataGranularity"] != "1d"
            or meta.get("instrumentType") == "CURRENCY"):
        raise ValueError("Yahoo daily instrument mismatch")
    zone = ZoneInfo(meta["exchangeTimezoneName"])
    active = _forming(ticker, meta, zone, now)
    q = r["indicators"]["quote"][0]
    result = {}
    bars = [(stamp, list(prices)) for stamp, *prices in zip(r["timestamp"], *(q[k] for k in feeds.OHLC), strict=True)]
    stamps = r["timestamp"]
    futures, held = _futures_clock(ticker, meta), None
    evening = {t for t in stamps if futures and datetime.fromtimestamp(t, zone).hour > FUTURES_CLOSE[1]}
    newest = max((d for t in stamps if t not in evening and (d := datetime.fromtimestamp(t, zone).date())
                  and (active is None or d < active.date())), default=None)
    # Raw Close only, never Yahoo Adj Close. Distinct from the live quote.
    for i, (stamp, prices) in enumerate(bars):
        day = datetime.fromtimestamp(stamp, zone).date()
        if stamp in evening or not start <= day <= end or (active is not None and day >= active.date()):
            continue
        if futures and day == newest:
            if day == end:
                before = max((d for d in result if d < day.isoformat()), default=None)
                before = before and result[before][4]
                prices = _settle(meta, day, prices, before, settlement, evening or active is not None, now)
            if prices[3] is None:
                held = day.isoformat()
        elif not futures and i == len(stamps) - 1 and prices[3] is None:
            prices[3] = _settled_close(meta, zone, day)
        if all(v is None for v in prices) and day == newest:
            # Yahoo voids the previous session's bar while the next one trades (ASX 200 at 07:50 SGT).
            held = day.isoformat()
        row = _raw(day.isoformat(), prices, signed=ticker.endswith("=F"))
        if row:
            result[row[0]] = row
    if held and (not result or max(result) < held):
        # The publisher withholds this session for now: keep a stored row, do not call the series regressed.
        meta = dict(meta, held_session=held)
    return list(sorted(result.values())), meta


def _switch(front, contract):
    """Evidence of a switch, never a proxy inferred from a price jump or expiry."""
    matched = {r[0]: r[1:] for r in contract if None not in r}
    if len(front) < 5:
        return []
    first = len(front)
    while first and matched.get(front[first-1][0]) == front[first-1][1:]:
        first -= 1
    if first < 2 or len(front) - first < 3:
        return []
    # Both series must trade on both sides of the boundary. Require two
    # distinct earlier quotes to rule out an isolated data revision.
    for row in front[first-2:first]:
        old = matched.get(row[0])
        if not old or None in row or old == row[1:]:
            return []
    return [front[first][0]]


def _listed(ticker, meta, end, now):
    """Rows of the listed contract that Yahoo's front is on now: the nearest one with the same settlement.

    The front's short name does not tell. It is cut off for eleven of them, and a delivery late for coffee and cocoa.
    """
    codes = [f"{ticker[:-2]}{'FGHJKMNQUVXZ'[n % 12]}{(end.year + n // 12) % 100:02d}.{meta['exchangeName']}"
             for n in range(end.month - 1, end.month + 11)]
    settled = _settlements([ticker, *codes])
    code = next((c for c in codes if _same(settled.get(c), settled.get(ticker))), None)
    return _yahoo_daily(code, end - 150*DAY, end, now, settled[code])[0] if code else []


def _last_session(front, contract, day):
    """The front, with its session `day` from the listed contract if it was on that contract.

    It was when both have the same bar for the session before, or the same high and low that day. Otherwise the front is
    changing contracts, only Yahoo knows on which one it spent the day, and its own bar stands.
    """
    before = [r for r in front if r[0] < day]
    own = front[-1] if front and front[-1][0] == day else None
    listed = {r[0]: r for r in contract}
    row = listed.get(day)
    if row and (before and listed.get(before[-1][0]) == before[-1] or own and own[2] and own[2:4] == row[2:4]):
        return [*before, row]
    return front


def _investing(spec, code, start, end, queue=None):
    queue = queue or WindowQueue()
    sym = spec["id"]
    if sym in yield_feed.BONDS and int(code) != yield_feed.BONDS[sym][0]:
        raise ValueError("Unexpected benchmark identifier")
    signed = spec["unit"] == "bp"
    start = max(start, date(1950, 1, 1))
    rows = {}
    with tempfile.TemporaryDirectory() as directory:
        root = private_dir(Path(directory))
        stop = end
        while stop >= start:
            # API returns at most 5,000 records and truncates the *new*
            # end. Thirteen calendar years are below this even at seven
            # observations a week. Never paginate from a truncated tail.
            first = max(start, date(stop.year - 12, 1, 1))
            chunk = queue.load(root, sym, code, first, stop)
            if len(chunk) >= 5000:
                raise ValueError("Investing history window truncated")
            if not chunk:
                break
            for obs in chunk:
                day = obs["rowDateTimestamp"][:10]
                if not str(first) <= day <= str(stop):
                    continue
                if date.fromisoformat(day).weekday() >= 5:
                    continue  # same business-day convention as A49
                if day < {"CSI300": "2005-04-08", "HSTECH": "2020-07-27"}.get(sym, ""):
                    continue
                if sym == "MOVE" and day == market.MOVE_REVIEW_DATE:
                    continue  # A41b quarantined quote. Do not substitute another instrument.
                values = [obs.get(k) for k in yield_feed.FIELDS.values()]
                vals = [None if v in (None, "", "-") else float(v) for v in values]
                row = _raw(day, vals, signed=signed, scale=100 if signed else 1,
                           close_only=sym == "MOVE" and day < "2026-09-29")
                if row:
                    rows[day] = row
            stop = first - DAY
    return sorted(rows.values())


def _ny(ctx, sym, feed, start, end):
    # Use the exact Technicals hourly validation, quiet-hour and DST rules.
    # Separate raw folders ensure a failed download cannot return prior bytes.
    stop = min(ctx.now, pd.Timestamp(end, tz=NY).tz_convert("UTC") + pd.Timedelta(hours=24))
    # Leave room for 100 prior controls and a 20-session review. This
    # changes the size of the first request only, never the revision window.
    review = hasattr(ctx, "fx_evidence")
    lookback = min(start, end - 180*DAY) if review else start
    cuts = None
    with tempfile.TemporaryDirectory() as directory:
        root = private_dir(Path(directory))
        if feed == "duka":
            # Dukascopy's last_update is exclusive: stop one second before the forming hour, as Technicals does.
            # One hour earlier dropped the 16:00-17:00 NY bar on the morning run until 18:00 NY.
            cut = int(stop.floor("h").timestamp()) - 1
            first = max(date(1998, 1, 1), start - 3*DAY)
            for _ in range(35):
                limit = min(30000, 24 * ((end-min(first, lookback)).days + 2))
                rec = feeds.duka_request(sym, root, cut, limit)
                if not rec:
                    break
                earliest = min(int(r[0]) for r in rec) // 1000
                if earliest >= cut:
                    break
                if earliest <= market._epoch(first):
                    break
                cut = earliest - 1
            hourly = feeds.duka_frame(sym, root)
        else:
            days = (ctx.now.date() - start).days
            if days <= 720:
                q = urlencode(dict(interval="60m", period1=market._epoch(lookback - 4*DAY),
                                   period2=min(int(ctx.now.timestamp()), market._epoch(end + DAY))))
            else:
                q = urlencode(dict(interval="60m", range="730d"))
            url = market.YAHOO + quote(feeds.yahoo_ticker(sym), safe="") + "?" + q
            path = root / "raw" / "yahoo_hour" / sym / "fresh.json.gz"
            raw = feeds.fetch(url, path, {"User-Agent": "Mozilla/5.0"})
            if json.loads(raw)["chart"]["result"][0]["meta"]["dataGranularity"] not in ("1h", "60m"):
                raise ValueError("Expected hourly FX observations")
            observed = feeds.yahoo_frame(sym, root, True, carry_quiet=False)[0]
            observed = observed.loc[ctx.now - pd.Timedelta(days=730):]
            real = observed.index[(observed.close > 0) & (observed.index.minute == 0)]
            traded = (real.tz_convert(NY).tz_localize(None) + pd.Timedelta(hours=7)).normalize()
            # Preserve proof of an active endpoint before A45 quiet-hour fill.
            # This optional evidence never changes which bars are acquired.
            if hasattr(ctx, "fx_cuts"):
                try:
                    from .fx_review import observed_hours
                    cuts = observed_hours(observed, stop, NY)
                    with ctx.lock:
                        for field, quotes in cuts.items():
                            ctx.fx_cuts.setdefault(sym, {}).setdefault(field, {}).update(quotes)
                except Exception:
                    pass  # No relaxation without an independent active quote.
            observed_for_cut = observed
            if days <= 720 and lookback < start:
                observed = observed.loc[pd.Timestamp(start - 4*DAY, tz="UTC"):]
            hourly = feeds.fill_quiet_hours(observed)
            dates = (hourly.index.tz_convert(NY).tz_localize(None) + pd.Timedelta(hours=7)).normalize()
            hourly = hourly[dates.isin(traded)]
    if review:
        try:
            from .fx_verdicts import capture
            capture(ctx, sym, feed, hourly if feed == "duka" else observed_for_cut, stop, NY, cuts)
        except Exception:
            pass  # A missing control can never explain a flag.
    panel = data.ny_daily(hourly, sym, stop, [])
    result = {r[0]: r for r in native_rows(panel)}
    # A45: the last completed hour alone establishes a close, never O/H/L.
    local = hourly.index.tz_convert(NY)
    closed = (hourly.index + pd.Timedelta(hours=1) <= stop)
    for t, value in hourly.close[(local.hour == 16) & (local.minute == 0) &
                                 (local.second == 0) & (local.weekday < 5) & closed].items():
        day = t.tz_convert(NY).date().isoformat()
        if math.isfinite(value) and value > 0:
            result.setdefault(day, [day, None, None, None, float(value)])
    return [r for d, r in sorted(result.items()) if str(start) <= d <= str(end)]


def _ny_cross(ctx, sym, start, end):
    legs = {}
    for ccy in (sym[:3], sym[3:]):
        key = ccy+"USD" if ccy+"USD" in ctx.specs else "USD"+ccy
        leg = ctx.specs[key]
        if leg["feed"] not in {"duka", "nyhour"}:
            raise ValueError("Cross requires two native NY dollar legs")
        rows = _direct(ctx, key, leg["feed"], start, end)
        legs[key] = {r[0]: r[4] for r in rows}
    return _closes(ny_fx._cross_close(sym, ny_fx._usd_values(legs)))


def _direct(ctx, sym, feed, start, end):
    def load():
        if feed != "duka":
            return _ny(ctx, sym, feed, start, end)
        from hybrid.duka_guard import capture
        with capture() as events:
            try:
                rows = _ny(ctx, sym, feed, start, end)
            finally:
                # Multiple crosses can request the same USD leg concurrently.
                # Retain the rejection independently of which worker fetched it.
                with ctx.lock:
                    ctx.rejected.setdefault(sym, []).extend(
                        e for e in events if str(start) <= e["date"] <= str(end))
        bad = {e["date"] for e in events if e["id"] == sym and e["action"] == "quarantine"}
        return [r for r in rows if r[0] not in bad]
    return ctx.once((feed, sym, start, end), load)


def _fx_prefix(ctx, sym, start, end):
    # Noon observations are prefix-only. Same-date FX legs must share a cut.
    start = max(start, date(1971, 1, 1))
    if sym in ("USDTRY", "USDHUF", "USDIDR", "USDPHP", "EURHUF"):
        def load():
            query = urlencode(dict(startPeriod=max(start, date(1999, 1, 1)), endPeriod=end, format="csvdata"))
            rows = csv.DictReader(io.StringIO(transport.get_bytes(fx_sources.ECB + "?" + query).decode("utf-8-sig")))
            out = {}
            for row in rows:
                if row["OBS_VALUE"]:
                    out.setdefault(row["CURRENCY"], {})[row["TIME_PERIOD"]] = float(row["OBS_VALUE"])
            return out
        rates = ctx.once(("ecb-fx", start, end), load)
        foreign = rates[sym[3:]]
        return _closes(foreign if sym.startswith("EUR") else {
            d: foreign[d] / rates["USD"][d] for d in foreign.keys() & rates["USD"].keys()
        })
    legs = {}
    for ccy in {sym[:3], sym[3:]} - {"USD"}:
        key = ccy+"USD" if ccy+"USD" in H10 else "USD"+ccy
        if key not in H10:
            return []
        series = ctx.once(("h10", key, start, end), lambda: fx_sources.fred_one(H10[key], start, end))
        legs[key] = {d: v for d, v in series.items() if math.isfinite(v) and v > 0}
    if sym in legs:
        return _closes(legs[sym])
    return _closes(ny_fx._cross_close(sym, ny_fx._usd_values(legs)))


def _mof(start, end):
    paths = ["jgbcme.csv"]
    if start.replace(day=1) != datetime.now(ZoneInfo("Asia/Tokyo")).date().replace(day=1):
        paths.insert(0, "historical/jgbcme_all.csv")
    result = {f"{n}Y": {} for n in (2, 5, 10, 30)}
    for path in paths:
        raw = transport.get_bytes(market.MOF + path, timeout=30)
        rows = csv.DictReader(raw.decode("cp932", errors="replace").splitlines()[1:])
        for row in rows:
            if not (row.get("Date") or "")[:1].isdigit():
                continue
            d = datetime.strptime(row["Date"], "%Y/%m/%d").date()
            if start <= d <= end:
                for key, values in result.items():
                    if row.get(key) not in (None, "", "-"):
                        values[str(d)] = float(row[key])
    return result


def _slope(ctx, symbol, start, end):
    def us(leg):
        return ctx.once(("treasury", leg, start, end), lambda: market._treasury(leg, start, end)[0])
    if symbol in market.SLOPES:
        a, b = map(us, market.SLOPES[symbol])
    elif symbol == "DIFF_EUR":
        a, b = us("US2Y"), market._ecb("EU2Y", max(start, date(2004, 1, 1)), end)[0]
    elif symbol == "DIFF_JPY":
        a, b = us("US2Y"), ctx.once(("mof", start, end), lambda: _mof(start, end))["2Y"]
    else:
        raise ValueError("Unknown curve")
    return _closes({d: a[d] - b[d] for d in a.keys() & b.keys()}, 100)


def _cboe(symbol):
    raw = cboe._download(cboe.HISTORY.format(symbol))
    levels = cboe.parse(raw, symbol)
    result = {}
    for r in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        day = datetime.strptime(r["DATE"].strip(), "%m/%d/%Y").date().isoformat()
        if day in levels:
            vals = [float(r[k]) if r.get(k, "").strip().lower() not in ("", ".", "na", "n/a", "nan")
                    else None for k in ("OPEN", "HIGH", "LOW")]
            row = _raw(day, [*vals, float(r.get("CLOSE") or r[symbol])])
            if row:
                result[day] = row
    return sorted(result.values())


def _topix():
    """Use the latest completed Japanese daily history table for comparison only."""
    page = transport.get_bytes("https://finance.yahoo.co.jp/quote/998405.T/history", timeout=16).decode("utf-8")
    if "998405.T" not in page or not re.search(r"<title[^>]*>TOPIX", page):
        raise ValueError("Unexpected Japanese index")
    values = {}
    for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", page, re.S):
        cells = [re.sub(r"<[^>]*>", "", x).strip() for x in
                 re.findall(r"<t[hd]\b[^>]*>(.*?)</t[hd]>", row, re.S)]
        if len(cells) != 5 or not re.fullmatch(r"\d{4}/\d{1,2}/\d{1,2}", cells[0]):
            continue
        stamp = datetime.strptime(cells[0], "%Y/%m/%d").date().isoformat()
        values[stamp] = float(cells[4].replace(",", ""))
    return _closes(values)


def _load(ctx, spec, feed, symbol, start, end, *, warnings=None):
    sym = spec["id"]
    scale = 100 if spec["unit"] == "bp" else 1
    if feed in ("duka", "nyhour"):
        return _direct(ctx, sym, feed, start, end)
    if feed in ("h10", "ecbfx"):
        return _fx_prefix(ctx, sym, start, end)
    if feed == "cross":
        return _ny_cross(ctx, sym, start, end)
    if feed == "latam":
        from .latam import closes
        return _closes(closes(symbol, start, end))
    if feed == "yjp" and sym == "TOPIX" and symbol == "998405.T":
        return _topix()
    if feed == "yahoo":
        rows, meta = _yahoo_daily(symbol, start, end, ctx.now)
        if meta.get("held_session") and _futures_clock(symbol, meta):  # the dollar index
            rows, meta = _yahoo_daily(symbol, start, end, ctx.now, _settlements([symbol]).get(symbol))
        if meta.get("held_session") and warnings is not None:
            warnings.append("held_session=" + meta["held_session"])
        return rows
    if feed == "investing":
        if spec["feed"] == feed or spec.get("second_feed") != feed or not local_comparisons():
            raise ValueError("Restricted source is local comparison only")
        return _investing(spec, symbol, start, end, ctx.investing)
    if feed == "cboe":
        return _cboe(symbol)
    if feed == "fred":
        rows = market._fred(symbol, max(start, date(1900, 1, 1)), end)[0]
        return _closes(rows, scale)
    if feed == "stooq":
        return _closes(market._stooq(symbol, start, end)[0], scale)
    if feed == "ecb":
        return _closes(market._ecb(sym, max(start, date(2004, 1, 1)), end)[0], scale)
    if feed == "mof":
        return _closes(ctx.once(("mof", start, end), lambda: _mof(start, end))[symbol], scale)
    if feed == "boe":
        return _closes(market._boe(max(start, date(1960, 1, 1)), end)[0], scale)
    if feed == "rba":
        return _closes(official_yields.observed("AU10Y", start, end)[0], scale)
    if feed == "bund":
        return _closes(market._bund(symbol, max(start, date(1950, 1, 1)), end)[0], scale)
    if feed == "slope":
        return _slope(ctx, sym, start, end)
    if feed == "swap":
        values = swap_feed._birs_observations(transport.get_bytes(swap_feed.BIRS_URL, timeout=20))
        return _closes(values)
    if feed in ("sdr", "dtcc"):
        from .feed_tapes import NoPrints, observations
        if sym == "USD5YSPREAD" and feed == "sdr":
            from .curves import treasury_panel
            try:
                swaps = observations(ctx, feed, "USDSOFR", str(start), str(end))
            except NoPrints as exc:
                # The derived spread is due against daily cash. Only a raw
                # print series can publish no_prints or below_depth status.
                raise ValueError("No qualifying USD SOFR spread leg") from exc
            par = treasury_panel(ctx, False, str(start), str(end))[5]
            return _closes({d: rate - par[d] for d, rate in swaps.items() if d in par})
        key = (symbol, int(spec["tenor"])) if feed == "dtcc" else symbol
        return _closes(observations(ctx, feed, key, str(start), str(end)))
    if feed == "eia":
        sector = market.ENERGY[sym.removesuffix("_SPOT")][1]
        return _closes(market._eia(symbol, sector, start, end)[0])
    if feed == "copper":
        rows = source_bars.copper(max(start, date(1980, 1, 1)), end)[0]
        return [[day, *v] for day, v in sorted(rows.items())]
    if feed == "countries":
        from .country_feed import closes
        return closes({**spec, "symbol": symbol}, str(start), str(end), warnings=warnings)
    raise ValueError("Unknown feed")


def _prefix(ctx, spec, start, end, secondary):
    sym = spec["id"]
    if spec["feed"] in ("nyhour", "duka", "cross"):
        return _fx_prefix(ctx, sym, start, end)
    stooq = spec.get("prefix_symbol") or market.INDEX.get(sym, (None,)*4)[3]
    if stooq and sym in market.INDEX:
        return _load(ctx, spec, "stooq", stooq, start, end)
    return [[day, None, None, None, c] for day, _, _, _, c in secondary]


def fetch(ctx, spec, start, end):
    """Return ascending, dated rows. Decouple missing optional feeds from primary failures."""
    lo, hi = date.fromisoformat(start), date.fromisoformat(end)
    sym, feed, ticker = spec["id"], spec["feed"], spec["symbol"]
    if feed in {"investing", "source_blocked"}:
        raise ValueError("No active primary for this instrument")
    if spec.get("extension"):
        from .extensions import adapter
        batch = adapter(spec["extension"]).fetch(ctx, spec, start, end)
        if spec.get("second_feed") == "investing":
            # Local audit only. Never supply missing dates, rolls or a prefix.
            try:
                first = date.fromisoformat(batch["primary"][0][0])
                batch["secondary"] = _load(ctx, spec, "investing", spec["second_symbol"], first, hi)
            except Exception:
                batch["warnings"].append("second_unavailable")
        return batch
    warnings, rolls, second, prefix = [], [], [], []
    if feed == "yahoo" and ticker.endswith("=F"):
        primary, meta = _yahoo_daily(ticker, lo, hi, ctx.now)
        try:
            # Yahoo's dated-contract history may vanish on expiry. Accumulate only
            # verifiable switches while the active contract remains retrievable.
            contract = _listed(ticker, meta, hi, ctx.now)
            primary = _last_session(primary, contract, end)
            rolls = _switch(primary if None not in primary[-1] else primary[:-1], contract)
        except Exception:
            warnings.append("active_contract_unavailable")
        if meta.get("held_session") and (not primary or primary[-1][0] < meta["held_session"]):
            warnings.append("held_session=" + meta["held_session"])
    else:
        primary = _load(ctx, spec, feed, ticker, lo, hi, warnings=warnings)
    primary = [r for r in primary if start <= r[0] <= end]
    if not primary:
        raise ValueError("No eligible primary observations")
    if feed in {"dtcc", "sdr"}:
        warnings.extend(ctx.tape_warnings[feed])
    if spec.get("second_feed"):
        try:
            check_start = lo if spec.get("prefix") else date.fromisoformat(primary[0][0])
            second = _load(ctx, spec, spec["second_feed"], spec["second_symbol"], check_start, hi)
            second = [r for r in second if start <= r[0] <= end]
        except Exception:
            warnings.append("second_unavailable")
        if not second and "second_unavailable" not in warnings:
            warnings.append("no_second_observations")
    if feed == "duka" and second:
        ref = {r[0]: r[4] for r in second}
        diffs = [abs(r[4]/ref[r[0]] - 1) for r in primary if ref.get(r[0])]
        if len(diffs) >= 10 and median(diffs) > 0.01:
            raise ValueError("Suspect FX instrument identity")
    if spec.get("prefix") and lo < date.fromisoformat(primary[0][0]) and (ctx.full or lo.year < 1901):
        try:
            prefix = _prefix(ctx, spec, lo, hi, second)
            prefix = [r for r in prefix if start <= r[0] <= end]
        except Exception:
            warnings.append("prefix_unavailable")
        if not prefix:
            warnings.append("no_prefix_observations")
    held = [w.split("=", 1)[1] for w in warnings if w.startswith("held_session=")]
    batch = dict(primary=primary, secondary=second, prefix=prefix, rolls=rolls, warnings=warnings)
    if held:
        batch["held_session"] = held[-1]
    return batch
