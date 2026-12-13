"""Explicit public feeds for the former spot-metal and listed-market slots.

Use the actual index or cash instrument, never its ETF, CFD or futures proxy.
The JSON chart snapshots are intentionally sparse. No adjusted or live quote
is substituted for a missing daily close.
"""
from __future__ import annotations

import calendar
from datetime import UTC, date, datetime, timedelta
import json
import lzma
import re
import time
from urllib.error import HTTPError
from urllib.parse import quote
from zoneinfo import ZoneInfo

from hybrid import cnh, transport
from technicals import feeds
from .blocked import SourceBlocked
from .sources import _raw
from . import listed_archive
from scripts.freshness import is_session

DAY = timedelta(days=1)
JP = "https://finance.yahoo.co.jp/quote/998405.T/history"
CSI = "https://www.csindex.com.cn/csindex-home/perf/index-perf?indexCode=000300"
DUKA = "https://www.dukascopy.com/api/data/get/historical-data-export"
METALS = {"XAUUSD", "XAGUSD"}
# Symbol, name and venue are all checked. Yahoo's ^MOVE currently identifies
# an unrelated Northern Trust iBoxx instrument despite matching the ticker.
CASH = {
    "CSI300": ("000300.SS", "CSI 300 Index", "SHH"),
    "FTXIN9": ("XIN9.FGI", "FTSE China A50 Index", "FGI"),
    "HSTECH": ("HSTECH.HK", "Hang Seng TECH Index", "HKG"),
    "KOSPI200": ("^KS200", "KOSPI 200 Index", "KSC"),
    "PSEI": ("PSEI.PS", "PSEi INDEX", "PHS"),
    "SET": ("^SET.BK", "SET_SET Index", "SET"),
}
BLOCKED = {
    "MOVE": "Yahoo ^MOVE names an unrelated iBoxx index. No verified free daily ICE BofA MOVE feed.",
    "SOFR3": "SR3=F rolled ahead of the expiring CME contract. The SRAc1 roll rule is unverified.",
}


def _url(symbol):
    return ("https://query1.finance.yahoo.com/v8/finance/chart/" +
            quote(symbol, safe="") + "?range=1mo&interval=1d")


def _csi_url(first, last):
    return f"{CSI}&startDate={first:%Y%m%d}&endDate={last:%Y%m%d}"


def route(key):
    if key in METALS:
        return dict(feed="listed", source="Dukascopy bid, NY 17:00", symbol=key,
                    source_url=DUKA, bar_type="close",
                    source_note=f"Select {key[:3]}/USD BID. Last active quote in the hour ending "
                                "at 17:00 New York. Close only, no partial-session candles.",
                    convention="Spot USD per troy ounce, BID at 17:00 New York")
    if key == "TOPIX":
        return dict(feed="listed", source="Yahoo Finance Japan", symbol="998405.T",
                    source_url=JP, source_note="TOPIX 998405.T daily history. Use 終値 for the cash close.",
                    convention="Tokyo cash index, unadjusted daily OHLC")
    if key in CASH:
        symbol, name, _ = CASH[key]
        note = f"{symbol} · {name}. Latest snapshot, history accrues daily."
        if key == "CSI300":
            return dict(feed="listed", source="China Securities Index", symbol="000300",
                        source_url=CSI + "&startDate=20050408",
                        source_note="CSI 300 daily OHLC since launch. Find 000300 in the indexCode field.",
                        second="Yahoo Finance", second_feed="yahoo", second_symbol=symbol,
                        second_source_url=_url(symbol), second_source_note=note,
                        convention="CSI cash close vs Yahoo daily exchange quote")
        return dict(feed="listed", source="Yahoo Finance", symbol=symbol, source_url=_url(symbol),
                    source_note=note, convention="Cash index, raw daily close",
                    **listed_archive.provenance(key))
    return None


def _get(url):
    def stop_on_refusal(delay, error):
        if isinstance(error, HTTPError) and error.code in (403, 429):
            raise SourceBlocked(f"http_{error.code}", "Public quote refused") from None
        # Do not hammer an unavailable archive. Let the caller record a
        # partial window. An explicit Retry-After remains binding.
        if (url.startswith("https://www.dukascopy.com/datafeed/")
                and isinstance(error, HTTPError) and error.code == 503
                and not (error.headers and error.headers.get("Retry-After"))):
            raise error

    with transport.SHARED.on_backoff(stop_on_refusal):
        return transport.get_bytes(url, headers={"User-Agent": "MacroDesk-History/1.0 (public quotes)"}, timeout=25)


