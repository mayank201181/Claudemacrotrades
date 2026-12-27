"""Cross-check published tables against independent identities and D13 rows."""
from pathlib import Path
import json
import xml.etree.ElementTree as ET
import numpy as np
import pandas as pd

BASE=Path(__file__).resolve().parent


def table(name):
    return pd.read_csv(BASE/(name+'.csv'))


def check():
    cases = table('ledger')
    rows = table('by_cutoff')
    assert not rows.duplicated(['effective','event']).any()
    assert len(rows)==len(cases[['effective','event']].drop_duplicates())
    assert cases.counted.sum()==9
    core=cases[(cases.group=='advance') & (cases.asset=='TTF')]
    assert core.hit.sum()==11 and len(core)==13
    assert core[core.counted & core.effective.between('2022-05-01','2022-06-30')].effective.tolist()==['2022-05-11']
    for col,a,b in [('D1_units','fixed_change','roll'),('D1_pct','fixed_pct','roll_pp')]:
        assert np.allclose(core[col],core[a]+core[b],atol=1e-6)
    p=table('paths')
    assert p.groupby(['asset','event','effective']).size().eq(21).all()
    assert ((pd.to_datetime(p.day).dt.year==pd.to_datetime(p.leg_start).dt.year)|
             p.leg_start.str.contains('-12-')).all()
    D=p[(p.asset=='TTF') & p.group.eq('advance')]
    daily=D.pivot(index='effective',columns='offset',values='close')
    assert np.allclose((daily[1]/daily[-1]-1)*100,core.set_index('effective').D1_pct,atol=1e-6)
    for a,b in [('close_MAE','close_MFE'),('MAE','MFE')]:
        assert cases[[a,b]].min().min()>=0
    assert set(table('fragility').groupby('sample').size())=={18}
    assert len(table('search'))==940
    selection=table('matches').dropna(subset=['control'])
    assert selection.groupby('event').size().eq(5).all()
    assert (selection.d0.str[5:7]==selection.control.str[5:7]).all()
    stats=json.loads((BASE/'stats.json').read_text())
    assert stats['raw_p']<=stats['search_p']<=1
    fresh=cases[cases.fresh & cases.hit.notna()]
    assert np.isclose(stats['fresh_excess'],fresh.hit.mean()-fresh.base_rate.mean())
    assert (fresh.report<fresh.effective).all()
    assert not fresh.duplicated('effective').any()
    ET.parse(BASE/'cutoffs.svg')
    print('Gas validation passed')


if __name__=='__main__':
    check()
