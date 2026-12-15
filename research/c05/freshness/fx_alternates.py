"""Test intraday public alternatives on NY sessions missing a strict 24-hour roll.

One independent day per source, with no cross-source joins or imputed hours.
No credentialed endpoint or retries on refusal. Counts and timestamps only.
"""

import csv
import datetime as dt
import json
import lzma
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote, urlencode

from hybrid import cnh_repair, market_sources, transport
from scripts.trendlabels import trendlabels as tl
from technicals import feeds

UTC = dt.timezone.utc


def get(url):
    def skip(_, reason):
        if reason:
            raise reason

    with transport.SHARED.on_backoff(skip):
        return transport.get_bytes(url, timeout=18)


def minutes(symbol, begin, end):
    # Current month is not necessarily available in hourly BI5 archives.
    for day in (begin.date(), end.date()):
        base = dt.datetime.combine(day, dt.time(), UTC)
        url = (
            f"https://datafeed.dukascopy.com/datafeed/{symbol}/"
            f"{day.year}/{day.month - 1:02}/{day.day:02}/BID_candles_min_1.bi5"
        )
        blob = get(url)
        if not blob:
            continue
        raw = lzma.decompress(blob)
        if len(raw) != 1440 * cnh_repair.RECORD.size:
            raise ValueError("Incomplete public BI5 file")
        for i, (offset, op, cl, lo, hi, vol) in enumerate(cnh_repair.RECORD.iter_unpack(raw)):
            if offset != i * 60:
                raise ValueError("Unexpected offset")
            if vol > 0 and 0 < lo <= min(op, cl) <= max(op, cl) <= hi:
                yield base + dt.timedelta(seconds=offset)


def quarter_hours(symbol, begin, end):
    params = dict(period1=int(begin.timestamp()), period2=int(end.timestamp()), interval="15m")
    url = market_sources.YAHOO + quote(feeds.yahoo_ticker(symbol), safe="") + "?" + urlencode(params)
    data = json.loads(get(url))["chart"]["result"][0]
    if not feeds.yahoo_matches(symbol, data["meta"]) or data["meta"]["dataGranularity"] != "15m":
        raise ValueError("Instrument or frequency")
    values = data["indicators"]["quote"][0]
    for i, stamp in enumerate(data["timestamp"]):
        raw = [values[key][i] for key in feeds.OHLC]
        if all(tl._num(x) for x in raw):
            op, hi, lo, cl = raw
            if 0 < lo <= min(op, cl) <= max(op, cl) <= hi:
                yield dt.datetime.fromtimestamp(stamp, UTC)


def collect(rows, source):
    output = []
    for row in rows:
        sym = row["asset"]
        record = dict(
            symbol=sym, source=source.__name__, day=row["expected"], retrieved_utc=dt.datetime.now(UTC).isoformat()
        )
        output.append(record)
        day = dt.date.fromisoformat(row["expected"])
        end = dt.datetime.combine(day, dt.time(17), tl.NY).astimezone(UTC)
        start = end - dt.timedelta(hours=24)
        try:
            stamps = {t for t in source(sym, start, end) if start <= t < end}
            observed = {t.replace(minute=0, second=0) for t in stamps}
            record.update(
                intraday_prints=len(stamps),
                hours=len(observed),
                first_hour=start in observed,
                cut_hour=(end - dt.timedelta(hours=1)) in observed,
            )
        except HTTPError as exc:
            record.update(error=type(exc).__name__, code=exc.code)
            if exc.code in {401, 403, 429}:
                break
        except Exception as exc:
            record.update(error=type(exc).__name__)
            if "403" in str(exc):
                record["code"] = 403
                break
    return output


if __name__ == "__main__":
    with Path(sys.argv[1]).open() as f:
        rows = sorted(csv.DictReader(f), key=lambda r: -int(r["duka_n"]))
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda fn: collect(rows, fn), [minutes, quarter_hours]))
    print(json.dumps([row for block in results for row in block], indent=2))
