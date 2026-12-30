"""ISM manufacturing survey, published calendar evidence and timed quotations."""
import csv
import json
import numpy as np
import pandas as pd
from common import CHECK, US_END, dxy_hourly, hourly
from sources import BASE, CACHE, NY, TABLES, previous, fetch, read_git
from t8_bars import spx, us10y

FUTURE = pd.Timestamp('2027-01-05')
STAMP = 'supabase/migrations/051_ism_jan_2027.sql'
TV = ('https://raw.githubusercontent.com/worrawoot-git/economic-calendar/'
      'a42ff7517214fac796e5dc35672e3e4e383b0ead/data.json')
SURVEY = ['Miss', 'Ordinary', 'Beat', 'Warm-up', 'All']
ASSETS = ['2y', '10y', 'DXY', 'SPX']
UNIT = {a: 'bp' if a.endswith('y') else '%' for a in ASSETS}


def write(frame, key):
    frame.to_csv(TABLES / f't7_{key}.csv', index=False, float_format='%.9g')


def schedule():
    # Read only the dated ISM calendar quotation in the four comment lines.
    excerpt = read_git(BASE, STAMP).decode().splitlines()[:4]
    assert all(s.startswith('-- ') for s in excerpt)
    assert 'Tuesday 5 January, 10:00 New York (22 Dec 2026)' in excerpt[0]
    assert 'January | Tuesday, Jan. 5*' in excerpt[1] and 'holiday schedule' in excerpt[2]
    archive = fetch('tv_current.json', TV,
                    '84a7d022dcef0d474c2060975f0f416425dc1ad0a8ea31d64acdfd9a8c666e30')
    raw = json.loads(archive.read_text())
    rows = []
    for e in raw['events']:
        if e['title'] != 'ISM Manufacturing PMI' or e['country'] != 'US' or e['period'] != 'Dec. 2026':
            continue
        stamp = pd.Timestamp(e['date']).tz_convert(NY)
        assert e['source'] == 'Institute for Supply Management' and e['actual'] is None
        selected = stamp.tz_localize(None).normalize() == FUTURE
        assert stamp.strftime('%H:%M') == '10:00'
        assert selected == (e['id']=='1001701202004') == (e['forecast'] is not None)
        rows.append(dict(archive_utc=pd.Timestamp(raw['fetched'], unit='s', tz='UTC'),
                         date_ny=stamp, period=e['period'], id=e['id'], selected=selected,
                         calendar_url=TV, calendar_transcription=f'https://github.com/mayank201181/'
                         f'Claudemacrotrades/blob/{BASE}/{STAMP}#L1-L4'))
    assert len(rows)==2 and sum(r['selected'] for r in rows)==1
    write(pd.DataFrame(rows), 'schedule')


def calendar():
    schedule()
    with previous('ff.csv','t05_sources').open() as f:
        rows = [(r[0],float(r[4]),float(r[5])) for r in csv.reader(f)
                if r[1]=='USD' and r[3]=='ISM Manufacturing PMI']
    cal = pd.DataFrame(rows, columns=['utc','actual','forecast'])
    when = pd.to_datetime(cal.pop('utc'), utc=True).dt.tz_convert(NY)
    cal.index = pd.DatetimeIndex(when.dt.tz_localize(None).dt.normalize(), name='release')
    assert cal.index.to_period('M').equals(pd.period_range('2007-01','2026-12',freq='M'))
    cal.insert(0, 'time_NY', when.dt.strftime('%H:%M').to_numpy())
    assert cal.index[cal.time_NY.ne('10:00')].tolist()==[pd.Timestamp('2015-08-03')]
    assert cal.loc['2015-08-03','time_NY']=='09:45'
    cal['error'] = (cal.actual-cal.forecast).round(6)
    cal['prior_n'] = np.arange(len(cal))
    cal['prior_sd'] = cal.error.shift().expanding(2).std(ddof=1)
    z = cal['z'] = cal.error / cal.prior_sd
    cal['group'] = np.select([z<=-1,z>=1,z.isna()], ['Miss','Beat','Warm-up'], default='Ordinary')
    cal['early_Jan'] = (cal.index.month==1)&(cal.index.day<=8)
    assert (cal.early_Jan==(cal.index.month==1)).all()
    assert cal.loc[cal.early_Jan].index.day.min()==2 and cal.loc[cal.early_Jan].index.day.max()==5
    assert cal.group.value_counts().to_dict()=={'Ordinary':176,'Miss':25,'Beat':37,'Warm-up':2}
    assert cal.loc[cal.early_Jan,'group'].value_counts().to_dict()=={
        'Ordinary':13,'Miss':5,'Beat':1,'Warm-up':1}
    write(cal.reset_index(), 'calendar')
    return cal


