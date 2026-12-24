"""Time-stamped public observations used for the BoJ Summary of Opinions scan."""
import hashlib
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from urllib.parse import urlsplit
from pathlib import Path

import pandas as pd
import requests

from sources import CODE, END, WORK

ROOT=WORK / 't07'
ROOT.mkdir(exist_ok=True,parents=True)
FXPIN='4b79b8f4e6b74e295e4ba61a9d6f5c9cc0900cf5'
BASE=f'https://raw.githubusercontent.com/bunqii/OANDA_USDJPY_USDJPY/{FXPIN}/1/'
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
    key=f'OANDA_USDJPY_USDJPY_1_{m:%Y-%m-%d}_to_{end:%Y-%m-%d}.parquet'
    return fetch(f'{m:%Y-%m}.parquet',BASE+key)


def acquire():
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(minute_month,pd.date_range('2016-01-01','2026-12-01',freq='MS')))



# Japan dates after the final ForexFactoryScraper entry.
FF_EXTRA = {
    '2026-08-09': 'b7445bd038d20ff3ccf6bbddcdc0eb73b6f4535c',
    '2026-09-27': '7c53d4ec5a66dcfd27435b043033289b73795ad5',
    '2026-11-08': '5c39d6448ad42f5756f450eb79dba9b5c4cf5c0f',
}
BOJ = ('https://raw.githubusercontent.com/gtfintechlab/WorldCentralBanks/'
       '70a90d3c004a8fdb6d74df9e88455a42c0654022/raw_data/bank_of_japan/')
D08 = '590753c4ef3c796014085b8ae2d3c936c4069d47'
YAHOO = ('https://query1.finance.yahoo.com/v8/finance/chart/JPY%3DX?'
         'period1=1795564800&period2=1797987600&interval=5m')
JST = 'Asia/Tokyo'


def shared(name):
    """Re-use §2 inputs with exactly the same pins and receipts."""
    receipt = pd.read_csv(CODE/'t02_sources.csv').set_index('file').loc[name]
    path = WORK/'t02'/name
    if not path.exists():
        path=fetch(name,receipt.url)
    assert hashlib.sha256(path.read_bytes()).hexdigest()==receipt.sha256
    REGISTER[name]=dict(file=name,url=receipt.url,sha256=receipt.sha256,
                        fetched_utc=receipt.retrieved_utc)
    return path


def repo(rev,path):
    from io import BytesIO
    from sources import read_git
    blob=read_git(rev,path)
    REGISTER[path]=dict(file=path,
        url=f'https://github.com/mayank201181/Claudemacrotrades/blob/{rev}/{path}',
        sha256=hashlib.sha256(blob).hexdigest(),fetched_utc='2026-12-24')
    return pd.read_csv(BytesIO(blob))


def meetings():
    """The March 2020 replacement was summarised. The May special meeting explicitly was not."""
    import subprocess
    from sources import PINS
    a=repo(PINS['c12'],'research/c12/events.csv')
    a=a.loc[(a.kind=='decision') & (a.bank=='BoJ') & (a.date>='2015-12-18'),
            ['date','action','source']]
    b=repo(PINS['c12'],'research/c12/code/asia_exclusions.csv')
    b=b[b.bank.eq('BoJ') & b.date.ge('2016-01-01')].copy()
    assert b.date.tolist()==['2020-03-16','2020-05-22'] and b.delivered_bp.eq(0).all()
    note=fetch('22-05-2020.txt',BOJ+'2020/bank_of_japan_22-05-2020.txt')
    assert 'a Summary of Opinions for this meeting would not be compiled' in note.read_text()
    b=b.loc[b.date=='2020-03-16',['date','source']].assign(action='hold')
    assert a.loc[a.action.isna(),'date'].tolist()==['2015-12-18']
    text=fetch('dec15.pdf',BOJ+'2015/bank_of_japan_17-12-2015.pdf')
    decision=' '.join(subprocess.check_output(['pdftotext','-layout',str(text),'-']).decode().split())
    assert 'the monetary base will increase at an annual pace of about 80 trillion yen' in decision
    a.loc[a.date=='2015-12-18','action']='monetary base, no rate hike'
    named=repo(D08,'research/d08/code/t08_hikes.csv').query('date >= "2016-01-01"')
    assert set(a.loc[a.action=='hike','date'])==set(named.date.iloc[:-1])
    assert named.date.iloc[-1]=='2026-12-18' and named.delivered_bp.iloc[-1]==25
    s=pd.concat([a,b,named.tail(1)[['date','source','action']]]).sort_values('date')
    s=s.rename(columns={'date':'meeting','source':'meeting_source'}).reset_index(drop=True)
    s['meeting']=pd.to_datetime(s.meeting)
    s['hiked']=s.action.eq('hike')
    assert s.meeting.is_unique and s.action.notna().all()
    return s


