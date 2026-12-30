"""Local close grids. Explicitly distinguish effective from available SOFR."""
from io import BytesIO
from zipfile import ZipFile
from hashlib import sha256
import json,re
import holidays
import numpy as np
import pandas as pd
import pandas_market_calendars as mcal

from common import AUDIT,END,NY,usdjpy
from t12_inputs import D,OUT,C
from t12_roster import HK,START
from t01_marks import daily

HKG='Asia/Hong_Kong'
T0=pd.Timestamp('2002-01-01')
ROC={'hk':'0288d15416786be1e93043a943842ebeb8fad01a72287192fcfa489241222f3e',
     'analogues':'acc259cc56f946c1f4c1c627fdbd4dcdf16b96b5b461c1e59d170dbdf91b4545'}
FX=['USDHKD','USDSGD','USDJPY','USDJPY_noon','AUDUSD','EURUSD','GBPUSD']
COT={'AUDUSD':'232741','GBPUSD':'096742','USDJPY':'097741','EURUSD':'099741','USDJPY_noon':'097741'}
TENORS=['ON','1M','3M']
AUDIT_DATES=[]


def frozen():
    for k,chk in ROC.items():
        assert sha256((OUT/f't12_{k}.csv').read_bytes()).hexdigest()==chk


def pair(s,t,label,scale=1,relative=False):
    diff=((s/t-1) if relative else (s-t)).dropna().abs()*scale
    AUDIT_DATES.append(dict(verification=label,n=len(diff),first=diff.index.min(),last=diff.index.max(),
                            abs_p95=diff.quantile(.95),abs_max=diff.max()))
    return diff


def hk_series():
    a=pd.read_csv(C/'hibor_long.csv',index_col=0,parse_dates=True).loc[T0:]
    b=pd.read_csv(C/'novhibor.csv',index_col=0,parse_dates=True).sort_index()
    z=pd.read_csv(C/'hibor20.csv',index_col=0,parse_dates=True)
    h=pd.DataFrame(json.loads((C/'hkab.json').read_text())['records'])
    h.index=pd.to_datetime(h.website_update_time,format='%Y%m%d %H:%M:%S').dt.normalize()
    h=h.loc[:END].groupby(level=0).last().hibor_value.round(5)
    assert '1-month HIBOR' in (C/'hkab.txt').read_text()
    assert ((h-z.hibor_1m).abs().dropna()<.000011).sum()>=155
    assert pair(h,z.hibor_1m,'1M HKAB vs Heidi bp',100).quantile(.95)<.01
    assert pair(z.hibor,b.ir_overnight,'ON Heidi vs HKMA monthly bp',100).quantile(.95)<.01
    # Another project saved dated HKMA API snapshots. 3 Dec is missing in the HKAB scrape.
    for day in ('03','04','05',''):
        rates=json.loads((C/f'rent{day}.json').read_text())['rates']
        assert not rates['stale']
        dt=pd.Timestamp(rates['hibor_date'])
        if dt==pd.Timestamp('2026-12-03'):
            assert dt not in h.index
            h.loc[dt]=rates['hibor_1m']
        else:
            assert h.loc[dt]==rates['hibor_1m']
    h=h.sort_index()
    cn=pd.read_csv(C/'cn.csv').set_index('item')
    q=cn.loc['2026-12-28#45','text']
    latest=float(re.search(r'至([\d.]+)%',q)[1])
    assert latest==4.42571
    data={}
    for term in TENORS:
        field='overnight' if term=='ON' else term.lower()
        old=a['hibor_'+term.lower()]
        new=b['ir_'+field]
        assert pair(new,old,term+' HKMA datasets bp',100).quantile(.95)<.02
        s=new.combine_first(old)
        if term=='1M':
            s=s.combine_first(h)
        if term=='ON':
            s.loc[pd.Timestamp('2026-12-28')]=latest
        data[term]=s.reindex(HK.union(s.index[s.notna()])).loc[T0:END]
    sofr=pd.read_csv(OUT/'t08_daily.csv',parse_dates=['effective','publication'],index_col='effective')
    assert sofr.SOFR.last_valid_index()==pd.Timestamp('2026-12-28')
    # Use only releases before 11:15 Hong Kong. A NY-morning publication is too late.
    stamps=sofr.dropna(subset=['SOFR']).reset_index().rename(columns={'effective':'value_date'}).set_index('publication')
    assert stamps.index.is_unique and stamps.index.is_monotonic_increasing
    audit=pd.DataFrame(index=HK[HK>=sofr.index.min()])
    audit['effective']=sofr.SOFR
    known=stamps.reindex(audit.index-pd.Timedelta(days=1),method='ffill',tolerance=pd.Timedelta(days=7))
    audit['known']=known.SOFR.values
    audit['effective_known']=known.value_date.values
    audit['published_on']=[stamps.index[j] if j>=0 else pd.NaT for j in stamps.index.searchsorted(audit.index)-1]
    assert (audit.published_on.dropna().index>audit.published_on.dropna()).all()
    audit['us_effective_day']=audit.index.isin(sofr.index)
    audit.to_csv(OUT/'t12_sofr.csv',index_label='hk_date')
    for term in TENORS:
        local=data[term].loc[audit.index[0]:]
        for col in ('known','effective'):
            data[term+' minus '+col+' SOFR']=local-audit[col].reindex(local.index)
    return data