def _cash(key, lo, hi, now):
    symbol, name, venue = CASH[key]
    url = _url(symbol)
    if key != "CSI300" and hi - lo > 365 * DAY:
        # range=max silently coarsens some symbols to monthly or annual data.
        # Request the entire daily window explicitly and still check frequency.
        begin = datetime.combine(max(lo, date(1970, 1, 1)), datetime.min.time(), UTC)
        end = datetime.combine(hi + 2 * DAY, datetime.min.time(), UTC)
        url = (url.split("?")[0] + f"?period1={int(begin.timestamp())}"
               f"&period2={int(end.timestamp())}&interval=1d")
    result = json.loads(_get(url))["chart"]["result"][0]
    meta = result["meta"]
    if (meta["symbol"], meta["shortName"], meta["exchangeName"],
            meta["instrumentType"], meta["dataGranularity"]) != (symbol, name, venue, "INDEX", "1d"):
        raise ValueError("Wrong cash index or frequency")
    zone = ZoneInfo(meta["exchangeTimezoneName"])
    active = feeds.forming_day(meta, zone, int(now.timestamp()))
    quote_rows = result["indicators"]["quote"][0]
    out = {}
    for stamp, *prices in zip(result["timestamp"], *(quote_rows[k] for k in feeds.OHLC), strict=True):
        day = datetime.fromtimestamp(stamp, zone).date()
        if not lo <= day <= hi or (active is not None and day >= active.date()):
            continue
        if key == "HSTECH" and day < date(2020, 7, 27):
            continue
        row = _raw(day.isoformat(), prices)
        if row:
            out[day] = row
    return sorted(out.values())


def _csi(lo, hi):
    lo = max(lo, date(2005, 4, 8))
    if hi < lo:
        return []
    payload = json.loads(_get(_csi_url(lo, hi)))
    if payload.get("success") is not True:
        raise ValueError("CSI report unavailable")
    out = []
    for entry in payload["data"]:
        if entry["indexCode"] != "000300" or entry["indexNameEn"] != "CSI 300":
            raise ValueError("Wrong CSI series")
        day = datetime.strptime(entry["tradeDate"], "%Y%m%d").date()
        row = _raw(day.isoformat(), [entry[k] for k in feeds.OHLC])
        if row and lo <= day <= hi:
            out.append(row)
    return sorted(out)


def _topix_page(url, page):
    html = _get(url).decode()
    if "998405.T" not in html or not re.search(r"<title[^>]*>TOPIX", html):
        raise ValueError("Wrong Japanese index")
    rows = {}
    for tr in re.findall(r"<tr\b[^>]*>(.*?)</tr>", html, re.S):
        fields = [re.sub(r"<[^>]*>", "", x).strip() for x in
                  re.findall(r"<t[hd]\b[^>]*>(.*?)</t[hd]>", tr, re.S)]
        if len(fields) != 5 or not re.fullmatch(r"\d{4}/\d{1,2}/\d{1,2}", fields[0]):
            continue
        day = datetime.strptime(fields[0], "%Y/%m/%d").date()
        prices = [float(v.replace(",", "")) if v not in ("-", "") else None for v in fields[1:]]
        row = _raw(day.isoformat(), prices)
        if row:
            rows[day] = row
    return rows, f'aria-label="{page + 1}ページへ"' in html


def _topix_windows(lo, hi, existing):
    # Yahoo Japan's first available cash session is 1991-01-04.
    # A full retry needs only the ten revisable sessions and uncovered
    # XJPX dates. A populated but incomplete year must not be skipped.
    lo = max(lo, date(1991, 1, 1))
    frozen = {date.fromisoformat(d) for d in existing[:-10]}
    end = hi
    while end >= lo:
        start = max(lo, date(end.year, 1, 1))
        days = (start + n * DAY for n in range((end - start).days + 1))
        wanted = {d for d in days if d not in frozen and is_session("XJPX", d)}
        if wanted:
            yield min(wanted), max(wanted), wanted
        end = start - DAY


def _topix(lo, hi, warnings, existing=()):
    # 20 observations per page. At one second between requests the
    # published 441-page archive cannot fit the ordinary 360s daily budget.
    started = time.monotonic()
    deadline = started + 360
    rows = {}
    incomplete = False
    for start, end, wanted in _topix_windows(lo, hi, existing):
        base = f"{JP}?from={start:%Y%m%d}&to={end:%Y%m%d}&timeFrame=d"
        page = 1
        while True:
            if time.monotonic() >= deadline:
                warnings.append("archive_time_budget")
                return sorted(rows.values())
            try:
                if rows:
                    transport.SHARED.pause(1)
                chunk, more = _topix_page(f"{base}&page={page}", page)
            except (OSError, SourceBlocked, RuntimeError, ValueError):
                if not rows:
                    raise
                warnings.append("archive_unavailable")
                return sorted(rows.values())
            fresh = {d: r for d, r in chunk.items() if start <= d <= end}
            if not fresh or rows.keys() & fresh.keys():
                warnings.append("archive_incomplete")
                return sorted(rows.values())
            rows.update(fresh)
            if hi - lo > 365 * DAY and len(rows) >= 20:
                deadline = started + 3600
            if not more or min(fresh) == start:
                break
            page += 1
        incomplete |= not wanted.issubset(rows)
    if incomplete:
        warnings.append("archive_incomplete")
    return sorted(rows.values())


