"""Compare the calendar accounting to explicit matched draws and exact identities."""

from collections import Counter
from itertools import combinations
from math import comb
from random import Random

from audit_release import timing_checks
from timing_counts import inputs, reproduction, tabulate


def exhaustive(panel, quota, gap):
    out = [
        dict(
            id="X",
            hits=h,
            total=0,
            pending=0,
            completed_close=0,
            spaced=0,
            no_original_hit=0,
            original_hit_uses=0,
        )
        for h in range(sum(quota) + 1)
    ]
    for sample in combinations(panel, sum(quota)):
        if Counter(r[2] for r in sample) != dict(enumerate(quota)):
            continue
        target = out[sum(r[3] for r in sample)]
        reused = sum(r[3] * r[4] for r in sample)
        target["total"] += 1
        target["no_original_hit"] += int(reused == 0)
        target["original_hit_uses"] += reused
        pairs = list(zip(sample, sample[1:]))
        if any(a[1] > b[0] for a, b in pairs):
            target["pending"] += 1
        elif any(a[0] + gap >= b[0] for a, b in pairs):
            target["completed_close"] += 1
        else:
            target["spaced"] += 1
    return out


def test_small_multistratum_sets_with_emitted_signs():
    rng = Random(143)
    for _ in range(75):
        m = rng.randrange(1, 5)
        n = rng.randrange(max(m, 5), 14)
        tags = list(range(m)) + [rng.randrange(m) for _ in range(n - m)]
        rng.shuffle(tags)
        case = [int(rng.randrange(3) == 0) for _ in tags]
        for i in range(m):
            case[tags.index(i)] = 1
        quota = [sum(c for t, c in zip(tags, case) if t == g) for g in range(m)]
        starts = sorted(rng.sample(range(0, 180, 3), n))
        panel = [(d, d + rng.randrange(8, 11), t, rng.randrange(2), c) for d, t, c in zip(starts, tags, case)]
        gap = rng.randrange(10, 40)
        assert tabulate("X", panel, quota, gap) == exhaustive(panel, quota, gap)


def test_end_at_next_decision_is_complete_but_exact_gap_is_too_soon():
    first = (1, 4, 0, 1, 1)
    for d, key in [(3, "pending"), (4, "completed_close"), (11, "completed_close"), (12, "spaced")]:
        rows = tabulate("X", [first, (d, d + 3, 0, 0, 1)], [2], 10)
        assert rows[1][key] == 1 and rows[1]["total"] == 1 and rows[1]["original_hit_uses"] == 1


def test_reused_hits_with_counts_above_float_precision():
    panel = [(12 * i, 12 * i + 3, 0, int(i < 50), int(i % 2 == 0)) for i in range(100)]
    rows = tabulate("X", panel, [50], 10)
    assert sum(r["total"] for r in rows) == comb(100, 50) > 2**90
    assert all(r["spaced"] == r["total"] == comb(50, h) ** 2 for h, r in enumerate(rows))
    assert rows[25]["original_hit_uses"] * 2 == rows[25]["total"] * 25
    assert rows[25]["no_original_hit"] == comb(50, 25)


def test_saved_histograms_and_original_hit_uses():
    timing_checks()
    unavoidable = set()
    for name, q, _, panel, quota, _ in inputs():
        histogram = reproduction(panel, quota)
        if all(j > 0 for (h, j) in histogram if h >= int(q["hits"])):
            unavoidable.add(name)
    assert unavoidable == {"Q01", "Q02", "Q05", "Q07", "Q09", "Q11", "Q14"}


def test_unique_september_required_for_the_perfect_q11_tail():
    from datetime import date

    item = next(item for item in inputs() if item[0] == "Q11")
    _, question, _, panel, quota, _ = item
    assert question["hits"] == question["n_episodes"] == "13"
    group = next(r[2] for r in panel if date.fromordinal(r[0]) == date(2023, 9, 29))
    assert quota[group] == 1
    assert [(date.fromordinal(d).year, h, c) for d, _, g, h, c in panel if g == group] == [
        (2019, 0, 0),
        (2021, 0, 0),
        (2023, 1, 1),
        (2024, 0, 0),
    ]
