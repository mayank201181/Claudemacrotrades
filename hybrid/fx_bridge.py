"""Provisional noon-New-York FX observations. All prices stay in the private vault."""
from datetime import date, datetime, time, timedelta, timezone
from functools import lru_cache
import json
from math import isfinite
from statistics import median
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from pandas.tseries.holiday import USFederalHolidayCalendar

from .cnh import CHART
from . import duka_guard
from .transport import get_bytes

NY = ZoneInfo("America/New_York")
DAY = timedelta(days=1)
# Verified two-sided OTC spot instruments, quoted in the H.10 series direction.
DUKASCOPY_PAIRS = frozenset("""
    EURUSD GBPUSD AUDUSD NZDUSD USDJPY USDCAD USDCHF USDSEK USDNOK USDMXN
    USDZAR USDSGD USDTHB USDHKD USDDKK
""".split())
PROVIDER = "Dukascopy hourly bid/ask opening midpoint"
NOON = "12:00 America/New_York"


@lru_cache(maxsize=8)
def holidays(year):
    return frozenset(t.date() for t in USFederalHolidayCalendar().holidays(
        start=date(year, 1, 1), end=date(year, 12, 31)))


def expected_session(end):
    while end.weekday() >= 5 or end in holidays(end.year):
        end -= DAY
    return end.isoformat()


def cross_status(*legs):
    reasons = {leg.get("bridge_status") for leg in legs}
    return next((s for s in ("not_enabled", "no_quote", "source_error") if s in reasons), None)


def session(stamp, start, end):
    t = datetime.fromtimestamp(stamp / 1000, timezone.utc).astimezone(NY)
    d = t.date()
    if t.time() == time(12) and start <= d <= end and d.weekday() < 5 and d not in holidays(d.year):
        return d.isoformat()
    return None


def valid(row):
    return all(isinstance(x, (int, float)) and isfinite(x) and x > 0 for x in row)


def duka_open(rows, start, end, symbol=""):
    result = {}
    for row in duka_guard.chart(symbol, rows):
        if not row or len(row) != 6:
            continue
        stamp, op, high, low, close, volume = row
        day = session(stamp, start, end)
        if day and valid((op, high, low, close, volume)) and low <= min(op, close) <= max(op, close) <= high:
            result[day] = op
    return result


def bid_ask(bids, asks):
    return {d: (bid + asks[d]) / 2 for d, bid in bids.items()
            if d in asks and bid <= asks[d] < bid * 1.01}


def dukascopy(symbol, start, end):
    until = datetime.combine(end + DAY, time(), timezone.utc)
    limit = min(5000, ((end - start).days + 2) * 24)
    def side(which):
        params = dict(path="chart/json3", instrument=symbol[:3] + "/" + symbol[3:],
                      offer_side=which, interval="1HOUR", time_direction="P",
                      last_update=int(until.timestamp()*1000), limit=limit,
                      splits="true", stocks="true", jsonp="a55")
        body = get_bytes(CHART + urlencode(params), headers={"Referer": "https://freeserv.dukascopy.com/"},
                         timeout=15).decode().strip()
        if not body.startswith("a55(") or not body.endswith(");"):
            raise ValueError("Invalid two-sided quote envelope")
        return duka_open(json.loads(body[4:-2]), start, end, symbol)
    return bid_ask(side("BID"), side("ASK"))


def yahoo_open(symbol, result, start, end, *, minute=False):
    meta = result["meta"]
    pair = symbol[:3] + "/" + symbol[3:]
    accepted = {symbol + "=X", symbol[3:] + "=X"} if symbol.startswith("USD") else {symbol + "=X"}
    if (meta.get("symbol") not in accepted or meta.get("currency") != symbol[3:]
            or meta.get("instrumentType") != "CURRENCY"
            or pair not in {meta.get("shortName"), meta.get("longName")}):
        raise ValueError("Unverified FX ticker or quotation direction")
    q = result["indicators"]["quote"][0]
    out = {}
    for i, stamp in enumerate(result.get("timestamp", ())):
        day = session(stamp * 1000, start, end)
        if not day:
            continue
        op, high, low, close = (q[k][i] for k in ("open", "high", "low", "close"))
        # Volume is unavailable for this indicative FX tape. Require price movement
        # within this hour instead of treating a frozen local fixing as a noon quote.
        if valid((op, high, low, close)) and (minute or low < high) and low <= min(op,close) <= max(op,close) <= high:
            out[day] = op
    return out


