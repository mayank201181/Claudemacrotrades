#!/usr/bin/env python3
"""Blind first-close cross-check. Requires only the public release ledger and raw quotes.

Usage: C33_WORK=/path/to/cache python verify_first_close.py --events events.csv --out /tmp/first.csv
The default uses regular bells and checks the full OHLC range. For the
subsequent sensitivity check, add --reconcile and choose a separate output.
It uses exchange_calendars (tested with 4.13.4) for XHKG half days and keeps
finite positive KOSPI closes even where the intraday range is uninformative.
This is the gross, unpaired sample. A repeated destination close can enter twice
if two separate event dates lead to it. The report flags repeated destination days.
"""
import argparse
import csv
import hashlib
import io
import json
import math
import os
from bisect import bisect_left
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from statistics import mean, median
from zipfile import ZipFile
from zoneinfo import ZoneInfo

import pandas as pd

SPECS = {
    "HSI": ("Asia/Hong_Kong", "%5EHSI", 9),
    "TAIEX": ("Asia/Taipei", "%5ETWII", 9),
    "KOSPI": ("Asia/Seoul", "%5EKS11", 9),
    "AUDUSD": ("America/New_York", "AUDUSD%3DX", 1),
}
SWITCH = date(2026, 10, 1)


def get_chart(work, symbol, suffix):
    url = "https://query1.finance.yahoo.com/v8/finance/chart/" + symbol + "?" + suffix
    obj = work / "md/source/raw/query1.finance.yahoo.com" / hashlib.sha256(url.encode()).hexdigest()
    result = json.loads(obj.read_bytes())["chart"]["result"][0]
    bars = pd.DataFrame(result["indicators"]["quote"][0])
    bars["time"] = result["timestamp"]
    return bars


def close_time(label, day):
    if label == "HSI":
        return time(16, 10) if day >= date(2016, 7, 25) else time(16)
    if label == "KOSPI":
        return time(15, 30) if day >= date(2016, 8, 1) else time(15)
    return time(13, 30) if label == "TAIEX" else time(17)


def oanda_audusd(work):
    with ZipFile(work / "intraday_raw/AUDUSD.zip") as z:
        for path in sorted(z.namelist()):
            if "/D/" in path and path.endswith(".parquet"):
                frame = pd.read_parquet(io.BytesIO(z.read(path)))
                yield from frame.itertuples()


def hk_short_closes():
    """Only shortened sessions override the regular schedule, with a 10m buffer."""
    import exchange_calendars as xcals

    cal = xcals.get_calendar("XHKG", start="2005-01-01", end="2026-12-31")
    bells = cal.schedule["close"].dt.tz_convert("Asia/Hong_Kong")
    return {stamp.date(): (stamp + timedelta(minutes=10)).time()
            for stamp in bells if stamp.time() < time(16)}


def sessions(work, label, reconcile=False):
    zone, symbol, _ = SPECS[label]
    tz = ZoneInfo(zone)
    half_days = hk_short_closes() if reconcile and label == "HSI" else {}
    if label == "AUDUSD":
        bars = get_chart(work, symbol, "interval=1h&range=729d")
        streams = (("oanda", oanda_audusd(work)), ("hourly", bars.itertuples()))
    else:
        query = ("interval=1d&period1=-2208988800&period2=1798156800"
                 "&events=div%2Csplits&includeAdjustedClose=true")
        streams = (("daily", get_chart(work, symbol, query).itertuples()),)
    for source, stream in streams:
        for bar in stream:
            if reconcile and label == "KOSPI":
                # A close-to-close return needs the quoted close alone.
                if not (math.isfinite(bar.close) and bar.close > 0):
                    continue
            elif not (0 < bar.low <= bar.close <= bar.high and bar.low <= bar.open <= bar.high
                      and math.isfinite(bar.high) and bar.high > bar.low):
                continue
            stamp = datetime.fromtimestamp(bar.time, tz)
            day = stamp.date()
            if source == "oanda":
                day += timedelta(days=1)
                if bar.volume <= 0 or stamp.time() != time(17) or day >= SWITCH:
                    continue
            if source == "hourly" and (day < SWITCH or stamp.time() != time(16)):
                continue
            if label == "AUDUSD" and (day.month, day.day) in ((1, 1), (12, 25)):
                continue
            if day.year < 2005 or day.weekday() >= 5:
                continue
            bell = half_days.get(day, close_time(label, day))
            yield datetime.combine(day, bell, tz), source, bar.close


