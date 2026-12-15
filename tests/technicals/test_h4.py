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
