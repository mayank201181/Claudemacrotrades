"""Reconcile the published gas tables and readouts."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

D = Path(__file__).resolve().parents[1]
a = pd.read_csv(D/'data/t08_paths.csv',parse_dates=['d0','effective','start','end'])
z = pd.read_csv(D/'data/t08_splits.csv')
e = pd.read_csv(D/'data/t08_events.csv')
assert e.group.eq('advance').sum() == 13
assert e.group.eq('pending').sum() == 1
lengths = a.groupby(['effective','asset','window']).agg(n=('sessions','sum'),a=('start_rule','first'),b=('end_rule','first'))
assert (lengths.n==lengths.b-lengths.a).all()
assert (a.loc[a.start.dt.year!=a.end.dt.year,'leg']=='from Dec close').all()
assert a[a.start_rule.lt(-1) | a.end_rule.gt(2)].scope.eq('not caused by the event').all()
for asset in a.asset.unique():
    p=a[(a.asset==asset)&(a.group=='advance')]
    for metric in ['D0','D1','D2','to5','full20','full5']:
        q=p.loc[p.window==metric]
        x=q.loc[~q.d0.duplicated(False),'change']
        row=z[(z.asset==asset)&z.group.eq('advance')&z.metric.eq(metric)&z.split.eq('all')].iloc[0]
        assert row.n==x.count() and row.above==(x>0).sum()
        assert np.isclose(row['median'],x.median(),atol=1e-6)
assert (pd.read_csv(D/'data/t08_nearest.csv').groupby(['asset','pool']).size()==5).all()
assert json.loads((D/'detail/t08.json').read_text())['n']==13
print('Gas dates, legs, counts, signs, medians and neighbours agree.')
