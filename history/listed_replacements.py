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
import math
import re
import time
from urllib.error import HTTPError
from urllib.parse import quote
from zoneinfo import ZoneInfo

from hybrid import cnh, duka_guard, transport
from technicals import feeds
from . import metal_bid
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
SNAPSHOTS = {"HSTECH", "PSEI", "SET", "FTXIN9"}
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
        if key == "SET":
            note += " The hourly series can miss the closing auction. No verified archive join."
        if key == "FTXIN9":
            note += " Hourly snapshots do not verify the daily cash close. No approved archive feed."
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
    if url.startswith((metal_bid.ARCHIVE, cnh.CHART)):
        return metal_bid.direct(url)

    def stop_on_refusal(delay, error):
        if isinstance(error, HTTPError) and error.code in (403, 429):
            raise SourceBlocked(f"http_{error.code}", "Public quote refused") from None
    with transport.SHARED.on_backoff(stop_on_refusal):
        return transport.get_bytes(url, headers={"User-Agent": "MacroDesk-History/1.0 (public quotes)"}, timeout=25)


def _cash(key, lo, hi, now):
    """None denotes exactly one still-forming snapshot. Empty data stays distinct."""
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
    # ^KS200 is a snapshot. Once Seoul opens, a request ending just after
    # Friday can contain valid metadata with no timestamp or quote columns.
    if (key == "KOSPI200" and not result.get("timestamp")
            and result.get("indicators", {}).get("quote") in ([], [{}])):
        return []
    # The same snapshots answer a long explicit window with metadata but no
    # timestamp column while their session is open (seen 14 Dec 05:40Z on a
    # full run). Ask the short window, which returns the single forming stamp.
    if (key in SNAPSHOTS and not result.get("timestamp") and hi - lo > 365 * DAY
            and result.get("indicators", {}).get("quote") in ([], [{}])):
        return _cash(key, hi - 35 * DAY, hi, now)
    active = feeds.forming_day(meta, zone, int(now.timestamp()))
    quote_rows = result["indicators"]["quote"][0]
    out = {}
    forming = False
    for stamp, *prices in zip(result["timestamp"], *(quote_rows[k] for k in feeds.OHLC), strict=True):
        day = datetime.fromtimestamp(stamp, zone).date()
        # Yahoo lists XIN9.FGI under Europe/London with a 08:00-16:30 UTC
        # "regular" period although the A50 trades in China hours, so a
        # dated same-day snapshot can precede that period. A single same-day
        # stamp beyond the expected session can never supply that session.
        if (key in SNAPSHOTS and len(result["timestamp"]) == 1 and day > hi
                and day == now.astimezone(zone).date()):
            forming = True
        if not lo <= day <= hi or (active is not None and day >= active.date()):
            continue
        if key == "HSTECH" and day < date(2020, 7, 27):
            continue
        row = _raw(day.isoformat(), prices)
        if row:
            out[day] = row
    return None if forming else sorted(out.values())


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


def _bid_closes(raw, first, *, minute, key=""):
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
    result, rejected = {}, set()
    last = previous = None
    for i, (offset, op, close, low, high, volume) in enumerate(cnh.RECORD.iter_unpack(data)):
        if offset != i * seconds:
            raise ValueError("Invalid BID offset")
        local = (zero + timedelta(seconds=offset)).astimezone(cnh.NY)
        if local.hour != 16 or local.weekday() >= 5 or not math.isfinite(volume) or volume <= 0:
            continue
        day = local.date()
        anchor = previous if last and day - last <= 3 * DAY else None
        issue = duka_guard.reason(key, op / 1000, high / 1000, low / 1000, close / 1000, previous=anchor)
        if issue:
            # No earlier minute may stand in for a bad final minute.
            duka_guard.note(key, day, issue, "bi5")
            rejected.add(day)
            result.pop(day, None)
        elif day not in rejected:
            last, previous = day, close / 1000
            result[day] = previous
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


def _terminal(exc):
    return (isinstance(exc, (SourceBlocked, RuntimeError)) or
            isinstance(exc, HTTPError) and (exc.code in (401, 403, 429) or
                                             exc.headers and exc.headers.get("Retry-After")))


