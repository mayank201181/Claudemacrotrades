"""Attribute the published continuing and cooldown lifts to successive active readings.

Prior means the most recent active date, whether fresh, continuing or in cooldown.
Keep each ID and status denominator unchanged. No fit or new conditional rate.
"""

from __future__ import annotations

import argparse
import gzip
from collections import defaultdict
from fractions import Fraction
from math import isclose

from control_dates import HERE, encode, rows

REPEATS = ("continuing", "cooldown")
PARTS = (
    "same_turns",
    "new_turn",
    "pending",
    "ended",
    "unknown",
    "after_fresh",
    "after_continuing",
    "after_cooldown",
)


def prior(now, previous):
    assert previous["decision"] < now["decision"]
    assert (previous["run_start"] == now["run_start"]) == (now["status"] == "continuing")
    changed = []
    for i in ("1", "2"):
        k = "turn_" + i
        earlier, later = previous[k], now[k]
        assert bool(earlier) == bool(later) and earlier <= later
        if earlier != later:
            changed.append(i)
    if previous["measured"] == "True":
        assert previous["end"] > previous["decision"]
        result = "pending" if previous["end"] > now["decision"] else "ended"
    else:
        # Censored prior decisions (including November at the cut) supply no endpoint.
        result = "unknown"
    return dict(
        previous=previous["decision"],
        previous_status=previous["status"],
        previous_end=previous["end"],
        previous_turn_1=previous["turn_1"],
        previous_turn_2=previous["turn_2"],
        changed_legs="|".join(changed),
        turns="new_turn" if changed else "same_turns",
        prior_result=result,
    )


def split(records, ref):
    status = ref["status"]
    group = [r for r in records if r["status"] == status and r["sample"] == "history"]
    n = len(group)
    assert n == int(ref["measured"])
    out = dict(id=ref["id"], status=status, n=n, runs=int(ref["runs"]))
    expected = Fraction(0)
    count = defaultdict(int)
    contribution = defaultdict(Fraction)
    for r in group:
        p = Fraction(int(r["match_hits"]), int(r["match_n"]))
        expected += p
        value = (int(r["hit"]) - p) * 100 / n
        r["contribution_pp"] = format(float(value), ".15g")
        for name in (r["turns"], r["prior_result"], "after_" + r["previous_status"]):
            count[name] += 1
            contribution[name] += value
    hits = sum(int(r["hit"]) for r in group)
    assert hits == int(ref["hits"]) and isclose(float(expected), float(ref["expected"]), abs_tol=1e-11)
    lift = 100 * (hits - expected) / (n or 1)
    for partition in (PARTS[:2], PARTS[2:5], PARTS[5:]):
        assert sum(count[k] for k in partition) == n and sum(contribution[k] for k in partition) == lift
    out["lift_pp"] = format(float(lift), ".15g") if n else ""
    for k in PARTS:
        out[k] = count[k]
        out[k + "_pp"] = format(float(contribution[k]), ".15g") if n else ""
    return out


def build():
    hist = defaultdict(list)
    for r in rows("flag_history.csv.gz"):
        hist[r["id"]].append(r)
    counts = {(r["id"], r["status"]): r for r in rows("run_support.csv")}
    answers = {r["id"]: r for r in rows("redteam_b.csv")}
    details, summary = [], []
    for s in rows("odds_now.csv"):
        name = s["id"]
        history = hist[name]
        if s["status"] in REPEATS:
            assert s["switched_on"] == "True"
            history.append(
                dict(
                    decision=s["as_of"],
                    status=s["status"],
                    run_start=s["run_start"],
                    turn_1=s["leg1_qualifying_turn"],
                    turn_2=s["leg2_qualifying_turn"],
                    measured="False",
                    hit="",
                    match_hits="",
                    match_n="",
                )
            )
        group = []
        for earlier, now in zip(history, history[1:]):
            if now["status"] not in REPEATS:
                continue
            at_cut = now["decision"] == s["as_of"]
            if not at_cut and now["measured"] != "True":
                continue
            group.append(
                dict(
                    id=name,
                    decision=now["decision"],
                    status=now["status"],
                    sample="snapshot" if at_cut else "history",
                    run_start=now["run_start"],
                    turn_1=now["turn_1"],
                    turn_2=now["turn_2"],
                    **prior(now, earlier),
                    hit=now["hit"],
                    match_hits=now["match_hits"],
                    match_n=now["match_n"],
                    contribution_pp="",
                )
            )
        for status in REPEATS:
            info = split(group, counts[name, status])
            if info["n"]:
                assert isclose(float(info["lift_pp"]), float(answers[name][status + "_lift_pp"]), abs_tol=1e-9)
            summary.append(info)
        details.extend(group)
    assert len(details) == 3466 + 6 and len(summary) == 40
    return details, summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    opt = p.parse_args()
    if not __debug__:
        raise SystemExit("Enable assertions")
    for fname, table in zip(("repeat_history.csv.gz", "repeat_support.csv"), build(), strict=True):
        path = HERE / fname
        raw = encode(table)
        if opt.write:
            path.write_bytes(gzip.compress(raw, mtime=0) if path.suffix == ".gz" else raw)
        else:
            check = path.read_bytes()
            assert raw == (gzip.decompress(check) if path.suffix == ".gz" else check)
        print(fname, len(table))


if __name__ == "__main__":
    main()
