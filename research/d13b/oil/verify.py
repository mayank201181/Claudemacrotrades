"""Independent post-run ledger checks. No external downloads."""
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd
from scipy.stats import hypergeom

OIL = Path(__file__).resolve().parent


def read(name):
    return pd.read_csv(OIL / (name+'.csv'))


def check():
    z = read('eligible_gaps')
    a = z[z.test=='D13 Brent'].copy()
    assert (a.hit.sum(),len(a),a.loc[a.report,'hit'].sum(),a.report.sum())==(26,55,9,10)
    assert a.loc[a.linked,'session'].tolist()==['2026-07-20']
    a = a[~a.linked]
    n = int(a.report.sum())
    h = int(a[a.report].hit.sum())
    stats = json.loads((OIL/'stats.json').read_text())
    assert abs(hypergeom.sf(h-1,len(a),int(a.hit.sum()),n)-stats['exact_p'])<1e-10
    assert abs(stats['raw_p']-stats['exact_p'])<.008
    assert abs(stats['repeat_p']-stats['exact_p'])<.008
    assert stats['search_p']==min(1.,stats['all_tests']*stats['repeat_p'])
    assert stats['fresh']!='pending'
    p = read('paths')
    assert not p.duplicated(['test','session']).any()
    assert np.isclose(p.loc[p.qualified,'roll_component'],0).all()
    sign = np.where(z.test.str.startswith('Ceasefire'),-1,1)
    assert np.all(sign*(z.open/z.prior-1) >= .01-1e-7)
    assert np.all(z.hit==((z.tue-z.prior)/(z.open-z.prior)>=.5-1e-8))
    assert not z.switch_mon.any() and not z.switch_tue.any()
    assert not (z.linked & ~z.report).any()
    for part in ('mae','mfe'):
        ok = p.dropna(subset=[part,part+'_adr','adr'])
        assert np.allclose(ok[part],ok[part+'_adr']*ok.adr,rtol=1e-6)
        assert (ok[part]<=0).all() if part=='mae' else (ok[part]>=0).all()
    g = read('fragility')
    assert len(g)==96
    y = g[(g.clock=='D13') & (g.cut==1) & (g.end=='tue') & (g.retention==.5)].iloc[0]
    assert y.hits==h and y.n==n
    assert read('christmas').session.eq('2026-12-24').all()
    assert ET.parse(OIL/'opening.svg').getroot().tag.endswith('svg')
    print('Oil ledgers, signs, grouping, ADR, probabilities, grid and chart passed.')


if __name__ == '__main__':
    check()
