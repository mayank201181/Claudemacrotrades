"""Exact rational review of thin-cell moment differences in the discovery audit."""
from __future__ import annotations

from collections import defaultdict
from datetime import date
from fractions import Fraction
from math import copysign, sqrt
from types import SimpleNamespace

from replicate_b import (HERE, load, match_months, previous_turns, prospective,
                         questions, retrospective, selected_clocks)


def precise_moments(sample):
    probabilities = {key: Fraction(h, size) for key, (size, h, _) in sample.margins().items()}
    errors = [sample.outcomes[t] - probabilities[sample.strata[t]] for t in sample.anchors]
    n = len(errors)
    average = sum(errors) / n
    sums = [sum((e - average) ** k for e in errors) for k in (2, 3, 4)]
    ss, third, fourth = sums
    assert n >= 2 and ss > 0
    # Form each square before the final conversion. No nearly equal
    # floating-point means are subtracted in these standardized moments.
    sr = copysign(sqrt(float((n - 1) * average ** 2 / ss)), average)
    skew = copysign(sqrt(float(n * third ** 2 / ss ** 3)), third)
    return dict(sr=sr, skew=skew, kurt=float(n * fourth / ss ** 2))


def reconstitute(plan, phase_file):
    signs = selected_clocks(plan)
    event_targets = {str(q.target.target) for q in plan if q.target.mode == "event"}
    calendars, extremes = defaultdict(list), defaultdict(list)
    for row in load(HERE / "event_masks.csv.gz"):
        if row["target"] in event_targets:
            idx = int(row["target"])
            t = date.fromisoformat(row["date"])
            calendars[idx].append(t)
            if row["event"] == "1":
                extremes[idx].append(t)
    # The two directions share the same strictly later local market path.
    market_key = {(row["economy"], row["instrument"], int(row["horizon"])): int(row["target"])
                  for row in load(HERE / "targets.csv") if row["sign"] == "1"}
    paths, states, phase = defaultdict(dict), defaultdict(dict), defaultdict(dict)
    for row in load(HERE / "market_signs.csv.gz"):
        idx = int(row["target"])
        t = date.fromisoformat(row["date"])
        calendars[idx].append(t)
        if row["sign"] != "-9":
            paths[idx][t] = SimpleNamespace(move=int(row["sign"]))
    for row in load(HERE / "state_clocks.csv.gz"):
        if row["value"] != "-1":
            key = row["state"], row["symbol"], int(row["start"])
            states[key][date.fromisoformat(row["date"])] = row["value"] == "1"
    used = {q.target.economy for q in plan}
    for row in load(phase_file):
        if row["economy"] in used:
            phase[row["economy"]][date.fromisoformat(row["date"])] = row["phase"]
    for q in plan:
        outcome = q.target
        idx = (outcome.target if outcome.mode == "event" else
               market_key[outcome.economy, outcome.instrument, outcome.horizon])
        dates = [t for t in calendars[idx] if t >= q.start]
        strata = dict(match_months(dates, phase[outcome.economy]))
        signal = dict.fromkeys(dates, True)
        for s, side in q.sources:
            fresh = dict(previous_turns(dates, signs[s.signal, q.start.year], side, q.window))
            signal = {t: signal[t] and fresh[t] for t in signal.keys() & fresh.keys()}
        spacing = max(270, q.window[1] - q.window[0])
        if outcome.mode == "event":
            sample = retrospective(extremes[idx], signal, strata, spacing)
        else:
            symbol = q.state_key()[2] if q.state != "all" else "USA"
            valid = (dict.fromkeys(dates, True) if q.state == "all"
                     else states[q.state, symbol, q.start.year])
            sample = prospective(dates, signal, valid, paths[idx], outcome.sign, strata, spacing)
        yield q.cell, sample


def review(rows, phase_file, tolerance):
    plan = list(questions(HERE, sorted(rows)))
    results = defaultdict(list)
    for cell, sample in reconstitute(plan, phase_file):
        audit, original = rows[cell]
        n = len(sample.anchors)
        assert n == audit["n"] and audit["hits"] == sum(sample.outcomes[d] for d in sample.anchors)
        assert not audit["rankable"]
        for field, exact in precise_moments(sample).items():
            x, y = float(audit[field]), float(original[field])
            if exact:
                assert (x > 0) == (exact > 0) == (y > 0)
            results[n, field].append((x, y, exact))
    for (n, field), pairs in sorted(results.items()):
        yield dict(episodes=n, field=field, reviewed=len(pairs),
                   gaps_above_tolerance=sum(abs(x-y) > tolerance for x, y, _ in pairs),
                   exact_zeros=sum(z == 0 for _, _, z in pairs),
                   max_abs_gap=max(abs(x-y) for x, y, _ in pairs),
                   max_abs_replay_error=max(abs(x-z) for x, _, z in pairs),
                   max_abs_production_error=max(abs(y-z) for _, y, z in pairs),
                   max_scaled_replay_error=max(abs(x-z)/max(1., abs(z)) for x, _, z in pairs),
                   max_scaled_production_error=max(abs(y-z)/max(1., abs(z)) for _, y, z in pairs))
