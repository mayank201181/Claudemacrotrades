"""Freeze the monthly release roster before scoring. See t01_inputs.py."""
from io import StringIO
import json
import re

import exchange_calendars as xc
import numpy as np
import pandas as pd

from t01_inputs import CACHE, OUT, c45

MONTHS = pd.period_range("2010-01", "2026-11", freq="M").astype(str)
HKT = 'Asia/Shanghai'


def components(df):
    # Accept C45 table 1 only on the rows that passed its source audit.
    old = pd.read_csv(StringIO(c45('tables/asia_orders.csv')))
    old = old[old.excluded.isna()].set_index('period')
    assert old.index.is_unique
    news = pd.read_csv(StringIO(c45('inputs/asia_cn_news.csv'))).set_index('period')
    assert news.index.is_unique
    df['new_orders'] = news.orders.combine_first(old.orders)
    df['new_file'] = news.file.combine_first(old.file)
    df['issue_day_orders'] = news.orders
    # Leave questionable workbook Januarys blank. No revised survey field
    # for either subcomponent, so split on the published level around 50.
    wb = pd.read_excel(CACHE/'china.xlsx', index_col=0)
    wb.index = wb.index.strftime('%Y-%m')
    wb = wb.reindex(old[old.file=='china.xlsx'].index)
    assert np.allclose(wb['PMI:新订单'], old.loc[wb.index, 'orders'])
    assert np.allclose(wb.PMI, old.loc[wb.index, 'calendar_headline'])
    exp = {k:(v,'china.xlsx') for k,v in wb['PMI:新出口订单'].items()}
    for file in ['nbs3_78','nbs1_5','nbs3_76','nbs3_77','nbs1_8','nbs1_3','nbs_table_cn']:
        s = (CACHE/(file+'.txt')).read_text()
        section = re.split(r'新出口(?:<br>)?\s*订单', s, maxsplit=1)[1]
        matches = re.findall(r'(20\d\d)年(\d+)月[\s|]*(\d\d\.\d)',section)[:13]
        assert len(matches)==13, file
        for year,month,level in matches:
            k=f'{year}-{int(month):02d}'
            if k in exp:
                assert exp[k][0] == float(level), (k,file)
            else:
                exp[k]=(float(level),file+'.txt')
    df[['export_orders','export_file']] = pd.DataFrame.from_dict(exp, orient='index').reindex(df.index)


def roster():
    raw=pd.read_csv(CACHE/'ff.csv', header=None, low_memory=False,
                    names='clock currency impact name actual forecast previous'.split())
    panels=[]
    for role, label in [('official','Manufacturing PMI'),('private','RatingDog Manufacturing PMI')]:
        q = raw.loc[(raw.currency=='CNY') & raw.name.eq(label)].copy()
        q['utc'] = pd.to_datetime(q.clock,utc=True)
        dt = q.utc.dt.tz_convert(HKT).dt.tz_localize(None)
        month = (dt.dt.to_period('M') - dt.dt.day.lt(17).astype(int)).astype(str)
        q.index = month
        # Calendar audit precedes construction of every outcome.
        assert q.index.is_unique and q.index.is_monotonic_increasing
        assert not len(MONTHS.difference(q.index))
        assert q.loc[MONTHS,'actual'].notna().all()
        missing = list(q.loc[MONTHS].query('forecast.isna()').index)
        assert missing == ([] if role=='official' else list(MONTHS[:33]))
        panels.append(q[['utc','actual','forecast']].add_prefix(role+'_'))
    data=pd.concat(panels,axis=1).sort_index()
    # Frozen same-month and edition check against C45. Exclude flash editions.
    old=pd.read_csv(StringIO(c45('tables/pmi_pairs.csv')))
    old=old[old.edition=='monthly'].set_index('period').loc[MONTHS]
    for role, prefix in [('official','nbs_'),('private','')]:
        for target,field in [('actual','actual'),('forecast','consensus')]:
            assert np.allclose(data.loc[MONTHS,role+'_'+target].astype(float),
                               old[prefix+field],equal_nan=True)
        assert (data.loc[MONTHS,role+'_utc']==pd.to_datetime(old[prefix+'time_utc'],utc=True)).all()
    for role in ('official','private'):
        cols=[role+'_actual',role+'_forecast']
        data[cols]=data[cols].astype(float)
        surprise = (data[cols[0]]-data[cols[1]]).round(3)
        sd = surprise.shift().rolling(36,min_periods=12).std()
        data[role+'_surprise'] = surprise
        data[role+'_past_sd'] = sd
        data[role+'_sigma'] = surprise / sd
    df=data.loc[MONTHS].copy()
    df.index.name='period'
    df['lead_min'] = ((df.private_utc-df.official_utc)/pd.Timedelta(minutes=1)).astype(int)
    df['era'] = np.select([df.index<='2015-09',df.index<'2025-08'],
                          ['through flash','post flash'],default='RatingDog')
    # Next weekday rather than Monday counts for a Friday on a holiday weekend.
    sh = xc.get_calendar('XSHG', start='2010-01-01', end='2026-12-31').sessions
    dt=df.official_utc.dt.tz_convert(HKT).dt.tz_localize(None).dt.normalize()
    df['calendar']=np.select([dt.dt.dayofweek.ge(5),~dt.isin(sh),~(dt+pd.offsets.BDay(1)).isin(sh)],
                             ['weekend','on holiday','pre-holiday'],default='ordinary')
    components(df)
    df['eligibility']=np.select([df.private_forecast.isna(),df.lead_min.le(0),
                                 df.official_surprise.eq(0),df.private_surprise.eq(0)],
                                ['no private poll','private first','official flat','private flat'],default='pair')
    audit=df.assign(month=df.index,year=df.index.str[:4]).groupby('year').agg(
        official=('official_utc','count'), private=('private_utc','count'),
        official_poll=('official_forecast','count'), private_poll=('private_forecast','count'),
        official_first=('lead_min',lambda s:(s>0).sum()),new=('new_orders','count'),
        export=('export_orders','count'))
    audit.to_csv(OUT/'t01_coverage.csv')
    df.to_csv(OUT/'t01_events.csv',float_format='%.8f')
    print(audit)
    print(df.eligibility.value_counts())
    for col in ('new_orders','export_orders'):
        print(col,df[df[col].isna()].index.to_list())
    return df


def future():
    rows=[]
    for key,stamp in [('tv','2026-12-29T18:00:19Z'),('fxs','2026-12-29T14:36:23Z'),
                      ('fflive','2026-12-28T01:53:50Z'),('mfb','2026-12-28T01:54:18Z')]:
        d=json.loads((CACHE/(key+'.json')).read_text())
        for row in d if isinstance(d,list) else d['events']:
            title=row.get('title',row.get('name',''))
            date=row.get('date_utc',row.get('datetime',row.get('date')))
            if row.get('country') in ('CN','CNY') and 'Manufacturing PMI' in title and 'Non' not in title and date>='2026-12-30':
                rows.append([key,stamp,title,date,row.get('forecast',row.get('consensus')),row.get('previous')])
    table=pd.DataFrame(rows,columns=['receipt','snapshot_utc','title','release_utc','calendar_forecast','prior'])
    table.to_csv(OUT/'t01_future.csv',index=False)
    assert set(table[table.receipt=='tv'].calendar_forecast.astype(float))=={49.5,51.1}


if __name__=='__main__':
    roster()
    future()
