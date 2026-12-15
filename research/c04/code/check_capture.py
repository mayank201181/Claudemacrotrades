"""Offline publisher and calendar regression checks for the initial capture.

These exercise staged input formats, failure behavior and rollover boundaries.
They do not contact publishers or estimate any historical forecast statistic.
Separate the checks from future weekly builds because the initial raw receipts
and the current release calendars are specific fixtures.
"""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import argparse

import pandas as pd
import run_current


def run(work: Path, root: Path):
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    work, root = work.resolve(), root.resolve()
    if work.is_relative_to(run_current.REPO):
        raise ValueError("Use a work directory outside the repository")
    import check_desk_transition as cot
    import check_publisher_inputs as publisher
    import check_rates_refresh as rates
    import check_source_rollover as feeds
    import check_rollover_synthesis as clocks

    rows = []

    def record(module, name, detail, status="PASS"):
        if status != "PASS":
            raise AssertionError((name, detail))
        if any(path in str(detail) for path in (str(work), str(root), "/workspace/", "/tmp/")):
            raise ValueError("Private path in capture audit")
        rows.append(dict(source="code/"+Path(module.__file__).name,
                         check=name, detail=detail, status=status))

    for row in publisher.run(work):
        record(publisher, row["check"], row["detail"], row["status"])
    print("Verified economic reader fixtures", flush=True)
    with redirect_stdout(StringIO()) as log:
        assert rates.run(work)
    lines = [x for x in log.getvalue().splitlines() if x.startswith("PASS  ")]
    assert len(lines) == 9
    for line in lines:
        record(rates, "BoE archive · "+line[6:], "Offline capture. No live request.")
    for label, detail in feeds.run(work).items():
        record(feeds, "Source rollover · "+label, detail)
    print("Verified rates, session boundaries, credit and energy", flush=True)
    item = cot.check(work)
    record(cot, "CFTC reporting frequency change",
           f"{item['weekly_tff_rows']:,} weekly records and {item['additional_cot_series']} other COT series. "
           "A simulated cadence change preserves the original history.", item["status"])
    if not clocks.run(work, root / "phase5"):
        raise AssertionError("Rollover check failed")
    for row in pd.read_csv(work/"rollover_synthesis_checks.csv", keep_default_na=False).itertuples():
        record(clocks, "Calendar fixture · "+row.check, row.detail, row.status)
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--root", type=Path, default=run_current.HERE)
    a = p.parse_args()
    results = run(a.work, a.root)
    print(len(results), "offline checks passed.")
