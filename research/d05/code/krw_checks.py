"""USDKRW sensitivity to reference time. Only historical samples with observed endpoints.

The ECB cross is sampled on the H.10 dates here. holiday_checks.csv separately
uses the ECB calendar. The Seoul mid uses its own sessions and rolling means.
The public register gives dates without an exact timestamp. Use as a timing
diagnostic. No offshore forward, high/low or execution price is inferred.
"""
from pathlib import Path

import numpy as np
import pandas as pd

from common import states
from cpi_inputs import ktb2
from holiday_checks import ecb_cross, WORK


def onshore():
    cols = pd.read_csv(WORK / 'krwcols.csv').set_index('id')
    assert cols.loc['USDKRW', ['label', 'field']].tolist() == ['USDKRW Spot', '중간값']
    assert '서울외환' in cols.loc['USDKRW', 'source']
    raw = pd.read_csv(WORK / 'krw_historical.csv', parse_dates=['date'])
    x = raw[raw.series_id == 'USDKRW'].set_index('date').value
    assert x.index.is_monotonic_increasing and x.index.is_unique and (x > 0).all()
    assert len(x) == 4939 and x.index.min() == pd.Timestamp('2006-11-27')
    assert x.index.max() == pd.Timestamp('2026-12-01') and (x.index.weekday < 5).all()
    return x


def at_turn(ecb, seoul):
    p = pd.read_csv('code/holiday_paths.csv', parse_dates=['pre', 'to30_date', 'end'])
    p = p.loc[p.asset == 'USDKRW', ['dec_year', 'pre', 'to30_date', 'end', 'ma50', 'ma200',
                                    'to30_pct', 'move_pct']].copy()
    p = p.rename(columns={'end': 'jan1', 'move_pct': 'to_jan1_pct'})
    p['ecb_above_200'] = (p.pre.map(ecb) > p.pre.map(ecb.rolling(200).mean())).astype(int)
    for col, name in [('to30_date', 'to30'), ('jan1', 'to_jan1')]:
        p['ecb_'+name+'_pct'] = 100*(p[col].map(ecb) / p.pre.map(ecb) - 1)
    rows = []
    for year in range(2006, 2026):
        a = seoul.loc[:f'{year}-12-21']
        b = seoul.loc[:f'{year}-12-30']
        c = seoul.loc[f'{year+1}-01-01':f'{year+1}-01-31']
        assert a.index[-1].month == 12 and b.index[-1] > a.index[-1] and len(c) >= 10
        rows.append(dict(dec_year=year, seoul_pre=a.index[-1], seoul_to30_date=b.index[-1],
                         seoul_jan1=c.index[0], seoul_jan10=c.index[9],
                         seoul_above_200=int(a.iat[-1] > a.tail(200).mean()) if len(a) >= 200 else np.nan,
                         seoul_to30_pct=100*(b.iat[-1]/a.iat[-1]-1),
                         seoul_to_jan1_pct=100*(c.iat[0]/a.iat[-1]-1),
                         seoul_to_jan10_pct=100*(c.iat[9]/a.iat[-1]-1)))
    p = p.merge(pd.DataFrame(rows), on='dec_year', how='left', validate='1:1')
    d = p[p.ma200 == 0]
    assert len(d) == 13 and (d.ecb_above_200 == 0).all()
    assert d.ecb_to30_pct.notna().all() and d.ecb_to_jan1_pct.notna().all()
    assert d[d.ecb_to30_pct >= 0].dec_year.tolist() == [2006]
    assert d[d.ecb_to_jan1_pct >= 0].dec_year.tolist() == [2019, 2023]
    assert d[d.ma50 == 1].dec_year.tolist() == [2009, 2010, 2013]
    assert d[d.ma50 == 1].to30_pct.lt(0).all()
    local = p[p.seoul_above_200 == 0]
    assert len(local) == 9 and local.seoul_to30_pct.lt(0).all() and local.seoul_to_jan1_pct.lt(0).all()
    p.to_csv('code/krw_clocks.csv', index=False, float_format='%.10g', date_format='%Y-%m-%d')
    return d, local


def events(seoul):
    """Same surprise labels as the NY series. Each date here is a Seoul session."""
    out = []
    state = states('USDKRW', px=seoul, y2=ktb2(), local=True)
    for key, topic in [('exports_reactions', 'exports'), ('cpi_events', 'CPI')]:
        src = pd.read_csv(f'code/{key}.csv')
        src = src[src.asset == 'USDKRW'].rename(columns={'month': 'ref'})
        release = pd.DatetimeIndex(pd.to_datetime(src.release_utc, utc=True)).tz_convert('Asia/Seoul')
        assert release.hour.max() <= 12
        days = release.tz_localize(None).normalize()
        i = seoul.index.searchsorted(days)
        ok = i + 5 < len(seoul)
        assert src.ref[~ok].tolist() == ['2026-11']
        sample = src.loc[ok, ['ref', 'release_utc', 'timing', 'surprise', 'w', 'd0', 'd1', 'd5']]
        sample = sample.rename(columns={x: 'h10_'+x for x in ['w', 'd0', 'd1', 'd5']}).reset_index(drop=True)
        i, days = i[ok], days[ok]
        assert (days - seoul.index[i-1]).days.max() <= 7
        z = state.iloc[i-1].drop(columns=['level']).reset_index(drop=True)
        z = pd.concat([sample, z], axis=1)
        z.insert(0, 'event', topic)
        for h in [0, 1, 5]:
            z[f'date{h}'] = seoul.index[i+h]
            z[f'd{h}'] = 100*(seoul.to_numpy()[i+h] / seoul.to_numpy()[i-1] - 1)
        late = (z.date0 - days).dt.days.gt(7)
        long_gap = (z.date5 - z.date0).dt.days.gt(13)
        assert z.ref[late].tolist() == ['2017-09'] and z.ref[long_gap].tolist() == ['2025-09']
        z['excluded'] = np.select([late, long_gap], ['D0 delay >7 days', '+5 span >13 days'], '')
        z.loc[late, ['d0', 'd1', 'd5']] = np.nan
        z.loc[long_gap, 'd5'] = np.nan
        out.append(z)
    panel = pd.concat(out, ignore_index=True)
    panel.to_csv('code/krw_reactions.csv', index=False, float_format='%.10g', date_format='%Y-%m-%d')
    return panel


def publish():
    ecb = ecb_cross()
    seoul = onshore()
    krw, local = at_turn(ecb, seoul)
    panel = events(seoul)
    pos = panel[(panel.event == 'exports') & (panel.surprise > 0)].dropna(subset=['d5'])
    rise, fall = pos[pos.w > 0], pos[pos.w < 0]
    assert len(rise) == 40 and len(fall) == 50
    note = (f"On the same dates, the [ECB cross](code/krw_clocks.csv) also fell in 12/13 by 30 Dec "
            f"(median {krw.ecb_to30_pct.median():+.2f}%). Seoul spot mids fell in 9/9 on their own calendar "
            f"(median {local.seoul_to30_pct.median():+.2f}%, 2007–25 below their 200-day mean). The years overlap.")
    check = (f"The [Seoul mid check](code/krw_reactions.csv) gives {rise.d5.median():+.2f}% ({len(rise)}) "
             f"and {fall.d5.median():+.2f}% ({len(fall)}) respectively, from the local pre-release mark to "
             f"five sessions after D0, Jan 2012–Nov 2026 releases. Exact fixing time is unavailable.")
    Path('work/holiday/krw.md').write_text(note)
    Path('work/exports/krw.md').write_text(check)


if __name__ == '__main__':
    publish()
