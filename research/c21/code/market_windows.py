"""Build the event-only price panel. No prices are carried forward.

All overnight and close returns use two endpoints on one feed. Market matching
uses the calendar alone. The walk attaches signed directions in market_stats.
"""
import numpy as np
import pandas as pd
from design import NY,RULES
from sources import D,T,save
from tapes import make_book,MIN

NAMES={'ADP Non-Farm Employment Change','Non-Farm Employment Change','Average Hourly Earnings m/m',
       'Unemployment Rate','JOLTS Job Openings'}
HORIZONS=['pre60','m30','m60','close','next','control30','control60']


def schedule():
    us=pd.read_csv(D/'other_releases.csv',parse_dates=['time_utc'])
    us=us.sort_values('time_utc').set_index('time_utc')
    hist=pd.read_csv(T/'walk.csv',parse_dates=['time_utc','last_input'])
    hist=hist[(hist.run=='all')&hist.surprise.notna()]
    all_times=hist.time_utc.drop_duplicates().sort_values()
    rows=[]
    for t in all_times:
        def others(s):
            return '|'.join(r for r in s.event if r not in NAMES)
        extras=others(us.loc[t:t])
        first=us.loc[t+MIN:t+59*MIN]
        ref=None
        for k in range(1,11):
            prior=t.tz_convert(NY)-pd.DateOffset(days=k)
            u=prior.tz_convert('UTC')
            if prior.dayofweek<5 and us.loc[u-60*MIN:u+59*MIN].empty:
                ref=u
                break
        rows.append([t,t.tz_convert(NY),ref,extras,'|'.join(first.event)])
    table=pd.DataFrame(rows,columns=['time_utc','local','control','also_at_release','inside_60'])
    save(table,'market_times')
    # Possible origins depend on information date and rule. Only an exact
    # final update can be the start. Calendar-only models have no new flow.
    f=hist[hist.precise.eq(True)&hist.ready&hist.last_input.notna()].copy()
    f['session_gap']=[np.busday_count(a.tz_convert(NY).date(),b.tz_convert(NY).date())
                      for a,b in zip(f.last_input,f.time_utc)]
    f['usable']=f.session_gap.between(0,2)&f.last_input.lt(f.time_utc)
    save(f[['release','point','period','model','time_utc','last_input','session_gap','usable','origin']],
         'market_origins')
    origins=f.drop_duplicates(['time_utc','last_input'])
    return table,origins


def close_at(times,hour,next_day=False):
    # Next weekday, with no search for a later close after an unavailable day.
    dates=times.tz_convert(NY).tz_localize(None).normalize()
    if next_day:
        dates=dates+pd.offsets.BDay(1)
    return (dates+pd.Timedelta(hours=hour)).tz_localize(NY).tz_convert('UTC')


def lookup(tape,t0,t1,short):
    q=tape.q
    a=q.reindex(t0).to_numpy()
    b=q.reindex(t1).to_numpy()
    good=np.isfinite(a)&np.isfinite(b)&(t1>t0)
    if short:
        width=short//tape.step
        if width*tape.step!=short:
            good[:]=False
        else:
            # Require the entire interval, including a completed anchor bar.
            good &= (q.index.get_indexer(t1)-q.index.get_indexer(t0)==width)
    return a,b,good


def returns(asset,book,t0,t1,short,h):
    vals=np.full(len(t0),np.nan)
    src=np.full(len(t0),'',dtype=object)
    start=np.full(len(t0),np.nan)
    finish=np.full(len(t0),np.nan)
    for tape in book:
        end=close_at(t0,tape.close,h=='next') if t1 is None else t1
        a,b,good=lookup(tape,t0,end,short)
        m=good&~np.isfinite(vals)
        src[m]=tape.name
        start[m]=a[m]
        finish[m]=b[m]
        vals[m]=100*(b[m]-a[m]) if asset=='US10Y' else 10000*(b[m]/a[m]-1)
    return vals,src,start,finish


def run():
    schedule_df,orig=schedule()
    books,daily=make_book()
    t=pd.DatetimeIndex(schedule_df.time_utc)
    c=pd.DatetimeIndex(schedule_df.control)
    windows={'pre60':(t-60*MIN,t,60),'m30':(t,t+30*MIN,30),'m60':(t,t+60*MIN,60),
             'close':(t,None,None),'next':(t,None,None),
             'control30':(c,c+30*MIN,30),'control60':(c,c+60*MIN,60)}
    market=[]
    drift=[]
    for asset,book in books.items():
        unit='yield_bp' if asset=='US10Y' else 'price_bp'
        f=pd.DataFrame({'time_utc':t,'asset':asset,'unit':unit})
        for h,(a,b,num) in windows.items():
            r,src,start,finish=returns(asset,book,a,b,num,h)
            f[h]=r
            f[h+'_feed']=src
            if h in ('m30','m60'):
                f[h+'_from']=start
                f[h+'_to']=finish
        market.append(f)
        # The first mark is the last completed pre-input bar. Also separate
        # the reaction to that input from subsequent drift when possible.
        a=pd.DatetimeIndex(orig.last_input)
        b=pd.DatetimeIndex(orig.time_utc)
        r,src,first,end=returns(asset,book,a,b,None,'drift')
        r30,src30,_,_=returns(asset,book,a+30*MIN,b,None,'drift')
        drift.append(pd.DataFrame(dict(time_utc=b,last_input=a,asset=asset,unit=unit,drift=r,
                     feed=src,first=first,end=end,after30=r30,after30_feed=src30)))
    d=t.tz_convert(NY).tz_localize(None).normalize()
    for asset,quotes in daily.items():
        u='yield_bp' if asset.startswith('CMT') else 'price_bp'
        f=pd.DataFrame({'time_utc':t,'asset':asset,'unit':u})
        def change(end):
            start=quotes.shift(1)
            v=100*(end-start) if u=='yield_bp' else 10000*(end/start-1)
            return v.reindex(d).values
        f['close']=change(quotes)
        f['next']=change(quotes.shift(-1))
        f['close_feed']=f['next_feed']=asset
        market.append(f)
    df=pd.concat(market,ignore_index=True)
    df['basis']=np.where(df.asset.isin(daily),'prior_session_close','pre_release')
    save(df,'market_windows')
    dd=pd.concat(drift,ignore_index=True)
    save(dd[dd.drift.notna()|dd.after30.notna()],'drift')
    print(df.groupby('asset')[HORIZONS].count())
    print(df.groupby('asset')[HORIZONS].agg(lambda x:x.abs().max()).round(2))


if __name__=='__main__':
    run()
