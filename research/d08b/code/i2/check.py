"""Offline arithmetic and clock audit of the shipped item 2 tables, stdlib only."""
import csv
import json
from math import isclose, sqrt
from pathlib import Path
from statistics import mean, median, stdev

HERE = Path(__file__).resolve().parent


def records(name):
    with (HERE/f'{name}.csv').open() as stream:
        return list(csv.DictReader(stream))


def equal(x, y):
    assert isclose(float(x), float(y), rel_tol=1e-9, abs_tol=1e-9), (x, y)


stats = {(r['variant'], r['group']):r for r in records('stats')}
tests = {r['variant']:r for r in records('variants')}
assert sum(bool(v['p_shuffled']) for v in tests.values()) == 27
assert tests['strict_1m_same_delivery']['n'] == '0'
seen = set()
for file, primary in [('events','rank_15'),('transfer','wide9_15'),('prior_ex_IDR','prior_ex_IDR_15')]:
    rows = records(file)
    usable = [r for r in rows if not r['skip_proxy']]
    turns = [r for r in usable if r['turn']=='True']
    assert len(turns) == (6 if file == 'prior_ex_IDR' else 21)
    assert all(r['skip_strict'] for r in rows)
    for r in usable:
        assert r['signal'] < r['entry'] < r['mark8'] <= r['exit']
        equal(sum(float(val) for k,val in r.items() if k.startswith('w_')), 0)
        equal(sum(float(val) for k,val in r.items() if k.startswith('contrib_')), r[primary])
        equal(-float(r[primary]), r['breakeven_forward_less_cost'])
    assert all(x['exit'] < y['signal'] for x,y in zip(turns,turns[1:]))
    for variant,t in tests.items():
        column = variant.removesuffix('_holdout')
        if column not in rows[0]:
            continue
        group = 'full' if column == variant else 'holdout'
        values = [float(r[column]) for r in turns if group == 'full' or r['set']==group]
        s = stats[column,group]
        equal(len(values), t['n'])
        equal(mean(values), t['observed'])
        equal(median(values), s['median'])
        equal(mean(values)*sqrt(len(values))/stdev(values), s['t'])
        equal(sum(x>0 for x in values), s['up'])
        equal(float(t['p_shuffled']), (1001-10*float(t['rank']))/1001)
        assert float(t['p_selected']) >= float(t['p_shuffled'])
        seen.add(variant)
assert len(seen) == 27
assert {int(r['max_simultaneous']) for r in records('support')} == {8,15,17}
clock = [r['weekday'] for r in records('clock') if r['joint']=='1']
assert [x for x in clock if x <= '2026-12-24'][-2:] == ['2026-12-22','2026-12-23']
assert clock[-1] == '2027-01-15'
assert json.loads((HERE/'summary.json').read_text())['n'] == int(tests['rank_15']['n'])
print('EM directional proxy verified offline, 27 tests and zero executable trades.')
