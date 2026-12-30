"""Reconcile episode windows to the shared paths and show small-sample dates and chance."""
import math
import numpy as np
import pandas as pd
from t04_gaps import cases,RULES,HORIZONS
from t04_links import MAIN
from t04_verify import W,T,SIG,save

def chance(x,b,k):
    selected=x[x[k].notna()]
    control=b[b[k].notna()]
    n=len(selected)
    hits=int(selected[k].sum())
    if n==0 or not len(control):
        return {}
    p=control[k].mean()
    tail=range(hits,n+1) if hits>=n*p else range(hits+1)
    return dict(n=n,hits=hits,all_n=len(control),all_hits=int(control[k].sum()),
                iid_chance=sum(math.comb(n,j)*p**j*(1-p)**(n-j) for j in tail),
                thin='THIN' if n<=15 else '',dates=' '.join(selected.date.dt.strftime('%Y-%m-%d')) if n<=25 else '')

def run():
    z=pd.read_pickle(W/'gaps.pkl')
    x=z[z.group.isin(RULES)]
    q=pd.read_csv(T/'04_state_paths.csv',parse_dates=['source_date'])
    assert len(x)==2*len(pd.read_csv(T/'04_events.csv'))
    records=[]
    for h in HORIZONS:
        gap=z[z.h.eq(h)&z.complete]
        for name in RULES:
            for era in ('all','1995-2015','2016+'):
                v,b=cases(gap,name,era)
                for measure in ['closed','retained','narrower','chip_led','chip_reset','spx_reset','chip_of_closed']:
                    a=v
                    base=b
                    metric=measure
                    if measure=='chip_of_closed':
                        a=v[v.closed.eq(1)]
                        base=b[b.closed.eq(1)]
                        metric='chip_led'
                    records.append(dict(group=name,h=h,era=era,metric=measure,**chance(a,base,metric)))
        us=x[x.h.eq(h)]
        g=q[q.asset.eq('^GSPC')]
        t=us.merge(g,left_on=['date','group'],right_on=['source_date','group'],validate='1:1')
        assert len(us)==len(t) and np.allclose(t.fwd_spx,t[f'd{h}'],equal_nan=True,atol=.000001)
        g=q[q.asset.isin(['^SOX','SMH_ADJ'])]
        t=us.merge(g,left_on=['date','group','chip'],right_on=['source_date','group','asset'],validate='1:1')
        assert len(us)==len(t) and np.allclose(t.fwd_chip,t[f'd{h}'],equal_nan=True,atol=.000001)
    links=pd.read_csv(T/'04_linked_paths.csv',parse_dates=['date'])
    z=q[q.asset.isin(MAIN+['RSP'])].merge(links,left_on=['source_date','asset'],right_on=['date','asset'])
    for h in HORIZONS:
        assert np.allclose(z[f'd{h}'],z[f'h{h}_pct'],equal_nan=True,atol=.000001)
    assert pd.read_csv(T/'04_targets.csv').as_of.eq('2026-12-23').all()
    save(pd.DataFrame(records),'counts')

if __name__=='__main__':run()
