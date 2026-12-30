"""Older commodity and Treasury contracts for the range study. Reuse D13's 23:00 labels."""
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import io
import pandas as pd
from common import get, audit, yahoo, ROOT, CUT

HISTORY = ('https://raw.githubusercontent.com/robcarver17/pysystemtrade/'
           'bbf5cf823e16be1cca27493a94099eb8cf33f6e7/data/futures/multiple_prices_csv/')
MAP = {'CL=F':'CRUDE_W','BZ=F':'BRENT_W','NG=F':'GAS_US','HO=F':'HEATOIL','GC=F':'GOLD',
       'SI=F':'SILVER','HG=F':'COPPER','PL=F':'PLAT','ZC=F':'CORN','ZS=F':'SOYBEAN',
       'ZW=F':'WHEAT','ZT=F':'US2','ZF=F':'US5','ZN=F':'US10','ZB=F':'US20',
       'ZM=F':'SOYMEAL','CT=F':'COTTON','SB=F':'SUGAR11','KC=F':'COFFEE','CC=F':'COCOA'}


@lru_cache(None)
def early(sym):
    name=MAP[sym]+'.csv'
    url=HISTORY+name
    q=pd.read_csv(io.BytesIO(get(url,'historic_'+name,timeout=65)),parse_dates=['DATETIME'],index_col=0)
    x=q.loc[(q.index.hour==23) & (q.index.year<=2012),'PRICE'].copy()
    x.index=x.index.normalize()
    x=x.sort_index().loc[:'2012-12-31']
    assert x.index.is_unique
    audit(sym+' legacy',x,url,'pysystemtrade 23:00 row date','legacy_'+sym,
          'PRICE, historical futures contract. Through 2012 only. No cross-source returns.')
    return x


@lru_cache(None)
def live(sym):
    from markets import price
    x = price(sym)
    if sym=='CT=F':
        weekend = x[x.index.weekday>=5]
        assert set(weekend.index.weekday)=={6} and weekend.isna().all()
        x = x[x.index.weekday<5]
    if sym=='BTC-USD':
        return x
    c = pd.read_csv(ROOT/'tables'/'12_closures.csv',parse_dates=['date'])
    dates=c.loc[c.ticker.eq(sym),'date']
    assert not x.loc[x.index.isin(dates)].notna().any()
    q=x.loc[~x.index.isin(dates)]
    audit(sym+' review',q,'Yahoo '+sym+' plus exchange_calendars','venue session date','review_'+sym,
          'See 12_closures.csv for calendar removals and proxies. Cotton also omits empty Sunday shells.')
    return q


if __name__=='__main__':
    def describe(k):
        try:
            a=early(k)
            print(k,a.first_valid_index(),a.last_valid_index(),a.isna().sum(),len(a),flush=True)
        except Exception as e:
            print(k,e,flush=True)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(describe,MAP))
