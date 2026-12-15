"""Integer Treasury spread bandwidth ties and Brent's underlying exchange."""
import numpy as np
import pandas as pd
import pytest

from technicals import data, feeds, signals


@pytest.mark.parametrize("tf,n", [("D", 250), ("W", 52)])
def test_bp_bandwidth_ranks_ties_causally(tf, n):
    # A rotating twenty-bar cycle has identical exact bandwidth in every window.
    rng = np.random.default_rng(20261215)
    idx = pd.bdate_range(end=str(20261215), periods=n + 30)
    values = np.resize(rng.integers(-20, 100, 20), len(idx)).astype(float)
    frame = pd.DataFrame({"close": values + np.spacing(values)}, index=idx)
    frame.attrs.update(asset="US2Y10Y", asset_class="Rates")
    result = signals.compute(frame, tf)[0].bb_pct
    assert result.dropna().nunique() == 1 and result.iloc[-1] == pytest.approx(50 + 50 / n)
    frame.iloc[-1] += .5
    revised = signals.compute(frame, tf)[0].bb_pct
    pd.testing.assert_series_equal(result.iloc[:-1], revised.iloc[:-1])
    assert revised.iloc[-1] in (100 / n, 100)
    frame["close"] = np.resize([-1., 1.], len(frame))
    assert signals.compute(frame, tf)[0].bb_pct.isna().all()


def test_brent_is_a_cme_group_financial_future():
    assert feeds.FUTURES["BRENT"] == "BZ=F"
    assert data.WEEK_CALENDARS["BRENT"] == data.WEEK_CALENDARS["WTI"] == "CMES"
    assert data.WEEK_CALENDARS["DXY"] == "ICE"
