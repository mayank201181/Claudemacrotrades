"""Dated public archives located via C33. Bar starts transformed to completed marks."""
from functools import lru_cache
import io
import json
import zipfile

import numpy as np
import pandas as pd

from common import get, audit, yahoo, CACHE, ROOT

PINS = {
    'EURUSD':'9cf33603df4a6c66573fca4ffbeee03e5557c64c',
    'AUDUSD':'50b59a4eecaa348956205c1c7ed8bf7b64bcf6ba',
    'USDCNH':'28ad0dd629c2f22ad2cfab57ee82a476e5e6a0ae',
    'USDJPY':'4b79b8f4e6b74e295e4ba61a9d6f5c9cc0900cf5',
    'USDSGD':'6242d3f83b035e8a193c9d7e7e2d137d9e5850bf'
}
FX = {'EURUSD':'EURUSD=X','AUDUSD':'AUDUSD=X', 'USDCNH':'CNH=X','USDJPY':'JPY=X','USDSGD':'SGD=X'}
def dealer(pair):
    name = f'OANDA_{pair}_{pair}'
    url = f'https://codeload.github.com/bunqii/{name}/zip/{PINS[pair]}'
    return zipfile.ZipFile(io.BytesIO(get(url,name+'.zip',timeout=165))), url


def minutes(pair, start='2005-01-01', end='2026-12-25'):
    """C33's completed-minute convention. No forward-filled pre-announcement bars."""
    z,url = dealer(pair)
    records = []
    with z:
        for n in sorted(z.namelist()):
            if '/1/' not in n or not n.endswith('.parquet'):
                continue
            date = n.split('_1_')[-1].split('_to_')[0]
            if date[:7]<start[:7] or date[:7]>end[:7]:
                continue
            x = pd.read_parquet(io.BytesIO(z.read(n)))
            if len(x)<1000:
                continue
            ok = ((x.volume>0) & (x.low>0) & x.close.between(x.low,x.high)
                  & x.open.between(x.low,x.high) & (x.time%60==0))
            y = x.loc[ok,['open','close']].copy()
            y.index = pd.to_datetime(x.time[ok].astype('int64')+60,unit='s',utc=True)
            records.append(y)
    out = pd.concat(records,verify_integrity=True).sort_index().loc[start:end]
    audit(pair+' M1',out.close.groupby(out.index.tz_localize(None).normalize()).last(),
          url,'UTC last completed minute by day','m1_'+pair, 'intraday coverage only')
    return out


@lru_cache(None)
def nyclose(pair):
    z,url = dealer(pair)
    with z:
        frames = [pd.read_parquet(io.BytesIO(z.read(n))) for n in z.namelist()
                  if '/D/' in n and n.endswith('.parquet')]
    d = pd.concat(frames).sort_values('time')
    stamps = pd.to_datetime(d.time,unit='s',utc=True).dt.tz_convert('America/New_York')
    q = d.close.where((d.volume>0) & (stamps.dt.hour==17) & d.close.gt(0))
    q.index = stamps.dt.tz_localize(None).dt.normalize()+pd.Timedelta(days=1)
    q = q[(q.index.weekday<5) & (q.index<=pd.Timestamp('2026-09-30'))]
    h = yahoo(FX[pair],'1h')
    t = h.tz_convert('America/New_York')
    t = t.loc[(t.index.hour==16)&(t.index.minute==0)&(t.index.weekday<5),'close']
    t.index = t.index.tz_localize(None).normalize()
    t = t.loc['2026-10-01':'2026-12-24']
    q = pd.concat([q,t],verify_integrity=True).sort_index()
    grid = pd.bdate_range(q.index.min(),'2026-12-24')
    # Omitted regular weekdays stay blank. Remove only absent Christmas and New Year closures.
    holidays = ((grid.month==12)&(grid.day==25)) | ((grid.month==1)&(grid.day==1))
    q = q.reindex(grid[~holidays | grid.isin(q.index)])
    audit(pair+' NY',q,url+' then '+h.attrs['url'],'17:00 New York','ny_'+pair,'Yahoo hourly from 1 Oct 2026')
    return q

EXR = ('https://data-api.ecb.europa.eu/service/data/EXR/'
       'D.USD+GBP+JPY+AUD+NZD+NOK+SEK+CHF+CAD+CNY+INR+IDR+SGD+KRW+MYR+PHP+THB+HKD.'
       'EUR.SP00.A?format=csvdata&detail=dataonly&endPeriod=2026-12-25')


@lru_cache(None)
def ecb():
    raw = get(EXR,"ECB_FX.csv",timeout=120)
    fx = pd.read_csv(io.BytesIO(raw),parse_dates=['TIME_PERIOD'])
    return fx.pivot(index='TIME_PERIOD',columns='CURRENCY',values='OBS_VALUE').sort_index()


def usd_cross(cc):
    """Reference cross, quote currencies per USD, using same-day legs only."""
    table = ecb()
    # Discard only externally documented TARGET non-sessions, never a missing fix.
    closed = pd.read_csv(ROOT/'tables'/'ecb_closures.csv',parse_dates=['date']).date
    assert table.loc[closed].isna().all().all()
    table = table.loc[~table.index.isin(closed)]
    series = table[cc]/table.USD
    audit('USD'+cc+' ECB',series,EXR,'ECB reference date', 'ecb_'+cc, 'per USD from EUR crosses')
    return series
