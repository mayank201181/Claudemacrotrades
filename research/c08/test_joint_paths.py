"""Synthetic checks of rolling-year joint path dating, resampling and attribution."""
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import joint_paths as p


def artificial(tenor=21, n=2450):
    days = pd.bdate_range(end=p.END, periods=n + tenor)
    i = np.arange(n)
    dates = days[:-tenor]
    result = {}
    for a, b in p.SIDES:
        h1 = a * np.sin(i / (tenor + 3)) >= 0.4
        h2 = b * np.cos(i / (tenor + 5)) >= (0.45 if a > 0 else 0.25)
        result[(a, b)] = pd.DataFrame(
            {"expiry": days[tenor:], "a": h1, "b": h2}, index=dates)
    return result


def test_partial_last_block_and_wrap_exact():
    n, width = 31, 9
    starts = p.block_starts(n, width)
    assert starts.shape == (p.evolving.DRAW_COUNT, 4)
    weights = p.circular(n, width)
    for draw, row in enumerate(starts):
        order = np.concatenate([(s + np.arange(width)) % n for s in row])[:n]
        np.testing.assert_array_equal(weights[:, draw], np.bincount(order, minlength=n))
    np.testing.assert_array_equal(weights, p.circular(n, width))


def test_annual_clocks_and_maturity():
    panel = artificial()
    starts, ends, vals = p.columns(panel)
    grid = pd.date_range(starts.min(), ends.max())
    bounds, valid = p.spans(starts, ends, 21, grid)
    for pos in np.arange(0, len(grid), 11):
        d = grid[pos]
        direct = np.flatnonzero((starts >= d - pd.DateOffset(years=1)) & (ends <= d))
        assert len(direct) == max(bounds[pos, 1] - bounds[pos, 0], 0)
        assert valid[pos] == (len(direct) >= 42 and (d - ends[direct[-1]]).days <= 7)
        if valid[pos]:
            np.testing.assert_array_equal(p.counts(p.cumulative(vals), bounds[pos]),
                                          vals[direct].sum(axis=0))
    assert not p.spans(starts[:-15], ends[:-15], 21, ends[-1:])[1].any()


def test_clamped_anniversaries_and_censoring():
    m = p.anniversaries()
    ix = np.flatnonzero(p.CALENDAR.is_month_end & (p.CALENDAR.month == 1))[-2]
    d = p.CALENDAR[ix]
    assert p.CALENDAR[m[ix, 7]].day == (d + pd.DateOffset(months=1)).days_in_month
    assert m[ix, 6] == ix
    assert m[-1, -1] == len(p.CALENDAR)
    assert m[0, 0] == len(p.CALENDAR)


def test_mismatched_direction_days_fail_closed():
    panels = artificial()
    panels[(-1, -1)] = panels[(-1, -1)].iloc[1:]
    with pytest.raises(ValueError, match="calendars differ"):
        p.columns(panels)


def test_overlap_and_shared_weights():
    _, _, vals = p.columns(artificial(21, 450))
    b = np.array([[10, 130], [20, 140], [330, 435]])
    total, unique, depth = p.depth(vals, b, 21)
    assert (total, unique) == (345, 235)
    a = vals[np.r_[10:140, 330:435], 1]
    c = vals[np.r_[10:140, 330:435], 2]
    np.testing.assert_allclose(depth[0], p.evolving.cohort_stats(a, c, [0], 21, p.SEED)[0, 4])
    prefix = p.paired_prefix(vals, p.circular(len(vals), 21))
    n, bounds = p.intervals(prefix, np.stack((b, b), axis=1))
    assert n >= p.evolving.DRAW_COUNT * .8
    assert np.isnan(bounds).all()


def test_change_intervals_against_dated_draws():
    n, tenor = 308, 21
    _, _, values = p.columns(artificial(tenor, n))
    spans = np.array([[[0, 130], [50, 185]], [[100, 245], [149, 291]]])
    prefix = p.paired_prefix(values, p.circular(n, tenor))
    n_good, ci = p.intervals(prefix, spans)
    out = []
    for starts in p.block_starts(n, tenor):
        order = np.concatenate([(s + np.arange(tenor)) % n for s in starts])[:n]
        part = []
        for lo, hi in spans.reshape(-1, 2):
            z = values[order[(lo <= order) & (order < hi)]]
            if not len(z):
                break
            a, b, j = z[:, 1:].reshape(len(z), 4, 3).mean(axis=0).T
            part.append(np.column_stack([j, j - a * b]))
        if len(part) == 4:
            out.append((part[1] - part[0] + part[3] - part[2]) / 2)
    assert n_good == len(out)
    expected = np.quantile(out, [.025, .975], axis=0).transpose(1, 2, 0)
    expected[np.ptp(out, axis=0) < p.EPS] = np.nan
    np.testing.assert_allclose(ci, expected, atol=1e-14)


