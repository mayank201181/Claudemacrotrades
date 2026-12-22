"""A thin or contradicted premium-implied FX mark is never ranked (USDJPY 1Y 4.94%, 22 Dec 2026)."""
from vol.dtcc import SOURCE
from vol.quality import problem


def asset(marks, provider=SOURCE):
    return {"tenors": {str(t): {"current": {"iv": iv, "iv_n": n, "iv_date": "2026-12-21"}, "iv_info": {"provider": provider}}
                       for t, (iv, n) in marks.items()}}


def test_the_22_dec_print_is_refused():
    assert problem(asset({126: (10.1, 9), 252: (4.94, 4)}), 252) == "thin: 4 prints"


def test_enough_prints_still_refused_when_the_curve_contradicts_it():
    assert problem(asset({126: (10.1, 9), 252: (4.94, 12)}), 252) == "off its own curve"
    assert "conflicts" in problem(asset({126: (9.0, 9), 252: (5.8, 12)}), 252)


def test_a_consistent_curve_passes():
    a = asset({21: (6.2, 21), 63: (7.1, 8), 126: (7.4, 6), 252: (8.1, 23)})
    assert [problem(a, t) for t in (21, 63, 126, 252)] == [None] * 4


def test_event_week_front_end_passes():
    assert problem(asset({5: (14.0, 20), 10: (11.0, 20)}), 5) is None


def test_listed_index_vol_is_left_alone():
    assert problem(asset({126: (10.1, 1), 252: (4.94, 1)}, "Cboe VIX"), 252) is None
    assert problem(asset({252: (None, None)}), 252) is None


def test_a_mark_inverted_at_spot_is_not_ranked():
    a = asset({10: (5.3, 6), 21: (5.12, 9), 42: (6.25, 8)})
    a["tenors"]["21"]["iv_info"].update(n=9, n_forward=0)
    assert problem(a, 21) == "priced off spot, no forward"
    a["tenors"]["21"]["iv_info"].update(n=9, n_forward=8)
    assert problem(a, 21) is None
