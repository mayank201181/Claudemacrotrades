"""Recreate C45 front-contract clocks for new Spain-through-Germany endpoints."""
from io import BytesIO
from zipfile import ZipFile
from functools import lru_cache
from hashlib import sha256
import re
import numpy as np
import pandas as pd
from t10_inputs import W,D,c45
from t10_calendar import XE,FX,BER,NY
from common import END

HASH='4f148a84e4f024eeabb2171464c30c896eeeab07cba1e0d23e3a0306c0355820'
FUT={'FGBL':'BUND','FGBS':'SHATZ'}
FXNAME='EURUSD'
OTHER='Bund CFD'
ASSETS=['EURUSD','FGBS','FGBL',OTHER]
MIN=pd.Timedelta(minutes=1)


def roster():
    file=D/'t10_events.csv'
    assert sha256(file.read_bytes()).hexdigest()==HASH
    frame=pd.read_csv(file,index_col='period',parse_dates=['date','de_date','fr_date'])
    for col in ['stamp','de_utc','fr_utc']:frame[col]=pd.to_datetime(frame[col],utc=True)
    return frame[frame.gap.notna()].copy()


@lru_cache(None)
def raw(k):
    d=pd.read_csv(W/('f_'+FUT[k]+'.csv'),index_col='DATETIME',parse_dates=True)
    d=d.dropna(subset=['PRICE','PRICE_CONTRACT']).sort_index()
    assert d.index.is_unique
    return d


def futures(k):
    """C45 market_tapes.futures_tapes with the precomputed clock checks."""
    c=c45('tables/market_clock')
    d=raw(k)
    for w in (15,60):
        trial=c[(c.asset==FUT[k])&(c.width==w)]
        ok=trial[(trial.clock_shift_min==w)&(trial.n>=200)&(trial['corr']>.40)&
                 trial['corr'].eq(trial.groupby(['year','zone'])['corr'].transform('max'))]
        allowed=set(zip(ok.year,ok.zone))
        a=d[(d.index.second==0)&(d.index.minute%w==0)].between_time('06:00','20:59').copy()
        idx=a.index
        if w==15:
            t=(idx-300*MIN).tz_localize(NY).tz_convert('UTC')
            possible=t.year.isin([2010,2011,2012,2013,2014,2017,2018,2019])
        else:
            t=idx.tz_localize('Europe/London').tz_convert('UTC')
            possible=t.year>=2022
        uk=t.tz_convert('Europe/London')
        mix=((uk.hour-t.tz_convert(NY).hour)%24==4)&(w==15)&(uk.year<2020)
        zones=np.where(mix,'mixed',uk.strftime('%Z'))
        keep=np.array([(y,z) in allowed for y,z in zip(t.year,zones)]) & possible
        a.index=t+w*MIN
        a=a.loc[keep]
        yield f'Carver {w}m',w,a.PRICE,a.PRICE_CONTRACT
    left=pd.Timestamp('2025-09-01' if k=='FGBS' else '2026-09-01',tz='UTC')
    for f in sorted(W.glob('EUREX_'+k+'_*_M.parquet')):
        expiry=f.name.split('_')[2]
        right=pd.Timestamp(expiry,tz='UTC')-pd.offsets.BDay(5)
        a=pd.read_parquet(f)
        a.index=pd.to_datetime(a.time,utc=True)+MIN
        a=a[(a.index>left)&(a.index<=right)]
        assert a.index.is_unique and a.close.between(a.low,a.high).all()
        yield 'Eurex 1m '+expiry,1,a.close,None
        left=right


