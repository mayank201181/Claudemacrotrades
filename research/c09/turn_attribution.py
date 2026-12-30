"""Trace the clocks behind the 486 selected US onsets and 20 cut readings.

Reads only public signs, state flags and published dates. No search, scoring,
regime reclassification, price data, or held sample is needed.
"""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections import defaultdict
import csv
from datetime import date, timedelta
import gzip
from pathlib import Path

HERE = Path(__file__).resolve().parent
CUT = date(2026, 12, 16)
DAY = timedelta(days=1)


def rows(name):
    reader = gzip.open if name.endswith(".gz") else open
    with reader(HERE / name, "rt", newline="") as src:
        yield from csv.DictReader(src)


def table(name):
    return {x["id"]: x for x in rows(name)}


def clock_data(needed):
    signals = {x["signal"]: int(x["discovery_start"][:4]) for x in rows("signals.csv")}
    clocks = defaultdict(list)
    for kind in ("discovery", "common"):
        for x in rows(kind+"_clocks.csv.gz"):
            key = x["signal"]
            if key in needed:
                start = int(x["year"]) if kind == "common" else signals[key]
                clocks[key, start].append((date.fromisoformat(x["available"]),
                                           int(x["direction"]), x["eligible"] == "1"))
    for c in clocks.values():
        assert len(c) == len(set(t for t, _, _ in c)) and c == sorted(c)
    states = defaultdict(dict)
    for x in rows("state_clocks.csv.gz"):
        if x["state"] in ("above_ma", "high_rv", "bull", "bear", "dd10", "slope_pos"):
            states[x["state"], x["symbol"], int(x["start"])][date.fromisoformat(x["date"])] = int(x["value"])
    return signals, clocks, states


def assess(tape, side, decision, left, right):
    """Opposites after the assigned turn, inside the test window or known only by decision."""
    a = bisect_left(tape, (left,))
    b = bisect_left(tape, (right+DAY,))
    z = bisect_right(tape, (decision, 2))
    trigger = next((u for u in reversed(tape[a:b]) if u[1] == side), None)
    latest = next((u for u in reversed(tape[:z]) if u[1]), None)
    inside = recent = None
    if trigger:
        inside = next((d for d, s, _ in reversed(tape[a:b]) if d > trigger[0] and s == -side), None)
        recent = next((d for d, s, _ in reversed(tape[b:z]) if s == -side), None)
    return dict(reports=b-a, turn=trigger[0] if trigger else None, quality=trigger[2] if trigger else None,
                opposite_in_window=inside, opposite_too_recent=recent,
                last_nonzero=latest[0] if latest else None, last_side=latest[1] if latest else 0)


def iso(d):
    return d.isoformat() if d else ""


def check_cut(snapshot, legs, release_ok, prior_fit, prior_state, prior_onset, flag):
    assert snapshot["releases_met"] == str(release_ok)
    assert snapshot["prior_releases_met"] == str(prior_fit)
    assert snapshot["prior_state_met"] == (str(prior_state == 1) if prior_state != -1 else "")
    assert snapshot["previous_retained_onset"] == iso(prior_onset)
    assert snapshot["status"] == flag
    for num, leg in enumerate(legs, 1):
        def reading(field):
            return snapshot[f"leg{num}_{field}"]
        assert reading("qualifying_turn") == iso(leg["turn"])
        assert reading("opposite_in_window") == iso(leg["opposite_in_window"])
        assert reading("opposite_since") == iso(leg["opposite_too_recent"] or leg["opposite_in_window"])
        assert reading("latest_turn") == iso(leg["last_nonzero"])
        assert int(float(reading("latest_side"))) == leg["last_side"]
        assert int(float(reading("reports"))) == leg["reports"]
        assert reading("in_window") == str(leg["turn"] is not None)
        if leg["turn"]:
            assert reading("qualifying_quality_flag") == str(leg["quality"])


