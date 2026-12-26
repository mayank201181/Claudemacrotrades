"""Out-of-country checks with a same-clock test and a distinct ECB fallback.

Korean preliminary balances take priority. YoY export surprises are an alternative
when strict deficit comparisons are absent. Indonesian balances must be negative.
No supplementary ECB result is used in grading.
"""
import csv
from functools import lru_cache
import json

import numpy as np
import pandas as pd

from i3 import (MIN, CUTOFF, at17, compare, group, pct, save, surprises, yahoo)
from i3_sources import LOCAL

SERIES=['KR balance','KR exports','ID balance']


def calendar():
    rows=[]
    for f in sorted(LOCAL.glob('t3_xau*.csv')):
        with f.open(encoding='utf-8-sig') as stream:
            for r in csv.DictReader(stream):
                cur=r['Cur.']
                if cur not in ('KRW','IDR') or not r['Forecast'] or not r['Actual']:
                    continue
                if r['Event'].startswith('Trade Balance'):
                    measure='balance'
                    suffix='B'
                elif cur=='KRW' and r['Event'].startswith('Exports (YoY)'):
                    measure='exports'
                    suffix='%'
                else:
                    continue
                t=pd.Timestamp(r['Date']+' '+r['Time'],tz='Asia/Singapore').tz_convert('UTC')
                if cur=='KRW' and pd.Timestamp(r['Date']).day>5:
                    # Middle-of-month Korean confirmations often use the earlier
                    # preliminary release itself as forecast. Never use these.
                    continue
                if r['Time']=='17:00' and r['Date'].endswith('-01'):
                    continue   # possible synthetic backfill
                assert r['Actual'].endswith(suffix) and r['Forecast'].endswith(suffix)
                rows.append(dict(report=cur[:2]+' '+measure,cur=cur,release_utc=t,
                                 actual=float(r['Actual'][:-1]),consensus=float(r['Forecast'][:-1]),
                                 unit='USD bn' if suffix=='B' else '% YoY',
                                 file=f.name,locator=r['Date']+' '+r['Event']))
    # Only supplement the end of Investing's dated KR preliminary history.
    tv=json.loads((LOCAL/'tv_current.json').read_text())['events']
    for x in tv:
        if x['country']!='KR' or x['indicator'] not in ['Export Growth Prelim','Trade Balance Prelim*']:
            continue
        t=pd.Timestamp(x['date'])
        if not (pd.Timestamp('2026-07-01',tz='UTC')<=t<CUTOFF):
            continue
        if x['actual'] is None or x['forecast'] is None:
            continue
        balance=x['indicator']=='Trade Balance Prelim*'
        if balance:
            assert x['scale']=='B'
        rows.append(dict(report='KR balance' if balance else 'KR exports',cur='KRW',release_utc=t,
                         actual=x['actual'],consensus=x['forecast'],unit='USD bn' if balance else '% YoY',
                         file='tv_current.json',locator=x['id']))
    events=pd.DataFrame(rows).sort_values(['report','release_utc']).reset_index(drop=True)
    panels=[]
    for report in SERIES:
        p=events[events.report==report].copy()
        assert p.release_utc.is_unique
        if report.startswith('KR'):
            assert p.release_utc.dt.strftime('%Y-%m').is_unique
        p['day']=p.release_utc.dt.tz_localize(None).dt.normalize()
        p['prior_n']=np.arange(len(p))
        p['error'],p['prior_sd'],p['z']=surprises(p.actual,p.consensus)
        p['classification']=[group(z,a,report.endswith('balance')) for z,a in zip(p.z,p.actual)]
        panels.append(p)
    return pd.concat(panels,ignore_index=True)