def _metals(key, lo, hi, now, warnings, *, full=False):
    lo = max(lo, date(2003, 5, 1))
    local = now.astimezone(cnh.NY)
    day = min(hi, local.date() - DAY if local.hour < 17 else local.date())
    if day < lo:
        return []
    current = now.astimezone(UTC).date().replace(day=1)
    deadline = time.monotonic() + 360
    out = {}

    def rows():
        return [[d.isoformat(), None, None, None, v] for d, v in sorted(out.items()) if lo <= d <= day]

    # A single hourly page covers several years. Start here on a backfill
    # instead of spending the time budget on hundreds of monthly files.
    deep = full or (day - lo).days >= 180
    if deep:
        try:
            metal_bid.chart(key, lo, day, deadline, _get, out)
        except (OSError, SourceBlocked, ValueError, RuntimeError) as exc:
            if _terminal(exc) and not out:
                raise
            warnings.append("bid_chart_unavailable")
            if _terminal(exc):
                return rows()
        if out:
            warnings.append("bid_chart_hourly")
            # Extend only to the left of chart coverage. Never overwrite
            # verified hours or substitute an earlier print on a short day.
            day_before = min(out) - DAY
            if day_before < lo:
                return rows()
        else:
            day_before = day
    else:
        day_before = day

    files = _archives(lo, day_before, current)
    failures = 0
    retry_latest = last_error = None
    missing = set()
    for i, (first, minute) in enumerate(files):
        if time.monotonic() >= deadline:
            warnings.append("archive_time_budget")
            break
        month = first.replace(day=1)
        part = f"{first.day:02}/BID_candles_min_1.bi5" if minute else "BID_candles_hour_1.bi5"
        url = f"{metal_bid.ARCHIVE}{key}/{month.year}/{month.month-1:02}/{part}"
        try:
            native = _bid_closes(_get(url), first, minute=minute, key=key)
            for d, value in native.items():
                if lo <= d <= day_before:
                    out.setdefault(d, value)
            failures = 0
            missing.discard(first)
            if retry_latest is not None:
                files.insert(i + 1, retry_latest)
                retry_latest = None
        except (OSError, SourceBlocked, RuntimeError, ValueError, lzma.LZMAError) as exc:
            if _terminal(exc):
                if not out:
                    raise
                warnings.append("archive_unavailable")
                return rows()
            last_error = exc
            missing.add(first)
            if i == 0 and isinstance(exc, HTTPError) and exc.code == 503:
                retry_latest = first, minute
            failures += 1
            if failures == 3:
                break

    # A failed monthly file can hide the entire ten-session revision window.
    # The same publisher's hourly BID is eligible for missing cuts only.
    if not deep and (missing or not out):
        before = len(out)
        try:
            metal_bid.chart(key, lo, day, deadline, _get, out)
        except (OSError, SourceBlocked, ValueError, RuntimeError):
            if not out:
                raise
        if len(out) > before:
            warnings.append("bid_chart_hourly")
    if missing:
        warnings.append("missing_bid_archive")
    if not out and last_error:
        raise last_error
    return rows()


def fetch(ctx, spec, start, end):
    key = spec["id"]
    selected = route(key)
    if not selected or spec["symbol"] != selected["symbol"]:
        raise ValueError("Unverified instrument")
    lo, hi = date.fromisoformat(start), date.fromisoformat(end)
    secondary, warnings, prefix = [], [], []
    if key in METALS:
        # An alternate encoding is not independent corroboration of a
        # quarantined cut. Leave the date out and forward the private event.
        with duka_guard.capture() as rejected:
            primary = _metals(key, lo, hi, ctx.now, warnings, full=getattr(ctx, "full", False))
        excluded = {event["date"] for event in rejected}
        primary = [row for row in primary if row[0] not in excluded]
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
        forming = primary is None
        if forming:
            # Some snapshots omit the trading period. In all cases require
            # the writer's own completed-session cutoff for this calendar.
            from .engine import observation
            if observation(spec, ctx.now)[0] != end:
                raise ValueError("Wrong snapshot cutoff")
            primary = []
        if len(primary) <= 1:
            warnings.append("short_source_window")
        # A still-forming Korean session must neither enter the shard nor
        # suppress the independent archive. Only merge can validate the pin.
        revisit = key == "KOSPI200" and not primary and spec.get("stored_ks200_day") == end
        if key in listed_archive.ARCHIVES and (forming or (primary or revisit) and lo < hi):
            try:
                secondary = listed_archive.fetch(_get, key, lo, hi)
                if not secondary:
                    warnings.append("no_second_observations")
                elif not forming and (revisit or lo < date.fromisoformat(primary[0][0])):
                    prefix = secondary
            except Exception:
                # A provider outage cannot substitute for a missing Yahoo close.
                warnings.append("second_unavailable")
        if revisit and secondary:
            return dict(primary=[], secondary=secondary, prefix=prefix, rolls=[], warnings=warnings,
                        recheck_ks200=True)
        if forming:
            # Only merge can verify the prior immutable shard. Never treat a
            # request error, an empty response or a missing close as a revisit.
            return dict(primary=[], secondary=secondary, prefix=[], rolls=[], warnings=warnings,
                        forming_snapshot=True)
    if not primary:
        raise ValueError("No eligible primary observations")
    return dict(primary=primary, secondary=secondary, prefix=prefix, rolls=[], warnings=warnings)
