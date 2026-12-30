"""Audit both FX clocks from the published constituent rows, offline."""
import math
import datetime as dt
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import hypergeom

T = Path('tables')


def read(name):
    return pd.read_csv(T/f'2_{name}.csv')


def near(a,b,eps=2e-8):
    np.testing.assert_allclose(a,b,rtol=eps,atol=eps,equal_nan=True)


def audit_clock(all_rows,prefix):
    lag = prefix=='lag_'
    q = all_rows[~all_rows.legacy & all_rows.month.between('1990-01','2026-11')].copy()
    q['gap'] = q[prefix+'gap50']
    def selected(frame,cut=10,gap=None):
        return frame[frame.location.le(cut)&frame.move.lt(0)&frame[gap or 'gap'].gt(0)]
    active = selected(q).dropna(subset=['r5'])
    # Every member was knowable on the scan clock. The closing clock uses a later mark.
    if lag:
        assert (active.lag_dx_date<active.date).all()
    else:
        assert active.dx_date.str[:7].eq(active.month).all()
    expected = active.groupby('month').r5.mean()
    actual = read(prefix+'months').set_index('month')
    assert expected.index.equals(actual.index)
    near(expected,actual.ret)
    assert actual.hit.eq(expected<0).all()
    dec = actual[actual.m.eq(12)]
    other = actual[actual.m.ne(12)]
    if lag:
        assert (len(dec),len(other))==(15,179)
        assert (int((dec.ret>0).sum()),int((other.ret>0).sum()))==(4,88)
    yrs = read(prefix+'years').set_index('month')
    assert dec.index.equals(yrs.index)
    assert (yrs.dec_leg==0).all()
    near(yrs.ret,yrs.jan_leg)
    near(yrs.dx_ret,100*(yrs.dx_exit_level/yrs.dx_entry_level-1),2e-7)
    near(yrs.vs_inverse_dx,100*((1+yrs.ret/100)*(1+yrs.dx_ret/100)-1))
    members = read(prefix+'members')
    assert not members.duplicated(['symbol','month']).any()
    assert set(zip(members.month,members.symbol)) == set(zip(active.month,active.symbol))
    near(members.groupby('month').r5.mean(),actual.ret)
    for row in yrs.itertuples():
        names = sorted(members.loc[members.month.eq(row.Index),'symbol'])
        assert names == row.symbols.split()
    # Pre-1990 comparisons exclude every legacy currency and the original scan sample.
    x = all_rows[~all_rows.legacy & all_rows.month.lt('1990-01')].copy()
    x['gap'] = x[prefix+'gap50']
    fresh = read(prefix+'fresh').set_index('test')
    pre = selected(x).groupby('month').r5.mean().dropna()
    for label,flag in [('pre-1990 original',pre.index.str.endswith('-12')),('pre-1990 other',~pre.index.str.endswith('-12'))]:
        a = pre[flag]
        assert fresh.loc[label,'n']==len(a)
        assert fresh.loc[label,'hits']==(a<0).sum()
        near(fresh.loc[label,'mean'],a.mean())
    # All 80 cells use exactly the fixed cutoffs. The leave-out rows must re-average years.
    frag = read(prefix+'fragility')
    grid = frag[frag.test.eq('grid')]
    assert len(grid)==80 and not grid.duplicated(['cutoff','h','ma']).any()
    for r in grid.itertuples():
        a = selected(q[q.month.str.endswith('-12')],r.cutoff,prefix+'gap'+str(r.ma))
        ret = a.groupby('month')['r'+str(r.h)].mean().dropna()
        assert (len(ret),int(ret.lt(0).sum()))==(r.n,r.hits)
        near([ret.mean(),ret.median()],[r.mean,r.median])
    loo = frag[frag.omitted.notna()]
    assert len(loo)==len(dec) and set(loo.omitted)==set(dec.index)
    assert loo.loc[loo.largest_absolute_year,'omitted'].item()==dec.ret.abs().idxmax()
    for r in loo.itertuples():
        remaining = dec.drop(r.omitted)
        assert (len(remaining),int(remaining.hit.sum()))==(r.n,r.hits)
        near([remaining.ret.mean(),remaining.ret.median()],[r.mean,r.median])
    # Rank only on the three formation features, never on a forward outcome.
    fields = ['location','gap50','move']
    pairs = read(prefix+'matches')
    assert len(pairs)==3*len(yrs)
    assert not pairs.duplicated(['event','control']).any()
    for ym,y in dec.iterrows():
        rank = (((other[fields]-y[fields].astype(float))/other[fields].std())**2).mean(axis=1)**.5
        selected3 = pairs[pairs.event.eq(ym)].sort_values('rank')
        assert list(rank.nsmallest(3).index)==selected3.control.tolist()
        near(rank.nsmallest(3),selected3.distance)
        near(selected3.ret.mean(),yrs.loc[ym,'matched_ret'])
        near(selected3.hit.mean(),yrs.loc[ym,'matched_hit'])
    # At every horizon use identical members. Include the charged entry in the path.
    paths = read(prefix+'paths')
    primary = paths[paths['sample'].eq('D14')].set_index('month')
    assert primary.index.equals(dec.index)
    matrix = -members.groupby('month')[[f'r{k}' for k in range(1,6)]].mean().loc[dec.index].to_numpy()-.05
    near(matrix,primary[[f'net{k}' for k in range(1,6)]])
    assert paths.cost.eq(.05).all() and paths.pre_turn.eq(0).all()
    curve = paths[[f'net{k}' for k in range(6)]]
    near(curve.min(axis=1),paths.worst_net)
    near(curve.max(axis=1),paths.best_net)
    near(paths.worst_net/paths.adr20,paths.worst_adr)
    near(paths.best_net/paths.adr20,paths.best_adr)
    near(paths.net5,-paths.post_turn-.05)
    # Randomization is audited against exact univariate hypergeometric tails.
    ch = read('chance')
    ch = ch[ch.test.eq(('lagged' if lag else 'closing')+'|FX|10|50|5')]
    assert set(ch.pool)=={'months','years'} and len(ch)==2
    for r in ch.itertuples():
        assert r.k==len(yrs) and r.observed==int(yrs.hit.sum())
        assert r.draws>=10000 and 0<r.raw<=r.maxT<=1
        if r.pool=='months':
            assert (r.n,r.total)==(len(actual),int(actual.hit.sum()))
        exact = hypergeom.sf(r.observed-1,r.n,r.total,r.k)
        near(exact,r.exact)
        assert abs(exact-r.raw)<6*math.sqrt(exact*(1-exact)/r.draws)+2/r.draws
    today = read(prefix+'today')
    assert today.symbol.nunique()==len(today)==22
    assert today.date.isin(['2026-12-24','2026-12-25']).all()
    flags = (today.mark<=today.threshold)&(today.mark<today.prior_month_px)&(today.dx>today.dx_ma50)
    assert flags.equals(today.qualifies)
    near(100*(today.threshold/today.mark-1),today.range_gap_pct,5e-6)
    print(prefix or 'closing',len(yrs),'year-ends,',len(other),'controls,',len(pairs),'matches,',len(grid),'grid cells verified')


def verify():
    x = read('panel')
    assert not x.duplicated(['month','symbol']).any()
    assert x.date.str[:7].eq(x.month).all()
    for prefix in ('','lag_'):
        audit_clock(x,prefix)
    for h in (5,10,20):
        key = f'r{h}'
        crosses = x.date.str[:4].ne(x[key+'_date'].str[:4]) & x[key].notna()
        y = x[crosses]
        near(y[key],100*((1+y[key+'_dec']/100)*(1+y[key+'_jan']/100)-1))
        assert x.loc[~crosses,key+'_dec'].isna().all()
    turns = read('range_turns')
    near(100*(turns.turn_mark/turns.start_mark-1),turns.to_dec,1e-5)
    near(100*(turns.end_mark/turns.turn_mark-1),turns.from_dec,1e-5)
    for row in read('switch').itertuples():
        assert row.known+row.missing==49
        near(row.flat_path_cutoff,(row.sum_prior+row.missing*row.last)/49)
    print('Both dollar clocks, first-leg arithmetic, held-out years, current status and switches verified.')


if __name__=='__main__':
    verify()