def oanda(k):
    file=D/'.cache/t01/EURUSD.zip' if k==FXNAME else W/'bund.zip'
    pieces=[]
    with ZipFile(file) as z:
        for name in sorted(z.namelist()):
            m=re.search(r'/1/[^/]+_1_(\d{4})-\d\d-\d\d_to_.+\.parquet$',name)
            if not m or int(m.group(1))<2009:continue
            a=pd.read_parquet(BytesIO(z.read(name)))
            lo,hi=(.6,2) if k==FXNAME else (75,230)
            ok=a.volume.gt(0)&a.close.between(a.low,a.high)&a.open.between(a.low,a.high)
            a=a[ok & a.high.le(1.1*a.low)&a.low.ge(lo)&a.high.le(hi)]
            ends=(a.time//300+1)*300
            keep=~ends.duplicated(keep='last')
            pieces.append(pd.Series(a.close[keep].values,index=pd.to_datetime(ends[keep],unit='s',utc=True)))
    v=pd.concat(pieces).sort_index()
    dup=v[v.index.duplicated(keep=False)].groupby(level=0).nunique()
    v=v.loc[~v.index.duplicated()&~v.index.isin(dup[dup>1].index)]
    return v.loc['2009-12-01':]


def mark(d,k):
    if k==FXNAME:zone,m=NY,1020
    else:zone,m=BER,1035 if k==OTHER else 1320
    return (d+m*MIN).tz_localize(zone).tz_convert('UTC')


def diff(x,a,b):
    if pd.isna(a) or pd.isna(b):return np.nan
    return 10000*np.log(x.get(b,np.nan)/x.get(a,np.nan))


def good_hour(x,t,w):
    idx=pd.date_range(t,periods=60//w+1,freq=w*MIN)
    return x.reindex(idx).notna().all()


def matched(k,a,r,x,w,c):
    s=r.stamp
    g=r.de_utc
    cal=FX if k==FXNAME else XE
    n=r.fx_lag if k==FXNAME else r.de_lag
    p=cal.searchsorted(r.date)
    out={}
    if pd.isna(x.get(s,np.nan)):return out
    if not np.isfinite(n) or not cal[p]==r.date:return out
    for days in (1,2):
        end=cal[p+days]
        closes=[mark(day,k) for day in cal[p:p+days+1]]
        if any(pd.isna(x.get(t)) for t in closes):continue
        if c is not None and c.get(s)!=c.get(closes[-1]):continue
        out['C'+str(days)]=diff(x,s,closes[-1])
    if pd.isna(g) or g<=s or n>2:return out
    interim=[mark(day,k) for day in cal[p:p+int(n)]]
    if any(pd.isna(x.get(t)) for t in interim):return out
    if c is not None and c.get(s)!=c.get(g):return out
    if not good_hour(x,g,w):return out
    if c is not None and c.get(s)!=c.get(g+60*MIN):return out
    out['de_pre']=diff(x,s,g)
    out['de_h1']=diff(x,g,g+60*MIN)
    out['through_de60']=diff(x,s,g+60*MIN)
    if w<=30:
        out['through_de30']=diff(x,s,g+30*MIN)
    return out


def controls(s,x,w,c,banned,cal):
    # Robustness for FX and German futures. Use raw quote differences
    # to avoid counting equal tick moves as wins on denominator effects.
    prev=[]
    days=cal[cal<s.tz_convert(BER).tz_localize(None).normalize()][-15:][::-1]
    for day in days:
        if day in banned:continue
        b=(day+pd.Timedelta(hours=s.tz_convert(BER).hour)).tz_localize(BER).tz_convert('UTC')
        if not good_hour(x,b,w):continue
        if c is not None and c.get(b)!=c.get(b+60*MIN):continue
        prev.append((b,round(x[b+60*MIN]-x[b],7)))
        if len(prev)==5:break
    return prev


def build(k,e,ledger):
    subset=ledger[ledger.asset.eq('EUR' if k==FXNAME else k)].copy()
    z=e.copy()
    for h,col in [('30m','m30'),('60m','m60'),('close','C0'),('daily','daily')]:
        f=subset[subset.horizon.eq(h)].set_index('period')
        assert f.index.is_unique
        for old,new in [('change',col),('ordinary','nonrelease_'+col),('source','source_'+col),
                        ('end','end_'+col),('start','start_'+col)]:
            z[new]=f[old]
    z['hour_close']=z.C0-z.m60
    z['asset']=k
    z['lag']=z.fx_lag if k==FXNAME else z.de_lag
    z[['C1','C2','de_pre','de_h1','through_de30','through_de60']]=np.nan
    if k in FUT:tapes=list(futures(k))
    else:tapes=[('OANDA',5,oanda(k),None)]
    c60=subset[subset.horizon.eq('60m')].set_index('period')
    z['prior_60_start']=pd.to_datetime(c60.control_start,utc=True)
    all_clocks=c45('inputs/events')
    flash=c45('inputs/indicators')
    times=pd.concat([all_clocks.loc[all_clocks.release.isin(['es','fr','de','ea','ec']),'time_utc'],
                     flash.loc[flash.series.isin(['dem','frm']),'time_utc']])
    banned=set(pd.to_datetime(times,utc=True).dt.tz_convert(BER).dt.tz_localize(None).dt.normalize())
    year=[]
    audit=[]
    z[['quote_move','prior_quote_move','five_median','pre60']]=np.nan
    z['five_clocks']=''
    for source,w,x,contract in tapes:
        matched30=matched60=matched0=0
        if k==FXNAME:
            from t01_scan import read
            d=read(k)
            d=d.loc[d['mark'].eq('OANDA'),'c'].dropna()
            d.index=pd.DatetimeIndex([mark(t,k) for t in d.index])
            d=d.loc[x.index.min():x.index.max()]
            paired=(d-x).dropna()
            assert len(paired)>=4300 and paired.abs().max()<1e-9
            # Fill missing close endpoints only with OANDA daily marks,
            # including the early closes on 31 Dec 2014 and 2015.
            patch=d[~d.index.isin(x.index)]
            patch.to_csv(D/'t10_fx_patch.csv',index_label='NY_close_label_utc',header=['daily'])
            x=x.combine_first(patch)
        for period,r in z[z.source_m60.eq(source)].iterrows():
            s=r.stamp
            for delta,t in [(r.m60,s+60*MIN),(r.m30,s+30*MIN),(r.C0,mark(r.date,k))]:
                if pd.notna(delta):
                    derived=diff(x,s,t)
                    assert np.isclose(delta,derived,atol=1e-6),(k,source,period,delta,derived)
            z.loc[period,'quote_move']=round(x[s+60*MIN]-x[s],7)
            z.loc[period,'pre60']=c60.at[period,'pre60']
            t=r.prior_60_start
            if pd.notna(t):
                assert np.isclose(diff(x,t,t+60*MIN),r.nonrelease_m60,atol=1e-6)
                z.loc[period,'prior_quote_move']=round(x[t+60*MIN]-x[t],7)
            hist=controls(s,x,w,contract,banned,FX if k==FXNAME else XE)
            if len(hist)==5:
                z.loc[period,'five_median']=np.median([abs(v) for _,v in hist])
                z.loc[period,'five_clocks']='|'.join(t.strftime('%F') for t,_ in hist)
            matched60+=1
            matched30+=int(pd.notna(r.m30))
            matched0+=int(pd.notna(r.C0))
            vals=matched(k,period,r,x,w,contract)
            for col,v in vals.items():
                z.loc[period,col]=v
                if col in ['de_h1']:continue
                cal=FX if k==FXNAME else XE
                if col in ['C1','C2']:
                    b=mark(cal[cal.searchsorted(r.date)+int(col[-1])],k)
                elif col=='de_pre':b=r.de_utc
                else:b=r.de_utc+(30 if col=='through_de30' else 60)*MIN
                if b.year==s.year:continue
                final=mark(cal[cal.year==s.year][-1],k)
                before,after=diff(x,s,final),diff(x,final,b)
                assert np.isclose(before+after,v)
                year.append([k,period,col,s,final,b,before,after])
        audit.append([k,source,w,x.index.min(),x.index.max(),len(x),matched30,matched60,matched0])
    if k in FUT:
        d=raw(k).between_time('23:00','23:00').copy()
        d.index=d.index.normalize()
        d=d.reindex(XE)
        ok=z.daily.notna()
        z['daily_C1']=np.nan
        z['daily_C2']=np.nan
        for period,r in z.loc[ok].iterrows():
            i=XE.searchsorted(r.date)
            if XE[i]!=r.date or XE[i-1]!=pd.Timestamp(r.start_daily).tz_convert(BER).tz_localize(None).normalize():
                z.loc[period,'daily']=np.nan
                continue
            for days in [1,2]:
                legs=d.iloc[i-1:i+days+1]
                if legs.PRICE.isna().any() or legs.PRICE_CONTRACT.nunique()!=1:continue
                value=10000*np.log(legs.PRICE.iloc[-1]/legs.PRICE.iloc[0])
                z.loc[period,'daily_C'+str(days)]=value
                if legs.index[0].year!=legs.index[-1].year:
                    split=legs[legs.index.year==legs.index[0].year].index[-1]
                    first=10000*np.log(legs.loc[split,'PRICE']/legs.PRICE.iloc[0])
                    year.append([k,period,'daily_C'+str(days),legs.index[0],split,legs.index[-1],first,value-first])
        z['daily_C0_C1']=z.daily_C1-z.daily
        z['daily_C1_C2']=z.daily_C2-z.daily_C1
    assert z.m60.count()==sum(a[-2] for a in audit)
    z['C0_C1']=z.C1-z.C0
    z['C1_C2']=z.C2-z.C1
    g=z.de_pre+z.de_h1-z.through_de60
    assert g.abs().dropna().lt(1e-6).all()
    return z,year,audit


def main():
    e=roster()
    all_events=c45('tables/market_events')
    subset=all_events[all_events.release.eq('es')]
    panels=[]
    turns=[]
    times=[]
    for k in ASSETS:
        z,y,t=build(k,e,subset)
        print(k,z[['m30','m60','C0','daily','C1','C2','de_pre','through_de60']].count().to_dict(),flush=True)
        panels.append(z)
        turns+=y
        times+=t
    q=pd.concat(panels)
    q.to_csv(D/'t10_paths.csv',float_format='%.7f')
    year=pd.DataFrame(turns,columns=['asset','period','window','start','dec31_or_final','end','first_bp','second_bp'])
    year.to_csv(D/'t10_year_turn.csv',index=False,float_format='%.6f')
    audit=pd.DataFrame(times,columns=['asset','source','minutes','first','last','bars','m30_replayed','m60_replayed','close_replayed'])
    audit.to_csv(D/'t10_tapes.csv',index=False)

if __name__=='__main__':main()
