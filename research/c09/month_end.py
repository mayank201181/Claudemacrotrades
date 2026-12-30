"""Age known releases to 31 December. No market state, activity flag or outcome after the cut.

The minimum lag on every leg exceeds the time remaining in the month. A print
first published after the cut cannot enter the month-end lookback. Missing or
stale observations stay unresolved even if the archived turns appear to fit.
"""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
import csv
from datetime import date
import io

from turn_attribution import CUT, DAY, HERE, rows, table

END = date(2026, 12, 31)


def read_tapes(questions):
    subset = {x[k] for x in questions.values() for k in ("signal", "confirm")}-{"-1"}
    starts = {s["signal"]: int(s["discovery_start"][:4]) for s in rows("signals.csv")}
    records = defaultdict(list)
    for name in ("discovery", "common"):
        for r in rows(name+"_clocks.csv.gz"):
            if r["signal"] in subset:
                start = int(r.get("year", starts[r["signal"]]))
                records[r["signal"], start].append((date.fromisoformat(r["available"]), int(r["direction"])))
    for tape in records.values():
        assert max(tape)[0] <= CUT and [x[0] for x in tape] == sorted(set(x[0] for x in tape))
    return records, starts


def eligible(tape, side, date_, minimum, maximum):
    first = bisect_left(tape, (date_-maximum*DAY,))
    last = bisect_right(tape, (date_-minimum*DAY, 2))
    within = tape[first:last]
    turn = next((t for t, s in reversed(within) if s == side), None)
    opposite = next((t for t, s in reversed(within) if turn and t > turn and s == -side), None)
    return last-first, turn, opposite


def conditional_status(unresolved, turns, prior, days, gap):
    if unresolved:
        return "unresolved"
    if not turns:
        return "turn missing"
    if prior:
        return "continuing"
    return "fresh" if days is None or days > gap else "cooldown"


def build():
    questions = table("shortlist.csv")
    tapes, starts = read_tapes(questions)
    report = []
    for reading in rows("odds_now.csv"):
        q = questions[reading["id"]]
        assert reading["as_of"] == str(CUT) and reading["prior_month_end"] == "2026-11-30"
        assert q["cell"] == reading["cell"]
        ids = [(q["signal"], int(q["side"]))]
        if q["confirm"] != "-1":
            ids.append((q["confirm"], int(q["side2"])))
        floor = max([1976 if q["state"] == "slope_pos" else 1970]+[starts[i] for i, _ in ids])
        lo, hi = int(q["from_days"]), int(q["to_days"])
        assert END-lo*DAY <= CUT
        required = 5 if q["window"] == "0" else 7
        assert required == int(reading["min_assessments"])
        turns = enough = current = True
        stale = False
        detail = {}
        for num, (idx, side) in enumerate(ids, 1):
            tape = tapes[idx, floor]
            stem = f"leg{num}_"
            now, before, reversal = eligible(tape, side, CUT, lo, hi)
            assert now == int(reading[stem+"reports"])
            assert str(before or "") == reading[stem+"qualifying_turn"]
            assert str(reversal or "") == reading[stem+"opposite_in_window"]
            current &= now >= required and before is not None
            n, turn, after = eligible(tape, side, END, lo, hi)
            enough &= n >= required
            turns &= turn is not None
            last = date.fromisoformat(reading[stem+"latest_assessment"])
            reference = date.fromisoformat(reading[stem+"reference_end"])
            assert last == tape[-1][0] <= CUT
            stale |= (END-last).days > 62 or (END-reference).days > 125
            detail.update({stem+k: v for k, v in dict(
                series=reading[stem+"series"], reports_asof=now, reports_at_end=n, turn_asof=before,
                turn_at_end=turn, later_opposite_at_end=after, last_assessment_asof=last).items()})
        assert str(current) == reading["releases_met"]
        status = reading["status"]
        prior = reading["prior_active"] == "True"
        anchor = reading["previous_retained_onset"]
        distance = (END-date.fromisoformat(anchor)).days if anchor else None
        spacing = max(270, hi-lo)
        possible = conditional_status(stale or not enough or status == "unknown", turns, prior, distance, spacing)
        report.append(dict(id=q["id"], rank=reading["rank"], grade=reading["grade"], as_of=CUT,
                           status_asof=status, market=q["market"], direction=reading["direction"],
                           sessions=q["horizon"], calendar_end=END, earliest=END-hi*DAY, latest=END-lo*DAY,
                           required_per_leg=required, reports_sufficient=enough, qualifying_turns=turns,
                           release_side_asof=current, release_side_at_end=enough and turns,
                           stale_without_updates=stale, state=q["state"], state_met_asof=reading["state_met"],
                           conditional_category=possible, active_in_november=prior, previous_retained=anchor,
                           gap_days_at_end=distance, required_gap_exclusive=spacing, **detail))
    assert len(report) == 20 and Counter(r["conditional_category"] for r in report) == {
        "unresolved": 7, "turn missing": 4, "fresh": 3, "continuing": 5, "cooldown": 1}
    return report


def render(data):
    stream = io.StringIO()
    columns = list(dict.fromkeys(k for r in data for k in r))
    writer = csv.DictWriter(stream, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    writer.writerows(data)
    return stream.getvalue()


if __name__ == "__main__":
    records = build()
    (HERE/"month_end.csv").write_text(render(records))
    print([r["id"] for r in records if r["conditional_category"] == "fresh"])
