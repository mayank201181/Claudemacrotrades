"""Release-gated CFTC leveraged-fund USD exposure in C12 and IMM conventions."""
from zipfile import ZipFile

import numpy as np
import pandas as pd

from sources import CACHE, C12, END, OUTPUT
from common import price
import tff  # C12, pinned by sources.py

# Foreign units. Validate from all report archives, never add unscaled contract counts.
G10 = dict(EURUSD=125000, USDJPY=12500000, GBPUSD=62500, USDCHF=125000,
           USDCAD=100000, AUDUSD=100000, NZDUSD=100000)
FACE = G10 | dict(USDMXN=500000, USDBRL=100000, USDZAR=500000)
LAST = pd.Timestamp('2026-12-16')
FIRST = pd.Timestamp(tff.FIRST)


def counts(reports):
    """Keep observations including the older C12 history first published in Dec 2010."""
    by_code = {g.contract.iat[0]: a for a, g in reports[reports.asset.isin(FACE)].groupby('asset')}
    assert len(by_code) == len(FACE)
    fields = ['As_of_Date_In_Form_YYMMDD', 'CFTC_Contract_Market_Code', 'Contract_Units',
              'Lev_Money_Positions_Long_All', 'Lev_Money_Positions_Short_All', 'FutOnly_or_Combined']
    frames = []
    for path in [CACHE / 'back.zip', *sorted(CACHE.glob('tff????.zip'))]:
        with ZipFile(path) as archive:
            member, = archive.namelist()
            with archive.open(member) as handle:
                a = pd.read_csv(handle, usecols=fields, encoding='latin1', dtype=str)
        a['asset'] = a.CFTC_Contract_Market_Code.str.strip().map(by_code)
        a = a.dropna(subset=['asset']).copy()
        a['date'] = pd.to_datetime(a.As_of_Date_In_Form_YYMMDD.str.strip().str.zfill(6), format='%y%m%d')
        a = a.loc[(a.date < FIRST if path.name == 'back.zip' else a.date.between(FIRST, LAST))]
        assert a.FutOnly_or_Combined.str.strip().eq('FutOnly').all()
        for asset, g in a.groupby('asset'):
            ccy = asset.replace('USD', '')
            assert g.Contract_Units.str.strip().eq(f'(CONTRACTS OF {ccy} {FACE[asset]:,})').all()
        a['net'] = (a.Lev_Money_Positions_Long_All.map(tff.integer)
                    - a.Lev_Money_Positions_Short_All.map(tff.integer))
        frames.append(a[['date', 'asset', 'net']])
    net = pd.concat(frames).pivot(index='date', columns='asset', values='net').sort_index()
    assert net.index.max() == LAST
    for asset in FACE:
        dates = reports.loc[reports.asset.eq(asset)].set_index('report')
        assert net.loc[dates.index, asset].eq(dates.net).all()
    return net


def ranked(series, released, asof):
    """Use the latest public report, requiring complete current legs and ≥52 usable reports."""
    x = series.loc[released.le(asof)]
    d = x.index[-1]
    x = x.loc[x.index > d - pd.DateOffset(years=3)]
    if d == LAST:
        # Wednesday supersedes Monday for a once-weekly rank only after Friday's release.
        x = x.drop(pd.Timestamp('2026-12-14'))
    n = x.count()
    rank = tff.percentile(x.dropna().tolist()) if pd.notna(x.iloc[-1]) else None
    return d, released.at[d], x.iloc[-1], rank, n


def exposure(cuts):
    r = pd.read_csv(OUTPUT / 'positions.csv', dtype={'contract': str}, parse_dates=['report', 'released'])
    net = counts(r)
    spots = pd.DataFrame({a: price(a) for a in FACE}).reindex(net.index)
    usd = spots.copy()
    for a in FACE:
        if a.startswith('USD'):
            usd[a] = 1 / spots[a]
    legs = -net * pd.Series(FACE) * usd / 1e9
    g10 = legs[list(G10)].sum(axis=1, min_count=7)
    ten = legs.sum(axis=1, min_count=10)
    sched = pd.read_csv(C12 / 'tff_calendar.csv', parse_dates=['position_date', 'usable_ny', 'updated'])
    dates = sched.set_index('position_date')
    released = dates.usable_ny.reindex(net.index)
    released.loc[net.index < FIRST] = pd.Timestamp(tff.BACKFILL)
    released.loc[LAST] = r.loc[(r.asset.eq('EURUSD') & r.report.eq(LAST)), 'released'].item()
    assert released.notna().all() and released.max() <= END
    assert released.gt(released.index).all()
    # MXN was among the series corrected on 3 April 2019.
    all_released = released.copy()
    all_released.loc['2019-03-26'] = dates.at[pd.Timestamp('2019-03-26'), 'updated']
    assert all_released.loc['2019-03-26'] == pd.Timestamp('2019-04-03')
    ice = r.loc[r.asset.eq('DXY')].sort_values('released')
    rows = []
    for event, pre in cuts.items():
        d, post, broad, broad_rank, n = ranked(g10, released, pre)
        d2, post2, total, total_rank, n2 = ranked(ten, all_released, pre)
        px = ice.loc[ice.released.le(pre)].iloc[-1]
        assert max(post, post2, px.released) <= pre <= END
        rows.append(dict(event=event, fx_cut=pre, g10_report=d, g10_release=post, g10_bn=broad,
                         g10_rank=broad_rank, g10_n=n, ten_report=d2, ten_release=post2, ten_bn=total,
                         ten_rank=total_rank, ten_n=n2, ice_report=px.report, ice_release=px.released,
                         ice_contracts=px.net, ice_rank=px.pctile, ice_n=px.rank_n))
    result = pd.DataFrame(rows).set_index('event')
    assert result[['ice_rank', 'g10_rank']].notna().all().all()
    assert (result.fx_cut < result.index).all()
    last = result.iloc[-1]
    assert last.g10_report == last.ice_report == last.ten_report == LAST
    assert np.isclose(last.g10_bn, legs.loc[LAST, list(G10)].sum())
    current = r.loc[(r.report.eq(LAST)) & r.asset.isin(FACE)].set_index('asset')
    current = current.loc[list(FACE), ['contract', 'report', 'released', 'net', 'pctile']]
    current['usd_bn'] = legs.loc[LAST]
    current['units'] = pd.Series(FACE)
    return result, current
