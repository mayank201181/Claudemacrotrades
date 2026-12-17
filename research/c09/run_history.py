"""Rebuild the samples used for fresh, continuing and early recurring flags.

Only the published US discovery clocks, terminal signs and pinned C08 phases
are read. Measure how many runs and open horizons underlie the existing counts.
No new conditional hit rate is estimated for long runs or for disjoint paths.
"""
from __future__ import annotations

import argparse
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
import csv
from datetime import date, timedelta
from fractions import Fraction
import gzip
from hashlib import sha256
import io
import json
import math
import os
from pathlib import Path

from turn_attribution import HERE, clock_data, rows, table

STATES = ("fresh", "continuing", "cooldown")
DAY = timedelta(days=1)


def phase_calendar(work):
    path = work/"research"/"c08"/"phase_changes.csv.gz"
    expected = json.loads((HERE/"manifest.json").read_text())["c08_sha256"][path.name]
    assert sha256(path.read_bytes()).hexdigest() == expected
    with gzip.open(path, "rt") as f:
        pairs = [(date.fromisoformat(r["date"]), r["phase"]) for r in csv.DictReader(f)
                 if r["economy"] == "USA"]
    changes, labels = zip(*pairs)
    assert list(changes) == sorted(set(changes)) and changes[0] == date(1900, 1, 1)
    return changes, labels


def terminal_dates(questions):
    covered = {(q["market"], q["horizon"]) for q in questions.values()}
    codes = {t["target"]: (t["instrument"], t["horizon"]) for t in rows("targets.csv")
             if t["mode"] == "forward" and t["sign"] == "1"
             and (t["instrument"], t["horizon"]) in covered}
    assert len(codes) == len(covered)
    paths = defaultdict(dict)
    for r in rows("market_signs.csv.gz"):
        if r["target"] in codes:
            p = paths[codes[r["target"]]]
            day = date.fromisoformat(r["date"])
            end = date.fromisoformat(r["end"]) if r["end"] else None
            sign = int(r["sign"])
            assert day not in p and (end is None) == (sign == -9)
            assert not end or (sign in (-1, 0, 1) and end > day)
            p[day] = (end, sign)
    return paths


def age(begin, end):
    return (end.year-begin.year)*12+end.month-begin.month+1


def active_runs(decisions, spacing):
    """Cover and space every onset before checking whether its terminal close exists."""
    last = current = prior = None
    for d, on in decisions:
        assert prior is None or age(prior, d) == 2
        prior = d
        if not on:
            current = None
            continue
        if current is None:
            current = d
            if last is None or (d-last).days > spacing:
                label = "fresh"
                last = d
            else:
                label = "cooldown"
        else:
            label = "continuing"
        yield d, label, current, last


def reconstruct(q, clocks, states, meta, path, phases):
    signals = [(q["signal"], int(q["side"]))]
    if q["confirm"] != "-1":
        signals.append((q["confirm"], int(q["side2"])))
    first = max([1976 if q["state"] == "slope_pos" else 1970]+[meta[i] for i, _ in signals])
    minimum = 5 if q["window"] == "0" else 7
    left, right = int(q["to_days"]), int(q["from_days"])
    symbol = q["market"] if q["state"] in ("above_ma", "high_rv") else "USA"
    history = []
    candidates, successes = Counter(), Counter()
    facts = {}
    changes, labels = phases
    direction = int(q["target_sign"])
    for d in sorted(path):
        if d.year < first:
            continue
        end, sign = path[d]
        state = 1 if q["state"] == "all" else states[q["state"], symbol, first][d]
        group = d.month, labels[bisect_left(changes, d)-1]
        releases = []
        valid = state >= 0
        for idx, side in signals:
            tape = clocks[idx, first]
            a = bisect_left(tape, (d-left*DAY,))
            b = bisect_right(tape, (d-right*DAY, 2))
            valid &= b-a >= minimum
            releases.append(max((t for t, value, _ in tape[a:b] if value == side), default=None))
        on = valid and state == 1 and all(releases)
        history.append((d, on))
        defined = bool(valid and group[1] and end)
        if defined:
            candidates[group] += 1
            successes[group] += int(sign == direction)
        if on:
            facts[d] = (defined, group, end, sign, releases)
    assert sum(candidates.values()) == int(q["n_base"])
    assert sum(successes.values()) == int(q["base_hits"])
    previous = {}
    for d, status, run, retained in active_runs(history, max(270, left-right)):
        defined, group, end, sign, releases = facts[d]
        old = previous.get(status)
        if defined:
            if old:
                assert old[1] < end
            previous[status] = d, end
        yield dict(id=q["id"], cell=q["cell"], decision=d, status=status, run_start=run,
                   month_number=age(run, d), retained_onset=retained, turn_1=releases[0],
                   turn_2=releases[1] if len(releases) > 1 else None, phase=group[1],
                   measured=defined, end=end, hit=int(sign == direction) if defined else None,
                   match_n=candidates[group] if defined else None,
                   match_hits=successes[group] if defined else None,
                   prior_decision=old[0] if old else None, prior_end=old[1] if old else None,
                   prior_open=bool(old and old[1] > d) if defined else None)


