"""Formation only. Inspect monthly and day-level coverage before fixing candidates."""
from __future__ import annotations
from functools import lru_cache
from concurrent.futures import ThreadPoolExecutor
import hashlib,io
import numpy as np
import pandas as pd
from common import ROOT,get,audit,CUT,DATES
from long_panel import HISTORY,MAP
from markets import price
T=ROOT/'tables'
START=pd.Period('1990-01',freq='M')
END=CUT.to_period('M')
SWITCH=pd.Period('2011-01',freq='M')
FX='AUD CAD CHF EUR GBP JPY NOK NZD SEK CNY HKD IDR INR KRW MYR PHP SGD THB TWD BRL MXN ZAR'.split()
EQUITY='^GSPC ^IXIC ^DJI ^RUT ^GSPTSE ^BVSP ^FTSE ^GDAXI ^FCHI ^STOXX50E ^SSMI ^N225 ^HSI 000001.SS ^KS11 ^TWII ^NSEI ^AXJO ^STI ^JKSE'.split()
COMMODITY='CL=F BZ=F HO=F NG=F GC=F SI=F HG=F PL=F ZC=F ZS=F ZW=F ZM=F KC=F CT=F SB=F CC=F'.split()
DEBT='ZT=F ZF=F ZN=F ZB=F'.split()
EXTRA='BUND GILT JGB CAD10 BTP KR3'.split()
def write(f,name):
    f.to_csv(T/('12_'+name+'.csv'),index=False,date_format='%Y-%m-%d',float_format='%.10g')
@lru_cache(None)
def extra(symbol):
    key=symbol.removeprefix('EXTRA_')
    assert key in EXTRA
    url=HISTORY+key+'.csv'
    q=pd.read_csv(io.BytesIO(get(url,'historic_'+key+'.csv',timeout=65)),parse_dates=['DATETIME'],index_col=0)
    x=q.loc[(q.index.hour==23)&(q.index.minute==0)&(q.index.second==0),'PRICE'].copy()
    x.index=x.index.normalize()
    x=x.sort_index().loc[:'2024-03-28']
    assert x.index.is_unique
    audit(key+' legacy only',x,url,'pysystemtrade 23:00 row date','t12extra_'+key,'Regional sensitivity, no modern continuation.')
    return x
def panel_spec():
    for sym in COMMODITY+DEBT:
        grp='commodity' if sym in COMMODITY else 'bond'
        if sym in MAP:
            yield 'LEGACY_'+sym,sym,grp,START,SWITCH-1
        if sym!='CC=F': yield 'LIVE_'+sym,sym,grp,SWITCH if sym in MAP else START,END
    for sym in EQUITY:yield 'LIVE_'+sym,sym,'equity',START,END
    for sym in FX:yield 'HOME_'+sym,sym,'FX',START,END
    yield 'LIVE_BTC-USD','BTC','bitcoin',START,END
    for k in EXTRA:yield 'EXTRA_'+k,k,'bond abroad',START,pd.Period('2023-12',freq='M')
def load(sym):return extra(sym) if sym.startswith('EXTRA_') else price(sym)
def dyx():
    # One date lag for all venues. Even a US close cannot inadvertently see a later NY FX mark.
    d=price('LIVE_DX-Y.NYB')
    return pd.DataFrame(dict(dx_date=d.index,dx=d,dx_ma50=d.rolling(50).mean()),index=d.index)
