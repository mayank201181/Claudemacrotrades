"""D14 public (adapted from D13 7ca615b) inputs. Cache original response and time, keep missing marks in place."""
from __future__ import annotations

import concurrent.futures
import datetime as dt
import functools
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / '.work' / 'public'
CACHE.mkdir(parents=True, exist_ok=True)
C12 = 'ba4d863e9534369c48c5da76053eee7df9c95d18'
INPUTS = '7347b50e9ea982b251341c058608c93cbc1b2d0a'
CUT = pd.Timestamp('2026-12-25')
DATES = pd.date_range('2026-12-22', CUT)
AGENT = 'Mozilla/5.0 MacroScan/1.0'
YAHOO = """ZT=F ZN=F EURUSD=X ^SOX SMH ^NDX ^KS11 ^TWII ^HSCE CNH=X KRW=X TWD=X ^GSPC ^N225 RSP ^MOVE DX-Y.NYB ^VIX ^VVIX ^SKEW ^HSI ^HSTECH ^IXIC ^DJI ^RUT ^FTSE ^GDAXI ^FCHI ^STOXX50E ^SSMI ^AXJO ^STI ^JKSE ^NSEI ^KLSE ^SET.BK ^BSESN ^GSPTSE ^BVSP 000001.SS ^NZ50 CL=F BZ=F GC=F SI=F HG=F NG=F HO=F PL=F ZC=F ZS=F ZM=F ZW=F KC=F SB=F CT=F CC=F ZB=F ZF=F BTC-USD AUDUSD=X JPY=X INR=X MYR=X SGD=X PHP=X IDR=X THB=X CNY=X BRL=X GBPUSD=X CHF=X CAD=X NZDUSD=X MXN=X ZAR=X ^IRX ^TNX ES=F DX=F""".split()
FRED = """DGS2 DGS10 DEXTAUS DEXKOUS DEXJPUS DEXCHUS""".split()


def gitfile(ref, path):
    return subprocess.check_output(['git', 'show', ref + ':' + path], cwd=ROOT)


def get(url, name, retries=2, timeout=38):
    path = CACHE / name
    rec = path.with_name(name + '.json')
    if path.exists() and rec.exists():
        data = path.read_bytes()
        item = json.loads(rec.read_text())
        if item['url'] != url or hashlib.sha256(data).hexdigest() != item['sha256']:
            raise ValueError('Unexpected cache content for ' + name)
        return data
    for k in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
            if not raw:
                raise ValueError('empty response')
            record = dict(url=url, accessed=dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
                          sha256=hashlib.sha256(raw).hexdigest(), size=len(raw))
            tmp = path.with_name(f'{name}.{os.getpid()}.part')
            tmp.write_bytes(raw)
            tmp.replace(path)
            rec.write_text(json.dumps(record))
            return raw
        except Exception as exc:
            if k == retries or '403' in str(exc) or '404' in str(exc):
                (CACHE / (name + '.err')).write_text(json.dumps(dict(url=url, error=str(exc))))
                raise
            time.sleep(12 if '429' in str(exc) else 2 + 3*k)


def audit(name, series, source, clock, key, notes=''):
    # All dated series retain every explicit blank. A dash is an absent row.
    obs = series.dropna()
    record = dict(asset=name, source=source, clock=clock, first=str(obs.index.min())[:10],
                  last=str(obs.index.max())[:10], prints=len(obs), null_rows=int(series.isna().sum()),
                  **{str(d.date()): (str(round(float(series[d]), 7)) if pd.notna(series[d])
                                     else 'blank') if d in series.index else 'absent' for d in DATES},
                  notes=notes)
    (CACHE / (key + '.audit')).write_text(json.dumps(record))
    return record


@functools.lru_cache(None)
def yahoo(symbol, interval='1d'):
    # Daily session labels are in the venue's timezone. FX daily bars retain
    # the London date reported by Yahoo and are NOT 17:00 New York closes.
    start = {'1d': '1985-01-01','1h':'2024-12-29','60m':'2024-12-29',
             '5m':'2026-11-01','15m':'2026-11-01'}[interval]
    url = ('https://query1.finance.yahoo.com/v8/finance/chart/' + urllib.parse.quote(symbol, safe='=.-')
           + '?period1=' + str(int(pd.Timestamp(start,tz='UTC').timestamp()))
           + '&period2=1798243200&interval=' + interval)
    key = f'y_{symbol}_{interval}'
    r = json.loads(get(url, key))['chart']['result'][0]
    meta = r['meta']
    zone = meta['exchangeTimezoneName']
    stamps = pd.to_datetime(r['timestamp'], unit='s', utc=True)
    q = pd.DataFrame(r['indicators']['quote'][0], index=stamps)
    if interval == '1d':
        q.index = q.index.tz_convert(zone).tz_localize(None).normalize()
        q = q.loc[:CUT]
        if not q.index.is_unique:
            dup = q[q.index.duplicated(False)]
            if dup.close.isna().any() or (dup.close.groupby(level=0).nunique()>1).any():
                raise ValueError('conflicting Yahoo dates ' + symbol)
            q = q.loc[~q.index.duplicated(keep='first')]
        audit(symbol, q.close, url, zone + ' daily label', key,
              meta.get('shortName','') + (' | FX date proxy only' if symbol.endswith('=X') else ''))
    else:
        audit(symbol+' '+interval, q.close.groupby(q.index.tz_localize(None).normalize()).last(),
              url, 'UTC last bar by calendar date', key, 'intraday file audit only')
    q.attrs.update(zone=zone,symbol=symbol,url=url)
    return q


