"""Freeze growth releases and the meeting calendar before joining any reactions."""
from io import BytesIO
import json
import numpy as np
import pandas as pd

from common import C12, INPUTS, blob, NY, END
from t03_sources import grid
from t04_inputs import W,D

# A single headline per report. Avoid multiple votes from the same release.
GROWTH={
'Unemployment Claims':'claims','Non-Farm Employment Change':'payrolls',
'ADP Non-Farm Employment Change':'ADP','ISM Manufacturing PMI':'ISM-M','ISM Services PMI':'ISM-S',
'Retail Sales m/m':'retail','Durable Goods Orders m/m':'durables','Factory Orders m/m':'factory',
'Industrial Production m/m':'production','Housing Starts':'starts','Existing Home Sales':'existing',
'New Home Sales':'new','Pending Home Sales m/m':'pending','NAHB Housing Market Index':'NAHB',
'CB Consumer Confidence':'confidence','Prelim UoM Consumer Sentiment':'Michigan',
'Personal Spending m/m':'spending','Construction Spending m/m':'construction',
'Philly Fed Manufacturing Index':'Philly','Empire State Manufacturing Index':'Empire',
'Richmond Manufacturing Index':'Richmond','Advance GDP q/q':'GDP','Goods Trade Balance':'goods',
'Prelim Wholesale Inventories m/m':'wholesale','Business Inventories m/m':'business',
}
SERIES={**GROWTH,'CPI m/m':'CPI','Core CPI m/m':'core CPI'}
TVMAP={
'Initial Jobless Claims':'claims','Existing Home Sales':'existing','NY Empire State Manufacturing Index':'Empire',
'Retail Sales MoM':'retail','Industrial Production MoM':'production','Business Inventories MoM':'business',
'NAHB Housing Market Index':'NAHB','Housing Starts':'starts','Philadelphia Fed Manufacturing Index':'Philly',
'Pending Home Sales MoM':'pending','CB Consumer Confidence':'confidence','Personal Spending MoM':'spending',
'Durable Goods Orders MoM':'durables','New Home Sales':'new','Goods Trade Balance Adv':'goods',
'Wholesale Inventories MoM Adv':'wholesale','Richmond Fed Composite Index':'Richmond',
'Inflation Rate MoM':'CPI','Core Inflation Rate MoM':'core CPI','Dallas Fed Manufacturing Index':'Dallas',
'Retail Inventories Ex Autos MoM Adv':'retail stocks'}
DAY=pd.Timedelta(days=1)
TRADE=grid('XNYS')
TRADE=TRADE[(TRADE>='2003-01-01')&(TRADE<=END)]


def schedule():
    m=pd.read_csv(BytesIO(blob(C12,'research/c12/events.csv')),usecols=['date','event','delivered_bp'],
                  parse_dates=['date'])
    m=m[m.event.eq('US_FED') & m.date.ge('2004-01-01')].set_index('date').delivered_bp
    assert m.index.is_unique and m.index.is_monotonic_increasing
    counts=m.groupby(m.index.year).size()
    assert set(counts.index)==set(range(2004,2027))
    assert all(n==8 or (y==2020 and n==7) for y,n in counts.items()),counts
    assert 'January' in (W/'schedule.html').read_text()
    m.loc[pd.Timestamp('2027-01-27')]=np.nan
    resets=pd.read_csv(BytesIO(blob(C12,'research/c12/code/west_exclusions.csv')),parse_dates=['date'])
    resets=resets[resets.bank.eq('Fed')].date.sort_values()
    return m,pd.DatetimeIndex(resets)


def latest():
    both=[]
    for filename in ['pre','trade']:
        v=pd.DataFrame(json.loads((W/(filename+'.json')).read_text())['events'])
        v=v[v.country.eq('US')&v.title.isin(TVMAP)&v.date.between('2026-12-05','2026-12-29')].copy()
        v=v[['date','id','title','actual','forecast']].set_index('id')
        both.append(v)
    x=both[1].join(both[0][['actual','forecast']].add_prefix('before_'))
    pin=pd.read_csv(BytesIO(blob(INPUTS,'us_surveys/us_calendar_tradingview_20261226.csv')),dtype={'id':str})
    pin=pin.set_index('id')
    x['v26']=x.index.map(pin.forecast)
    x['name']=x.title.map(TVMAP)
    x.index.name='TV_id'
    x.to_csv(D/'t04_december.csv')
    dec28=x[x.date.str.startswith('2026-12-28')].set_index('name')
    assert len(dec28)==4 and dec28.before_actual.isna().all()
    assert dec28.loc['goods','before_forecast']==-148 and dec28.loc['goods','actual']==-162.7
    assert dec28.before_forecast.count()==1
    x.loc[x.date.str.startswith('2026-12-28'),'forecast']=x.before_forecast
    x['source']='TV'
    return x[['name','date','actual','forecast','source']]


