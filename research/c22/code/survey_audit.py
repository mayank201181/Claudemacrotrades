"""Measure calendar disagreement on matched data without generating new calls.

Prefer the next feed in the frozen order and count each event only once. An
alternative is usable only if both the actual first print and its clock agree.
This measures label sensitivity, not an alternate forecast or significance test.
"""
import numpy as np
import pandas as pd

from calendar_data import save
from replay import read


def audit():
    t=read('targets').dropna(subset=['actual','consensus'])
    t=t[t.time_utc.dt.year>=2010]
    j=read('calendar_checks')
    a=j.dropna(subset=['actual_alt','consensus_alt']).copy()
    a=a.loc[a.minute_gap.eq(0),['release','time_utc','period','source_alt','actual_alt','consensus_alt']]
    a=a.merge(t[['release','time_utc','period','source','actual','consensus']],
              on=['release','time_utc','period'],validate='many_to_one')
    a=a[a.actual.eq(a.actual_alt)].copy()
    a['rank']=a.source_alt.map({'FF':0,'TV':1,'XAU':2,'Investing':3})
    assert a['rank'].notna().all()
    a=a.sort_values(['release','time_utc','rank']).drop_duplicates(['release','period'])
    assert not a.source_alt.eq(a.source.str.split('poll ').str[-1]).any()
    a=a.drop(columns=['rank','actual_alt'])
    a['survey_difference']=(a.consensus_alt-a.consensus).round(10)
    a['surprise']=(a.actual-a.consensus).round(10)
    a['surprise_alt']=(a.actual-a.consensus_alt).round(10)
    a['different']=a.survey_difference.ne(0)
    a['changed_class']=np.sign(a.surprise)!=np.sign(a.surprise_alt)
    a['opposite']=a.surprise*a.surprise_alt<0
    save(a,'alternate_polls')
    rows=[]
    for key,h in t.groupby('release'):
        x=a[a.release.eq(key)]
        for part,start,end in [('full',2010,2026),('first',2010,2018),('second',2019,2026),
                               ('since_2022',2022,2026)]:
            g=x[x.time_utc.dt.year.between(start,end)]
            rows.append(dict(release=key,part=part,surveyed=h.time_utc.dt.year.between(start,end).sum(),
                 matched=len(g),different=g.different.sum(),changed_class=g.changed_class.sum(),
                 opposite=g.opposite.sum(),mean_abs_difference=g.survey_difference.abs().mean(),
                 max_abs_difference=g.survey_difference.abs().max(),
                 changed_dates=' '.join(g.loc[g.changed_class,'time_utc'].dt.strftime('%Y-%m-%d'))))
    save(pd.DataFrame(rows),'survey_sensitivity')
    # Match the monthly and annual core prints from the same CPI publication.
    # Report all reference months so the January result can be checked in context.
    z=read('rounding_events')
    z=z[z.release.isin(['core_m','core_y'])]
    r=z.pivot(index=['period','time_utc'],columns='release',
              values=['actual','consensus','surprise','true_gap','bucket','source'])
    r.columns=['_'.join(c) for c in r.columns]
    save(r.reset_index(),'core_pairs')


if __name__=='__main__':
    audit()
