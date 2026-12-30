"""Partial and revised histories cannot manufacture agreement."""
from audit_release import ism_replay
from ism_timing import compare


def test_exact_dates_and_revised_signs_are_different_checks():
    x = [4, 3, 2, 1, 2, 3, 4]
    assert compare(x, x[:-1]+[None], 1) == (6, "", "")
    assert compare(x, x, 1) == (7, 7, 1)
    assert compare(x, [5]+x[1:], 1) == (7, 6, 1)
    assert compare(x, [3]*7, 1) == (7, 2, 0)


def test_observed_manufacturing_dates():
    ism_replay()
