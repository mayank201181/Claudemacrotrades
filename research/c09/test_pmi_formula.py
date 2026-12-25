"""Show how the signed PMI decision can change under documented input revisions."""

from itertools import product

from audit_release import pmi_replay
from curve_vintages import sign
from pmi_formula import EQUAL, PRIOR, bounds, candidates, fits, weighted


def test_component_order_and_rounding_budget():
    assert [weighted((0,) + tuple(int(i == j) for i in range(5)), PRIOR) for j in range(5)] == list(PRIOR)
    assert list(candidates(1100)) == [10, 11, 12]
    assert list(candidates(1101)) == [11, 12]
    assert list(candidates(1099)) == [10, 11]
    assert fits((9, 10, 10, 10, 10, 10), EQUAL) == 1
    assert fits((8, 10, 10, 10, 10, 10), EQUAL) == 0


def test_shared_months_constrained_to_one_rounding_choice():
    # Only the two incoming/outgoing months can change a neighbouring SMA comparison.
    panel = [(0,) + (x,) * 5 for x in (19, 15, 13, 10, 13, 15, 19)]
    paths = product(*(range(v[1] - 1, v[1] + 2) for v in panel))
    assert {sign(p, 1) for p in paths} == {0, 1}
    assert bounds(panel, range(7), PRIOR) == "0|1"
    panel[1] = panel[5] = (0,) + (16,) * 5
    assert bounds(panel, range(7), PRIOR) == "1"


def test_original_schedule_and_archive_coverage():
    pmi_replay()
