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
    stamps = pd.DatetimeIndex([prev + 16*HOUR, monday - 4*HOUR]).tz_localize(NY)
    hours = tape(stamps)
    bars = h4.four_hour(hours, hours.index[-1] + 2*HOUR, fx=True)
    y = year.compare("EURUSD", "EURUSD=X", hours, bars, None)
    assert y["end"] == str(monday.date()) and y["start"] == str(prev.date())
    assert "direction" not in year.compare("unknown", "^?", hours, bars, None)


@pytest.mark.parametrize("asset,zone,regular,short", [
    ("ASX200", "Australia/Sydney", 16, 14), ("VIX", NY, 16, 13)])
def test_final_print_after_continuous_trading(asset, zone, regular, short):
    for day, hour in [(DAY, regular), (DAY.replace(day=24), short)]:
        close = day.tz_localize(zone).replace(hour=hour, minute=21 if asset == "ASX200" and hour == short else 0)
        anchor = close - pd.DateOffset(years=1)
        times = pd.DatetimeIndex([anchor.floor("h")-HOUR, anchor, close.floor("h")-HOUR, close])
        hours = tape(times, [1., 3., 4., 2.])
        cut = hours.index[-1] + 5*HOUR
        def check(data):
            return year.compare(asset, h4.ticker(asset), data, h4.four_hour(data, cut), None, cut)
        assert check(hours)["direction"] == "bear"
        assert check(hours.drop(anchor))["missing"] == "no closing hour"
        assert check(hours.drop(close))["blocked"]


@pytest.mark.parametrize("hour", [13,17])
def test_heartbeat_cannot_fill_missing_or_ambiguous_fx_inputs(monkeypatch, hour):
    from technicals.h4_digest import matched, render
    cut = DAY.tz_localize(NY).replace(hour=hour).tz_convert("UTC")
    hours = tape(pd.date_range(end=cut-HOUR, periods=24*460, freq="h"))
    duplicate = hours.iloc[[-1]] * 2
    for bad in (hours.iloc[:-4], hours.iloc[:-3], pd.concat([hours, duplicate]), hours.iloc[::-1]):
        monkeypatch.setattr(h4, "hourly", lambda sym: (bad, cut, sym))
        row = h4.one({"id":"EURUSD", "group":"FX G10"}, cut)
        assert row["current"] and row["calendar_year"]["blocked"]
        assert "direction" not in row["calendar_year"] and not row["confluence"]["without_family"]
        assert not matched({"EURUSD":row})
        assert "4H not current: EURUSD" in render({"assets":{"EURUSD":row}}, {})
    if hour == 17:
        friday = cut + pd.offsets.Week(weekday=4)
        hours = tape(hours.index + (friday-cut))
        bars = h4.four_hour(hours, friday, fx=True)
        assert year.compare("EURUSD", "EURUSD=X", hours, bars, None, friday+49*HOUR)["direction"]
