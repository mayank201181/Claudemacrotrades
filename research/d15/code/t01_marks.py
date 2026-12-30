"""Clock-aligned release, close and following marks. Raw prices stay in .cache."""
from io import BytesIO
from zipfile import ZipFile
import json
import pandas as pd
import numpy as np
import pandas_market_calendars as mc

from t01_calendar import NY, events
from t01_inputs import WORK, D

START = '2006-01-01'
END = pd.Timestamp('2026-12-28')
CUT = pd.Timestamp('2026-12-28 17:00')
SYMBOLS = dict(USDJPY='USDJPY',EURUSD='EURUSD',Gold='GC',TU='ZT',TY='ZN')
TIMES = {'GC':'13:30','ZT':'15:00','ZN':'15:00','USDJPY':'17:00','EURUSD':'17:00'}


def ny(ts):
    return pd.DatetimeIndex(ts).tz_convert(NY).tz_localize(None)


def yahoo(ticker, interval):
    z = json.loads((WORK/f'{ticker}{interval}.json').read_text())['chart']['result'][0]
    idx = ny(pd.to_datetime(z['timestamp'],unit='s',utc=True))
    x = pd.DataFrame(z['indicators']['quote'][0],index=idx)
    width = {'5m':5,'1h':60,'1d':0}[interval]
    regular = (idx.second==0)&(idx.minute%max(1,width)==0)
    if interval=='1d':
        regular &= idx.hour<17
    x = x[regular]
    x.index = x.index + pd.Timedelta(minutes=width)
    x = x.loc[:CUT]
    if interval=='1d':
        x.index = x.index.normalize()
        assert x.index.is_unique
    return x.close


def at(q,time):
    s = q.between_time(time,time).copy()
    s.index = s.index.normalize()
    assert s.index.is_unique
    return s


def extract(s,width):
    """C33 endpoint rule. Strict endpoint quotes plus >=45 intervening M1, all twelve M5."""
    assert s.index.is_unique
    p = at(s,'08:30')
    h = at(s,'09:30')
    counts = s.between_time('08:30','09:30',inclusive='right').groupby(lambda x:x.normalize()).count()
    ok = counts.ge(45 if width==1 else 12)
    return pd.DataFrame({'p':p,'h':h,'nquotes':counts,'whole':ok})


def fx(asset):
    bars,days = [],[]
    with ZipFile(WORK/f'{asset}.zip') as z:
        for name in sorted(z.namelist()):
            if not name.endswith('.parquet') or not ('/1/' in name or '/D/' in name):
                continue
            df = pd.read_parquet(BytesIO(z.read(name)))
            if '/1/' in name and len(df)<1000:
                continue
            df = df[df.volume.gt(0)&df.low.gt(0)&df.close.between(df.low,df.high)]
            t = ny(pd.to_datetime(df.time,unit='s',utc=True))
            if '/1/' in name:
                t = t + pd.Timedelta(minutes=1)
                s = pd.Series(df.close.values,index=t)
                bars.append(s.between_time('08:30','09:30'))
            else:
                valid = (t.hour==17)&(t.minute==0)&df.high.gt(df.low).to_numpy()
                days.append(pd.Series(df.close.values[valid],index=t[valid].normalize()+pd.Timedelta(days=1)))
    daily = pd.concat(days).sort_index().loc[START:END]
    assert daily.index.is_unique
    y = at(yahoo(asset,'1h'),'17:00')
    overlap = (y/daily-1).abs().dropna()
    assert len(overlap)>100 and overlap.quantile(.95)<.002
    # OANDA D bar start plus one local calendar day, then the 16:00 NY Yahoo H1 bar.
    daily = daily.combine_first(y)
    cal = pd.bdate_range(START,END)
    cal = cal[~cal.strftime('%m%d').isin(['0101','1225'])]
    x = extract(pd.concat(bars).sort_index(),1).reindex(cal)
    x['c'] = daily.reindex(cal)
    x['state_c'] = x.c
    x['mark'] = np.where(x.index.isin(pd.concat(days).index),'OANDA','Yahoo H1')
    x['tape'] = 'OANDA'
    x['clock'] = '17:00'
    return x


def notes(asset):
    x = pd.read_csv(WORK/f'{asset}.csv')
    x = x[(x.Volume.gt(0)|x.High.gt(x.Low))&x.Close.between(x.Low,x.High)]
    # End stamps on the Chicago clock. CT-to-ET offset is one hour.
    t = pd.to_datetime(x.Date+' '+x.Time, format='%m/%d/%Y %H:%M') + pd.Timedelta(hours=1)
    s = pd.Series(x.Close.values,index=t).sort_index().loc[START:END]
    terminal=s.groupby(s.index.normalize()).tail(1)
    terminal=terminal[terminal.index.strftime('%H:%M').isin(['11:15','13:00','13:15','14:00','15:00'])]
    last=pd.DataFrame({'c':terminal.values,'end':terminal.index.strftime('%H:%M')},
                      index=terminal.index.normalize())
    return extract(s,5).join(last,how='outer')


