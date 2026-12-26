"""Public, dated markets and C12 features. See code/README.md for clock choices."""
from functools import lru_cache
import json
import re
import sys
from zipfile import ZipFile
import numpy as np
import pandas as pd

from sources import CACHE, C12, END, NY, OUTPUT, previous, yf_file, prepare, fetch
from news import headlines
prepare()
sys.path.insert(0,str(C12))
import fx  # Pinned C12 price features
import tff  # Pinned weekly calendar, contract reader and percentile
DAY = pd.Timedelta(days=1)
US_END = pd.Timestamp('2026-12-24')
CHECK = pd.date_range('2026-12-22',END)


def _bars(symbol, interval, start):
    result, = json.loads(yf_file(symbol, interval, start).read_text())['chart']['result']
    meta = result['meta']
    assert meta['symbol']==symbol
    zone = meta['exchangeTimezoneName'] if interval=='1d' else NY
    t = pd.to_datetime(result['timestamp'],unit='s',utc=True).tz_convert(zone)
    if interval=='1d':
        t = t.tz_localize(None).normalize()
    out = pd.DataFrame(result['indicators']['quote'][0],index=t,dtype=float)
    assert t.is_monotonic_increasing and t.is_unique
    return out


@lru_cache(None)
def yahoo(symbol):
    """Exchange-date bars. Preserve blanks and leave holiday classification to each study."""
    return _bars(symbol,'1d',None).loc[:END]


@lru_cache(None)
def hourly(symbol, interval='1h', start=None):
    """Timezone-aware bar opens in New York time."""
    return _bars(symbol,interval,start)


@lru_cache(None)
def us():
    """H.15/Treasury CMT and daily spot index closes. D11 markets.cmt and daily."""
    body = ZipFile(previous('h15.zip')).read('H15_data.xml')
    tsy = pd.read_csv(previous('tsy2026.csv'),index_col='Date',parse_dates=['Date'],
                      date_format='%m/%d/%Y').sort_index().loc[:US_END]
    output = {}
    for n in (2,10):
        tag = f'SERIES_NAME="RIFLGFCY{n:02d}_N.B"'.encode()
        raw = body.split(tag,1)[1].split(b'</kf:Series>',1)[0]
        pairs = re.findall(r'OBS_STATUS="A" OBS_VALUE="([-0-9.]+)" TIME_PERIOD="([0-9-]+)"',raw.decode())
        fed = pd.Series({pd.Timestamp(d):float(v) for v,d in pairs}).sort_index().loc['1996':US_END]
        newest = tsy[str(n)+' Yr']
        overlap = newest.index.intersection(fed.index)
        assert len(overlap)>=200 and np.allclose(newest[overlap],fed[overlap],atol=.01)
        output[f'{n}y'] = newest.combine_first(fed)
    sp = yahoo('^GSPC').close.round(2)
    dx = yahoo('DX-Y.NYB').close.round(3)
    gaps = sp.index.difference(dx[dx.notna()].index)
    assert gaps.isin(pd.to_datetime(['2016-10-10','2016-11-11'])).all()
    for name in ['dxy_ref0.csv','dxy_ref4.csv']:
        archive = pd.read_csv(previous(name),index_col=0,parse_dates=[0],date_format='%m/%d/%Y').sort_index()
        assert archive.High.loc[gaps].gt(archive.Low.loc[gaps]).all()
        assert (archive.Price-dx).abs().loc['2016'].dropna().median()<.001
        if name=='dxy_ref0.csv':
            fixes = archive.Price.loc[gaps]
        else:
            assert np.allclose(fixes, archive.Price.loc[gaps])
    dx = dx.combine_first(fixes)
    # Yahoo non-trading rows include Sundays and US holidays. Confirm SPX grid first.
    assert dx.reindex(sp.index).notna().all()
    output.update(SPX=sp,DXY=dx.dropna())
    for key,x in output.items():
        x.name=key
        assert x.index.max()==US_END and x.index.is_unique
        assert x.reindex(CHECK[:3]).notna().all() and END not in x.index
    return output


GROUPS = [('w','m'),('ma50','ma200'),('y2w','y2m'),('rv',),('lev','levpct','levchg')]
FEATURES = sum(GROUPS,())
THRESHOLD = {'levpct':50,'rv':1}


def _asof(x, bounds, tolerance):
    return x.reindex(bounds,method='ffill',tolerance=tolerance*DAY)


def _validate(x):
    assert isinstance(x.index,pd.DatetimeIndex) and x.index.is_unique
    assert x.index.is_monotonic_increasing and x.index.tz is None
    assert x.index.max()<=END and x.index.equals(x.index.normalize())


