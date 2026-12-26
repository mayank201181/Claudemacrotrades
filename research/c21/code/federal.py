"""Supplementary government displacement audit. Never feeds a forecasting rule.

ETA-539 c4 is an initial claim by a former federal employee without a regular
UI claim. It is an exposure proxy. The chart is a later vintage. Use only the
plotted points, not the intervening simplified line segments. The tick geometry
must resolve each observation to a Saturday and an integer individual.
"""
from __future__ import annotations
from hashlib import sha256
from io import BytesIO
import re
import sys
from xml.etree import ElementTree
import numpy as np
import pandas as pd
import requests
from events import survey,prior_month
from sources import CACHE,D,T,save

REV='c0360f0477e4771e229a50b0e44434dad15f8fd7'
BASE='https://raw.githubusercontent.com/johnpospisil/federal-workforce-cuts/'+REV+'/'
SOURCE='figures/fig6_ucfe_claims.svg'
HASH='4c7fbf00b132a58e78eaf44defde0ee3a68631812a2cd799848bac7f0fccf196'
STAMP='2026-11-29T02:57:41Z'


def extract():
    file=CACHE/'fig6_ucfe_claims.svg'
    if not file.is_file():
        file.parent.mkdir(exist_ok=True)
        r=requests.get(BASE+SOURCE,timeout=45)
        r.raise_for_status()
        file.write_bytes(r.content)
    raw=file.read_bytes()
    assert sha256(raw).hexdigest()==HASH
    assert b'UCFE-no-UI initial claims (c4)' in raw and b'2026-11-28T' in raw
    root=ElementTree.parse(BytesIO(raw))
    def line(i):
        return root.find('.//{*}g[@id="line2d_'+str(i)+'"]')
    def xy(i):
        d=line(i).find('{*}path').get('d')
        return np.array([tuple(map(float,z.split())) for z in re.findall(r'[ML] ([.0-9]+ [0-9.]+)',d)]).T
    ticks=[float(line(i).find('.//{*}use').get('x')) for i in range(24,33)]
    dates=pd.date_range('2023-01-01','2027-01-01',freq='6MS')
    def day(v):
        return (v-ticks[0])*(dates[-1]-dates[0]).days/(ticks[-1]-ticks[0])
    assert np.allclose(day(np.array(ticks)),(dates-dates[0]).days,atol=.00001,rtol=0)
    # Upper panel grid in thousands, from 0 to 10 in steps of 2.
    ys=[xy(i)[1][0] for i in range(10,21,2)]
    assert np.allclose(ys,np.linspace(ys[0],ys[-1],6),rtol=0,atol=.000002)
    x,y=xy(22)
    days=day(x)
    people=(ys[0]-y)*10000/(ys[0]-ys[-1])
    for vector in [people,days]:
        assert abs(vector-vector.round()).max()<.001
    data=pd.DataFrame(dict(week_end=dates[0]+pd.to_timedelta(days.round(),unit='D'),
        ucfe_initial=people.round().astype(int),vintage='later chart, diagnostic only',
        public_commit_utc=STAMP,source=BASE+SOURCE,sha256=HASH)).drop_duplicates()
    assert data.week_end.dt.dayofweek.eq(5).all() and data.week_end.is_unique
    assert len(data)==192 and data.ucfe_initial.max()==10064
    save(data,'ucfe_proxy',D)


def audit():
    x=pd.read_csv(D/'ucfe_proxy.csv',parse_dates=['week_end'])
    assert x.sha256.eq(HASH).all() and x.source.eq(BASE+SOURCE).all()
    assert x.public_commit_utc.eq(STAMP).all() and len(x)==x.week_end.nunique()==192
    v=x.set_index('week_end').ucfe_initial
    e=pd.read_csv(D/'events.csv')
    e=e[(e.release=='NFP')&e.period.between('2023-01','2026-11')]
    # Preserve the simultaneous unpolled October separately, as in negative_all.
    extra=pd.read_csv(T/'negative_all.csv').query('period=="2025-10"')
    cols=['period','time_utc','actual','consensus','surprise']
    g=pd.concat([e[cols],extra.reindex(columns=cols)]).sort_values('period').reset_index(drop=True)
    g['week_end']=g.period.map(survey)
    g['ucfe_initial']=g.week_end.map(v)
    g['prior_survey']=g.period.map(prior_month).map(survey).map(v)
    g['change']=g.ucfe_initial-g.prior_survey
    g['vintage']='later chart, diagnostic only'
    gov=pd.read_csv(T/'prior_vintages.csv').query('vintage=="first"').set_index('period')
    g['government_first_k']=g.period.map(gov.gov_change)
    w=pd.read_csv(T/'walk.csv').query("release=='NFP' and point=='final' and model=='news' and run=='all'")
    g=g.merge(w[['period','lean','correction']],on='period',how='left',validate='1:1')
    save(g,'federal_dates')
    result=[]
    for k in ['ucfe_initial','change']:
        b=g.dropna(subset=[k,'surprise','lean'])
        # No p-value or forecasting rule. Level and change are measured
        # against simultaneous first surprises, beside the frozen walk.
        for part,mask in [('all',b[k].notna()),('up',b.change>0),('flat_or_down',b.change<=0)]:
            r=b[mask]
            s=r.surprise
            result.append(dict(series=k,part=part,n=len(r),above=(s>0).sum(),exact=(s==0).sum(),
                below=(s<0).sum(),median_k=s.median(),spearman=r[k].rank().corr(s.rank()),
                gov_rank=r[k].rank().corr(r.government_first_k.rank()),first_calls=(r.lean!=0).sum(),
                first_hits=(s*r.lean>0).sum(),first_mae=(s-r.correction).abs().mean(),base_mae=s.abs().mean()))
    save(pd.DataFrame(result),'federal_comparison')


if __name__=='__main__':
    if '--extract' in sys.argv:
        extract()
    audit()
