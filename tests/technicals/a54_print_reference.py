"""Check private daily print medians against an independent series without emitting rates.

Use --daily for private JSON (or JSON.GZ) keyed by study ID then ISO session date.
Use --references for a private CSV with series,date,reference_bp,source columns.
Supply --coverage to use the coverage ledger's completed local-session windows,
or specify a common --start and --end. See sdr_print_checks.csv for the source
times and conventions. Keep both data inputs outside Git.
"""

import argparse
import csv
import gzip
import json
import math
from collections import defaultdict
from datetime import date
from pathlib import Path
from statistics import median


def compare(daily, references, start=None, end=None, windows=None):
    if windows is None and (start is None or end is None or end < start):
        raise ValueError("Specify a valid comparison window")
    by_series = defaultdict(dict)
    for row in references:
        series, day = row["series"], date.fromisoformat(row["date"])
        value = float(row["reference_bp"])
        if not math.isfinite(value) or not row["source"]:
            raise ValueError("Invalid private reference")
        if day in by_series[series]:
            raise ValueError("Duplicate reference session")
        by_series[series][day] = (value, row["source"])
    results = {}
    for series, fixes in sorted(by_series.items()):
        bars = daily[series]
        first, last = windows[series] if windows is not None else (start, end)
        if last < first:
            raise ValueError(f"Invalid coverage interval for {series}")
        # Rank by observation date only, including the endpoints. The choice
        # cannot depend on whether a comparison subsequently exceeds tolerance.
        days = sorted(day for day in fixes if first <= day <= last
                      and (bar := bars.get(day.isoformat())) and bar["print_count"] >= 3
                      and bar["close"] is not None)
        dates = [days[round(i * (len(days) - 1) / 9)] for i in range(10)] if len(days) >= 10 else days
        errors = [abs(bars[d.isoformat()]["close"] - fixes[d][0]) for d in dates]
        if not all(math.isfinite(error) for error in errors):
            raise ValueError("Invalid private bar")
        results[series] = {
            "window_start": first.isoformat(), "window_end": last.isoformat(),
            "overlap": len(days), "n": len(dates), "dates": [d.isoformat() for d in dates],
            "sources": sorted({fixes[d][1] for d in dates}),
            "median_absolute_bp": round(median(errors), 6) if errors else None,
            "max_absolute_bp": round(max(errors), 6) if errors else None,
            "result": "PASS" if len(errors) == 10 and median(errors) <= 3 else "FAIL",
        }
    return results


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--daily", type=Path, required=True)
    cli.add_argument("--references", type=Path, required=True)
    cli.add_argument("--coverage", type=Path, help="Public sdr_print_coverage.csv")
    cli.add_argument("--start", type=date.fromisoformat)
    cli.add_argument("--end", type=date.fromisoformat)
    args = cli.parse_args()
    if args.coverage and (args.start or args.end):
        cli.error("Use --coverage or a common --start and --end")
    if not args.coverage and not (args.start and args.end):
        cli.error("Specify --coverage or both --start and --end")
    windows = None
    if args.coverage:
        with args.coverage.open(newline="") as ledger:
            windows = {row["series"]: (date.fromisoformat(row["window_start"]),
                                       date.fromisoformat(row["window_end"]))
                       for row in csv.DictReader(ledger)}
    opener = gzip.open if args.daily.suffix == ".gz" else open
    with opener(args.daily, "rt") as bars, args.references.open(newline="") as refs:
        print(json.dumps(compare(json.load(bars), csv.DictReader(refs), args.start, args.end, windows), indent=2))
