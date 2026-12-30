"""Synthetic tests only. No empirical study is computed by pytest."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from config import ASOF, CASH, CORE, UNIVERSE, G10, MANAGED
from clocks import cash_time, date_features
from outcomes import (GAP, GRID, K, NAMES, P, WIDTH, discrete_walk, exit_upper, measure,
                      path_controls, tape, walk)
from panel import MASTER, asof_regime, breadth, match, measures
from placebos import bh, date_reduce, randomisation, rotations
from tables import quantile, weight, worst_tenth
from scoring import grade


def fake(count=105, start="2014-01-02", m="SPX"):
    days = pd.bdate_range(start, periods=count)
    rng = np.random.default_rng(453)
    c = 100 + np.cumsum(rng.normal(size=count))
    op = c + .4 * rng.normal(size=count)
    return pd.DataFrame(dict(date=days, close=c, native_close=c, open=op, high=np.maximum(op, c)+1,
                             low=np.minimum(op, c)-1, segment=1, era=(days.year >= 2019).astype(int),
                             market=m, asset="Rates" if m.startswith("US") else "Equity",
                             available_utc=days.tz_localize("UTC"), close_utc=days.tz_localize("UTC"),
                             iv=10., basis="core"))


def test_normal_day_excludes_today_and_no_scale_leak():
    x = fake()
    x.loc[31, ["close", "native_close"]] += 14
    t = measures(x, "SPX")
    denominator = np.mean(np.abs(np.diff(x.close.to_numpy()[9:31]))) * 1.2533
    assert t.normal.iloc[31] == pytest.approx(denominator)
    assert t.z.iloc[31] == pytest.approx((x.close[31]-x.close[30])/denominator)
    assert t.z.iloc[:22].isna().all()
    x.loc[31:, ["close", "native_close"]] *= 9.
    assert measures(x, "SPX").normal[31] == pytest.approx(denominator)


def test_censored_paths_at_seams_and_regime_boundary():
    x = fake(start="2018-10-01")
    x.loc[45:, "segment"] = 2
    a = tape(measures(x, "SPX"), "close")
    assert np.isfinite(a[40, 0]) and np.isnan(a[40, 2])
    assert np.isnan(a[40, GRID])
    x = measures(fake(220, "2018-09-03"), "SPX")
    j = np.flatnonzero(x.era)[0] - 1
    assert np.isnan(tape(x, "close")[j, 0]) and np.isfinite(x.z.iloc[j+1])


def test_normal_floor_and_bp():
    x = fake(55)
    x["close"] = x["native_close"] = 1. + np.arange(55)*1e-6
    t = measures(x, "INR")
    assert t.normal[25] == pytest.approx(x.close[24]*.001)
    assert t.floor_used[25]
    y = fake(55, m="US10")
    y["close"] = y["native_close"] = 2 + .01*np.arange(55)
    q = measures(y, "US10")
    assert q["return"][26] == pytest.approx(1.) and q.normal[26] == pytest.approx(1.2533)


def test_close_and_open_value_different_first_increment():
    x = measures(fake(), "SPX")
    j = 50
    a, b = [tape(x, t) for t in ["close", "open"]]
    gap = (x.open[j+1] - x.close[j]) / x.normal[j]
    np.testing.assert_allclose(a[j, :4] - b[j, :4], gap)
    np.testing.assert_allclose(b[j, 0], (x.close[j+1] - x.open[j+1]) / x.normal[j])
    for y, p0 in [(a, x.close[j]), (b, x.open[j+1])]:
        steps = np.r_[p0, x.close[j+1:j+6].to_numpy()]
        expected = np.sqrt(252*np.mean((100*np.diff(steps)/steps[:-1])**2))
        assert y[j, 5] == pytest.approx(expected)


def path_row(op, hi, lo, side=1, opened=False):
    a = np.zeros((1, WIDTH))
    a[0, GAP] = op
    a[0, GRID:GRID+3] = [op, hi, lo]
    return dict(zip(NAMES, measure(a, np.array([0]), np.array([float(side)]),
                                   np.array([2.5]), opened, len(NAMES))[0]))


def test_ambiguous_two_sided_bar_and_known_gap_order():
    h = path_row(0, 2, -3)
    assert h["full"] == h["one"] == h["half"] == h["ambiguous_full"] == 1
    assert h["race_full"] == 0 and h["t_full"] == h["t_half"] == 1
    f = path_row(-3, 2, -4, opened=True)
    assert f["race_full"] == -1 and f["t_full"] == 0 and f["t_one"] == 1
    assert f["mae_fade"] == 5 and f["mae_follow"] == 1
    r = path_row(3, 4, -2, -1, True)
    assert f["race_full"] == r["race_full"] and f["mae_fade"] == r["mae_fade"]
    assert path_row(0, .9, -.6)["neither_full"] == 1


def test_monitoring_order_unreached_and_walk_race():
    d = np.array([0., 1., 2.5, 40.])
    p = walk(d, 10.)
    assert np.all(np.diff(p) < 0) and p[0] == 1
    assert p[1] == pytest.approx(.751829634, abs=1e-8)
    assert 0 < discrete_walk(1.) < p[1]
    p1, p2 = exit_upper(1., 1., 10.), exit_upper(2., 1., 100.)
    assert p1 == pytest.approx(.5, abs=1e-4)
    assert p2 == pytest.approx(2/3, abs=1e-6)
    assert exit_upper(-1., 1., 10.) == 0 and exit_upper(1., -1., 10.) == 1
    assert exit_upper(2.5, 1., 10.) + exit_upper(1., 2.5, 10.) < 1.


def test_missing_intraday_print_does_not_erase_a_terminal_return():
    x = fake()
    x.loc[58, "high"] = np.nan
    x = measures(x, "SPX")
    a = tape(x, "close")
    assert np.isfinite(a[53, 3]) and np.isnan(a[53, GRID])
    assert np.isfinite(a[58, GRID])


def test_historical_controls_are_prior_spaced_and_same_sign():
    t = fake(210)
    t["z"] = .4
    t["sign"] = 1.
    t["match_scale"] = .01
    t.loc[160, "sign"] = -1
    t.loc[157, "match_scale"] = .017
    t.loc[180, "z"] = 2.4
    ix = match(t, [180])[0]
    assert ix.tolist() == [158, 136, 114]
    t.loc[:175, "era"] = 1
    assert (match(t, [180]) == -1).all()


def test_breadth_rejects_late_quotes_and_reverses_the_usd_base():
    z = pd.Timestamp("2024-01-10 22:00", tz="UTC")
    x = pd.DataFrame(dict(market=["EUR", "JPY", "CHF", "GBP", "NOK", "CAD", "NZD", "MXN"],
                          close_utc=[z]*7+[z+pd.Timedelta(hours=1)], available_utc=[z]*7+[z+pd.Timedelta(hours=1)],
                          prev_utc=z-pd.Timedelta(days=1), tier="core",
                          sign=[-1,1,1,-1,1,1,1,1], z=[-2.,3.,3.,-3.,3.,2.,3.,3.]))
    breadth(x)
    assert x.peer_same[0] == 5 and x.peers[0] == 6 and x.company[0] == 1
    x.loc[1, "tier"] = "proxy"
    breadth(x)
    assert x.peer_same[0] == 4 and np.isnan(x.company[0])


def test_clock_and_regime_cannot_see_future():
    days = pd.bdate_range("2021-01-01", periods=500)
    s = pd.Series(np.arange(500.), index=days)
    marks = days.tz_localize("UTC") + pd.Timedelta(hours=22)
    x = pd.DataFrame({"close_utc": [marks[400]-pd.Timedelta(hours=1), marks[400]]})
    asof_regime(x, s, marks, "test")
    assert x.test_utc.to_list() == [marks[399], marks[400]]
    local = cash_time("SPX", pd.DatetimeIndex(["2026-01-08", "2026-07-08", "2026-12-24"]))
    assert list(local.dt.hour) == [21, 20, 18]
    assert date_features("SPX", pd.DatetimeIndex(["2024-03-28"])).quarter_end.iloc[0] == 1


def test_vote_per_date_bh_and_common_rotations():
    day = np.r_[np.ones(20), 2]
    z = np.tile(np.r_[np.ones(20), 0.][:, None], (1, K))
    s, n = date_reduce(z, day, np.zeros(len(day), int), np.array([0, 21]), np.arange(21))
    assert np.all(n[0] == 2) and np.all(s[0]/n[0] == .5)
    w = weight(day)
    assert w @ z[:, 0] == pytest.approx(.5)
    assert quantile(z[:, 0], w) == pytest.approx(.5)
    assert worst_tenth(np.array([1., 3.]), np.array([.95, .05])) == pytest.approx(2.)
    np.testing.assert_allclose(bh([.01, .04, .03, .002]), [.02, .04, .04, .008])
    r, shifts = rotations(n=10)
    assert (MASTER.year.values[r] == MASTER.year.values[None, :]).all()
    assert (shifts.to_numpy() >= 25).all()
    assert np.array_equal(np.sort(r[0]), np.arange(len(MASTER)))
    assert not (r == np.arange(len(MASTER))).any()
    p, n, *_ = randomisation(np.array([[0.], [np.nan], [2.]]), np.array([10.]))
    assert p[0] == .5 and n[0] == 2


def test_universe_and_basis():
    assert len(UNIVERSE) == len(set(UNIVERSE)) == 67 and len(CORE) == 56
    assert len(MANAGED) == len(G10) == 9 and not set(G10) & set(MANAGED)
    assert "TOPIX" in CASH and ASOF == "2026-12-25"

def test_weighted_selection_matches_reference():
    from placebos import middle
    rng = np.random.default_rng(8234)
    for size in (1, 2, 3, 7, 10, 111, 1402):
        for _ in range(8):
            x = rng.integers(0, 22, size=size).astype(float)
            w = weight(rng.integers(0, 21, size=size))
            assert middle(x.copy(), w.copy(), 0, len(w), w.sum()) == pytest.approx(quantile(x, w))


def test_rotation_to_grades_and_drop_years(tmp_path, monkeypatch):
    from groups import Cell
    from outcomes import evaluate
    import placebos
    from scoring import grade, long_table, matrix, stresses
    monkeypatch.setattr(placebos, "CACHE", tmp_path)
    monkeypatch.setattr(placebos, "OUT", tmp_path)
    t = measures(fake(2030, "2014-03-04"), "SPX")
    t["day"] = MASTER.get_indexer(t.date)
    t["year"] = t.date.dt.year
    t["iv_cost"] = .5
    events = np.flatnonzero(t.z.abs().ge(1.25)).astype("int32")
    matches = match(t, events)
    e = t.iloc[events].reset_index(drop=True)
    pos, neg = [np.flatnonzero((e.sign == k).to_numpy()).astype(np.int32) for k in (1, -1)]
    c = [Cell("up", pos), Cell("down", neg), Cell("up-down", pos, right=1)]
    pairs = np.array([[0, 1]], np.int32)
    y = evaluate(t, events, matches, "open")
    sim = placebos.inference(t, events, matches, y, c, 2, pairs, n=5)
    info = matrix(e, c, 2, pairs, y, sim)
    f = grade([long_table(c, info, "open")])
    assert len(f) == 3*K
    assert f.grade.isin(list("ABCD")).all()
    assert f.loc[f.grade.isin(["C","D"]), "why"].str.len().min() > 25
    deleted = pd.concat(list(stresses(e, c, 2, pairs, y, info)), ignore_index=True)
    assert len(deleted) == 8 * len(f)
    d = deleted.loc[deleted.exclude.eq("best-two") & deleted.test.eq("median_5") & deleted.cell.eq("up")].iloc[0]
    mask = ~e.year.iloc[pos].isin([int(k) for k in d.years.split()]).values
    assert d.gap == pytest.approx(np.nanmedian(y.raw[pos[mask], 2]))
    np.testing.assert_allclose(info["raw"][0, 0, 26:], np.nanmedian(y.raw[pos,:4], axis=0))
    assert deleted.loc[deleted.exclude.eq("Equity"), "dates"].sum() == 0



def test_rotation_without_match_is_available_for_a_thin_group():
    from placebos import few_draws, lookup
    x = measures(fake(450), "SPX")
    x["day"] = MASTER.get_indexer(x.date)
    x["iv_cost"] = 1.
    ids = [56, 108, 165, 190]
    data = tape(x, "close")
    origin = np.arange(len(MASTER), dtype=np.int32)
    shifts = np.stack([origin, np.roll(origin, -50)])
    code, day, grid = lookup(x)
    specs = np.array([[k, 4, *ids, -1, -1, -1, -1, -1] for k in (0, 26)], np.int32)
    result = few_draws(data, code, day, grid, x.sign.values, np.abs(x.z.values), False, specs, shifts)
    moves = data[ids, 0] * x.sign.values[ids]
    np.testing.assert_allclose(result[0], [moves.mean(), np.median(moves)], rtol=1e-6)


def test_sparse_anchor_and_future_quote_never_count_as_a_peer():
    z = pd.Timestamp("2024-07-11 19:00", tz="UTC")
    t = pd.DataFrame(dict(market=["WTI", "NG", "BRENT", "GOLD"],
                          close_utc=[z, z, z, z-pd.Timedelta(hours=2)],
                          available_utc=[z, z+pd.Timedelta(hours=2), z, z-pd.Timedelta(hours=1)],
                          prev_utc=z-pd.Timedelta(days=1), tier=["core","core","proxy","core"],
                          sign=1., z=2.3))
    breadth(t)
    assert t.peers.iloc[0] == t.peer_same.iloc[0] == 1


def test_hit_clock_control_and_known_initial_gap():
    x = measures(fake(), "SPX")
    x.loc[45, ["z","sign"]] = [2.6, 1.]
    x.loc[46, "open"] = x.close[45] + 1.1*x.normal[45]
    a = tape(x, "open")
    r = path_controls(x, [45], a, "open")
    assert r["gap_one"][0] == r["rw_one"][0] == r["rw_one_before_half"][0] == 1
    assert r["rw_half_before"][0] == 0
    assert np.all(np.diff(r["rw_days_full"][0]) >= 0)


def test_reading_rule_requires_cost_and_controls():
    from supplement import market_grid
    g = pd.DataFrame([dict(test="mean_5", cell="SPX/up/all", entry="close", tier="core",
                           holds=False, beats=True, grade="B", orientation=1., n=1234,
                           n_early=1000, n_late=234, raw=.01, cost=.06, early=.07,
                           late=.01, cost_early=.06, cost_late=.06, effect=.3,
                           q_early=.001, why="")])
    m = market_grid(g)
    s = m.loc[m.market.eq("SPX")].iloc[0]
    assert s.up_close_reading == "nothing" and s.down_open_reading == "unobserved"
    g.loc[0,"holds"] = True
    assert market_grid(g).loc[lambda t:t.market.eq("SPX")].iloc[0].up_close_reading == "continues"