def verify(rows_, q, reference, onsets):
    measured = [r for r in rows_ if r["measured"]]
    assert len(measured) == int(q["n_events"])
    assert len([r for r in measured if r["status"] == "fresh"]) == len(onsets)
    for r in measured:
        if r["status"] != "fresh":
            continue
        base = onsets[r["decision"]]
        assert r["hit"] == (base["hit"] == "True")
        assert str(r["end"]) == base["end"] and r["phase"] == base["phase"]
        for leg in ("turn_1", "turn_2"):
            assert str(r[leg] or "") == base[leg]
        assert math.isclose(r["match_hits"]/r["match_n"], float(base["matched"]), abs_tol=1e-12)
    for label in (*STATES, "other_active", "all_active"):
        sample = [r for r in measured if r["status"] == label or label == "all_active"
                  or (label == "other_active" and r["status"] != "fresh")]
        n = len(sample)
        hits = sum(r["hit"] for r in sample)
        expected = sum(Fraction(r["match_hits"], r["match_n"]) for r in sample)
        if label == "fresh":
            assert n == int(q["n_episodes"]) and hits == int(q["hits"])
            assert math.isclose(float(expected), float(q["expected"]), rel_tol=1e-12)
        else:
            assert n == int(reference[label+"_n"]) and hits == int(reference[label+"_hits"])
            if n:
                assert math.isclose(float(expected/n), float(reference[label+"_matched"]), abs_tol=1e-11)
                lift = 100*float((hits-expected)/n)
                assert math.isclose(lift, float(reference[label+"_lift_pp"]), abs_tol=1e-9)
        if label in STATES:
            counts = Counter(r["run_start"] for r in sample)
            yield dict(id=q["id"], status=label, measured=n, runs=len(counts),
                       one_run_max=max(counts.values(), default=0),
                       prior_open=sum(r["prior_open"] for r in sample),
                       unmeasured=sum(r["status"] == label and not r["measured"] for r in rows_),
                       hits=hits, expected=format(float(expected), ".15g"))


def at_cut(flag, history):
    """Count rows and runs only. Never score a response for the partial month."""
    if flag["status"] not in STATES:
        return {}
    start = date.fromisoformat(flag["run_start"])
    cut = date.fromisoformat(flag["as_of"])
    number = age(start, cut)
    sample = [r for r in history if r["measured"] and r["status"] == flag["status"]]
    raw = [r for r in history if r["run_start"] == start]
    assert len(raw) == number-1
    assert (number > 1) == (flag["status"] == "continuing")
    assert len(sample) == int(flag["analogue_n"]) and sum(r["hit"] for r in sample) == int(flag["analogue_hits"])
    if number > 1:
        assert str(raw[-1]["decision"]) == flag["prior_month_end"]
    runs = {r["run_start"] for r in sample}
    same_age = {r["run_start"] for r in sample if r["month_number"] >= number}
    return dict(run_month_number=number, analogue_runs=len(runs), analogue_runs_reaching_age=len(same_age),
                analogue_prior_open=sum(r["prior_open"] for r in sample),
                analogue_current_run=sum(r["run_start"] == start for r in sample))


def read_histories(path):
    """Read only the published monthly context for the as-of table."""
    histories = defaultdict(list)
    with gzip.open(path, "rt") as stream:
        for r in csv.DictReader(stream):
            for k in ("run_start", "decision"):
                r[k] = date.fromisoformat(r[k])
            r["month_number"] = int(r["month_number"])
            r["measured"] = r["measured"] == "True"
            if r["measured"]:
                r["hit"] = int(r["hit"])
                r["prior_open"] = r["prior_open"] == "True"
            histories[r["id"]].append(r)
    return histories


def encode(records):
    f = io.StringIO()
    writer = csv.DictWriter(f, fieldnames=records[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    return f.getvalue().encode()


def build(work):
    phases = phase_calendar(work)
    questions, reference = table("shortlist.csv"), table("redteam_b.csv")
    inputs = {q[k] for q in questions.values() for k in ("signal", "confirm")} - {"-1"}
    meta, clocks, states = clock_data(inputs)
    paths = terminal_dates(questions)
    onsets = defaultdict(dict)
    for e in rows("odds_episodes.csv"):
        if e["sample"] == "discovery":
            onsets[e["id"]][date.fromisoformat(e["decision"])] = e
    histories, summary = {}, []
    for name, q in questions.items():
        path = paths[q["market"], q["horizon"]]
        records = list(reconstruct(q, clocks, states, meta, path, phases))
        summary.extend(verify(records, q, reference[name], onsets[name]))
        histories[name] = records
    totals = Counter()
    for r in summary:
        totals[r["status"]] += r["measured"]
    assert totals == {"fresh": 486, "continuing": 3327, "cooldown": 139}
    return histories, summary


def write_or_check(folder, histories, summary, check):
    content = encode([r for group in histories.values() for r in group])
    payload = io.BytesIO()
    with gzip.GzipFile(fileobj=payload, mode="wb", mtime=0) as gz:
        gz.write(content)
    if check:
        assert gzip.decompress((folder/"flag_history.csv.gz").read_bytes()) == content
        assert (folder/"run_support.csv").read_bytes() == encode(summary)
    else:
        (folder/"flag_history.csv.gz").write_bytes(payload.getvalue())
        (folder/"run_support.csv").write_bytes(encode(summary))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--work", type=Path, default=Path(os.environ.get("C09_WORK", HERE.parents[2]/"work")))
    cli.add_argument("--out", type=Path, default=HERE)
    cli.add_argument("--check", action="store_true")
    opts = cli.parse_args()
    ledgers, info = build(opts.work)
    write_or_check(opts.out, ledgers, info, opts.check)
    if opts.check:
        for name, reading in table("odds_now.csv").items():
            details = at_cut(reading, ledgers[name])
            assert all(int(reading[k]) == v for k, v in details.items())
    print("Reconciled", sum(len(g) for g in ledgers.values()), "active month-ends and",
          sum(x["measured"] for x in info), "measured outcomes.")
