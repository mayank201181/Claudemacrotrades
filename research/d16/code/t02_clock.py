"""Public intraday clock triangulation outside all manufacturing release days."""
from io import BytesIO
import numpy as np
import pandas as pd
from common import blob, fetch
from t02_inputs import NY, WORK, DETAIL
from t02_events import C58


def es_quotes(events, nxt):
    url=('https://raw.githubusercontent.com/robcarver17/pysystemtrade/'
         'bbf5cf823e16be1cca27493a94099eb8cf33f6e7/data/futures/multiple_prices_csv/SP500.csv')
    book=pd.read_csv(fetch('SP500.csv',url),parse_dates=['DATETIME'],index_col='DATETIME')
    book=book.loc['2018-01-01':'2024-03-28']
    s=book.PRICE
    contract=book.PRICE_CONTRACT
    windows=pd.read_csv(BytesIO(blob(C58,'research/c58/tables/windows.csv.gz')),compression='gzip')
    ref=windows[windows.asset.eq('SPX') & windows.m60.notna()].copy()
    ref.index=pd.to_datetime(ref.time_utc,utc=True).dt.tz_convert(NY).dt.tz_localize(None)
    ref=ref[(ref.index.hour==10)&(ref.index.minute==0)&~ref.index.normalize().isin(events)]
    ref.index=ref.index.normalize()
    # Early segment is UTC, 09:00→10:00 close. Later files start at the
    # 09:30 NY opening auction. Resolve the vendor clock separately each day.
    keys=s.index.normalize().unique()
    first=s[s.notna() & (s.index.minute==30) & (s.index.hour>=13) & (s.index.hour<=15)]
    first=first.index.to_series().groupby(first.index.normalize()).first().reindex(keys)
    regular=keys<='2020-12-10'
    first.loc[regular]=(keys[regular]+pd.Timedelta('9h')).tz_localize(NY).tz_convert('UTC').tz_localize(None)
    full=first+pd.to_timedelta(np.where(regular,60,30),unit='min')
    last=full+pd.Timedelta('5h')
    # The NYSE cash session closes at 13:00 on these two release-window dates.
    short=['2018-07-03','2023-07-03']
    last.loc[short]=last.loc[short]-pd.Timedelta('3h')
    def at(arr,t): return pd.Series(arr.reindex(t).values,index=keys)
    p,h,c=at(s,first),at(s,full),at(s,last)
    cid=at(contract,first)
    h=h.where(at(contract,full)==cid)
    c=c.where(at(contract,last)==cid)
    late=at(s,full+pd.Timedelta('1h'))
    paired=pd.DataFrame({'idx':ref.m60,'es':h-p,'late':late-h}).dropna()
    check=[]
    for yr,b in paired.groupby(paired.index.year):
        check.append(dict(year=yr,n=len(b),aligned=b.idx.corr(b.es),one_hour_later=b.idx.corr(b.late)))
    report=pd.DataFrame(check)
    report.to_csv(DETAIL/'t02_es_clock.csv',index=False,float_format='%.5f')
    assert (report.aligned>.90).all() and (report.aligned>report.one_hour_later).all(),report
    start=p.reindex(events)
    out=pd.DataFrame(index=events)
    out['m30']=np.nan
    out['m60']=(h.reindex(events)/start-1)*1e4
    out['close']=(c.reindex(events)/start-1)*1e4
    same=at(contract,last).reindex(nxt).values==cid.reindex(events).values
    out['next']=((pd.Series(c.reindex(nxt).values,index=events)/start-1)*1e4).where(same & out.close.notna())
    out['source']='Carver ES H1'
    return out


def gold_checks(tape, ty, events):
    ends=ty.index[(ty.index.hour>=9)&(ty.index.hour<=13)&(~ty.index.normalize().isin(events))
                  &(ty.index>=tape.index.min())&(ty.index<=tape.index.max())]
    def delta(p,keys):
        return p.reindex(keys).values/p.reindex(keys-pd.Timedelta('5min')).values-1
    frame=pd.DataFrame({'ty':delta(ty,ends)},index=ends)
    for skew in [-60,-5,0,5,60]:
        frame[skew]=delta(tape,ends+pd.Timedelta(minutes=skew))
    out=[]
    for k,v in frame.dropna().groupby(lambda d:d.strftime('%Y-%m')):
        out.append(dict(month=k,n=len(v),**{str(s):v.ty.corr(v[s]) for s in [-60,-5,0,5,60]}))
    return pd.DataFrame(out)


if __name__=='__main__':
    from t02_marks import gold, futures
    dates=pd.read_csv(DETAIL/'t02_events.csv',parse_dates=['date']).date
    a=gold_checks(gold(),futures('TY'),dates)
    a.to_csv(DETAIL/'t02_xau_clock.csv',index=False,float_format='%.5f')
    print(a.round(2).to_string(index=False))
    m=es_quotes(pd.DatetimeIndex(dates),pd.DatetimeIndex(dates)+pd.offsets.BDay(1))
    print(m.groupby(m.index.year).count())
