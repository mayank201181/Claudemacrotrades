"""Freeze month and Labour Day anchors, NFP publication dates and supply labels."""
from hashlib import sha256
from io import BytesIO
import pandas as pd
import numpy as np
from common import blob,INPUTS
from t07_market import I,ALL,CACHE_FILE,OUT,ROOT,END

CAL=OUT/'t07_calendar.csv'
PRESS=OUT/'t07_press.csv'


def jobs():
    dated=pd.read_csv(ROOT/'nfp_first-print.csv',parse_dates=['date','published'])
    first=dated.loc[dated.published.between('1998',END),'published']
    recent=pd.read_csv(OUT/'t04_roster.csv',parse_dates=['date']).date
    # A combined payroll release can appear once per reference month in ALFRED.
    assert set(first[first>='2007'])==set(recent[recent<'2026-12'])
    old=first[first<'2007'].drop_duplicates()
    assert len(old)==108
    history=pd.concat([old,recent]).sort_values().reset_index(drop=True)
    assert history.is_unique and history.dt.to_period('M').is_unique and len(history)==347
    calendar=pd.read_csv(BytesIO(blob(INPUTS,'us_surveys/us_calendar_tradingview_20261226.csv')))
    scheduled=calendar.loc[calendar.title.eq('Non Farm Payrolls')&calendar.date.str.startswith('2027-01'),'date']
    assert '2027-01-08T13:30:00.000Z' in set(scheduled)
    history.loc[len(history)]=pd.Timestamp('2027-01-08')
    series=pd.Series(history.values,index=history.dt.to_period('M'))
    absent=pd.period_range('1998-01','2027-01',freq='M').difference(series.index)
    assert list(map(str,absent))==['2025-10']
    return series


def record_review():
    h=pd.read_csv(ROOT/'wirehits.csv')
    out=[]
    def event(prefix,what,why):
        v=h[h.article_id.str.startswith(prefix)].iloc[0]
        out.append((v.publication_day,v.provider,v.article_id,what,why))
    event('e3b5b0c','US high grade opened with third-largest week to date','weekly outcome')
    event('3071163','US corporate supply slowest start since 2015','outcome')
    event('4b67978','Over USD 45bn US corporate issuance in the new year','realised, broader universe')
    old=pd.read_csv(ROOT/'old_hits.csv')
    assert ((old.date==20090106)&(old.row==18662)).any()
    out.append(('2009-01-06','Reuters','20090106.txt line index 18662','Strong opening for US corporate bond sales','realised, broader universe'))
    news=pd.read_csv(ROOT/'cnhits.csv')
    assert news[(news.source=='CLS')&(news.date=='2026-01-08')].text.str.contains('880亿美元').any()
    out.append(('2026-01-08','CLS','20260108.csv entry 402, 04:10 Beijing','USD 88bn US IG in week so far, highest since 2020','realised partial week'))
    event('00f4a2b','US high grade cleared USD 200bn, record opening pace','realised year to date')
    for id_,name in [('0644f63d42a096eaad04','Sina'),('ad8768187e2f7772ce1a','Jin10')]:
        assert news[news.id==id_].text.str.contains('4500亿美元').any()
        out.append(('2026-12-21','Perps / '+name,id_,'JPMorgan USD 450bn AI-related IG in 2027 vs near USD 300bn in 2026','annual sector forecast, UTC date'))
    f=pd.DataFrame(out,columns=['date','source','item','reported','excluded_because'])
    f.sort_values('date').to_csv(PRESS,index=False)
    print('No eligible, dated pre-January US IG forecasts were identified. Unknown throughout.')
    return {}


def build():
    dates=jobs()
    vintage=record_review()
    market=pd.read_pickle(CACHE_FILE)
    y10=market.Y10
    d50=100*(y10-y10.rolling(50).mean())
    rows=[]
    for m in pd.period_range('1998-01','2027-01',freq='M'):
        month=ALL[ALL.to_period('M')==m]
        assert len(month)>=15
        first=m.start_time
        monday=first+pd.Timedelta(days=(-first.weekday())%7)
        nfp=dates.get(m,pd.NaT)
        for event in ['month','labor'] if m.month==9 else ['month']:
            left=first if event=='month' else monday+pd.Timedelta(days=1)
            j=ALL.searchsorted(left)
            start=ALL[j-1]
            close1,close5,close10=ALL[j],ALL[j+4],ALL[j+9]
            assert close10.to_period('M')==m
            week=monday
            while week<close1 or not pd.bdate_range(week,periods=5).isin(ALL).all():
                week+=pd.Timedelta(days=7)
            assert week.month==m.month
            q={'event':event,'month':str(m),'start':start,'S1':close1,'S5':close5,'S10':close10,
               'week_mon':week,'week_fri':week+pd.Timedelta(days=4),'jobs_date':nfp,
               'jobs_5':start<nfp<=close5,'jobs_10':start<nfp<=close10,
               'jobs_week':week<=nfp<=week+pd.Timedelta(days=4),'distance_10y_MA50_bp':d50.get(start),
               'forecast_record':vintage.get(m.year,'unknown') if m.month==1 else 'n/a',
               'status':'pending' if close10>END else 'complete'}
            rows.append(q)
    r=pd.DataFrame(rows)
    jan=r[r.month.str.endswith('-01')]
    assert len(jan)==30 and len(r)==378 and (r.status=='pending').sum()==1
    assert jan.iloc[-1].S5==pd.Timestamp('2027-01-08') and jan.iloc[-1].S10==pd.Timestamp('2027-01-15')
    assert r.loc[r.status.eq('complete'),'distance_10y_MA50_bp'].notna().all()
    r.to_csv(CAL,index=False,float_format='%.5f')
    print('Starts',len(r),'monthly',sum(r.event=='month'),'Jan',len(jan))
    print('Payroll dates in first five and first full week',jan.jobs_5.sum(),jan.jobs_week.sum())
    print(jan[['month','start','S5','S10','jobs_date','jobs_5','jobs_week']].to_string(index=False))
    digest=sha256(CAL.read_bytes()+PRESS.read_bytes()).hexdigest()
    print('Calendar + press',digest)


if __name__=='__main__':
    build()
