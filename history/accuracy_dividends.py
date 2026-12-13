"""Reference cash distributions for tracking-error checks. Never adjust a stored close."""
from bisect import bisect_left
from datetime import date, datetime, timedelta, UTC
import json
import math
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from hybrid import transport

# Same listing and quote currency as the stored ETF. No index cash flows inferred.
FUNDS = {"SPY": "SPY", "QQQ": "QQQ", "CSI300_ETF": "510300.SS", "EEM": "EEM"}


def _events(raw, symbol):
    result, = json.loads(raw)["chart"]["result"]
    meta = result["meta"]
    if (meta["symbol"] != symbol or meta["instrumentType"] != "ETF"
            or meta["currency"] != ("CNY" if symbol.endswith(".SS") else "USD")):
        raise ValueError("Unexpected dividend identifier")
    zone = ZoneInfo(meta["exchangeTimezoneName"])
    events = {}
    for entry in result.get("events", {}).get("dividends", {}).values():
        day = datetime.fromtimestamp(entry["date"], zone).date().isoformat()
        amount = float(entry["amount"])
        if day in events or not math.isfinite(amount) or amount <= 0:
            raise ValueError("Invalid distribution")
        events[day] = amount
    return events


def load(book):
    for key, symbol in FUNDS.items():
        days = book.dates(key)
        spec = book.specs.get(key, {})
        if not days or spec.get("feed") != "yahoo" or spec.get("symbol") != symbol:
            continue
        def stamp(day, shift):
            when = date.fromisoformat(day) + timedelta(days=shift)
            return int(datetime(when.year, when.month, when.day, tzinfo=UTC).timestamp())
        history = book.data[key]["d"]
        first = history[max(0, bisect_left(history, days[0]) - 70)]
        query = urlencode(dict(period1=stamp(first, -1), period2=stamp(days[-1], 2),
                               interval="1d", events="div"))
        url = "https://query1.finance.yahoo.com/v8/finance/chart/" + symbol + "?" + query
        try:
            raw = transport.get_bytes(url, headers={"User-Agent": "MacroDesk-History/1.0"}, timeout=12)
            book.dividends[key] = _events(raw, symbol)
        except (OSError, RuntimeError, LookupError, ValueError, TypeError, OverflowError):
            # Without a confirmed ex-date and amount, never waive a breach.
            continue
