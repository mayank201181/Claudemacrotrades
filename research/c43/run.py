"""Build from public captures. No external writes other than the scratch directory."""

from __future__ import annotations

import argparse
import json
import time

from capture import HERE, MAIN, TASK, TASK_HASH, WORK, blob, sha
from events import build_calendar
from exhibits import publish
from features import build, specifications
from indices import get_inputs, roll_audit
from inference import run_tests
from markets import capture_panel, quality, readers, receipts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--reuse-markets",
        action="store_true",
        help="Resume on the same machine from verified panel files and source ledgers.",
    )
    args = parser.parse_args()
    if sha(blob(MAIN, TASK)) != TASK_HASH or not (HERE / "frozen.md").is_file():
        raise ValueError("Study definition unavailable")
    start = time.monotonic()
    r = readers()
    snapshot = WORK / "stage.json"
    ledgers = ["rolls", "fx_dates", "fx_clock_checks", "fx_exceptions", "cash_checks"]

    def checklist():
        return {k: sha((HERE / (k + ".csv")).read_bytes()) for k in ledgers}

    if args.reuse_markets:
        c = json.loads(snapshot.read_text())
        if c["manifests"] != checklist():
            raise ValueError("Market manifests changed")
        digests = c["digests"]
        r.fx_fetch.RECEIPTS.update(c["fx"])
        r.other_fetch.RECEIPTS.update(c["other"])
    else:
        digests = capture_panel(r)
        snapshot.write_text(
            json.dumps(
                dict(
                    digests=digests,
                    fx=r.fx_fetch.RECEIPTS,
                    other=r.other_fetch.RECEIPTS,
                    manifests=checklist(),
                )
            )
        )
    print("Cash and currency", round(time.monotonic() - start, 1), flush=True)
    spots, closes, clocks, curves, raw = get_inputs(r)
    roll_audit(curves)
    calendar, scope = build_calendar(closes, raw)
    breadth = quality(r, digests, clocks, spots)
    receipts(r)
    print("Source checks", round(time.monotonic() - start, 1), flush=True)
    frames = build(spots, closes, curves, breadth, calendar, r.instruments)
    specs = specifications(frames, scope)
    print("Features", round(time.monotonic() - start, 1), flush=True)
    tests, members = run_tests(frames, specs)
    publish(frames, specs, members, tests)
    print("Completed in", round(time.monotonic() - start, 1), "seconds", flush=True)


if __name__ == "__main__":
    main()
