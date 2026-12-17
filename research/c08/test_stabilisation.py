"""Synthetic-only checks for the C08 FX follow-up comparisons."""
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stabilisation as s
from snapshots import END


def sample(n=2450):
    dates = pd.bdate_range(end=END, periods=n)
    first = np.flatnonzero((dates.month == 1) & ~dates.year.duplicated())
    return dates, first


def seed():
    return s.panel.rng("stabilisation", "synthetic")


def test_forward_clock_and_gaps():
    dates = pd.bdate_range(end=END, periods=40)
    x = pd.Series(np.exp(np.arange(40)/100), index=dates)
    y = s.forwards(x, 5)
    assert np.allclose(y[:-5], 5) and np.isnan(y[-5:]).all()
    changed = x.copy()
    changed.iloc[[0, 7]] *= 3
    assert s.forwards(changed, 5)[1] == y[1]
    # One missing weekday is allowed. The next five observed closes now
    # cover six weekday transitions. Two holes fail the 80% coverage test.
    assert s.forwards(x.drop(dates[1]), 5)[0] == pytest.approx(6)
    assert np.isnan(s.forwards(x.drop(dates[[1, 3]]), 5)[0])
    # One long gap disqualifies a window even when overall density suffices.
    z = x.drop(dates[8:13])
    assert np.isnan(s.forwards(z, 20)[0])
    assert np.isfinite(s.forwards(z, 20)[8])
    with pytest.raises(ValueError):
        s.forwards(x.iloc[::-1], 5)
    with pytest.raises(ValueError):
        s.forwards(x.mask(x == x.iloc[1], -1), 5)


def test_separate_index_grid():
    equities = {a[1] for a in s.panel.LOCAL.values() if a[1]} | {"NDX", "HSCEI"}
    grid = list(s.grid(equities, {"NDX", "SX5E"}))
    keys = [(pair, index) for pair, index, *_ in grid]
    assert len(keys) == len(set(keys))
    assert {i for p, i in keys if p == "DXY"} == equities
    assert all((p, "SPX") in keys and (p, "NDX") in keys and (p, "SX5E") in keys for p in s.FX)
    assert all((p, "HSCEI") not in keys for p in s.FX if p != "DXY")
    assert ("EURJPY", "SX5E", "local", [s.PRIMARY, s.ALL, s.INCREMENT]) in grid
    assert all(c == [s.PRIMARY] for _, _, scope, c in grid if scope == "other")


def test_frozen_rank_and_length_boundaries():
    d = pd.bdate_range(end=END, periods=6)
    a = pd.DataFrame(dict(date=d, known=d, economy="USA", instrument="SPX",
                          episode=list("abcdef"), peak_to_trough_sessions=[20, 21, 42, 43, 29, 30],
                          rank=[.9, .81, .91, .9, .80, np.nan]))
    b = a.iloc[[1, 2]].assign(family="crowded", event="stabilisation")
    assert s.frozen_joint(a, b).equals(b)
    with pytest.raises(AssertionError):
        s.frozen_joint(a, b.iloc[:1])
    with pytest.raises(ValueError):
        s.frozen_joint(a, b.assign(known=b.date-pd.Timedelta(days=1)))


def test_coverage_month_phase_and_overlap():
    dates, first = sample()
    event, alt1, alt2, missing, wrong, other = first[:6]
    phase = np.full(len(dates), "x")
    y = np.full(len(dates), np.nan)
    live = np.ones(len(dates), dtype=bool)
    y[event], y[alt1], y[alt2] = 5, -2, 2
    y[event + 2] = y[missing] = y[wrong] = y[other + 35] = 99
    live[missing] = False
    phase[wrong] = "y"
    row = s.cell(dates, phase, live, y, dates[[event]], np.ones_like(live), 5, seed())
    assert row["controls"] == row["unique_draws"] == row["exact_sets"] == 2
    assert row["n"] == 1 and row["obs"] == 5 and row["reason"] == "single_event"
    assert row["draws"] == s.DRAWS and row["p"] == pytest.approx(2/3)
    assert row["placebo_p05"] == -2 and row["placebo_p95"] == 2
    assert s.two_sided(5, np.array([5, 5, 5])) == 1
    assert s.two_sided(-5, np.array([-2, 2])) == row["p"]
    # A second case inside the first return window cannot count twice.
    row = s.cell(dates, phase, live, y, dates[[event, event+2]], np.ones_like(live), 5, seed())
    assert row["n_raw"] == 2 and row["n_overlap"] == 1 and row["n"] == 1
    assert row["obs_raw"] == 52 and row["obs"] == 5
    assert s.disjoint([1, 2, 5, 6, 11], 5).tolist() == [1, 6, 11]


