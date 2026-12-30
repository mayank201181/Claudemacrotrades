"""Event-time price book. End-stamped UTC quotes and separate daily session labels.

Raw conversions follow C19 markets_data and C20 markets_data. Audit the
alignments on non-release midday intervals before forming any conditional returns.
"""
from collections import defaultdict
from dataclasses import dataclass
import json
import numpy as np
import pandas as pd
from design import NY,ASOF
from market_download import CACHE
from sources import save

MIN=pd.Timedelta(minutes=1)
BEGIN=pd.Timestamp('2009-12-01',tz='UTC')
END=pd.Timestamp(ASOF)


@dataclass
class Tape:
    name: str
    q: pd.Series
    step: int
    close: int


def series(t,c,valid=True):
    t=pd.DatetimeIndex(t)
    q=pd.Series(np.asarray(c,dtype=float),index=t)
    q=q.loc[(t>=BEGIN)&(t<=END)&np.asarray(valid)&q.notna().values]
    dup=q[q.index.duplicated(keep=False)].groupby(level=0).nunique()
    q=q.loc[~q.index.duplicated()&~q.index.isin(dup[dup>1].index)].sort_index()
    assert q.index.is_unique and len(q)>0
    return q


def base(sym):
    f=pd.read_csv(CACHE/(sym+'-5minHLV.csv'))
    f=f[f.Date.str[-4:]>='2009']
    t=pd.to_datetime(f.Date+' '+f.Time,format='%m/%d/%Y %H:%M')
    t=pd.DatetimeIndex(t).tz_localize(NY if sym=='DX' else 'America/Chicago').tz_convert('UTC')
    good=(f.Volume.gt(0)|f.High.gt(f.Low))&f.Close.between(f.Low,f.High)
    return series(t,f.Close,good)


def local(file):
    f=pd.read_csv(CACHE/file,index_col='datetime',parse_dates=True)
    f=f.between_time('06:00','16:59')
    t=f.index.tz_localize(NY).tz_convert('UTC')+5*MIN
    return series(t,f.close,(f.volume>0)&f.close.between(f.low,f.high))


def utc_csv(file,step,volume=False):
    f=pd.read_csv(CACHE/file)
    t=pd.to_datetime(f.iloc[:,0],utc=True)+step*MIN
    f.columns=f.columns.str.lower()
    good=f.close.between(f.low,f.high)
    if volume:
        good &= f.volume.gt(0)
    return series(t,f.close,good)


def yahoo(prefix,width,volume=False):
    obj=json.loads(next(CACHE.glob(prefix+'*.json')).read_bytes())['chart']['result'][0]
    t=pd.to_datetime(obj['timestamp'],unit='s',utc=True)
    f=pd.DataFrame(obj['indicators']['quote'][0],index=t)
    if not width:
        f.index=t.tz_convert(NY).tz_localize(None).normalize()
        return f.loc[(f.index.dayofweek<5)&(t<END)&(t>=BEGIN)&f.close.notna()]
    valid=f.close.between(f.low,f.high)&(t.minute%width==0)&(t.second==0)
    if volume:
        valid &= f.volume>0
    return series(t+width*MIN,f.close,valid)


def duka(symbol,low,high):
    chunks=[]
    for path in sorted(CACHE.glob(symbol+'_*.chart')):
        raw=json.loads(path.read_bytes().strip()[9:-2])
        if not raw:
            continue
        stamp,op,h,l,c,v=np.asarray(raw,dtype=float).T
        ok=(stamp%300000==0)&(l<=op)&(op<=h)&(l<=c)&(c<=h)&(l>=low)&(h<=high)&(h<=1.25*l)
        chunks.append(np.column_stack([stamp,c])[ok&((h>l)|(v>0))])
    t,c=np.concatenate(chunks).T
    return series(pd.to_datetime(t.astype('int64'),utc=True,unit='ms')+5*MIN,c)