def calendar():
    """Reconcile two dated historical calendars to the actual meeting inventory."""
    import json
    archive=pd.read_csv(shared('ff.csv'),header=None)
    ff=archive.loc[archive[3].eq('BOJ Summary of Opinions') & archive[1].eq('JPY')]
    utc=pd.to_datetime(ff[0],utc=True).tolist()
    src=['ff.csv']*len(utc)
    jp=archive[archive[1]=='JPY'].copy()
    jp['utc']=pd.to_datetime(jp[0],utc=True)
    same={t:', '.join(jp.loc[jp.utc.eq(t) & jp[3].ne('BOJ Summary of Opinions'),3])
          for t in utc}
    assert len(utc)==82
    for snap,pin in FF_EXTRA.items():
        name=f'{snap}-ff_calendar.json'
        listing=json.loads(fetch(name,f'https://raw.githubusercontent.com/jo-brxxn/test12/{pin}/ff_calendar.json').read_bytes())
        item,=[r for r in listing if r['country']=='JPY' and r['title']=='BOJ Summary of Opinions']
        utc.append(pd.Timestamp(item['date']).tz_convert('UTC'))
        src.append(name)
        same[utc[-1]]=', '.join(e['title'] for e in listing
                                 if e['date']==item['date'] and e['country']=='JPY'
                                 and e['title']!=item['title'])
    upcoming,=[r for r in json.loads(shared('forexfactory.json').read_bytes())['events']
               if r['country']=='JPY' and r['title']=='BOJ Summary of Opinions']
    utc.append(pd.Timestamp(upcoming['datetime']))
    src.append('forexfactory.json')
    stamps=pd.DatetimeIndex(utc).tz_convert(JST).tz_localize(None)
    dates={t.normalize():(t,f) for t,f in zip(stamps,src)}
    assert len(dates)==len(utc)
    added=[]
    for year in range(2018,2027):
        name=f'xau{year}.csv'
        x=pd.read_csv(shared(name))
        q=x[x['Cur.'].eq('JPY') & x.Event.eq('BoJ Summary of Opinions')]
        for r in q.itertuples():
            t=pd.Timestamp(r.Date+' '+r.Time)+pd.Timedelta(hours=1) # SGT calendar
            key=t.normalize()
            if key in dates:
                assert dates[key][0]==t
                dates[key]=(t,dates[key][1]+' + '+name)
            else:
                added.append(key)
                dates[key]=(t,name)
    assert pd.DatetimeIndex(added).strftime('%F').tolist()==['2021-10-01','2024-10-01','2026-03-30']
    cal=meetings()
    assert len(cal)==len(dates)==89
    cal['event']=sorted(dates)
    cal['clock_JST']=[dates[k][0].strftime('%H:%M') for k in cal.event]
    cal['release_utc']=[dates[k][0].tz_localize(JST).tz_convert('UTC').isoformat() for k in cal.event]
    cal['release_source']=[dates[k][1] for k in cal.event]
    cal['simultaneous_ff_jpy']=[same.get(pd.Timestamp(t), 'not checked') for t in cal.release_utc]
    coincident=cal.loc[cal.hiked & (cal.event<=END),'simultaneous_ff_jpy']
    assert (coincident!='').sum()==3 and not coincident.eq('not checked').any()
    assert coincident.str.contains('Tankan').sum()==1
    assert cal.event.iloc[-1]==pd.Timestamp('2026-12-28')
    assert (cal.event>cal.meeting).all() and (cal.event[:-1]<cal.meeting.shift(-1)[:-1]).all()
    assert cal.clock_JST.iloc[0]=='09:00' and cal.clock_JST.iloc[1:].eq('08:50').all()
    assert (cal.event-cal.meeting).dt.days.between(6,21).all()
    assert cal.meeting.iloc[-1]==pd.Timestamp('2026-12-18') and cal.hiked.iloc[-1]
    assert cal.iloc[:-1].hiked.sum()==6
    return cal.set_index('event')


