"""Physical source parsers, session bars and trailing state, without future labels."""
from fetch import ROOT,CACHE,CUT,LAST
from freeze import check
import csv, io, re, zipfile, json, calendar
import numpy as np
import pandas as pd
import datetime as dt
check()
def read(name):
    return pd.read_csv(ROOT/name,parse_dates=['date'],index_col='date',float_precision='round_trip').sort_index()
def operations():
    rows=[]
    for r in csv.reader(io.StringIO((CACHE/'mof.csv').read_text(encoding='cp932'))):
        if len(r)<9 or '(bought)' not in r[8]:continue
        if r[3]:year=int(r[3])
        if r[4]:month=list(calendar.month_abbr).index(r[4][:3])
        date=dt.date(year,month,int(r[5]))
        side='buy' if 'Japanese yen (bought)' in r[8] else ('sell' if 'Japanese yen (sold)' in r[8] else 'other')
        rows.append((date,side,int(r[6].replace(',','')),' '.join(r[8].split())))
    x=pd.DataFrame(rows,columns=['date','side','amount_100m','pair'])
    x.date=pd.to_datetime(x.date)
    assert x.date.is_monotonic_increasing and (x.amount_100m>0).all()
    return x
def releases():
    x=pd.read_csv(ROOT/'redteam_disclosures.csv',parse_dates=['period_start','period_end','date'])
    return x[x.date<=pd.Timestamp(CUT.date())].sort_values('period_end')
def boundaries():
    rel=releases()
    q=rel[rel.zero_month==0]
    start,end=q.period_start.min(),q.period_end.max()
    for r in rel[rel.zero_month.eq(1)].itertuples():
        if r.period_start<=end+pd.Timedelta(days=1):end=max(end,r.period_end)
    return start,end
def yahoo():
    a=json.loads((CACHE/'yahoo.json').read_bytes())['chart']['result'][0]
    idx=pd.to_datetime(a['timestamp'],utc=True,unit='s').tz_convert('Europe/London').tz_localize(None).normalize()
    p=pd.DataFrame(a['indicators']['quote'][0],index=idx)
    p=p.loc[(idx.weekday<5)&(idx<=pd.Timestamp(LAST))].dropna(subset=['close'])
    return p.loc[~p.index.duplicated(keep='first')]
def h10():
    with zipfile.ZipFile(CACHE/'h10.zip') as z:
        data=z.read('H10_data.xml').split(b'SERIES_NAME="RXI_N.B.JA"')[1].split(b'</kf:Series>')[0]
        obs=re.findall(rb'OBS_STATUS="A" OBS_VALUE="([.0-9]+)" TIME_PERIOD="([0-9-]+)"',data)
    df=pd.Series({pd.Timestamp(d.decode()):float(p) for p,d in obs}).sort_index()
    return df.loc['1990':str(LAST)]
def bars(ops):
    f=h10()
    y=yahoo()
    ny=read('work/redteam/ny.csv').dropna(subset=['close'])
    ny=ny.loc['2015':str(LAST)]
    p=pd.concat([f.loc[:'2014'],ny.close]).sort_index()
    p=p.loc[p.index.weekday<5]
    extra=pd.DatetimeIndex(ops.loc[ops.side.ne('other'),'date'].unique()).difference(p.index)
    print('Missing event closes',list(extra))
    p=p.reindex(p.index.union(extra)).sort_index()
    price=pd.DataFrame({'close':p,'source':'H10 noon NY'})
    price.loc[ny.index,'source']=ny.source
    if len(extra):
        price.loc[extra,'close']=y.close.reindex(extra).combine_first(f.reindex(extra))
        price.loc[extra,'source']=np.where(y.close.reindex(extra).notna(),'Yahoo event fallback','H10 event fallback')
        price.loc[price.close.isna(),'source']='carried event mark'
        price['close']=price.close.ffill()
    day=read('work/redteam/day.csv')
    price['low']=ny.low.combine_first(y.low).combine_first(day.low)
    price['low_source']=np.select([ny.low.reindex(price.index).notna(),y.low.reindex(price.index).notna(),day.low.reindex(price.index).notna()],['NY session','Yahoo daily','Dukascopy UTC'],'missing')
    price.index.name='date'
    assert price.index.is_unique and price.close.gt(0).all()
    return price
