"""Time-stamped public observations used for the Mexico biweekly CPI scan."""
import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from urllib.parse import urlsplit
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from sources import CODE, END, WORK

ROOT=WORK / 't10'
ROOT.mkdir(exist_ok=True,parents=True)
FXPIN='bd8f7e3ddfd35a6db5bb918e64cf37663c28d53c'
BASE=f'https://raw.githubusercontent.com/bunqii/OANDA_USDMXN_USDMXN/{FXPIN}/1/'
REGISTER={}


def fetch(name,url):
    assert urlsplit(url).scheme=='https' and urlsplit(url).hostname in {'raw.githubusercontent.com','query1.finance.yahoo.com','api.github.com'}
    assert name == Path(name).name
    path=ROOT/name
    if not path.exists():
        r=requests.get(url,allow_redirects=False,timeout=50,headers={'User-Agent':'D10-public-research/1.0'})
        if r.status_code!=200:
            raise ValueError(f'{name} HTTP {r.status_code}')
        path.write_bytes(r.content)
        time.sleep(.40)
    REGISTER[name]=dict(file=name,url=url,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                        fetched_utc=datetime.fromtimestamp(path.stat().st_mtime,timezone.utc).isoformat(timespec='seconds'))
    return path


def minute_month(m):
    end=m+pd.offsets.MonthEnd()
    key=f'OANDA_USDMXN_USDMXN_1_{m:%Y-%m-%d}_to_{end:%Y-%m-%d}.parquet'
    return fetch(f'{m:%Y-%m}.parquet',BASE+key)


def acquire():
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(minute_month,pd.date_range('2014-09-01','2026-06-01',freq='MS')))


NEWS='https://raw.githubusercontent.com/qweeqw231/macro-news/72e8fef86933ee6729e8b0f31e9b51c93eb2e584/data/archive/'
SIE='https://raw.githubusercontent.com/nanisadw3/banxico-datos/56cb81170ee53767c6f43e3c7f030dccdeca25f8/'
CAL='https://raw.githubusercontent.com/joaoalonsocasella/Economic_Calendar/12de302cd07ed419fbe1da405dffb316e74d4013/macro-calendar/data/raw/ICS/MEX.ics'
CITY='America/Mexico_City'


def calendar_inputs():
    """Share the historical Investing.com archive and its timestamps with §2."""
    files=pd.read_csv(CODE/'t02_sources.csv',index_col='file')
    rows=[]
    for y in range(2014,2027):
        name=f'xau{y}.csv'
        entry=files.loc[name]
        path=WORK/'t02'/name
        if not path.exists():
            path=fetch(name,entry.url)
        assert hashlib.sha256(path.read_bytes()).hexdigest()==entry.sha256
        REGISTER[name]=dict(file=name,url=entry.url,sha256=entry.sha256,
                            fetched_utc=entry.retrieved_utc)
        x=pd.read_csv(path)
        e=x[x['Cur.'].eq('MXN') & x.Event.str.startswith(('Interest Rate Decision','1st Half-Month CPI'))]
        rows.append(e.assign(source=name))
    x=pd.concat(rows,ignore_index=True)
    x['utc']=pd.to_datetime(x.Date+' '+x.Time).dt.tz_localize('Asia/Singapore').dt.tz_convert('UTC')
    x['event']=x.utc.dt.tz_convert(CITY).dt.tz_localize(None).dt.normalize()
    for field in ['Actual','Forecast','Previous']:
        x[field]=x[field].str.rstrip('%').astype(float)
    return x.sort_values('utc')


