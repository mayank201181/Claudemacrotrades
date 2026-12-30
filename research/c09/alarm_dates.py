"""Trace which original event hits use the very first release of an alarm.

Read only the C08 date and phase ledgers, the date mask, and published A2/A4
tables. No market prices, transfer files, new scoring rules or null draws.
"""
from __future__ import annotations

import argparse
from base64 import b64decode
from bisect import bisect_left, bisect_right
import csv
from datetime import date
import gzip
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from statistics import quantiles

from protocol import HERE, SPEC, WORK, digest
from run_history import DAY, phase_calendar, rows


def chains(issues):
    """Each gap is to the previous turn with the required sign."""
    group = []
    for d in issues:
        if group:
            assert group[-1] < d
            if d-group[-1] > 270*DAY:
                yield group
                group = []
        group.append(d)
    if group:
        yield group


def day_mask(route, key):
    code = route["routes"]["|".join((*key, "0"))][1]
    entry = route["masks"][code]
    assert sha256(entry.encode()).hexdigest() == code
    packed = b64decode(entry, validate=True)
    start = date.fromisoformat(route["origin"])
    n = (date.fromisoformat(route["cut"])-start).days+1
    assert len(packed) == (n+7)//8
    return {start+i*DAY for i in range(n) if packed[i//8] & (128 >> (i%8))}


def alarm(d, phase, observable, events):
    """Leave the target blank outside support even if a partial path has one."""
    covered = all(d+j*DAY in observable for j in range(30, 271))
    if not phase:
        return covered, "no_phase", None
    if not covered:
        return covered, "incomplete", None
    i = bisect_left(events, d+30*DAY)
    if i < len(events) and events[i] <= d+270*DAY:
        return True, "hit", events[i]
    return True, "false", None


def compare(table, summary):
    hits = [r for r in table if r["alarm"] == "hit"]
    false = sum(r["alarm"] == "false" for r in table)
    counts = dict(n_turns=sum(r["turns"] for r in table), n_fresh=len(table),
                  n_no_phase=sum(r["alarm"] == "no_phase" for r in table),
                  n_no_support_after_phase=sum(r["alarm"] == "incomplete" for r in table),
                  n_alarms=len(hits)+false, n_alarm_hits=len(hits), n_false_alarms=false)
    lag = quantiles([r["lag_days"] for r in hits], n=4, method="inclusive")
    for row in summary:
        assert all(int(row[k]) == v for k, v in counts.items())
        assert lag == [float(row["lag_"+q+"_days"]) for q in ("p25", "median", "p75")]


def event_link(event, issues, changes, phases, episodes):
    """Relate the target to the published A2 anchor, even when it was clustered out."""
    if event is None:
        return "", "", ""
    n = bisect_right(issues, event-30*DAY)-bisect_left(issues, event-270*DAY)
    if n < 7:
        return n, "few_reports", ""
    if not phases[bisect_left(changes, event)-1]:
        return n, "no_phase", ""
    when = event.isoformat()
    anchor, = [r["event"] for r in episodes if r["event"] <= when <= r["cluster_end"]]
    return n, "anchor" if when == anchor else "later_in_cluster", anchor


def trace(work):
    folder = work/"research"/"c08"
    hashed = json.loads((HERE/"manifest.json").read_text())["c08_sha256"]
    primary = json.loads((HERE/"primary_receipt.json").read_text())["sha256"]
    opening = json.loads((HERE/"opening_receipt.json").read_text())["phases"]["A4"]["sha256"]
    assert digest(HERE/"forward.csv") == opening["forward.csv"]
    for name in ("episodes.csv", "c08_support.json.gz"):
        assert digest(HERE/name) == primary[name]
    with gzip.open(HERE/"c08_support.json.gz", "rt") as f:
        route = json.load(f)
    assert digest(folder/"lead_calendar.csv.gz") == hashed["lead_calendar.csv.gz"]
    with gzip.open(folder/"lead_calendar.csv.gz", "rt") as f:
        names = {s[0] for s in SPEC.values()}
        ledger = [r for r in csv.DictReader(f) if r["series"] in names]
    changes, phases = phase_calendar(work)
    for lead, (series, iso, family, instrument, target, sign) in SPEC.items():
        key = (iso, family, instrument, target)
        name = "events/"+("equity" if family == "equity10" else family)+".csv"
        assert digest(folder/name) == hashed[name]
        with (folder/name).open() as f:
            events = {date.fromisoformat(r["date"]): r["known"] for r in csv.DictReader(f)
                      if tuple(r[k] for k in ("economy", "family", "instrument", "event")) == key}
        ordered = sorted(events)
        observable = day_mask(route, key)
        issues = sorted(date.fromisoformat(r["available"]) for r in ledger if r["series"] == series)
        assert len(issues) == len(set(issues))
        releases = {date.fromisoformat(r["available"]): r for r in ledger
                    if r["series"] == series and int(r["direction"]) == sign}
        episodes = [r for r in rows("episodes.csv") if r["lead"] == lead]
        assigned = {date.fromisoformat(r["release"]): date.fromisoformat(r["event"])
                    for r in episodes if r["release"]}
        assert len(assigned) == sum(int(r["hit"]) for r in episodes)
        assert set(assigned) <= releases.keys()
        assert set(assigned.values()) <= events.keys()
        answers = {v: k for k, v in assigned.items()}
        assert len(answers) == len(assigned)
        data = []
        for group in chains(sorted(releases)):
            d = group[0]
            phase = phases[bisect_left(changes, d)-1]
            covered, status, event = alarm(d, phase, observable, ordered)
            count, use, anchor = event_link(event, issues, changes, phases, episodes)
            assigned_in_group = [k for k in group if k in assigned]
            data.append(dict(lead=lead, first_release=d, last_release=group[-1], turns=len(group),
                             first_reference=releases[d]["month"], eligible=releases[d]["eligible"],
                             prior_phase=phase, complete=int(covered), alarm=status,
                             first_target=event or "", known=events.get(event, ""),
                             lag_days=(event-d).days if event else "",
                             a2_reports=count, a2_role=use, a2_anchor=anchor,
                             a2_release_for_target=answers.get(event, ""),
                             a2_target_for_release=assigned.get(d, ""),
                             a2_identical_pair=int(event is not None and answers.get(event) == d),
                             a2_assigned_releases="|".join(map(str, assigned_in_group)),
                             a2_assigned_events="|".join(str(assigned[x]) for x in assigned_in_group)))
        check = [r for r in rows("forward.csv") if r["lead"] == lead]
        assert len(check) == (3 if lead == "L3" else 6)
        compare(data, check)
        yield from data


def render(work):
    data = list(trace(work))
    out = StringIO()
    writer = csv.DictWriter(out, fieldnames=data[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(data)
    return out.getvalue().encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--work", type=Path, default=WORK)
    args = parser.parse_args()
    output = HERE/"alarm_dates.csv"
    body = render(args.work)
    if args.check:
        assert output.read_bytes() == body
    else:
        output.write_bytes(body)
    print(f"{len(body.splitlines())-1} first releases reconciled")