def trailing(price,dates,disclosed=None,strict=False):
    idx=price.index
    buys=pd.DatetimeIndex(dates).unique().sort_values()
    trigger=price.shift(1).reindex(buys)
    left=idx-pd.DateOffset(years=2)
    mx=np.full(len(idx),np.nan)
    age=np.full(len(idx),np.nan)
    for day,mark in trigger.items():
        arrival=day if disclosed is None else disclosed[day]
        valid=(idx>arrival) if strict else (idx>=arrival)
        within=valid&(left<=day)
        mx[within]=np.fmax(mx[within],mark)
        age[valid]=(idx[valid]-day).days
    x=pd.DataFrame({'line':mx,'days_since':age},index=idx)
    x['near']=(price>=.99*x.line).astype(int)
    x['regime']=(x.days_since<=365).astype(int)
    x['sd']=price.pct_change(fill_method=None).rolling(20).std()*100
    x['rv20']=x.sd*np.sqrt(252)
    x['gap_pct']=(price/x.line-1)*100
    x['gap_sd']=x.gap_pct/x.sd
    for h in (5,20):
        x[f'move{h}_pct']=price.pct_change(h,fill_method=None)*100
        x[f'move{h}_sd']=x[f'move{h}_pct']/x.sd
    x['fast']=((x.move5_pct>=2)|(x.move5_sd>=1.5)).astype(int)
    return x
def schedule(idx):
    future=pd.bdate_range(idx[-1]+pd.Timedelta(days=1),periods=15)
    future=future[~((future.month==12)&(future.day==25))&~((future.month==1)&(future.day==1))]
    allidx=idx.append(future)
    x=pd.DataFrame(index=allidx)
    b=read('boj.csv')
    flag=np.zeros(len(allidx),dtype=bool)
    for d,r in b.iterrows():
        notice=pd.to_datetime(r.short_notice)
        initial=pd.to_datetime(r.prior_scheduled_date)
        for date,visible in [(d,True if pd.isna(notice) else allidx>=notice),(initial,False if pd.isna(notice) else allidx<notice)]:
            if pd.isna(date) or date>allidx[-1]:continue
            j=allidx.searchsorted(date)
            flag|=(np.abs(np.arange(len(allidx))-j)<=2)&visible
    x['boj']=np.where(allidx.year>=1998,flag.astype(int),np.nan)
    us=read('us_dates.csv').index.unique()
    for h in (1,5,10):
        x[f'us{h}']=((us.searchsorted(allidx.to_series().shift(-h),side='right')-us.searchsorted(allidx,side='right'))>0).astype(int)
    return x.loc[idx],allidx
def warning(idx,name):
    a=read(name)
    days=a.loc[:idx[-1]].copy()
    pos=idx.searchsorted(days.index)
    s=days.tier.groupby(pos).max()
    s[days.tier.isna().groupby(pos).any()]=np.nan
    return pd.Series(s.reindex(np.arange(len(idx))).to_numpy(),index=idx).rolling(5,min_periods=5).max()
def build():
    ops=operations()
    start,end=boundaries()
    p=bars(ops)
    agg=ops.groupby(['date','side']).amount_100m.sum().unstack().reindex(p.index).fillna(0)
    for side in ('buy','sell'):
        p[side+'_100m']=agg[side].astype(int)
        p[side]=(agg[side]>0).astype(int)
    dates=p.index[p.buy.eq(1)]
    p['trigger']=p.close.shift().where(p.buy.eq(1))
    p['episode']=(p.buy.eq(1)&p.buy.shift().rolling(20,min_periods=1).sum().eq(0)).astype(int)
    rel=releases()
    q=rel[rel.zero_month==0].set_index('period_end')
    disclosed={d:q.at[d.to_period('Q').end_time.normalize(),'date'] for d in dates}
    avail=np.full(len(p),np.datetime64('NaT'),dtype='datetime64[ns]')
    for row in rel.sort_values('date',ascending=False).itertuples():
        avail[(p.index>=row.period_start)&(p.index<=row.period_end)]=row.date.to_datetime64()
    p['released']=pd.to_datetime(avail)
    p['certified']=((p.index<=end)&(p.index>=start)).astype(int)
    p=p.join(trailing(p.close,dates))
    known=trailing(p.close,dates,disclosed)
    p=p.join(known[['line','near','gap_pct','gap_sd','days_since','regime']].add_prefix('public_'))
    cal,allidx=schedule(p.index)
    p=p.join(cal)
    p['verbal']=warning(p.index,'verbal_proxy.csv')
    p['gdelt']=warning(p.index,'verbal.csv')
    p=p.loc[start:]
    assert p.index[-1]==pd.Timestamp(LAST) and p['certified'].eq(p.released.notna().astype(int)).all()
    assert p.buy_100m.sum()==ops.loc[ops.side.eq('buy'),'amount_100m'].sum()
    assert p.sell_100m.sum()==ops.loc[ops.side.eq('sell'),'amount_100m'].sum()
    p.index.name='date'
    ops.to_csv(ROOT/'operations.csv',index=False)
    p.to_csv(ROOT/'daily.csv')
    print(p.tail(1).T,p[p.episode==1].index, start,end)
    return p
if __name__=='__main__':build()
