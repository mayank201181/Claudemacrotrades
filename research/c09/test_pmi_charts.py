"""Roundoff, omitted vertices and sign invariance for the archived PMI plots."""

from itertools import product

from pmi_charts import bounded, check_month, locate


def test_a_flat_or_missing_history_is_not_a_strict_turn():
    assert bounded([1] * 7, 0) == "0"
    assert bounded([1] * 7) == "unclear"
    assert check_month({0: 1, 1: 2, 3: 4, 4: 5, 5: 6, 6: 7}, 6, 1) == "gap"
    assert check_month(dict.fromkeys(range(6)), 5, 1) == ""


def test_bounded_sign_matches_all_admissible_perturbations():
    for y in (
        [10, 10, 1, 2, 3, 10, 10],
        [0, 1, 2, 3, 4, 9, 10],
        [0, 2, 8, 9, 10, -1, 1],
        [3, 1, 0, 0, 0, 3, 1],
    ):
        side = bounded(y)
        if side == "unclear":
            continue
        for errors in product((-1, 0, 1), repeat=7):
            values = [v + e for v, e in zip(y, errors, strict=True)]
            means = [sum(values[i : i + 3]) for i in range(5)]
            centre = means.pop(2)
            expected = int(centre < min(means)) - int(centre > max(means))
            assert side == str(expected)
    assert bounded([10, 10, 1, 2, 3, 10, 10]) == "1"
    assert bounded([0, 2, 8, 9, 10, -1, 1]) == "-1"


def test_translation_scaling_and_omissions():
    points = [(5, 230), (7, 230.72), (11, 229.52), (13, 230)]
    scaled = [(10 * x + 3, 10 * y - 450) for x, y in points]
    expected = {555: 0, 556: 3, 558: -2, 559: 0}
    assert locate(points, 1, 555, 559) == locate(scaled, 0.1, 555, 559) == expected
