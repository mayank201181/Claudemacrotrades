"""Boundary and sign tests for grading and as-of evidence. No stored validation data required."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from evidence import ERAS, condition, eras_support, grade, transfer, transfer_dates
from snapshot import (category, daily_stamp, first_entries, historical_sample, leg,
                      monthly_stale)

DATE = pd.Timestamp("2026-12-16")
DAY = pd.Timedelta(days=1)


@pytest.mark.parametrize("sel,held,pp,era,n,k,expected", [
    (True, True, 1., False, 0, 0, "A"),
    (True, False, 10., False, 0, 0, "B"),
    (False, True, 10., True, 20, 20, "B"),
    (False, True, 9.999, True, 20, 20, "D"),
    (False, False, 9., True, 5, 3, "C"),
    (False, False, 22., True, 6, 3, "D"),
    (False, False, 22., True, 4, 4, "D"),
    (False, False, 22., False, 8, 8, "D"),
])
def test_grades(sel, held, pp, era, n, k, expected):
    assert grade(sel, held, pp, era, n, k) == expected


def test_transfer():
    fields = dict(n_episodes=10, multiyear=5, n_time_blocks=5, lift_pp=.01)
    assert transfer(SimpleNamespace(**fields))
    for k in fields:
        assert not transfer(SimpleNamespace(**{**fields, k: fields[k] - 1}))
    assert not transfer(SimpleNamespace(**{**fields, "lift_pp": np.nan}))


def test_geographic_attribution_uses_published_weights_and_both_sides_of_spacing():
    roster = pd.DataFrame([dict(id="test", cell=7, from_days=30, to_days=270, n_episodes=1)])

    def row(sample, country, delta, turn, block, hit, matched):
        return dict(id="test", sample=sample, economy=country, decision=(DATE+delta*DAY).date().isoformat(),
                    turn_1=(DATE+turn*DAY).date().isoformat(), turn_2="", time_block=block,
                    hit=hit, matched=matched, change=1. if hit else -1.)
    episodes = pd.DataFrame([
        row("discovery", "US", 0, -70, 5, True, .5),
        row("odd", "A", -270, -320, 4, False, .5),
        row("odd", "B", 0, -70, 5, True, .25),
        row("odd", "C", 0, -70, 5, False, .75),
        row("odd", "D", 30, -70, 5, True, .5),
        row("odd", "E", 271, 200, 6, False, .25),
        row("even", "F", 280, 200, 6, True, .25),
    ])
    t = transfer_dates(roster, episodes)
    assert t.held_n.to_list() == [1, 2, 1, 1] and t.block_n.to_list() == [1, 3, 3, 1]
    assert t.within_spacing.to_list() == [True, True, True, False]
    assert t.same_turns_us.ne("").tolist() == [False, True, True, False]
    assert t.same_us_date.to_list() == [False, True, False, False]
    assert t.pooled_contribution_pp.sum() == pytest.approx(-5.)
    assert t.equal_block_contribution_pp.sum() == pytest.approx(100*(-.5+.5/3-.25)/3)


def test_missing_or_fixed_era():
    f = pd.DataFrame(dict(n_episodes=2, multiyear=1, lift_pp=1.), index=ERAS)
    assert eras_support(f)
    assert not eras_support(f.iloc[:2])
    for k in f:
        alt = f.copy()
        alt.loc[ERAS[-1], k] = 0
        assert not eras_support(alt)


def test_release_ceiling():
    assert not monthly_stale(DATE - 62 * DAY, DATE - 125 * DAY, DATE)
    assert monthly_stale(DATE - 63 * DAY, DATE - 125 * DAY, DATE)
    assert monthly_stale(DATE - 62 * DAY, DATE - 126 * DAY, DATE)
    assert monthly_stale(pd.NaT, DATE, DATE)


def test_trading_clock():
    ix = pd.DatetimeIndex(["2026-11-25", "2026-11-27", "2026-11-30"])
    info, stale = daily_stamp("DXY", ix[1], ix[1], ix, "target")
    assert info["target_age_days"] == 3 and info["target_age_sessions"] == 1 and not stale
    assert daily_stamp("SPX", ix[0], ix[0], ix, "target")[1]
    assert daily_stamp("US2Y", ix[-1], ix[-1] + DAY, ix, "target")[1]


def test_opposite_inside_and_after_window():
    when = DATE - pd.to_timedelta([270, 230, 180, 150, 120, 100, 70, 30, 28], unit="D")
    tape = pd.DataFrame(dict(month=when - 35 * DAY, available=when, eligible=True,
                             direction=[1, 0, 0, 0, 1, 0, 0, -1, -1]))
    signal = SimpleNamespace(clock=tape, name="test", id=1)
    ok, fired, data, stale = leg(signal, 1, 1, pd.DatetimeIndex([DATE]), 1)
    assert ok[-1] and fired[-1] and not stale
    assert data["leg1_reports"] == 8 and data["leg1_qualifying_age_days"] == 120
    assert data["leg1_opposite_in_window"] == "2026-11-16"
    assert data["leg1_opposite_since"] == "2026-11-18"


def test_run_categories_and_censoring():
    dates = pd.DatetimeIndex([DATE - 271*DAY, DATE - 200*DAY, DATE - DAY, DATE])
    cases = np.array([True, False, True, True])
    keep = first_entries(dates, cases, 270)
    assert keep.tolist() == [True, False, False, False]
    assert category(cases[:-1], keep[:-1], False) == "cooldown"
    assert category(cases, keep, False) == "continuing"
    assert category(cases, keep, True) == "unknown"
    cases[2] = False
    keep = first_entries(dates, cases, 270)
    assert category(cases, keep, False) == "fresh"
    assert category(cases[:-1], keep[:-1], False) == "inactive"
    assert not first_entries(dates, cases, 360)[-1]


def test_no_recycled_fresh_odds():
    assert historical_sample("unknown", {}) == {"analogue": ""}
    assert historical_sample("inactive", {}) == {"analogue": ""}
    sample = pd.Series(dict(continuing_n=8, continuing_hits=2, continuing_share=.25,
                            continuing_matched=.5, continuing_lift_pp=-25, fresh_share=.9))
    info = historical_sample("continuing", sample)
    assert info["analogue_share"] == .25 and info["analogue_n"] == 8


def test_reversed_orientation():
    r = SimpleNamespace(series="claims", transform="level", rule="C08", side=-1, confirm=-1,
                        from_days=30, to_days=270, market="DXY", state="above_ma")
    assert "claims growth turned up" in condition(r)
    r.series, r.side = "sahm", 1
    assert "turned down" in condition(r)
