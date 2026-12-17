"""Tests for the published US comparison-date ledger."""
from datetime import date
from fractions import Fraction
from math import isclose

from audit_release import control_replay
from control_dates import POOLS, contributions, describe, inside, margins, reports


def row(year, hit, prior, status="fresh", state=1):
    return dict(id="Q", date=date(year, 9, 30), end=date(year+1, 1, 31), hit=hit, phase="IP+",
                phase_conflict=0, state=state, prior_state=prior, releases=int(status != "off"), status=status)


def test_windows_include_boundaries_and_era_limits():
    tape = [(date(2026, 8, 31), 1), (date(2026, 9, 1), 1), (date(2026, 9, 15), 0),
            (date(2026, 9, 30), -1), (date(2026, 10, 1), -1)]
    assert reports(tape, date(2026, 10, 30), 30, 59, 1) == (3, date(2026, 9, 1))
    assert reports(tape, date(2026, 10, 30), 30, 59, -1) == (3, date(2026, 9, 30))
    assert not any(inside(row(1999, 1, 0), k) for k in ("pre2000", "2000_17"))
    assert not any(inside(row(2017, 1, 0), k) for k in ("2000_17", "2018plus"))


def test_shared_control_and_singleton_keep_whole_denominator():
    panel = [row(1980, 1, 0), row(1982, 1, 0), row(1984, 0, 0, "off"), row(1986, 1, 1),
             row(1988, 1, 1, "off", 0)]
    stats = [margins(panel, k) for k in POOLS]
    assert [v["matched"] for v in stats] == [Fraction(4, 5), Fraction(3, 4), Fraction(7, 9)]
    parts = contributions(panel)
    assert [r["outside_dates"] for r in parts] == [1, 0]
    assert [r["variable"] for r in parts] == [2, 0]
    assert [r["both_outside_cases"] for r in parts] == [0, 0]
    assert isclose(parts[0]["same_transition_contribution_pp"], 200/9)
    assert parts[1]["same_transition_contribution_pp"] == 0
    assert panel[2]["same_transition_contribution_pp"] == ""
    mass = describe(panel)
    assert mass["state_weight_pct"] == 80 and mass["case_weight_pct"] == 60
    assert isclose(mass["transition_weight_pct"], 100*7/15)


def test_exhausted_groups_cancel_and_distinguish_unknown_state():
    panel = [row(1980, 1, 0), row(1982, 0, 0), row(1984, 0, -1)]
    for pool in POOLS:
        assert margins(panel, pool)["lift_pp"] == 0
    missing, known = contributions(panel)
    assert missing["prior_state"] == -1 and known["prior_state"] == 0
    assert known["free"] == known["variable"] == 0
    assert panel[0]["same_transition_contribution_pp"] == -panel[1]["same_transition_contribution_pp"] > 0
    mass = describe(panel)
    assert mass["case_weight_pct"] == 100 and mass["transition_weight_pct"] < 100


def test_rebuild_discovery_pools():
    control_replay()
