"""Only synthetic observations. No network calls or raw vendor history."""
import pandas as pd
import pytest

from flows.desk_clock import completed_dxy, ice_weekly_close


def test_ice_thursday_only_on_scheduled_holiday():
    dates = pd.to_datetime(['2024-03-28', '2025-04-17', '2025-07-03', '2026-06-18', '2026-07-02'])
    chart = ice_weekly_close(pd.Series([1., 2., 3., 4., 5.], index=dates))
    assert chart.loc['2024-03-29'] == 1. and chart.loc['2025-04-18'] == 2.
    assert chart.loc[['2025-07-04', '2026-06-19', '2026-07-03']].isna().all()


@pytest.mark.parametrize('fri', ['2021-04-02', '2023-04-07', '2026-04-03'])
def test_usdx_traded_on_selected_good_fridays(fri):
    dates = pd.date_range(end=fri, periods=2)
    s = pd.Series([1., 2.], index=dates)
    assert pd.isna(ice_weekly_close(s.iloc[:1]).loc[fri])
    assert ice_weekly_close(s).loc[fri] == 2.


@pytest.mark.parametrize('date,cut', [('2026-06-12', 21), ('2026-12-11', 22)])
def test_dxy_completed_clock_and_symbol(date, cut):
    dates = pd.date_range(end=date, periods=2)
    s = pd.Series([1., 2.], index=dates)
    edge = pd.Timestamp(date, tz='UTC') + pd.Timedelta(hours=cut)
    assert completed_dxy(s, edge - pd.Timedelta(seconds=1)).iloc[-1] == 1.
    assert completed_dxy(s, edge).iloc[-1] == 2.
    with pytest.raises(ValueError, match='DX-Y.NYB'):
        completed_dxy(s, edge, {'symbol':'DX=F'})
