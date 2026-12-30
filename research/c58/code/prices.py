"""Capture the exact clocks of C21 and C45, once. Cache native prices locally."""
import json
import sys
import numpy as np
import pandas as pd
from acquire import BASE,M,T

sys.path.insert(0,str(BASE/'c21/code'))
import tapes as us
sys.path.insert(0,str(BASE/'c45/code'))
import market_clock as eu

NY='America/New_York'
DE='Europe/Berlin'
UTC='UTC'
TS=BASE/'prices'
CUT=pd.Timestamp('2026-12-25',tz='UTC')
us.CACHE=eu.CACHE=M
us.END=CUT
MIN=pd.Timedelta(minutes=1)


def yahoo(ticker, daily=False):
    path=M/((('' if daily else 'yf')+ticker)+'.json')
    obj=json.loads(path.read_bytes())['chart']['result'][0]
    q=pd.DataFrame(obj['indicators']['quote'][0],index=pd.to_datetime(obj['timestamp'],unit='s',utc=True))
    if daily:
        q.index=q.index.tz_convert(NY).tz_localize(None).normalize()
        q=q[~q.index.duplicated(keep='first')]
        return q.loc[(q.index.dayofweek<5)&(q.index<'2026-12-25')].sort_index()
    t=q.index
    valid=q.close.between(q.low,q.high)&(t.minute%5==0)&(t.second==0)
    if ticker.endswith('=F'):
        valid&=q.volume>0
    return us.series(t+5*MIN,q.close,valid)


def daily():
    tr=pd.concat(pd.read_csv(p,usecols=['Date','2 Yr','10 Yr']) for p in sorted(M.glob('treasury*.csv')))
    tr.index=pd.to_datetime(tr.Date,format='%m/%d/%Y')
    tr=tr.sort_index().loc[:'2026-12-24']
    curves={f'US{i}':pd.to_numeric(tr[f'{i} Yr'],errors='coerce') for i in [2,10]}
    for i in [2,10]:
        curves[f'DE{i}']=pd.read_csv(M/f'de{i}_official.csv',comment='#',index_col=0,parse_dates=[0]).value
        curves[f'BB{i}']=pd.read_csv(M/f'bb{i}.csv',skiprows=9,header=None,na_values='.',index_col=0,parse_dates=[0])[1]
    curves.update(SPX=yahoo('^GSPC',True).close,DXY=yahoo('DX-Y.NYB',True).close)
    d=pd.DataFrame(curves).loc['2008-01-01':'2026-12-24'].dropna(how='all')
    assert d.index.is_unique
    d.to_parquet(TS/'daily.parquet')
    return d


def save(asset, name, q, step, clock, tz=NY, contract=None):
    data=q.rename('price').to_frame()
    if contract is not None:
        data['contract']=contract.reindex(q.index)
        assert data.contract.notna().all()
    assert q.index.tz is not None and q.index.is_monotonic_increasing and q.index.is_unique
    assert q.notna().all() and len(q)
    data.to_parquet(TS/(name+'.parquet'))
    return dict(asset=asset,tape=name,step=step,close=clock,zone=tz,n=len(q),
                start=q.index[0],end=q.index[-1],contracts=contract is not None)


def german():
    trials=pd.read_csv(BASE/'c45/tables/market_clock.csv')
    for symbol,k in [('FGBS','SHATZ'),('FGBL','BUND')]:
        for path in sorted(M.glob('EUREX_'+symbol+'_*parquet')):
            expiry=path.name.split('_')[2]
            right=pd.Timestamp(expiry,tz=UTC)-pd.offsets.BDay(5)
            left=pd.Timestamp(expiry,tz=UTC)-pd.DateOffset(months=3)
            if expiry=='20251208' or (symbol=='FGBL' and expiry=='20261208'):
                left=left.replace(day=1)
            else:
                left=left.replace(day=6 if left.month==3 and left.year==2026 else 8)-pd.offsets.BDay(5)
            p=pd.read_parquet(path)
            p.index=pd.to_datetime(p.time,utc=True)+MIN
            assert p.close.between(p.low,p.high).all() and p.open.between(p.low,p.high).all()
            q=p.close[(p.index>left)&(p.index<=right)]
            yield save(symbol,symbol+'_'+expiry,q,1,'22:00',DE)
        for w in (15,60):
            trial=trials[(trials.asset==k)&(trials.width==w)]
            ok=trial[(trial.clock_shift_min==w)&(trial.n>=200)&(trial['corr']>.4)&
                     (trial['corr']==trial.groupby(['year','zone'])['corr'].transform('max'))]
            allowed=set(zip(ok.year,ok.zone))
            p=eu.raw_future(k)
            p=p[(p.index.second==0)&(p.index.minute%w==0)].between_time('06:00','20:59')
            t=eu.carver_start(p.index,w)
            london=t.tz_convert('Europe/London')
            mixed=((london.hour-t.tz_convert(NY).hour)%24==4)&(w==15)&(london.year<2020)
            zones=np.where(mixed,'mixed',london.strftime('%Z'))
            mask=np.array([(year,dst) in allowed for year,dst in zip(t.year,zones)])
            mask &= np.isin(t.year,[2010,2011,2012,2013,2014,2017,2018,2019]) if w==15 else t.year>=2022
            p=p.loc[mask].copy()
            p.index=t[mask].tz_convert(UTC)+w*MIN
            if len(p):
                yield save(symbol,k+str(w),p.PRICE,w,'22:00',DE,p.PRICE_CONTRACT)


