"""Cutoff dates are inclusive. No market observations after the cut are needed."""
from datetime import date

import pytest

from month_end import CUT, DAY, END, HERE, build, conditional_status, eligible, render


@pytest.mark.parametrize("lo,hi", [(30, 180), (30, 270), (60, 365), (90, 450)])
def test_late_publication_cannot_enter(lo, hi):
    tape = [(END-d*DAY, sign) for d, sign in ((hi+1, -1), (hi, 1), (lo, -1), (lo-1, 1))]
    late = tape+[(CUT+DAY, 1), (END, -1)]
    assert eligible(tape, 1, END, lo, hi) == (2, END-hi*DAY, END-lo*DAY)
    assert eligible(tape, 1, END, lo, hi) == eligible(late, 1, END, lo, hi)
    assert eligible(tape, -1, END, lo, hi) == (2, END-lo*DAY, None)


def test_status_precedence():
    assert conditional_status(True, True, True, 500, 270) == "unresolved"
    assert conditional_status(False, False, True, 500, 270) == "turn missing"
    assert conditional_status(False, True, True, 500, 270) == "continuing"
    assert conditional_status(False, True, False, 270, 270) == "cooldown"
    assert conditional_status(False, True, False, 271, 270) == "fresh"


def test_release_window_table():
    data = build()
    assert render(data) == (HERE/"month_end.csv").read_text()
    assert all(r["latest"] <= date(2026, 12, 1) for r in data)
    assert all(r["release_side_asof"] == r["release_side_at_end"] for r in data)
    assert [r["id"] for r in data if r["conditional_category"] == "fresh"] == ["Q09", "Q13", "Q04"]
    assert [r["id"] for r in data if r["leg1_turn_at_end"] != r["leg1_turn_asof"]] == ["Q10"]