def trace(q, snapshot, cases, meta, clocks, states):
    spec = [(q["signal"], int(q["side"]))]
    if q["confirm"] != "-1":
        spec.append((q["confirm"], int(q["side2"])))
    start = max([1976 if q["state"] == "slope_pos" else 1970] + [meta[i] for i, _ in spec])
    symbol = q["market"] if q["state"] in ("above_ma", "high_rv") else "USA"
    timeline = states["bull", "USA", 1970]
    dates = sorted(d for d in timeline if d.year >= start)
    assert dates[-1] == date.fromisoformat(snapshot["prior_month_end"])
    assert all(12*(b.year-a.year)+b.month-a.month == 1 for a, b in zip(dates, dates[1:]))
    minimum = 5 if q["window"] == "0" else 7
    lo, hi = int(q["from_days"]), int(q["to_days"])
    spacing = max(270, hi-lo)
    old_state, prior_covered, prior_fit, prior_active = -1, False, False, False
    old_legs = []
    prior = last = None
    for d in dates+[CUT]:
        at_cut = d == CUT
        if q["state"] == "all":
            state = 1
        elif at_cut:
            # The cut is an incomplete month. Take its published market state as
            # given. The turn arithmetic and month-end cooldown are reconstructed.
            state = {"True": 1, "False": 0, "": -1}[snapshot["state_met"]]
        else:
            state = states[q["state"], symbol, start][d]
        left, right = d-hi*DAY, d-lo*DAY
        legs = [assess(clocks[k, start], side, d, left, right) for k, side in spec]
        covered = all(x["reports"] >= minimum for x in legs)
        release_ok = covered and all(x["turn"] for x in legs)
        active = release_ok and state == 1
        onset = active and not prior_active and (last is None or (d-last).days > spacing)
        flag = ("inactive" if not active else "continuing" if prior_active else
                "fresh" if onset else "cooldown")
        if at_cut:
            stale = any(snapshot.get(k) == "True" for k in ("target_stale", "state_stale",
                                                            "leg1_stale", "leg2_stale"))
            if stale or not covered or state == -1 or not snapshot["prior_day_phase"]:
                flag = "unknown"
            check_cut(snapshot, legs, release_ok, prior_fit, old_state, last, flag)
        if d in cases or at_cut:
            if not at_cut:
                assert onset
                assert [iso(x["turn"]) for x in legs] == [cases[d][f"turn_{i+1}"] for i in range(len(legs))]
            flip = flag in ("fresh", "cooldown") and prior_fit and old_state == 0
            old_ok = flip and all(x["turn"] >= left for x in old_legs)
            unchanged = old_ok and all(x["turn"] == y["turn"] for x, y in zip(legs, old_legs))
            inside = any(x["opposite_in_window"] for x in legs)
            recent = any(x["opposite_too_recent"] for x in legs)
            last_opposite = any(x["turn"] and x["last_side"] == -s for x, (_, s) in zip(legs, spec))
            if at_cut:
                assert str(last_opposite) == snapshot["latest_turn_still_opposite"]
                assert str(inside or recent) == snapshot["later_opposite_turn"]
            details = {}
            for num, (leg, (key, side)) in enumerate(zip(legs, spec), 1):
                details[f"signal_{num}"] = key
                details[f"side_{num}"] = side
                details[f"prior_turn_{num}"] = old_legs[num-1]["turn"] if old_legs else None
                details.update({f"{k}_{num}": v for k, v in leg.items()})
            yield dict(id=q["id"], cell=q["cell"], sample="snapshot" if at_cut else "discovery",
                       decision=d, status=flag, state=q["state"], state_code=state, prior=prior,
                       prior_state_code=old_state, prior_covered=prior_covered, prior_fit=prior_fit,
                       prior_active=prior_active, prior_retained=last, earliest=left, latest=right,
                       min_reports=minimum, reports_sufficient=covered, releases_met=release_ok,
                       state_flip_prior_signal=flip, prior_turns_still_fit=old_ok, unchanged=unchanged,
                       opposite_inside=inside, opposite_too_recent=recent,
                       recent_only=recent and not inside, last_sign_opposite=last_opposite,
                       **details)
        if onset:
            last = d
        old_state, prior_covered, prior_fit, prior_active = state, covered, release_ok, active
        old_legs, prior = legs, d


def build():
    ranked, now, red = map(table, ("shortlist.csv", "odds_now.csv", "redteam_b.csv"))
    cases = defaultdict(dict)
    for x in rows("odds_episodes.csv"):
        if x["sample"] == "discovery":
            assert x["economy"] == "USA"
            cases[x["id"]][date.fromisoformat(x["decision"])] = x
    signals = {x[k] for x in ranked.values() for k in ("signal", "confirm")} - {"-1"}
    data = clock_data(signals)
    result = []
    for key, q in ranked.items():
        values = list(trace(q, now[key], cases[key], *data))
        studied = values[:-1]
        assert len(studied) == int(q["n_episodes"]) == len(cases[key])
        for label, column in [("opposite_inside", "opposite_now_latest"),
                              ("state_flip_prior_signal", "state_flip_prior_signal"),
                              ("prior_turns_still_fit", "state_reactivation"),
                              ("unchanged", "same_turn_no_refresh")]:
            assert sum(x[label] for x in studied) == int(red[key][column])
        assert sum(not x["prior_covered"] for x in studied) == int(red[key]["coverage_restart"])
        assert sum(not (x["quality_1"] and x.get("quality_2", True)) for x in studied) == int(
            red[key]["no_local_eligibility"])
        result.extend(values)
    return result


if __name__ == "__main__":
    data = build()
    keys = list(dict.fromkeys(key for row in data for key in row))
    with (HERE / "turn_attribution.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=keys, lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)
    print(len(data), "reconciled month-end and cut decisions")