@functools.lru_cache(None)
def fred(symbol):
    url = 'https://fred.stlouisfed.org/graph/fredgraph.csv?id=' + symbol
    q = pd.read_csv(io.BytesIO(get(url, 'f_'+symbol)), index_col=0, parse_dates=[0], na_values=['.'])
    s = q[symbol].astype(float).loc['1985':CUT]
    audit(symbol, s, url, 'FRED observation date', 'f_'+symbol)
    return s


def tff_file(year):
    url = f'https://www.cftc.gov/files/dea/history/fut_fin_txt_{year}.zip'
    with zipfile.ZipFile(io.BytesIO(get(url, f'tff_{year}.zip'))) as z:
        with z.open(z.namelist()[0]) as f:
            cols = ['CFTC_Contract_Market_Code','As_of_Date_In_Form_YYMMDD',
                    'Lev_Money_Positions_Long_All','Lev_Money_Positions_Short_All','Market_and_Exchange_Names']
            q = pd.read_csv(f, encoding='latin-1', usecols=cols, dtype=str)
    q.columns = [c.strip() for c in q]
    return q


def batch(items):
    for f, arg in items:
        try:
            v = f(arg)
            print(arg, len(v), v.index[-1], flush=True)
        except Exception as e:
            print('Failed', arg, repr(e), flush=True)
        if f == yahoo:
            time.sleep(1.25)


if __name__ == '__main__':
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        jobs = [pool.submit(batch, [(fn, x) for x in args]) for fn,args in
                ((yahoo,YAHOO), (fred,FRED), (tff_file,range(2026,2009,-1)))]
        for j in jobs:
            j.result()


@functools.lru_cache(None)
def tff_panel():
    annual = pd.concat([tff_file(y) for y in range(2010, 2027)], ignore_index=True)
    annual['position'] = pd.to_datetime(annual.As_of_Date_In_Form_YYMMDD.str.strip(), format='%y%m%d')
    annual['code'] = annual['CFTC_Contract_Market_Code'].str.strip()
    annual['net'] = (annual.Lev_Money_Positions_Long_All.astype(int)
                     - annual.Lev_Money_Positions_Short_All.astype(int))
    cal = pd.read_csv(io.BytesIO(gitfile(C12,'research/c12/code/tff_calendar.csv')),
                      parse_dates=['position_date','usable_ny']).set_index('position_date').usable_ny
    footer = get('https://www.cftc.gov/sites/default/files/files/dea/cotarchives/2026/futures/financial_lf122126.htm',
                 'cftc_1221.htm')
    assert b'Updated December 23, 2026' in footer
    cal.loc[pd.Timestamp('2026-12-21')] = pd.Timestamp('2026-12-23')
    annual['release'] = annual.position.map(cal)
    return annual[annual.release.notna()].sort_values('position')


@functools.lru_cache(None)
def tff(code):
    """Published net and trailing 3y midrank. Same NY disclosure dates as C12."""
    all_rows = tff_panel()
    q = all_rows.loc[all_rows.code.eq(str(code)), ['position','release','net']].copy()
    q['change'] = q.net.diff().where(q.position.diff().dt.days.between(5,9))
    pct = []
    for row in q.itertuples():
        a = q.loc[(q.position > row.position-pd.DateOffset(years=3)) & (q.position <= row.position)
                  & (q.release <= row.release),'net']
        pct.append(100 * ((a < row.net).sum()+0.5*(a == row.net).sum())/len(a) if len(a)>=52 else np.nan)
    q['pctile'] = pct
    # On a delayed batch the latest position takes precedence.
    q = q.sort_values(['release','position']).drop_duplicates('release',keep='last').set_index('release')
    q = q.loc[q.position.eq(q.position.cummax())]
    audit('TFF '+code, q.net, 'CFTC fut_fin_txt_2010…2026 & C12 publication calendar',
          'available at NY close', 'TFF_'+code, 'futures only, contracts long minus short')
    return q
