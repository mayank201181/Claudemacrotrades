"""Count repeated decision dates, releases and market windows across the 20 US questions.

Uses published flags only. No outcomes, price data or held samples. The date
intersections are for auditing the map, never new joint predictions.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import gzip
import io
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ACTIVE = {"fresh", "continuing", "cooldown"}


def load(name):
    path = ROOT / name
    with (gzip.open if path.suffix == ".gz" else open)(path, "rt") as f:
        yield from csv.DictReader(f)


def path_key(q, t, row):
    """One existing US market and terminal window, regardless of forecast direction."""
    return q["market"], t, row["end"]


def turns(q, dates):
    """A repeated turn must use the same signed input, rule and date."""
    result = set()
    for r in dates.values():
        result.add((q["signal"], q["side"], r["turn_1"]))
        if q["confirm"] != "-1":
            assert r["turn_2"]
            result.add((q["confirm"], q["side2"], r["turn_2"]))
    return result


def summary(questions, history):
    dates, paths = Counter(), defaultdict(list)
    for i, records in history.items():
        for t, r in records.items():
            dates[t] += 1
            paths[path_key(questions[i], t, r)].append(questions[i]["target_sign"])
    return dict(
        flags=sum(dates.values()),
        dates=len(dates),
        multiple_dates=sum(v > 1 for v in dates.values()),
        paths=len(paths),
        shared=sum(len(v) > 1 for v in paths.values()),
        flags_on_shared=sum(len(v) for v in paths.values() if len(v) > 1),
        opposing=sum(len(set(v)) > 1 for v in paths.values()),
    )


def shared(a, b):
    return set(a).intersection(b)


def compare(i, j, q, cut, history, measured, fresh):
    """A missing current comparison stays blank if either question is off or unknown."""
    a, b = q[i], q[j]
    both = cut[i] in ACTIVE and cut[j] in ACTIVE
    active = shared(history[i], history[j])
    complete = shared(measured[i], measured[j])
    onsets = shared(fresh[i], fresh[j])
    identical = {t for t in complete if path_key(a, t, measured[i][t]) == path_key(b, t, measured[j][t])}
    current = {t for t in active if history[i][t]["status"] == cut[i] and history[j][t]["status"] == cut[j]}
    return dict(
        first=i,
        second=j,
        market_1=a["market"],
        market_2=b["market"],
        horizon_1=a["horizon"],
        horizon_2=b["horizon"],
        direction_1=a["target_sign"],
        direction_2=b["target_sign"],
        at_cut_1=cut[i],
        at_cut_2=cut[j],
        both_active=len(active),
        both_measured=len(complete),
        same_window=len(identical),
        both_fresh_measured=len(onsets),
        same_fresh_window=len(identical & onsets),
        common_fresh_turns=len(turns(a, fresh[i]) & turns(b, fresh[j])),
        cut_pair_n=len(current) if both else None,
        cut_pair_measured=len(current & complete) if both else None,
        cut_pair_same_window=len(current & identical) if both else None,
        cut_pair_dates="|".join(sorted(current)) if both else None,
    )


def build():
    q = {r["id"]: r for r in load("shortlist.csv")}
    cut = {r["id"]: r["status"] for r in load("odds_now.csv")}
    assert q.keys() == cut.keys() and len(q) == 20
    history, measured, fresh = defaultdict(dict), defaultdict(dict), defaultdict(dict)
    for raw in load("flag_history.csv.gz"):
        i, t = raw["id"], raw["decision"]
        assert t < "2026-12-01" and t not in history[i] and raw["status"] in ACTIVE
        info = {k: raw[k] for k in ("status", "end", "turn_1", "turn_2")}
        history[i][t] = info
        assert bool(info["end"]) == (raw["measured"] == "True")
        if info["end"]:
            measured[i][t] = info
            if info["status"] == "fresh":
                fresh[i][t] = info
    questions = sorted(q)
    for i in questions:
        assert len(fresh[i]) == int(q[i]["n_episodes"]) and len(measured[i]) == int(q[i]["n_events"])
    active = [i for i in questions if cut[i] in ACTIVE]
    joint = sorted(set.intersection(*(set(history[i]) for i in active)))
    same = [t for t in joint if all(history[i][t]["status"] == cut[i] for i in active)]
    assert joint == ["2008-11-28", "2022-04-29"] and not same
    print("All seven recorded", joint, "with the same status combination", same)
    counts = summary(q, fresh)
    assert (counts["flags"], counts["dates"], counts["paths"]) == (486, 318, 442)
    print("Measured", summary(q, measured))
    print("Fresh", counts)
    return [compare(i, j, q, cut, history, measured, fresh) for i, j in combinations(questions, 2)]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    rows = build()
    dest = ROOT / "question_overlap.csv"
    s = io.StringIO()
    w = csv.DictWriter(s, fieldnames=rows[0].keys(), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    if args.write:
        dest.write_bytes(s.getvalue().encode())
    else:
        assert s.getvalue().encode() == dest.read_bytes()


if __name__ == "__main__":
    main()
