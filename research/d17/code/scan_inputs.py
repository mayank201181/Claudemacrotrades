"""Additional public history for D17 scans 5–7. Run from research/d17."""
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import json
import re
import struct
from zipfile import ZipFile

import numpy as np
import pandas as pd
import zstandard as zstd
from common import (AUDIT, CACHE, D, END, FXREF, NY, READ, calendar, daily, fetch,
                    fxfiles, h15, yahoo)

# Prices only. Pinned source manifest from C12 ba4d863, not a dependency on its worktree.
EARLY = pd.read_csv(Path(__file__).with_name('scan_early.csv'), index_col='input')
FXREF['USDSEK'] = 'b2b598403db291e62e87396217b53871e6cb4a50'
NOON = {'EURUSD': 'RXI$US_N.B.EU', 'USDJPY': 'RXI_N.B.JA', 'AUDUSD': 'RXI$US_N.B.AL'}
CLOCK = []


def source(name):
    row = EARLY.loc[name]
    path = fetch(name, row.url)
    if row.pinned == 'yes':
        assert sha256(path.read_bytes()).hexdigest() == row.sha256
    return path


def qhs():
    """C12 early_fx decoder, data only. No execution of the vendor header."""
    data = source('qhs_AUDUSD.qhs4').read_bytes()
    text = source('qhs_xquotes_dictionary_candles.hpp').read_text()
    dictionary = bytes(int(c, 16) for c in re.findall(r'0x([0-9A-Fa-f]{2})', text))
    assert len(dictionary) == 102400
    reader = zstd.ZstdDecompressor(dict_data=zstd.ZstdCompressionDict(dictionary))
    offset, = struct.unpack_from('<I', data)
    n, = struct.unpack_from('<I', data, offset)
    assert offset + 8 + n * 10 == len(data)
    t, c = [], []
    for day, size, start in struct.iter_unpack('<HII', data[offset + 4:-4]):
        if not 1999 <= pd.Timestamp(day, unit='D').year <= 2005:
            continue
        assert 4 <= start < start + size <= offset
        a = np.frombuffer(reader.decompress(data[start:start + size]), dtype='<u4').reshape(1440, 4)
        k = np.flatnonzero(a[:, 3] > 0)
        if len(k) < 2:
            continue
        b = a[k]
        assert (b > 0).all() and (b[:, 1] == b.max(axis=1)).all() and (b[:, 2] == b.min(axis=1)).all()
        t.append(day*1440+k)
        c.append(b[:, 3])
    ts = pd.to_datetime(np.concatenate(t), unit='m', utc=True).tz_convert(NY).tz_localize(None)
    return pd.Series(np.concatenate(c)/1e5, index=ts)


def early(pair):
    if pair == 'AUDUSD':
        x = qhs()
    else:
        frames = [pd.read_csv(source(f'{pair}_PS_M1_{yr}.csv.gz'),
                              usecols=['ts','close','tick_volume']) for yr in range(1999,2006)]
        f = pd.concat(frames, ignore_index=True)
        assert f.tick_volume.gt(0).all()
        x = pd.Series(f.close.to_numpy(), index=pd.to_datetime(f.ts, unit='s') - pd.Timedelta(hours=7))
    assert x.index.is_monotonic_increasing and x.index.is_unique and x.gt(0).all()
    x = x[(x.index.weekday < 5) & (x.index.year >= 1999)]
    with ZipFile(source('h10.zip')) as z:
        xml = z.read('H10_data.xml').decode()
    body = xml.split(f'SERIES_NAME="{NOON[pair]}"')[1].split('SERIES_NAME=')[0]
    obs = re.findall(r'OBS_VALUE="([0-9.]+)" TIME_PERIOD="([0-9-]+)"', body)
    ref = pd.Series({pd.Timestamp(d):float(v) for v, d in obs if 1999 <= int(d[:4]) <= 2005})
    errs = {}
    for h in [11,12,13,17]:
        w = x[x.index.hour == h-1]
        closes = w.groupby(w.index.normalize()).last()
        if h == 17:
            return closes
        errs[h] = (closes/ref-1).abs()*1e4
        if h == 13:
            frame = pd.DataFrame(errs).dropna()
            for yr, g in frame.groupby(frame.index.year):
                med = g.median()
                CLOCK.append(dict(pair=pair,reference='H10 NY noon',year=yr,n=len(g),
                                  **{f'median_abs_bp_{k}':v for k,v in med.items()}))
                assert med.idxmin() == 12 and len(g) > 140, (pair,yr,len(g),med)