def formation(spec,d):
    a,s,grp,begin,stop=spec
    x=load(a).sort_index().astype(float)
    assert x.index.is_unique and x.index.is_monotonic_increasing and x.index.tz is None
    n=365 if grp=='bitcoin' else 252
    t=x.index.to_series()
    idx=t.groupby(t.dt.to_period('M')).max()
    cal=pd.period_range(begin,stop,freq='M')
    df=pd.DataFrame(index=cal)
    df['asset']=a;df['symbol']=s;df['class']=grp
    df['date']=idx.reindex(cal)
    df['dec']=cal.month==12;df['month']=cal.astype(str)
    df['age']=(pd.Series(cal.end_time.normalize(),index=cal).clip(upper=CUT)-df.date).dt.days
    # Annual history must run for an approximately full venue year. A long archival hiatus
    # invalidates the state even if no placeholder was provided on missing days.
    dated=df.date
    def at(series):
        return series.reindex(dated).set_axis(cal)
    df['range_start']=at(t.shift(n-1))
    df['range_lo']=at(x.rolling(n).min())
    df['range_hi']=at(x.rolling(n).max())
    df['mark']=at(x)
    df['history_span']=(dated-df.range_start).dt.days
    df['nulls']=at(x.isna().rolling(n).sum())
    df['gap_days']=at(t.diff().dt.days.rolling(n-1).max())
    df['location']=100*(df.mark-df.range_lo)/(df.range_hi-df.range_lo).replace(0,np.nan)
    df['status']=np.select([dated.isna(),df.age.gt(7),df.mark.isna(),df.range_start.isna(),df.nulls.gt(0),
                            df.gap_days.gt(14),~df.history_span.between(320,400),df.location.isna(),df.mark.le(0)],
                            ['no monthly row','endpoint stale','blank close','short history','blank in year',
                             'gap over 14d','year span outside 320–400d','flat range','nonpositive close'],'ok')
    df['low']=df.location.le(10)&df.status.eq('ok')
    df['prior']=idx.reindex(cal-1).set_axis(cal)
    df['move']=np.nan
    # Month returns including the previous endpoint. Do not use a surviving later quote.
    for m,row in df[df.status.eq('ok')].iterrows():
        if pd.isna(row.prior) or (m.start_time-row.prior).days>8:continue
        if row.prior<row.range_start:continue
        start=x.at[row.prior]
        if start>0:
            df.at[m,'move']=100*(row.mark/start-1)
    dx=d.reindex(dated-pd.Timedelta(days=1),method='ffill',tolerance=pd.Timedelta(days=6)).set_axis(cal)
    df=pd.concat([df,dx],axis=1)
    df['dxy']=np.select([df.dx>df.dx_ma50,df.dx<df.dx_ma50,df.dx==df.dx_ma50],['above','below','flat'],'unknown')
    df['direction']=np.select([df.move>0,df.move<0,df.move==0],['up','down','flat'],'unknown')
    usable=df[df.index!=END]
    obs=usable[usable.status=='ok']
    tails={str(i.date()):('blank' if pd.isna(x[i]) else x[i]) if i in x.index else 'absent' for i in DATES}
    stats=dict(asset=a,symbol=s,category=grp,first=x.first_valid_index(),last=x.last_valid_index(),slots=len(x),
               blanks=int(x.isna().sum()),**tails,from_month=str(begin),through=str(usable.index[-1]),months=len(usable),
               valid=len(obs),dec_valid=int(obs.dec.sum()),dec_low=int((obs.dec&obs.low).sum()),
               first_eligible=obs.date.min(),last_eligible=obs.date.max(),other_low=int((~obs.dec&obs.low).sum()))
    return df.reset_index(drop=True),stats

def compile_panel():
    d=dyx()
    items=[formation(spec,d) for spec in panel_spec()]
    allrows=pd.concat([f for f,s in items],ignore_index=True)
    coverage=pd.DataFrame([s for f,s in items])
    assert not allrows.duplicated(['month','symbol']).any()
    assert not allrows[(allrows.status=='ok')&allrows.dx_date.ge(allrows.date)].shape[0]
    assert allrows.groupby('symbol').month.nunique().max()==len(pd.period_range(START,END,freq='M'))
    return allrows,coverage
def gaps(panel):
    runs=[]
    for asset,g in panel.groupby('asset'):
        for _,h in g.groupby(g.status.ne(g.status.shift()).cumsum()):
            if h.status.iloc[0]=='ok':continue
            runs.append(dict(asset=asset,start=h.month.iloc[0],end=h.month.iloc[-1],months=len(h),reason=h.status.iloc[0]))
    return pd.DataFrame(runs)
def mini(v):
    return v[['date','asset','symbol','class','dec','low']]
def valid(panel):return panel[(panel.status=='ok')&(panel.month!=str(END))].copy()
def seal():
    return hashlib.sha256((T/'12_signal.csv').read_bytes()).hexdigest()
def freeze():
    f,coverage=compile_panel()
    write(coverage,'coverage')
    write(gaps(f),'gaps')
    current=f[f.month==str(END)].copy()
    current['threshold']=current.range_lo+.10*(current.range_hi-current.range_lo)
    current['move_to_threshold_pct']=100*(current.threshold/current.mark-1)
    write(current,'current')
    selected=valid(f)
    write(mini(selected),'signal')
    write(selected[selected.low|selected.dec].drop(columns=['age','history_span','status','gap_days','nulls']),'formation')
    write(selected[selected.low&selected.dec][['date','asset','symbol','class']].assign(group='December'),'events')
    print('Frozen signal SHA-256',seal())
    print(coverage.groupby('category')[['months','valid','dec_valid','dec_low','other_low']].sum().to_string())
    print(f.status.value_counts())
    print('Current',current[current.low|current.symbol.isin(['GC=F','SI=F','HG=F','AUD'])][['asset','date','mark','location','move','dxy']].round(3).to_string(index=False))
    print('DXY',current.dx_date.value_counts().to_dict())
if __name__=='__main__': freeze()
