"""Tiny exhaustive and large closed-form controls for the spacing count."""
from collections import Counter
from fractions import Fraction
from itertools import combinations
from math import comb
from random import Random

from spacing import exact, proximity, report


def test_one_stratum_and_closed_endpoints():
    for n, take, gap in [(65, 3, 0), (50, 12, 3), (200, 44, 1), (12, 3, 4), (11, 3, 5)]:
        opportunities = [(i, 0) for i in range(n)]
        assert exact(opportunities, [take], gap) == comb(n-(take-1)*gap, take)
    assert exact([(0, 0), (270, 1)], [1, 1], 270) == 0
    assert exact([(0, 0), (271, 1)], [1, 1], 270) == 1


def test_multiple_strata_and_spacing_enumerated():
    random = Random(20261217)
    for _ in range(100):
        n = random.randrange(4, 14)
        number = random.randrange(1, 5)
        tags = list(range(number))+[random.randrange(number) for _ in range(n-number)]
        random.shuffle(tags)
        opportunities = list(zip(sorted(random.sample(range(50), n)), tags))
        quotas = [random.randint(1, tags.count(k)) for k in range(number)]
        candidates = [tuple(d for d, _ in trial) for trial in combinations(opportunities, sum(quotas))
                      if Counter(g for _, g in trial) == dict(enumerate(quotas))]
        gap = random.randrange(13)
        near = [sum(y-x <= gap for x, y in combinations(a, 2)) for a in candidates]
        assert exact(opportunities, quotas, gap) == near.count(0)
        assert proximity(opportunities, quotas, gap) == Fraction(sum(near), len(candidates))
        if 0 in near:
            cases = set(candidates[near.index(0)])
            row = report("test", gap, opportunities, quotas, cases)
            overlap = [len(set(r) & cases) for r in candidates]
            assert row["total_sets"] == len(candidates)
            assert row["min_case_overlap"] == min(overlap)
            assert row["sets_without_cases"] == overlap.count(0)
            assert row["expected_case_overlap"] == sum(overlap)/len(overlap)