def fx(sym):
    if sym=='EURUSD':
        with ZipFile(D/'.cache/t03/EURUSD.zip') as z:
            d=pd.concat([pd.read_parquet(BytesIO(z.read(f))) for f in z.namelist()
                         if '/D/' in f and f.endswith('.parquet')])
    else:
        d=pd.concat([pd.read_parquet(f) for f in sorted(C.glob('OANDA_'+sym+'*.parquet'))])
    valid=d.volume.gt(0)&d.high.gt(d.low)&d.close.between(d.low,d.high)
    t=pd.to_datetime(d.time,unit='s',utc=True).dt.tz_convert(NY)
    valid &= t.dt.hour.eq(17)&t.dt.minute.eq(0)
    days=t.dt.tz_localize(None).dt.normalize()+pd.Timedelta(days=1)
    o=pd.Series(d.close.values[valid],index=days[valid]).sort_index()
    q=json.loads((C/(sym+'.json')).read_text())['chart']['result'][0]
    assert q['meta']['symbol']=={'USDHKD':'HKD=X','USDSGD':'SGD=X','GBPUSD':'GBPUSD=X','EURUSD':'EURUSD=X'}[sym]
    clock=pd.to_datetime(q['timestamp'],unit='s',utc=True).tz_convert(NY)
    h=pd.Series(q['indicators']['quote'][0]['close'],index=clock)
    h=h[(clock.hour==16)&(clock.minute==0)&(clock.second==0)]
    h.index=h.index.tz_localize(None).normalize()
    delta=pair(o,h,sym+' OANDA vs Yahoo bp',1e4,True)
    assert len(delta)>300 and delta.quantile(.95)<20
    x=pd.concat([o.loc[:'2026-09-30'],h.loc['2026-10-01':END]])
    assert x.index.is_unique
    grid=pd.bdate_range(max(x.index[0],T0),END)
    return x.reindex(grid[~grid.strftime('%m-%d').isin(['12-25','01-01'])])


def venue(v,start):
    return mcal.get_calendar(v).valid_days(start,END).tz_localize(None)


def holiday_grid(country,start):
    cal=holidays.country_holidays(country,years=range(pd.Timestamp(start).year,2027))
    return pd.bdate_range(start,END).difference(pd.to_datetime(list(cal.keys())))


def keep(x,grid):
    return x.reindex(grid.union(x.index)).loc[:END]


