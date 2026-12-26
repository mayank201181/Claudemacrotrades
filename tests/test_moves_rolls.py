"""Front-month switches from the exchanges' expiry rules. Dates are published last trading days."""
from datetime import date

import numpy as np
import pytest

from seasonality import moves_extremes, moves_rolls as rolls


@pytest.mark.parametrize("root,year,month,day", [
    ("CL", 2020, 5, "2020-04-21"), ("CL", 2023, 7, "2023-06-20"), ("CL", 2025, 2, "2025-01-21"),
    ("CL", 2027, 1, "2026-12-21"),      # the 25th is Christmas Day. History saw the new contract on the 22nd
    ("NG", 2024, 2, "2024-01-29"), ("HO", 2024, 3, "2024-02-29"), ("RB", 2025, 1, "2024-12-31"),
    ("BZ", 2024, 3, "2024-01-31"), ("ZC", 2024, 12, "2024-12-13"), ("ZS", 2025, 1, "2025-01-14"),
    ("SB", 2024, 10, "2024-09-30"), ("GC", 2024, 12, "2024-12-27"), ("KC", 2024, 12, "2024-12-18"),
    ("CT", 2024, 12, "2024-12-06")])
def test_last_trading_days(root, year, month, day):
    assert str(rolls.last_trade(root, year, month)) == day


def test_the_switch_is_the_next_session_the_market_has():
    days = np.arange("2020-01-01", "2020-07-01", dtype="datetime64[D]")
    days = days[np.is_busday(days) & (days != np.datetime64("2020-04-22"))]
    got = rolls.switches("CL", days)
    assert "2020-04-23" in got and "2020-04-22" not in got
    assert len(got) == 6 and got <= set(days.astype(str))


def test_every_year_and_delivery_once_and_no_rule_for_an_unchecked_market():
    days = np.arange("2001-01-01", "2026-12-25", dtype="datetime64[D]")
    days = days[np.is_busday(days)]
    for root, (months, _, _) in rolls.RULES.items():
        got = rolls.switches(root, days)
        assert abs(len(got) - 26 * len(months)) <= 1, root
    assert rolls.switches("CC", days) == set() and rolls.switches("CL", days[:1]) == set()
    assert set(moves_extremes.FRONTS) - set(rolls.RULES) == {"CC"}
    assert date(2016, 1, 29) == rolls.last_trade("BZ", 2016, 3)


@pytest.mark.parametrize("seen", ["2026-12-21", "2026-12-22", "2026-12-23"])
def test_observed_roll_displaces_a_nearby_estimate_without_removing_the_adjacent_month(seen):
    days = np.arange("2026-11-01", "2026-12-25", dtype="datetime64[D]")
    days = days[np.is_busday(days)]
    expected = rolls.switches("CL", days)
    assert len(expected) == 2 and "2026-12-22" in expected
    estimated = rolls.switches("CL", days, confirmed={seen})
    assert estimated == expected - {"2026-12-22"}
    # The verified date can itself be absent from the visible tape.
    assert rolls.switches("CL", days[days != np.datetime64(seen)], confirmed={seen}) == estimated
