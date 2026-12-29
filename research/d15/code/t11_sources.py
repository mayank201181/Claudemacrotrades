"""D15 calendar scan inputs. Source checks before observing any rule performance."""
from hashlib import sha256
from datetime import UTC, datetime
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import json

import exchange_calendars as xc
import pandas as pd
import requests

from common import D, END, AUDIT, y10, long_usdjpy
from market import CACHE, eia_brent, boe_gold, tape, h10
from t03_sources import regional

W=D/'.cache/t11'
W.mkdir(exist_ok=True,parents=True)
RAW='https://raw.githubusercontent.com/'
VENDOR=RAW+'lcgr-jg/strategy_library/99c949faa6234d25ffc204fefed100c96b439bf2/cache/'
URLS={k:VENDOR+k+'__PX_LAST.parquet' for k in ['NKY_Index','DXY_Curncy','HSCEI_Index','KRX_Index','USDJPY_Curncy']}


def save(x,k):
    x.to_csv(D/f't11_{k}.csv',index=False,date_format='%Y-%m-%d',float_format='%.8g')


def fetch(k,url):
    p=W/k
    m=W/(k+'.receipt')
    if not p.exists():
        r=requests.get(url,allow_redirects=False,timeout=45,
                       headers={'User-Agent':'D15-public-research/1.0','Accept':'*/*'})
        if r.status_code!=200:
            raise ValueError((r.status_code,url))
        p.write_bytes(r.content)
        m.write_text(json.dumps(dict(name=k,url=url,utc=datetime.now(UTC).isoformat(),
                                     sha256=sha256(p.read_bytes()).hexdigest())))
    meta=json.loads(m.read_bytes())
    assert meta['url']==url and sha256(p.read_bytes()).hexdigest()==meta['sha256']
    return p

KRX=RAW+'FinanceData/fdr_krx_data_cache/8c32e4e852faca06e4247bc88b684e002ac6b162/data/index/'
KFILES={f'K{yr}':KRX+f'year_krx_index_1001/{yr}.csv' for yr in range(1995,2027)}
KFILES.update({f'KR{d}':KRX+f'krx_index_1001/{d}.csv' for d in ['2026-06-29','2026-07-17','2026-12-28']})
OIL={
'BRENT_W.csv':RAW+'pst-group/pysystemtrade/bbf5cf823e16be1cca27493a94099eb8cf33f6e7/data/futures/multiple_prices_csv/BRENT_W.csv',
'Brent05.csv':RAW+'abdoulayebalde-bit/exchange-rate-forecast/63f20c4a27d983f38130eebf1e5e207479358b70/data/raw/Brent_Oil_Futures_Historical_Data.csv',
'Brent16.csv':RAW+'JoelKetola/Brent_Vol_Model/3e9ce7e79c72cb8309f1dd124bd35a5a9fa3d66e/Brent%20Oil%20Futures%20Historical%20Data.csv'}


@lru_cache(None)
def sessions(code):
    if code=='XTKS':
        import pandas_market_calendars as mc
        early=mc.get_calendar('JPX').valid_days('1970-01-01','1996-12-31').tz_localize(None)
        return early.union(xc.get_calendar('XTKS',start='1997-01-01',end='2027-12-31').sessions)
    x=xc.get_calendar(code,start='1970-01-01',end='2027-12-31').sessions
    if code=='XKRX':
        import holidays
        d=pd.Timestamp('2026-07-17')
        assert holidays.KR(years=[2026]).get(d.date())=='제헌절'
        assert pd.read_csv(fetch('KR2026-07-17',KFILES['KR2026-07-17'])).empty
        x=x.difference(pd.DatetimeIndex([d]))
    return x


def exchange(x,code):
    idx=sessions(code)
    return x.reindex(idx[(idx>=x.first_valid_index())&(idx<=END)])


def recent(k):
    return pd.read_parquet(fetch(k,URLS[k])).set_index('date').value.sort_index()


def checked(x,y,key,minimum=100,limit=.02):
    """Overlap check on levels only, independently of any opening signal or market direction."""
    difference=(x-y).abs().dropna()
    assert len(difference)>=minimum
    return dict(pair=key,n=len(difference),within=int(difference.le(limit).sum()),tolerance=limit,
                start=difference.index.min(),end=difference.index.max(),max_abs=difference.max())


