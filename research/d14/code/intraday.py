"""Intraday close stamps from C33 (b10de2c), with pinned input checksums.

Use exact timestamps. Quotes from the archived TU/TY files are not spliced
to delivery-month Yahoo prices inside a return.
"""
from functools import lru_cache
import hashlib
import io

import pandas as pd

from common import audit, get, gitfile, yahoo, CACHE

C33 = 'b10de2c4b4a95db5ecc7ab7349a35f8b288a5fba'
NY = 'America/New_York'
NAMES = {'ZT=F':'TU-5minHLV.csv','ZN=F':'TY-5minHLV.csv','^GSPC':'SPX_1min.csv'}


@lru_cache(None)
def five(ticker):
    """Return an exact grid of 5-minute bar ends (UTC), SPX sampled on the grid."""
    filename = NAMES[ticker]
    pins = pd.read_csv(io.BytesIO(gitfile(C33,'research/c33/sources/intraday_sources.csv')))
    row, = pins[pins.url.str.endswith('/'+filename)].itertuples()
    raw = get(row.url,filename,timeout=180)
    assert hashlib.sha256(raw).hexdigest()==row.sha256
    x = pd.read_csv(io.BytesIO(raw))
    if ticker == '^GSPC':
        t = pd.DatetimeIndex(pd.to_datetime(x.DateTime)).tz_localize(NY)
        day = yahoo(ticker).reindex(t.tz_localize(None).normalize())
        good = x.Close.between(day.low.to_numpy()-.05, day.high.to_numpy()+.05)
        good &= (t.hour*60 + t.minute > 570) & (t.hour*60 + t.minute <= 960)
    else:
        t = pd.DatetimeIndex(pd.to_datetime(x.Date+' '+x.Time,format='%m/%d/%Y %H:%M'))
        t = t.tz_localize('America/Chicago',ambiguous='NaT',nonexistent='NaT')
        good = (x.Volume.gt(0) | x.High.gt(x.Low)) & x.Close.between(x.Low,x.High)
    s = pd.Series(x.Close.where(good).to_numpy(),index=t.tz_convert('UTC'),name='close')
    s = s.loc[(s.index.minute%5==0)&s.index.notna()].sort_index().loc['2003':'2026-12-24']
    dup = s[s.index.duplicated(keep=False)].groupby(level=0)
    conflict = dup.nunique(dropna=False)>1
    s = s.loc[~s.index.duplicated()].mask(lambda a:a.index.isin(conflict[conflict].index))
    audit(ticker+' M5 archive',s.groupby(s.index.tz_localize(None).normalize()).last(),row.url,
          'UTC bar end, last valid per UTC day','m5_'+ticker,'use exact stamps only, no bridging across feeds')
    return s


if __name__ == '__main__':
    for name in NAMES:
        a = five(name)
        print(name, a.first_valid_index(), a.last_valid_index(), a.count(), flush=True)