def receipts():
    names = ['ff.csv','tv_current.json','h15.zip','tsy2026.csv','dxy_ref0.csv','dxy_ref4.csv',
             'AFRP_DXY_1h.csv','DX-Y.NYB_1d_1996-01-01.json','DX-Y.NYB_1h_2025-01-01.json',
             '^GSPC_1d_1996-01-01.json','^GSPC_5m_2026-10-29.json','^TNX_5m_2026-10-29.json',
             't8_historical_data_INDEX_SPX_5_mins_201906-202207.csv',
             't8_historical_data_SPX_5_mins_202207-202507.csv','t8_intraday.csv',
             't8_FUENTES_DATOS.txt','t8_US10Y_1h.csv']
    write(pd.DataFrame([json.loads((CACHE/(f+'.meta')).read_text()) for f in names]), 'sources')


def tapes(asset):
    # Each source is internally consistent within a pre → end path. Interval
    # timestamps in the underlying files mark the start of the quoted bar.
    if asset=='SPX':
        yield 'SPX cash 5m', spx().round(2), 5, None
    elif asset=='DXY':
        yield 'DX-Y.NYB 1h', dxy_hourly().round(3), 60, None
    elif asset=='10y':
        yield 'TradingView US10Y 1h', us10y(), 60, 17
        yield '^TNX 5m', hourly('^TNX','5m','2026-10-29').close.round(3), 5, 15


def quotes(asset, daily, paths):
    """Require every bar from just before release to 11. Never splice yield levels."""
    assert daily.reindex(CHECK[:3]).notna().all() and US_END==daily.index[-1]
    x = paths
    audit = []
    for day in CHECK:
        audit.append(dict(asset=asset, source='daily', day=day, last=daily.index[-1].date(),
                          rows=int(day in daily.index), valid=int(pd.notna(daily.get(day))),
                          close=daily.get(day)))
    for key in ['pre10','at11','timed_close','timed_next']:
        x[key] = np.nan
    x['tape'] = ''
    x['end_clock'] = ''
    for name, tape, minutes, close_hour in tapes(asset):
        assert tape.index.is_unique and tape.index.is_monotonic_increasing
        def mark(days, hour):
            t = (pd.DatetimeIndex(days)+pd.Timedelta(hours=hour,minutes=-minutes)).tz_localize(NY)
            return pd.Series(tape.reindex(t).to_numpy(),index=x.index)
        stamps = (x.index+pd.Timedelta(hours=10)).tz_localize(NY)
        bars = pd.DataFrame({offset:tape.reindex(stamps+pd.Timedelta(minutes=offset)).to_numpy()
                             for offset in range(-minutes,60,minutes)}, index=x.index)
        ok = bars.notna().all(axis=1) & x.time_NY.eq('10:00')
        assert x.loc[ok,'tape'].eq('').all()
        x.loc[ok,'pre10'] = bars.loc[ok,-minutes]
        x.loc[ok,'at11'] = bars.loc[ok,60-minutes]
        x.loc[ok,'tape'] = name
        if close_hour is not None:
            end, nxt = mark(x.index,close_hour), mark(x.next_date,close_hour)
            x.loc[ok,'end_clock'] = f'{close_hour}:00 New York'
        else:
            end, nxt = x.close, x.next_close
            x.loc[ok,'end_clock'] = 'Daily index close'
        x.loc[ok,'timed_close'] = end[ok]
        # A missing intervening end also invalidates the next-close path.
        x.loc[ok,'timed_next'] = nxt[ok & end.notna()]
        for day in CHECK:
            q=tape[tape.index.tz_localize(None).normalize()==day]
            def sample(h):
                return q.get((day+pd.Timedelta(hours=h,minutes=-minutes)).tz_localize(NY))
            audit.append(dict(asset=asset, source=name, day=day, last=tape.last_valid_index().isoformat(),
                              rows=len(q), valid=q.count(), pre10=sample(10), at11=sample(11)))
    assert x.pre10.count()=={'2y':0,'10y':95,'SPX':80,'DXY':32}[asset]
    assert x.pre10.notna().equals(x.at11.notna())
    if asset=='10y':
        assert x.timed_close.count()==92 and x.timed_next.count()==89
    if asset=='DXY':
        assert pd.isna(x.at[pd.Timestamp('2026-02-02'),'pre10'])
    return audit
