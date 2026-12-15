"""Rebuild the public Part 43 5Y print-depth test. Keep all trade inputs outside Git.

Reads the pinned Technicals index for the cutoff, and desk identifiers, calendars
and exclusions from the code under audit. Requires the pinned Technicals dependencies.
Use --probe first to inspect availability and transfer size. Counts and dates only on stdout.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import requests
from technicals import sdr_feed as sdr
from technicals.sdr_coverage import measure, prior_year
from technicals.sdr_prints import SERIES


def consume(day, directory):
    if (directory / f"{day}.json.gz").exists():
        sdr._document(directory, day)
        return day, "verified"
    return sdr._update_report((day, directory, None))


def load(days, directory):
    # Limit in-flight requests. Never switch provider, header or IP on a denial.
    with ProcessPoolExecutor(3) as pool:
        for i in range(0, len(days), 3):
            batch = [pool.submit(consume, d, directory) for d in days[i : i + 3]]
            for job in batch:
                day, status = job.result()
                if status != "verified":
                    raise RuntimeError(f"{day} {status}, cannot verify all reports")
            if i % 30 == 0:
                print(f"Verified {i + len(batch)}/{len(days)}", file=sys.stderr, flush=True)


def main(args):
    at = pd.Timestamp(json.loads(args.index.read_bytes())["snapshot_utc"])
    first = min(prior_year(sdr.clock(s, at)[0].date()) for s in sdr.ASSETS) - 3 * sdr.DAY
    if args.full_history:
        first = sdr.FIRST_REPORT
    last = at.date() - sdr.DAY
    root = args.private.resolve()
    if root.is_relative_to(Path.cwd().resolve()):
        raise ValueError("Use an input directory outside the repository")
    directory = root / "reports"
    directory.mkdir(parents=True, exist_ok=True)
    days = sdr._days(first, last)
    if args.probe:
        day = sdr.clock("MYR5YKLIBOR3M", at)[0].date()
        try:
            raw = sdr._download(day)
        except requests.RequestException as exc:
            code = (
                exc.response.status_code if exc.response is not None else 403 if "403 Forbidden" in str(exc) else None
            )
            print(
                json.dumps(
                    {
                        "retrieved_utc": datetime.now(UTC).isoformat(),
                        "date": str(day),
                        "error": type(exc).__name__,
                        "code": code,
                        "status": "source_blocked" if code in {401, 403} else "unavailable",
                    }
                )
            )
            return
        print(
            json.dumps(
                {
                    "retrieved_utc": datetime.now(UTC).isoformat(),
                    "date": str(day),
                    "bytes": len(raw),
                    "zip_header": raw[:2] == b"PK",
                    "candidate_reports": len(days),
                }
            )
        )
        return
    load(list(reversed(days)), directory)
    specs = {k: SERIES[k] for k in sdr.ASSETS.values()}
    agg = sdr._aggregate(directory, first, last, None)
    results = {r["series"]: r for r in measure(specs, agg, first, last)}
    data = sdr._outputs(agg, first, last)
    rows = []
    for asset, key in sdr.ASSETS.items():
        history = data[key]["records"]
        observed = [row for row in history if row[-1] >= 3]
        want = sdr.clock(asset, at)[0].date().isoformat()
        assert history[-1][0] == want
        row = results[key]
        rows.append(
            {
                "asset": asset,
                "window_start": row["window_start"],
                "expected": want,
                "business_days": row["business_days"],
                "eligible_days": row["three_print_days"],
                "admitted": data[key]["passes"],
                "latest_count": history[-1][-1],
                "latest_eligible": observed[-1][0] if observed else None,
            }
        )
        if data[key]["passes"]:
            out = root / "states" / (asset + ".csv")
            out.parent.mkdir(parents=True, exist_ok=True)
            with out.open("w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["date", "open", "high", "low", "close"])
                writer.writerows((r[0], None, None, None, r[4]) for r in observed)
    print(
        json.dumps(
            dict(
                reference=at.isoformat(),
                first_report=str(first),
                last_report=str(last),
                reports=len(days),
                checked_utc=datetime.now(UTC).isoformat(),
                rows=rows,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("index", type=Path)
    p.add_argument("private", type=Path)
    p.add_argument("--full-history", action="store_true")
    p.add_argument("--probe", action="store_true")
    main(p.parse_args())