def yahoo(symbol, start, end, *, minute=False):
    def epoch(d):
        return int(datetime.combine(d, time(), timezone.utc).timestamp())
    query = urlencode(dict(interval="1m" if minute else "60m", period1=epoch(start), period2=epoch(end + DAY)))
    url = "https://query1.finance.yahoo.com/v8/finance/chart/" + symbol + "=X?" + query
    obj = json.loads(get_bytes(url, timeout=15))
    return yahoo_open(symbol, obj["chart"]["result"][0], start, end, minute=minute)


def validated_tail(official, cutoff, fetched, end):
    # Prevent ticker substitutions or scale inversions in a vendor response.
    # This broad identity screen never clips or adjusts an admitted tail rate.
    common = sorted(official.keys() & fetched.keys())[-10:]
    if len(common) < 3 or median(abs(fetched[d] / official[d] - 1) for d in common) > .03:
        raise ValueError("Insufficient matching noon history for FX identity check")
    return {d:v for d,v in fetched.items() if cutoff < d <= end.isoformat()}


def tail(symbol, official, cutoff, end, cached=None, cached_yahoo=()):
    """Return observed levels, the subset supplied by Yahoo, and any provider error."""
    values = dict(cached or {})
    yahoo_days = set(cached_yahoo) & values.keys()
    boundary = date.fromisoformat(cutoff)
    if not official or boundary >= end:
        return values, yahoo_days, ""
    if (end - boundary).days > 35:
        return values, yahoo_days, "Official H.10 history unavailable for five weeks"
    sessions = set()
    current = boundary + DAY
    while current <= end:
        if current.weekday() < 5 and current not in holidays(current.year):
            sessions.add(current.isoformat())
        current += DAY
    start = boundary - 21 * DAY
    errors = []
    feed_errors = (OSError, KeyError, IndexError, TypeError, ValueError, RuntimeError)
    if symbol in DUKASCOPY_PAIRS and sessions:
        try:
            quotes = dukascopy(symbol, start, end)
            if sessions & quotes.keys():
                primary = validated_tail(official, cutoff, quotes, end)
                values.update(primary)
                yahoo_days.difference_update(primary)
        except feed_errors as exc:
            errors.append("Dukascopy: " + type(exc).__name__)
    missing_primary = sessions - (values.keys() - yahoo_days)
    if missing_primary:
        try:
            hourly = yahoo(symbol, start, end)
            candidates = missing_primary & hourly.keys()
            if candidates:
                # Yahoo independently labels the currency pair and quotation direction.
                # Apply the overlap identity check where three official matches exist.
                if len(official.keys() & hourly.keys()) >= 3:
                    validated_tail(official, cutoff, hourly, end)
                # A noon hourly candle may have started late. A separate actual noon
                # minute must exist, and cannot be replaced by an adjacent minute.
                days = sorted(date.fromisoformat(d) for d in candidates)
                i = 0
                while i < len(days):
                    first = days[i]
                    while i + 1 < len(days) and days[i + 1] <= first + 6 * DAY:
                        i += 1
                    minutes = yahoo(symbol, first, days[i], minute=True)
                    for day in candidates & minutes.keys():
                        values[day] = minutes[day]
                        yahoo_days.add(day)
                    i += 1
        except feed_errors as exc:
            errors.append("Yahoo: " + type(exc).__name__)
    return values, yahoo_days, " | ".join(errors)
