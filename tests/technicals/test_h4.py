"""Offline checks for the 4-hour frame (no network)."""
import numpy as np
import pandas as pd

from technicals import h4


def _hourly(n=24 * 400, start="2025-01-01 22:00"):
    idx = pd.date_range(start, periods=n, freq="1h", tz="UTC")
    idx = idx[idx.tz_convert("America/New_York").weekday < 5]
    rng = np.random.default_rng(7)
    c = 100 + np.cumsum(rng.normal(0, .2, len(idx)))
    return pd.DataFrame({"open": c, "high": c + .1, "low": c - .1, "close": c}, index=idx)


def test_grid_completed_bars_only():
    df = _hourly(48)
    now = df.index[-1] + pd.Timedelta(minutes=30)
    bars = h4.four_hour(df, now)
    ends_ny = bars.index.tz_convert("America/New_York")
    assert set(ends_ny.hour) <= {17, 21, 1, 5, 9, 13}
    assert (bars.index <= now).all()


def test_one_asset_price_free(monkeypatch):
    df = _hourly()
    last = df.index[-1]
    monkeypatch.setattr(h4, "hourly", lambda sym: (df, last, sym))
    row = h4.one({"id": "EURUSD", "group": "FX G10"}, last + pd.Timedelta(hours=1))
    c = row["confluence"]
    assert -100 <= c["strength"] <= 100 and c["available"] > 15
    assert {"fresh_s1", "fresh_s5", "bull_raw", "bear_raw"} <= set(c)
    assert row["trend"]["p"] in (-1, 0, 1) and row["current"]
    assert not {"open", "high", "low", "close"} & set(row)


def test_offset_candle_goes_to_the_bar_it_closes_in():
    # US index style candles at :30; the 12:30-13:30 New York candle must not sit in the 09:00-13:00 bar
    idx = pd.date_range("2026-12-14 09:30", "2026-12-14 15:30", freq="1h", tz="America/New_York").tz_convert("UTC")
    c = np.arange(len(idx), dtype=float) + 100
    df = pd.DataFrame({"open": c, "high": c, "low": c, "close": c}, index=idx)
    now = pd.Timestamp("2026-12-14 13:12", tz="America/New_York").tz_convert("UTC")
    bars = h4.four_hour(df, now)
    nine = bars.loc[pd.Timestamp("2026-12-14 13:00", tz="America/New_York").tz_convert("UTC")]
    assert nine.close == 102  # 11:30-12:30 candle is the last one in the 09-13 bar
    assert len(bars) == 1


def test_stopped_feed_is_not_current():
    now = pd.Timestamp("2026-12-16 08:00", tz="UTC")  # Wednesday
    old = now - pd.Timedelta(days=3)
    assert not h4.is_current("fx", now, old, old - pd.Timedelta(hours=1))
    assert h4.is_current("fx", now, now - pd.Timedelta(minutes=20), now - pd.Timedelta(hours=1))
    sat = pd.Timestamp("2026-12-19 12:00", tz="UTC")
    fri_close = pd.Timestamp("2026-12-18 16:55", tz="America/New_York").tz_convert("UTC")
    assert h4.is_current("fx", sat, fri_close, fri_close - pd.Timedelta(hours=1))
    assert not h4.is_current("fx", sat, fri_close - pd.Timedelta(days=2), fri_close - pd.Timedelta(days=2, hours=1))
