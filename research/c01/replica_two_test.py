"""C01 replica TWO tests. Run with python replica_two_test.py.

All inputs are synthetic. Generated CSVs are confined to a temporary directory.
No study data, production estimates, network, or holdout execution required.
"""
import csv
import datetime as dt
import hashlib
import statistics
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import numpy as np
if __package__:
    from . import replica_two as rt
else:
    import replica_two as rt

def check_draws():
    rng = np.random.default_rng(18)

    def stream(*args):
        spec = '20261214|' + '|'.join(map(str, args))
        seed = int.from_bytes(hashlib.sha256(spec.encode()).digest()[:8], 'little')
        return np.random.Generator(np.random.PCG64(seed))
    for size in [1, 2, 62, 63, 64, 125, 126, 127, 188, 189, 190, 613, 1721]:
        label = rng.choice(['up', 'down', ''], size + 5)
        label[:size] = rng.choice(['up', 'down'], size)
        label[size:] = ''
        rng.shuffle(label)
        match = label == 'up'
        sig = rng.choice([-1, 0, 1], len(label), p=[0.1, 0.8, 0.1])
        data = rng.normal(0, 1, len(label))
        if not sig.any():
            sig[0] = 1
        base = data[sig != 0].mean()
        p = SimpleNamespace(name=('validation', 'FAKE', 5), side={'xx': sig}, controls={'xx': np.array([base])}, trades={'xx': data[None, :]})
        res = rt.ShiftLabels(p, 'toy', label).draw(p, 'xx', match)
        ids = np.flatnonzero(label != '')
        blocks = [label[ids][i:i + 63] for i in range(0, len(ids), 63)]
        perms = stream('A', *p.name, 'toy').permuted(np.tile(np.arange(len(blocks)), (1000, 1)), axis=1)
        for i, row in enumerate(perms):
            actual = np.concatenate([blocks[k] for k in row])
            fired = ids[(actual == 'up') & (sig[ids] != 0)]
            expected = data[fired].mean() - base if len(fired) else np.inf
            np.testing.assert_allclose(res[i], expected, atol=1e-12)
    print('direct A ok')
    for size in [1, 104, 1492]:
        label = rng.choice(['up', 'down', ''], size)
        label[0] = 'up'
        mask = label == 'up'
        side = {v: rng.choice([-1, 0, 1], size) for v in ['a', 'b', 'c', 'd']}
        for v in side:
            side[v][0] = 1
        side['z'] = np.ones(size)
        returns = {s: rng.normal(0, 1, size) for s in [-1, 1]}
        terc = rng.choice([1, 2, 3], size)
        p = SimpleNamespace(name=('validation', 'FAKE', 5), side=side, tercile=terc, net_r=returns)
        counts = {v: np.count_nonzero(side[v][mask]) for v in side}
        est = rt.match_entries(p, 'toy', 'up', mask, counts)
        actual = {v: np.zeros(1000) for v in side}
        for t in [1, 2, 3]:
            ids = np.flatnonzero((terc == t) & mask)
            perms = stream('B', *p.name, 'toy', 'up', t).permuted(np.tile(ids, (1000, 1)), axis=1)
            for v in side:
                nplus = np.count_nonzero(side[v][ids] == 1)
                nminus = np.count_nonzero(side[v][ids] == -1)
                for i, x in enumerate(perms):
                    actual[v][i] += returns[1][x[:nplus]].sum() + returns[-1][x[len(x) - nminus:]].sum()
        for v in side:
            np.testing.assert_allclose(est[v], actual[v] / counts[v], atol=1e-12)
    print('direct B ok')

