"""D10 §2. Frozen calendar inputs and narrow extracts from rolling intraday bars."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import re
from urllib.parse import urlsplit

import numpy as np
import pandas as pd
import requests

from sources import CODE, END, NY, WORK

DIR = WORK / 't02'
CAP, HOME, MIX = 'Core orders', 'Home sales', 'Growth miss, inflation held'
PCE, GDP = 'Core PCE Price Index m/m', 'Final GDP Price Index q/q'
PRICES = [PCE, 'Core CPI m/m', 'CPI m/m', 'PPI m/m', 'Core PPI m/m',
          'Advance GDP Price Index q/q', 'Prelim GDP Price Index q/q', GDP]
TV = {CAP: 'Non Defense Goods Orders Ex Air', HOME: 'New Home Sales',
      PCE: 'Core PCE Price Index MoM', GDP: 'GDP Price Index QoQ Final'}
TICKERS = {'US10Y': '^TNX', 'DXY': 'DX-Y.NYB', 'SPX': '^GSPC'}


def inputs():
    DIR.mkdir(parents=True, exist_ok=True)
    pin = pd.read_csv(CODE / 't02_sources.csv')

    def check(row):
        path = DIR / row.file
        assert path.parent == DIR and row.url.startswith('https://')
        if urlsplit(row.url).hostname == 'query1.finance.yahoo.com':
            # A narrow extract is kept because Yahoo's 60d and 2y windows roll.
            if not path.exists():
                return
        else:
            assert re.match(r'https://raw\.githubusercontent\.com/[^/]+/[^/]+/[a-f0-9]{40}/', row.url)
            if not path.exists():
                r = requests.get(row.url, allow_redirects=False, timeout=60)
                assert r.status_code == 200, (row.file, r.status_code)
                path.write_bytes(r.content)
        assert sha256(path.read_bytes()).hexdigest() == row.sha256, row.file

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(check, pin.itertuples()))


def forecast_history():
    """Use FF's survey where the exact series exists. Durables ex transport is different."""
    names = ['utc', 'ccy', 'impact', 'series', 'actual', 'survey', 'previous']
    ff = pd.read_csv(DIR / 'ff.csv', names=names, low_memory=False)
    ff = ff.loc[ff.ccy.eq('USD')].copy()
    stamp = pd.to_datetime(ff.utc, utc=True).dt.tz_convert(NY)
    ff['event'] = stamp.dt.tz_localize(None).dt.normalize()
    ff['time'] = stamp.dt.strftime('%H:%M')
    durables = ff.loc[ff.series.eq('Durable Goods Orders m/m'), 'event']
    ff = ff.loc[ff.series.isin([TV[HOME], *PRICES]) & ff.time.lt('12:00')].copy()
    ff['series'] = ff.series.replace({TV[HOME]: HOME})
    ff['source'] = 'ff.csv'
    assert ff.loc[ff.series.eq(HOME), 'time'].eq('10:00').all()
    for col in ('actual', 'survey'):
        assert ff.loc[ff.series.eq(HOME), col].str.endswith('K').all()
        ff[col] = ff[col].str.rstrip('K%').astype(float)

    xau = pd.concat([pd.read_csv(DIR / f'xau{y}.csv', low_memory=False)
                     for y in range(2013, 2027)], ignore_index=True)
    cap = xau.loc[xau['Cur.'].eq('USD') & xau.Event.str.startswith(
        'Goods Orders Non Defense Ex Air (MoM)', na=False) & xau.Actual.notna()
        & xau.Time.isin(['20:30', '21:30'])].copy()
    stamp = pd.to_datetime(cap.Date + ' ' + cap.Time).dt.tz_localize('Asia/Singapore').dt.tz_convert(NY)
    cap['time'], cap['event'] = stamp.dt.strftime('%H:%M'), stamp.dt.tz_localize(None).dt.normalize()
    assert cap.time.eq('08:30').all() and cap.event.isin(durables).all()
    cap['source'] = 'xau' + cap.Date.str[:4] + '.csv'
    cap['series'] = CAP
    cap['actual'] = cap.Actual.str.rstrip('%').astype(float)
    cap['survey'] = cap.Forecast.str.rstrip('%').astype(float)
    for name in pd.read_csv(CODE / 't02_sources.csv').file:
        if not name.endswith('.ics'):
            continue
        path = DIR / name
        day = path.stem[2:]
        target = cap.Date.eq(day)
        if not target.any():
            continue
        assert target.sum() == 1 and cap.loc[target, 'survey'].isna().all()
        text = path.read_text().replace('\n ', '')
        block, = [item for item in text.split('BEGIN:VEVENT')
                  if '非国防资本耐用品订单环比初值' in item and 'DTSTART:' + day.replace('-', '') in item]
        when = pd.Timestamp(re.search(r'DTSTAMP:(\d+T\d+Z)', block)[1])
        assert when < pd.Timestamp(day + ' 08:30', tz=NY) and '今值: --' in block
        cap.loc[target, 'survey'] = float(re.search(r'预期: ([-\d.]+)%', block)[1])
        cap.loc[target, 'source'] += ' + ' + path.name
    cap = cap.dropna(subset=['survey'])

    def events(name):
        return json.loads((DIR / name).read_text())['events']

    pre = {v['id']: v for v in events('tv2026-12-23-12.json')}
    ff_now = {v['title']: v for v in events('forexfactory.json')
              if v['country'] == 'USD' and v['datetime'].startswith('2026-12-23')}
    suffix = []
    for v in events('tv2026-12-23-22.json'):
        if v['country'] != 'US' or v['title'] not in TV.values():
            continue
        clock = pd.Timestamp(v['date']).tz_convert(NY)
        event = clock.tz_localize(None).normalize()
        series = next(k for k, key in TV.items() if key == v['title'])
        if event != END and not (series == CAP and cap.event.max() < event < END):
            continue
        source = 'TradingView ' + v['id']
        survey, actual = v['forecast'], v['actual']
        if event == END:
            before = pre[v['id']]
            assert before['date'] == v['date'] and before['actual'] is None and before['forecast'] == survey
            if series != CAP:
                name = TV[HOME] if series == HOME else series
                prior = ff_now[name]
                assert not prior['actual'] and pd.Timestamp(prior['datetime']) == clock
                survey = float(prior['consensus'].rstrip('K%'))
                source += ' + FF ' + prior['id']
        if series == HOME:
            assert actual < 2 and survey > 100
            actual = round(actual * 1000)
        suffix.append(dict(event=event, time=clock.strftime('%H:%M'), series=series,
                           source=source, actual=actual, survey=survey))
    cols = ['event', 'time', 'series', 'actual', 'survey', 'source']
    data = pd.concat([ff[cols], cap[cols], pd.DataFrame(suffix)[cols]], ignore_index=True)
    data = data.sort_values(['event', 'time', 'series']).reset_index(drop=True)
    assert not data.duplicated(['series', 'event']).any() and data.notna().all().all()
    assert data.loc[data.series.eq(CAP), 'time'].eq('08:30').all()
    assert data.event.max() == END
    data['surprise'] = (data.actual - data.survey).round(6)
    # C03/C12: own-series trailing three calendar years, excluding today's surprise.
    for series, g in data.groupby('series'):
        minimum = 8 if series.endswith('q/q') else 12
        values = g.surprise.to_numpy()
        start = g.event.searchsorted(g.event - pd.DateOffset(years=3))
        data.loc[g.index, 'prior_n'] = np.arange(len(g)) - start
        data.loc[g.index, 'sd'] = [values[j:i].std(ddof=1) if i - j >= minimum else np.nan
                                   for i, j in enumerate(start)]
    data['z'] = data.surprise / data.sd.replace(0, np.nan)
    data['unit'] = np.where(data.series.eq(HOME), 'k SAAR', 'pp')
    return data


def calendars(data):
    """One row per NY date. For a mixed morning use the first clock that establishes it."""
    out = {}
    growth = data.loc[data.series.isin([CAP, HOME]) & data.z.notna()].copy()
    for key in [CAP, HOME]:
        d = growth.loc[growth.series.eq(key)].set_index('event').copy()
        d['signal'] = d.z.le(-1.5)
        out[key] = d
    prices = data.loc[data.series.isin(PRICES)].groupby('event')
    joint = []
    for when, g in growth.groupby('event'):
        if when not in prices.groups:
            continue
        p = prices.get_group(when)
        if p.z.isna().any():
            continue
        miss = g[g.surprise < 0]
        # A second growth series printed later cannot change an earlier qualifying miss.
        relevant = miss if len(miss) else g
        clock = max(relevant.time.min(), p.time.max())
        joint.append(dict(event=when, time=clock, series=MIX,
                          growth=' / '.join(g.series), inflation=' / '.join(p.series),
                          signal=bool(len(miss) and p.surprise.ge(0).all())))
    out[MIX] = pd.DataFrame(joint).set_index('event')
    for key, d in out.items():
        assert d.index.is_unique and d.index.is_monotonic_increasing and d.index[-1] == END
    return out