def fx():
    parts={}
    for s in ['EURUSD','GBPUSD','USDJPY','USDCHF','bund']:
        file=TS/(s+'_OANDA.parquet')
        if file.exists():
            q=pd.read_parquet(file).price
        else:
            q,bad,amb=eu.parquet_spot(s)
            assert bad==amb==0
        if s=='bund':
            yield save('BundCFD','bund_OANDA',q,5,'17:15',DE)
        else:
            parts[s]=q
            row=save(s,s+'_OANDA',q,5,'17:00')
            if s in ('EURUSD','USDJPY'):
                yield row
    for source,t in [('OANDA',parts),('recent',{i:yahoo(('CHF' if i=='USDCHF' else i)+'=X') for i in parts})]:
        if source=='recent':
            for s in ('EURUSD','USDJPY'):
                yield save(s,s+'_recent',t[s],5,'17:00')
        for code in ('GBP','JPY','CHF'):
            cross=t['EURUSD']/t['GBPUSD'] if code=='GBP' else t['EURUSD']*t['USD'+code]
            yield save('EUR'+code,'EUR'+code+'_'+source,cross.dropna(),5,'17:00')


def american():
    for s in ('TU','TY','DX'):
        yield save(s,s,us.base(s),5,'15:00')
    yield save('TU','ZT',us.utc_csv('ZT_1m.csv',1,True),1,'15:00')
    yield save('TY','ZN',us.local('ZN_5m.csv'),5,'15:00')
    yield save('ES','ES',us.local('ES.csv'),5,'16:00')
    for s,m in [('kg_DXY_1m.csv',1),('hs_DXY_5m.csv',5),('tk_DXY_15m.csv',15),('AFRP_DXY_1h.csv',60)]:
        yield save('DXY',s[:-4],us.utc_csv(s,m),m,'17:00')
    yield save('DollarCFD','USD_CFD',us.utc_csv('dxy_2018_2026_5m.csv',5),5,'17:00')
    yield save('US10cash','t8',us.utc_csv('t8_US10Y_1h.csv',60),60,'17:00')
    for s,ticker,hour in [('TU','ZT=F','15:00'),('TY','ZN=F','15:00'),('ES','ES=F','16:00'),
                          ('SPX','^GSPC','16:00'),('DXY','DX-Y.NYB','17:00'),('US10cash','^TNX','15:00')]:
        yield save(s,s+'_recent',yahoo(ticker),5,hour)
        if s in ('TU','TY','DXY'):
            pre={'TU':'ZT_yf','TY':'ZN_yf','DXY':'DX-Y.NYB'}[s]
            yield save(s,s+'_hourly',us.yahoo(pre+'_1h',60,s!='DXY'),60,hour)
    sp=yahoo('^GSPC',True)
    if not (M/'SPX_1min.csv').exists():
        (M/'SPX_1min.csv').hardlink_to(M/'spx1.csv')
    main,old=us.spx(sp)
    yield save('SPX','SPX5',main,5,'16:00')
    yield save('SPX','SPX1',old,1,'16:00')


def cfd():
    us.CACHE=M/'charts'
    yield save('SPCFD','Duka',us.duka('SP500proxy',500,15000),5,'16:00')
    us.CACHE=M
    # Separate instruments on the OANDA archive. No synthetic futures or yields.
    # Keep the earlier C21 S&P CFD first where its full window exists.
    for name,asset,low,high in [('SPX500USD','SPCFD',400,15000),('USB02YUSD','US2CFD',60,160),
                                ('USB10YUSD','US10CFD',60,200)]:
        eu.LIMITS[name]=(low,high)
        series,bad,dups=eu.parquet_spot(name)
        assert bad==dups==0
        yield save(asset,name+'_OANDA',series,5,'16:00' if asset=='SPCFD' else '15:00')


def run():
    TS.mkdir(exist_ok=True)
    if 'cfd' in sys.argv:
        data=pd.read_csv(T/'tape_index.csv').query("asset not in ['SPCFD','US2CFD','US10CFD']").to_dict('records')
        data.extend(cfd())
    else:
        daily()
        data=[]
        for group in (fx,german,american):
            for item in group():
                data.append(item)
                print(item['tape'],item['n'],flush=True)
        if len(list((M/'charts').glob('*.chart')))>150:
            data.extend(cfd())
    pd.DataFrame(data).to_csv(T/'tape_index.csv',index=False)


if __name__=='__main__':
    run()
