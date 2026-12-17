"""Check early H.10 observations against Dukascopy daily bids.

These are calendar-day marks, not 17 NY. Useful to verify early lows where
the Yahoo daily history is unavailable. No weekend synthetic observations.
"""
from concurrent.futures import ThreadPoolExecutor
import lzma
import struct

import pandas as pd

from fetch import CACHE, ROOT, fetch
from redteam_clock import h10
from market_access import DUKA


def annual(year):
    tag='dukadaily.bi5' if year==1991 else f'redteam_daily_{year}.bi5'
    url=f'{DUKA}{year}/BID_candles_day_1.bi5'
    raw=None if (CACHE/(tag+'.error')).exists() else fetch(tag,url,retries=1,timeout=11)
    meta=dict(source='Dukascopy daily bid',url=url,start=f'{year}-01-01',end=f'{year}-12-31',
              rows=0,notes='unavailable')
    if not raw:
        return None,meta
    marks=pd.DataFrame(list(struct.iter_unpack('>IIIIIf',lzma.decompress(raw))),
                       columns=['sec','open','close','low','high','vol'])
    marks.index=pd.Timestamp(year,1,1)+pd.to_timedelta(marks.pop('sec'),unit='s')
    bars=marks.loc[(marks.vol>0)&(marks.index.dayofweek<5),['open','close','low','high']]/1000
    assert bars.index.is_unique and bars.index.is_monotonic_increasing
    meta.update(rows=len(bars),notes='Active weekday bid bars, UTC day label. No weekend carry')
    return bars,meta


if __name__=='__main__':
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(annual,range(1991,2015)))
    frames=[frame for frame,_ in results if frame is not None]
    if not frames:
        raise RuntimeError('No live daily archive response. Preserve the dated coverage snapshot.')
    bars=pd.concat(frames)
    refs=pd.DataFrame([meta for _,meta in results])
    fed=h10()
    for i,row in refs.iterrows():
        data=bars.loc[(bars.index.year==int(row.start[:4]))]
        if not len(data):
            continue
        both=data.join(fed.rename('fed'),how='inner')
        within=both.fed.between(both.low,both.high)
        co=both.close.diff().corr(both.fed.diff())
        refs.loc[i,'notes']+=f'. H.10 noon inside range {within.sum()}/{len(within)}, same-day change correlation {co:.3f}'
    (ROOT/'work'/'redteam').mkdir(parents=True,exist_ok=True)
    bars.index.name='date'
    bars.to_csv(ROOT/'work'/'redteam'/'day.csv')
    refs.to_csv(ROOT/'redteam_day_coverage.csv',index=False)
    print(refs.drop(columns='url').to_string(index=False))
