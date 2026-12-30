"""Check T04 quoted counts and current gap against the dated exported paths."""
from pathlib import Path
import json

import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]


def read(name):
    return pd.read_csv(ROOT / 'data' / f't04_{name}.csv')


def verify():
    d=read('december')
    p=read('paths')
    e=read('episodes')
    assert d.iloc[0].date=='2026-12-08' and d.iloc[-1].date=='2026-12-24' and len(d)==13
    np.testing.assert_allclose(d.fixed_gap+d.roll_effect+d.recentering_and_scale,d.rolling_gap,atol=1.5e-5)
    np.testing.assert_allclose(d.fixed_gap,d.rolling_gap.iloc[0]+d.oil_change+d.yield_change,atol=1.5e-5)
    assert not p.duplicated(['date','h','part','leg']).any()
    assert p.query("part=='same'").eval('sessions==h or (sessions==1 and h==0)').all()
    assert p.loc[p.part=='same','start'].str[:4].equals(p.loc[p.part=='same','end'].str[:4])
    for (leg,h,date),g in p.loc[p.part!='same'].groupby(['leg','h','date']):
        if len(g)==2:
            assert g.iloc[0].end==g.iloc[1].start and g.sessions.sum()==h
    for (leg,h,part),g in p.loc[p.h.isin([20,60])].groupby(['leg','h','part']):
        row=read('odds').query("group=='episodes' and leg==@leg and h==@h and part==@part and since==1990").iloc[0]
        assert g.close.sum()==row.hits and g.close.count()==row.n
        assert (g.oil_won.sum()+g.rate_won.sum()+g.tie.sum())==row.hits
    assert e[e.episode].groupby('leg').size().to_dict()=={'10y':63,'be':34}
    assert p.query("leg=='10y' and h==12 and part=='same' and optical==1").date.tolist()==['2026-12-08']
    row=read('optical').query("leg=='10y' and h==12 and part=='same' and since==1990")
    assert dict(zip(row.group,row.optical_n))=={'episodes':59,'all dates':6473,'all wide dates':1276}
    assert dict(zip(row.group,row.optical_count))=={'episodes':1,'all dates':287,'all wide dates':29}
    assert read('nearest').groupby(['leg','asset','target']).date.nunique().eq(5).all()
    assert json.loads((ROOT/'detail'/'t04.json').read_text())['n']==59
    print('T04 verified: dates, signed decomposition, episodes, turn legs, closure counts, nearest and digest.')


if __name__=='__main__':
    verify()
