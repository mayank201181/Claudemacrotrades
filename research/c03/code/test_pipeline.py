"""Full-shape synthetic integration test. All events and prices here come from a seeded generator."""
from __future__ import annotations

import argparse
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from c03io import read, write, require, iso
from design import COUNTRY, EVENTS, assets, registered
from engine import score
from ledger import add_scales


def examples(folder):
    rng = np.random.default_rng(823494)
    marks, policy, releases = [], [], []
    md = []
    start = datetime(2018,1,1,tzinfo=UTC)
    universe = sorted(set(a for e in EVENTS for a in assets(e)))
    for i, a in enumerate(universe):
        md.append(dict(asset=a,tenor="2Y" if a.endswith("_2Y") else ""))
        if i == 5:  # Entire curve missing by construction.
            continue
        x = 20 + np.cumsum(rng.normal(0,.05,2600))
        for j in range(2600):
            t = start + timedelta(days=j,hours=5+i%17)
            if t.weekday() < 5 and j%270 not in range(6,17):
                marks.append(dict(asset=a,obs_utc=iso(t),value=x[j]))
    for cc in COUNTRY:
        for j in range(2600):
            t = start + timedelta(days=j,hours=21)
            x = 1. + .25*((j//180)%4)
            policy.append(dict(asset=cc+"_POLICY",obs_utc=iso(t),value=x,cycle_value=x))
    for i,e in enumerate(EVENTS):
        for j in range(10,2600,29):
            t = start + timedelta(days=j,hours=i%20)
            if i == 1 and t.year > 2021:
                continue
            if i == 2 and t.year < 2023:
                continue
            shock = None if i == 3 else 0. if i == 8 else .1*int(rng.integers(-3,4))
            releases.append(dict(event=e,country=e[:2],release_utc=iso(t),surprise=shock,
                                 timing="pre_release" if j%3==0 else "retrospective"))
    add_scales(releases)
    write(folder / "events.csv", releases)
    write(folder / "series.csv", md)
    write(folder / "markets.csv", marks)
    write(folder / "rates.csv", policy)


def exercise(folder):
    spec = registered()
    examples(folder)
    score(folder, folder, folder, False, spec)
    file = score(folder, folder, folder, True, spec)
    rows = read(file)
    require(len(rows) == spec["candidates"], "Missing synthetic candidates")
    require(sum(r["window"] == "DRIFT_1_5" for r in rows) == spec["drift_family"], "Synthetic family")
    require(all(r["label"] != "PENDING" for r in rows), "Unscored synthetic records")
    require(any(r["oos_placebo_p"] for r in rows), "No placebo probabilities")
    require(any(r["slope_1sd"] and r["delta_3y_slope_1sd"] for r in rows), "No changes")
    require(all((r["window"] == "DRIFT_1_5") ^ (r["label"] == "DESCRIPTIVE")
                for r in rows), "Label family collision")
    total = len(rows)
    del rows
    from verify import table
    checks, _, _, _ = table(file)
    require(all(r["status"] != "FAIL" for r in checks), "Synthetic output validation")
    print("Synthetic grid verified", total)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--scratch", type=Path)
    args = p.parse_args()
    with TemporaryDirectory(dir=args.scratch) as tmp:
        exercise(Path(tmp))
