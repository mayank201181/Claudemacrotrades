"""Synthetic regressions for the Drivers refresh and publication boundary."""
from datetime import UTC, datetime, timedelta

import pandas as pd
import pytest

from drivers_live import build as drivers, laggard


SEED = 20261216
NOW = datetime.strptime(str(SEED), "%Y%m%d").replace(tzinfo=UTC)


def test_thin_pool_needs_one_surviving_trade_today():
    a, b = pd.bdate_range(end=NOW.date(), periods=2).date
    key = "TEST|2"
    base = {a.isoformat(): {key: [1., 1.01, 1.02]}}
    for price, survives in ((2., False), (1.03, True)):
        held = {**base, b.isoformat(): {key: [price]}}
        levels, counts = laggard.rate_series(held, "TEST", 2)
        assert (b in levels.index) == (b in counts.index) == survives
        if survives:
            assert counts[b] == 1


def test_six_closes_define_ma_cross_or_range_break():
    index = pd.bdate_range(end=NOW.date(), periods=6)
    for sign in (1, -1):
        def state(seq):
            return laggard.trigger(pd.Series(seq, index=index)*sign, sign > 0)["status"]
        assert state([1, 2, 1, 1, 1, 1.5]) == "TRIGGERED"  # cross inside range
        assert state([1, 2, 1, 1, 2, 2]) == "ARMED"       # already beyond, only tied high
        assert state([1, 2, 1, 1, 2, 3]) == "TRIGGERED"   # new range break


def test_absent_beta_empty_horizons_and_partial_windows_are_visible():
    index = pd.bdate_range(end=NOW.date(), periods=8)
    raw = pd.DataFrame({"NO_FIT": 1., "EMPTY": 2., "PART": 3.}, index=index)
    raw.loc[index[-1], "EMPTY"] = float("nan")
    session = index[-2].date().isoformat()
    res = {"EMPTY": {"beta": 1., "h": {}}}
    rows = laggard.rows_out(res, raw.ffill(), "bp", None, {}, raw=raw, now=NOW)
    assert rows[0]["obs_date"] == session
    rows.append({"key": "PART", "h": {"1w": {}, "3m": {}}})
    gaps = laggard.missing_windows(raw, rows)
    assert len(gaps) == 3 and gaps[0].startswith("NO_FIT:") and session in gaps[1]
    assert "no 1m comparison" in gaps[2]


def test_failed_scan_preserves_the_restored_file(monkeypatch, tmp_path):
    snapshot = tmp_path / "laggards.json"
    snapshot.write_text('{"old":true}')

    def unavailable(*args):
        raise TimeoutError

    monkeypatch.setattr(laggard, "update_cache", unavailable)
    monkeypatch.setattr(drivers, "yahoo", unavailable)
    with pytest.raises(ValueError, match="No usable laggard comparisons"):
        laggard.build(tmp_path, tmp_path)
    assert snapshot.read_text() == '{"old":true}'