def quotes(days,calendar):
    """Take the final pre-release OANDA minute and the 60-minute endpoint, never a later bar."""
    import json
    marks=[]
    for path in acquire():
        df=pd.read_parquet(path,columns=['time','close','volume'])
        # Each integer timestamp is a UTC bar open. Convert to minute-end JST before alignment.
        t=pd.to_datetime(df.time,unit='s')+pd.Timedelta(hours=9,minutes=1)
        keep=t.dt.hour.isin([8,9,10]) & t.dt.minute.isin([0,48,49,50,59]) & df.volume.gt(0)
        marks.append(pd.Series(df.close[keep].values,index=t[keep]))
    px=pd.concat(marks).dropna()
    assert px.index.is_monotonic_increasing and px.index.is_unique and px.gt(0).all()
    assert px.index[-1].normalize()==pd.Timestamp('2026-12-11')
    start=days+pd.Timedelta(hours=8,minutes=50)
    start=start.where(days!=pd.Timestamp('2016-01-08'),days+pd.Timedelta(hours=9))
    assert (start.strftime('%H:%M')[days.isin(calendar.index)]==calendar.clock_JST.to_numpy()).all()
    x=pd.DataFrame(index=days)
    x['source']='OANDA 1m'
    for name,at in [('start',start),('hour',start+pd.Timedelta(hours=1))]:
        loc=px.index.get_indexer(at,method='pad',tolerance=pd.Timedelta(minutes=1))
        x[name]=px.iloc[loc].values
        x[name+'_stamp']=px.index[loc]
        x.loc[loc<0,name]=float('nan')
        x.loc[loc<0,name+'_stamp']=pd.NaT
    # Freeze only the two bar closes used on December ordinary days. Yahoo's 5m window rolls.
    file=CODE/'t07_tail.csv'
    if not file.exists() or (ROOT/'JPY5m.json').exists():
        source=fetch('JPY5m.json',YAHOO)
        h,=json.loads(source.read_bytes())['chart']['result']
        assert h['meta']['symbol'] in ('JPY=X','USDJPY=X') and h['meta']['dataGranularity']=='5m'
        t=pd.to_datetime(h['timestamp'],unit='s',utc=True).tz_convert(JST).tz_localize(None)
        s=pd.Series(h['indicators']['quote'][0]['close'],index=t+pd.Timedelta(minutes=5))
        s=s[~s.index.duplicated(keep='first')].dropna()
        ext=pd.DataFrame(index=days[days>'2026-12-11'])
        for name,hr in [('start',8),('hour',9)]:
            t=days+pd.Timedelta(hours=hr,minutes=50)
            val=pd.Series(s.reindex(t).values,index=days)
            err=(x[name]/val-1).abs().dropna()
            assert len(err)>=8 and err.max()<.0002
            ext[name]=val.reindex(ext.index)
        if not file.exists():
            ext.rename_axis('event').to_csv(file,float_format='%.12g')
    else:
        r=pd.read_csv(CODE/'t07_sources.csv').set_index('file').loc['JPY5m.json']
        assert r.url==YAHOO
        REGISTER['JPY5m.json']=dict(file='JPY5m.json',**r.to_dict())
    ext=pd.read_csv(file,index_col='event',parse_dates=['event'])
    assert ext.index.equals(days[days>'2026-12-11'])
    x.loc[ext.index,'source']='Yahoo 5m'
    for name,hr in [('start',8),('hour',9)]:
        x.loc[ext.index,name]=ext[name]
        times=ext.index+pd.Timedelta(hours=hr,minutes=50)
        x.loc[ext.index,name+'_stamp']=times.where(ext[name].notna())
    for name,at in [('start',start),('hour',start+pd.Timedelta(hours=1))]:
        lag=(at-x[name+'_stamp']).dt.total_seconds().div(60)
        assert lag.dropna().between(0,1).all()
        x[name+'_lag_min']=lag
        x[name+'_stamp']=x[name+'_stamp'].dt.strftime('%F %H:%M')
    return x


def receipts():
    for name,r in REGISTER.items():
        assert name==r['file']
    f=CODE/'t07_sources.csv'
    raw=pd.DataFrame(REGISTER.values()).sort_values('file').set_index('file')
    if f.exists():
        previous=pd.read_csv(f,index_col='file')
        assert raw[['url','sha256']].equals(previous[['url','sha256']])
    else:
        raw.to_csv(f)
