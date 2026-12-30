"""T02 session studies. Date identifies the first responsive venue slot, not a wire timestamp."""
from functools import lru_cache
import pandas as pd
import numpy as np
from common import ROOT
from daily import analyze, paths
from event_stats import save, summarize
from t02_markets import assets
from clocks import csi

DATA = ROOT / 'data'
RANK = ['words','rule','power','quota','shutdown']


def calendar(s, rows, local_time, priority, alternate=False):
    """Consolidate multiple policies impacting one mark; keep full source linkage."""
    r = rows.copy()
    d = pd.to_datetime(r.report)
    if local_time:
        # 19:00 TV items can recap earlier policy. Date-only reports have no exact timestamp.
        late = r.clock_bj.ge(local_time)
        if alternate:
            late = late.where(r.clock_bj.ne('') & r.kind.ne('CCTV'), r.clock_bj.eq(''))
        d += pd.to_timedelta(late.astype(int), unit='D')
    d0 = s.index.searchsorted(d)
    r['date'] = s.index.take(d0.clip(0,len(s)-1))
    r = r.loc[(d0<len(s)) & ((r.date-d).dt.days<=11)]
    r['priority'] = r.group.map({k:i for i,k in enumerate(priority)})
    assert r.priority.notna().all()
    r = r.sort_values(['date','priority','report','id'],ascending=[True,False,True,True])
    return r.groupby('date',as_index=False).agg(
        group=('group','first'), leader=('id','first'), ids=('id',lambda x:' '.join(x)),
        groups=('group',lambda x:' '.join(x.unique())), reports=('report',lambda x:' '.join(x.unique())),
        n_items=('id','size'))


def load_ledger(topic):
    q = pd.read_csv(DATA/f'{topic}_sources.csv', dtype=str,keep_default_na=False).sort_values('report',kind='stable').reset_index(drop=True)
    q['id'] = [topic+'-'+str(i+1).zfill(3) for i in range(len(q))]
    q = q[['id']+[c for c in q if c!='id']]
    save(q, DATA/f'{topic}_sources.csv')
    return q


def write(outputs,topic):
    for name,parts in outputs.items():
        if not parts:
            continue
        out = pd.concat(parts)
        save(out,DATA/f'{topic}_{name}.csv',index=name not in ('stats','timing_stats','fades'))



def fading(s,ev,asset,timing):
    # Same date range, initial sign and prior month in each control. No conditioning
    # on whether prices moved beyond +2 or on the availability of a +60 mark.
    mark = (s/s.shift(21)-1).where(s.rolling(22).count()==22)
    base = paths(s).assign(month=mark.shift()).loc['2015':]
    rows = ev.loc[ev.group.eq('words')]
    out = []
    def subset(x, period, state, direction):
        f = pd.Series(True,index=x.index)
        if period=='recent':
            f &= x.index.year>=2024
        if period=='reform':
            f &= x.index.year<=2018
        if state=='up':
            f &= x.month>0
        if state=='flat or down':
            f &= x.month<=0
        if direction=='up':
            f &= x.d0>0
        if direction=='down':
            f &= x.d0<0
        return x[f]
    for period in ['all','recent','reform']:
        for state in ['all','up','flat or down']:
            for sign in ['all','up','down']:
                label = f'words / {period} / prior month {state} / D0 {sign}'
                record = summarize(subset(rows,period,state,sign),subset(base,period,state,sign),
                                   'fade','At least half the pre-close to D0 move reversed by +2 close',
                                   label, asset)
                record.update(timing=timing,period=period,prior_month=state,d0_sign=sign)
                out.append(record)
    return pd.DataFrame(out)


def main():
    ledger = load_ledger('t02')
    outputs = {k:[] for k in ('paths','stats','nearest','target','turns','timing_paths','timing_stats','secondary','fades')}
    for asset,sector,s in assets():
        print(asset,flush=True)
        q = ledger if sector=='*' else ledger.loc[ledger.sector.str.contains(sector,regex=False)]
        fx = asset=='AUDUSD'
        grid = s if fx else csi()
        clock = None if fx else '15:00'
        kwargs = dict(asset=asset, code='232741' if fx else None, early=not fx)
        primary = q.loc[q.group.ne('secondary')]
        events = calendar(grid,primary,clock,RANK)
        ev,stats,near,target,turns = analyze(s,events,**kwargs)
        for k,t in zip(('paths','stats','nearest','target','turns'),(ev,stats,near,target,turns)):
            outputs[k].append(t)
        outputs['fades'].append(fading(s,ev,asset,'primary'))
        if not fx:
            alt = calendar(grid,primary,clock,RANK,True)
            raw,metric,*_ = analyze(s,alt,horizons=(0,1,2),**kwargs)
            outputs['timing_paths'].append(raw)
            outputs['fades'].append(fading(s,raw,asset,'alternate'))
            outputs['timing_stats'].append(metric[metric.split.isin(['all']+['group '+v for v in RANK])])
        extra = q.loc[q.group.eq('secondary')]
        if len(extra):
            sub = calendar(grid,extra,clock,['secondary'])
            raw,*_ = analyze(s,sub,**kwargs)
            outputs['secondary'].append(raw)
    write(outputs,'t02')


if __name__=='__main__':
    main()
