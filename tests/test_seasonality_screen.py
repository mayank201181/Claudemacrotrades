"""Whole-year seasonal screen (seasonality/screen.py)."""
from datetime import date

import numpy as np

from seasonality import screen
from seasonality.core import Series


def _series(season=0.0, seed=3):
    rng = np.random.default_rng(seed)
    days = np.arange(np.datetime64("2000-01-03"), np.datetime64("2026-12-12"))
    days = days[np.is_busday(days)]
    doy = np.array([d.astype(object).timetuple().tm_yday for d in days])
    drift = np.where((doy >= 152) & (doy < 166), season, 0.0)  # 1-14 June
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.006, days.size) + drift))
    meta = dict(id="X", name="X", asset_class="FX", unit="price")
    return meta, Series(meta, [str(d) for d in days], list(c))


def test_coin_luck_bars():
    assert screen.coin_luck() == {3: 0.25, 5: 0.375, 10: 0.1094, 20: 0.0118}


def test_injected_window_ranks_first_and_beats_placebo():
    meta, s = _series(season=0.004)
    doc = screen.run([(meta, s)], date(2026, 12, 11))
    top = doc["episodes"][0]
    assert top["dir"] == "UP" and "05-20" <= top["best"]["entry"] <= "06-14"
    assert top["best"]["hit"] >= 0.9 * top["best"]["years"]
    assert top["false_share"] < 0.2


def test_only_published_units():
    meta, s = _series()
    doc = screen.run([(meta, s)], date(2026, 12, 11))
    for e in doc["episodes"]:
        assert set(e["best"]) >= {"moves", "hit", "years", "base", "p_drift"}
        assert all(m is None or abs(m) < 50 for m in e["best"]["moves"])  # % moves, never a level


def test_new_year_window_is_one_episode():
    rng = np.random.default_rng(5)
    days = np.arange(np.datetime64("2000-01-03"), np.datetime64("2026-12-12"))
    days = days[np.is_busday(days)]
    doy = np.array([d.astype(object).timetuple().tm_yday for d in days])
    drift = np.where((doy >= 355) | (doy < 8), 0.004, 0.0)
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.004, days.size) + drift))
    meta = dict(id="Y", name="Y", asset_class="FX", unit="price")
    doc = screen.run([(meta, Series(meta, [str(d) for d in days], list(c)))], date(2026, 12, 11))
    ups = [e for e in doc["episodes"] if e["dir"] == "UP" and e["days"] > 10 and e["start"] > e["end"]]
    assert ups, [(e["start"], e["end"]) for e in doc["episodes"][:5]]
