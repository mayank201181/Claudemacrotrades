"""Synthetic checks only. The dated alignment report is produced by fx.py --audit."""
import numpy as np
import pandas as pd
import pytest

import fx


def candles(t):
    v = np.arange(len(t)) / 1000 + 1
    return pd.DataFrame(dict(open=v, high=v+.0004, low=v-.0003, close=v+.0002), index=t)


@pytest.mark.parametrize("sunday,utc", [("2026-03-08", 21), ("2026-11-01", 22)])
def test_sunday_roll_uses_new_york_dst(sunday, utc):
    times = pd.date_range(sunday + " 17:00", periods=25, freq="h", tz=fx.NY).tz_convert("UTC")
    assert times[0].hour == utc
    h = candles(times)
    d = fx.hourly(h, "EUR")
    assert list(d.index) == [pd.Timestamp(sunday) + fx.DAY]
    assert d.open.iloc[0] == h.open.iloc[0]
    assert d.high.iloc[0] == h.high.iloc[23]
    assert d.close.iloc[0] == h.close.iloc[23]
    assert d.age_hours.iloc[0] == 0


def test_oanda_date_is_end_of_interval():
    t = pd.to_datetime(["2026-01-04 22:00Z", "2026-07-06 21:00Z"])
    a = pd.DataFrame({"time": t.asi8 // 10**9})
    d = fx.ny_daily(a)
    assert d.index.strftime("%F").tolist() == ["2026-01-05", "2026-07-07"]
    with pytest.raises(ValueError, match="NY 17"):
        fx.ny_daily(a+3600)
    with pytest.raises(ValueError, match="Duplicate"):
        fx.ny_daily(pd.concat([a, a]))


def test_sparse_last_active_price_is_never_repeated_at_cut():
    t = pd.date_range("2026-02-02 04:00", periods=13, freq="h", tz=fx.NY).tz_convert("UTC")
    h = candles(t)
    h.iloc[-3] = 1.02  # A genuine change, then two copied flat hours.
    h.iloc[-2:] = 1.02
    assert fx.hourly(h, "KRW", local=True).empty
    d = fx.hourly(h, "IDR", local=True, stale=True)
    assert d.close.iloc[0] == 1.02
    assert d.age_hours.iloc[0] == 2
    assert d.active_hours.iloc[0] == 11
    one = fx.hourly(h.iloc[:1], "IDR", local=True, stale=True)
    assert one[["open", "high", "low"]].isna().all().all()
    assert one.close.iloc[0] == h.close.iloc[0]


def test_early_reopening_missing_hour_and_wick():
    m = pd.date_range("2001-01-07 18:00", periods=23, freq="h")
    h = candles(m)
    assert fx.bucket(h, minute=True).open.notna().all()
    assert fx.bucket(h, minute=False).open.isna().all()
    h = candles(pd.date_range("2001-01-07 17:00", periods=24, freq="h"))
    assert fx.bucket(h.drop(h.index[3])).high.isna().all()
    h.iloc[5, 1] = 1.2
    d = fx.bucket(h)
    assert pd.isna(d.high.iloc[0]) and pd.isna(d.low.iloc[0])
    assert d.close.iloc[0] == h.close.iloc[-1]


def test_calendar_fixes_and_missing_sessions():
    dates = pd.to_datetime(["2025-12-24", "2025-12-25", "2025-12-26", "2025-12-29",
                            "2025-12-31", "2026-01-01", "2026-01-02"])
    d = fx.in_scope(fx.mark(candles(dates), "OANDA NY17"))
    assert fx.gaps(d, "EUR").tolist() == [1, 0, 0, 1, 0]
    d.iloc[-1, d.columns.get_loc("quality")] = "proxy"
    assert fx.gaps(d, "EUR").iat[-1] == 1


def test_day_label_alias_uses_common_dates():
    dates = pd.bdate_range("2017-03-01", periods=50)
    ref = pd.Series(np.arange(50) / 100 + 1, index=dates)
    result = fx.alignment(ref.shift(), ref)
    assert result["n"] == 48
    assert result["closest"] == "previous" and result["median_abs_bp_previous"] == 0
    assert fx.alignment(ref.head(1), ref)["closest"] == "insufficient"
    assert fx.alignment(ref, ref)["closest"] == "same"


def test_universe_and_sign():
    assert len(set(fx.PAIRS)) == 21
    assert [fx.pair(c) for c in ("EUR", "JPY", "CNH", "AUD")] == [
        "EURUSD", "USDJPY", "USDCNH", "AUDUSD"]