def current():
    """The 23 Dec poll is YoY. Keep its scale separate and validate the release time."""
    events=fetch('MEX.ics',CAL).read_text().split('BEGIN:VEVENT')
    row,=[s for s in events if 'DTSTART:20261223T120000Z' in s and '1st half-month Inflation(' in s]
    assert 'f9913a5f-4d81-4f73-a83f-4821ad8ca23d' in row
    articles=[]
    for d in ['2026-12-17','2026-12-23']:
        articles.extend(json.loads(fetch('archive'+d+'.json',NEWS+d+'.json').read_bytes())['items'])
    a={r['id']:r for r in articles}
    assert '墨西哥央行维持隔夜利率在6.25%不变' in a['dtkxim']['title']
    s=a['6nw58m']['summary']
    assert all(i in s for i in ['墨西哥12月上半月年化','4.68%','4.04%','路透社'])
    assert pd.Timestamp(a['6nw58m']['time'])<=pd.Timestamp('2026-12-23T22:00Z')
    return dict(event=END,release_utc=pd.Timestamp('2026-12-23T12:00Z'),actual=4.68,survey=4.04,
                unit='YoY %', source='6nw58m, Reuters poll via Wallstreetcn',meeting=pd.Timestamp('2026-12-17'),
                rate=6.25,prior_rate=6.25,policy_source='dtkxim + SIE',hold=True)


def rates():
    guide=fetch('banxico.md',SIE+'README.md').read_text()
    for value in ['SF43783','SF61745']:
        assert value in guide
    def get(k):
        name=k+'.csv'
        x=pd.read_csv(fetch(name,SIE+'docs/data/'+name),parse_dates=['fecha'],index_col='fecha').valor.loc[:END]
        assert x.index.is_unique and x.index.is_monotonic_increasing and x.notna().all() and x.index[-1]==END
        return x
    target=get('tasa_objetivo')
    tiie=get('tiie_28')
    assert target.loc['2026-12-16':].eq(6.25).all()
    assert tiie.index[0]==pd.Timestamp('2024-01-02') and tiie.index.to_series().diff().dt.days.max()<=5
    return target,tiie


def calendar(target):
    x=calendar_inputs()
    b=x[x.Event.str.startswith('Interest Rate Decision')].copy()
    b['prior_rate']=b.Actual.shift()
    # August 2018 repeats the old previous level. Use consecutive released levels.
    assert b.loc[b.Previous.ne(b.prior_rate) & b.prior_rate.notna(),'event'].dt.strftime('%F').tolist()==['2018-08-02']
    b['hold']=b.Actual.eq(b.prior_rate)
    b=b.rename(columns={'Actual':'rate','event':'meeting','source':'policy_source'})
    assert b.utc.is_monotonic_increasing and b.rate.notna().all()
    for r in b[b.meeting.ge('2024')].itertuples():
        assert target.loc[r.meeting]==r.prior_rate and target.loc[r.meeting+pd.Timedelta(days=1)]==r.rate
    c=x[x.Event.str.startswith('1st Half-Month CPI') & x.event.between('2014-09-01','2026-06-30')].copy()
    assert c.event.dt.to_period('M').tolist()==pd.period_range('2014-09','2026-06',freq='M').tolist()
    assert c.loc[c.Forecast.isna(),'event'].dt.strftime('%F').tolist()==['2019-06-24']
    assert c.Actual.notna().all()
    c=c.rename(columns={'Actual':'actual','Forecast':'survey'}).assign(unit='first half %')
    c=pd.merge_asof(c[['utc','event','actual','survey','source','unit']],
                    b[['utc','meeting','rate','prior_rate','policy_source','hold']],on='utc',allow_exact_matches=False)
    c=c.rename(columns={'utc':'release_utc'})
    c=pd.concat([c,pd.DataFrame([current()])],ignore_index=True)
    c['local_time']=c.release_utc.dt.tz_convert(CITY).dt.strftime('%H:%M')
    assert c.loc[c.event.lt('2019-07'),'local_time'].eq('08:00').all()
    assert c.loc[c.event.ge('2019-07'),'local_time'].eq('06:00').all()
    assert c.event.is_unique and (c.event-c.meeting).dt.days.between(0,80).all()
    # A decision later the same day does not enter the preceding policy state.
    same=b.set_index('meeting')
    c['later_decision_utc']=c.event.map(same.utc)
    c['later_decision_bp']=c.event.map(100*(same.rate-same.prior_rate))
    assert (c.later_decision_utc.isna() | c.release_utc.lt(c.later_decision_utc)).all()
    c['surprise_pp']=(c.actual-c.survey).round(6)
    # Per C03/C12, one trailing 3y SD of past errors in the same units only.
    for k,g in c.groupby('unit'):
        starts=g.event.searchsorted(g.event-pd.DateOffset(years=3))
        for i,left in enumerate(starts):
            past=g.surprise_pp.iloc[left:i].dropna()
            c.loc[g.index[i],'prior_n']=len(past)
            if len(past)>=12:
                c.loc[g.index[i],'sd_pp']=past.std(ddof=1)
    c['z']=c.surprise_pp/c.sd_pp.replace(0,np.nan)
    c['eligible']=c.z.notna()
    c['beat_on_hold']=c.surprise_pp.gt(0) & c.hold
    assert c.eligible.sum()==129 and c.loc[c.eligible,'beat_on_hold'].sum()==22
    assert not c.iloc[-1].eligible and c.iloc[-1].beat_on_hold
    overlap=c[c.eligible & c.beat_on_hold & c.later_decision_utc.notna()]
    assert len(overlap)==1 and overlap.iloc[0].event==pd.Timestamp('2021-06-24')
    assert overlap.iloc[0].later_decision_bp==25
    return c.set_index('event')


