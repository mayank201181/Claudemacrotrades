"""Guard against mixed vintages, incomplete years, and changed assignment dates."""
from decimal import Decimal

from audit_release import ip_replay
from ip_vintages import chained, classify, interval


def test_chain_requires_twelve_complete_months():
    values = {k: Decimal("1") for k in range(14)}
    values[0] = Decimal("1.01")
    values[12] = Decimal(".99")
    assert chained(values) == {11: Decimal(1), 12: Decimal(-1), 13: Decimal(-1)}
    del values[10]
    assert not chained(values)


def test_ratio_precision_and_neutral_ties():
    p, q = interval(Decimal("10"), Decimal("10"), Decimal(".05"), Decimal(".05"))
    assert p < 1 < q and abs(p*q-1) < Decimal("1e-25")
    x = {k: Decimal(0) for k in range(41)}
    assert classify("Q10", 40, x) == classify("Q12", 40, x) == 0
    x[40] = Decimal(1)
    assert classify("Q10", 40, x) == 1
    assert classify("Q12", 40, x) == 0
    x[36] = x[38] = Decimal(-1)
    assert classify("Q12", 40, x) == 1


def test_agreement_on_assigned_dates():
    ip_replay()