def _bid_closes(raw, first, *, minute):
    """Hybrid CNH cut applied to Dukascopy spot metals quoted in thousandths.

    Monthly archives use hourly candles. As in hybrid.cnh, use each day's
    minute archive until the monthly one is published. Require a genuine
    print in the cut hour and the complete time grid, even on holidays.
    """
    seconds, bars = (60, 1440) if minute else (3600, 24 * calendar.monthrange(first.year, first.month)[1])
    data = lzma.decompress(raw)
    if len(data) != bars * cnh.RECORD.size:
        raise ValueError("Incomplete BID archive")
    zero = datetime(first.year, first.month, first.day, tzinfo=UTC)
    result = {}
    for i, (offset, op, close, low, high, volume) in enumerate(cnh.RECORD.iter_unpack(data)):
        if offset != i * seconds:
            raise ValueError("Invalid BID offset")
        local = (zero + timedelta(seconds=offset)).astimezone(cnh.NY)
        if local.hour == 16 and local.weekday() < 5 and volume > 0:
            if not (0 < low <= close <= high and low <= op <= high):
                raise ValueError("Invalid BID candle")
            result[local.date()] = close / 1000
    return result


def _archives(lo, day, current):
    # A few unavailable minute files should not prevent recovering the
    # previous months. The two recent monthly archives give a cold run
    # useful depth even on a slow host, before the remaining day requests.
    recent = []
    while day >= lo and day.replace(day=1) == current:
        if day.weekday() < 5:
            recent.append((day, True))
        day -= DAY
    monthly = []
    while day >= lo:
        first = day.replace(day=1)
        monthly.append((first, False))
        day = first - DAY
    return recent[:1] + monthly[:2] + recent[1:] + monthly[2:]


def _metals(key, lo, hi, now, warnings):
    lo = max(lo, date(2003, 5, 1))  # first Dukascopy intraday files
    local = now.astimezone(cnh.NY)
    day = min(hi, local.date() - DAY if local.hour < 17 else local.date())
    current = now.astimezone(UTC).date().replace(day=1)
    # Prioritise current sessions if an archive host is slow. A subsequent
    # full run can extend the frozen history on the left.
    deadline = time.monotonic() + 360
    out = {}
    failures = 0
    files = _archives(lo, day, current)
    retry_latest = None
    missing = set()
    for i, (first, minute) in enumerate(files):
        if time.monotonic() >= deadline:
            warnings.append("archive_time_budget")
            break
        month = first.replace(day=1)
        part = f"{first.day:02}/BID_candles_min_1.bi5" if minute else "BID_candles_hour_1.bi5"
        url = f"https://www.dukascopy.com/datafeed/{key}/{month.year}/{month.month-1:02}/{part}"
        try:
            out.update(_bid_closes(_get(url), first, minute=minute))
            failures = 0
            missing.discard(first)
            # Only retry the most recent transient failure, once, after
            # another file has established that the publisher recovered.
            if retry_latest is not None:
                files.insert(i + 1, retry_latest)
                retry_latest = None
        except HTTPError as exc:
            if exc.code not in (404, 503) or (exc.headers and exc.headers.get("Retry-After")):
                raise
            missing.add(first)
            if i == 0 and exc.code == 503:
                retry_latest = first, minute
            failures += 1
            if failures == 3:
                if not out:
                    raise
                break
        except (OSError, SourceBlocked):
            if not out:
                raise
            warnings.append("archive_unavailable")
            break
    if missing:
        warnings.append("missing_bid_archive")
    return [[d.isoformat(), None, None, None, v] for d, v in sorted(out.items()) if lo <= d <= hi]


def fetch(ctx, spec, start, end):
    key = spec["id"]
    selected = route(key)
    if not selected or spec["symbol"] != selected["symbol"]:
        raise ValueError("Unverified instrument")
    lo, hi = date.fromisoformat(start), date.fromisoformat(end)
    secondary, warnings, prefix = [], [], []
    if key in METALS:
        primary = _metals(key, lo, hi, ctx.now, warnings)
    elif key == "TOPIX":
        primary = _topix(lo, hi, warnings, spec.get("topix_existing", ()))
    elif key == "CSI300":
        primary = _csi(lo, hi)
        try:
            secondary = _cash(key, lo, hi, ctx.now)
            if not secondary:
                warnings.append("no_second_observations")
        except Exception:
            warnings.append("second_unavailable")
    else:
        primary = _cash(key, lo, hi, ctx.now)
        if len(primary) <= 1:
            warnings.append("short_source_window")
        if primary and key in listed_archive.ARCHIVES and lo < hi:
            try:
                secondary = listed_archive.fetch(_get, key, lo, hi)
                if not secondary:
                    warnings.append("no_second_observations")
                elif lo < date.fromisoformat(primary[0][0]):
                    prefix = secondary
            except Exception:
                # A provider outage cannot substitute for a missing Yahoo close.
                warnings.append("second_unavailable")
    if not primary:
        raise ValueError("No eligible primary observations")
    return dict(primary=primary, secondary=secondary, prefix=prefix, rolls=[], warnings=warnings)
