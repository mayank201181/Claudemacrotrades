"""D11.5 survey vintages and release-day prices. See t05_sources.csv for receipts."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re

import numpy as np
import pandas as pd
import requests

from sources import CODE, WORK, CACHE, END, NY, PINS, read_git

DIR = WORK / 't05'
DIR.mkdir(exist_ok=True, parents=True)
DAY = pd.Timedelta(days=1)
GROUPS = ['Strong', 'Ordinary', 'All']
HOLIDAYS = ['Before Christmas', 'After Christmas / before New Year', 'After New Year']


def export(frame, key):
    frame.to_csv(CODE / f't05_{key}.csv', index=False, float_format='%.11g',
                 date_format='%Y-%m-%d', lineterminator='\n')


def read(name):
    """Only enumerated, hash-checked public inputs. Pinned research is read as a Git object."""
    sources = pd.read_csv(CODE / 't05_sources.csv').set_index('file', verify_integrity=True)
    pin = sources.loc[name]
    if pin.url.startswith('git:'):
        _, oid, file = pin.url.split(':')
        assert oid == PINS['d10'] and file.startswith('research/d10/code/t02_')
        blob = read_git(oid, file)
    else:
        assert Path(name).name == name
        assert re.match(r'https://raw\.githubusercontent\.com/[^/]+/[^/]+/[a-f0-9]{40}/', pin.url)
        path = DIR / name
        if name == 'ff.csv' and (WORK / 't09' / name).exists():
            path = WORK / 't09' / name
        if not path.exists():
            r = requests.get(pin.url, timeout=90, allow_redirects=False)
            r.raise_for_status()
            assert sha256(r.content).hexdigest() == pin.sha256
            path.write_bytes(r.content)
        blob = path.read_bytes()
    assert sha256(blob).hexdigest() == pin.sha256, name
    return blob


def claims():
    names = ['when','ccy','impact','series','actual','survey','previous']
    ff = pd.read_csv(BytesIO(read('ff.csv')), names=names, low_memory=False)
    ff = ff[(ff.ccy == 'USD') & (ff.series == 'Unemployment Claims')].copy()
    stamp = pd.to_datetime(ff.when, utc=True).dt.tz_convert(NY)
    ff['event'] = stamp.dt.tz_localize(None).dt.normalize()
    ff['clock_ET'] = stamp.dt.strftime('%H:%M')
    ff['source'] = 'ff.csv'
    assert ff.event.min() == pd.Timestamp('2007-01-04')
    assert ff.event.max() == pd.Timestamp('2026-12-03')
    assert ff.loc[ff.survey.isna(), 'event'].tolist() == [pd.Timestamp('2025-11-18')]
    for col in ['actual','survey']:
        assert ff[col].dropna().str.fullmatch(r'\d+K').all()
        ff[col] = ff[col].str.rstrip('K').astype(float)
    cols = ['event','clock_ET','actual','survey','source']
    # Final FF calendar values. Keep first reports even if a later week revised them.
    tail = []
    for name, key in [('quark14.json','ff_147027'), ('quark.json','ff_147028')]:
        q, = [r for r in json.loads(read(name))['events'] if r['id'] == key]
        assert q['country'] == 'USD' and q['title'] == 'Unemployment Claims'
        t = pd.Timestamp(q['datetime']).tz_convert(NY)
        tail.append([t.tz_localize(None).normalize(), t.strftime('%H:%M'),
                     int(q['actual'][:-1]), int(q['consensus'][:-1]), name + ' ' + key])
    # Quark's Dec 21 file still had Thu 24 Dec. The newer FF week and the
    # pre-release and post-release TradingView snapshots agree on Wed 23 Dec.
    weekly, = [r for r in json.loads(read('ffmirror.json')) if r['title'] == 'Unemployment Claims']
    t = pd.Timestamp(weekly['date']).tz_convert(NY)
    assert t == pd.Timestamp('2026-12-23 08:30', tz=NY)
    def tv(name):
        return {v['id']:v for v in json.loads(read(name))['events']
                if v['country'] == 'US' and v['title'] == 'Initial Jobless Claims'}
    pre = tv('tv_pre.json')
    post = tv('tv.json')
    uid = '1001701411702'
    assert pd.Timestamp(pre[uid]['date']) == pd.Timestamp(post[uid]['date']) == t
    assert pre[uid]['actual'] is None and post['1001695589202']['actual'] is None
    mf, = [v for v in json.loads(read('myfxbook.json'))['events'] if v['id'] == 'mfb_319400']
    assert pd.Timestamp(mf['datetime']) == t
    assert mf['consensus'] == weekly['forecast'] == '190K'
    assert pre[uid]['forecast'] == post[uid]['forecast'] == int(weekly['forecast'][:-1])
    assert post[uid]['actual'] == int(mf['actual'][:-1])
    tail.append([t.tz_localize(None).normalize(), t.strftime('%H:%M'), post[uid]['actual'],
                 pre[uid]['forecast'], 'ffmirror.json + tv_pre.json + tv.json ' + uid + ' + myfxbook.json'])
    data = pd.concat([ff[cols], pd.DataFrame(tail,columns=cols)], ignore_index=True)
    assert data.event.is_unique and data.event.is_monotonic_increasing and data.event.max() <= END
    data['surprise'] = data.actual - data.survey
    lower = data.event.searchsorted(data.event - pd.DateOffset(years=3))
    data['prior_n'] = [data.surprise.iloc[j:i].count() for i,j in enumerate(lower)]
    data['sd'] = [data.surprise.iloc[j:i].std() if data.prior_n.iat[i] >= 12 else np.nan
                  for i,j in enumerate(lower)]
    data['z'] = data.surprise / data.sd.replace(0, np.nan)
    data['group'] = np.select([data.survey.isna(),data.z.isna(),data.z.le(-1),data.z.ge(1)],
                              ['No survey','Warm-up','Strong','Weak'], default='Ordinary')
    # Six to eight days permits the Wednesday release on a holiday week.
    # Take the immediately following *row*, without dropping missing surveys.
    candidate = data.event.shift(-1)
    adjacent = (candidate-data.event).dt.days.between(6,8)
    data['next_release'] = candidate.where(adjacent)
    data['next_surprise'] = data.surprise.shift(-1).where(adjacent)
    data['holiday'] = ''
    for yr in range(2007, 2027):
        dates = data.event
        before = dates[dates.between(f'{yr}-12-18', f'{yr}-12-24')]
        between = dates[dates.between(f'{yr}-12-26', f'{yr}-12-31')]
        after = dates[dates.between(f'{yr}-01-02', f'{yr}-01-08')]
        assert len(before) and len(after) and len(between) == int(yr < 2026)
        data.loc[before.index[-1], 'holiday'] = HOLIDAYS[0]
        data.loc[between.index, 'holiday'] = HOLIDAYS[1]
        data.loc[after.index[0], 'holiday'] = HOLIDAYS[2]
    assert data.loc[data.z.notna() & data.clock_ET.ne('08:30'), 'event'].tolist() == [pd.Timestamp('2023-06-29')]
    assert data.group.value_counts().get('Warm-up') == 12
    assert data.iloc[-1].group == 'Ordinary' and data.iloc[-2].group == 'Strong'
    export(data, 'surprises')
    return data.loc[data.z.notna()].reset_index(drop=True)


def intraday(data):
    """Static research datasets. Use only bars from the same source and session."""
    old = pd.read_csv(BytesIO(read('t02_bars.csv')), parse_dates=['event'])
    d10 = pd.read_csv(BytesIO(read('t02_sources.csv')))
    assert d10.file.isin(['^TNX_1h.json','^TNX_5m.json','DX-Y.NYB_1h.json','DX-Y.NYB_5m.json']).sum() == 4
    old = old[(old.time=='08:30') & old.event.isin(data.event)].copy()
    old['source'] = 'D10 t02_bars.csv'
    note = read('kubula_README.md').decode()
    assert 'us10y' in note and '^TNX' in note and 'DX-Y.NYB' in note
    files = pd.read_csv(CODE/'t05_sources.csv').file
    rows = []
    for name in files[files.str.startswith(('K_','hist_'))]:
        bars = pd.read_csv(BytesIO(read(name)), index_col=0, parse_dates=[0])
        bars = bars.tz_convert(NY).tz_localize(None)
        assert bars.index.is_monotonic_increasing and bars.index.is_unique
        assert bars.index.max().normalize() <= END and bars[['Open','Close']].notna().all().all()
        if bars.index.max().normalize() == END:
            marks = bars.Close.groupby(bars.index.normalize()).count()
            assert marks.reindex(pd.date_range('2026-12-22',END)).gt(0).all()
        tnx = 'us10y' in name
        asset = 'US10Y' if tnx else 'DXY'
        tf = '15m' if '15m' in name else '1h'
        # Use the original 1h DXY file only up to the first available 15m window.
        for day in data.event:
            if not (bars.index.min().normalize() <= day <= bars.index.max().normalize()):
                continue
            if tnx:
                # ^TNX opens 08:20, and its final candle ends at 15:00.
                start, early, close = '08:20','09:20','15:00'
                h = day + pd.Timedelta(minutes=500)
                b, f, c = bars.Open.get(h), bars.Close.get(h), bars.Close.get(h+pd.Timedelta(hours=6))
            else:
                start, early, close = ('08:30','09:30','17:00') if tf=='15m' else ('08:00','09:00','17:00')
                step = pd.Timedelta(minutes=15 if tf=='15m' else 60)
                b, f, c = [bars.Close.get(day+pd.Timedelta(mark+':00')-step) for mark in (start,early,close)]
            if any(pd.isna(v) for v in [b,f,c]):
                continue
            rows.append(dict(asset=asset,event=day,time='08:30',bars=tf,start=start,early=early,close=close,
                             before=b,first=f,final=c,source=name))
    k = pd.DataFrame(rows)
    both = pd.concat([old,k], ignore_index=True)
    assert both.time.eq('08:30').all() and data.loc[data.event.isin(both.event),'clock_ET'].eq('08:30').all()
    # Every overlapping clip must agree at common clocks, including D10's 5m cuts.
    for (_, _, start), g in both.groupby(['asset','event','start']):
        assert (g[['before','first','final']].max()-g[['before','first','final']].min()).max()<.0011
    prefs = both.bars.map({'5m':0, '15m':1, '1h':2})
    picked = both.loc[prefs.sort_values(kind='stable').index].drop_duplicates(['asset','event'])
    picked = picked.sort_values(['asset','event']).reset_index(drop=True)
    for a, first in [('US10Y','2026-07-16'),('DXY','2026-07-30')]:
        expected = data.loc[data.event.ge(first),'event']
        assert expected.isin(picked.loc[picked.asset.eq(a),'event']).all()
    assert picked.loc[picked.event.eq('2026-12-23'),'bars'].eq('5m').all()
    export(picked,'bars')
    return picked
