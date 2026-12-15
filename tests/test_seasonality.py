"""Seasonality build: windows, calendars and the walk-forward use only data before each date."""
from datetime import date

import numpy as np

from seasonality import core


def series(unit="price", start="2000-01-03", end="2026-12-11", seed=1):
    days = np.arange(np.datetime64(start), np.datetime64(end) + np.timedelta64(1, "D"))
    days = days[np.is_busday(days)]
    rng = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, days.size))) if unit in ("price", "%") else 3 + np.cumsum(rng.normal(0, 0.05, days.size))
    return core.Series(dict(id="X", unit=unit, asset_class="Rates" if unit == "bp" else "FX"), days, c)


def test_window_matches_manual_move():
    s = series()
    i = s.at_or_before(date(2025, 12, 11))
    assert abs(s.window(date(2025, 12, 11), 5) - (s.c[i + 5] / s.c[i] - 1) * 100) < 1e-12
    v = s.windows([date(2025, 12, 11), date(1990, 1, 1)], 5)
    assert abs(v[0] - s.window(date(2025, 12, 11), 5)) < 1e-12 and np.isnan(v[1])


def test_rate_units_follow_history():
    s = series("bp")  # History stores unit "bp" levels in bp: a move stays in bp, even for a quiet series
    assert s.label == "bp"
    i = s.at_or_before(date(2024, 6, 3))
    assert abs(s.window(date(2024, 6, 3), 3) - (s.c[i + 3] - s.c[i])) < 1e-9
    p = series("%")
    p = core.Series(dict(id="Y", unit="%", asset_class="Rates"), p.d, p.c)
    j = p.at_or_before(date(2024, 6, 3))
    assert p.label == "bp" and abs(p.window(date(2024, 6, 3), 3) - (p.c[j + 3] - p.c[j]) * 100) < 1e-9


def test_incomplete_month_and_week_left_out():
    s = series()
    months, weeks = core.calendar_years(s, date(2026, 12, 11))
    assert months[2026][11] is None and months[2026][10] is not None
    assert weeks[2026][49] is not None and weeks[2026][50] is None  # W50 ends Fri 11 Dec


def test_walk_forward_on_noise_is_a_coin():
    won = done = 0
    for seed in range(6):
        f = core.backtest(series(seed=seed))
        trip = np.array(f).reshape(-1, 3)
        won += trip[:, 0].sum()
        done += trip[:, 1].sum()
    assert done > 1000 and 0.4 < won / done < 0.6


def test_analogs_exclude_last_year():
    s = series()
    a = core.analogs(s)
    last = s.d[-1] - np.timedelta64(365, "D")
    for rows in a.values():
        assert rows and all(np.datetime64(r["end"]) < last for r in rows)
