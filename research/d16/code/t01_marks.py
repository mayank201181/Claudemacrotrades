"""Exact PMI marks and C12 state. No forward/backward fill on the price grid."""
from io import BytesIO
import json
import re
from zipfile import ZipFile

import exchange_calendars as xc
import numpy as np
import pandas as pd

from common import AUDIT, END, FIELDS, NY, nearest, state
from t01_inputs import CACHE, OUT

ASSETS=['AUDUSD','USDCNH','HG','HSCEI']
HKT='Asia/Hong_Kong'
MIN=pd.Timedelta(minutes=1)
FX={'AUDUSD','USDCNH'}
CODES={'AUDUSD':'232741'}


def price_series(asset, grid):
    chunks=[]
    with ZipFile(CACHE/(asset+'.zip')) as z:
        for name in sorted(z.namelist()):
            y=re.search(r'/%s/[^/]+_%s_(\d{4})-.*\.parquet$'%(grid,grid),name)
            if not y or int(y.group(1)) < (2010 if grid=='1' else 2000):
                continue
            frame=pd.read_parquet(BytesIO(z.read(name)))
            valid=(frame.volume.gt(0) & frame.close.between(frame.low,frame.high)
                   & frame.open.between(frame.low,frame.high) & frame.low.gt(0)
                   & frame.high.lt(1.1*frame.low if grid=='1' else 1.5*frame.low))
            idx=pd.to_datetime(frame.time,unit='s',utc=True)
            if grid=='1':
                # PMI clocks and end marks are in the first three UTC hours,
                # except the HK cash close. Timestamp minutes by completion.
                idx=idx+MIN
                valid &= idx.dt.hour.isin([0,1,2,3,4,8])
            chunks.append(pd.Series(frame.close.where(valid).values,index=idx).loc[valid.values])
    result=pd.concat(chunks).sort_index()
    dup=result[result.index.duplicated(keep=False)]
    clashes=dup.groupby(level=0).nunique()
    return result[~result.index.duplicated() & ~result.index.isin(clashes.index[clashes>1])]


def daily(asset):
    # OANDA daily starts at NY17 and finishes the following calendar day.
    source=price_series(asset,'D')
    tick=source.index.tz_convert(NY)
    assert (tick.hour==17).all() and (tick.minute==0).all()
    source.index=tick.tz_localize(None).normalize()+pd.Timedelta(days=1)
    source=source.loc['2009-01-01':END]
    is_fx=asset in FX
    tag='1h' if is_fx else '1d'
    q=json.loads((CACHE/(asset+tag+'.json')).read_text())['chart']['result'][0]
    idx=pd.to_datetime(q['timestamp'],unit='s',utc=True)
    assert q['meta']['symbol']==dict(HG='HG=F',HSCEI='^HSCE',AUDUSD='AUDUSD=X',USDCNH='CNH=X')[asset]
    h=pd.Series(q['indicators']['quote'][0]['close'],index=idx)
    if is_fx:
        t=h.index.tz_convert(NY)
        h=h[(t.hour==16)&(t.minute==0)].copy()
        h.index=h.index.tz_convert(NY).tz_localize(None).normalize()
        match=(h/source-1).dropna().abs()
        assert len(match)>=400 and match.quantile(.95)<.002
        x=pd.concat([source.loc[:'2026-12-10'],h.loc['2026-12-11':END]])
        dates=pd.bdate_range(x.index[0],END)
        dates=dates[~dates.strftime('%m-%d').isin(['01-01','12-25'])]
    else:
        h.index=idx.tz_convert(q['meta']['exchangeTimezoneName']).tz_localize(None).normalize()
        x=h.loc[:END]
        # HG regular settlement grid uses US cash sessions plus dated extra settles.
        # Blanks outside these calendars are not counted as trading days.
        cal=xc.get_calendar('XHKG' if asset=='HSCEI' else 'XNYS',
                            start='2009-01-01',end=END)
        dates=cal.sessions.union(x.index[x.notna()])
    assert x.index.is_unique
    return x.reindex(dates).rename(asset),source


def ret(a,b):
    return 1e4*(b/a-1) if pd.notna(a) and pd.notna(b) else np.nan