def source_rows():
    meta=[]
    for k in [*KFILES,*OIL,'DXY_Curncy','USDJPY_Curncy','HSCEI_Index','NKY_Index','NKY_official']:
        meta.append(json.loads((W/(k+'.receipt')).read_bytes()))
    for f in sorted(CACHE.glob('*.meta')):
        if any(f.name.startswith(s) for s in ('^HSCE_','^KS11_','^N225_','^GSPC_','DX-Y.NYB_',
                                                'BZ=F_','GC=F_','goldBoe','RBRTEd')):
            meta.append(json.loads(f.read_bytes()))
    save(pd.DataFrame(meta),'sources')


def kstock():
    def series(k):
        return pd.read_csv(fetch(k,KFILES[k]),index_col=0,parse_dates=True).Close
    keys=[k for k in KFILES if k!='KR2026-07-17']
    with ThreadPoolExecutor(4) as pool:
        x=pd.concat(pool.map(series,keys)).sort_index()
    assert x.index.is_unique and x.first_valid_index()==pd.Timestamp('1995-05-02')
    return x


def crude():
    """Near Brent futures from C18 feeds.brent, without a spot/future splice."""
    data=pd.read_csv(fetch('BRENT_W.csv',OIL['BRENT_W.csv']),parse_dates=[0],index_col=0)
    data=data[(data.index.hour==23)&(data.index.weekday<5)].loc['1989':'2011']
    data.index=data.index.normalize()
    prices=data.CARRY.copy()
    for start,end,month in [('2002-12-17','2002-12-27',20030200),('2003-08-15','2003-08-18',20031000)]:
        assert data.loc[start:end,'PRICE_CONTRACT'].eq(month).all()
        prices.loc[start:end]=data.loc[start:end,'PRICE']
    bars=[]
    for f,fmt in [('Brent05.csv','%m/%d/%Y'),('Brent16.csv','%d/%m/%Y')]:
        b=pd.read_csv(fetch(f,OIL[f]),index_col=0,parse_dates=[0],date_format=fmt).sort_index()
        bars.append(b.Price.where(b['Vol.'].notna()&b.High.gt(b.Low)))
    alt=bars[0].combine_first(bars[1])
    y=tape('BZ=F').round(2)
    fut=y.combine_first(prices).combine_first(alt)
    assert fut.index.is_unique
    # London sessions for the early IPE history, US date convention once
    # both independent series cover UK holidays. Include a prior overlap year.
    lon=sessions('XLON')
    ny=sessions('XNYS')
    dates=lon[(lon>=fut.first_valid_index())&(lon.year<=2005)].union(ny[(ny.year>=2006)&(ny<=END)])
    return fut.reindex(dates),checked(y,alt,'BZ vs archived Brent futures',1000,.10)


