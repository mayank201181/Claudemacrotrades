"""Guard the difference, publication month, BB4 spacing and scope of the vintage audit."""
from decimal import Decimal
from itertools import product

from audit_release import survey_replay
from survey_vintages import BEGIN, confirmed, direction, hours_tenths


def test_all_small_hours_sequences():
    for changes in product((-1, 0, 1), repeat=7):
        data = {k: Decimal(0) for k in range(12)}
        data.update({i+12: Decimal(v)/10 for i, v in enumerate(changes)})
        sums = [sum(changes[i:i+3]) for i in range(5)]
        c = sums.pop(2)
        expected = int(c < min(sums))-int(c > max(sums))
        assert hours_tenths(data, 18) == direction("2368", data, 18) == expected


def test_only_complete_paths_and_fixed_reference():
    values = {i: Decimal(0) for i in range(19)}
    assert direction("2368", values, 18) == 0
    values[19] = Decimal(1)
    assert direction("2368", values, 18) == 0
    del values[7]
    assert direction("2368", values, 18) is None
    annual = {k: Decimal(0) for k in range(BEGIN, BEGIN+23)}
    assert direction("1498", annual, BEGIN+22) == 0


def test_confirmations_require_an_extreme_and_spacing():
    x = [4, 3, 2, 1, 0, 1, 2, 3, 4]
    assert confirmed(x) == 1
    assert confirmed(x+[3]) == 0
    assert confirmed(x+[3, 2, 1, 0]) == -1
    assert confirmed(x+x[-2::-1]) == 0
    assert confirmed([1]*9) == 0


def test_assigned_dates_agree():
    survey_replay()
