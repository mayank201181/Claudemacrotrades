"""Publication checks, including an offline route with no raw market data.

Use --blind only against the original retained downloads. The independent
code is called in a separate interpreter and reads raw files directly.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys
import math

import numpy as np
import pandas as pd
from scipy.stats import false_discovery_control

HERE = Path(__file__).resolve().parent
ATOL = 2e-6


def close(x,y,tol=ATOL):
    np.testing.assert_allclose(x,y,atol=tol,rtol=tol,equal_nan=True)


def blind_check(root,events,coverage):
    doc = json.loads(subprocess.check_output([sys.executable,str(HERE/'independent.py')]))
    checks = []

    def add(pair, item, actual):
        ref = doc[pair][item]
        if type(ref) is int:
            assert actual == ref, (pair,item,actual,ref)
        checks.append(dict(pair=pair,measure=item,study=float(actual),independent=ref,
                           difference=float(actual-ref)))
    for pair, src, dst in [('NDX_N225','NDX','N225'),('GSPC_KS11','SPX','KOSPI')]:
        def panel(kind):
            ids = coverage.loc[(coverage['mode']=='NY') & (coverage.source==src) &
                               (coverage.target==dst) & coverage.kind.eq(kind),'pid']
            pid, = ids
            z = events.loc[events.pid.eq(pid)].dropna(subset=['side','day','gap']).copy()
            z = z.loc[z.side.ne(0)].set_index('receipt')
            for c in ['gap','day','after','after5']:
                z[c] *= z.side
            z['net'] = z.day-z.target_cost
            return z
        a = panel('daily')
        add(pair,'n',len(a))
        for f in ['gap','day','net']:
            add(pair,f,a[f].mean())
        v = a.dropna(subset=['after'])
        add(pair,'opening_fraction',v.gap.mean()/(v.gap+v.after).mean())
        add(pair,'n_positive',int(a.net.gt(0).sum()))
        add(pair,'n4',len(v))
        add(pair,'n5',int(a.after5.count()))
        add(pair,'post_open5',a.after5.mean())
        for name, mask in [('early',a.index<'2019-01-01'),('late',a.event>='2019-01-01')]:
            add(pair,'n_'+name,int(mask.sum()))
            add(pair,name+'_net',a.loc[mask,'net'].mean())
        if src == 'NDX':
            h = panel('hour')
            v = a.join(h[['day','gap','net']],how='inner',rsuffix='_h',validate='1:1')
            label = pair+'_10am'
            add(label,'n',len(v))
            for f in ['gap','day','net']:
                add(label,f,v[f].mean())
                add(label,'delayed_'+f,v[f+'_h'].mean())
            add(label,'first_hour',(v.day-v.day_h).mean())
    frame = pd.DataFrame(checks)
    frame.to_csv(root/'blind_reconciliation.csv',index=False,float_format='%.14g')
    print('Blind metrics',len(frame),'largest absolute difference',frame.difference.abs().max())
    assert frame.difference.abs().max() < 1.e-8


def verify_grades(t):
    assert t.test.is_unique and t.n.ge(1).all() and (t.n<=t.rows).all()
    for prefix in ['','to18_','from19_']:
        rows = t[prefix+'n'] >= 3
        assert rows.equals(t[prefix+'p'].notna())
        p = t.loc[rows,prefix+'p']
        close(2001*p,np.rint(2001*p),tol=2.e-6)
        assert p.between(1/2001-1.e-9,1).all()
        close(t.loc[rows,prefix+'q'],false_discovery_control(p.to_numpy(),method='bh'),tol=2.e-7)
        assert t.loc[~rows,prefix+'q'].isna().all()
        close(t[prefix+'gross']-t[prefix+'cost'],t[prefix+'net'])
        close(t[prefix+'paired_net']-t[prefix+'matched'],t[prefix+'edge'])
        assert t[prefix+'paired_hit'].dropna().between(0,1).all()
        assert t[prefix+'paired_net'].notna().equals(t[prefix+'matched_n'].gt(0))
        assert (t[prefix+'n']>=t[prefix+'matched_n']).all()
    assert (t.to18_n+t.from19_n<=t.n).all()
    assert t.loc[t.measure.isin(['open','close']),'cost'].eq(0).all()
    assert t.loc[~t.measure.isin(['open','close']),'cost'].gt(0).all()
    a = (t.n>=20)&(t.q<=.1)&(t.to18_q<=.1)
    b = (t.to18_n>=10)&(t.from19_n>=10)&(t.to18_net>0)&(t.from19_net>0)
    c = (t.matched_n>=10)&(2*t.matched_n>=t.n)&(t.edge>0)&(t.net>0)
    for x, name in [(a,'fdr'),(b,'both'),(c,'beats')]:
        assert (t[name]==x.astype(int)).all()
    n = a.astype(int)+b.astype(int)+c.astype(int)
    grade = np.select([t.gross<0,(t.n<10)|(t.net<=0),n==3,n==2],['D','C','A','B'],'C')
    assert (grade==t.grade).all()
    notes = t.loc[t.grade.isin(['C','D']),['looked_good','broke_it','still_for']]
    assert notes.notna().all().all() and notes.map(len).min().min()>0


def verify_payoffs(root, tests):
    d = pd.read_csv(root/'payoffs.csv')
    assert not d.duplicated(['test','sample']).any()
    assert (d.wins + d.losses <= d.n).all()
    close(d.wins / d.n, d.hit)
    close((d.wins*d.mean_win.fillna(0)+d.losses*d.mean_loss.fillna(0))/d.n,d.net)
    assert (np.diff(d[['p10','p25','median','p75','p90']].to_numpy(),axis=1)>=0).all()
    universe = tests.loc[tests.state.eq('all') & tests.kind.ne('pool') &
                         tests.measure.isin(['day','EU','NY'])].set_index('test')
    for t, p in [('all',''), ('to18','to18_'), ('from19','from19_')]:
        rows = d.loc[d['sample'].eq(t)].set_index('test')
        assert set(rows.index) == set(universe.index[universe[p+'n']>0])
        for col in ['n','gross','cost','net','hit']:
            close(rows[col],universe.loc[rows.index, p+col])


def verify_thin(root,tests):
    d = pd.read_csv(root/'thin.csv')
    e = tests.loc[tests.kind.ne('pool')].set_index('test')
    found = set(zip(d.test,d['sample']))
    assert len(found)==len(d)
    expected = set()
    for group, col in [('all','n'),('to18','to18_n'),('from19','from19_n')]:
        expected.update((key, group) for key in e.index[e[col].between(3,9)])
    assert found-{x for x in found if x[1]=='analogues'} == expected
    for row in d.itertuples():
        assert 3 <= row.n <= 9
        cols = ('source_dates','target_dates','through','shock_z','gross_z','cost_z','net_z')
        values = [getattr(row,field).split('|') for field in cols]
        assert all(len(v)==row.n for v in values) and len(set(values[0]))==row.n
        assert all(a<=b<=c for a,b,c in zip(*values[:3]))
        assert all(abs(float(z))>=2 for z in values[3])
        assert all(abs(float(g)-float(c)-float(n))<.00016 for g,c,n in zip(*values[4:]))
        wins = sum(float(v)>0 for v in values[-1])
        assert wins <= row.wins <= wins + sum(float(v)==0 for v in values[-1])
        k = min(row.wins,row.n-row.wins)
        p = min(1.,2*sum(math.comb(row.n,i) for i in range(k+1))/2**row.n)
        assert abs(p-row.p_fair_sign) < 1.e-6
    print('Thin samples',len(found),'event entries',d.n.sum())


def main(root,blind=False):
    csv = lambda name: pd.read_csv(root/name,low_memory=False)
    universe = csv('universe.csv')
    assert universe.market.is_unique and universe.base_name.sum()==56
    assert universe.loc[universe.base_name,'ohlc'].gt(0).sum()>=55
    inventory = csv('markets.csv').set_index(['market','kind'])
    for r in universe.itertuples():
        assert inventory.loc[(r.market,r.kind),'ohlc']==r.ohlc
    catalog = csv('coverage.csv')
    tests = csv('tests.csv')
    events = csv('events.csv.gz')
    assert catalog.pid.is_unique
    assert not set(['open','high','low','close','mark','level','price']) & set(events)
    assert not events.duplicated(['pid','event']).any() and not events.duplicated(['pid','receipt']).any()
    assert events.shock.abs().min()>=2
    assert (events['first']<=events.event).all() and (events.event<=events['last']).all()
    is_west = events.pid.isin(catalog.loc[catalog.direction.eq('west'),'pid'])
    assert (events.loc[is_west,'last']<=events.loc[is_west,'receipt']).all()
    assert (events.loc[~is_west,'last']<events.loc[~is_west,'receipt']).all()
    close(events.pred,events.x*events.beta)
    close(events.residual,events.gap-events.pred)
    z = events.dropna(subset=['gap','day','total'])
    close(z.gap+z.day,z.total)
    assert events.loc[events.hit0.eq(1),'first_cross'].eq(1).all()
    assert events.first_cross.dropna().isin([0,1,2]).all()
    holidays = csv('holiday_dates.csv.gz')
    assert len(holidays) == events.holiday.sum()
    assert not holidays.duplicated(['pid','source_date']).any()
    assert (holidays.dates.str.count(r'\|')+1 == holidays.sessions).all()
    pairs = csv('pairs.csv')
    assert len(pairs)==660 and not pairs.duplicated(['source','target','sample']).any()
    west = csv('west.csv')
    assert len(west)==72 and not west.duplicated(['source','target','mode']).any()
    assert len(csv('drop_classes.csv'))==tests.kind.eq('pool').sum()
    scores = csv('late.csv')
    close(scores.gap_z+scores.after_z,scores.five)
    close(scores.open_fraction+scores.late, np.ones(len(scores)))
    closed = csv('gap_pools.csv').dropna(subset=['hit5'])
    close(closed.target_first+closed.source_first+closed.still_open,np.ones(len(closed)))
    split = csv('source_clock.csv')
    close(split.to_next_open+split.remaining,split.full)
    fx = csv('fx_clock.csv')
    close(fx.ny17_z+fx.bridge,fx.gap_z)
    chk = csv('hour_pairs.csv')
    close(chk.first_hour+chk.remaining,chk.day)
    close(chk.day_net-chk.remaining_net,chk.first_hour)
    verify_grades(tests)
    verify_thin(root,tests)
    verify_payoffs(root,tests)
    today = json.loads((root/'today.json').read_bytes())
    assert len(today['sessions'])==5 and today['sessions'][-1]=='2026-12-24'
    for key, events_key in [('coverage','big_moves'),('daily_coverage','daily_crosscheck')]:
        expected = set()
        for g in today[key]:
            assert len(g['z'])==5 and len(g['missing'])==5-g['n']
            absent = {d for z, d in zip(g['z'],today['sessions']) if z is None}
            assert absent=={m['date'] for m in g['missing']}
            expected.update((g['source'],d) for z,d in zip(g['z'],today['sessions'])
                            if z is not None and abs(z)>=2)
        assert expected=={(g['source'],g['date']) for g in today[events_key]}
    assert all(len(g['targets'])==22 for g in today['big_moves']+today['daily_crosscheck'])
    if blind:
        blind_check(root,events,catalog)
    if (root/'blind_reconciliation.csv').exists():
        a = csv('blind_reconciliation.csv')
        assert len(a)>=5 and a.difference.abs().max()<1.e-8
        close(a.study-a.independent, a.difference, tol=1.e-10)
    if (root/'codex_research.json').exists():
        card = json.loads((root/'codex_research.json').read_bytes())
        assert set(card)==set('topic headline n base_rate caveat assets as_of grade why_rejected'.split())
        assert card['grade'] in 'ABCD' and 0<=card['base_rate']<=1
        assert len((root/'verdict.md').read_text().splitlines())<=200
        assert len(list(root.glob('*.png')))==3
        assert not csv('prior_research.csv').does_our_result_agree.str.contains('pending').any()
    print('Panels',len(catalog),'events',len(events),'tests',len(tests),'graded',tests.grade.value_counts().to_dict())
    print('Placebo families',*[int(tests[p+'p'].notna().sum()) for p in ('','to18_','from19_')])
    print('OK')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory',nargs='?',type=Path,default=HERE)
    p.add_argument('--blind',action='store_true',help='rerun independent.py against original downloads')
    args=p.parse_args()
    main(args.directory,args.blind)