def events():
    events=pd.read_csv(OUT/'t01_events.csv',parse_dates=['official_utc','private_utc'])
    assert len(events)==203 and events.period.is_unique
    rows=[]; close_audit=[]; summary=[]; targets=[]; gaps=[]
    for asset in ASSETS:
        close,reference=daily(asset)
        minutes=price_series(asset,'1')
        marks=state(close,CODES.get(asset), early=asset in ('HG','HSCEI'))
        targets.append(dict(asset=asset,asof=END,**marks.loc[END]))
        cal=xc.get_calendar('XHKG',start='2009-01-01',end=END)
        for dt in AUDIT:
            v=close.get(dt,np.nan)
            close_audit.append(dict(asset=asset,date=dt,close=v,status=(
                'observed' if pd.notna(v) else 'blank' if dt in close.index else 'closed')))
        gaps.extend(dict(asset=asset,date=dt) for dt in close.index[close.isna()])
        summary.append(dict(asset=asset,minute_start=minutes.index[0],minute_last_kept=minutes.index[-1],
                            daily_start=close.first_valid_index(),daily_end=close.last_valid_index(),
                            gaps=int(close.isna().sum()),oanda_daily_end=reference.last_valid_index()))
        for role in ('official','private'):
            for e in events.itertuples(index=False):
                t=getattr(e,role+'_utc')
                day=t.tz_convert(HKT).tz_localize(None).normalize()
                i=close.index.searchsorted(day)
                if i==0 or i>=len(close):
                    continue
                trading_day=day==close.index[i]
                pre_day=close.index[i-1]
                next_day=close.index[i+int(trading_day)]
                first_day=close.index[i]
                c=close.loc[first_day]
                c0=close.loc[pre_day]
                c1=close.loc[next_day]
                pair=e.eligibility=='pair'
                agree=e.official_surprise*e.private_surprise>0
                group=('agree' if agree else 'disagree') if pair else e.eligibility
                notice=e.official_surprise if role=='official' else e.private_surprise
                side='beat' if notice>0 else 'miss' if notice<0 else 'flat' if notice==0 else 'unknown'
                # A completed bar with end t covers [t-1min,t). Exact marks only.
                start=minutes.get(t,np.nan)
                half=minutes.get(t+30*MIN,np.nan)
                hour=minutes.get(t+60*MIN,np.nan)
                if asset=='HSCEI':
                    end=cal.session_close(day) if cal.is_session(day) else pd.NaT
                    terminal=minutes.get(end,np.nan)
                else:
                    end=(day+pd.Timedelta(hours=17)).tz_localize(NY).tz_convert('UTC')
                    terminal=reference.get(day,np.nan)
                if not trading_day and asset!='HG':
                    # No same-day bar if market never opened.
                    start=terminal=np.nan
                clean=(role=='private' or e.private_utc>=t+60*MIN or e.private_utc<t)
                record=dict(asset=asset,release=role,period=e.period,date=day,side=side,
                            pair_status=group,clock_utc=t,close_utc=end,prior=pre_day,
                            concurrent_private_60m=not clean,
                            pre_price=start,price_30=half,price_60=hour,price_close=terminal,
                            m30=ret(start,half),m60=ret(start,hour),intraday_close=ret(start,terminal),
                            previous_price=c0,close=c if trading_day else np.nan,
                            d0=ret(c0,c) if trading_day else np.nan,
                            next_session=next_day,next_close=c1,
                            d1=ret(c,c1) if trading_day else np.nan,
                            reopen=ret(c0,c1) if not trading_day else np.nan,
                            **marks.loc[pre_day,FIELDS])
                rows.append(record)
        print(asset,summary[-1],flush=True)
    data=pd.DataFrame(rows)
    data.to_csv(OUT/'t01_marks.csv',index=False,float_format='%.7f')
    pd.DataFrame(close_audit).to_csv(OUT/'t01_closes.csv',index=False,float_format='%.7f')
    pd.DataFrame(summary).to_csv(OUT/'t01_dates.csv',index=False)
    pd.DataFrame(gaps).to_csv(OUT/'t01_blanks.csv',index=False)
    targets=pd.DataFrame(targets).set_index('asset')
    targets.to_csv(OUT/'t01_today.csv',float_format='%.7f')
    near=[]
    turns=[]
    for (asset,role),p in data.groupby(['asset','release']):
        # Keep past setups even where subsequent outcomes are missing.
        sample=p[p.pair_status.isin(['agree','disagree'])]
        near.append(nearest(sample,targets.loc[asset]))
        for r in p.itertuples():
            for tag,left,right,move in [('d0',r.prior,r.date,r.d0),('d1',r.date,r.next_session,r.d1),
                                         ('reopen',r.prior,r.next_session,r.reopen)]:
                if left.year!=right.year and pd.notna(move):
                    # Consecutive exchange sessions straddle year-end. The last
                    # session of December is the window start, hence leg 1 = 0.
                    turns.append(dict(asset=asset,release=role,period=r.period,window=tag,
                                      start=left,last_dec_close=left,end=right,
                                      to_dec_close_bp=0,from_dec_close_bp=move))
    pd.concat(near).to_csv(OUT/'t01_nearest.csv',index=False,float_format='%.5f')
    pd.DataFrame(turns).to_csv(OUT/'t01_turn.csv',index=False,float_format='%.5f')


if __name__=='__main__':
    events()
