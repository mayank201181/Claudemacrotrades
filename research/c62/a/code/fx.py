"""Download FX price sources into fx_cache, then construct the FX panel input.
Rebuild in an empty working folder with nice -n 15 python /path/to/code/fx.py fetch investing build.
For a cached replay, specify build only. The Yahoo 60m comparison is a rolling archive and may change.
Dukascopy requests follow technicals/feeds.py; NY clock per technicals/data.py.
"""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import time, json, requests, datetime as dt, gzip, sys
cache=Path("fx_cache")
cache.mkdir(exist_ok=True)
groups={'dollar_pairs':'EURUSD USDJPY GBPUSD USDCHF AUDUSD NZDUSD USDCAD USDSEK USDNOK USDMXN USDZAR USDBRL',
        'asian_fx':'USDCNH USDKRW USDINR USDIDR USDTHB USDSGD USDTWD',
        'crosses':'EURJPY EURGBP EURCHF EURAUD AUDJPY AUDNZD GBPJPY CADJPY'}
markets={m:g for g,s in groups.items() for m in s.split()}
duka="https://freeserv.dukascopy.com/2.0/index.php"
yahoo="https://query1.finance.yahoo.com/v8/finance/chart/"
anchor=int(dt.datetime(2026,12,31,0,tzinfo=dt.timezone.utc).timestamp())
def get(key,url,params=None):
    f=cache/(key+'.gz')
    if f.exists():return gzip.decompress(f.read_bytes())
    for j in range(4):
        try:
            r=requests.get(url,params=params,headers={'User-Agent':'Mozilla/5.0',**({'Referer':'https://freeserv.dukascopy.com/'} if url==duka else {})},timeout=30)
            if r.status_code==404:return b''
            r.raise_for_status()
            data=r.content
            if url==duka:assert data.strip().startswith(b'a45(')
            if url.startswith(yahoo):assert b'chart' in data[:30]
            f.write_bytes(gzip.compress(data,compresslevel=1,mtime=0))
            return data
        except Exception as exc:
            print(key,exc,flush=True)
            time.sleep(2**j)
    raise RuntimeError(key)
def fetchduka(m):
    cursor=anchor
    for j in range(12):
        key=f'{m}_{cursor}'
        params=dict(path="chart/json3",instrument=m[:3]+"/"+m[3:],offer_side="BID",interval="1HOUR",time_direction="P",last_update=cursor*1000,limit=30000,splits="true",stocks="true",jsonp="a45")
        b=get(key,duka,params)
        if not b:break
        rows=[v for v in json.loads(b.strip()[4:-2]) or [] if isinstance(v,list) and len(v)==6]
        if not rows:break
        start=min(row[0] for row in rows)//1000
        print(m,j,len(rows),dt.datetime.fromtimestamp(start,dt.timezone.utc).date(),dt.datetime.fromtimestamp(rows[0][0]/1000,dt.timezone.utc).date(),flush=True)
        if start>=cursor or start<=946684800:break
        cursor=start-1
        time.sleep(.15)
def ysymbol(m):return (m[3:] if m.startswith('USD') else m)+'=X'
def fetchyahoo(m):
    for key,params in [('h',dict(interval='60m',range='730d')),('d',dict(interval='1d',period1=946598400,period2=anchor+86400))]:
        b=get(f'{m}_{key}',yahoo+ysymbol(m),params)
        if not b:continue
        x=json.loads(b)['chart']['result'][0]
        print(m,key,len(x['timestamp']),x['meta']['symbol'],x['meta']['exchangeTimezoneName'],dt.datetime.fromtimestamp(x['timestamp'][-1],dt.timezone.utc),flush=True)
        time.sleep(.4)
def fetch():
    with ThreadPoolExecutor(2) as p:
        futures=[p.submit(fetchduka,m) for m in list(markets)+["NZDJPY","EURNZD"]]
        futures+=[p.submit(fetchyahoo,m) for m in markets]
        for f in futures:
            try:f.result()
            except Exception as exc:print('download failure',exc,flush=True)
