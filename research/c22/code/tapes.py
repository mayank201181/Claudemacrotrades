"""Event-time quotes. Internally every index denotes the end of a completed bar."""
from pathlib import Path
from datetime import time
import json
import csv
import re

import pandas as pd
import numpy as np

from design import NY, T
from calendar_data import C,U,save,num
from quotes import rows
from replay import read

M=C/'market'
FIVE=pd.Timedelta(minutes=5)
DAY=pd.Timedelta(days=1)
G=pd.Timedelta(minutes=1)
CUT=pd.Timestamp('2026-12-25',tz='UTC')


def ny(t):
    return pd.DatetimeIndex(t).tz_convert(NY)


def yf(filename):
    x,=json.loads((M/filename).read_text())['chart']['result']
    t=pd.to_datetime(x['timestamp'],unit='s',utc=True)
    m=x['meta']
    d=pd.DataFrame(x['indicators']['quote'][0],index=t,dtype=float)
    d=d[d.index<CUT]
    if m['dataGranularity']=='1d':
        d.index=d.index.tz_convert(m['exchangeTimezoneName']).date
    else:
        h={'1h':60,'5m':5}[m['dataGranularity']]
        d=d[d.index.minute%h==0]
        d.index=ny(d.index)+h*G
    assert d.index.is_unique
    return d


def regular(name):
    d=pd.read_csv(M/(name+'-5minHLV.csv'))
    d.columns=d.columns.str.lower()
    d=d[d.date.str[-4:] >= '2009'].copy()
    t=pd.to_datetime(d.pop('date')+' '+d.pop('time'),format='%m/%d/%Y %H:%M')
    d.index=ny(pd.DatetimeIndex(t).tz_localize(NY if name=='DX' else 'America/Chicago'))
    assert d.index.is_unique and d.index.is_monotonic_increasing
    assert d.close.between(d.low,d.high).all()
    return d


def dex(name):
    d=pd.read_csv(M/(name+'_5m.csv'),index_col=0,parse_dates=[0])
    d=d.between_time('07:00','16:59').tz_localize(NY)
    d.index+=FIVE
    return d


def duk(name):
    data=[np.asarray(rows(p.read_bytes()),dtype=float) for p in sorted(M.glob(name+'_*.chart')) if p.stat().st_size>20]
    data=np.vstack([a for a in data if a.size])
    d=pd.DataFrame(data,columns=['ms','open','high','low','close','volume'])
    assert (d.ms%300000==0).all()
    d=d.drop_duplicates()
    dup=d.ms.duplicated(keep=False)
    if dup.any():
        print(name,'ambiguous quotes dropped',dup.sum(),flush=True)
        d=d.loc[~dup]
    d.index=ny(pd.to_datetime(d.pop('ms'),unit='ms',utc=True))+FIVE
    assert d.close.between(d.low,d.high).all()
    return d.loc[d.volume.gt(0)].sort_index()


