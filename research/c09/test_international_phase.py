"""Calendar and vintage boundaries for non-US discovery labels."""
from datetime import date, timedelta
from decimal import Decimal

from audit_release import overseas_phase_replay
from international_phase import growth, half_year, lookup


def test_six_calendar_months_retains_day_if_possible():
    assert half_year(date(2019, 8, 31)) == date(2020, 2, 29)
    assert half_year(date(2020, 8, 31)) == date(2021, 2, 28)
    assert half_year(date(2021, 3, 30)) == date(2021, 9, 30)


def test_latest_edition_and_fallback_are_separate():
    d = date(2018, 7, 3)
    t = {"CLI_NOR": ([d], {d: (1, -1)}), "IP_NOR": ([d], {d: (-1, 0)})}
    assert lookup("NOR", d, t, {}) == ("CLI+", d, "reverse")
    t["CLI_NOR"][1][d] = (0, 1)
    assert lookup("NOR", d+timedelta(days=75), t, {}) == ("IP-", d, "tie")
    expired = d + timedelta(days=76)
    assert lookup("NOR", expired, t, {"NOR": {expired: "CB_pause"}}) == ("CB_pause", None, "policy")


def test_missing_source_reading_does_not_prove_a_fallback():
    d = date(2019, 5, 30)
    t = {"PMI_TWN": ([d], {d: (None, None)}), "EQ_TWN": ([d], {d: (-1, None)})}
    assert lookup("TWN", d, t, {}) == ("PMI?", d, "unverified")
    assert lookup("TWN", d, {"EQ_TWN": t["EQ_TWN"]}, {}) == ("EQ-", d, "market")
    assert lookup("TWN", d+timedelta(days=11), {"EQ_TWN": t["EQ_TWN"]}, {}) == ("", None, "blank")


def test_same_edition_annual_denominator():
    synthetic = {5: Decimal(4), 17: Decimal(3)}
    assert growth(synthetic, "CLI_SYN", 17) == 3
    assert growth(synthetic, "IP_SYN", 17) == -25
    assert growth(synthetic, "IP_SYN", 5) is None


def test_public_discovery_coverage():
    overseas_phase_replay()
