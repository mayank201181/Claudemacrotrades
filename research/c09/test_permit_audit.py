"""Check interval arithmetic, publication cutoffs and reproducibility without quotes."""
from datetime import date
from fractions import Fraction
from itertools import product

from audit_release import permit_inputs
from permit_audit import bounds, interval, single_vintage, tabular, vertical


def test_bounds_equal_direct_enumeration_including_shared_months():
    readings = [(Fraction(x, 12), Fraction(x+1, 12)) for x in (9, 11, 10, 8, 7, 13, 15)]
    state, limits = bounds(readings)
    slopes = []
    for seq in product(*readings):
        averages = [sum(seq[i:i+3])/3 for i in range(5)]
        centre = averages.pop(2)
        slopes.append([(x-centre)*100 for x in averages])
    assert [(min(x), max(x)) for x in zip(*slopes)] == limits
    assert state == "supports_trough"


def test_missing_month_and_postdated_estimate_cannot_force_direction():
    d, later = date(2020, 5, 1), date(2020, 5, 2)
    samples = {j: [(d, 500, 1)] for j in list(range(7))+list(range(12, 19))}
    samples[5] = [(later, 500, 1)]
    assert interval(samples, 18, d) == (6, "incomplete", [])
    assert interval(samples, 18, later)[:2] == (7, "unresolved")
    assert single_vintage({j: Fraction(8) for j in range(19)}, 18) == 0
    assert bounds([(v, v) for v in (1, 2, 3, 4, 5, 6, 7)])[0] == "inconsistent"


def test_table_units_and_vertical_months_on_synthetic_inputs():
    assert tabular("Permits 1.22 .60 1,50 + 5 - 2", "millions") == [1220, 600, 1500]
    assert tabular("PERMITS   999   1,012   2345  -4  22", "thousands") == [999, 1012, 2345]
    assert vertical("  April (r)  1,005 30 5 1,006", "April") == 1006


def test_every_frozen_permit_assignment():
    permit_inputs()
