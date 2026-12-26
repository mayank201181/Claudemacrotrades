"""Standalone audit of US equity downside shocks using three Yahoo daily archives.

Run with --raw-dir pointing at the directory containing the .json.gz files.
Optional --output writes only date-weighted aggregate results. No study modules,
stored events or cleaned prices are needed. Requires exchange_calendars.
"""

import argparse
import csv
import gzip
import hashlib
import json
import math
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from statistics import fmean
from zoneinfo import ZoneInfo

import exchange_calendars as calendars

NY = ZoneInfo("America/New_York")
START = date(2000, 1, 1)
SPLIT = date(2019, 1, 1)
END = date(2026, 12, 25)
SYMBOLS = ("GSPC", "NDX", "RUT")
METRICS = (
    "close_to_5",
    "next_open_to_5",
    "full_retrace_10",
    "one_more_down_10",
    "half_retrace_10",
    "rms_ratio_21",
    "full_retrace_baseline_10",
)


@dataclass(frozen=True)
class Bar:
    day: date
    close: float
    opening: float
    high: float
    low: float

    def usable_range(self):
        return (
            0 < self.low < self.high
            and self.low <= self.close <= self.high
            and self.low <= self.opening <= self.high
            and math.isfinite(self.high)
        )


def read_bars(folder, symbol, sessions):
    name = f"%5E{symbol}-1d.json.gz"
    compressed = (folder / name).read_bytes()
    raw = gzip.decompress(compressed)
    chart = json.loads(raw)["chart"]
    if chart["error"] or len(chart["result"]) != 1:
        raise ValueError(f"Unexpected Yahoo response in {name}")
    series = chart["result"][0]
    if series["meta"]["symbol"] != "^" + symbol:
        raise ValueError(f"Incorrect symbol in {name}")
    values = series["indicators"]["quote"][0]
    dates = [datetime.fromtimestamp(t, NY).date() for t in series["timestamp"]]
    fields = (values[k] for k in ("close", "open", "high", "low", "volume"))
    # Overwrite duplicate local dates in the original response order.
    by_day = {}
    for d, c, o, h, l, v in zip(dates, *fields, strict=True):
        if d in sessions:
            by_day[d] = (c, o, h, l, v)

    clean = []
    for d, (c, o, h, l, v) in sorted(by_day.items()):
        if c is None or c <= 0 or not math.isfinite(c):
            continue
        if v == 0 and c == o == h == l and clean and clean[-1].close == c:
            continue
        clean.append(Bar(d, c, *(x if x is not None else math.nan for x in (o, h, l))))
    print(
        name, "archive_sha256", hashlib.sha256(compressed).hexdigest(),
        "json_sha256", hashlib.sha256(raw).hexdigest(),
        "raw", len(dates), min(dates), max(dates),
        "kept", len(clean), clean[0].day, clean[-1].day,
        "invalid_ranges", sum(not b.usable_range() for b in clean),
        file=sys.stderr,
    )
    return clean


def segments(bars):
    start = 0
    for i in range(1, len(bars)):
        if (bars[i].day - bars[i - 1].day).days > 14:
            yield bars[start:i]
            start = i
    yield bars[start:]


def shocks(bars):
    # A change or return indexed j ends on session j.
    delta = [math.nan] + [b.close - a.close for a, b in zip(bars, bars[1:])]
    squared = [math.nan] + [(delta[j] / bars[j - 1].close) ** 2
                            for j in range(1, len(bars))]
    for t in range(22, len(bars)):
        prior = bars[t - 1].close
        scale = 1.2533 * fmean(abs(x) for x in delta[t - 21:t])
        if not scale > 0:
            continue
        normal = max(scale, 0.0005 * prior)
        z = delta[t] / normal
        if z > -2:
            continue
        event = bars[t]
        # The split truncates follow-up but does not erase trailing history.
        future = []
        for b in bars[t + 1:t + 22]:
            if event.day < SPLIT <= b.day:
                break
            future.append(b)
        result = {}
        if len(future) >= 5:
            end = future[4].close
            result["close_to_5"] = (event.close - end) / normal
            if future[0].usable_range():
                result["next_open_to_5"] = (future[0].opening - end) / normal
        if len(future) >= 10 and all(b.usable_range() for b in future[:10]):
            peak = max(b.high for b in future[:10])
            trough = min(b.low for b in future[:10])
            result["full_retrace_10"] = int(peak >= prior)
            result["one_more_down_10"] = int(trough <= event.close - normal)
            result["half_retrace_10"] = int(peak >= (prior + event.close) / 2)
            result["full_retrace_baseline_10"] = math.erfc(abs(z) / math.sqrt(20))
        if len(future) == 21:
            before = math.sqrt(fmean(squared[t - 21:t]))
            after = math.sqrt(fmean(squared[t + 1:t + 22]))
            result["rms_ratio_21"] = after / before
        yield event.day, result


def summarize(folder):
    sessions = set(calendars.get_calendar("XNYS", start=str(START), end=str(END)).sessions.date)
    grouped = {k: defaultdict(list) for k in METRICS}
    for symbol in SYMBOLS:
        for block in segments(read_bars(folder, symbol, sessions)):
            for day, outcomes in shocks(block):
                for name, value in outcomes.items():
                    grouped[name][day].append(value)
    for period, lo, hi in (
        ("all", START, END),
        ("through_2018", START, date(2018, 12, 31)),
        ("from_2019", SPLIT, END),
    ):
        for name in METRICS:
            days = [xs for d, xs in grouped[name].items() if lo <= d <= hi]
            yield period, name, sum(map(len, days)), len(days), fmean(map(fmean, days))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    rows = [("period", "metric", "cases", "unique_dates", "date_weighted_mean")]
    rows.extend(summarize(args.raw_dir))
    if args.output:
        with args.output.open("w", newline="", encoding="utf-8") as handle:
            csv.writer(handle, lineterminator="\n").writerows(rows)
    else:
        csv.writer(sys.stdout, lineterminator="\n").writerows(rows)


if __name__ == "__main__":
    main()
