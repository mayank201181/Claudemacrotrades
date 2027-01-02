"""Non-withheld tax growth: matched calendar windows, two-year pace, instalment weeks held. Synthetic data, no network."""
import datetime as dt
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from altdata.build import read  # noqa: E402
from altdata.sources import dts  # noqa: E402


def receipts(end="2026-12-30"):
    """1 a day, times 1.1 each year, plus an instalment of 100 on the 15th of each due month."""
    days = pd.date_range("2020-01-01", end, freq="D")
    return {d.date(): 1.1 ** (d.year - 2020) * (100 if d.day == 15 and d.month in dts.QUARTER_DUE else 1) for d in days}


def test_growth_matches_the_same_window():
    for years in (1, 2):
        g = dts.growth(receipts(), years)
        assert g.index[-1] == dt.date(2026, 12, 30) and abs(g.iloc[-1] - 10) < 1e-9


def test_one_off_base_shows_in_one_year_line_only_half_in_two():
    d = receipts()
    d[dt.date(2025, 10, 15)] += 200  # a postponed deadline a year earlier
    one, two = (dts.growth(d, y).iloc[-1] for y in (1, 2))
    assert one < -20 and abs(two - 10) < 1e-9


def test_instalment_weeks_are_held_and_never_carried_past_the_last_reading():
    g = dts.growth(receipts("2026-01-31"))
    assert g[dt.date(2026, 1, 16)] == g[dt.date(2026, 1, 9)]
    assert dts.growth(receipts("2026-01-16")).index[-1] == dt.date(2026, 1, 9)


def test_rate_series_read_in_points():
    latest = dict(date="2026-12-30", value=-7.6, yoy=None, yoy_diff=-40.35, chg=-16.64, chg_days=91, pct=14, pct_start="2007-01-01")
    text = read(dict(id="x", kind="level", unit="% YoY"), dict(latest=latest))
    assert text.startswith("-7.60% vs 32.75% a year ago; -16.64 pp over 91 days")