def release_roster():
    base=pd.read_csv(D/'.cache/t01/ff.csv',header=None,
                     names=['date','ccy','importance','title','actual','forecast','prev'])
    data=base[base.ccy.eq('USD')&base.title.isin(SERIES)].copy()
    data['name']=data.title.map(SERIES)
    data['source']='FF'
    for f in ('actual','forecast'):
        data[f]=pd.to_numeric(data[f].str.rstrip('KMB%').str.replace(',',''))
    data=data[['name','date','actual','forecast','source']]
    assert data.date.max().startswith('2026-12-04')
    data=pd.concat([data,latest()],ignore_index=True)
    data['timestamp']=pd.to_datetime(data.date,utc=True,format='mixed').dt.tz_convert(NY)
    data['date']=data.timestamp.dt.tz_localize(None).dt.normalize()
    data=data.sort_values(['timestamp','name']).drop_duplicates(subset=['name','timestamp'],keep='first')
    # Reuse the verified payroll first prints, including the 8 May 2020 vintage correction.
    jobs=pd.read_csv(D/'t01_events.csv',index_col='date',parse_dates=True).jobs_actual
    ind=data.name.eq('payrolls')
    data.loc[ind,'actual']=data.loc[ind,'date'].map(jobs)
    assert not data.loc[ind,'actual'].isna().any()
    data['gap']=(data.actual-data.forecast).round(6)
    data['z']=data.groupby('name').gap.transform(lambda s:s/s.shift().expanding(12).std().replace(0,np.nan))
    data['eligible']=data.gap.notna() & data.date.isin(TRADE)
    data['activity']=data.name.isin(GROWTH.values())
    data['miss']=(data.gap*np.where(data.name.eq('claims'),-1,1)).lt(0).where(data.gap.notna())
    checks=[]
    for k,g in data.groupby('name'):
        q=g[g.eligible]
        gap=13 if k=='claims' else 110 if k=='GDP' else 42
        series=q.date.sort_values().reset_index(drop=True)
        spans=series.diff().dt.days
        long=' | '.join(f'{series.iloc[i-1]:%F} to {series.iloc[i]:%F}' for i in spans.index[spans.gt(gap)])
        checks.append(dict(series=k,first=g.date.min(),last=g.date.max(),rows=len(g),n=len(q),
                           missing_actual=g.actual.isna().sum(),missing_forecast=g.forecast.isna().sum(),
                           closed_dates=(~g.date.isin(TRADE)).sum(),gap_limit_days=gap,
                           max_gap_days=spans.max(),gaps=long))
    pd.DataFrame(checks).to_csv(D/'t04_release_audit.csv',index=False)
    data.to_csv(D/'t04_releases.csv',index=False,float_format='%.6f')
    return data


def freeze():
    data=release_roster()
    meetings,resets=schedule()
    activity=data[data.eligible & data.activity]
    assert not activity.duplicated(['name','timestamp']).any()
    bydate={k:g for k,g in activity.groupby('date')}
    out=[]
    prior=-10
    for j,d in enumerate(TRADE):
        if d not in bydate or d.year<2007 or d in meetings.index or d in resets:
            continue
        mi=meetings.index.searchsorted(d,side='right')
        meeting=meetings.index[mi]
        if meeting>d+42*DAY:continue
        last=max(meetings.index[mi-1],resets[resets<d].max())
        records=[bydate[t] for t in TRADE[j-4:j+1] if t>last and t in bydate]
        if not records:continue
        sub=pd.concat(records)
        # Freeze the last eligible activity release on that US session.
        misses=sub.miss.eq(True)
        qualified=len(sub)>=4 and misses.sum()>=3
        if not qualified:continue
        episode=(j-prior)>=5
        if episode:prior=j
        out.append(dict(date=d,start=TRADE[j-4],first=sub.date.min(),pre=TRADE[j-1],
                        next=TRADE[j+1] if j+1<len(TRADE) else pd.NaT,
                        release=sub.timestamp.max().strftime('%H:%M'),release_count=len(sub),
                        time_count=sub.timestamp.nunique(),miss_count=int(misses.sum()),
                        names='|'.join(sub.name),misses='|'.join(sub.loc[misses,'name']),
                        last_release='|'.join(sub.loc[sub.timestamp.eq(sub.timestamp.max()),'name']),
                        meeting=meeting,days_to_meeting=(meeting-d).days,episode=episode))
    flags=pd.DataFrame(out)
    flags.to_csv(D/'t04_clusters.csv',index=False)
    return flags,data

if __name__=='__main__':
    flags,data=freeze()
    print(flags.groupby(flags.date.dt.year).episode.agg(['size','sum']))
    print(flags.tail(6).to_string(index=False))
    print(pd.read_csv(D/'t04_release_audit.csv').drop(columns='gaps').to_string(index=False))