@lru_cache(None)
def marks(cur):
    h=yahoo(cur+'_1h.json',60).close
    m=yahoo(cur+'_5m.json',5).close
    if cur=='IDR':
        extra=pd.read_csv(LOCAL/'older_idr.csv')
        extra.index=pd.to_datetime(extra.Datetime,utc=True)+60*MIN
        assert extra.index.is_unique
        # Same Yahoo symbol family. Do not supplement gaps on overlapping dates.
        h=pd.concat([extra.Close[extra.index<pd.Timestamp('2025-01-01',tz='UTC')],h])
    return m.combine_first(h).sort_index()


def fxdate(date):
    return date.weekday()<5 and date.strftime('%m-%d') not in ('12-25','01-01')


def take(r,ecb):
    day=r.day
    if not fxdate(day):
        return dict(exclusion='weekend or FX holiday',ecb_exclusion='weekend or FX holiday')
    prev=day-pd.offsets.BDay(1)
    after=day+pd.offsets.BDay(1)
    while not fxdate(after):
        after+=pd.offsets.BDay(1)
    # Timed returns start on Asian release dates and cannot cross the year.
    assert after.year==day.year
    a,b=at17(day),at17(after)
    px=marks(r.cur)
    t=r.release_utc
    obs=px.loc[t-10*MIN:t]
    out=dict(after=after,close0_utc=a,close1_utc=b)
    if len(obs):
        out.update(start_utc=obs.index[-1],start=obs.iloc[-1])
    out['close0']=px.get(a,np.nan)
    out['close1']=px.get(b,np.nan)
    if t<px.index.min():
        out['exclusion']='before timed price history'
    elif obs.empty:
        out['exclusion']='no completed quote within 10m before release'
    elif not np.isfinite([out['close0'],out['close1']]).all():
        out['exclusion']='no exact 17 NY on '+', '.join(k for k in ['close0','close1'] if pd.isna(out[k]))
    elif any(px.loc[u-240*MIN:u].nunique()<2 for u in [obs.index[-1],a,b]):
        out['exclusion']='no observed change in trailing four hours at a required mark'
    else:
        out['timed_pct']=pct(out['start'],out['close1'])
    # Weaker, same two FX sessions, from prior ECB reference to following ECB reference.
    # Reject a missing fixing on ANY leg. Never substitute a third session.
    v=ecb[r.cur].reindex([prev,day,after])
    if prev.year!=day.year:
        out['ecb_exclusion']='no prior fixing within year'
    elif not v.notna().all():
        out['ecb_exclusion']='absent ECB fixing'
    elif t>=day.tz_localize('Europe/Brussels').replace(hour=14,minute=15).tz_convert('UTC'):
        out['ecb_exclusion']='release not prior to D0 reference'
    else:
        out.update(ecb_from=prev,ecb_start=v.iloc[0],ecb_day=v.iloc[1],
                   ecb_end=v.iloc[2],ecb_pct=pct(v.iloc[0],v.iloc[2]))
    return out


def build_events():
    p=calendar()
    ecb=pd.read_csv(LOCAL/'ecb.csv',usecols=['TIME_PERIOD','CURRENCY','OBS_VALUE'],parse_dates=['TIME_PERIOD'])
    fx=ecb.pivot(index='TIME_PERIOD',columns='CURRENCY',values='OBS_VALUE')
    cross=fx[['KRW','IDR']].div(fx.USD,axis=0)
    p=p.join(pd.DataFrame([take(r,cross) for r in p.itertuples()]))
    for k in ['timed_pct','ecb_pct']:
        if k not in p:
            p[k]=np.nan
    save(p,'transfer_events')
    return p


def transfers(saved=None):
    p=build_events() if saved is None else saved
    rows=[]
    for measure in ['timed_pct','ecb_pct']:
        for report in SERIES:
            x=p[p.report.eq(report)]
            done=x[x[measure].notna() & x.z.notna()]
            rows.append(dict(**compare(x,measure,report),first=done.day.min(),last=done.day.max(),
                             eligible=len(done),survey_n=len(x),survey_misses=x.classification.eq('miss').sum(),
                             survey_ordinary=x.classification.eq('ordinary').sum()))
    return rows
