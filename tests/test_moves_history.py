"""Movers history arithmetic and publication, using generated prices only."""
from datetime import date
import math

import numpy as np
import pytest

from seasonality import core, moves, moves_history as history


def walk(n=510, *, seed=15, unit="price", asset="FX", holes=False):
    rng = np.random.default_rng(seed)
    days = np.arange("2020-01-02", "2026-12-01", dtype="datetime64[D]")
    days = days[np.is_busday(days)]
    if holes:
        days = np.delete(days, rng.choice(700, 73, replace=False))
    closes = np.cumsum(rng.normal(0, 0.01, n)) + (0 if unit == "%" else 10)
    return core.Series(dict(id="X", asset_class=asset, unit=unit), days[:n], closes)


@pytest.mark.parametrize("asset,unit,loose,calendar", [
    ("FX", "price", False, "FX"), ("Rates", "%", False, "XSIF"),
    ("Vol", "vol_pt", False, "XNYS"), ("Rates", "bp", True, "USD"),
])
def test_vector_equals_live_measure_on_last_and_200_earlier_cuts(asset, unit, loose, calendar):
    s = walk(unit=unit, asset=asset, holes=True)
    d, windows, _ = history.measure_all(s, calendar, loose)
    assert np.array_equal(d, s.d)
    rng = np.random.default_rng(22)
    for j in [s.n - 1, *rng.choice(s.n - 1, 200, replace=False)]:
        cut = core.Series(s.meta, s.d[:j + 1], s.c[:j + 1])
        for h, pair in moves.measure(cut, calendar, loose).items():
            expected = pair or (None, None)
            for x, y in zip((windows[h].move[j], windows[h].sigma[j]), expected):
                assert np.isnan(x) if y is None else x == pytest.approx(y, abs=1e-12, rel=1e-12)


def test_no_lookahead_and_no_shock_in_its_own_usual_day():
    s = walk(asset="Rates", unit="bp")
    s.c[:] = np.arange(s.n) % 2
    _, before, _ = history.measure_all(s)
    s.c[201:] += 100
    _, after, _ = history.measure_all(s)
    for h in moves.HORIZONS:
        np.testing.assert_equal(before[h].sigma[:201], after[h].sigma[:201])
        assert after[h].sigma[201] == pytest.approx(after[h].move[201] / (moves.TO_SD * math.sqrt(h)))


def test_edges_ties_minimum_and_greedy_overlap():
    edges = [-10, -5, -4.999, -4, -3, -2, -1, -.99, -.01, 0, .99, 1, 2, 3, 4, 4.999, 5, 10, np.nan]
    assert list(history.bands(edges)) == [0, 0, 1, 1, 2, 3, 4, 5, 5, 6, 6, 7, 8, 9, 10, 10, 11, 11, -1]
    past = [1, -2, 2, -5, -9] * 24
    assert history.percentile(past, -2) == 40
    assert history.percentile(past[:-1] + [np.nan], 10) is None
    assert history.percentile(past, 10) == 100
    assert history.separate(np.arange(100) - 5, np.array([10, 12, 15, 17, 20])) == 3
