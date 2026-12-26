"""Independent C28 raw-bar replay. Standard library only, offline, no saved price series.

Run with C28_WORK pointing to the directory containing raw/{fx,other}.
Inputs are checked against the URL, timestamp and SHA-256 in the study receipts.
All probabilities equally weight entry dates. Counts are unweighted pair-windows.
"""
import csv
import hashlib
import json
import math
import os
import statistics
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import NamedTuple
from urllib.parse import parse_qsl, urlsplit
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parents[1]
RAW = Path(os.getenv("C28_WORK", "/workspace/scratch/c28")) / "raw"
NY = ZoneInfo("America/New_York")
WARMUP, START, END = date(2017, 1, 1), date(2019, 1, 1), date(2026, 12, 24)
H = 21
FX = "EURUSD USDJPY GBPUSD USDCHF AUDUSD NZDUSD USDCAD USDSEK USDNOK".split()
SINGLE = FX[:2]
UNCONFIRMED = {("AUDUSD", date(2020, 3, 9)), ("NZDUSD", date(2020, 3, 9)),
               ("USDNOK", date(2022, 1, 18))}
YAHOO = {"SPX": "^GSPC", "US10Y": "^TNX"}


class Day(NamedTuple):
    d: date
    close: float
    high: float
    low: float
    close_ok: bool
    range_ok: bool


def verified_bytes(group, row):
    url = row["url"]
    file = RAW / group / urlsplit(url).hostname / hashlib.sha256(url.encode()).hexdigest()
    meta = json.loads(file.with_suffix(".json").read_text())
    payload = file.read_bytes()
    fields = ("url", "sha256", "utc") if group == "fx" else ("url", "sha256", "status", "retrieved_utc")
    if any(str(meta[k]) != row[k] for k in fields):
        raise ValueError(f"Sidecar mismatch for {url}")
    if hashlib.sha256(payload).hexdigest() != row["sha256"]:
        raise ValueError(f"Digest mismatch for {url}")
    return payload


def fx_pages():
    pages = defaultdict(list)
    with (HERE / "fx_receipts.csv").open() as src:
        for row in csv.DictReader(src):
            u = urlsplit(row["url"])
            if u.hostname != "freeserv.dukascopy.com":
                continue
            q = dict(parse_qsl(u.query))
            sym = q.get("instrument", "").replace("/", "")
            kind = q.get("interval"), q.get("offer_side"), q.get("limit")
            if sym not in FX or kind != ("1HOUR", "BID", "30000"):
                continue
            end_ms = int(q["last_update"])
            if datetime.fromtimestamp(end_ms / 1000, timezone.utc).date() >= WARMUP:
                pages[sym].append((end_ms, row, q["jsonp"]))
    return pages


def fx_days(sym, pages):
    hours = defaultdict(list)
    cutoff = None
    for end_ms, row, callback in sorted(pages, reverse=True):
        if cutoff is not None and end_ms != cutoff - 1000:
            raise ValueError(f"Nonconsecutive page in {sym}")
        body = verified_bytes("fx", row)
        prefix = (callback + "(").encode()
        if not body.startswith(prefix) or not body.endswith(b");"):
            raise ValueError("Unexpected JSONP envelope")
        page = json.loads(body[len(prefix):-2])
        for ts, o, h, l, c, v in page:
            if ts % 3_600_000 or ts > end_ms or (cutoff is not None and ts >= cutoff):
                raise ValueError(f"Invalid hour or ordering in {sym}")
            cutoff = ts
            if not (v > 0 and 0 < l <= min(o, c) <= max(o, c) <= h):
                continue
            ny = datetime.fromtimestamp(ts / 1000, NY)
            label = ny.date() + timedelta(days=int(ny.hour >= 17))
            if not WARMUP <= label <= END or label.weekday() >= 5:
                continue
            if (label.month, label.day) not in ((12, 25), (1, 1)):
                hours[label].append((ny, c, h, l))
    if not hours or min(hours).year != WARMUP.year or max(hours) != END:
        raise ValueError(f"Incomplete raw history for {sym}")
    for d, bars in sorted(hours.items()):
        last, c, _, _ = bars[0]  # pages and records both descend
        if last.date() != d:
            continue
        h = max(b[2] for b in bars)
        l = min(b[3] for b in bars)
        complete = last.hour == 16
        good = complete and len(bars) >= 18 and h > l and (sym, d) not in UNCONFIRMED
        yield Day(d, c, h, l, complete, good)


