"""Freeze the D15 jobs roster and simultaneous prints before loading any prices."""
from io import StringIO

import holidays
import numpy as np
import pandas as pd

from t01_inputs import C33, D, TV, WORK, readgit

C12 = 'ba4d863e9534369c48c5da76053eee7df9c95d18'
NY = 'America/New_York'
NFP = 'Non-Farm Employment Change'
TITLES = {'jobs': NFP, 'jobless': 'Unemployment Rate', 'pay': 'Average Hourly Earnings m/m'}


def events():
    ff = pd.read_csv(WORK/'ff.csv', header=None,
                     names=['timestamp','ccy','impact','title','actual','survey','previous'])
    ff = ff.loc[ff.ccy.eq('USD') & ff.title.isin(TITLES.values())].copy()
    ff['ts'] = pd.to_datetime(ff.timestamp, utc=True)
    ff = ff[ff.ts.between('2007-01-01','2026-12-29')]
    assert ff.ts.dt.tz_convert(NY).dt.strftime('%H:%M').eq('08:30').all()
    assert not ff.duplicated(['ts','title']).any()
    vintage = pd.read_csv(WORK/'jobs_vintage.csv').dropna(subset=['time_utc'])
    vintage.index = pd.to_datetime(vintage.time_utc, utc=True)
    e = pd.DataFrame(index=ff[ff.title.eq(NFP)].ts.sort_values())
    assert e.index.equals(vintage.index) and len(e)==239
    months = e.index.tz_localize(None).to_period('M')
    missing = pd.period_range('2007-01','2026-12',freq='M').difference(months)
    assert not months.has_duplicates and list(map(str,missing))==['2025-10']
    assert e.index.to_series().diff().dt.days.gt(38).loc[lambda x:x].index.strftime('%F').tolist()==[
        '2013-10-22','2025-11-20']
    for k,title in TITLES.items():
        r = ff[ff.title.eq(title)].set_index('ts').sort_index()
        assert e.index.equals(r.index)
        for f in ('actual','survey'):
            e[k+'_'+f] = r[f].str.rstrip('%K').astype(float)
        if k=='jobs':
            e['ff_actual_k'] = e.jobs_actual
            bad = e.index[e.jobs_actual.ne(vintage.alfred_first)]
            assert list(bad.strftime('%F'))==['2020-05-08']
            e['jobs_actual'] = vintage.alfred_first
        gap = (e[k+'_actual']-e[k+'_survey']).round(4)
        e[k] = gap
        # Zero surprise remains zero. No current observation in the denominator.
        e[k+'_z'] = gap/gap.shift().expanding(12).std(ddof=1).replace(0,np.nan)
    assert e.jobs_actual.eq(vintage.alfred_first).all()
    assert e.jobs_survey.eq(vintage.consensus).all()
    assert e.jobs_actual[vintage.philly_first.notna()].eq(vintage.philly_first.dropna()).sum()==237
    e['period'] = vintage.period
    e['release_utc'] = e.index.strftime('%FT%H:%MZ')
    e.index = e.index.tz_localize(None).normalize()
    e.index.name='date'
    e['group'] = np.select([e.jobs.le(-50),e.jobs.ge(50)],['miss','beat'],'ordinary')
    c = pd.read_csv(StringIO(readgit(C33+':research/c33/events.csv')),usecols=['date','kind'])
    assert set(e.index[e.group.eq('miss')].strftime('%F'))==set(c[c.kind.eq(4)].date)
    assert e.group.value_counts().to_dict()=={'miss':56,'beat':69,'ordinary':114}
    c12 = pd.read_csv(StringIO(readgit(C12+':research/c12/events.csv')),usecols=['date','event','action'])
    actions = c12[c12.event.eq('US_FED')].set_index('date').action
    actions.index=pd.to_datetime(actions.index)
    e['fed'] = actions.reindex(e.index-pd.Timedelta(days=1),method='ffill').values
    assert e.fed.isin(['hike','hold','cut']).all()
    e['weekday'] = np.where(e.index.weekday==4,'Fri','other')
    jp = holidays.JP(years=range(2006,2028))
    dates = pd.bdate_range('2006-12-01','2027-01-31')
    closed = pd.Series([d.date() in jp or d.strftime('%m%d') in {'1231','0102','0103'}
                        for d in dates],index=dates)
    near = closed.rolling(7,center=True).max().eq(1)
    e['jp'] = np.where(near.loc[e.index],'near','away')
    for name,direction in [('jobless',-1),('pay',1)]:
        relation = e[name]*direction*e.jobs
        e[name+'_sign'] = np.select([relation.gt(0),relation.lt(0)],['same','opposite'],'tie')
    e['bundle'] = np.select([e.jobless_sign.eq(a)&e.pay_sign.eq(a) for a in ('same','opposite')],
                            ['both same','both opposite'],'mixed or tie')
    tv = pd.read_csv(StringIO(readgit(TV+':us_surveys/us_calendar_tradingview_20261226.csv')))
    next_stamp = tv.loc[(tv.title=='Non Farm Payrolls') & tv.date.str.startswith('2027-01-08'),'date']
    assert next_stamp.tolist()==['2027-01-08T13:30:00.000Z']
    # This vintage contains 2026 revisions. No TradingView history used as first releases.
    tv = tv[(tv.title=='Non Farm Payrolls') & (tv.date<'2026-12-29')].copy()
    tv.index=pd.to_datetime(tv.date,utc=True).dt.tz_localize(None).dt.normalize()
    e['tv_first_difference_k'] = (tv.actual-e.jobs_actual).reindex(e.index)
    e['tv_survey_difference_k'] = (tv.forecast-e.jobs_survey).reindex(e.index)
    e.to_csv(D/'t01_events.csv',float_format='%.6f')
    return e

if __name__=='__main__':
    sample=events()
    print(sample.groupby(['group','weekday']).size())
    print(sample[['jobs','tv_first_difference_k','tv_survey_difference_k']].tail(7))