def test_unsupported_and_too_few_controls():
    dates, ids = sample()
    phase = np.full(len(dates), "a")
    live = np.ones(len(dates), dtype=bool)
    y = np.full(len(dates), np.nan)
    controls = np.zeros_like(live)

    def reason(events):
        row = s.cell(dates, phase, live, y, dates[events], controls, 5, seed())
        assert not row["n"] and np.isnan(row["p"]) and np.isnan(row["obs"])
        return row["reason"]

    assert reason(ids[:0]) == "no_event"
    assert reason(ids[:1]) == "no_forward"
    y[ids] = 1.
    phase[ids[0]] = ""
    assert reason(ids[:1]) == "no_phase"
    phase[ids[0]] = "a"
    controls[ids[3]] = True
    assert reason(ids[:2]) == "no_match"
    controls[ids[3]+1] = True
    y[ids[3]+1] = 1.
    assert reason(ids[:2]) == "no_disjoint_match"


def test_assignment_support_and_seed(monkeypatch):
    pools = [(np.array([2, 4, 11]), 2), (np.array([6, 17]), 1)]
    a, exact, error = s.assignments(pools, 5, seed())
    assert not error
    assert exact.tolist() == [[2, 11, 17], [4, 11, 17]]
    assert np.array_equal(a, s.assignments(pools, 5, seed())[0])
    monkeypatch.setattr(s, "EXACT_LIMIT", 2)
    b, exact, error = s.assignments(pools, 5, seed())
    assert exact is None and not error
    assert np.array_equal(b, s.assignments(pools, 5, seed())[0])
    assert np.unique(b, axis=0).tolist() == [[2, 11, 17], [4, 11, 17]]
    monkeypatch.setattr(s, "PROPOSAL_LIMIT", s.DRAWS)
    assert s.assignments([(np.arange(4), 2)], 5, seed())[2] == "draw_limit"


def test_joint_and_two_different_sensitivities(monkeypatch):
    dates, starts = sample()
    x = pd.Series(np.linspace(1., 2., len(dates)), index=dates)
    rank = pd.Series(.4, index=dates)
    rank.iloc[starts[:2]] = [.81, .8]
    stabs = pd.DataFrame(dict(date=dates[starts[:2]], rank=[.81, .8], decline=True))
    joint = stabs.iloc[:1]
    # Matching refers to the event economy even when FX is a cross.
    def phases(economy, d):
        assert economy == "USA"
        return np.full(len(d), "up")

    monkeypatch.setattr(s.panel, "phase", phases)
    args = ("EURJPY", "SPX", "USA", "spx", [s.PRIMARY, s.ALL, s.INCREMENT],
            x, dates[starts], rank, stabs, joint)
    data = pd.DataFrame(s.rows(*args))
    assert len(data) == len(s.HORIZONS) * 3 and data.p.notna().all()
    one = data[data.sessions.eq(5)].set_index("comparison")
    assert one.loc[s.PRIMARY, "n"] == one.loc[s.INCREMENT, "n"] == 1
    assert one.loc[s.ALL, "n"] == 2
    assert one.loc[s.INCREMENT, "controls"] == 1 and one.loc[s.INCREMENT, "p"] == 1
    assert one.loc[s.PRIMARY, "controls"] == len(starts)-1
    assert one.loc[s.INCREMENT, "placebo"] == pytest.approx(s.forwards(x, 5)[starts[1]])
    rank.iloc[starts[0]] = np.nan
    with pytest.raises(ValueError):
        list(s.rows(*args))


def test_freeze_gate_precedes_any_read(monkeypatch):
    def refused():
        raise RuntimeError("calendar changed")

    monkeypatch.setitem(sys.modules, "freeze", SimpleNamespace(verify=refused))
    monkeypatch.setattr(s.regimes, "stabs", lambda: pytest.fail("data read before verification"))
    with pytest.raises(RuntimeError, match="calendar changed"):
        s.run()
