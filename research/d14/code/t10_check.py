"""Reconcile matched medians, endpoints and distinct next changes independently."""
import pandas as pd,numpy as np,json
from scipy.stats import binom
from t10_freeze import T
d=pd.read_csv(T/'10_decisions.csv')
r=pd.read_csv(T/'10_responses.csv')
m=pd.read_csv(T/'10_matched.csv')
s=pd.read_csv(T/'10_screen.csv')
assert len(s)==421 and len(d)==385
assert not d[['bank','date']].duplicated().any()
for c in d.dropna(subset=['months']).itertuples():
    days=(pd.Timestamp(c.next_date)-pd.Timestamp(c.date)).days
    assert days==sum(json.loads(c.legs_days).values()) and np.isclose(days*12/365.25,c.months)
for c in ['d0','d1','d2']:
    y=np.where(r.leg=='yield',100*(r[c+'_px']-r.pre_px),100*(r[c+'_px']/r.pre_px-1))
    ok=r[c].notna()
    assert np.allclose(r.loc[ok,c],y[ok],atol=.00001)
    for x in m[(m.metric==c)&(m.split=='all')].itertuples():
        a=r[ok&(r.type==x.type)&(r.leg==x.asset)]
        b=a[a.group!='ordinary']
        assert len(a)==x.base_n and len(b)==x.n
        assert np.isclose(a[c].median(),x.base_median) and np.isclose(b[c].median(),x.median)
        assert (a[c]<0).sum()==x.base_below and (b[c]<0).sum()==x.below
out=[]
for typ,g in d.dropna(subset=['next_hike']).groupby('type'):
    test=g[g.group!='ordinary'].drop_duplicates(['bank','next_date'])
    base=g.drop_duplicates(['bank','next_date'])
    q=base.next_hike.mean()
    k=test.next_hike.sum()
    out.append(dict(type=typ,known=len(test),hikes=k,base_known=len(base),base_hikes=base.next_hike.sum(),
                    naive_tail=binom.cdf(k,len(test),q) if k<=q*len(test) else binom.sf(k-1,len(test),q)))
pd.DataFrame(out).to_csv(T/'10_distinct.csv',index=False)
print(len(r),'rows reconciled',out)