@lru_cache(None)
def _nyse_early():
    import exchange_calendars as xc
    return xc.get_calendar('XNYS', start='1996-01-01', end=END).early_closes


def rate_cutoff(dates, tff=None, local=False):
    """Conservative availability bound for same-date US 2y controls."""
    dates=pd.DatetimeIndex(dates)
    if local or tff=='DXY':   # DXY vendor close can precede the CMT indication
        return dates-DAY
    if tff=='SPX':
        return dates-pd.to_timedelta(dates.isin(_nyse_early()).astype(int),unit='D')
    return dates


def states(px,pre,y2=None,kind='price',tff=None,local=False):
    """Use exact pre closes only. Set local for closes before the same-day US mark.

    Rates in percent, spreads in bp. A supplied 2y panel is domestic and can use
    its same-day local close. Overnight FX and US closes use local=False.
    """
    _validate(px)
    if not isinstance(pre,pd.Series):
        pre=pd.Series(pre)
    dates=pd.DatetimeIndex(pd.to_datetime(pre))
    assert dates.tz is None and (dates.dropna()<=END).all()
    if kind=='price':
        # C12 fx.state. Nonpositive futures prints cannot enter log changes.
        z=fx.state(px.where(px>0))[['fx_5d_pct','fx_21d_pct','above_50','above_200','rv_ratio']]
        z.columns=['w','m','ma50','ma200','rv']
    elif kind in ('yield','spread'):
        scale=100 if kind=='yield' else 1
        z=pd.DataFrame({'w':px.diff(5)*scale,'m':px.diff(21)*scale},index=px.index)
        for n in (50,200):
            mean=px.rolling(n).mean()
            z[f'ma{n}']=(px>mean).astype(float).where(mean.notna()&px.notna())
        vol=(px.diff()*scale).rolling(20).std()*np.sqrt(252)
        z['rv']=vol/vol.shift().rolling(252).median().replace(0,np.nan)
    else:
        raise ValueError(kind)
    for n,key in [(6,'w'),(22,'m')]:
        valid=(px>0) if kind=='price' else px.notna()
        z[key]=z[key].where(valid.rolling(n).sum().eq(n)).round(10)
    state=z.reindex(dates)
    uscut=rate_cutoff(dates,tff,local)
    rates=us()['2y'] if y2 is None else y2
    _validate(rates)
    rdates=rates.index.to_series()
    for n,maxdays,key in [(5,12,'y2w'),(21,40,'y2m')]:
        r=(rates.diff(n)*100).round(9)
        valid=rates.rolling(n+1).count().eq(n+1)&(rdates-rdates.shift(n)).dt.days.le(maxdays)
        state[key]=_asof(r.where(valid),uscut if y2 is None else dates,5).to_numpy()
    if tff is not None:
        contract=pd.read_csv(OUTPUT/'positions.csv',parse_dates=['released','report'])
        tape=contract[contract.asset==tff].set_index('released').sort_index()
        assert len(tape)>0,tff
        # TFF 15:30 ET is too late for CMT marks and some early closes.
        cutoff=uscut-int(tff in ('2y','10y'))*DAY
        cols=['lev','levpct','levchg']
        state[cols]=_asof(tape[cols],cutoff,10 if tff=='USDCNH' else 90).to_numpy()
    else:
        state[['lev','levpct','levchg']]=np.nan
    state.index=pre.index
    state.loc[~dates.isin(px[px.notna()].index),:]=np.nan
    return state[list(FEATURES)]


def _stats(y):
    v=y[np.isfinite(y)]
    return (len(v),100*(v>0).mean() if len(v) else np.nan,v.median() if len(v) else np.nan)


def splits(st,outcomes):
    """Strict price move signs, explicit ties. Compare every cell to the full outcome panel."""
    assert st.index.equals(outcomes.index)
    rows=[]
    for h,y in outcomes.items():
        base=_stats(y)
        for f in FEATURES:
            x=st[f]
            t=THRESHOLD.get(f,0)
            if f in ('w','m','y2w','y2m'):
                buckets={'>0':x>0,'<0':x<0,'=0':x==0}
            else:
                buckets={f'>{t}':x>t,f'<={t}':x<=t}
            for side,mask in buckets.items():
                rows.append((h,f,side,*_stats(y[mask]),*base))
    return pd.DataFrame(rows,columns=['horizon','feature','side','n','up_pct','median',
                                      'base_n','base_up_pct','base_median'])