if __name__=='__main__' and 'fetch' in sys.argv:fetch()
inv='https://api.investing.com/api/financialdata/historical/'
ih={'User-Agent':'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36','domain-id':'www','Origin':'https://www.investing.com','Referer':'https://www.investing.com/'}
# Investing cash FX ids, from investpy/resources/currency_crosses.csv, no ?cid= alternates.
ids={'AUDUSD': 5, 'EURAUD': 15, 'AUDJPY': 49, 'AUDNZD': 50, 'USDBRL': 2103, 'USDCAD': 7, 'CADJPY': 51, 'USDCHF': 4, 'EURCHF': 10, 'USDCNH': 961728, 'EURUSD': 1, 'EURGBP': 6, 'EURJPY': 9, 'GBPUSD': 2, 'GBPJPY': 11, 'USDIDR': 2138, 'USDINR': 160, 'USDJPY': 3, 'USDKRW': 650, 'USDMXN': 39, 'USDNOK': 59, 'NZDUSD': 8, 'USDSEK': 41, 'USDSGD': 42, 'USDTHB': 147, 'USDTWD': 2206, 'USDZAR': 17}
onshore='USDBRL USDINR USDIDR USDKRW USDTHB USDTWD'.split()
def fetchinv(m,until=2026):
    for y in range(2000 if m!='USDCNH' else 2010,until+1,4):
        f=cache/f'{m}_inv_{y}.gz'
        if f.exists():continue
        url=inv+str(ids[m])+f'?start-date={y}-01-01&end-date={min("2026-12-30",str(y+3)+"-12-31")}&time-frame=Daily'
        for j in range(4):
            try:
                r=requests.get(url,headers=ih,timeout=26)
                r.raise_for_status()
                x=r.json()['data'] or []
                print(m,y,len(x),x[0]['last_closeRaw'] if x else '-',flush=True)
                f.write_bytes(gzip.compress(json.dumps(x).encode(),compresslevel=1,mtime=0))
                time.sleep(.2)
                break
            except Exception as err:
                print(m,y,err,flush=True);time.sleep(2**j)
        else:raise RuntimeError(url)
if __name__=='__main__' and 'investing' in sys.argv:
    for m in onshore+[m for m in markets if m not in onshore]:fetchinv(m)
import pandas as pd, numpy as np
cols=['open','high','low','close']
ny='America/New_York'
def datefilter(x):
    x=x.loc['2000-01-01':'2026-12-30'].copy()
    return x[(x.index.day_of_week<5)&~((x.index.month==1)&(x.index.day==1))&~((x.index.month==12)&(x.index.day==25))]
def grouped(m):
    rows=[]
    for f in sorted(cache.glob(m+'_[0-9]*.gz')):
        rows.extend(x for x in json.loads(gzip.open(f).read().strip()[4:-2]) or [] if isinstance(x,list) and len(x)==6)
    if not rows:return pd.DataFrame(columns=cols,index=pd.DatetimeIndex([]))
    x=pd.DataFrame(rows,columns=['stamp',*cols,'volume'])
    x.index=pd.to_datetime(x.pop('stamp'),unit='ms',utc=True)
    x=x[~x.index.duplicated(keep="first")].sort_index()
    x=x.loc[(x.volume>0)&(x.low>0)&(x.low<=np.minimum(x.open,x.close))&(x.high>=np.maximum(x.open,x.close))&(x.index.minute==0)&(x.index.second==0)]
    if m=='USDCNH':x=x[(x.low>4)&(x.high<12)]
    t=x.index.tz_convert(ny).tz_localize(None)+pd.Timedelta(hours=7)
    x['hour']=t.hour
    g=x.groupby(t.normalize())
    a=g.agg(dict(open='first',high='max',low='min',close='last',hour='last'))
    a['n']=g.size()
    return datefilter(a)
