"""Build inputs for the frozen study. No public output from this module."""
import pandas as pd
from scripts.freshness import is_session
from .desk_clock import ice_weekly_close


def friday(s):
    # Last trade within each labelled week. No previous-week carry.
    return s.sort_index().dropna().resample('W-FRI').last()


def weekly_panel(weekly, quotes, markets, mof):
    w = weekly.rename(columns={'total':'flow'}).copy()
    for pair, q in quotes.items():
        w[pair] = friday(q)
    for symbol in ['DXY','SPX','VIX']:
        w[symbol] = (ice_weekly_close if symbol=='DXY' else friday)(markets[symbol])
    us, eu, jp = (friday(markets[k]) for k in ['ust2y','ecb2y','jgb2y'])
    w['spread'] = (us - (eu + jp) / 2) * 100
    w['MOF'] = mof / w.USDJPY
    return w


def monthly_panel(daily, tic, eligibility=None):
    """Only include known class days. Conservative 1 UK business day report lag.

    The inputs are latest histories, not timestamped vintages. To avoid masking a
    day based on a later event in its week, eligibility contains the daily sums
    before the complete-class-week screen and stops at its own cutoff.
    """
    t = tic[['release_date','first_usd_bn']].rename(columns={'release_date':'released','first_usd_bn':'TIC'})
    t = t.loc[t.released.notna()].copy()
    first = daily.index[0].to_period('M').start_time + pd.offsets.MonthEnd(2)
    last = daily.index[-1].to_period('M').start_time - pd.Timedelta(days=1)
    periods = pd.date_range(first, last, freq='ME')
    result = t.reindex(periods)
    available = daily.total if eligibility is None else eligibility
    for month in periods:
        left = month.replace(day=1)
        actual = daily.total.loc[left:month]
        if len(actual) and actual.notna().all():
            result.loc[month,'flow_actual'] = actual.sum()
        for field, end in [('flow15',month.replace(day=15)), ('flow',month)]:
            # Use only days whose next UK report session has completed by end.
            while not is_session('XLON', end.date()):
                end -= pd.Timedelta(days=1)
            part = available.loc[left:end - pd.Timedelta(days=1)]
            if len(part) and part.notna().all():
                result.loc[month,field] = part.sum()
    return result
