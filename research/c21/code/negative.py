"""Negative payroll first releases, their next poll error and the next vintage."""
from __future__ import annotations
import pandas as pd
import numpy as np
from design import SEED,DRAWS,engine
from events import prior_month
from sources import D,T,save


def negative_tests(events):
    v=pd.read_csv(T/'payroll_vintages.csv')
    a=pd.read_csv(D/'alfred.csv')
    nber=a[a.series=='USREC'].set_index('period').value.to_dict()
    m=events[events.release=='NFP'].copy().sort_values('period').reset_index(drop=True)
    m=m[m.actual.notna()].copy()
    m['in_recession']=m.period.map(lambda p:nber.get(p+'-01'))
    assert m.in_recession.notna().all()
    m['next_period']=m.period.map(lambda p:prior_month(p,-1))
    adj=m.next_period.eq(m.period.shift(-1))
    for col in ['time_utc','actual','consensus','surprise','in_recession']:
        m['next_'+col]=m[col].shift(-1).where(adj)
    m['second']=m.previous.shift(-1).where(adj)
    m['first_revision']=m.second-m.actual
    m['status']=np.where(adj,'observed','pending or missing adjacent release')
    m=m.merge(v[['period','philly_first','philly_second','alfred_first','alfred_second']],on='period',how='left')
    cases=m[m.actual<0].copy()
    save(cases[['period','time_utc','actual','consensus','surprise','in_recession','next_period','next_time_utc',
                'next_actual','next_consensus','next_surprise','next_in_recession','second','first_revision',
                'status','philly_first','philly_second','alfred_first','alfred_second']],'negative_cases')
    # Philly's dates are vintage months. During the shutdown the missing
    # October issue was published together with November, not before it.
    v['recession']=v.period.map(lambda p:nber.get(p+'-01'))
    v['revision']=v.philly_second-v.philly_first
    v['next_first']=v.philly_first.shift(-1)
    legacy=v[(v.period<'2006-12') & (v.philly_first<0)].copy()
    save(legacy,'negative_pre_archive')
    agg=[]
    tests=[]
    for label,outcome in [('next','next_surprise'),('revision','first_revision')]:
        base=m[m[outcome].notna()].copy().reset_index(drop=True)
        base['year']=base.next_time_utc.dt.year
        base['surprise']=base[outcome]
        allsets={'all':base.actual<0,
                 'outside':(base.actual<0)&base.in_recession.eq(0),
                 'both_outside':(base.actual<0)&base.in_recession.eq(0)&base.next_in_recession.eq(0),
                 'recession':(base.actual<0)&base.in_recession.eq(1)}
        choices={}
        for name,mask in allsets.items():
            h=base[mask]
            p=h.surprise
            agg.append(dict(outcome=label,group=name,n=len(h),up=(p>0).sum(),down=(p<0).sum(),exact=(p==0).sum(),
                        mean=p.mean(),median=p.median(),all_dates=len(base),base_up=(base.surprise>0).mean(),
                        base_down=(base.surprise<0).mean()))
            if name!='both_outside':
                for sign,word in [(1,'up'),(-1,'down')]:
                    choices[name+'_'+word]=mask.astype(int)*sign
        ps=engine._permutation(base,choices,DRAWS,SEED+100+int(label=='revision'))
        for (name,s),p in zip(choices.items(),ps):
            tests.append(dict(release='NFP',point='conditional',run='archive',model='negative_'+label,
                case=name,n=s.ne(0).sum(),hits=(s*base.surprise>0).sum(),p_shuffle=p))
    save(pd.DataFrame(agg),'negative_summary')
    return tests