def early():
    out=[]
    for year in range(2010,2013):
        d=pd.read_csv(M/f'data_USD_JPY_USD_JPY_S5_{year}.zip')
        s=d.utc.to_numpy('int64')
        assert (np.diff(s)>0).all() and (s%5==0).all()
        b=(s//300+1)*300
        idx=np.r_[b[:-1]!=b[1:],True]
        good=d.close.between(d.low,d.high)&d.close.between(40,300)&(d.volumn>0)&(b-s<=60)
        d=d.loc[idx&good].copy()
        d.index=ny(pd.to_datetime(b[idx&good],unit='s',utc=True))
        out.append(d.close[(d.index-FIVE).tz_convert('UTC').year==year])
    return pd.concat(out).sort_index()


def early_sp():
    """SPXUSD archive follows the NY clock. Validate over the 2013 overlap."""
    import zipfile
    blocks=[]
    for y in range(2010,2014):
        k=f'DAT_ASCII_SPXUSD_M1_{y}'
        with zipfile.ZipFile(M/(k+'.zip')) as f:
            d=pd.read_csv(f.open(k+'.csv'),header=None,sep=';',names=['t','open','high','low','close','vol'])
        d.index=ny(pd.DatetimeIndex(pd.to_datetime(d.t,format='%Y%m%d %H%M%S')).tz_localize(NY,ambiguous='NaT',nonexistent='NaT'))+G
        d=d[d.index.notna()]
        assert d.index.is_unique and d.index.is_monotonic_increasing
        blocks.append(d.close[(d.index.minute%5==0)&d.close.between(d.low,d.high)])
    return pd.concat(blocks)


def es_futures():
    # Primary 1-minute ES.c.0 series, retaining the last completed minute
    # at each 5-minute boundary. The daily settlement is never used intraday.
    series=[]
    for y in range(2017,2026):
        d=pd.read_parquet(M/f'ES_{y}.parquet')
        d.index=ny(d.index)+G
        d=d[(d.index.minute%5==0)&(d.volume>0)&d.close.between(d.low,d.high)]
        series.append(d.close)
    x=pd.concat(series).sort_index()
    assert x.index.is_unique
    return x


def cash_index():
    parts=[]
    for label,width in [('kg_DXY_1m.csv',1),('hs_DXY_5m.csv',5),('tk_DXY_15m.csv',15)]:
        d=pd.read_csv(M/label,index_col=0)
        d.columns=d.columns.str.lower()
        d.index=ny(pd.to_datetime(d.index,utc=True))+G*width
        parts.append(d.close)
    parts.append(yf('DX-Y.NYB_5m_2026-10-29.json').close)
    x=pd.concat(parts).dropna().sort_index()
    assert x.index.is_unique
    return x


def checks(rows,name,ref,x,y,*,levels=False):
    """Validate against shifted clocks at midday and at the release hour independently."""
    x=x.between_time('08:00','14:00').dropna()
    y=y.between_time('06:50','15:10').dropna()
    for shift in (0,-5,5,-60,60):
        z=pd.concat([x.rename('a'),y.shift(freq=G*shift).rename('b')],axis=1,join='inner').dropna()
        utc=z.index.tz_convert('UTC').hour-z.index.hour
        for zone,offset in [('EST',5),('EDT',4)]:
            for window,idx in [('control',z.index.hour>=12),('event_hour',z.index.hour==8)]:
                q=z[(utc==offset)&idx]
                value=np.nan
                if len(q)>3:
                    value=(q.a-q.b).abs().lt(1e-5).mean() if levels else q.a.corr(q.b)
                rows.append(dict(asset=name,reference=ref,zone=zone,slice=window,shift_min=shift,n=len(q),
                                 metric='level match' if levels else 'correlation',value=value))


def load():
    check=[]
    q={}
    for k,ref,inv in [('TU','ZN',1),('TY','ZN',1),('DX','6E',-1)]:
        x=regular(k)
        y=dex(ref)
        checks(check,k,('negative ' if inv<0 else '')+ref,x.close-x.open,(y.close-y.open)*inv)
        q[k]=x.close.where(x.volume>0)
        if k in ['TU','TY']:
            code='ZN' if k=='TY' else 'ZT'
            end=yf(code+'_yf_5m.json')
            hourly=yf(code+'_yf_1h.json')
            recent=end.close.where(end.volume>0)
            q[k]=pd.concat([q[k],recent[recent.index>q[k].index.max()]])
            checks(check,k,code+' hourly',hourly.close.where(hourly.volume>0),q[k],levels=True)
    idx=pd.read_csv(M/'dxy_2018_2026_5m.csv',index_col=0)
    idx.index=ny(pd.to_datetime(idx.index,utc=True))+FIVE
    checks(check,'DX','Dollar CFD',x.close-x.open,idx.close-idx.open)
    cfd=duk('DollarCFD')
    q['DollarCFD']=pd.concat([idx.close,cfd.close[cfd.index>idx.index.max()]])
    q['DXY']=cash_index()
    checks(check,'DXY','DX',q['DXY']-q['DXY'].shift(freq=15*G),q['DX']-q['DX'].shift(freq=15*G))
    sp=duk('SP500')
    es=dex('ES')
    late=yf('ES_yf_5m.json')
    es_min=es_futures()
    checks(check,'ES','independent 5min',es_min-es_min.shift(freq=FIVE),es.close-es.open)
    q['ES']=pd.concat([es_min,es.close.where(es.volume>0)[es.index>es_min.index.max()],late.close.where(late.volume>0)])
    older=early_sp()
    # Only 2013 has a liquid pre-open overlap. Earlier US500 is
    # regular-hours only or has inconsistent early clock behavior.
    checks(check,'SP500 early','SP500 CFD 2013',(older-older.shift(freq=FIVE)).loc['2013'],sp.close-sp.open)
    q['SP500']=pd.concat([older,sp.close.loc['2014':]])
    checks(check,'SP500','ES',sp.close-sp.open,es.close-es.open)
    yen=duk('USDJPY')
    j=dex('6J')
    checks(check,'USDJPY','negative 6J',yen.close-yen.open,j.open-j.close)
    e=early()
    early_check=regular('JY')
    checks(check,'USDJPY early','negative JY',e-e.shift(freq=FIVE),early_check.open-early_check.close)
    q['USDJPY']=pd.concat([e[e.index<yen.index.min()],yen.close])
    tmp=yf('^TNX_5m_2026-10-29.json')
    q['TNX']=tmp.close
    save(pd.DataFrame(check),'clock_checks')
    diary=[]
    for k,p in q.items():
        assert p.index.is_unique and p.index.is_monotonic_increasing,k
        p=p.dropna()
        assert (p>0).all(),k
        diary.append([k,len(p),p.index[0],p.index[-1],p.between_time('08:30','08:30').size])
        q[k]=p
    print(diary,flush=True)
    return q


def daily():
    y=pd.concat([pd.read_csv(p,usecols=['Date','2 Yr','10 Yr']) for p in sorted(M.glob('yields*.csv'))])
    y.index=pd.to_datetime(y.pop('Date'),format='%m/%d/%Y').dt.date
    assert y.index.is_unique
    daily={'UST2':y['2 Yr'].sort_index().dropna(),'UST10':y['10 Yr'].sort_index().dropna()}
    for k,sym in [('SPX','^GSPC'),('DXY_cash','DX-Y.NYB')]:
        daily[k]=yf(sym+'_1d_1996-01-01.json').close.dropna()
    return daily


def gdp_clocks():
    # A displayed release time in an economic calendar is a proxy, even on a
    # matching value. The two mirrors may share an upstream supplier.
    found=[]
    for src,paths in [('XAU',sorted((C/'xau').glob('*.csv'))),('Investing',[C/'invest.csv'])]:
        for p in paths:
            with p.open(encoding='utf-8-sig') as f:
                for r in csv.DictReader(f):
                    m=re.match(r'Atlanta Fed GDPNow\s+\(Q([1-4])\)',r['Event'])
                    if not m or not r['Actual'] or ':' not in r['Time']:
                        continue
                    t=(pd.Timestamp(r['Date']+' '+r['Time'],tz='Asia/Singapore').tz_convert('UTC') if src=='XAU'
                       else pd.Timestamp(r['DateTime'],tz='UTC')+4*pd.Timedelta(hours=1))
                    found.append(dict(vintage=str(t.tz_convert(NY).date()),quarter=int(m[1]),value=num(r['Actual']),proxy=t,src=src))
    a=read('dated_nowcasts').query('series=="atlanta" and stage=="final" and not live').copy()
    a['quarter']=a.period.str[-2:].astype(int)//3
    a=a.merge(pd.DataFrame(found),how='left')
    a['match']=((a.nowcast-a.value).abs()<=.050001)&(a.proxy.dt.tz_convert(NY).dt.hour.between(8,15))&(a.proxy<a.target_utc)
    save(a,'atlanta_calendar')
    ok=a[a.match].groupby('period').proxy.agg(['nunique','first'])
    return ok.loc[ok['nunique']==1,'first'].to_dict()


CLOSE={'TU':15,'TY':15,'DX':15,'DXY':16,'DollarCFD':16,'ES':16,'SP500':16,'USDJPY':17,'TNX':15}


def events(t):
    """Identify other scheduled US releases at the instant or inside the response window."""
    a=pd.read_csv(C/'other_releases.csv')
    a['time_utc']=pd.to_datetime(a.time_utc,utc=True)
    b=pd.read_csv(U/'us_calendar_tradingview_20261226.csv')
    b['time_utc']=pd.to_datetime(b.date,utc=True)
    b=b[b.title.str.contains('Jobs|Claims|GDP Growth|Durable Goods|Nonfarm Payrolls|Trade Balance|Retail Sales|PPI MoM|U[nm]employment Rate|Manufacturing Index|Import Prices MoM|Housing Starts|Building Permits|Personal Income MoM|Personal Spending MoM',na=False) &
        b.time_utc.gt(a.time_utc.max()) & b.actual.notna()]
    c=pd.concat([a[['time_utc','event']],b.rename(columns={'title':'event'})[['time_utc','event']]])
    ret=[]
    for dt,x in t.groupby('time_utc'):
        g=c[c.time_utc.between(dt,dt+60*G)]
        keys=set('GDP' if k=='gdp' else ('PCE' if k.startswith('pce') else 'CPI') for k in x.release)
        other=set(g.loc[g.time_utc==dt,'event'])
        if 'CPI' in keys:
            other={n for n in other if not n.startswith(('CPI ','Core CPI '))}
        if 'PCE' in keys:
            other={n for n in other if not n.startswith('Core PCE Price Index m/m')}
        if 'GDP' in keys:
            other={n for n in other if n!='Advance GDP q/q'}
        inside=set(g.loc[g.time_utc>dt,'event'])
        ret.append(dict(time_utc=dt,packet='+'.join(sorted(keys)),joint_gdp_pce=len(keys)>1,
                        simultaneous=' | '.join(sorted(other)),next_hour=' | '.join(sorted(inside))))
    out=pd.DataFrame(ret)
    save(out,'event_calendar')
    blocked=c[c.time_utc.dt.tz_convert(NY).dt.hour.isin([8,9])]
    return set(blocked.time_utc.dt.date)|set(t.time_utc.dt.date)


def local(d,h,m=0):
    return pd.Timestamp.combine(d,time(h,m)).tz_localize(NY)


def change(k,b,a):
    if pd.isna(b) or pd.isna(a):
        return np.nan
    return 100*(b-a) if k in ['UST2','UST10','TNX'] else 10000*(b/a-1)


def daily_events(x,calendar):
    records=[]
    for k,p in x.items():
        for dt in calendar:
            d=dt.date()
            if d not in p.index:
                continue
            i=p.index.get_loc(d)
            if i==0 or (d-p.index[i-1]).days>5:
                continue
            records.append(dict(time_utc=dt,asset=k,prior=p.index[i-1],start=p.iloc[i-1],close=p.iloc[i],
                                cc=change(k,p.iloc[i],p.iloc[i-1])))
    save(pd.DataFrame(records),'daily_events')


def observations():
    q=load()
    closes=daily()
    t=read('targets')
    t=t[t.time_utc.dt.year.ge(2010)&t.actual.notna()]
    clocks=sorted(t.time_utc.unique())
    blocked=events(t)
    daily_events(closes,clocks)
    atl=gdp_clocks()
    l=read('last_inputs')
    # Duplicated concurrent components are one last-input timestamp.
    l=l[~l.model.str.endswith(('_revised','_unadjusted','_day26')) &
        l.time_utc_target.isin(clocks)].drop_duplicates(['release','model','period'])
    sessions=sorted(set(closes['UST2'].index)|set(closes['SPX'].index)|set(t.time_utc.dt.date))
    loc={d:i for i,d in enumerate(sessions)}
    intraday=[]
    drift=[]
    for k,p in q.items():
        print('measuring',k,flush=True)
        end=CLOSE[k]
        def price(start):
            return p.get(start,np.nan)
        def finish(d):
            return price(local(d,end))
        valid={}
        for utc in clocks:
            dt=utc.tz_convert(NY)
            d=dt.date()
            i=loc[d]
            if dt.minute%5!=0 or i==0:
                continue
            start=price(dt)
            if pd.isna(start):
                continue
            prior=sessions[i-1]
            close=finish(d)
            non=next((day for day in sessions[max(0,i-10):i][::-1] if day not in blocked and
                      pd.notna(price(local(day,dt.hour,dt.minute)))),None)
            a=local(non,dt.hour,dt.minute) if non else None
            pre=finish(prior) if (d-prior).days<=5 else np.nan
            valid[utc]=start
            intraday.append(dict(time_utc=utc,asset=k,close_hour_ny=end,start=start,prior_day=prior,
                prev_close=pre,pre5=price(dt-FIVE),p30=price(dt+30*G),p60=price(dt+60*G),close=close,
                prior_drift=change(k,start,pre),pre5_drift=change(k,start,price(dt-FIVE)),
                m30=change(k,price(dt+30*G),start),m60=change(k,price(dt+60*G),start),eod=change(k,close,start),
                control_day=non,quiet30=change(k,price(a+30*G),price(a)) if non else np.nan,
                quiet60=change(k,price(a+60*G),price(a)) if non else np.nan,
                quiet_close=change(k,finish(non),price(a)) if non else np.nan))
        for r in l.itertuples():
            if r.time_utc_target not in valid:
                continue
            stamp=r.time_utc.tz_convert(NY)
            dt=r.time_utc_target.tz_convert(NY)
            d=dt.date()
            i=loc[d]
            starts=[]
            if r.clock=='end of NY day':
                if r.model=='atlanta' and r.period in atl:
                    starts.append(('calendar time',atl[r.period].tz_convert(NY)))
                # A date bound is not a quote. This proxy may precede the
                # update. The short window strictly starts after the bound.
                if sessions[i-1]<=stamp.date():
                    starts.append(('prior close proxy',local(sessions[i-1],end)))
                elif stamp.date() in loc:
                    starts.append(('vintage close proxy',local(stamp.date(),end)))
                starts.append(('after bound 5m',dt-FIVE))
                # First completed five-minute block after the known date
                # boundary, for instruments with overnight quotes.
                midnight=(stamp.normalize()+pd.DateOffset(days=1))+FIVE
                if midnight<dt:
                    starts.append(('after bound midnight',midnight))
            elif r.clock in ('timed','NFIB issue') and stamp.minute%5==0:
                starts.append(('timed',stamp))
            elif r.clock=='dated public snapshot':
                a=stamp.floor('5min')
                starts.append(('public snapshot floor',a))
            elif r.clock=='later of +4d NY EOD and ALFRED':
                first=next((day for day in sessions[max(0,i-25):i+1] if day>stamp.date()),None)
                if first:
                    starts.append(('after buffer',local(first,8,25)))
            for method,beg in starts:
                if beg>=dt or beg.date() not in loc:
                    continue
                length=i-loc[beg.date()]
                if length>2 and method not in ('timed','calendar time','vintage close proxy','after buffer','after bound midnight'):
                    continue
                # Long pre-moves are isolated, never in a short-window comparison.
                # Do not bridge contract switches on a long pre-move.
                if length>2 and (k in ['TU','TY','ES','DX'] or length>25):
                    continue
                a=price(beg)
                if pd.isna(a):
                    continue
                drift.append(dict(release=r.release,model=r.model,period=r.period,time_utc=r.time_utc_target,
                         asset=k,last_input=r.time_utc,anchor=method,begin=beg.tz_convert('UTC'),sessions=length,
                         p0=a,move=change(k,valid[r.time_utc_target],a)))
    df=pd.DataFrame(intraday)
    assert not df.duplicated(['time_utc','asset']).any()
    save(df,'market_events')
    dp=pd.DataFrame(drift)
    assert (dp.begin<dp.time_utc).all()
    save(dp,'input_drift')
    print(df.groupby('asset')[['m30','m60','eod','prior_drift']].count())


if __name__=='__main__':
    observations()
