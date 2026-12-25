"""Check the two timing sources separately from the published PMI signs."""

from datetime import date
from statistics import median

import pytest

from pmi_calendar import AXES, assign, first_sessions, locate, records, serial


def test_stroke_restarts_do_not_add_months():
    line = [(0, 8), (1, 7), (1, 7.125), (2, 3), (4, 5)]
    p = locate([line], (0, 8))
    assert p == [(0, 8), (1, 7.0625), (2, 3), (4, 5)]
    assert assign(p, 10, 14) == {10: 8, 11: 7.0625, 12: 3, 14: 5}
    with pytest.raises(AssertionError):
        locate([[(0, 0), (0, 0.2)]], (0, 0))
    with pytest.raises(AssertionError):
        assign([(0, 5), (1, 2), (2, 2), (3, 4)], 0, 2)


def test_usual_schedule_and_actual_calendar_are_different():
    dates = first_sessions()
    tape = list(records("pmi_timeline.csv"))
    assert all(str(dates.get(serial(r["reference"]), "")) == r["first_session"] for r in tape)
    checked = [r for r in tape if r["calendar_publication"]]
    paper = [r for r in tape if r["paper_period"] == "1"]
    assert (len(tape), len(paper), len(checked)) == (617, 265, 240)
    assert sum(r["paper_period"] == "1" for r in checked) == 97
    assert [
        r["calendar_publication"][:7] for r in checked if r["calendar_publication"] != r["first_session"]
    ] == [f"{y}-01" for y in range(2018, 2027)]
    for role, n, low, mid in [("l1_hit", 7, 29, 31), ("l1_first", 15, 26, 30)]:
        ds = [
            (date.fromisoformat(r["scheduled"]) - date.fromisoformat(r["first_session"])).days
            for r in paper
            if r[role] == "1"
        ]
        assert (len(ds), min(ds), median(ds), max(ds)) == (n, low, mid, 31)


def test_no_new_slot_or_direction_in_a_bundle():
    tape = list(records("pmi_timeline.csv"))
    original = {
        r["reference"]: r
        for r in records("ism_timing.csv")
        if r["signal"] == "L1" and r["reference"] >= "1975-07"
    }
    skipped = []
    for i, r in enumerate(tape):
        t = r["reference"]
        if r["retained"] == "0":
            skipped.append(t)
            assert not r["direction"] and not r["l1_hit"] and not r["l1_first"]
            assert r["scheduled"] == tape[i + 1]["scheduled"]
        else:
            assert all(r[k] == original[t][k] for k in ("direction", "l1_hit", "l1_first", "scheduled"))
    assert skipped == ["2020-06-01", "2020-11-01"] and len(original) == 615


def test_cross_readers_and_uncertain_plot_months():
    counts = list(records("pmi_uk_charts.csv"))
    assert [r["issue"] for r in counts] == list(AXES)
    assert all(
        float(r["max_reader_difference_pt"]) < 0.003 and float(r["correlation_2014"]) > 0.98 for r in counts
    )
    tape = list(records("pmi_timeline.csv"))
    assert [sum(int(r[k]) for r in counts) for k in ("vertices", "assessments", "resolved", "agree")] == [
        680,
        662,
        387,
        379,
    ]
    for r in counts:
        k = r["issue"]
        observations = [t for t in tape if t[k]]
        readable = [t for t in observations if t[k] in ("0", "1", "-1")]
        assert len(observations) == int(r["assessments"])
        assert len(readable) == int(r["resolved"])
        assert int(r["missing"]) == sum(t[k] == "gap" for t in observations)
        assert int(r["unclear"]) == sum(t[k] == "unclear" for t in observations)
        assert sum(t[k] == t["direction"] for t in readable) == int(r["agree"])


def test_1999_window_boundary_and_2001_early_turn_are_separate_evidence():
    t = {r["reference"][:7]: r for r in records("pmi_timeline.csv")}
    feb = t["1999-02"]
    assert feb["aug00"] == feb["feb01"] == feb["l1_first"] == "1" and not feb["calendar_publication"]
    (event,) = [r for r in records("episodes.csv") if r["lead"] == "L1" and r["event"] == "1999-03-31"]
    assert event["hit"] == "0" and not event["release"]
    assert (date.fromisoformat(event["event"]) - date.fromisoformat(feb["first_session"])).days == 30
    assert feb["scheduled"] == "1999-04-01"
    assert t["1997-06"]["aug97"] == t["1997-06"]["nov98"] == "0"
    assert t["1997-06"]["l1_first"] == "1"
    assert t["2001-05"]["feb02"] == t["2001-07"]["direction"] == "1"
    assert t["2001-05"]["direction"] == t["2001-07"]["feb02"] == "0"
    assert [r["mpc_monthly_change"] for r in t.values() if r["mpc_monthly_change"]] == ["1", "-1", "1", "-1"]