def check(work, label, events, reconcile=False):
    quotes = sorted(sessions(work, label, reconcile))
    bells = [q[0].astimezone(timezone.utc) for q in quotes]
    if len(set(bells)) != len(bells):
        raise ValueError("Duplicate session for " + label)
    floor = 1.0 if label == "AUDUSD" else 2.0
    moves = {}
    for i in range(1, len(quotes)):
        day, feed, price = quotes[i]
        prev, last_feed, base = quotes[i - 1]
        if feed == last_feed and (day.date()-prev.date()).days <= 10:
            moves[i] = (price - base) / abs(base) * 10000.0
    for e in events:
        if int(e["kind"]) != SPECS[label][2] or e["precision"] == "retrospective":
            continue
        t = datetime.fromisoformat(f'{e["date"]}T{e["time_utc"]}+00:00')
        row = dict(symbol=label, kind=e["kind"], date=e["date"], time_utc=e["time_utc"],
                   precision=e["precision"], session=None, status="ok", lower=None, raw_z=None)
        i = bisect_left(bells, t)
        if i == len(bells) or bells[i]-t > timedelta(days=7):
            row["status"] = "close_gap"
        elif t == bells[i]:
            row["status"] = "bell_tie"
        elif i not in moves:
            row["status"] = "return_gap"
        else:
            day = quotes[i][0].date()
            prior = []
            for j in range(i-1, -1, -1):
                if (day - quotes[j][0].date()).days > 63:
                    break
                if j in moves:
                    prior.append(abs(moves[j]))
                    if len(prior) == 21:
                        break
            if len(prior) < 21:
                row["status"] = "insufficient_history"
            else:
                scale = max(floor, 1.2533 * mean(prior))
                row.update(session=day.isoformat(), lower=int(moves[i] < 0), raw_z=moves[i]/scale)
        yield row


def summarize(rows):
    for label in SPECS:
        group = [r for r in rows if r["symbol"] == label]
        keep = [r for r in group if r["status"] == "ok"]
        print(label, len(group), "events", [(r["date"], r["status"]) for r in group if r not in keep])
        duplicate = {k for k, n in Counter(r["session"] for r in keep).items() if n > 1}
        if duplicate:
            print("Repeated close", [(r["date"],r["session"]) for r in keep if r["session"] in duplicate])
        for name, sample in (("all", keep), ("through 2018", [r for r in keep if r["date"] < "2019"]),
                             ("from 2019", [r for r in keep if r["date"] >= "2019"])):
            if sample:
                hits = sum(r["lower"] for r in sample)
                z = median(r["raw_z"] for r in sample)
                print(f" {name}: {hits}/{len(sample)} lower ({hits/len(sample):.5%}), median {z:+.12g}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--events", type=Path, default=Path(__file__).with_name("events.csv"))
    ap.add_argument("--work", type=Path, default=os.environ.get("C33_WORK"))
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--reconcile", action="store_true",
                    help="Use shortened XHKG bells and accept standalone positive KOSPI closes")
    args = ap.parse_args()
    if not args.work:
        ap.error("Specify --work or set C33_WORK")
    if args.out.resolve() == args.events.resolve():
        ap.error("Choose an output file different from the ledger")
    with args.events.open(encoding="utf-8-sig", newline="") as f:
        events = list(csv.DictReader(f))
    rows = [r for label in SPECS for r in check(args.work, label, events, args.reconcile)]
    with args.out.open("w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    summarize(rows)


if __name__ == "__main__":
    main()
