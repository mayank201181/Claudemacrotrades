"""Check the seven-period arithmetic, date deduplication and revision chronology."""

from datetime import date
from fractions import Fraction
from itertools import product

from audit_release import permit_path_checks
from permit_path import BEGIN, LAST, assess, change, margins, published, start


def brute_force(pairs, side):
    """Enumerate both opposing rounding endpoints of each separate annual ratio."""
    low = None
    for vector in product((-1, 1), repeat=7):
        y = [change((a + Fraction(s, 2), b - Fraction(s, 2))) for (a, b), s in zip(pairs, vector, strict=True)]
        means = [sum(y[i : i + 3]) / 3 for i in range(5)]
        centre = means.pop(2)
        gap = min(side * (v - centre) for v in means)
        low = gap if low is None else min(low, gap)
    return low


def test_shared_terms_cancel_before_rounding():
    for direction in (-1, 1):
        pairs = [(Fraction(100 + direction * z), Fraction(100)) for z in (4, 4, 0, -2, 0, 4, 4)]
        assert assess(pairs) == direction
        gap, low = margins(pairs, direction)
        assert gap == Fraction(4, 3) and gap > low > 0
        assert low == brute_force(pairs, direction)


def test_thin_and_flat_extrema_are_distinct():
    pairs = [(Fraction(100 + i), Fraction(100)) for i in (1, 1, 0, 0, 0, 1, 1)]
    assert assess(pairs) == 1
    gap, low = margins(pairs, 1)
    assert low < 0 < gap
    assert assess([(Fraction(100), Fraction(100))] * 7) == 0


def test_two_months_arrive_together_and_a_revision_cannot_replace_them():
    panels, files = {}, []
    for k in range(BEGIN, LAST + 1, 2):
        d = start(k + 2)
        panel = {j: Fraction(k) for j in range(k - 15, k + 2)}
        panels[d] = panel
        files.append(dict(issue=d, release=1))
    initial = published(panels, files)
    assert initial[BEGIN][0] == initial[BEGIN + 1][0] == date(1999, 9, 1)
    assert initial[BEGIN][1] == BEGIN and initial[BEGIN + 2][1] == BEGIN + 2


def test_release_history():
    permit_path_checks()
