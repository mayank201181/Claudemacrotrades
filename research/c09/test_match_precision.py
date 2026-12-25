"""Small finite populations with and without an exact p = 1/20 atom."""
from fractions import Fraction
from itertools import combinations, product

import numpy as np
import pytest

from match_precision import EPISODE, float_tie, law, tail
from replay_full import FORMAT
from sample_reuse import dated, paired
from selection_support import hit_limits, required


def labels(*groups):
    rows = [(200+i, int(i < good), k, good, size)
            for size, good, k in groups for i in range(k)]
    return (np.asarray(rows, dtype=EPISODE).view("<u8") >> 24).tolist()


def test_ties_at_the_nominal_cut_and_rare_outcomes():
    assert tail(labels((20, 1, 1)), 1) == (.05, 0., .05, 0)
    assert tail(labels((4, 1, 1), (5, 1, 1)), 2) == (.05, 0., .05, 0)
    assert tail(labels((21, 1, 1)), 1) == (1/21, 1/21, 1/21, -1)
    assert tail(labels((21, 1, 1)), 0) == (1., 1/21, 1/21, 1)
    assert tail([], 0) == (1., 0., 1., 1)


def test_binary64_reconstruction_does_not_decide_the_integer_boundary():
    cases = [
        (labels((10, 3, 1), (8, 2, 1), (3, 2, 1)), 3, -1),
        (labels((10, 4, 2), (16, 6, 1)), 3, 0),
        (labels((5, 1, 1), (5, 2, 1), (4, 2, 1), (5, 1, 1), (6, 3, 1),
                (1, 1, 1), (2, 2, 1)), 6, 2),
        (labels((9, 3, 1), (16, 7, 1), (10, 5, 1), (10, 4, 2), (14, 7, 1)), 5, -2),
    ]
    for codes, hits, steps in cases:
        assert tail(codes, hits)[3] == 0
        assert float_tie(codes, hits) == steps
    with pytest.raises(AssertionError):
        float_tie(labels((10, 4, 2), (10, 4, 2)), 3)


@pytest.mark.parametrize("groups", [
    [(4, 0, 3), (4, 4, 2)], [(5, 2, 3), (5, 2, 3)], [(5, 2, 5), (4, 1, 2)],
    [(4, 2, 2), (5, 3, 1), (4, 2, 2)], [(5, 2, 3), (4, 2, 1), (7, 2, 3)],
])
def test_exact_law_against_every_distinct_matched_set(groups):
    sets = [[sum(i < good for i in sample) for sample in combinations(range(n), k)]
            for n, good, k in groups]
    observed = list(map(sum, product(*sets)))
    tape = (np.asarray(labels(*groups), dtype="<u8") << 24).view(EPISODE)
    lo, hi = hit_limits(tape, np.array([0, len(tape), 0]))
    assert lo.tolist() == [0, min(observed), 0] and hi.tolist() == [0, max(observed), 0]
    weights, denom = law(labels(*groups))
    assert len(weights) == 1 + sum(k for n, good, k in groups)
    probabilities = {h: Fraction(observed.count(h), len(observed)) for h in set(observed)}
    tails = {h: sum(p for i, p in probabilities.items() if i >= h) for h in probabilities}
    nominal = sum(p for i, p in probabilities.items() if tails[i] < Fraction(1, 20))
    for hit, weight in enumerate(weights):
        assert Fraction(weight, denom) == probabilities.get(hit, 0)
        if weight:
            p, mass, minimum, _ = tail(labels(*groups), hit)
            assert p == float(tails[hit])
            assert mass == float(nominal)
            assert minimum == float(min(tails.values()))


def test_strict_maximum_threshold():
    # If the score ties the 50th largest maximum, the plus-one p is 51/1001.
    scores = np.repeat([.1, .2, .3], [950, 1, 49])
    n = np.repeat(10, 3)
    matched = np.array([2., 2.-1.e-12, 2.-3.e-11])
    assert required(n, matched, scores).tolist() == [7, 7, 6]
    assert required(n, matched, np.repeat([.1, .2, .3], [951, 1, 48])).tolist() == [5, 5, 4]


def test_full_dates_and_matching_margins_determine_duplicates():
    x = np.zeros(7, dtype=FORMAT)
    x["n"] = [1, 2, 2, 2, 2, 2, 0]
    a, b = (101, 1, 1, 1, 4), (500, 0, 1, 2, 4)
    tape = np.array([a, a, b, a, b, a, b, a, (500, 0, 1, 2, 5), a, (501, 0, 1, 2, 4)], dtype=EPISODE)
    dates, groups = dated(x, tape, np.array([1, 1, 1, 2, 1, 1, 1]))
    assert len(set(dates[:6])) == 3 and dates[1] == dates[4]
    assert len(set(groups[:6])) == 5 and groups[1] == groups[2]
    assert dates[-1] == groups[-1] == -1


def test_two_directions_can_both_beat_a_base_containing_flats():
    x = np.zeros(6, dtype=FORMAT)
    x["forward"], x["n"] = 1, 2
    x["hits"] = [1, 1, 1, 0, 2, 0]
    x["expected"] = [.8, .9, 1., .8, 1., 1.]
    _, flags, complement, _ = paired(x, np.array([1, 1, 2, 2, 3, 3]))
    assert flags.tolist() == [2, 0, 1]
    assert complement.tolist() == [False, False, True]