def nearest(st,target,outcomes):
    """C12 neighbours.ranked adapted to the brief's features and arbitrary reaction columns.
    Restrict to the historical event set in the caller. No subsequent move in distance.
    """
    assert st.index.equals(outcomes.index) and st.index.is_unique
    blocks=pd.Series(0,index=st.index)
    losses=[]
    for group in GROUPS:
        parts={}
        if group==('y2w','y2m') and all(st[a].equals(st[b]) for a,b in zip(group,('w','m'))):
            continue
        for f in group:
            sd=st[f].std()
            if np.isfinite(target[f]) and np.isfinite(sd) and sd>1e-10:
                parts[f]=((st[f]-target[f])/sd)**2
        if parts:
            frame=pd.DataFrame(parts)
            blocks+=frame.notna().any(axis=1).astype(int)
            losses.append(frame.fillna(1).mean(axis=1))
    distance=pd.DataFrame({n:x for n,x in enumerate(losses)},index=st.index).mean(axis=1).pow(.5)
    result=st.join(outcomes)
    result.insert(0,'blocks',blocks)
    result.insert(0,'distance',distance)
    mask=(blocks>=3)&outcomes.notna().all(axis=1)
    return result[mask].sort_index(ascending=False).sort_values('distance',kind='stable').head(5)


@lru_cache(None)
def csi():
    """CSI 300 from launch. Baostock archive plus exchange-date Yahoo close."""
    q=pd.read_parquet(previous('CSI300.parquet'))
    assert q.source.eq('baostock').all() and not q.is_suspended.any()
    hist=q.set_index(pd.to_datetime(q.date)).close.sort_index().loc['2005-04-08':US_END]
    mark=yahoo('000300.SS').at[END,'close']
    raw=json.loads(yf_file('000300.SS').read_text())['chart']['result'][0]['meta']
    assert abs(hist.at[US_END]-raw['chartPreviousClose'])<.001
    assert np.isfinite(mark) and abs(mark-raw['regularMarketPrice'])<.001
    hist.loc[END]=round(mark,4)
    assert hist.reindex(CHECK).notna().all() and hist.index.is_unique
    return hist.rename('CSI300')


@lru_cache(None)
def fxclose(name):
    """C12/D11 17 NY. Keep explicitly missing weekdays on the index."""
    ticker={'USDTHB':'THB=X','USDCNH':'USDCNH=X'}[name]
    files=sorted(CACHE.glob('OANDA_'+name+'_*.parquet'))
    assert len(files)==(2 if name=='USDCNH' else 3)
    raw=pd.concat(pd.read_parquet(p) for p in files).sort_values('time')
    stamp=pd.to_datetime(raw.time,unit='s',utc=True).dt.tz_convert(NY)
    assert stamp.dt.hour.eq(17).all() and stamp.dt.minute.eq(0).all()
    raw.index=stamp.dt.tz_localize(None).dt.normalize()+DAY
    old=raw.close[raw.index.weekday<5]
    assert old.index.is_unique
    q=hourly(ticker).close
    tail=q[(q.index.hour==16)&(q.index.minute==0)&(q.index.weekday<5)].loc['2026-12-01':]
    tail.index=tail.index.tz_localize(None).normalize()
    change=((old/tail-1)*1e4).abs().dropna()
    assert len(change)>=7 and change.max()<50
    latest=US_END if name=='USDCNH' else END
    assert tail.loc[:latest].reindex(pd.bdate_range('2026-12-01',latest)).notna().all()
    if name=='USDCNH':
        assert pd.isna(tail.get(END))
    px=pd.concat([old.loc[:'2026-11-30'],tail.loc[:latest]])
    grid=pd.bdate_range(px.index.min(),latest).difference(
        pd.to_datetime(['2016-12-26','2017-01-02','2022-12-26']))
    grid=grid[(~grid.strftime('%m-%d').isin(['01-01','12-25']))|(grid==latest)]
    return px.reindex(grid).rename(name)

@lru_cache(None)
def dxy_hourly():
    """Yahoo DX-Y.NYB 1h closes on NY bar-open times, archived before Jan 2025."""
    f=fetch('AFRP_DXY_1h.csv',
        'https://raw.githubusercontent.com/mm01rahman/AFRP-Datasets/'
        'dfd18955373d9e549a706462b512d9a270c311fe/raw/dxy/dxy_1h_raw.csv',
        '3b5e07eeae336552512467c78da4312ae02a30adcf98a58656dd69e61a26aade')
    q=pd.read_csv(f,index_col=0,parse_dates=[0]).tz_convert(NY)
    assert q.source.eq('Yahoo Finance / DX-Y.NYB').all() and q.frequency.eq('1h').all()
    assert q.index.minute.isin([0,30]).all() and q.close.notna().all()
    live=hourly('DX-Y.NYB').close
    delta=(live-q.close).abs().dropna()
    assert len(delta)>9300 and (delta<.001).mean()>.995 and delta.max()<.03
    x=pd.concat([q.close.loc[:'2024-12-31'],live])
    assert x.index.is_unique and x.index.is_monotonic_increasing
    return x
