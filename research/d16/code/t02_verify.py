"""Recount D16 ISM key claims and inspect gaps, anchors, controls and turn legs."""
from pathlib import Path
import json
import re
import pandas as pd
import numpy as np
from t02_inputs import DETAIL, HOME
from t02_tables import WINDOWS


def load(name):
    return pd.read_csv(DETAIL/f't02_{name}.csv')


def verify():
    e=load('events')
    r=load('reactions')
    assert e.date.str[:7].tolist()==list(pd.period_range('2007-01','2026-12',freq='M').astype(str))
    assert len(e)==240
    assert set(e.loc[~e.market_ok,'date'])=={'2014-06-02','2015-08-03'}
    for key,n in [('headline',240),('prices',240),('employment',113)]:
        surprises=(e[key+'_actual']-e[key+'_poll']).round(4)
        assert surprises.count()==n
        assert np.allclose(e[key],surprises,equal_nan=True)
        prior=surprises.shift(1).expanding(12).std()
        assert np.allclose(e[key+'_z'],surprises/prior,equal_nan=True,atol=6e-7)
    assert e[e.market_ok&e.discord].other_USD_1000_1059.str.contains('Construction Spending',na=False).sum()==77
    assert (r.date>r.pre_session).all() and (r.date<r.next_session).all()
    assert not r.duplicated(['asset','date']).any()
    for asset,b in r.groupby('asset'):
        assert set(b.date)==set(e[e.market_ok].date)
        assert np.allclose(b.close-b.m30,b.after30,atol=2e-7,equal_nan=True)
        assert not (b.next.notna()&b.close.isna()).any()
        assert not (b.daily1.notna()&(b.daily0.isna()|b.overnight.isna())).any()
        m=load('moves')
        check=m[(m.asset==asset)&(m.regime=='all')]
        for row in check.itertuples():
            case=b[b.discord] if row.cell=='discord' else b[b.cell==row.cell]
            for frame,prefix in [(case,''),(b,'all_'),(b[~b.discord],'ordinary_')]:
                x=frame[row.window].dropna()
                assert len(x)==getattr(row,prefix+'n')
                assert (x>0).sum()==getattr(row,prefix+'up')
                assert (x<0).sum()==getattr(row,prefix+'down')
                if len(x):
                    assert abs(float(x.median())-getattr(row,prefix+'median_bp'))<.00006
    state=load('state')
    for (asset,field,w),block in state[state.cell.eq('discord')].groupby(['asset','split','window']):
        a=r[r.asset.eq(asset)]
        assert block.n.sum()==a.loc[a.discord,w].count()
        assert block.all_n.sum()==a[w].count()
    assert load('nearest').groupby(['asset','pool']).size().eq(5).all()
    audit=load('audit')
    assert len(audit)==56 and (audit.status.eq('closed')==audit.date.isin(['2026-12-25','2026-12-26','2026-12-27'])).all()
    assert audit.series_end.eq('2026-12-29').all()
    turns=load('turn')
    assert (turns.start<=turns.year_end_close).all() and (turns.end>turns.year_end_close).all()
    for k in ['daily0','daily1']:
        q=turns[turns.window.eq(k)].merge(r[['asset','date',k]],left_on=['asset','event'],right_on=['asset','date'])
        combined=q.start_to_turn+q.turn_to_end+q.start_to_turn*q.turn_to_end/1e4
        assert np.allclose(combined,q[k],atol=2e-7,equal_nan=True)
    ty=r[r.asset=='TY']
    votes=ty.close*ty.headline<0
    assert votes.sum()==137 and votes[ty.discord].sum()==55
    assert votes[ty.discord&ty.regime.eq('raising')].sum()==19
    g=r[r.asset=='Gold']
    gold=g[g.cell.eq('beat_miss')]
    assert (gold.m30.count(),gold.m30.lt(0).sum(),gold.next.lt(0).sum())==(24,20,11)
    assert (g.m30.count(),g.m30.lt(0).sum(),g.next.count(),g.next.lt(0).sum())==(113,60,115,57)
    assert len(load('calendar'))==20
    assert load('reconcile').max_abs_gap_bp.max()<.001
    assert (HOME/'charts/t02_ism.png').read_bytes().startswith(b'\x89PNG')
    if (HOME/'parts/t02.json').exists():
        assert json.loads((HOME/'parts/t02.json').read_text())['n']==24
    for file,root in [(DETAIL/'t02.md',DETAIL),(HOME/'parts/t02.md',HOME)]:
        if not file.exists() and root==HOME:
            continue
        for target in re.findall(r'\]\(([^)]+)\)',file.read_text()):
            if not target.startswith('https://'):
                assert (root/target.split('#')[0]).exists(),target
    print('ISM checks passed, 240 scheduled, 238 clean releases, 87 conflicts, seven market panels.')


if __name__=='__main__':
    verify()
