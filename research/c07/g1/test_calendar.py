"""Synthetic endpoint and sparse-source controls for G1-12."""
import numpy as np
import pandas as pd
import pytest

from technicals import h4, h4_calendar as year

SEED = 20261217
NY = "America/New_York"
DAY = pd.Timestamp(str(SEED))
HOUR = pd.Timedelta(hours=1)


def tape(index, values=None):
    if values is None:
        values = np.arange(1., len(index) + 1)
    return pd.DataFrame({k: values for k in ("open", "high", "low", "close")}, index=index.tz_convert("UTC"))


def test_gap_at_expected_anchor_is_not_replaced_with_previous_day():
    days = pd.bdate_range(DAY - pd.Timedelta(days=390), DAY)
    hours = tape((days + 16*HOUR).tz_localize(NY))
    cut = hours.index[-1] + HOUR
    bars = h4.four_hour(hours, cut, fx=True)
    result = year.compare("EURUSD", "EURUSD=X", hours, bars, None)
    assert result["start"] == str((DAY - pd.DateOffset(years=1)).date())
    assert result["direction"] == "bull" and result["disagrees"] is None
    without = hours.drop(pd.Timestamp(result["start_utc"]) - HOUR)
    missing = year.compare("EURUSD", "EURUSD=X", without, bars, None)
    assert "direction" not in missing and "start" not in missing
    assert missing["observed"] == result["observed"] - 1
    # Keep a partial terminal bar. Its last available quote must not stand
    # in for a missing, already-due local close.
    partial = tape(hours.index[:-1].append(pd.DatetimeIndex([hours.index[-1] - HOUR])))
    masked = year.compare("EURUSD", "EURUSD=X", partial, h4.four_hour(partial, cut, fx=True), None)
    assert masked["missing"] == "end closing hour absent" and "direction" not in masked


@pytest.mark.parametrize("end", [DAY, DAY - pd.Timedelta(days=2)])
def test_source_hours_stop_at_last_completed_grid_bar(monkeypatch, end):
    cut = end.tz_localize(NY) + 20 * HOUR
    dates = pd.date_range(end=cut, periods=24 * 460, freq="h")
    hours = tape(dates)
    closed = h4.four_hour(hours, cut, fx=True)
    # Force disagreement without editing the published study definition.
    hours.loc[closed.index[-1513] - HOUR, "close"] *= 100
    hours.loc[closed.index[-1]:, "close"] = 0.5  # in-progress / next bar
    monkeypatch.setattr(h4, "hourly", lambda symbol: (hours, cut, symbol))
    row = h4.one({"id": "EURUSD", "group": "FX G10"}, cut.tz_convert("UTC"))
    check = row["calendar_year"]
    assert check["fixed_start_utc"] == closed.index[-1513].isoformat()
    assert check["fixed_days"] == (end.date() - closed.index[-1513].tz_convert(NY).date()).days
    assert check["fixed"] == "bear" and check["direction"] == "bull" and check["disagrees"]
    assert "momentum12" in row["bear_studies"] and check["observed"] == check["scheduled"]
    assert pd.Timestamp(check["start_utc"]).tz_convert(NY).hour == 17


def test_exchange_holiday_and_short_candle():
    cal = year._schedule("XNYS", DAY.year)
    closed = pd.date_range(DAY - pd.Timedelta(days=700), DAY - pd.Timedelta(days=365))
    target = next(d for d in closed if d.weekday() < 5 and d not in cal.index
                  and d + pd.DateOffset(years=1) in cal.index)
    end = target + pd.DateOffset(years=1)
    start = cal.loc[:target].index[-1]
    # Offset hourly candle can straddle the closing bell. The following
    # quote must not replace it, even if it has the opposite sign.
    stamps = pd.DatetimeIndex([cal[start] - HOUR/2, cal[start] + HOUR, cal[end] - HOUR/2])
    hours = tape(stamps, [1., 9., 1.])
    bars = h4.four_hour(hours, cal[end] + 6 * HOUR)
    out = year.compare("SPX", "^GSPC", hours, bars, None)
    assert out["start"] == str(start.date()) and out["end"] == str(end.date())
    assert out["days"] == (end - start).days > 365
    assert out["direction"] == "neutral" and out["observed"] == 2
    assert out["scheduled"] == len(cal.loc[start:end])


def test_trading_day_roll_and_calendar_mask():
    # Monday's first completed bar begins on Sunday evening in New York.
    monday = DAY + pd.offsets.Week(weekday=0)
    start = monday - pd.DateOffset(years=1)
    prev = pd.offsets.BDay().rollback(start)
    stamps = pd.DatetimeIndex([prev + 16*HOUR, monday - 5*HOUR]).tz_localize(NY)
    hours = tape(stamps)
    bars = h4.four_hour(hours, hours.index[-1] + 2*HOUR, fx=True)
    y = year.compare("EURUSD", "EURUSD=X", hours, bars, None)
    assert y["end"] == str(monday.date()) and y["start"] == str(prev.date())
    assert "direction" not in year.compare("unknown", "^?", hours, bars, None)
