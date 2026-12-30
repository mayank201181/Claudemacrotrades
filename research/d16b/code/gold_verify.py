"""Offline ledger checks. No access to rolling quote feeds or .cache required."""
from pathlib import Path
import json
from math import comb
import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return pd.read_csv(ROOT/f'gold_{name}.csv',parse_dates=['date'],index_col='date')


def upper(total, wins, n, k):
    return sum(comb(wins,i)*comb(total-wins,n-i) for i in range(k,min(wins,n)+1))/comb(total,n)


def check():
    g = read('events')
    assert g.index.is_unique and g.index.is_monotonic_increasing
    assert (pd.to_datetime(g.fed_date)<g.index).all()
    assert pd.to_datetime(g.ff_utc,utc=True).dt.tz_convert('America/New_York').dt.strftime('%H:%M').eq('10:00').all()
    assert np.allclose(g.headline,g.headline_actual-g.headline_poll)
    assert np.allclose(g.prices,g.prices_actual-g.prices_poll)
    cond = (g.headline>0)&(g.prices<0)
    assert (cond & g.m30.notna()).equals(g.case)
    sample, beats, active = g[g.m30.notna()], g[(g.headline>0)&g.m30.notna()], g[g.case]
    assert [(len(v),sum(v.m30<0)) for v in (sample,beats,active)] == [(113,60),(52,36),(24,20)]
    assert active['next'].count()==24 and sum(active['next']<0)==11
    assert (pd.to_datetime(active.next_session).dt.year==active.index.year).all()
    tests = json.loads((ROOT/'gold_chance.json').read_text())
    B = tests['draws']
    assert B>=10_000
    for label, v in [('all',sample),('beats',beats)]:
        comp = tests['raw'][label]
        exact = upper(len(v),sum(v.m30<0),len(active),sum(active.m30<0))
        assert abs(exact-comp['exact'])<1e-12
        assert abs(comp['p']-exact)<6*np.sqrt(exact*(1-exact)/B)+1/(B+1)
    search = pd.read_csv(ROOT/'gold_search.csv')
    assert len(search)==tests['candidate_labels']
    assert search.asset.nunique()==7 and search.window.nunique()==8
    base = search.query("asset=='Gold' and window=='m30' and pool=='all' and cell=='beat_miss' and direction=='down'")
    assert base[['N','K','n']].values.tolist()==[[113,60,24]]
    assert 0 < tests['search'] <= 1
    paths, cross, m, services = map(read,['paths','cross','matches','services'])
    for t in (paths,cross,m):
        assert t.index.equals(active.index)
    assert np.allclose((paths.exit_1030/paths.pre_entry-1)*1e4,paths.path_m30_bp,atol=.01)
    assert np.allclose(paths.m30_bp,active.m30)
    assert paths.index[(paths.path_m30_bp-active.m30).abs()>=.01].strftime('%F').tolist()==['2026-12-01']
    assert (np.sign(paths.path_m30_bp)==np.sign(active.m30)).all()
    assert not (cross.silver_bp.notna() & cross.silver_supplement_bp.notna()).any()
    assert np.allclose(paths.pre_entry-paths.exit_1030-.30,paths.pre_exit_net,atol=1e-6)
    exit_late = paths.exit_1030.copy()
    if 'late_spot_exit_1030' in paths:
        exit_late = paths.late_spot_exit_1030.fillna(exit_late)
    assert np.allclose(paths.late_entry-exit_late-.30,paths.late_exit_net,atol=1e-6,equal_nan=True)
    for p in ('late','pre'):
        a = paths[paths[p+'_entry'].notna()]
        assert (a[p+'_worst_net']<=a[p+'_exit_net']).all() and (a[p+'_best_net']>=a[p+'_exit_net']).all()
        assert (a[p+'_worst_net']<=-.30).all() and (a[p+'_best_net']>=-.30).all()
    assert paths.roll_usd.dropna().eq(0).all()
    for key in ('slv','real5'):
        prev = pd.to_datetime(cross[key+'_prev'])
        split = prev.notna() & (prev.dt.year!=cross.index.year)
        legs = cross[key+'_to_turn_bp']+cross[key+'_from_turn_bp']
        assert np.allclose(legs[split],cross.loc[split,key+'_bp'])
    assert ((services.surprise>0)&(services.surprise_prices<0)).equals(services.case)
    fresh = [s.dropna().lt(0).mean() for s in [cross.silver_bp,services.loc[services.case,'m30_bp']]]
    assert tests['fresh']==('agree' if min(fresh)>.5 and all(np.isfinite(fresh)) else
                            'reverse' if max(fresh)<.5 and all(np.isfinite(fresh)) else 'mixed')
    paired = m.dropna(subset=['control'])
    assert paired.control.is_unique
    assert not set(pd.to_datetime(paired.control)).intersection(set(active.index))
    assert np.allclose(g.loc[pd.to_datetime(paired.control),'m30'],paired.control_bp)
    assert np.allclose(paired.case_bp,active.loc[paired.index,'m30'])
    assert (g.loc[pd.to_datetime(paired.control),'fed_action'].to_numpy()==paired.stage).all()
    assert tests['matched']==(sum(paired.case_bp<0)>sum(paired.control_bp<0))
    for stage, a in active.groupby('fed_action'):
        ctrl = beats[(beats.fed_action==stage)&~beats.case]
        distance = abs(a.headline.to_numpy()[:,None]-ctrl.headline.to_numpy())
        i,j = linear_sum_assignment(distance)
        pairs = paired[paired.stage==stage]
        assert len(pairs)==min(len(ctrl),len(a))
        assert np.isclose(distance[i,j].sum(),pairs.abs_distance.sum())
    frag = pd.read_csv(ROOT/'gold_fragility.csv')
    assert len(frag)==7 and frag.loc[0,['n','hits']].tolist()==[24,20]
    assert frag.loc[frag.test.eq('No other 10:00 US data'),'n'].item()==active.other_at_1000.isna().sum()
    today = read('today')
    assert today.sessions.tolist()==[50,200] and (today.index==pd.Timestamp('2026-12-29')).all()
    assert np.allclose((today.close/today['mean']-1)*100,today.pct_gap,atol=1e-5)
    print('Gold event denominators, dates, paths, controls, fresh tests, search and latest marks verified.')


if __name__=='__main__':
    check()
