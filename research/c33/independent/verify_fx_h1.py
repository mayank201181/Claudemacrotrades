#!/usr/bin/env python3
"""Independent first-hour release checks from the event ledger and raw FX files.

Requires Python 3.11+, pandas and pyarrow. Supply --events if events.csv is
not beside this script. Example invocation with C33_WORK pointing at raw data

    python verify_fx_h1.py --events events.csv --out /tmp/fx_check.csv

Only sign indicators, standardized moves, coverage and dates are exported.
No precomputed returns, session calendars or matching tables are used.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import os
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import mean, median
from zipfile import ZipFile
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

NY = ZoneInfo("America/New_York")
CUTOVER = date(2026, 10, 1)
KINDS = {"USDJPY": (4, 3), "USDCHF": (4,)}
SIGN = {4: -1, 3: 1}  # weak payrolls, hot core CPI
WEEKS = range(5, 31)


def read_events(path):
    events, blocked = {k: [] for k in SIGN}, set()
    with path.open(encoding="utf-8-sig", newline="") as source:
        for row in csv.DictReader(source):
            if row["precision"] == "retrospective":
                continue
            blocked.add(date.fromisoformat(row["date"]))
            k = int(row["kind"])
            if k not in events:
                continue
            when = datetime.fromisoformat(f'{row["date"]}T{row["time_utc"]}+00:00')
            if row["precision"] != "minute" or SIGN[k] * float(row["surprise"]) <= 0:
                raise ValueError(f"Check event definition for {k} on {when}")
            events[k].append(when)
    for k, times in events.items():
        if len({t.date() for t in times}) != len(times):
            raise ValueError(f"Multiple events per UTC date for kind {k}")
    return events, blocked


def oanda_parts(archive, interval):
    for member in sorted(archive.namelist()):
        if f"/{interval}/" in member and member.endswith(".parquet"):
            yield pd.read_parquet(io.BytesIO(archive.read(member)), engine="pyarrow")


def good_prices(frame):
    valid = np.isfinite(frame[["open", "high", "low", "close"]]).all(axis=1)
    return (valid & (frame.low > 0) & frame.open.between(frame.low, frame.high)
            & frame.close.between(frame.low, frame.high))


def yahoo_closes(work, symbol):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}%3DX?interval=1h&range=729d"
    raw = work / "md/source/raw/query1.finance.yahoo.com" / hashlib.sha256(url.encode()).hexdigest()
    h1 = json.loads(raw.read_bytes())["chart"]["result"][0]
    local = pd.to_datetime(h1["timestamp"], unit="s", utc=True).tz_convert(NY)
    bars = pd.DataFrame(h1["indicators"]["quote"][0], index=local)
    # No tick-volume requirement on Yahoo's indicative hourly data.
    bars = bars.loc[good_prices(bars)].between_time("16:00", "16:00")
    for t, close in bars.close.items():
        if t.date() >= CUTOVER:
            yield t.date(), close


def oanda_closes(archive):
    for frame in oanda_parts(archive, "D"):
        bars = frame.loc[good_prices(frame) & (frame.volume > 0) & (frame.high > frame.low)]
        for epoch, close in zip(bars.time, bars.close):
            start = datetime.fromtimestamp(epoch, NY)
            day = start.date() + timedelta(days=1)
            if date(2005, 1, 1) <= day < CUTOVER:
                if (start.hour, start.minute) != (17, 0):
                    raise ValueError(f"Unexpected daily start at {start}")
                yield day, close


def daily_moves(archive, work, symbol):
    moves = {}
    for source in (oanda_closes(archive), yahoo_closes(work, symbol)):
        prev = None  # avoid manufacturing a cross-vendor return
        for day, close in sorted(source):
            if day.weekday() >= 5 or (day.month, day.day) in ((1, 1), (12, 25)):
                continue
            if prev is not None:
                if day in moves:
                    raise ValueError(f"Duplicate close day for {symbol} {day}")
                moves[day] = abs(close - prev) * 10000 / abs(prev)
            prev = close
    return moves


def normal(moves, when):
    ny = when.astimezone(NY)
    session = ny.date() + timedelta(days=int(ny.hour >= 17))
    sample = []
    for lag in range(1, 64):
        day = session - timedelta(days=lag)
        if day in moves:
            sample.append(moves[day])
            if len(sample) == 21:
                return max(1.0, 1.2533 * mean(sample))
    return None


def minute_closes(archive, times):
    # Minute stamps are opens. For t through t+1h we need t-1m ... t+59m.
    wanted = np.array(sorted({int(t.timestamp()) + k * 60 for t in times for k in range(-1, 60)}))
    closes = {}
    for part in oanda_parts(archive, "1"):
        if len(part) < 1000:
            continue
        left, right = np.searchsorted(wanted, (part.time.min(), part.time.max() + 1))
        if left == right:
            continue
        bars = part.loc[part.time.isin(wanted[left:right])]
        bars = bars.loc[good_prices(bars) & (bars.volume > 0)]
        for stamp, close in zip(bars.time, bars.close):
            if stamp in closes and closes[stamp] != close:
                raise ValueError(f"Conflicting intraday bars at {stamp}")
            closes[stamp] = close
    return closes


def measure(t, closes, moves):
    epoch = int(t.timestamp())
    start, end = closes.get(epoch - 60), closes.get(epoch + 3540)
    count = sum(epoch + i * 60 in closes for i in range(60))
    if start is None or end is None:
        return "endpoint_missing", count, None, None
    if count < 45:
        return "sparse_hour", count, None, None
    scale = normal(moves, t)
    if scale is None:
        return "insufficient_history", count, None, None
    return "eligible", count, scale, ((end - start) / abs(start)) * 10000 / scale


def match_pool(event, blocked):
    for lag in WEEKS:
        t = event - timedelta(weeks=lag)
        if t.date() not in blocked:
            yield t


def check_symbol(symbol, work, events, blocked):
    targets = [(k, t) for k in KINDS[symbol] for t in sorted(events[k])]
    pools = {t: list(match_pool(t, blocked)) for _, t in targets}
    needed = set(pools).union(*pools.values())
    with ZipFile(work / "intraday_raw" / f"{symbol}.zip") as archive:
        moves = daily_moves(archive, work, symbol)
        closes = minute_closes(archive, needed)
    data = {t: measure(t, closes, moves) for t in needed}
    for k, t in targets:
        status, count, scale, z = data[t]
        row = dict(symbol=symbol, kind=k, date=t.date().isoformat(),
                   time_utc=t.strftime("%H:%M"), status=status, minutes=count,
                   hit=None, aligned_z=None, n_controls=0, control_hit=None,
                   control_dates=None, control_hits=None, control_aligned_z=None)
        if z is not None:
            row.update(status="unmatched", hit=int(SIGN[k]*z > 0), aligned_z=SIGN[k]*z)
            ranked = []
            for c in pools[t]:
                _, _, c_scale, c_z = data[c]
                if c_z is not None and 0.5 <= c_scale / scale <= 2:
                    ranked.append((abs(math.log(c_scale / scale)), -c.timestamp(), c, SIGN[k] * c_z))
            chosen = sorted(ranked)[:3]
            if chosen:
                hits = [int(item[3] > 0) for item in chosen]
                row.update(status="paired", n_controls=len(chosen), control_hit=mean(hits),
                           control_dates="|".join(x[2].date().isoformat() for x in chosen),
                           control_hits="|".join(map(str, hits)),
                           control_aligned_z="|".join(str(x[3]) for x in chosen))
        yield row


def summarize(rows):
    for symbol, ks in KINDS.items():
        for k in ks:
            sample = [r for r in rows if r["kind"] == k and r["symbol"] == symbol]
            raw = [r for r in sample if r["hit"] is not None]
            paired = [r for r in raw if r["status"] == "paired"]
            print(f"\n{symbol} kind {k} | {len(sample)} releases")
            for r in sample:
                if r["status"] != "paired":
                    print(f'  {r["date"]} {r["status"]} ({r["minutes"]} minutes)')
            for name, subset in (("eligible", raw), ("paired", paired),
                                 ("through 2018", [r for r in paired if r["date"] < "2019"]),
                                 ("from 2019", [r for r in paired if r["date"] >= "2019"])):
                if not subset:
                    print(f"  {name}: empty")
                    continue
                hits = sum(r["hit"] for r in subset)
                size = len(subset)
                med = median(r["aligned_z"] for r in subset)
                line = f"  {name}: {hits}/{size} ({hits/size:.6%})  median aligned z {med:.12g}"
                if name != "eligible":
                    n = sum(r["n_controls"] for r in subset)
                    rate = mean(r["control_hit"] for r in subset)
                    line += f"  control hit {rate:.6%} ({n} slots, {size} dates)"
                print(line)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--events", type=Path, default=Path(__file__).with_name("events.csv"))
    ap.add_argument("--work", type=Path, default=os.environ.get("C33_WORK"))
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    if not args.work:
        ap.error("Specify --work or set C33_WORK")
    if args.out.resolve() == args.events.resolve():
        ap.error("Choose an output file different from the ledger")
    events, blocked = read_events(args.events)
    rows = [r for symbol in KINDS for r in check_symbol(symbol, args.work, events, blocked)]
    with args.out.open("w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    summarize(rows)


if __name__ == "__main__":
    main()
