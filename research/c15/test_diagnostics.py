"""Boundary, concentration and calendar tests for the descriptive checks."""
import numpy as np
import pandas as pd
import pytest

from . import analysis, diagnostics, prepare


def _positive(wins=476, dates=20, second=0.01, side=1, thin_other=False):
    rows = []
    for h in (2, 5, 10):
        n = (22 if h < 10 else 20)
        w = 19 if thin_other else 20
        r = dict(series=5, cut=2, arm=2, other=3, test="i1", h=h, n=n, dates=dates if h == 10 else 20,
                 up=n, down=0, mean=.8, median=.8, date_median=.8, read="continuation", date_read="continuation",
                 first_n=n//2, first_median=.5, second_n=n//2, second_median=second if h == 5 else .6,
                 hit_pct=90., mfe=1., mae=-.1, without_n=w, without_dates=15, without_median=0.,
                 without_read="thin" if thin_other else "nothing", all_n=n+w, unknown_n=0, all_median=.4,
                 all_read="nothing", base_n=2000, base_median=.05, base_q25=-.55, base_q75=.65, base_absent=0)
        rows.append(r)
    null = pd.DataFrame([dict(series=5, cut=2, arm=2, draws=500, beats=wins, beats5=494,
                              null_consistent=2, null_as_strong=0)])
    cells = pd.DataFrame(dict(cohort=["extreme"], direction=[side]), index=[5])
    return analysis.classify(pd.DataFrame(rows), null, cells, prepare.cuts()).iloc[0]


def test_worth_requires_strictly_more_than_95_and_20_dates_and_both_halves_at_every_horizon():
    assert _positive(475).assessment == "chance level"
    assert _positive(476).assessment == "worth a look"
    assert _positive(500, dates=19).assessment == "chance level"
    assert _positive(499, second=0).assessment == "chance level"
    assert _positive(499, second=-1).assessment == "chance level"
    assert _positive(476).new_direction
    assert _positive(476, thin_other=True).assessment == "worth a look"
    assert not _positive(476, thin_other=True).comparable
    assert not _positive(476, thin_other=True).new_direction
    with pytest.raises(ValueError, match="null"):
        _positive(side=0)


def test_concentration_breaks_ties_without_seeing_returns():
    frame = pd.DataFrame(dict(market=["Z", "A", "Z", "A"], year=[2020, 2021, 2020, 2021],
                              y5=[-5, 3, -3, 1], entry_date=["a", "b", "a", "c"]))
    r = diagnostics.concentration(frame)
    assert (r["top_market"], r["top_year"], r["market_dates"]) == ("A", 2020, 3)
    assert r["ex_market_med5"] == -4 and r["ex_year_med5"] == 2
    assert r["equal_market_date_med5"] == 1


def test_episodes_deduplicate_legs_and_distinguish_later_events():
    schedule = pd.DataFrame(index=[12, 13, 14])
    for k in ("data", "meeting"):
        for s in ("", "_a", "_b"):
            for field in ("date", "name"):
                schedule[k+"_"+field+s] = np.nan
    schedule["data_date_a"] = ["2020-01-13", "2020-01-13", "2020-01-14"]
    schedule["data_name_a"] = "release"
    schedule["data_date_b"] = ["2020-01-13", np.nan, np.nan]
    schedule["data_name_b"] = "release"
    selected = pd.DataFrame(dict(source_event=[12, 13, 14], entry_date="2020-01-06", y5=[.2, .4, .1]))
    r = diagnostics.calendar_info(selected, schedule)
    assert r["data_episodes"] == 2 and r["meeting_episodes"] == 0
    assert (r["data_by5_n"], r["data_after5_n"]) == (2, 1)
    assert r["data_by5_med5"] == pytest.approx(.3) and r["data_after5_med5"] == .1


def test_shuffle_strict_ties_and_signs():
    q = np.full((3, 3), 0.)
    q[[0, 2], :] = np.array([[-.5], [.5]])
    med = np.array([[.7, .8, .9], [-1, .5, -1], [-.8, -.8, -.8], [.61, .65, .62]])
    r = diagnostics.shuffled(med[None, :, :], med[0], q)
    assert r == dict(gap=.7, beats=2, beats5=2, null_consistent=3, null_as_strong=2)


def test_no_future_regime_and_no_implicit_last_column_for_missing_country():
    env = pd.DataFrame({"US": ["high", "low"], "GB": ["low", "high"]}, index=["a", "b"])
    obs = ["a", "b", "a", "c"]
    np.testing.assert_array_equal(diagnostics.in_state(env, "local_cpi", "high", obs, ["US", "GB", "", "GB"]),
                                  [True, True, False, False])
    np.testing.assert_array_equal(diagnostics.in_state(env, "us_cpi", "high", obs, None),
                                  [True, False, True, False])
