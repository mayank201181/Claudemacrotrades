"""Synthetic regressions for the Drivers refresh and publication boundary."""
import json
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


def test_tokyo_previous_session_is_needed_after_todays_asian_close(monkeypatch):
    # Exercise the hourly fallback independently of the live Nikkei file.
    monkeypatch.setattr(drivers, "nikkei_closes", lambda: {})
    # Three adjacent Tokyo weekdays. The current day must not hide a
    # missing previous close needed for the US pairing.
    clock = NOW + timedelta(hours=10)
    dates = [NOW - timedelta(days=n) for n in (2, 1, 0)]
    daily = {"meta": {"exchangeTimezoneName": "Asia/Tokyo"},
             "timestamp": [int(d.timestamp()) for d in dates[::2]],
             "indicators": {"quote": [{"close": [1., 3.]}]}}
    calls = []

    def hourly():
        calls.append(1)
        return {"meta": {"symbol": "^N225", "dataGranularity": "1h"},
                "timestamp": [int((d + timedelta(hours=6)).timestamp()) for d in dates],
                "indicators": {"quote": [{"close": [5., 2., 6.]}]}}

    got = drivers.completed_daily_series(daily, "NKY", clock, hourly)
    assert calls == [1]
    assert list(got.index) == [d.date() for d in dates]
    assert list(got) == [1., 2., 3.]
    # No valid close in the hourly response means the gap stays empty.
    assert len(drivers.completed_daily_series(daily, "NKY", clock, lambda: {})) == 2
    # A matching timestamp alone cannot establish the instrument or bar length.
    for meta in (None, {"symbol": "^N225"}, {"dataGranularity": "1h"},
                 {"symbol": "^GSPC", "dataGranularity": "60m"},
                 {"symbol": "^N225", "dataGranularity": "1d"}):
        bars = hourly()
        bars["meta"] = meta
        for session in dates[1:]:
            assert drivers.hourly_session_close(bars, "NKY", session.date(), clock) is None


def test_cftc_weekly_tail_drops_buffer_and_never_carries_a_stopped_spot(monkeypatch):
    last = NOW.date()
    dates = list(pd.date_range(end=last, periods=165, freq="W-WED").date)
    dates.insert(-1, last - timedelta(days=2))
    rows = []
    for i, d in enumerate(dates):
        for _, code, *_ in drivers.CFTC_FX:
            # First eight and the extra Monday lie below the final USD
            # observation. None belongs in the trailing weekly rank.
            long = 2 if i < 8 or d == dates[-2] else int(d == last)
            rows.append(dict(cftc_contract_market_code=code, report_date_as_yyyy_mm_dd=str(d),
                             lev_money_positions_long=long, lev_money_positions_short=0,
                             asset_mgr_positions_long=0, asset_mgr_positions_short=long))
    prices = pd.Series(1., index=dates)
    monkeypatch.setattr(drivers, "NOW", NOW)
    monkeypatch.setattr(drivers, "get", lambda *a, **kw: json.dumps(rows))
    monkeypatch.setattr(drivers, "yahoo", lambda sym: prices)
    px = {k: prices for _, _, _, k, _ in drivers.CFTC_FX if k}
    out = drivers.cftc_usd(px)
    assert out["lev"]["pct_3y"] == round(100/157)
    assert out["am"]["pct_3y"] == 100
    assert out["lev"]["as_of"] == str(last)
    px["USDJPY"] = prices.iloc[:-1]
    with pytest.raises(ValueError, match="incomplete"):
        drivers.cftc_usd(px)


def test_flat_spread_has_no_against_rates_tag():
    rates = [{"chg_1m": 0., "usd_1m": 1., "ccy": "EUR"}]
    assert drivers.regime({"rates": rates})["bits"] == []