def make_fixture(root):
    rng = np.random.default_rng(854)
    (root / 'bars').mkdir(exist_ok=True, parents=True)

    def write(file, keys, rows):
        with (root / (file + '.csv')).open('w', newline='') as f:
            w = csv.writer(f)
            w.writerow(keys.split())
            w.writerows(rows)

    def plus(t, n):
        return t + dt.timedelta(days=n)

    def ts(x, h=20):
        return str(x) + 'T' + str(h).zfill(2) + ':00:00Z'
    d = dt.date(2006, 1, 1)
    days = [plus(d, i) for i in range(4300) if plus(d, i).weekday() < 5 and (not 2000 <= i < 2017)]
    assets = ['AAAAAA', 'AAABBB', 'BBBCCC', 'CCCDDD']
    write('inventory', 'asset asset_class has_cot cost_quote fallback_atr', [(a, 'FX', int(i < 3), 0.2 if i == 0 else '', 0.04) for i, a in enumerate(assets)])
    for i, a in enumerate(assets[:-1]):
        n = len(days)
        x = rng.normal(0, 0.85, n).cumsum() + 40
        op = x + rng.normal(0, 0.2, n)
        hi = np.maximum(x, op) + 0.5
        lo = np.minimum(x, op) - 0.5
        write('bars/' + a, 'date open high low close cut_utc', [(z, op[j], hi[j], lo[j], x[j], ts(z, 19 + i)) for j, z in enumerate(days) if i != 2 or j % 2])
    for name in ['growth_us', 'growth_oecd', 'inflation', 'fed']:
        write(name, 'reference release available_utc value', [(z.replace(day=1), plus(z, 45), ts(plus(z, 45)), rng.choice([-1, 0, 1])) for z in days[::22]])
    for name in ['VIX', 'DXY']:
        write(name, 'date close available_utc', [(z, rng.normal(), ts(z, 21)) for z in days])
    write('rates', 'currency available_utc rate', [(code, ts(z), rng.choice([1, 2, 3, ''])) for z in days[::17] for code in ['AAA', 'BBB', 'CCC']])
    first_fri = dt.date(2006, 1, 6)
    weeks = [plus(first_fri, j * 7) for j in range(602)]
    write('positions', 'asset report_date release_date week_end net orientation', [(a, plus(z, -3), z, z, rng.integers(-15, 15), -1) for a in assets[:3] for z in weeks])
    variants = 'M0 M1 M2 ts21 ts63 ts252 rev5 carry follow fade'.split()
    regimes = [('all', 'all'), ('quad_us', 'up_down'), ('quad_oecd', 'up_up'), ('growth_us', 'down'), ('vix', 'below'), ('fed', 'hold'), ('dollar', 'up'), ('inflation', 'down')]
    query = [('|'.join(map(str, (a, v, h, r, b))), a, 'FX', 'test', v, h, r, b) for a in assets + ['@FX'] for v in variants for h in [5, 60] for r, b in regimes]
    write('keys', 'cell asset asset_class family variant h regime bucket', query)
    for split in ('is', 'validation'):
        rt.run(root, root / 'keys.csv', split, root / (split + '.csv'))
        res = {r['cell']: r for r in rt.read(root / (split + '.csv'))}
        assert len(res) == len(query)
        assert max((int(r['members']) for r in res.values())) == 3
        for cell, x in res.items():
            assert 0 <= int(x['n'])
            assert len(x) == 20
            if x['n'] == '0':
                assert x['members'] == '0'
                assert x['ev_net'] == ''
            else:
                assert 0 <= float(x['pct_a']) <= 100 and 0 <= float(x['pct_b']) <= 100
                if cell.endswith('|all|all'):
                    assert float(x['pct_a']) == 50
                    assert float(x['delta_atr']) == 0
                if cell.startswith('@'):
                    parts = [res[cell.replace('@FX', a)] for a in assets if res[cell.replace('@FX', a)]['n'] != '0']
                    assert len(parts) == int(x['members'])
                    assert sum((int(r['n']) for r in parts)) == int(x['n'])
                    for f in ['atr_mean', 'unit_mean', 'ev_net', 'ev_gross', 'delta_ev', 'delta_atr', 'delta_unit', 'atr_hit', 'unit_hit']:
                        assert abs(np.mean([float(r[f]) for r in parts]) - float(x[f])) < 1e-09
        print('Synthetic ' + split, 'measured', sum((1 for x in res.values() if x['n'] != '0')), 'of', len(query))

