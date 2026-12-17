"""Independent replication of preselected development cells. Price and release dates strictly before 2022."""
import bisect
import csv
import datetime
import math
import pathlib
from collections import defaultdict
from fractions import Fraction as F

from independent_test import reference_fit, reference_inference

BARRIER = datetime.datetime(2022, 1, 1, tzinfo=datetime.timezone.utc)
MIN_EVENT = datetime.datetime(2012, 1, 1, tzinfo=datetime.timezone.utc)
WEEK = datetime.timedelta(days=7)
PAIRS = {('US_CPI','US_2Y'),('US_CPI','DXY'),('US_CPI','VIX'),('US_NFP','JP_EQ'),
         ('US_FED','EA_2Y'),('GB_CPI','GB_FX'),('AU_EMP','AU_2Y'),('JP_CPI','JP_FX'),
         ('CN_PMI','CN_EQ')}


def load(path):
    with path.open(newline='', encoding='utf-8-sig') as f:
        yield from csv.DictReader(f)


def stamp(text):
    x = datetime.datetime.fromisoformat(text.replace('Z','+00:00'))
    if not x.tzinfo:
        raise ValueError('Missing timezone')
    return x.astimezone(datetime.timezone.utc)


def levels(prices, when):
    assert MIN_EVENT <= when < BARRIER
    clock, level = prices
    before = bisect.bisect_left(clock, when) - 1
    first = bisect.bisect_right(clock, when)
    if before < 0 or first >= len(clock):
        return {}
    result = {}
    for h in [0,1,5,20]:
        end=first+h
        if end >= len(clock):
            continue
        assert clock[before] < when < clock[first] <= clock[end] < BARRIER
        if any(clock[j+1]-clock[j] > WEEK for j in range(before,end)):
            continue
        result['D'+str(h)] = (level[before],level[end])
    if 'D5' in result:
        result['DRIFT_1_5']=(level[first],level[first+5])
    return result


def change(asset, pair):
    if not pair:
        return
    v0,v1 = pair
    if asset.endswith(('_2Y','_10Y')):
        return 100*(v1-v0)
    if asset=='VIX':
        return v1-v0
    return F(100*math.log(v1/v0))


def compare(row,field,value):
    expected=float(row[field]) if row[field] else None
    if expected is None and value is None:
        return
    if value is None or expected is None or not math.isclose(float(value), expected, rel_tol=2e-7, abs_tol=1e-8):
        raise AssertionError((row['event'],row['asset'],row['regime'],row['window'],field,value,expected))


def data(cache,inputs,requested):
    target_events={e for e,_ in requested}
    target_assets={a for _,a in requested}
    prices=defaultdict(list)
    for name in ['rates.csv','markets.csv']:
        for row in load(cache/name):
            if row['asset'] not in target_assets or row['obs_utc'][:10] >= '2022-01-01':
                continue
            t=stamp(row['obs_utc'])
            if t < BARRIER:
                prices[row['asset']].append((t,F(row['value'])))
    histories={}
    for asset in target_assets:
        marks=sorted(prices[asset])
        clocks=[t for t,_ in marks]
        assert all(x < y for x,y in zip(clocks,clocks[1:]))
        assert all(t < BARRIER for t in clocks)
        histories[asset]=(clocks,[v for _,v in marks])
    events=defaultdict(list)
    for row in load(inputs/'events.csv'):
        if row['event'] not in target_events or not '2012-01-01' <= row['release_utc'][:10] < '2022-01-01':
            continue
        t=stamp(row['release_utc'])
        if MIN_EVENT <= t < BARRIER:
            events[row['event']].append((t,row))
    return histories,events


def verify(cache,inputs,work,requested=PAIRS,minimum=16448):
    cache,inputs,work=map(pathlib.Path,(cache,inputs,work))
    selected={}
    family=[]
    for row in load(work/'development.csv'):
        if row['window']=='DRIFT_1_5':
            assert row['label']=='PENDING'
            family.append(float(row['is_p']) if row['is_p'] else 1.)
        pair=(row['event'],row['asset'])
        if pair not in requested or row['regime'] not in {'all','pre_only/all'}:
            continue
        key=(*pair,row['regime'],row['window'])
        assert key not in selected
        selected[key]=row
    assert len(family)==minimum and len(selected)==len(requested)*10
    family.sort()
    histories,events=data(cache,inputs,requested)
    checks=0
    for (event,asset) in sorted(requested):
        marks=histories[asset]
        step=F({'US_NFP':100,'US_FED':10,'AU_EMP':10,'CN_PMI':1}.get(event,'1/10'))
        for panel in ['all','pre_only/all']:
            strict=panel=='pre_only/all'
            ex=[(t,r,levels(marks,t)) for t,r in events[event] if not strict or r['timing']=='pre_release']
            days=[t.date() for t,_,_ in ex]
            z=[F(r['pre_z' if strict else 'z']) if r['pre_z' if strict else 'z'] else None for _,r,_ in ex]
            raw=[F(r['surprise']) if r['surprise'] else None for _,r,_ in ex]
            for h in ['D0','D1','D5','D20','DRIFT_1_5']:
                row=selected[event,asset,panel,h]
                y=[change(asset,block.get(h)) for _,_,block in ex]
                compare(row,'event_n',sum(v is not None for v in y))
                for x,unit,fields in [(z,F(1),['n','slope_1sd','t_hac','r2']),
                                      (raw,step,['n_raw','slope_step','t_step_hac','r2_step'])]:
                    n=sum(a is not None and b is not None for a,b in zip(x,y))
                    if n:
                        stats=reference_fit(x,y,unit,days=days)
                    else:
                        stats=dict(n=0,slope=None,t=None,r2=None)
                    for field,stat in zip(fields,['n','slope','t','r2']):
                        compare(row,field,stats[stat])
                    if stats['slope'] and x is z:
                        compare(row,'hit_rate',stats['hit'])
                        compare(row,'same_sign_share',stats['same'])
                if h=='DRIFT_1_5':
                    d0=[change(asset,b.get('D0')) for _,_,b in ex]
                    observations=[(d,v if m>0 else -v) for d,s,m,v in zip(days,raw,d0,y)
                                  if s and m and v is not None]
                    n=len(observations)
                    compare(row,'is_n',n)
                    if n:
                        mu=sum(v for _,v in observations)/n
                        compare(row,'is_aligned_mean',mu)
                        compare(row,'is_extend_share',sum(v>0 for _,v in observations)/n)
                        if n>=8:
                            t,p=reference_inference(mu,[(d,v-mu) for d,v in observations],n,1)
                            compare(row,'is_t_hac',t)
                            compare(row,'is_p',p)
                            if p is not None:
                                # Recompute threshold from the recorded family
                                # after checking the target p independently.
                                q=min(p0*len(family)/k for k,p0 in enumerate(family,1)
                                      if p0>=float(row['is_p']))
                                compare(row,'is_q',min(1,q))
                checks+=1
    return checks
