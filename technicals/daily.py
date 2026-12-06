"""Refresh A49 completed sessions and publish the audited legacy and indicator views together."""

import argparse
import json
import platform
import time
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
from hybrid.transport import SHARED

from . import data, fx_tail, sovereign_tail
from .publish import publish


def run(root, out, rates, now, workers=6):
    started = time.monotonic()
    previous_deadline = SHARED.deadline
    SHARED.deadline = (
        started + 540
        if previous_deadline is None
        else min(previous_deadline, started + 540)
    )
    try:
        coverage = data.run(root, now, "refresh", workers=workers)
        fx_supplement = fx_tail.complete(coverage, root, now)
        sovereign_tail.complete(coverage, root, now)
        par_spreads = sovereign_tail.verify_par_spreads(coverage, root)
    finally:
        SHARED.deadline = previous_deadline
    expected = set(data.f.assets())
    if {r["asset"] for r in coverage} != expected or len(coverage) != len(expected):
        raise RuntimeError("Live source manifest does not cover the canonical universe")
    fresh = sum(r["status"] == "fresh" for r in coverage)
    if not fresh:
        raise RuntimeError(
            "No fresh completed sessions. The previous release is retained."
        )
    acquired = time.monotonic()
    utc = now.tz_convert("UTC")
    result = publish(
        root, out, rates, utc.date().isoformat(), utc.isoformat(), expected_assets=expected
    )
    result.update(
        snapshot_utc=now.isoformat(),
        fresh=fresh,
        treasury_par_spreads=par_spreads,
        fx_supplement=fx_supplement,
        stale=sum(r["status"] == "stale" for r in coverage),
        unavailable=sum(r["status"] == "unavailable" for r in coverage),
        acquisition_seconds=round(acquired - started, 2),
        compute_audit_seconds=round(time.monotonic() - acquired, 2),
        wall_seconds=round(time.monotonic() - started, 2),
        platform=platform.system(),
        python=platform.python_version(),
    )
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--as-of", help="ISO 8601 acquisition cutoff, including timezone")
    p.add_argument("--workers", default=6, type=int)
    p.add_argument(
        "--rates", default=Path(__file__).with_name("base_rates.csv"), type=Path
    )
    p.add_argument(
        "--timing", type=Path, help="Write a timing record outside the release"
    )
    args = p.parse_args()
    now = pd.Timestamp(args.as_of or datetime.now(UTC))
    if now.tz is None:
        p.error("--as-of needs an explicit timezone")
    if args.timing and args.timing.resolve().is_relative_to(args.out.resolve()):
        p.error("--timing must be outside --out")
    result = run(args.root, args.out, args.rates, now, args.workers)
    payload = json.dumps(result, sort_keys=True)
    if args.timing:
        args.timing.write_text(payload + "\n")
    print(payload)


if __name__ == "__main__":
    main()