def final_marks():
    start=int(pd.Timestamp('2026-12-23T11:30Z').timestamp())
    end=int(pd.Timestamp('2026-12-23T13:30Z').timestamp())
    url=f'https://query1.finance.yahoo.com/v8/finance/chart/MXN%3DX?period1={start}&period2={end}&interval=1m'
    name='MXN1m.json'
    # Keep the two dated marks when the rolling minute query is no longer available.
    if not (ROOT/name).exists() and (CODE/'t10_calendar.csv').exists():
        prev=pd.read_csv(CODE/'t10_sources.csv',index_col='file').loc[name]
        assert prev.url==url
        REGISTER[name]=dict(file=name,**prev.to_dict())
        r=pd.read_csv(CODE/'t10_calendar.csv').iloc[-1]
        assert r.event=='2026-12-23'
        return pd.Series([r.start,r.hour],index=pd.to_datetime([r.start_bar_utc,r.hour_bar_utc],utc=True))
    h,=json.loads(fetch(name,url).read_bytes())['chart']['result']
    assert h['meta']['dataGranularity']=='1m' and h['meta']['symbol'] in ['MXN=X','USDMXN=X']
    s=pd.Series(h['indicators']['quote'][0]['close'],index=pd.to_datetime(h['timestamp'],unit='s',utc=True))
    return s.dropna()


def quotes(c):
    """Use closes of the pre-release and final in-hour minutes. Time stamps are minute opens."""
    frames=[]
    for p in acquire():
        q=pd.read_parquet(p,columns=['time','close','volume'])
        t=pd.to_datetime(q.time,unit='s',utc=True)
        mask=t.dt.hour.between(10,14) & t.dt.minute.isin([58,59]) & q.volume.gt(0)
        frames.append(pd.Series(q.close[mask].to_numpy(),index=t[mask]))
    x=pd.concat(frames+[final_marks()]).dropna()
    assert x.index.is_unique and x.index.is_monotonic_increasing and x.gt(0).all()
    c['fx_source']=np.where(c.index==END,'Yahoo 1m','OANDA 1m')
    for name,minute in [('start',-1),('hour',59)]:
        stamp=c.release_utc+pd.Timedelta(minutes=minute)
        loc=x.index.get_indexer(stamp,method='pad',tolerance=pd.Timedelta(minutes=1))
        assert (loc>=0).all()
        c[name]=x.iloc[loc].values
        c[name+'_bar_utc']=x.index[loc]
        c[name+'_lag_min']=(stamp-c[name+'_bar_utc']).dt.total_seconds().div(60)
        assert c[name+'_lag_min'].between(0,1).all()
    return c


def receipts():
    f=CODE/'t10_sources.csv'
    raw=pd.DataFrame(REGISTER.values()).sort_values('file').set_index('file')
    if f.exists():
        previous=pd.read_csv(f,index_col='file')
        assert raw[['url','sha256']].equals(previous[['url','sha256']])
    else:
        raw.to_csv(f)
