"""Offline checks. Run after generating the published item 3 tables."""
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import hypergeom


def load(n):
    return pd.read_csv(Path('tables')/f'3_{n}.csv')


def check():
    x=load('minutes')
    assert len(x)==352 and not x.duplicated(['date','asset']).any()
    assert x.date.max()<'2026-12-30'
    assert not x.loc[~x.eligible_clock,'hit'].notna().any()
    valid=x.dropna(subset=['p0','p30','p60'])
    valid=valid[valid.p0.ne(valid.p30)]
    assert len(valid)==x.hit.count()
    first=valid.p30-valid.p0
    second=valid.p60-valid.p30
    assert (valid.hit.eq((first*second>0).astype(int))).all()
    net=(np.sign(first)*second-valid.cost_points)
    assert np.allclose(valid.end_price_bp,net*10000/valid.p30,atol=1e-4)
    assert np.allclose(valid.end_adr,net/valid.adr20_points,atol=1e-5,equal_nan=True)
    assert (valid.worst_price_bp<=valid.end_price_bp+1e-7).all()
    assert (valid.best_price_bp>=valid.end_price_bp-1e-7).all()
    assert (valid.intraday_roll_points==0).all()
    for dataset in ('minutes','controls','foreign','dealer'):
        table=load(dataset)
        covered=table[table.hit.notna()]
        assert covered[['worst_price_bp','best_price_bp','end_price_bp',
                         'worst_adr','best_adr','end_adr']].notna().all().all()
        assert (covered.worst_adr<=covered.end_adr+1e-6).all()
        assert (covered.best_adr>=covered.end_adr-1e-6).all()
    nxt=x.dropna(subset=['next_hit'])
    assert (nxt.next_date>nxt.date).all()
    assert (nxt.next_hit.eq(((nxt.next_price-nxt.p60)*(nxt.p30-nxt.p0)>0).astype(int))).all()
    crossed=nxt[nxt.date.str[:4]!=nxt.next_date.str[:4]]
    assert np.allclose(crossed.next_dec_points+crossed.next_jan_points,crossed.next_points)
    h=valid[valid.asset.eq('TU')&valid.action_bp.gt(0)]
    paths=load('hike_paths')
    assert paths.date.tolist()==h.date.tolist()
    assert np.allclose(paths.end_adr,h.end_adr)
    d=h[h.scan_m30.notna()&h.scan_m60.notna()]
    assert len(d)==27 and d.overlap_hit.sum()==26, 'D14 overlap changed'
    s=load('chance').iloc[0]
    pool=valid[valid.asset.eq('TU')]
    assert s.n==len(h) and s.hits==h.hit.sum() and np.isclose(s.base,pool.hit.mean())
    assert s.shuffles>=10000 and 0<s.p_raw<=s.p_search<=1
    # Permutations of a single fixed group have an exact finite population benchmark.
    exact=hypergeom.sf(s.hits-1,len(pool),int(pool.hit.sum()),len(h))
    assert abs(s.p_raw-exact)<6*np.sqrt(exact*(1-exact)/s.shuffles)+1/s.shuffles
    ctrl=load('controls')
    same=ctrl[ctrl.kind.eq('same clock')]
    assert not same.duplicated(['date','asset']).any()
    assert not set(same.date)&set(x.date)
    delta=(pd.to_datetime(same.anchor)-pd.to_datetime(same.date)).dt.days.abs()
    assert (delta.between(7,56)&delta.mod(7).eq(0)).all()
    matched=load('matched')
    assert not matched.duplicated(['asset','kind','date']).any()
    for row in load('matched_summary').itertuples():
        z=matched[(matched.asset==row.asset)&(matched.kind==row.kind)].dropna(subset=['difference'])
        assert len(z)==row.anchors and np.isclose((z.hit-z.matched_hit).mean(),row.mean_gap)
    f=load('fragility')
    assert len(f)==48
    assert (f[(f['sample']=='TU')&(f.first_min==30)&(f.cutoff==0)&(f.since==2005)].n.iloc[0]==len(h))
    print('Item 3 OK. D14 overlap, exact endpoints, path arithmetic, next sessions, shuffles and matching verified.')


if __name__=='__main__':
    check()
