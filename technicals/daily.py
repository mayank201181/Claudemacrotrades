"""Refresh A49 completed sessions and publish the audited legacy and indicator views together."""

import argparse
import json
import platform
import time
from pathlib import Path

import pandas as pd
from hybrid.transport import SHARED
from scripts.trendlabels.trendlabels import acquisition_time, missing_classes

from . import data, fixing_feed, fx_tail, sovereign_tail
from .publish import publish
from .release_clock import due


def _late(coverage):
    groups, fresh = {}, set()
    for row in coverage:
        s = row["asset"]
        groups[s] = (row["asset_class"], row["instrument_type"] == "spot_fx")
        observed = row.get("state_last") or row["last"]
        if observed and observed == due(s, row["expected"], observed):
            fresh.add(s)
    missing = missing_classes(groups, fresh)
    # ETFs can have arrived hours earlier. They cannot clear a missing
    # futures, cash-index or sovereign cohort.
    for kinds, name in (({"continuous_front_future"}, "front futures"),
                        ({"index"}, "cash indices"),
                        ({"yield", "fitted_yield", "curve_spread"}, "sovereign rates")):
        ids = {r["asset"] for r in coverage if r["instrument_type"] in kinds and r["asset"] != "DXY"}
        if ids.isdisjoint(fresh):
            missing.update(dict.fromkeys(ids, name))
    return missing, fresh


def retry_late(coverage, root, now, workers):
    """Retry mutable windows under the same session cutoff before publishing.

    A partial refresh writes partial_coverage.csv. Merge only the retried
    subset into the original manifest and rebuild the matching state tails.
    """
    attempts = []
    for pause in (15, 45, None):
        missing, fresh = _late(coverage)
        retry = [r["asset"] for r in coverage if r["asset"] not in fresh
                 and (r["asset"] in missing or
                      (pause == 15 and r["instrument_type"] in {"spot_fx", "index", "continuous_front_future"}))]
        if pause is None or not retry or SHARED.remaining() <= pause + 5:
            # Never abort the release for a late cohort: a shortened session or a forbidden provider cannot be
            # cured by waiting, and each row still publishes its own last_bar_date and sessions_behind.
            return {"requested": attempts, "current": len(fresh), "late_cohorts": sorted(set(missing.values()))}
        attempts.append(len(retry))
        try:
            SHARED.pause(pause)
            fixing_feed._current_us_curve.cache_clear()
            updates = data.run(root, now, "refresh", symbols=retry, workers=workers)
        except TimeoutError:
            # Out of acquisition budget: publish what we have, late cohorts named.
            return {"requested": attempts, "current": len(fresh), "late_cohorts": sorted(set(missing.values()))}
        fx_tail.complete(updates, root, now)
        sovereign_tail.complete(updates, root, now)
        replacements = {r["asset"]: r for r in updates}
        if set(replacements) != set(retry):
            raise RuntimeError("Retry source manifest incomplete")
        for i, row in enumerate(coverage):
            if row["asset"] in replacements:
                new = replacements[row["asset"]]
                if (new.get("state_last") or new["last"]) < (row.get("state_last") or row["last"]):
                    raise RuntimeError("A retry regressed an observed session")
                coverage[i] = new
        data.atomic_csv(pd.DataFrame(coverage), Path(root) / "coverage.csv")


def run(root, out, rates, now, workers=6):
    started = time.monotonic()
    previous_deadline = SHARED.deadline
    SHARED.deadline = (
        started + 840
        if previous_deadline is None
        else min(previous_deadline, started + 840)
    )
    try:
        coverage = data.run(root, now, "refresh", workers=workers)
        fx_supplement = fx_tail.complete(coverage, root, now)
        sovereign_tail.complete(coverage, root, now)
        retried = retry_late(coverage, root, now, workers)
        par_spreads = sovereign_tail.verify_par_spreads(coverage, root)
    finally:
        SHARED.deadline = previous_deadline
    expected = set(data.f.assets())
    if {r["asset"] for r in coverage} != expected or len(coverage) != len(expected):
        raise RuntimeError("Live source manifest does not cover the canonical universe")
    fresh = retried["current"]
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
        refetch_counts=retried["requested"],
        late_cohorts=retried["late_cohorts"],
        treasury_par_spreads=par_spreads,
        fx_supplement=fx_supplement,
        stale=sum(r["status"] != "unavailable" for r in coverage) - fresh,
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
    now = pd.Timestamp(args.as_of or acquisition_time())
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
