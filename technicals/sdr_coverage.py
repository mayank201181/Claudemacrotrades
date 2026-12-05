"""Measure the fixed three-prints-on-80%-of-business-days rule from local DTCC ZIPs.

python -m technicals.sdr_coverage --zips /private/dtcc --first 2024-12-03 \
    --last 2026-12-04 --output /tmp/print-coverage.csv

Input filenames use UTC report dates, YYYY-MM-DD.zip. The output contains counts
and dates only. A missing calendar-day report is an acquisition failure, distinct
from a correctly fetched report with no eligible local trades. No rates or prints
are written by this command.
"""
import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path
from statistics import median

from .sdr_calendars import DAY, business_dates, calendar_name, full_local_dates


def report_paths(directory, first, last):
    """All daily UTC reports in the requested audit interval, including weekends."""
    if first > last:
        raise ValueError("Start follows end of UTC reports")
    paths = [directory / f"{(first + i * DAY).isoformat()}.zip"
             for i in range((last - first).days + 1)]
    missing = [p.stem for p in paths if not p.is_file()]
    if missing:
        raise FileNotFoundError(f"Missing {len(missing)} UTC report(s), first {missing[0]}")
    return paths


def prior_year(day):
    try:
        return day.replace(year=day.year - 1)
    except ValueError:  # The corresponding anniversary for Feb 29 is Feb 28.
        return day.replace(year=day.year - 1, day=28)


def measure(series, daily, first_report, last_report):
    """Return one auditable row per contract, including contracts with no prints."""
    rows = []
    for key, spec in sorted(series.items()):
        ccy = spec.currency
        history_from, complete_through = full_local_dates(ccy, first_report, last_report)
        all_sessions = business_dates(ccy, history_from, complete_through)
        if not all_sessions:
            raise ValueError(f"No fully observed sessions for {key}")
        end = all_sessions[-1]
        start = prior_year(end) + DAY
        if history_from > start:
            raise ValueError(f"Incomplete rolling 12-month window for {key}")
        window = [d for d in all_sessions if d >= start]
        bars = daily.get(key, {})

        def count(day):
            return bars.get(day.isoformat(), {}).get("print_count", 0)

        counts = [count(d) for d in window]
        passes = sum(n >= 3 for n in counts)
        categories = ("settlement_native", "settlement_usd", "settlement_undeclared")
        breakdown = {k: sum(bars[day.isoformat()][k] for day in window if count(day))
                     for k in categories}
        if sum(breakdown.values()) != sum(counts):
            raise ValueError(f"Settlement counts do not reconcile for {key}")
        history_start = next((day.isoformat() for day in all_sessions if count(day) >= 3), "")
        rows.append({
            "series": key, "currency": ccy, "settlement": spec.settlement, "name": spec.name,
            "calendar": calendar_name(ccy), "history_coverage_from": history_from.isoformat(),
            "first_three_print_day": history_start, "window_start": start.isoformat(),
            "window_end": end.isoformat(), "business_days": len(window), "three_print_days": passes,
            "zero_print_days": counts.count(0), "one_or_two_print_days": sum(0 < n < 3 for n in counts),
            "median_prints_per_business_day": median(counts),
            "three_print_fraction": round(passes / len(window), 6),
            "total_window_prints": sum(counts), **breakdown,
            "depth_pass": "yes" if 5 * passes >= 4 * len(window) else "no",
        })
    return rows


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def dated_reports(paths, reports):
    """Reject a returned date that does not match the requested archive."""
    for path, report in zip(paths, reports, strict=True):
        if report["date"] != path.stem:
            raise ValueError(f"Expected UTC report {path.stem}, received {report['date']}")
        yield report


def main():
    from .sdr_prints import SERIES, aggregate_archives, parse_archive
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--zips", type=Path, required=True)
    ap.add_argument("--first", type=date.fromisoformat, required=True)
    ap.add_argument("--last", type=date.fromisoformat, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--explicit-settlement-only", action="store_true",
                    help="Omit trades for which neither settlement leg is supplied")
    args = ap.parse_args()
    paths = report_paths(args.zips, args.first, args.last)
    with ProcessPoolExecutor(max_workers=args.workers) as workers:
        reports = dated_reports(paths, workers.map(parse_archive, paths))
        daily = aggregate_archives(reports, include_undeclared=not args.explicit_settlement_only)
    rows = measure(SERIES, daily, args.first, args.last)
    write_csv(args.output, rows)
    print(f"{len(paths)} UTC reports, {len(rows)} contract series, "
          f"{sum(r['depth_pass'] == 'yes' for r in rows)} passed the depth test")


if __name__ == "__main__":
    main()