def invdata(m):
    rows=[]
    for f in cache.glob(m+'_inv_*.gz'):rows.extend(json.loads(gzip.open(f).read()))
    if not rows:return pd.DataFrame(columns=cols,index=pd.DatetimeIndex([]))
    x=pd.DataFrame(rows,columns=['rowDateTimestamp','last_openRaw','last_maxRaw','last_minRaw','last_closeRaw'])
    x.index=pd.to_datetime(x.rowDateTimestamp.str[:10])
    for c,n in zip(cols,['open','max','min','close']):x[c]=pd.to_numeric(x['last_'+n+'Raw'],errors='coerce')
    return datefilter(x[~x.index.duplicated(keep='last')&(x.close>0)][cols].sort_index())
def yy(m,hourly=True):
    f=cache/(m+('_h.gz' if hourly else '_d.gz'))
    if not f.exists():return pd.Series(dtype=float,index=pd.DatetimeIndex([]))
    x=json.loads(gzip.open(f).read())['chart']['result'][0]
    t=pd.to_datetime(x['timestamp'],unit='s',utc=True)
    z=pd.Series(x['indicators']['quote'][0]['close'],index=t).dropna()
    if hourly:
        z=z.loc[(z.index.minute==0)&(z.index.second==0)]
        d=z.index.tz_convert(ny).tz_localize(None)+pd.Timedelta(hours=7)
    else:d=z.index.tz_convert(x['meta']['exchangeTimezoneName']).tz_localize(None)
    return datefilter(z.groupby(d.normalize()).last())
def dukadays(m):
    z=grouped(m)
    if m=='USDZAR':z=z.loc['2004-11-19':] # isolated early ticks preceding a >1-year gap
    z=z[(z.hour==23)&(z.close>0)].copy()
    ref=z.close.shift().rolling(61,min_periods=5).median()
    z=z[ref.isna()|z.close.between(.5*ref,2*ref)].copy()
    return z
if __name__=='__main__' and 'cache' in sys.argv:
    for m in list(markets)+['NZDJPY','EURNZD']:
        if m not in onshore:
            z=dukadays(m)
            print(m,len(z),z.close.pct_change().abs().nlargest(2).round(3).to_dict(),z.index.to_series().diff().nlargest(2).to_dict(),flush=True)
            z.rename_axis('date').to_csv(cache/(m+'.csv'))

def compare(x,y):
    d=(x/y-1).abs().dropna()*1e4
    return len(d),round(float(d.median()),3),round(float(d.quantile(.99)),3)

