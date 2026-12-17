"""Pure watchdog functions only. Pass the G9 checkout path. No network or credential use."""
from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
import sys
from unittest.mock import patch
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
from scripts import desk_health as health

seed = 20261216
year = seed // 10000
now = datetime.strptime(str(seed), "%Y%m%d").replace(tzinfo=UTC, hour=14)
hour, second = timedelta(hours=1), timedelta(seconds=1)
ny = ZoneInfo("America/New_York")
tally = {"h4": 0, "weekly": 0, "ny": 0, "dispatch": 0, "run_order": 0}
rows = []


def check(key, fixture, at, valid, group):
    try:
        row = health.publication_tab(key, fixture, at)
    except ValueError:
        assert not valid
    else:
        assert (row["status"] == "ok") == valid, (key, at)
        assert not row.get("repair") and not row.get("refresh")
        rows.append(row)
    tally[group] += 1


# Every hour of a generated week. Test just inside and outside both age thresholds and one second ahead.
for h in range(7 * 24):
    moment = now + h * hour
    boundary = 30 if moment.weekday() == 5 or moment.weekday() == 6 and moment.hour < 23 else 3
    for age in (-second, timedelta(), 3 * hour, 3 * hour + second, 30 * hour, 30 * hour + second):
        check("technicals-h4", {"assets": {"X": {}}, "generated_utc": (moment-age).isoformat()},
              moment, timedelta() <= age <= hour * boundary, "h4")

# Sunday cron + configured job window. Check the previous issue on either side of rollover.
start = (now + timedelta(days=(6-now.weekday()) % 7)).replace(hour=2, minute=37)
for lag in (-second, timedelta(), second):
    at = start + timedelta(minutes=75) + lag
    for issue in (start - timedelta(days=7), start):
        check("analogs", {"universe": [{"rev": "fixture"}], "cutoff": issue.isoformat()},
              at, issue == start or lag < timedelta(), "weekly")

# Independent FX session calendar and local-time conversion, including DST and the year boundary.
def session(d):
    while d.weekday() >= 5 or (d.month, d.day) in {(1, 1), (12, 25)}:
        d -= timedelta(days=1)
    return d


for step in range(370):
    local = datetime(year, 1, 1, 20, tzinfo=ny) + timedelta(days=step)
    for lag in (-second, timedelta()):
        at = (local + lag).astimezone(UTC)
        expected = session(local.date() - timedelta(days=int(lag < timedelta())))
        for d in (expected, session(expected-timedelta(days=1))):
            check("seasonality", {"asof": d.isoformat(), "generated": at.isoformat(), "series": [{}]},
                  at, d == expected, "ny")

# Exercise the real planner with both stale and current report-only rows. No job calls are possible.
with patch.object(health, "runs") as runs, patch.object(health, "post") as post:
    assert not health.repair(rows, now, None, None)
    runs.assert_not_called()
    post.assert_not_called()
    tally["dispatch"] += 1

    def stub(conclusion, branch="main", status="completed"):
        return dict(head_branch=branch, status=status, conclusion=conclusion,
                    created_at=now.isoformat(), html_url="fixture")

    for workflow in health.WORKFLOW.values():
        def records(wf, _):
            return [stub("skipped"), stub("success", "other"), stub(None, status="in_progress"),
                    stub("failure" if wf == workflow else "success"), stub("success")]
        runs.side_effect = records
        with patch.object(health, "flows_enabled", return_value=True):
            failing = health.failing_runs(None)
        assert len(failing) == 1 and failing[0].startswith(workflow + ":")
        tally["run_order"] += 1
    post.assert_not_called()
print(json.dumps(tally))