def analogues():
    data={'USDJPY':usdjpy(),'AUDUSD':daily('AUDUSD')[0]}
    for key in ('EURUSD','USDSGD','GBPUSD'):
        data[key]=fx(key)
    with ZipFile(C/'h10panel.zip') as z:
        t=z.read('H10_data.xml').decode()
    daily_yen=t.split('SERIES_NAME="RXI_N.B.JA"')[1].split('</kf:Series>')[0]
    records=re.findall(r'OBS_VALUE="([0-9.]+)" TIME_PERIOD="([0-9-]+)"',daily_yen)
    noon=pd.Series({pd.Timestamp(k):float(v) for v,k in records if '1982'<=k<='2026-12-29'}).sort_index()
    # Fed holidays do not have a noon fix. Leave other absent business days blank.
    from pandas.tseries.holiday import USFederalHolidayCalendar
    ny=pd.bdate_range('1982-01-01',END).difference(USFederalHolidayCalendar().holidays('1982-01-01',END))
    data['USDJPY_noon']=keep(noon,ny)
    fed=pd.read_csv(C/'DFF.csv',index_col=0,parse_dates=True,comment='#').value.loc['1982':END]
    # The Fed stays open on the preceding Friday when a fixed holiday falls Saturday.
    schedule=USFederalHolidayCalendar().holidays('1982-01-01',END)
    closed=schedule[~((schedule.weekday==4)&schedule.strftime('%m-%d').isin(['12-31','06-18','07-03','11-10','12-24']))]
    data['FedFunds']=fed.reindex(pd.bdate_range('1982-01-01',END).difference(closed))
    sora=pd.read_csv(C/'sora.csv',index_col=0,parse_dates=True).sora_pct
    alt=pd.read_csv(C/'sora2.csv',skiprows=6,usecols=[0,1,2,4])
    alt.iloc[:,:2]=alt.iloc[:,:2].ffill()
    alt=alt.dropna()
    dt=pd.to_datetime(alt.iloc[:,0].astype(int).astype(str)+'-'+alt.iloc[:,1].astype(str)+'-'+alt.iloc[:,2].astype(int).astype(str),format='%Y-%b-%d')
    ref=pd.Series(alt.iloc[:,3].astype(float).values,index=dt)
    assert pair(sora,ref,'MAS SORA bp',100).quantile(.95)<.01
    data['SORA']=keep(sora,holiday_grid('SG',sora.index[0]))
    estr=pd.read_csv(C/'estr.csv',index_col='TIME_PERIOD',parse_dates=True).OBS_VALUE
    from dateutil.easter import easter
    grid=pd.bdate_range(estr.index.min(),END)
    grid=grid[~grid.strftime('%m-%d').isin(['01-01','05-01','12-25','12-26'])]
    grid=grid.difference([pd.Timestamp(easter(y))+pd.Timedelta(days=k) for y in range(2019,2027) for k in [-2,1]])
    data['ESTR']=keep(estr.loc[:'2026-12-28'],grid)
    sonia=pd.read_csv(C/'IUDSOIA.csv',index_col=0,parse_dates=True,date_format='%d %b %Y').IUDSOIA
    data['SONIA']=keep(sonia,venue('LSE',sonia.index[0]))
    rba=pd.read_csv(C/'rba.csv',skiprows=10,index_col=0,parse_dates=True,date_format='%d-%b-%Y').FIRMMCRID
    data['AONIA']=keep(rba,venue('ASX',rba.index.min()))
    jp=pd.read_csv(D/'.cache/t11/alt2.csv',index_col=0,parse_dates=True,comment='#').value.loc[T0:END]
    data['JGB2']=keep(jp,venue('JPX',T0))
    return data


def all_data():
    frozen()
    data=hk_series()
    data['USDHKD']=fx('USDHKD')
    data.update(analogues())
    audit=[]; inventory=[]
    for label,x in data.items():
        assert x.index.is_monotonic_increasing and x.index.is_unique and x.index.max()<=END,label
        print(label,len(x),x.first_valid_index().date(),x.last_valid_index().date(),x.isna().sum(),flush=True)
        inventory.append(dict(asset=label,first=x.first_valid_index(),last=x.last_valid_index(),days=len(x),blank=x.isna().sum(),
                              units='spot' if label in FX else 'percent'))
        for dt in AUDIT:
            value=x.get(dt,np.nan)
            status='observed' if pd.notna(value) else 'closed' if dt not in x.index else 'blank'
            audit.append(dict(asset=label,date=dt,value=value,status=status))
    pd.DataFrame(inventory).to_csv(OUT/'t12_histories.csv',index=False)
    pd.DataFrame(audit).to_csv(OUT/'t12_audit.csv',index=False,float_format='%.7f')
    pd.DataFrame(AUDIT_DATES).to_csv(OUT/'t12_checks.csv',index=False,float_format='%.6f')
    return data


if __name__=='__main__':
    all_data()
