"""Offline terminal-period challenge. Pass CHECKOUT and the public C06_CACHE used by g2/check.py."""
from calendar import monthrange
from collections import Counter
from datetime import date, timedelta
import json
import os
from pathlib import Path
from statistics import median
import sys

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
from history.extensions import universe
from history.publication import policy
from scripts.freshness import prior_close
from seasonality import core

root = Path(os.environ["C06_CACHE"]) / "seasonality"
read = lambda p: json.loads((root / p).read_bytes())
meta = read("meta.json")
cut = date.fromisoformat(meta["asof"])
specs = {s["id"]:s for s in universe()}
tables = {g["name"]:read(g["file"]) for g in meta["groups"]}
day = timedelta(days=1)
results = []
checks = Counter()
for s in meta["series"]:
    sid = s["id"]
    last = date.fromisoformat(s["last"])
    source = specs[sid]
    cal = source["calendar"]
    cadence, lag = policy(source)
    weeks = tables[s["group"]][sid]["w"]
    months = tables[s["group"]][sid]["m"]
    iso = last.isocalendar()
    sunday = date.fromisocalendar(iso.year, iso.week, 7)
    month_end = last.replace(day=monthrange(last.year, last.month)[1])
    # Compare the last published observation to the scheduled session, independently
    # of the grace period for a publication to be considered overdue.
    for label, rows, year, position, end, start in (
        ("w", weeks, iso.year, iso.week, sunday, sunday - 7*day),
        ("m", months, last.year, last.month, month_end, last.replace(day=1)-day)
    ):
        checks["inspected_" + label] += 1
        if rows[str(year)][position - 1] is None:
            continue
        required = prior_close(end + day, cal, "daily")
        # Only the timestamps are public. Substitute two synthetic values to exercise the
        # production cutoff without pretending to reconstruct a private History shard.
        prev = prior_close(start + day, cal, "daily")
        sample = core.Series(dict(calendar=cal, cadence=cadence), [prev, last], [1, 2])
        month, week = core.calendar_years(sample, cut, years=cut.year-year)
        retained = (week if label=="w" else month)[year][position-1] is not None
        if required <= last:
            checks["completed_" + label] += 1
            checks["completed_dropped_" + label] += not retained
            continue
        key = f"{cadence}_{label}"
        checks[key + "_partial"] += 1
        checks[key + "_retained"] += retained
        vals = [vec[position-1] for _,vec in sorted(rows.items(), reverse=True) if vec[position-1] is not None]
        tested = [n for n in meta["lookbacks"] if n < len(vals)]
        shifted = [n for n in tested if median(vals[:n]) != median(vals[1:n+1])]
        checks[key + "_medians"] += len(tested)
        checks[key + "_medians_changed_if_removed"] += len(shifted)
        results.append(dict(id=sid, cadence=cadence, normal_lag=lag, reported_stale=s["stale"],
                            label=label, period=position, last=last, calendar=cal, final_session=required,
                            retained=retained, lookbacks_changed_if_removed=shifted))
print(json.dumps(dict(cut=cut, checks=checks, cases=results), default=str, indent=2))
