"""Historical high–low coverage for FX. No change to membership, paths or grade.

Augment only missing daily scales. Use Dukascopy bid high and low over the last
20 available non-flat weekdays STRICTLY before the reference fix, within 40
calendar days. High/low is invariant to quote inversion. Keep any incomplete
basket on its published absolute-close scale without dropping any constituent.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import lzma
from pathlib import Path
import struct
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd

T = Path('tables')
CACHE = Path('.cache/dukascopy')
RAW = 'https://datafeed.dukascopy.com/datafeed/'
PINS = {
    # Daily data snapshots with verified headers. No return signs used in selection.
    'AUDUSD_1997': '8bb0eda5d181dfdb936d7b0dfe4b37d184e2fc81e5755ebde36e49862868bb1b',
    'AUDUSD_2005': '3021e0df0c42f9b7eea23004d73e8d4aba9d920348b62a31e4fed7e36e5c4ced',
    'EURUSD_1999': '47e5cdc517c044bc19974d25fb735deb1d4e13a430947d23f054c1b47d39d9f7',
    'GBPUSD_1992': '1090a66bbbb7eae9ea604c153cdad9ea6b0f5f29e151b74fe8fae26a89747732',
    'NZDUSD_1997': 'd021b46a75844056a305c8918b5186b260c25c44183718abe126ecbd0f5478be',
    'USDCAD_1994': 'e14397781640dda81bc7d456db4ad5975a1e3f8d439ab64ce6bc47c97090ec64',
    'USDCAD_1997': 'f413e279e7be4b252b3bb2d097e42c99e0653f9b547beb4ee4184907ebf32e26',
    'USDCAD_2001': '3e01712fa6bf1ffa24a3c2422427d398e34cf1d0e27269bba597edab8b3d3a0a',
    'USDCHF_1996': '2694927e746cfc3f8a2ed9084576565e5020f65a1f2b9375d0bbab24d4528fa7',
    'USDCHF_1999': '57d01fc36e67dc483b701ba02467c3cf1f85336deb39aeb7bc55dc02313c128f',
    'USDJPY_1995': '7744ea5bfc3111290c320f4b05830d9a55f614a765caeb616e7c600b15e4053d',
    'USDNOK_1992': 'bb4c41dd6705072123e90467876891cc99495d77e5b9f9197c8acfc602f0836a',
    'USDSEK_1992': '0144f576cd8664188dc1ebf356c0d56f2c22fd82237b67819810cce40d1709b0',
    'USDSGD_1997': '60a6adb40020adac99c9273f80c9bfdb79a5007065eb08982a6009f95b6dcbf3',
    'USDSGD_2001': '3432b562ab200c102ac5c5b60a95b64e618c68f0eb6347b56132a4d67141d704',
    'USDZAR_1996': '0789336c7ec904ad5b26a4769788a947d6432158b6aa815c594b2b85d6365817',
    'USDZAR_1997': '44d0868d705629d5da0d89b45ec8f53d8bb965f8be91128cd2ae06536c535d51',
}


def fetch(file):
    s,year = file.split('_')
    path = CACHE/(file+'.bi5')
    url = f'{RAW}{s}/{year}/BID_candles_day_1.bi5'
    if not path.exists():
        for attempt in range(3):
            try:
                q = Request(url,headers={'User-Agent':'Mozilla/5.0'})
                with urlopen(q,timeout=50) as r:
                    data = r.read()
                assert sha256(data).hexdigest()==PINS[file]
                path.write_bytes(data)
                break
            except OSError:
                if attempt==2:
                    raise
    assert sha256(path.read_bytes()).hexdigest()==PINS[file]
    return dict(file=file,url=url,sha256=PINS[file],
                accessed_utc=datetime.fromtimestamp(path.stat().st_mtime,timezone.utc).isoformat())


def range_ledger(inputs):
    daily = []
    for row in inputs.itertuples():
        if pd.notna(row.adr20):
            continue
        symbol = row.symbol+'USD' if row.symbol in ('GBP','EUR','AUD','NZD') else 'USD'+row.symbol
        key = f'{symbol}_{row.date.year}'
        if key not in PINS:
            continue
        # Dukas candles are big-endian seconds from 1 Jan, OHLC stored as
        # open, close, low, high in integer points, followed by float volume.
        data = lzma.decompress((CACHE/(key+'.bi5')).read_bytes())
        q = pd.DataFrame(struct.iter_unpack('>5if',data),columns=['t','open','close','low','high','volume'])
        q['date'] = pd.Timestamp(row.date.year,1,1)+pd.to_timedelta(q.t,unit='s')
        assert q.date.is_unique and q.date.is_monotonic_increasing and q.t.mod(86400).eq(0).all()
        ok = q.low.gt(0)&q.high.gt(q.low)&q.high.lt(q.low*1.5)
        ok &= q.open.between(q.low,q.high)&q.close.between(q.low,q.high)
        ok &= q.date.lt(row.date)&q.date.ge(row.date-pd.Timedelta(days=40))&q.date.dt.weekday.lt(5)
        q = q[ok].tail(20).copy()
        q['daily_span_pct'] = 100*(q.high/q.low-1)
        daily.append(q[['date','high','low','daily_span_pct']].assign(
            symbol=row.symbol,month=row.month,entry=row.date,file=key))
    q = pd.concat(daily,ignore_index=True)
    assert q.date.lt(q.entry).all()
    q.to_csv(T/'2_duka_days.csv',index=False,float_format='%.10g')
    return q


def main():
    CACHE.mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(3) as pool:
        receipts = pd.DataFrame(pool.map(fetch,PINS))
    receipts.to_csv(T/'2_duka_sources.csv',index=False)
    a = pd.read_csv(T/'2_members.csv',parse_dates=['date'])
    a = a[a.month.str.endswith('-12')][['month','symbol','date','adr20','mean_abs20','worst_net','best_net']]
    days = range_ledger(a)
    data = days.groupby(['month','symbol']).daily_span_pct.agg(['mean','count'])
    a = a.join(data,on=['month','symbol'])
    a['adr_supplement'] = a.adr20.fillna(a['mean'].where(a['count'].eq(20)))
    a['source'] = np.select([a.adr20.notna(),a.adr_supplement.notna()],['Yahoo','Dukascopy'],'unavailable')
    a['worst_adr'] = a.worst_net/a.adr_supplement
    a['best_adr'] = a.best_net/a.adr_supplement
    a.to_csv(T/'2_range_legs.csv',index=False,float_format='%.10g')
    b = a.groupby('month').agg(n=('symbol','size'),available=('adr_supplement','count'),
                               augmented=('adr_supplement','mean'))
    b['augmented'] = b.augmented.where(b.n.eq(b.available))
    p = pd.read_csv(T/'2_paths.csv')
    p = p[p['sample'].eq('D14')].set_index('month')
    b = b.join(p[['worst_net','best_net','net5','adr20','abs20']])
    b['scale_pct'] = b.augmented.fillna(b.abs20)
    b['basis'] = np.select([b.adr20.notna(),b.augmented.notna()],['original H-L','extended H-L'],'abs close')
    b['worst_units'] = b.worst_net/b.scale_pct
    b['best_units'] = b.best_net/b.scale_pct
    np.testing.assert_allclose(b.augmented[b.adr20.notna()],b.adr20.dropna())
    b.to_csv(T/'2_path_scales.csv',float_format='%.10g')
    print(a.source.value_counts(),b.basis.value_counts(),sep='\n')


if __name__=='__main__':
    main()
