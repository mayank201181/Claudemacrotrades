"""Same-contract Fed pricing at the prior and release closes, adapted from C12 rates.py."""
from functools import lru_cache
from io import BytesIO
from zipfile import ZipFile
import re
from bs4 import BeautifulSoup
import numpy as np
import pandas as pd

from t04_calendar import schedule, TRADE, DAY
from t04_inputs import W, D, json
from common import C12, END, NY, blob

JAN=pd.Timestamp('2027-01-27')
BINS=['mostly','none','partial','multi','unknown']


def classify(x):
    if pd.isna(x):return 'unknown'
    if x<=0:return 'none'
    if x<=15:return 'partial'
    if x<=25:return 'mostly'
    return 'multi'


def daily(symbol):
    v=json.loads((W/(symbol+'1d')).read_text())['chart']['result'][0]
    assert v['meta']['symbol']==symbol
    i=pd.to_datetime(v['timestamp'],unit='s',utc=True).tz_convert(NY).tz_localize(None)
    x=pd.Series(v['indicators']['quote'][0]['close'],index=i.normalize())
    assert x.index.is_unique
    return (100-x).round(4).loc[:END]


@lru_cache(None)
def inputs():
    body=ZipFile(W/'fed.zip').read('H15_data.xml')
    raw=body.split(b'SERIES_NAME="RIFSPFF_N.B"',1)[1].split(b'</kf:Series>',1)[0]
    pairs=re.findall(r'OBS_STATUS="A" OBS_VALUE="([-0-9.]+)" TIME_PERIOD="([0-9-]+)"',raw.decode())
    ff=pd.Series({pd.Timestamp(d):float(v) for v,d in pairs}).sort_index()
    target={}
    for table in BeautifulSoup((W/'op_current.html').read_text(),'html.parser').select('table'):
        y=int(table.find_previous(['h4','h3','h2','strong']).get_text(strip=True))
        if not 2003<=y<=2007:continue
        for tr in table.select('tr')[1:]:
            cells=[td.get_text(strip=True) for td in tr.select('th,td')]
            if cells:
                target[pd.Timestamp(cells[0]+', '+str(y))]=float(cells[-1])
    target=pd.Series(target).sort_index()
    assert len(target)>=20 and target.index[-1].year==2007
    return ff,target,daily('ZQ=F'),daily('ZQF27.CBT'),daily('ZQG27.CBT')


@lru_cache(None)
def step(d,m,stable=False):
    """Exact observation date only. Never infer the priced move from a delivered hike."""
    if pd.isna(d) or d>=m or d>END:return np.nan
    ff,target,zq,jan,feb=inputs()
    if m==JAN:
        # C12 calendar: a single scheduled FOMC in January and February, effective 28 Jan.
        return round(100*(feb.get(d,np.nan)-jan.get(d,np.nan))*31/27,7)
    rem=m.days_in_month-m.day
    if rem<4 or d.month!=m.month or d.year!=m.year or pd.isna(zq.get(d)):return np.nan
    known=ff.loc[:d-DAY]
    if known.empty or d-known.index[-1]>5*DAY:return np.nan
    base=target.asof(d) if d.year<2008 else known.iloc[-1]
    if stable and d.year>=2008 and known.index[-1].month!=m.month:
        # Sensitivity only. The previous-month fixing can be far off prevailing EFFR.
        base=known.tail(5).median()
    path=known.reindex(pd.date_range(m.replace(day=1),m),method='ffill')
    path.loc[path.index>=d]=base
    if path.isna().any():return np.nan
    return round(100*((zq[d]*m.days_in_month-path.sum())/rem-base),7)


def prices():
    meetings,resets=schedule()
    a=[]
    for j,t in enumerate(TRADE):
        if t.year<2004 or t in meetings.index or t in resets:continue
        m=meetings.index[meetings.index.searchsorted(t)]
        if (m-t).days>42:continue
        previous=TRADE[j-1]
        if (previous in meetings.index) or np.any((resets>=previous)&(resets<=t)):
            before=np.nan
        else:
            before=step(previous,m)
        v=step(t,m)
        following=TRADE[j+1] if j+1<len(TRADE) else pd.NaT
        one=step(following,m)
        interrupted=((resets>t)&(resets<=m)).any()
        if interrupted:
            one=np.nan
        last=TRADE[TRADE.searchsorted(m)-1] if m<=END else pd.NaT
        final=step(last,m) if not interrupted else np.nan
        alt=step(previous,m,True) if np.isfinite(before) else np.nan
        a.append(dict(stable_prior=alt,stable_close=step(t,m,True),stable_bin=classify(alt),
                      date=t,meeting=m,pre=previous,next=following,prior_bp=before,close_bp=v,next_bp=one,
                      d0_bp=v-before,d1_bp=one-v,through1_bp=one-before,final_date=last,final_bp=final,
                      to_meeting_bp=final-before,reset=interrupted,bin=classify(before),
                      delivered=meetings[m] if not interrupted else np.nan,
                      method='Jan-Feb' if m==JAN else 'ZQ same month'))
    p=pd.DataFrame(a).set_index('date')
    # Validate the strip implementation against archived C12 pre-decision quotes.
    ref=pd.read_csv(BytesIO(blob(C12,'research/c12/events.csv')),
                    usecols=['event','date','price_date','price_method','priced_bp'],
                    parse_dates=['date','price_date'])
    ref=ref[(ref.event=='US_FED')&(ref.price_method=='ZQ nearby strip')&(ref.date>='2004-01-01')].copy()
    ref['fresh']=ref.apply(lambda r:step(r.price_date,r.date),axis=1)
    ref['error_bp']=ref.fresh-ref.priced_bp
    ref.to_csv(D/'t04_strip_check.csv',index=False,float_format='%.6f')
    assert (ref.error_bp.abs()<.05).mean()>.98
    p.to_csv(D/'t04_pricing.csv',float_format='%.6f')
    return p

if __name__=='__main__':
    p=prices()
    print(p.groupby('bin').prior_bp.agg(['size','min','max']))
    q=pd.read_csv(D/'t04_clusters.csv',index_col='date',parse_dates=True)
    flags=q[q.episode].join(p.drop(columns=['pre','next','meeting']))
    print(flags.groupby('bin').delivered.agg(['size','mean']))
    print(flags[flags.bin.isin(['mostly','multi'])][['meeting','bin','miss_count','prior_bp','close_bp','next_bp','delivered']].to_string())
