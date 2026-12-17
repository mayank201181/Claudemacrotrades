"""Small independent oracles for the C14 event split and control tape."""
from itertools import product
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from research.c13.outcomes import Tape, day_num
from research.c14 import baseline, conditions, matrix, peers, stats


def test_all_noncontradictory_patterns():
    cases = np.array([r for r in product((0, 1), repeat=7) if not (r[3] and r[4])])
    labels = conditions.TESTS
    assert len(set(labels)) == len(labels) == 29
    primary = conditions.tests(cases)
    exact = conditions.tests(cases, exact=True)
    for r, a, b in zip(cases, primary, exact):
        hits = {str(i+1) for i in np.flatnonzero(r)}
        for key, member, isolated in zip(labels, a, b):
            if key == "3+":
                assert member == isolated == int(len(hits) >= 3)
            else:
                terms = set(key.split("+"))
                assert member == int(terms <= hits)
                assert isolated == (1 if terms == hits else -1 if terms < hits else 0)
    with pytest.raises(ValueError):
        conditions.tests(np.ones((1, 7)))


def test_missing_schedule_and_triple_bounds():
    matrix_in = np.array([[1, -1, 1, 1, 0, -1, -1],
                          [1, -1, 0, 0, 0, 0, -1],
                          [1, 0, 0, -1, -1, 0, 0]])
    result = conditions.tests(matrix_in)
    assert result[:, -1].tolist() == [1, -1, 0]
    assert result[:, conditions.TESTS.index("1+2")].tolist() == [-1, -1, 0]
    assert result[:, conditions.TESTS.index("2+3")].tolist() == [-1, -1, 0]
    assert conditions.tests(matrix_in, exact=True).max() == -1
    assert conditions.tests(np.array([[0, 0, 1, -1, -1, -1, -1]]))[0, -1] == 0


def test_joint_alignment_and_change_gating():
    features = pd.DataFrame(dict(role=["joint", "own", "own", "own"],
                                 meeting=[None, 1, 0, 0], data=[None, None, 0, None],
                                 runup=[1, 1, 1, 1], turn=0, peer=0, changed=1, seasonal=None))
    for k, a, b in (("meeting", 1, 0), ("data", 0, 0), ("runup", 0, 1)):
        features[k + "_a"] = [a, None, None, None]
        features[k + "_b"] = [b, None, None, None]
    tagged = conditions.flags(features)
    assert tagged.c6.tolist() == [1, 1, 0, -1]
    assert tagged.c7.tolist() == [0, 1, 0, -1]
    assert tagged.c3.tolist() == [-1]*4


def test_missing_is_neither_control_nor_flat_and_tied_dates_stay_together():
    dates = np.array([1, 2, 2, 3, 4, 5])
    returns = np.array([-1, 0, -3, 2, 5, 1000])
    values = np.array([returns, np.maximum(0, -returns), np.minimum(0, -returns)]).T
    members = np.zeros((6, 7), dtype=int)
    members[:, 0] = [1, 1, 1, 1, 0, -1]
    base = stats.summarize(dates, values)
    rows = list(matrix.compare(dates, values, conditions.tests(members), -1, base))
    label, reads, arms, packed = rows[0]
    assert label == "1" and reads[0] == 1 and reads[1] == "thin"
    a, b, c, all_rows = [dict(zip(stats.COLUMNS, s)) for s in arms]
    assert (a["n"], a["up"], a["down"]) == (4, 1, 2)
    assert a["first_n"] == 1 and a["second_n"] == 3
    assert float(a["median"]) == -.5 and float(a["mfe"]) == .5
    assert packed[:7] == [4, -.5, 1, 2, "thin", 1, 5.]
    assert b["n"] == 1 and c == all_rows and c["n"] == 6


