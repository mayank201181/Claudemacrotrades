"""Only synthetic chart and origin histories. No fund data or cache access."""
import pandas as pd
import pytest

from flows import build, diagnostics
from scripts.freshness import is_session


DAY = pd.Timestamp(str(20261216))


def test_closed_friday_requires_the_prior_open_day():
    friday = next(d for d in pd.date_range(DAY, periods=52, freq="W-FRI") if not is_session("FX", d.date()))
    prior = friday - pd.Timedelta(days=1)
    assert is_session("FX", prior.date())
    obs = pd.Series([1., 2., 3.], index=pd.bdate_range(end=prior, periods=3))
    assert build.weekly_close(obs, True).at[friday] == 3.
    assert friday not in build.weekly_close(obs.iloc[:-1], True)
    assert build.weekly_close(obs.iloc[::-1], True).at[friday] == 3.


def test_rolling_start_preserves_fx_returns_and_dxy_index_without_filling_internal_holes():
    dates = pd.date_range(end=DAY, periods=10, freq="W-FRI")
    flows = pd.DataFrame({"Japan": range(len(dates))}, index=dates)
    px = pd.Series(range(100, 100+len(dates)), index=dates, dtype=float)
    old = build.statistics(flows, {"USDJPY": px, "DXY": px})
    new = px.iloc[3:].drop(dates[5])
    out = build.statistics(flows, {"USDJPY": new, "DXY": new}, old)
    for i, row in enumerate(out):
        assert row["dxy"] == (None if i==5 else old[i]["dxy"])
        expected = None if i in (5,6) else old[i]["series"]["Japan"]["fx_pct"]
        assert row["series"]["Japan"]["fx_pct"] == expected
    assert out[1]["series"]["Japan"]["fx_rank"] == 100
    # An unanchored index history cannot be spliced.
    with pytest.raises(diagnostics.Fault, match="history_lost"):
        build.statistics(flows, {"USDJPY": new, "DXY": new}, old[:2])
