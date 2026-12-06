"""Quiet Yahoo hours on onshore Asia/EM pairs are carried flat so the 17:00 NY roll can complete (6 Dec 2026)."""
import numpy as np
import pandas as pd

from technicals.feeds import OHLC, QUIET_HOURS, fill_quiet_hours


def frame(values):
    idx = pd.date_range("2026-12-03T22:00Z", periods=len(values), freq="h")
    return pd.DataFrame({k: values for k in OHLC}, index=idx, dtype=float)


def test_quiet_hours_carry_previous_close_within_limit():
    vals = [1.0, np.nan, np.nan, 2.0] + [np.nan] * (QUIET_HOURS + 2)
    out = fill_quiet_hours(frame(vals))
    assert list(out.close.iloc[:4]) == [1.0, 1.0, 1.0, 2.0]
    assert out.close.iloc[4:4 + QUIET_HOURS].eq(2.0).all()
    assert out.close.iloc[4 + QUIET_HOURS:].isna().all()
    assert (out.high == out.low).iloc[1:3].all()


def test_leading_quiet_hours_and_off_hour_rows_stay_empty():
    f = frame([np.nan, 1.0, np.nan])
    f.loc[f.index[-1] + pd.Timedelta(minutes=59)] = [np.nan] * 4
    out = fill_quiet_hours(f)
    assert np.isnan(out.close.iloc[0]) and out.close.iloc[2] == 1.0 and np.isnan(out.close.iloc[-1])