def build_series():
    checks=[]
    sp=exchange(tape('^GSPC').round(2),'XNYS')
    assert sp.notna().all()
    out={'SPX':sp}
    daily=regional()
    n=exchange(tape('^N225').round(2),'XTKS')
    n=n.combine_first(daily['NKY'].reindex(n.index))
    b=recent('NKY_Index')
    checks.append(checked(n,b,'Nikkei vs NKY',5000))
    n=n.combine_first(b.reindex(n.index))
    url='https://indexes.nikkei.co.jp/nkave/historical/nikkei_stock_average_daily_jp.csv'
    official=pd.read_csv(fetch('NKY_official',url),encoding='cp932',usecols=[0,1],header=0,names=['d','close'])
    official['d']=pd.to_datetime(official.d,errors='coerce')
    official=official.dropna(subset=['d']).set_index('d').close.astype(float)
    checks.append(checked(n,official,'Nikkei vs publisher',500))
    n=n.combine_first(official.reindex(n.index))
    assert n.loc[END]==official.loc[END]
    out['NKY']=n
    fdr=kstock()
    ks=tape('^KS11').round(2)
    checks.append(checked(ks,fdr,'KOSPI vs KRX',7000))
    # Prioritise the KRX cache when available, including historical Saturday sessions.
    kos=exchange(fdr.combine_first(ks),'XKRX')
    assert kos.loc['2026-06-29']==8394.65 and kos.loc[END]==5139.09
    if pd.notna(daily['KOSPI'].get(END)):
        assert abs(kos.loc[END]-daily['KOSPI'].loc[END])<.02
    out['KOSPI']=kos

    hs=exchange(tape('^HSCE').round(2),'XHKG')
    proxy=recent('HSCEI_Index')
    checks.append(checked(hs,proxy,'HSCEI vs named file',5000))
    hs=hs.combine_first(proxy.reindex(hs.index))
    hour=tape('^HSCE','1h').tz_convert('Asia/Hong_Kong')
    assert round(hour.loc['2026-12-28'].dropna().iloc[-1],2)==7609.85
    hs.at[END]=7609.85
    out['HSCEI']=hs

    dxy=exchange(tape('DX-Y.NYB').round(3),'XNYS')
    db=recent('DXY_Curncy')
    checks.append(checked(dxy,db,'DXY vs named file',5000,.10))
    dx=dxy.combine_first(db.reindex(dxy.index))
    # The Fed also has no print on these early dates. Retain the missing
    # index marks rather than infer a formal ICE holiday from that fact.
    fx=h10().JPY.dropna()
    rates=y10()
    closed=dx.index[(dx.index.year<1986)&dx.isna()&~dx.index.isin(rates.index)&~dx.index.isin(fx.index)]
    save(pd.DataFrame({'date':closed}),'dxy_closures')
    out['DXY']=dx
    out['UST10']=rates.loc['1970':]
    # H.10 noon references on US bond days for the early history. Full-year
    # observations use the same clock, even for the prior December anchor.
    out['JPYnoon']=fx.reindex(rates.loc['1971':'2006'].index)
    j=long_usdjpy()
    jb=recent('USDJPY_Curncy')
    checks.append(checked(j,jb,'NY17 USDJPY vs named file',3000,.25))
    out['JPY17']=j.combine_first(jb.reindex(j.index))

    boe=boe_gold()
    gc=exchange(tape('GC=F').round(2),'XNYS')
    checks.append(checked(gc,boe,'GC vs BoE gold level',3000,25))
    lon=sessions('XLON')
    out['LondonGold']=boe.reindex(lon[(lon>=boe.index.min())&(lon<=boe.index.max())])
    out['GoldFut']=gc

    brent,oil_test=crude()
    checks.append(oil_test)
    spot=eia_brent()
    checks.append(checked(brent,spot,'Brent futures vs EIA spot',5000,4))
    out['BrentSpot']=spot.reindex(lon[(lon>=spot.index.min())&(lon<=spot.index.max())])
    out['BrentFut']=brent
    save(pd.DataFrame(checks),'overlap')
    source_rows()
    return out


def select(key,year):
    # Keep the prior December mark and all subsequent marks in the same series.
    if key=='USDJPY':
        return 'JPYnoon' if year<=2005 else 'JPY17'
    if key=='Gold':
        return 'LondonGold' if year<=2016 else 'GoldFut'
    if key=='Brent':
        return 'BrentSpot' if year<=1989 else 'BrentFut'
    return key


ASSETS=['SPX','NKY','KOSPI','HSCEI','DXY','USDJPY','UST10','Brent','Gold']
TFF={'SPX':'13874+','NKY':'240743','USDJPY':'097741','DXY':'098662','UST10':'043602'}
EAST={'NKY','KOSPI','HSCEI','LondonGold','BrentSpot','JPYnoon','GoldFut','BrentFut','UST10'}


def inventory(out):
    entries=[]
    missing=[]
    for k,x in out.items():
        assert x.index.is_monotonic_increasing and x.index.is_unique
        first=x.first_valid_index()
        z=x.loc[max(first,pd.Timestamp('1974-12-01')):]
        if k=='BrentSpot':
            z=z.loc[:'1989']
        row=dict(source=k,first=first,last=x.last_valid_index(),n=z.notna().sum(),missing=z.isna().sum())
        for day in AUDIT:
            row[day.strftime('%Y-%m-%d')]=('retired' if x.index.max()<AUDIT.min() or k=='BrentSpot' else 'closed' if day not in x.index
                                         else 'unknown' if pd.isna(x.at[day]) else round(x.at[day],6))
        entries.append(row)
        for dt in z[z.isna()].index:
            missing.append(dict(source=k,date=dt))
    save(pd.DataFrame(entries),'availability')
    save(pd.DataFrame(missing),'gaps')
