"""Private Dukascopy spot BID reads. Same instrument and exact completed New York hour."""
from copy import copy
from datetime import UTC, datetime, timedelta
import json
import math
import time
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, build_opener

from hybrid import cnh, duka_guard, transport

from .blocked import SourceBlocked

ARCHIVE = "https://datafeed.dukascopy.com/datafeed/"
DAY = timedelta(days=1)
HOUR_MS = 3_600_000


class _DirectOnly(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def direct(url):
    """Refuse redirects, including the old www host's downgrade to HTTP."""
    if not url.startswith((ARCHIVE, cnh.CHART)):
        raise ValueError("Unexpected spot BID endpoint")
    # Keep the desk's shared host locks, cool-down state and time budget.
    # Override the opener for this request alone, never the global scheduler.
    client = copy(transport.SHARED)
    client.opener = build_opener(_DirectOnly()).open

    def stop(delay, error):
        if isinstance(error, HTTPError):
            if error.code in (401, 403, 429):
                raise SourceBlocked(f"http_{error.code}", "Spot BID access refused") from None
            if error.code == 503 or (error.headers and error.headers.get("Retry-After")):
                raise error

    with client.on_backoff(stop):
        headers = {"User-Agent": "MacroDesk-History/1.0 (+public accuracy checks)"}
        if url.startswith(cnh.CHART):
            headers["Referer"] = "https://freeserv.dukascopy.com/"
        try:
            return client.fetch(url, headers=headers, timeout=25)
        except RuntimeError:
            # Shared provider cooldown. Do not switch hosts or retry.
            raise SourceBlocked("cooldown", "Spot BID feed cooling down") from None


def _hourly(raw, key, first, last):
    raw = raw.strip()
    if not raw.startswith(b"a45(") or not raw.endswith(b");"):
        raise ValueError("Unexpected BID chart envelope")
    rows = json.loads(raw[4:-2])
    if not isinstance(rows, list) or len(rows) > 30000:
        raise ValueError("Unexpected BID chart length")
    # Do not round timestamps. The chart is labelled by interval start in
    # UTC milliseconds. Ignore every hour other than 16:00–17:00 in New York.
    cuts = {}
    for row in rows:
        if not isinstance(row, list) or len(row) != 6:
            raise ValueError("Unexpected BID chart schema")
        stamp, op, high, low, close, volume = row
        if type(stamp) is not int or not 0 < stamp < 10**13 or stamp % HOUR_MS:
            raise ValueError("Unaligned BID chart hour")
        local = datetime.fromtimestamp(stamp // 1000, UTC).astimezone(cnh.NY)
        day = local.date()
        if not first <= day <= last or local.weekday() >= 5 or local.hour != 16:
            continue
        if not isinstance(volume, (int, float)) or not math.isfinite(volume) or volume <= 0:
            continue
        if day in cuts:
            raise ValueError("Duplicate BID cut hour")
        cuts[day] = (op, high, low, close)
    result = {}
    previous = None
    for day, candle in sorted(cuts.items()):
        anchor = result[previous] if previous and day - previous <= 3 * DAY else None
        issue = duka_guard.reason(key, *candle, previous=anchor)
        if issue:
            duka_guard.note(key, day, issue, "chart")
            continue
        result[day] = candle[-1]
        previous = day
    return result, min((row[0] for row in rows), default=None)


def chart(key, lo, hi, deadline, get, out):
    """Page backwards from the newest cut. Never overwrite a native print."""
    cutoff = datetime.combine(hi + DAY, datetime.min.time(), UTC).replace(hour=4)
    cursor = int(cutoff.timestamp()) * 1000
    first = int(datetime.combine(lo, datetime.min.time(), UTC).timestamp()) * 1000
    for page in range(16):
        if cursor < first:
            return
        if time.monotonic() >= deadline:
            raise TimeoutError("Spot BID chart budget")
        if page:
            transport.SHARED.pause(2)
        limit = min(30000, (cursor-first)//HOUR_MS + 24)
        query = urlencode(dict(path="chart/json3", instrument=key[:3]+"/USD", offer_side="BID",
                               interval="1HOUR", time_direction="P", last_update=cursor,
                               limit=limit, splits="true", stocks="true", jsonp="a45"))
        selected, earliest = _hourly(get(cnh.CHART + query), key, lo, hi)
        if earliest is None or earliest >= cursor:
            return
        for day, close in selected.items():
            out.setdefault(day, close)
        cursor = earliest - 1000
    raise TimeoutError("Spot BID chart page budget")
