"""As-of construction of the input to the Q15 calendar."""
from decimal import Decimal

from audit_release import unemployment_replay
from sahm_inputs import indicator


def test_prior_twelve_triples_exclude_current_and_keep_first():
    # Current is lower than every earlier window. Including it in the
    # comparison would replace a small negative reading with zero.
    history = {i: Decimal("4") for i in range(15)}
    history[14] = Decimal("3.9")
    assert indicator(history, 14) == Decimal("-0.03")
    history = {i: Decimal(4) if i < 3 else Decimal(5) for i in range(16)}
    assert indicator(history, 14) == Decimal("1.00")
    assert indicator(history, 15) == Decimal("0.67")


def test_gap_disables_every_window_using_the_month():
    history = {i: Decimal(4) for i in range(30) if i != 14}
    assert all(indicator(history, i) is None for i in range(14, 29))
    assert indicator(history, 29) == 0


def test_dated_unemployment_readback():
    unemployment_replay()