def yahoo_days(sym):
    with (HERE / "other_captures.csv").open() as src:
        row, = (r for r in csv.DictReader(src) if r["markets"] == sym and r["status"] == "200"
                and urlsplit(r["url"]).hostname == "query1.finance.yahoo.com")
    result, = json.loads(verified_bytes("other", row))["chart"]["result"]
    if result["meta"]["symbol"] != YAHOO[sym]:
        raise ValueError(f"Wrong Yahoo symbol for {sym}")
    tz = ZoneInfo(result["meta"]["exchangeTimezoneName"])
    quotes, = result["indicators"]["quote"]
    prev = None
    for i, ts in enumerate(result["timestamp"]):
        d = datetime.fromtimestamp(ts, tz).date()
        if not WARMUP <= d <= END or d.weekday() >= 5:
            continue
        o, h, l, c, v = (quotes[k][i] for k in ("open", "high", "low", "close", "volume"))
        if c is None:
            continue
        if sym == "US10Y":
            o, h, l, c = (None if x is None else round(x * 100, 4) for x in (o, h, l, c))
        if h == l and prev == c and not v:
            continue
        prev = c
        good = None not in (o, h, l) and h > l and l <= o <= h and l <= c <= h
        limit = 50 if sym == "US10Y" else c / 4
        good = good and h - max(o, c) <= limit and min(o, c) - l <= limit
        yield Day(d, c, h, l, True, good)


def paths(sym, series):
    """Each observation is (start date, high, low, finish, RV regime) in expected moves."""
    lookback, floor = {"SPX": (21, .0005), "US10Y": (60, .25)}.get(sym, (21, .0001))
    change = (lambda a, b: a - b) if sym == "US10Y" else (lambda a, b: math.log(a / b))
    days = list(series)
    changes, sds = [], []
    if not days or days[0].d.year != WARMUP.year or days[-1].d != END:
        raise ValueError(f"Incomplete session coverage for {sym}")
    if any(b.d <= a.d for a, b in zip(days, days[1:])):
        raise ValueError(f"Non-increasing dates for {sym}")
    for i, entry in enumerate(days[:-H]):
        if not i or (entry.d - days[i-1].d).days > 7:
            changes, sds = [], []
            continue
        changes.append(change(entry.close, days[i-1].close))
        if len(changes) < lookback:
            continue
        sd = max(floor, statistics.stdev(changes[-lookback:]))
        sds.append(sd)
        if entry.d < START or not entry.close_ok:
            continue
        future = days[i+1:i+H+1]
        if any(not b.range_ok or (b.d - a.d).days > 7
               for a, b in zip(days[i:i+H], future)):
            continue
        regime = None
        if sym in SINGLE and len(sds) > 252:
            regime = "low" if sd < statistics.median(sds[-253:-1]) else "high"
        move = sd * math.sqrt(H)
        values = max(x.high for x in future), min(x.low for x in future), future[-1].close
        hi, lo, end = (change(v, entry.close) / move for v in values)
        if not lo <= end <= hi:
            raise ValueError(f"Finish outside observed path for {sym} on {entry.d}")
        yield entry.d, hi, lo, end, regime


def summarize(sym, sample, k, state="all"):
    events = defaultdict(list)
    for d, hi, lo, end, regime in sample:
        if state == "all" or regime == state:
            events[d].append((hi >= k, lo <= -k, end > k, end < -k, lo > -k and hi < k))
    by_day = [tuple(map(sum, zip(*rows))) for rows in events.values()]
    counts = tuple(map(sum, zip(*by_day)))
    rates = [statistics.fmean(count / len(rows) for count, rows in zip(col, events.values()))
             for col in zip(*by_day)]
    up, dn, fin_up, fin_dn, _ = rates
    probabilities = rates + [fin_up / up if up else None, fin_dn / dn if dn else None]
    return [sym, state, H, k, len(events), sum(map(len, events.values())), *counts,
            *("" if p is None else f"{p:.10f}" for p in probabilities)]


def main():
    pages = fx_pages()
    fx = {s: list(paths(s, fx_days(s, pages[s]))) for s in FX}
    basket = [item for rows in fx.values() for item in rows]
    output = [summarize("G10USD", basket, k) for k in (.5, 1, 2, 3)]
    for sym in SINGLE:
        output.extend(summarize(sym, fx[sym], k) for k in (.5, 1, 2, 3))
        output.extend(summarize(sym, fx[sym], 1, state) for state in ("low", "high"))
    for sym in YAHOO:
        output.append(summarize(sym, paths(sym, yahoo_days(sym)), 1))
    with (HERE / "blind.csv").open("w", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(("market", "rv_state", "h", "k", "n_dates", "n_windows", "up_hits",
                         "down_hits", "up_finishes", "down_finishes", "survivals", "p_touch_up",
                         "p_touch_down", "p_finish_up", "p_finish_down", "p_survive",
                         "p_finish_up_given_touch", "p_finish_down_given_touch"))
        writer.writerows(output)


if __name__ == "__main__":
    main()