def fx_archive():
    parts=[]
    for path in sorted(CACHE.glob('data_USD_JPY_*.zip')):
        x=pd.read_csv(path,usecols=['utc','low','high','close','volumn'])
        u=x.utc.to_numpy(dtype='int64')
        assert (u%5==0).all() and (np.diff(u)>0).all()
        ok=(x.volumn>0)&x.close.between(x.low,x.high)&(x.low>50)&(x.high<250)
        bucket=(u//300+1)*300
        last=np.r_[bucket[:-1]!=bucket[1:],True]
        t=pd.to_datetime(bucket[last],unit='s',utc=True)
        parts.append(series(t,x.close.values[last],ok.values[last]&((t-5*MIN).year==int(path.name[-8:-4]))))
    return pd.concat(parts).sort_index()


def spx(daily):
    early=pd.read_csv(CACHE/'SPX_1min.csv',index_col='DateTime',parse_dates=True)
    early=early.between_time('09:31','16:00')
    t=early.index.tz_localize(NY).tz_convert('UTC')
    d=early.index.normalize()
    valid=early.Close.between(daily.low.reindex(d).values-.05,daily.high.reindex(d).values+.05)
    q=series(t,early.Close,valid)
    blocks=[]
    for p in sorted(CACHE.glob('t8_historical*.csv'))+[CACHE/'t8_intraday.csv']:
        f=pd.read_csv(p)
        if p.name=='t8_intraday.csv':
            t=pd.DatetimeIndex(pd.to_datetime(f.date+' '+f.time)).tz_localize(NY).tz_convert('UTC')
        else:
            t=pd.DatetimeIndex(pd.to_datetime(f.date,utc=True))
        d=t.tz_convert(NY).tz_localize(None).normalize()
        ok=f.close.between(daily.low.reindex(d).values-.05,daily.high.reindex(d).values+.05)
        blocks.append(series(t+5*MIN,f.close,ok))
    return pd.concat(blocks),q


def shifts(a,b,name,ref,rows,minutes=5,flip=1):
    """Return correlations at ±5 and ±60 minutes as well as the intended clock."""
    a=a.tz_convert(NY).between_time('11:30','14:00')
    a=a[a.index.minute%5==0].rename('a')
    b=b.tz_convert(NY).between_time('09:00','16:00').rename('b')
    m=minutes*MIN
    x=a-a.shift(freq=m)
    y=(b-b.shift(freq=m))*flip
    for off in (0,-5,5,-60,60):
        j=pd.concat([x,y.shift(freq=off*MIN)],join='inner',axis=1).dropna()
        for zone,g in j.groupby(j.index.strftime('%Z')):
            if len(g)<30:
                continue
            rows.append(dict(asset=name,reference=ref,zone=zone,width=minutes,shift_min=off,
                        n=len(g),corr=g.a.corr(g.b),same_change=(abs(g.a-g.b)<1e-5).mean()))


def make_book():
    books=defaultdict(list)
    tests=[]
    a={s:base(s) for s in ['TU','TY','DX']}
    zn=local('ZN_5m.csv')
    zt=utc_csv('ZT_1m.csv',1,True)
    es=local('ES.csv')
    for k,q in a.items():
        books[k].append(Tape(k,q,5,15))
    shifts(a['TU'],zn,'TU','ZN',tests)
    shifts(a['TU'],zt,'TU','ZT',tests)
    shifts(a['TY'],zn,'TY','ZN',tests)
    shifts(a['DX'],local('6E_5m.csv'),'DX','inverse 6E',tests,flip=-1)
    for k,sym,src,m in [('TU','ZT',zt,1),('TY','ZN',zn,5)]:
        books[k].append(Tape(sym,src,m,15))
        y5=yahoo(sym+'_yf_5m',5,True)
        h=yahoo(sym+'_yf_1h',60,True)
        shifts(h,a[k],sym+' hourly',k,tests,60)
        shifts(h,y5,sym+' hourly','Y5',tests,60)
        books[k].extend([Tape(sym+' Y5',y5,5,15),Tape(sym+' Y60',h,60,15)])
    sp=yahoo('^GSPC_1d',0)
    main,older=spx(sp)
    shifts(main,older,'SPX5','SPX1',tests)
    shifts(main,yahoo('^GSPC_5m',5),'SPX5','Y5',tests)
    books['SPX']=[Tape('SPX5',main,5,16),Tape('SPX1',older,1,16)]
    books['ES']=[Tape('ES',es,5,16)]
    cf=duka('SP500proxy',500,15000)
    shifts(cf,es,'USA500 CFD','ES',tests)
    shifts(cf,main,'USA500 CFD','SPX5',tests)
    books['SP500_CFD']=[Tape('USA500',cf,5,16)]
    cash=yahoo('DX-Y.NYB_1d',0)
    for file,m in [('kg_DXY_1m.csv',1),('hs_DXY_5m.csv',5),('tk_DXY_15m.csv',15),
                   ('AFRP_DXY_1h.csv',60)]:
        q=utc_csv(file,m)
        shifts(q,a['DX'],file,'DX',tests,max(5,m))
        books['DXY'].append(Tape(file.split('_')[0]+' DXY',q,m,17))
    for width,suffix in [(5,'5m'),(60,'1h')]:
        q=yahoo('DX-Y.NYB_'+suffix,width)
        books['DXY'].append(Tape('DXY Y'+str(width),q,width,17))
        if width==60:
            shifts(q,a['DX'],'DXY Y60','DX',tests,60)
    du=duka('DXproxy',60,170)
    shifts(du,a['DX'],'Dollar CFD','DX',tests)
    books['DXY_CFD']=[Tape('Dollar CFD',du,5,17),
                      Tape('Dollar CFD archive',utc_csv('dxy_2018_2026_5m.csv',5),5,17)]
    uj=duka('USDJPY',50,250)
    backup=fx_archive()
    shifts(uj,backup,'USDJPY','5s archive',tests)
    books['USDJPY']=[Tape('Duka USDJPY',uj,5,17),Tape('5s archive',backup,5,17)]
    y=utc_csv('t8_US10Y_1h.csv',60)
    shifts(y,a['TY'],'US10Y','inverse TY',tests,60,-1)
    books['US10Y']=[Tape('TNX',yahoo('^TNX_5m',5),5,15),Tape('US10Y hourly',y,60,17)]
    tr=pd.concat(pd.read_csv(p,usecols=['Date','2 Yr','10 Yr']) for p in CACHE.glob('treasury*.csv'))
    tr.index=pd.to_datetime(tr.Date,format='%m/%d/%Y')
    tr=tr.sort_index()
    tr=tr[tr.index<END.tz_localize(None).normalize()]
    daily={'SPX_daily':sp.close,'DXY_daily':cash.close,'CMT2':tr['2 Yr'],'CMT10':tr['10 Yr']}
    for key in daily:
        daily[key]=pd.to_numeric(daily[key],errors='coerce').dropna()
        assert daily[key].index.is_unique
    table=pd.DataFrame(tests)
    save(table,'market_clocks')
    out=[]
    for sym,book in books.items():
        for r in book:
            out.append([sym,r.name,r.step,r.close,r.q.index.min(),r.q.index.max(),len(r.q)])
    for sym,q in daily.items():
        out.append([sym,sym,1440,None,q.index.min(),q.index.max(),len(q)])
    save(pd.DataFrame(out,columns=['asset','tape','minutes','close_ny_hour','first','last','n']),'market_coverage')
    print(table[table.shift_min==0].round(3).to_string(index=False),flush=True)
    return books,daily


if __name__=='__main__':
    make_book()