def sek():
    # SEK is wider at rollover than the majors. Use the relative clock test below.
    f = pd.concat([pd.read_parquet(p) for p in fxfiles('USDSEK')])
    t = pd.DatetimeIndex(pd.to_datetime(f.time, unit='s', utc=True)).tz_convert(NY)
    assert ((t.hour == 17) & (t.minute == 0)).all()
    f.index = t.tz_localize(None).normalize() + pd.Timedelta(days=1)
    ok = (f.volume > 0) & (f.high > f.low) & f.close.between(f.low, f.high)
    old = f.loc[ok, 'close'].sort_index().loc['2005':'2026-11-30']
    h = yahoo('USDSEK=X', True)
    new = h.loc[(h.index.hour == 16) & (h.index.minute == 0) & (h.index.second == 0), 'close'].copy()
    new.index = new.index.tz_localize(None).normalize()
    relative_clock('USDSEK', 'OANDA vs Yahoo 17 NY', old, new)
    return pd.concat([old, new.loc['2026-12-01':END]])


def relative_clock(pair, reference, pivot, check):
    e = pd.DataFrame({k:(check/pivot.shift(k)-1).abs()*1e4 for k in [-1,0,1]}).dropna()
    e = e[(e.index.dayofweek < 5) & ~e.index.strftime('%m-%d').isin(['01-01','12-25'])]
    assert len(e) > 160 and e.median().idxmin() == 0 and e[0].median() < e[[-1,1]].median().min()/2, (pair,e.describe())
    CLOCK.append(dict(pair=pair, reference=reference, year=f'{e.index[0].year}-{e.index[-1].year}',
                      n=len(e), p95_abs_bp_same=e[0].quantile(.95),
                      **{f'median_abs_bp_shift_{k}':v for k,v in e.median().items()}))


@lru_cache(None)
def fx(pair):
    if pair == 'USDSEK':
        x = sek()
    else:
        recent = daily(pair+'=X').close
        old = early(pair)
        relative_clock(pair,'OANDA vs minutes 17 NY',recent,old)
        x = pd.concat([old.loc[:'2004-12-31'], recent])
    grid = pd.bdate_range(x.index[0], END)
    return x.reindex(grid[~grid.strftime('%m-%d').isin(['01-01','12-25'])]).rename(pair).rename_axis('date')


@lru_cache(None)
def europe(sym):
    """Local sessions. Two different terminal-feed exceptions are documented."""
    if sym in {'^AEX','^GDAXI'}:
        return daily(sym)
    assert sym in {'^OMX','^STOXX50E'}
    if sym == '^OMX':
        x = daily(sym)
        if pd.isna(x.at[END,'close']):
            # 07:02 NY intraday candle is incomplete. Use the explicitly dated
            # regularMarketTime field on a separate one-minute response.
            p = fetch('omx1','https://query1.finance.yahoo.com/v8/finance/chart/%5EOMX?interval=1m&range=5d')
            m = json.loads(p.read_text())['chart']['result'][0]['meta']
            t = pd.Timestamp(m['regularMarketTime'], unit='s', tz='UTC').tz_convert('Europe/Stockholm')
            assert m['symbol'] == sym and t.strftime('%Y-%m-%d %H:%M') == '2026-12-30 17:35'
            r = m['regularMarketPrice']
            assert x.at[END,'low'] <= r <= x.at[END,'high']
            x.at[END,'close'] = r
        return x
    x = yahoo(sym)
    # The actual Yahoo listing follows the Zurich market, including Swiss holidays.
    cal = calendar('XSWX')
    x = x.reindex(cal[cal>=x.index[0]].union(x.index))
    if pd.isna(x.at[END,'close']):
        h = yahoo(sym, True).tz_convert('Europe/Zurich')
        h = h[h.index.tz_localize(None).normalize()==END]
        m = json.loads((CACHE/f'Y_{sym}_1d.json').read_text())['chart']['result'][0]['meta']
        assert m['exchangeTimezoneName']=='Europe/Zurich'
        assert h.index[-1].strftime('%H:%M') == '17:30' and h.close.notna().all()
        assert abs(h.close.iloc[-1]-m['regularMarketPrice']) < .005
        x.loc[END,['open','high','low','close']] = [h.open.iloc[0],h.high.max(),h.low.min(),h.close.iloc[-1]]
    x.loc[x.open.le(0), 'open'] = np.nan
    return x


@lru_cache(None)
def rates():
    """US Treasury par rates in percent on the SIFMA calendar."""
    import pandas_market_calendars as pmc
    frames = []
    for y in ('1990-2023','2024','2025','2026'):
        p = fetch('treas'+y+'.csv','https://home.treasury.gov/resource-center/data-chart-center/'
                  'interest-rates/daily-treasury-rate-archives/par-yield-curve-rates-'+y+'.csv')
        a = pd.read_csv(p)
        a.columns = a.columns.str.lower()
        a.index = pd.to_datetime(a.date, format='%m/%d/%Y')
        frames.append(a[['2 yr','10 yr']])
    data = pd.concat(frames).sort_index().loc[:END].rename(columns={'2 yr':'Y2','10 yr':'Y10'})
    cal = pmc.get_calendar('SIFMA_US').valid_days(data.index[0],END).tz_localize(None)
    a = data.reindex(cal.union(data.index[data.notna().any(axis=1)]))
    for name, code in [('Y2','02'),('Y10','10')]:
        ref = h15(f'RIFLGFCY{code}_N.B')
        diff = (a[name]-ref).dropna()
        assert len(diff) >= 9253 and diff.abs().max() == 0
        a[name] = a[name].fillna(ref)
    a['slope_bp'] = ((a.Y10-a.Y2)*100).round(6)
    return a.rename_axis('date')


