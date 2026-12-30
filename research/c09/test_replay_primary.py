"""Tiny finite sets for which every assignment can be listed."""

from collections import Counter
from itertools import combinations
from math import comb
from random import Random

import numpy as np
import pytest

from audit_release import primary_counts
from replay_primary import generator, histogram, subsets


def test_full_distribution_and_repeated_releases_against_enumeration():
    rng = Random(1729)
    for _ in range(50):
        n, m = rng.randrange(4, 14), rng.randrange(1, 5)
        days = sorted(rng.sample(range(1600), n))
        tags = list(range(m)) + [rng.randrange(m) for _ in range(n - m)]
        rng.shuffle(tags)
        quota = [rng.randint(1, tags.count(g)) for g in range(m)]
        target = dict(enumerate(quota))
        issues = sorted(rng.sample(range(-220, 1550), rng.randrange(1, 12)))
        labels = [max((v for v in issues if 30 <= t - v <= 270), default=None) for t in days]
        unique = [0] * (sum(quota) + 1)
        spaced = unique.copy()
        for selected in combinations(range(n), sum(quota)):
            if Counter(tags[i] for i in selected) != target:
                continue
            hits = [labels[i] for i in selected if labels[i] is not None]
            if len(hits) == len(set(hits)):
                unique[len(hits)] += 1
            if all(days[b] - days[a] > 270 for a, b in zip(selected, selected[1:])):
                spaced[len(hits)] += 1
        dates = list(zip(days, tags, strict=True))
        assert histogram(dates, labels, quota, False) == unique
        assert histogram(dates, labels, quota, True) == spaced


def test_big_integers_and_inclusive_270_day_gap():
    dates = [(i * 271, 0) for i in range(120)]
    labels = [day if i % 2 else None for i, (day, _) in enumerate(dates)]
    counts = histogram(dates, labels, [60], True)
    assert counts == [comb(60, i) ** 2 for i in range(61)]
    assert sum(counts) == comb(120, 60) > 2**100
    assert histogram([(0, 0), (270, 0)], [None, None], [2], True) == [0, 0, 0]
    assert histogram([(0, 0), (271, 0)], [None, None], [2], True) == [1, 0, 0]


def test_repeated_label_must_be_consecutive_and_within_lookback():
    with pytest.raises(AssertionError):
        histogram([(1, 0), (2, 0), (3, 0)], [0, None, 0], [1], False)
    with pytest.raises(AssertionError):
        histogram([(1, 0), (272, 0)], [0, 0], [1], False)


def test_partial_draws_are_distinct_and_full_draw_is_deterministic():
    rng = generator("dates", "A", "L1", "all", "USA")
    assert np.array_equal(subsets(rng, 3, 3), np.tile(np.arange(3), (1000, 1)))
    random = subsets(rng, 8, 5)
    assert random.min() == 0 and random.max() == 7
    assert np.all(np.diff(np.sort(random, axis=1), axis=1) > 0)


def test_saved_primary_histograms():
    primary_counts()
