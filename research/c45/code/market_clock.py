"""Timestamp checks on price feeds only. Never read a release, surprise or call."""
from __future__ import annotations

from io import BytesIO
from zipfile import ZipFile
import json
import re
import sys

import numpy as np
import pandas as pd

from market_sources import CACHE, TABLES

if (CACHE / 'deps').is_dir():
    sys.path.insert(0, str(CACHE / 'deps'))

MIN = pd.Timedelta(minutes=1)
CUT = pd.Timestamp('2026-12-25', tz='UTC')
NY = 'America/New_York'
LON = 'Europe/London'
UTC = 'UTC'
LIMITS = {
    'EURUSD': (.60, 2.00), 'USDJPY': (45, 280), 'USDCHF': (.45, 1.8),
    'USDCAD': (.70, 2.10), 'GBPUSD': (.80, 2.20), 'AUDUSD': (.30, 1.80),
    'NZDUSD': (.25, 1.60), 'USDTHB': (17, 58), 'USDCNH': (3.5, 12),
    'USDSGD': (.80, 2.3), 'bund': (75, 230), 'USDKRW': (600, 2500),
    'USDIDR': (5000, 30000), 'USDPHP': (25, 85), 'USDCNY': (3.5, 12),
}


def utc_index(ts):
    return pd.to_datetime(ts, unit='s', utc=True)


def price_change(x, minutes):
    """Difference between exact marks, no interpolation."""
    return x - x.shift(freq=MIN*minutes)


def clean_quote(x, pair, volume=True):
    low, high = LIMITS[pair]
    valid = x.close.between(x.low,x.high) & x.open.between(x.low,x.high)
    valid &= x.high.le(1.1*x.low) & x.low.ge(low) & x.high.le(high)
    if volume:
        valid &= x.volume.gt(0)
    else:
        valid &= x.high.gt(x.low)
    return valid


def parquet_spot(pair, width=5):
    """Last traded minute inside each UTC bucket, timestamped on bucket end."""
    pieces = []
    bad = 0
    with ZipFile(CACHE / (pair + '.zip')) as z:
        for member in sorted(z.namelist()):
            m = re.search(r'/1/[^/]+_1_(\d{4})-\d\d-\d\d_to_.+\.parquet$', member)
            if not m or int(m.group(1)) < 2009:
                continue
            d = pd.read_parquet(BytesIO(z.read(member)), engine='pyarrow')
            assert d.time.mod(60).eq(0).all() and d.time.is_monotonic_increasing
            valid = clean_quote(d, pair)
            bad += int((~valid).sum())
            d = d.loc[valid]
            ends = (d.time // (60 * width) + 1) * (60 * width)
            keep = ~ends.duplicated(keep='last')
            # An empty 5-minute bucket stays missing. No inter-bucket carry.
            v = pd.Series(d.close[keep].to_numpy(), index=utc_index(ends[keep]))
            pieces.append(v)
    x = pd.concat(pieces).sort_index()
    dups = x[x.index.duplicated(keep=False)]
    conflicts = dups.groupby(level=0).nunique()
    conflict = conflicts.index[conflicts.gt(1)]
    x = x.loc[~x.index.duplicated() & ~x.index.isin(conflict)]
    assert x.index.is_monotonic_increasing and x.index.is_unique
    return x.loc[(x.index>=pd.Timestamp('2009-12-01',tz=UTC)) & (x.index<CUT)], bad, len(conflict)


def yahoo(pair,width):
    code = pair if pair.endswith('USD') else pair[-3:]
    frequency = {5:'5m',30:'30m',60:'1h'}[width]
    src = json.loads((CACHE / f'{code}_{frequency}.json').read_text())['chart']['result'][0]
    assert src['meta']['symbol'] in {code+'=X', pair+'=X'} and src['meta']['dataGranularity'] in (frequency,f'{width}m')
    x = pd.DataFrame(src['indicators']['quote'][0],index=utc_index(src['timestamp']))
    ok = clean_quote(x, pair, False) & (x.index.minute%width==0) & (x.index.second==0)
    q = x.close[ok].copy()
    q.index += width*MIN
    assert q.index.is_monotonic_increasing and q.index.is_unique
    return q[q.index<CUT],int((~ok).sum()),0


def raw_future(symbol):
    f = pd.read_csv(CACHE/f'f_{symbol}.csv',index_col='DATETIME',parse_dates=True)
    f = f[['PRICE','PRICE_CONTRACT']].dropna().sort_index().loc['2009-12-01':]
    assert f.index.is_unique and f.PRICE.between(20, 250).all()
    return f


def carver_start(time, bar):
    # Before 2020 the fifteen-minute file follows NY + 5h wall time.
    # For most weeks this equals London, except at asymmetric DST changes.
    regular = time.tz_localize(LON).tz_convert(UTC)
    early = (bar==15) & (time.year<2020)
    corrected = (time-300*MIN).tz_localize(NY).tz_convert(UTC)
    return regular.where(~early, corrected)


def clock_trials(x, asset, ref, bar):
    """Test offset on the two feed regimes in regular trading hours.

    Compare contract-clean changes to an independently timed German ten-year
    CFD over every matched regular-hours interval, independently by DST.
    """
    x = x.between_time('08:00','16:00')
    x = x[(x.index.minute%bar == 0) & (x.index.second==0)].copy()
    x.index = carver_start(x.index, bar)
    delta = price_change(x.PRICE,bar)
    dx = delta.where(price_change(x.PRICE_CONTRACT,bar).eq(0)).dropna()
    dy = price_change(ref,bar).dropna()
    rows = []
    for lag in sorted(set([-60,-45,-30,-15,0,15,30,60,75,120])):
        z = pd.concat([dx.rename('main'),dy.shift(freq=-lag*MIN).rename('ref')],axis=1,join='inner')
        london=z.index.tz_convert(LON)
        mixed=((london.hour-z.index.tz_convert(NY).hour)%24==4)&(bar==15)&(london.year<2020)
        zone=np.where(mixed,'mixed',london.strftime('%Z'))
        for (year,dst), g in z.groupby([z.index.year,zone]):
            if len(g) < 50:
                continue
            r = g.main.corr(g.ref) if g.main.nunique()>1 and g.ref.nunique()>1 else np.nan
            rows.append(dict(asset=asset,reference='Bund CFD',year=year,zone=dst,width=bar,
                             clock_shift_min=lag,n=len(g),corr=r))
    return pd.DataFrame(rows)


def futures_clock(ref):
    out = []
    for k in ['BUND','SHATZ','BONO','OAT','CH10']:
        x = raw_future(k)
        for bar in [15,60]:
            out.append(clock_trials(x,k,ref,bar))
    rows = pd.concat(out,ignore_index=True)
    rows.to_csv(TABLES/'market_clock.csv',index=False,float_format='%.6f')
    return rows


def main():
    bund,bad,conflict=parquet_spot('bund')
    print('Bund proxy',bund.index.min(),bund.index.max(),len(bund),bad,conflict)
    d = futures_clock(bund)
    for key,g in d.groupby(['asset','width']):
        p=g.dropna()
        best=p.loc[p.groupby(['year','zone'])['corr'].idxmax()]
        print(key,' '.join(f'{r.year}{r.zone[0]}:{r.clock_shift_min}/{r.corr:.2f}/{r.n}' for r in best.itertuples()))


if __name__=='__main__':
    main()