@lru_cache(None)
def credit():
    """HY observation date. Apply publication lag at use, never impute a latest close."""
    old = fetch('hy_old.csv','https://raw.githubusercontent.com/IE7374-MachineLearningOperations/'
                'StockPricePrediction/4958892d15f66a3e020ba15cb464de12079b69f1/'
                'pipeline/airflow/dags/data/FRED_Variables/BAMLH0A0HYM2.csv')
    path = fetch('hydae5a75.json','https://raw.githubusercontent.com/bpdulog/econ-dashboard/'
                 'dae5a75cb54e06509dbf46f8d147031adb187b7d/data/fred-snapshot.json')
    x = pd.read_csv(old,na_values='.',index_col=0,parse_dates=True).iloc[:,0]
    y = pd.DataFrame(json.loads(path.read_text())['series']['BAMLH0A0HYM2']).set_index('d').v
    y.index = pd.to_datetime(y.index)
    check = (y-x).dropna()
    assert len(check) == 213 and check.abs().max() == 0
    grid = calendar('XNYS')
    return y.combine_first(x).reindex(grid[grid>=x.index[0]]).rename('HY').rename_axis('date')


@lru_cache(None)
def dxy():
    """Daily New York bars, with December 2026 capped at the 17:00 ET mark."""
    x = daily('DX-Y.NYB').close.loc['1990':].copy()
    h = yahoo('DX-Y.NYB', True)
    final = h[(h.index.hour==16)&(h.index.minute==0)&(h.index.second==0)].close
    final.index = final.index.tz_localize(None).normalize()
    grid = calendar('XNYS')
    x = x.reindex(grid[grid>=x.index[0]])
    ix = x.loc['2026-12-01':].index
    marks = final.reindex(ix)
    # Vendor early close at 13:00 ET on Christmas Eve.
    early = pd.Timestamp('2026-12-24 13:00',tz=NY)
    marks.loc['2026-12-24'] = h.at[early,'close']
    x.loc[ix] = marks
    return x.rename('DXY').rename_axis('date')


def inputs():
    series = {pair:fx(pair) for pair in [*NOON,'USDSEK']}
    series['AUDJPY'] = (series['AUDUSD']*series['USDJPY']).rename('AUDJPY')
    series.update({s:europe(s).close for s in ['^AEX','^OMX','^GDAXI','^STOXX50E']})
    series.update({s:daily(s).close for s in ['^VIX3M','^VVIX','^GSPC','^VIX']})
    series.update({'DXY':dxy(), 'HY':credit(), **dict(rates().items())})
    series['VIX3M/VIX'] = (series['^VIX3M']/series['^VIX']).loc[series['^VIX3M'].index[0]:]
    return series


def audit():
    series = inputs()
    rows, holes, spans = [], [], []
    for name,x in series.items():
        assert x.index.is_unique and x.index.max()<=END
        spans.append(dict(series=name, first=x.first_valid_index(),last=x.last_valid_index(),
                          n=x.count(),expected=len(x),missing=x.isna().sum(),
                          stale_calendar_days=(END-x.last_valid_index()).days))
        for date in x[x.isna()].index:
            holes.append((name,date))
        for date in AUDIT:
            v = x.get(date,np.nan)
            repair = ''
            if date not in x.index:
                status = 'closed / outside session grid'
            elif pd.isna(v):
                status = 'unknown'
            else:
                status = 'observed'
                if name=='DXY':
                    repair = '13:00 ET stamp' if date.day==24 else '16:00–17:00 ET'
                if name in [*NOON,'USDSEK','AUDJPY']:
                    repair = '16:00–17:00 ET'
                if date == END:
                    repair = {'^OMX':'17:35 Stockholm regular-market mark (separate 1m response)',
                              '^STOXX50E':'17:30 Zurich hourly mark',
                              '^AEX':'last hourly, Amsterdam'}.get(name,repair)
            rows.append(dict(series=name,date=date,status=status,
                             close=v if name!='HY' else np.nan, detail=repair or (
                             'HY date only, see publication lag' if name=='HY' else '')))
    out = D/'cases'
    pd.DataFrame(rows).to_csv(out/'scan_close_audit.csv',index=False,float_format='%.8f')
    pd.DataFrame(holes,columns=['series','date']).to_csv(out/'scan_missing_sessions.csv',index=False)
    pd.DataFrame(spans).to_csv(out/'scan_coverage.csv',index=False)
    pd.DataFrame(CLOCK).to_csv(out/'scan_fx_clocks.csv',index=False,float_format='%.5f')
    pd.DataFrame([json.loads((CACHE/(name+'.meta')).read_text()) for name in sorted(READ)]).to_csv(
        out/'scan_sources.csv',index=False)
    print(pd.DataFrame(spans).to_string(index=False))


if __name__=='__main__':
    audit()
