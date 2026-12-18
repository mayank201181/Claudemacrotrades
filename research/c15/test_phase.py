"""Synchronized circular rotations preserve the original spacing and maturity mask."""
from types import SimpleNamespace

import numpy as np
import pytest

from . import controls, phase, prepare, shuffle


def calendar(n, key=1, *, year=2022):
    daily = np.zeros(n, dtype=controls.DAILY)
    daily["contract"] = key
    daily["day"] = np.arange(n) + int(np.datetime64(f"{year}-01-01").astype(int))
    daily["paths"][:, :, 0] = np.arange(n)[:, None] + 100 * key
    return daily


def entries(daily, ids):
    selected = np.zeros(len(ids), dtype=prepare.EVENT)
    for name in ("contract", "day", "paths"):
        selected[name] = daily[name][ids]
    return selected


def test_synchronised_offsets_and_wrap_preserve_spacing_and_duplicates():
    daily = np.concatenate([calendar(15), calendar(15, 2), calendar(30, 3)])
    selected = entries(daily, [0, 4, 4, 19, 30])
    draws, share = phase.simulate(selected, daily, [0, 0, 15, 30, 60])
    ticks = draws[:, :, 0]
    assert share == pytest.approx(1)
    assert draws.shape == (5, shuffle.DRAWS, 3)
    assert np.unique(ticks[0]).size == 15
    assert ((ticks[1] - ticks[0]) % 15 == 4).all()
    np.testing.assert_equal(ticks[1], ticks[2])
    np.testing.assert_equal(ticks[1] + 100, ticks[3])
    np.testing.assert_equal((ticks[4] - 300) // 2, ticks[0] - 100)
    again, _ = phase.simulate(selected, daily, [0, 0, 15, 30, 60])
    np.testing.assert_equal(draws, again)


def test_condition_jointly_on_all_markets_keep_censored_entries_short():
    a, b = calendar(4), calendar(4, 2)
    a[3]["paths"][2] = np.nan
    b[2]["paths"][2] = np.nan
    daily = np.concatenate([a, b])
    selected = entries(daily, [0, 3, 4])
    draws, fraction = phase.simulate(selected, daily, [0, 0, 4, 8])
    assert fraction == pytest.approx(.5)
    assert set(draws[0, :, 2]) == {100, 101}
    np.testing.assert_equal(draws[0] + 100, draws[2])
    assert np.isnan(draws[1, :, 2]).all() and np.isfinite(draws[1, :, :2]).all()


def test_fail_on_missing_exact_start_or_maturity_or_year():
    days = calendar(10)
    needed = np.ones((1, 3), dtype=bool)
    with pytest.raises(ValueError, match="exact entry"):
        phase.shifts(days, days["day"][-1:] + 1, needed, 2022)
    with pytest.raises(ValueError, match="cross-year"):
        phase.shifts(days, days["day"][:1], needed, 2021)
    days["paths"][0, 2, 0] = np.nan
    with pytest.raises(ValueError, match="endpoint"):
        phase.shifts(days, days["day"][:1], needed, 2022)
    days["paths"][1, 1, 0] = np.nan
    with pytest.raises(ValueError, match="horizon"):
        phase.shifts(days, days["day"][:1], needed, 2022)


def test_identical_observed_and_daily_medians_never_win_a_tie():
    daily = calendar(23)
    selected = entries(daily, np.arange(len(daily)))
    selected["yes"] = 1 << prepare.TESTS.index("i2+7")
    row = SimpleNamespace(test="i2+7", gap=0.)
    for h in (2, 5, 10):
        for key, value in dict(n=23, dates=23, median=111., base_n=23, base_q25_h=105.5,
                               base_median=111., base_q75_h=116.5).items():
            setattr(row, key + str(h), value)
    result = phase.evaluate(row, selected, daily, [0, 0, len(daily)])
    assert result["phase_beats"] == result["phase_beats5"] == 0
    row.base_n10 = 22
    with pytest.raises(ValueError, match="control"):
        phase.evaluate(row, selected, daily, [0, 0, len(daily)])
    row.n2 = 24
    with pytest.raises(ValueError, match="sample"):
        phase.evaluate(row, selected, daily, [0, 0, len(daily)])