def check_scalar(root):
    variants = {'ts21', 'ts63', 'ts252', 'rev5', 'M0', 'M1', 'M2'}

    def num(s):
        return float(s) if s else math.nan

    def sign(x):
        return int(x > 0) - int(x < 0)

    def cmp(x, y):
        return 0 if abs(x - y) <= 1e-12 * max(1, abs(x), abs(y)) else sign(x - y)

    def dtm(s):
        return dt.date.fromisoformat(s)
    stats = {}
    for record in list(rt.read(root / 'inventory.csv'))[:3]:
        asset = record['asset']
        rows = list(rt.read(root / 'bars' / (asset + '.csv')))
        days = [dtm(r['date']) for r in rows]
        op, hi, lo, cl = ([num(r[x]) for r in rows] for x in ('open', 'high', 'low', 'close'))
        atr = {}
        tr = []
        groups = {}
        side = {v: {} for v in variants}
        for i, z in enumerate(days):
            if i == 0 or (z - days[i - 1]).days > 7:
                head = i
                tr = [hi[i] - lo[i]]
            else:
                tr.append(max(hi[i], cl[i - 1]) - min(lo[i], cl[i - 1]))
            if len(tr) < 20:
                continue
            atr[i] = statistics.mean(tr) if len(tr) == 20 else (atr[i - 1] * 19 + tr[-1]) / 20
            if len(tr) < 269:
                continue
            sample = [atr[k] for k in range(i - 249, i + 1)]
            low = sum((1 for r in sample if r < atr[i]))
            equal = sum((1 for r in sample if r == atr[i]))
            rank = (low + (1 + equal) / 2) / 250
            groups[i] = 1 + (rank > 1 / 3) + (rank > 2 / 3)
            for k in (21, 63, 252):
                side['ts' + str(k)][i] = sign(cl[i] - cl[i - k])
            side['rev5'][i] = sign(cl[i - 5] - cl[i])
            m = statistics.mean(cl[i - 4:i + 1])
            trend = cmp(m, statistics.mean(cl[i - 34:i + 1]))
            state = 0 if cmp(cl[i], m) * trend >= 0 else 2 if trend == 1 and cl[i] < min(lo[i - 5:i]) or (trend == -1 and cl[i] > max(hi[i - 5:i])) else 1
            for j in range(3):
                side['M' + str(j)][i] = trend if j == state else 0
        info = rt.Information(root, variants, {'all'})
        tape = rt.Tape(root, record, 'validation', variants, info)
        for i, group in groups.items():
            assert group == tape.tercile[i]
            assert abs(atr[i] - tape.atr[i]) < 1e-12
            for v in variants:
                assert side[v][i] == tape.signals[v][i]
        for h in (5, 60):
            trades = []
            for i in groups:
                if i + h >= len(days):
                    continue
                if any(((days[j] - days[j - 1]).days > 7 for j in range(i + 1, i + h + 1))):
                    continue
                if days[i].year <= 2014 and days[i + h].year > 2014:
                    continue
                trades.append(i)
            for split in ('is', 'validation'):
                indices = [i for i in trades if (days[i].year <= 2014) == (split == 'is')]
                panel = rt.Outcomes(tape, split, h, variants)
                assert np.array_equal(indices, tape.eligible(split, h))
                for v in variants:
                    m = 1
                    if v[0] == 'M':
                        gross = [side[v][i] * (cl[i + h] - op[i + 1]) / atr[i] for i in trades if days[i].year <= 2014 and side[v][i]]
                        m = -1 if sum(gross) < 0 else 1 if gross else 0
                    for idx, i in enumerate(indices):
                        s = side[v][i] * m
                        assert s == panel.side[v][idx]
                        if not s:
                            continue
                        o = op[i + 1]
                        cost = num(record['cost_quote']) if record['cost_quote'] else num(record['fallback_atr']) * atr[i]
                        x = s * (cl[i + h] - o) - cost
                        for j in range(i + 1, i + h + 1):
                            ret = s * (cl[j] - o) / (1.5 * atr[i])
                            if ret <= -1:
                                break
                        stats['all'] = stats.get('all', 0) + 1
                        stats['stops'] = stats.get('stops', 0) + int(j < i + h)
                        expected = [x / atr[i], 100 * x / abs(o), ret, ret - cost / (1.5 * atr[i])]
                        assert max((abs(a - b) for a, b in zip(panel.trades[v][:, idx], expected))) < 1e-09
    print('scalar comparisons passed', stats)

def check_boundaries(root):

    def d(t):
        return rt.day(t)

    def u(t):
        return rt.instant(t)
    D = rt.US_DAY
    a = d('2014-02-01')
    events = [(a * D + 55, a, 5), ((a + 7) * D, a + 7, np.nan), ((a + 8) * D, a + 8, 9)]
    b = np.array([a, a, a + 7, a + 8, a + 15, a + 16])
    c = b * D + np.array([54, 55, 0, 0, 0, 0])
    np.testing.assert_equal(rt.align(events, b, c, 7), [np.nan, 5, np.nan, 9, 9, np.nan])
    first = d('2008-01-04')
    last = first + 7 * 155
    info = rt.Information(root, set(), set())
    info.reports['FAKE'] = [(first + 7 * j, first + 7 * j - 3, first + 7 * j, j) for j in range(156)]
    ds = np.array([last, last + 1, last + 1, last + 11, last + 12])
    cuts = ds * D + np.array([8000, -1, 0, 0, 0])
    signal = info.positioning('FAKE', ds, cuts)
    z = (155 - np.mean(np.arange(156))) / np.std(np.arange(156), ddof=1)
    np.testing.assert_allclose(signal, [np.nan, np.nan, z, z, np.nan])
    info.reports['FAKE'].pop(73)
    assert not np.isfinite(info.positioning('FAKE', ds, cuts)).any()
    n = 660
    hi, lo, cl = (np.full(n, 2.0), np.full(n, 1.0), np.full(n, 1.5))
    hi[301] = np.nan
    a, g = rt.volatility(hi, lo, cl)
    assert [g[x] for x in (267, 268, 300, 301, 569, 570)] == [0, 2, 2, 0, 0, 2]
    assert all((g[i] == 2 for i in range(570, n)))
    j = rt.compare_sma(np.array([1.0, 2.0, 3.0, 4.0]), np.array([1 - 5e-13, 2 + 1e-12, 3 + 5e-12, 4 - 2e-11]))
    assert list(j) == [0, 0, -1, 1]
    assert u('2014-01-01T00:30:00-05:00') == u('2014-01-01T05:30:00Z')
    print('availability, expiry, gaps, SMA tolerance, UTC, flat ATR boundary tests passed')

def test_replica_two():
    check_draws()
    with TemporaryDirectory(prefix='c01-toy-') as scratch:
        fixture = Path(scratch)
        make_fixture(fixture)
        check_scalar(fixture)
        check_boundaries(fixture)
if __name__ == '__main__':
    test_replica_two()