# UTC-labelled archive spans three clock conventions. Raw terminal times
# moved from 22:59 to 23:54 on 9 May 2011. In spring 2025 the files with a
# 00:00 start and a 21:00–21:59 break alternate with older wall-time files.
GOLD_CLOCK = [
    ("2006-01-01","2011-05-09","Europe/Berlin"),
    ("2011-05-09","2025-03-24","Europe/Helsinki"),
    ("2025-03-24","2025-04-01","UTC"),
    ("2025-04-01","2025-04-07","Europe/Helsinki"),
    ("2025-04-07","2025-05-01","UTC"),
    ("2025-05-01","2025-05-20","Europe/Helsinki"),
    ("2025-05-20","2025-05-21","UTC"),
    ("2025-05-21","2025-05-26","Europe/Helsinki"),
    ("2025-05-26","2025-05-28","UTC"),
    ("2025-05-28","2025-06-16","Europe/Helsinki"),
    ("2025-06-16","2026-12-29","UTC"),
]


def metal():
    """Vendor timestamps switch from Central to Eastern European wall time and then UTC."""
    pieces = []
    for path in sorted(WORK.glob('20*.zip')):
        with ZipFile(path) as z:
            keys = [k for k in z.namelist() if k.endswith('.csv') and k[-14:-4]>=START]
            for i in range(0,len(keys),170):
                raw = b'\n'.join(z.read(k).partition(b'\n')[2] for k in keys[i:i+170])
                x = pd.read_csv(BytesIO(raw),header=None,usecols=[0,3,4,5,6],names=['t','hi','lo','c','v'])
                x = x[x.v.gt(0)&x.c.between(x.lo,x.hi)]
                dt = pd.DatetimeIndex(pd.to_datetime(x.t,unit='ms'))
                for start,end,tz in GOLD_CLOCK:
                    ok = (dt>=start)&(dt<end)
                    if not ok.any():
                        continue
                    ts = ny(dt[ok].tz_localize(tz,ambiguous='NaT',nonexistent='NaT'))+pd.Timedelta(minutes=1)
                    s = pd.Series(x.c.values[ok],index=ts)
                    pieces.extend([s.between_time('08:30','09:30'),s.between_time('13:30','13:30')])
    s = pd.concat(pieces).sort_index()
    s = s[~s.index.duplicated(keep=False)]
    q = extract(s,1).join(at(s,'13:30').rename('c'),how='outer')
    # Clock diagnosis is particularly ambiguous in the 2012-13 files. Use daily there.
    return q[~q.index.year.isin([2012,2013])]


def derivative(asset):
    ticker=SYMBOLS[asset]
    clock=TIMES[ticker]
    s = yahoo(ticker,'5m')
    daily = yahoo(ticker,'1d')
    patch = at(s,clock)
    # Ignore live evening marks from the following session.
    daily = daily.combine_first(patch)
    feed = metal() if asset=='Gold' else notes(asset)
    h = extract(s,5).join(patch.rename('c'),how='outer')
    if asset=='Gold':
        # Use GC as daily proxy for the spot pre-state, without splicing levels in a return.
        name = 'CMEGlobex_PreciousMetals'
        tag = 'XAU'
    else:
        name = 'CME_Bond'
        tag = asset
    sched = mc.get_calendar(name).schedule(START,END)
    cal = sched.index.union(daily.dropna().index).sort_values()
    cal = cal[cal.weekday<5]
    x = feed.reindex(cal)
    x['mark'] = tag
    x['tape'] = tag
    late = x.index>feed.index.max()
    x.loc[late,['p','h','nquotes','whole','c']] = h.reindex(cal[late])
    x.loc[late,['mark','tape']] = 'Yahoo M5'
    x['clock']=clock
    if asset!='Gold':
        x.loc[~late,'clock']=x.loc[~late,'end']
        hourly=at(yahoo(ticker,'1h'),clock).reindex(cal)
        repair=late & x.c.isna() & hourly.notna()
        x.loc[repair,'c']=hourly[repair]
        x.loc[repair,'mark']='Yahoo H1'
    absent = x.c.isna()
    x.loc[absent,'c'] = daily.reindex(cal[absent])
    x.loc[absent,'mark'] = 'Yahoo D'
    x.loc[absent,'clock'] = 'daily'
    x['state_c'] = daily.reindex(cal)
    x['yahoo'] = daily.reindex(cal)
    return x


def build():
    e=events()
    for a in SYMBOLS:
        x = fx(a) if len(a)==6 else derivative(a)
        assert x.index.is_unique and x.index.is_monotonic_increasing
        x.index.name='date'
        keep=x.index.intersection(e.index)
        print(a,'dates',len(keep),'last',x.c.last_valid_index(),'H1',x.loc[keep,'whole'].eq(True).sum(),
              'events with no c',x.loc[keep,'c'].isna().sum(),'state gaps',x.state_c.isna().sum(),flush=True)
        print(x.tail(5).to_string(),flush=True)
        print('missing releases',e.index.difference(keep).strftime('%F').tolist(),flush=True)
        x.to_csv(WORK/f'{a}_panel.csv')
if __name__=='__main__':
    build()