@pytest.mark.parametrize("side", [1, -1, 0])
def test_control_path_equals_c13_at_each_start(side):
    rng = np.random.default_rng(923)
    days = np.arange(260) + day_num("2024-10-22")
    days[170:] += 16
    tape = Tape(days, 100 + np.cumsum(rng.normal(size=len(days))), "%")
    for h, block in baseline.paths(tape, 2025).items():
        expected = tape.baseline(2025, h)
        np.testing.assert_allclose(expected[:, 1], block[:, 1])
        got = baseline.control([block], side)
        paths = []
        for day in block[:, 0]:
            sd, path = tape.path(days.searchsorted(day))
            paths.append((side or 1) * path[:h+1] / (sd * np.sqrt(h)))
        assert got["mfe"] == pytest.approx(np.median(np.max(paths, axis=1)))
        assert got["mae"] == pytest.approx(np.median(np.min(paths, axis=1)))
        assert got["n"] == got["first_n"] + got["second_n"] == len(expected)


def test_leader_future_prices_and_future_alerts_cannot_change_history():
    dates = pd.bdate_range("2026-01-01", periods=95)
    x = 100 + np.arange(len(dates), dtype=float) + np.sin(np.arange(len(dates)))
    y = x.copy()
    y[80] -= 5
    day = str(dates[80].date())
    frame = pd.DataFrame(dict(role="own", direction=1, band="60-75", bar_utc=None, tab="trend",
                              map=[1, 2], turn=[0, 1], entry_date=[day, day]), index=[101, 102])
    maps = pd.DataFrame({"outcome": ["AAA", "BBB"]}, index=[1, 2])
    joint = pd.DataFrame(columns=["map_a", "map_b", "side_a", "side_b"])
    ctx = SimpleNamespace(prices={"AAA": pd.Series(x, dates), "BBB": pd.Series(y, dates)},
                          sources={"AAA": "", "BBB": ""}, units={"AAA": "%", "BBB": "%"})
    def result():
        return peers.scan(frame, maps, joint, ctx).loc[101]
    assert result().lead == "BBB" and result().peer == 1
    # An earlier opposing cross in the focus disqualifies the would-be
    # leader even though the focus did not cross again on the signal day.
    ctx.prices["AAA"].iloc[79:81] -= 5
    assert result().peer == 0
    ctx.prices["AAA"].iloc[79:81] += 5
    ctx.prices["BBB"].iloc[81:] = 2500
    assert result().lead == "BBB"
    frame.loc[101, "bar_utc"] = day + "T02:00:00+00:00"
    assert result().peer == 0
    frame.loc[101, "bar_utc"] = None
    frame.loc[102, "entry_date"] = str(dates[81].date())
    assert result().peer == 0


def test_pre_roll_dates_are_locked_before_market_holidays():
    from research.c14.sample import cutoffs
    frame = pd.DataFrame({"map": [1, 2, 3], "obs_date": ["2025-01-01", "2025-04-15", "2025-04-21"],
                          "entry_date": ["2025-04-21"] * 3, "release_date": [None, "2025-04-18", None]})
    maps = pd.DataFrame(dict(tab=["countries", "cftc", "moves"],
                             note=["Local FX vs USD, month end + 75d (assumed)", "", ""]), index=[1, 2, 3])
    assert cutoffs(frame, maps).tolist() == ["2025-04-16", "2025-04-18", "2025-04-21"]
    frame.loc[1, "release_date"] = "2025-04-22"
    with pytest.raises(ValueError, match="available"):
        cutoffs(frame, maps)



def test_delayed_curve_public_on_settlement_holiday():
    from research.c14.sample import cutoffs
    frame = pd.DataFrame({"map": [1], "obs_date": ["2026-09-04"], "entry_date": ["2026-09-08"]})
    maps = pd.DataFrame({"tab": ["trend"], "note": [""], "outcome": ["trend:US_JP_10Y"]}, index=[1])
    assert cutoffs(frame, maps).tolist() == ["2026-09-07"]