def pricebuild():
    native={}
    for m in list(markets)+['NZDJPY','EURNZD']:
        if m in onshore:continue
        f=cache/(m+'.csv')
        z=pd.read_csv(f,index_col='date',parse_dates=['date']) if 'cached' in sys.argv else dukadays(m)
        z['basis']=np.where((z.n==24)&(z.high>z.low),'high_low','close')
        z['clock']='17:00 America/New_York'
        native[m]=z
    s={k:v.close for k,v in native.items()}
    # Where native hourly history is broken, derive a closing mark only
    # from same-session 17 NY legs. Ratio of bids is indicative, not executable.
    synth={}  # No CNH interpolation in the published panel
    synth['USDJPY']=s['EURJPY']/s['EURUSD']
    jpy=s['USDJPY'].combine_first(synth['USDJPY'])
    synth['NZDUSD']=(s['NZDJPY']/jpy).combine_first(s['EURUSD']/s['EURNZD'])
    nzd=s['NZDUSD'].combine_first(synth['NZDUSD'])
    synth.update(EURAUD=s['EURUSD']/s['AUDUSD'],AUDNZD=s['AUDUSD']/nzd,
        GBPJPY=s['GBPUSD']*jpy,CADJPY=jpy/s['USDCAD'])
    results=[]; meta=[]; tests=[]
    for m,g in markets.items():
        v=invdata(m)
        assert v.index.max()==pd.Timestamp('2026-12-30'),m
        h=yy(m);d=yy(m,False)
        if m in native:
            z=native[m].copy()
            if m in synth:
                cross=synth[m].dropna()
                ix=cross.index.difference(z.index)
                cross=cross.loc[ix].to_frame('close')
                cross['basis']='close'
                cross['clock']='17:00 America/New_York cross'
                z=pd.concat([z,cross],sort=False).sort_index()
            # Add the vendor's historical proxy for early years and sustained gaps
            # only. Do not oscillate between providers for one-day holidays.
            sel=v.index<z.index.min()
            gaps=z.index.to_series().diff()
            for t,gap in gaps[gaps>pd.Timedelta(days=14)].items():
                sel|=(v.index>t-gap)&(v.index<t)
            proxy=v.loc[sel].copy()
            benchmark=z.close
            src=f'{duka} BID {m} hourly | {inv}{ids[m]}'
            check=compare(v.close,benchmark)
            label='Dukascopy NY'
        else:
            proxy=v.copy()
            benchmark=v.close
            src=f'{inv}{ids[m]}'
            check=compare(v.close,h)
            label='Yahoo hourly last by 17 NY'
        # Omit third and subsequent unchanging closes per technicals/data.clean.
        proxy=proxy[proxy.groupby(proxy.close.ne(proxy.close.shift()).cumsum()).cumcount()<2].copy()
        proxy['basis']='close';proxy['clock']='vendor FX close (time unknown)'
        x=pd.concat([z,proxy],sort=False).sort_index() if m in native else proxy
        x=x[cols+['basis','clock']].copy()
        assert x.index.is_unique and x.index.max()==pd.Timestamp('2026-12-30')
        assert check[0]>=20 and check[1]<100,(m,check)
        x[cols]=x[cols].round(6)
        for c in cols[:-1]:x[c]=x[c].where(x.basis=='high_low',x.close)
        x.index.name='date';x['market']=m;x['class']=g
        results.append(x.reset_index()[['market','class','date',*cols,'basis','clock']])
        note=f'{len(proxy)} Investing cash close proxies (time unknown, no range), {int((x.clock.str.endswith("cross")).sum())} indicative NY crosses. Investing v {label} median abs difference {check[1]} bp on {check[0]} matching dates. No Yahoo daily used.'
        if m in native:note+=f' Full 24h NY OHLC on {int((x.basis=="high_low").sum())} dates, other days close only.'
        else:note+=' No continuous hourly NY source validated for whole history.'
        meta.append([m,src,note])
        tests.append([m,label,'Dukascopy NY including crosses' if m in native else 'Investing daily',yahoo+ysymbol(m),*check,*compare(d,benchmark),*compare(d,benchmark.shift(1)),*compare(h,benchmark),len(proxy),int((x.clock.str.endswith('cross')).sum()),int((x.basis=='high_low').sum()),(x.index.to_series().diff().max()).days])
        print(m,len(x),x.index.min(),x.index.max(),note,'max gap',x.index.to_series().diff().max(),'largest',x.close.pct_change().abs().nlargest(2).round(3).to_dict(),flush=True)
    pd.concat(results).to_csv('fx.csv',index=False)
    pd.DataFrame(meta,columns=['market','source','warnings']).to_csv('fxmeta.csv',index=False)
    heads=[p+'_'+s for p in ('vendor_vs_check','yahoo_daily_vs_same','yahoo_daily_vs_prior','yahoo_hourly_vs_same') for s in ('n','med_abs_bp','p99_abs_bp')]
    pd.DataFrame(tests,columns=['market','vendor_check','yahoo_check','yahoo_url',*heads,'vendor_close_n','cross_close_n','full_NY_n','max_gap_calendar_days']).to_csv('fx_checks.csv',index=False)
if __name__=='__main__' and 'build' in sys.argv:pricebuild()