@pytest.mark.parametrize("tenor", [21, 63])
def test_endpoint_attribution_and_controls(tenor, monkeypatch):
    panels = artificial(tenor)
    t = p.Tape(panels, tenor)
    days = p.CALENDAR[t.good]
    ix = p.CALENDAR.get_indexer(days)
    sel = np.zeros(len(days), dtype=bool)
    sel[20::200] = True
    dates = days[sel]
    key = ("AAA", "policy", "CB", "first_cut")
    table = pd.DataFrame({"date": dates, "known": dates + pd.Timedelta(days=2)})
    monkeypatch.setattr(p, "event_choices", lambda: {key: table})
    label = ("FX", "US2Y", tenor)
    data = days, np.full(len(days), "phase"), ix, sel
    rows, archive = p.summary(t, key, label, data)
    assert len(rows) == 4
    for cell, side in zip(rows, p.SIDES):
        assert cell["n_events"] == len(dates)
        assert cell["n_free"] == len(dates)
        assert cell["n_unique"] <= cell["n_windows"]
        assert 0 <= cell["placebo_x_pctl"] <= 100
        assert 0 <= cell["placebo_pctl"] <= 100
        assert 0 <= cell["p"] <= 1
        assert cell["dJ"] * 100 == pytest.approx(cell["legs_pp"] + cell["correl_pp"])
        x = panels[side]
        for lag, kind in [(-6, "full"), (0, "cond")]:
            means = []
            for d in dates:
                end = d + pd.DateOffset(months=lag)
                q = x.loc[(x.index >= end - pd.DateOffset(years=1)) & (x.expiry <= end)]
                joint = (q.a & q.b).mean()
                means.append((joint, joint - q.a.mean() * q.b.mean()))
            assert cell[f"J_{kind}"] == pytest.approx(np.mean(means, axis=0)[0])
            assert cell[f"X_{kind}"] == pytest.approx(np.mean(means, axis=0)[1])
    reread = p.summary(t, key, label, data)[0]
    pd.testing.assert_frame_equal(pd.DataFrame(rows), pd.DataFrame(reread))
    frame = pd.DataFrame(rows).assign(path_id=range(4))
    cache = dict(counts=archive["annual"], curves=archive["curve"][None, ...],
                 events=np.column_stack([np.zeros(sel.sum(), int), archive["dates"]]))
    profile = p.lookup(1, frame, cache)
    assert len(profile) == len(dates) * 13
    assert (profile.known > profile.date).all()
    assert profile.query("offset_month==0").J.mean() == pytest.approx(frame.iloc[1].J_cond)
    assert p.trajectories(frame, cache).shape == (4, 13, 4)


def test_empty_history_is_not_zero():
    panels = {k: v.iloc[:0] for k, v in artificial().items()}
    tape = p.Tape(panels, 21)
    assert not tape.good.any()
    labels = ("FX", "US2Y", 21)
    rows = p.skeleton(labels, ("USA", "policy", "CB", "first_cut"), 12, "no_contract")
    assert len(rows) == 4
    assert all(np.isnan(row["J_cond"]) and (row["n_windows"] == 0) for row in rows)


def test_plot_encoding_and_classification():
    paths = np.random.default_rng(p.SEED).uniform(-.25, 1, (108, 13, 4))
    block = p.stream(paths, 2000)
    words = np.frombuffer(block, dtype="u1").reshape(2, -1).T.copy().view("<i2")
    restored = words.reshape(4, 108, 13).cumsum(axis=2).transpose(1, 2, 0)
    np.testing.assert_array_equal(restored, np.rint(paths*2000))
    assert p.category(-.1, .2) == "J fell"
    assert p.category(1e-15, .2) == "J flat"
    assert p.category(.1, 1e-15) == "Legs only"
    assert p.category(.1, .05) == "Legs-led"
    assert p.category(.1, .06) == "Correl-led"


def test_illustrations_require_depth_and_support():
    t = pd.DataFrame({
        "path_id": [0, 1, 2, 3, 4, 5], "n_events": [8, 8, 3, 8, 8, 8], "n_free": 8,
        "n_years": 8, "neff": 12., "neff_full": [12., 12., 12., 7., 12., 12.],
        "joint_lo": [0., 0., 0., 0., np.nan, 0.], "correl_lo": 0.,
        "dJ": [.08, .15, .3, .4, .42, .08],
        "legs_pp": [3., 17., 3., 44., 44., 3.],
        "correl_pp": [5., -2., 27., -4., -2., 5.]})
    assert p.example_ids(t) == [("Correl-led", 0), ("Legs only", 1)]


def test_unsupported_id_is_explicit():
    frame = pd.DataFrame({"path_id": [0], "J_cond": [np.nan], "reason": ["no_contract"]})
    for i in (-1, 1):
        with pytest.raises(ValueError, match="Unknown path_id"):
            p.lookup(i, frame, {})
    with pytest.raises(ValueError, match="no_contract"):
        p.lookup(0, frame, {})
