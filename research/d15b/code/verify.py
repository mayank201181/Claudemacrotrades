"""Read-only reconciliation of the D15b publication. Run after, never as input to, the tests."""
import argparse
from hashlib import sha256
from itertools import product
import json
from math import comb, isclose
from pathlib import Path
import re

import numpy as np
import pandas as pd

from grade import grade

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / '.cache'
REPORT = (ROOT / 'verdicts.md').read_text()
BRIEF = 'be85a06cc4d8ea1c181d33436eedd73fa457fe2872b363e38523c6d3b40a34b3'


def read(path, index=None):
    return pd.read_csv(ROOT / (path + '.csv'), index_col=index)


def check(cond, values, hits, n):
    x = values.loc[cond].dropna()
    assert (x.gt(0).sum(), len(x)) == (hits, n), (values.name, x.gt(0).sum(), len(x))
    return x


def path(low, close, high, cost):
    assert all(z.notna().all() for z in (low, close, high))
    assert (low <= np.minimum(close, -cost) + 2e-6).all()
    assert (high >= np.maximum(close, -cost) - 2e-6).all()


def publication():
    task = ROOT.parents[1] / 'astra_tasks/D15b_confirm_2026-12-29.md'
    assert sha256(task.read_bytes()).hexdigest() == BRIEF
    assert REPORT.split('## Joint result')[0].count('\n- **') == 9
    ordered = list(product('123', '1234567'))
    assert re.findall(r'^### ([123])\.([1-7]) ', REPORT, re.M) == ordered
    assert re.findall(r'!\[.*?\]\((.*?)\)', REPORT) == [
        'vix/year_end.png', 'yen/yen.svg', 'gold/gold.png']
    rows = []
    for line in (ROOT/'completeness.md').read_text().splitlines():
        if re.match(r'^\| [123] ', line):
            item, test, status, reason = (v.strip() for v in line.split('|')[1:-1])
            assert status in ('done', 'partial', 'not done') and reason
            rows.append((item[0], test[0]))
    assert rows == ordered
    for folder in (ROOT, ROOT/'code', ROOT/'rules'):
        for md in folder.glob('*.md'):
            for link in re.findall(r'\]\(([^)]+)\)', md.read_text()):
                if not link.startswith('https://'):
                    assert (md.parent/link.split('#')[0]).is_file(), (md, link)
    items = json.loads((ROOT/'codex_research.json').read_text())
    keys = 'topic headline n base_rate caveat assets as_of why_rejected grade'.split()
    assert [x['topic'] for x in items] == [1, 2, 3]
    assert all(set(x) == set(keys) and x['assets'] and x['as_of'] == '2026-12-28' for x in items)
    return items


def chance():
    joint = read('joint_chance', 'primary')
    assert list(joint.index) == ['VIX', 'yen', 'gold']
    assert list(joint.draws) == [200000, 20000, 20000]
    vix = read('vix/chance', 'asset')
    rest = read('vix/screen_search')
    assert rest.nondegenerate_cells.sum() == 4909 and len(read('vix/annual_search')) == 115
    for key, r in vix.iterrows():
        cap = min(1, r.annual_search_p + rest[key + '_bound'].sum())
        assert isclose(r.search_p, max(r.raw_exact, cap))
    payroll = read('payroll_chance', 'item')
    assert payroll.search_tests.eq(read('payroll_search').directional_tests.sum()).all()
    for r in payroll.itertuples():
        # Independent combinatorial check of the conditional payroll tails.
        yes, no = r.eligible_hits, r.eligible_n - r.eligible_hits
        numerator = sum(comb(yes, i)*comb(no, r.n-i) for i in range(r.hits, r.n+1))
        assert isclose(numerator / comb(yes+no, r.n), r.raw_exact)
    pooled = pd.concat([vix.loc[['VIX']], payroll])
    for key in ('n', 'hits', 'raw_p', 'raw_exact', 'search_p', 'draws'):
        np.testing.assert_allclose(pooled[key], joint[key])
    p = joint.search_p.sort_values()
    for i, name in enumerate(p.index):
        q = min(1, min(3*p.iloc[j]/(j+1) for j in range(i, 3)))
        assert isclose(q, joint.BH_q[name])
        assert (q <= .10) == joint.passes_10pct[name]
    return joint


def volatility(joint):
    c = read('vix/cases', 'year')
    assert list(c.index) == list(range(1990, 2026))
    assert (c.start.str[:4] == c.end.str[:4]).all()
    assert isclose(check(c.case == 1, c.VIX, 29, 36).median(), 1.13)
    a = read('vix/aligned', 'year')
    np.testing.assert_allclose(a.VIX, c.VIX)
    np.testing.assert_allclose(a.FRED, c.VIX)
    np.testing.assert_allclose(a.residual_pts, c.VIX - a.calendar_pts, atol=1e-7)
    assert a.holiday_pts.eq(0).all()
    votes = read('vix/cross_asset_summary', 'measure').loc[
        ['VXO', 'VSTOXX', 'VDAX', 'NikkeiVI', 'VXN', 'RVX'], 'median']
    assert votes.gt(0).sum() == 6
    m = read('vix/matches').dropna(subset=['ctrl_start'])
    assert (m.ctrl_range <= m.case_range).all() and (m.ctrl_ret5 <= m.case_ret5).all()
    assert (m.ctrl_end <= m.ctrl_start.str[:4].astype(int).map(c.start)).all()
    assert m.groupby(['measure','year']).size().eq(5).all()
    summary = read('vix/match_summary', 'asset')
    for key, frame in m.groupby('measure'):
        match = summary.loc[key]
        assert isclose(match.ctrl_rate, frame.ctrl_move.gt(0).mean(), abs_tol=1e-8)
        assert isclose(match.case_rate, frame.case_move.gt(0).mean(), abs_tol=1e-8)
    b = read('vix/basis')
    np.testing.assert_allclose(b.premium + b.gross - b.vix_move, b.end_basis, atol=1e-7)
    assert b[b.vix_move > 0].groupby('contract').covered.sum().to_dict() == {'Jan':11, 'Feb':15}
    f = read('vix/paths').dropna(subset=['net'])
    assert f.full_hl_days.eq(3).all() and f.roll.eq(0).all() and f.round_trip.eq(.10).all()
    for leg in ('s1_net','s2_net','s3_net'):
        path(f.worst_net, f[leg], f.best_net, .1)
    np.testing.assert_allclose(f.gross-f.round_trip, f.net, atol=1e-7)
    np.testing.assert_allclose(f.net, f.s3_net, atol=1e-7)
    for key, hits, med in [('Jan',9,-.040), ('Feb',10,-.075)]:
        net = check(f.contract.eq(key), f.net, hits, 22)
        assert isclose(net.median(), med) and 'VX · D' in REPORT
        assert grade(int(np.sign(net.median())), summary.loc[key].case_rate > summary.loc[key].ctrl_rate,
                     read('vix/chance','asset').loc[key].search_p, joint.loc['VIX'].BH_q) == 'D'
    return int(np.sign(np.sign(votes).sum())), summary.case_rate.VIX > summary.ctrl_rate.VIX


def payroll():
    y = read('yen/payrolls','date')
    g = read('gold/payrolls','date')
    assert len(y) == 239 and y.index.equals(g.index) and y.index.is_unique
    np.testing.assert_allclose(y.surprise, g.jobs)
    assert (y.case == (y.surprise.le(-50) & y.h1_bp.lt(0))).all()
    check(y.case, y.rest_bp, 26, 43)
    check(y.surprise.abs().lt(50) & y.h1_bp.lt(0), y.rest_bp, 17, 48)
    check(y.h1_bp.lt(0), y.rest_bp, 49, 107)
    case = y[y.case]
    for clock, minutes in [('now',450), ('delay',445)]:
        net = case[clock+'_net_pips']
        np.testing.assert_allclose((case.price_c0-case[clock+'_entry'])*100-1, net, atol=.00011)
        assert (case[clock+'_missing_min']+case[clock+'_n_min']).eq(minutes).all()
        path(case[clock+'_worst_pips'], net, case[clock+'_best_pips'], 1)
    assert case.delay_missing_min.eq(0).sum() == 12
    assert case.delay_net_pips.gt(0).sum() == 24 and isclose(case.delay_net_pips.sum(), 285.1)
    cross = read('yen/crosses')
    m1 = check(cross.h1_bp.lt(0) & cross.surprise.le(-50), cross.rest_bp, 63,97)
    o1 = check(cross.h1_bp.lt(0) & cross.surprise.abs().lt(50), cross.rest_bp, 82,157)
    check(g.jobs.le(-50), g.c2, 37,50)
    check(g.jobs.abs().lt(50), g.c2, 49,103)
    check(g.jobs.notna(), g.c2, 122,216)
    m2 = check(g.jobs.le(-50), g.gc_c2, 29,41)
    o2 = check(g.jobs.abs().lt(50), g.gc_c2, 40,86)
    usable = g[g.c2.notna()]
    assert usable[usable.jobs.le(-50)].path.eq('observed XAU M1').sum() == 45
    np.testing.assert_allclose(usable.c2-2, usable.exit_net_bp, atol=2e-6)
    path(usable.adverse_net_bp, usable.exit_net_bp, usable.favourable_net_bp, 2)
    for frame in (g, read('gold/cpi','date'), read('gold/earlier_payrolls','date')):
        for col in (k for k in frame if k.endswith('d2')):
            assert (frame[col].isna() | (frame[col].str[:4] == frame.index.str[:4])).all()
        for k in ('gc','si','GLD','SLV','GDX'):
            if k+'_c2' in frame:
                f = frame.dropna(subset=[k+'_c2'])
                assert f[k+'_c1'].notna().all()
                path(f[k+'_adverse_net_bp'], f[k+'_c2']-2, f[k+'_favourable_net_bp'], 2)
                if k in ('gc','si'):
                    assert f[k+'_fixed_roll_bp'].eq(0).all()
    active = read('gold/delivery_audit')
    filed = active[(active.status=='same delivery') & (active.basis=='filed cycle')]
    assert len(filed) == 142 and filed.roll_bp.eq(0).all()
    check(filed.group.eq('miss'), filed.c2_bp, 25,34)
    check(filed.group.eq('ordinary'), filed.c2_bp, 34,65)
    answers = []
    for m, o in ((m1,o1),(m2,o2)):
        answers.append(int(np.sign(m.gt(0).mean() - o.gt(0).mean())))
    return y,g,answers


def matches(frame, name, trend, move, ret, caliper, expected):
    forex = name == 'yen'
    m = read(name+'/matches', 'date')
    chosen = m['control_date' if forex else 'control']
    outcomes = frame[ret].dropna()
    pool = frame.loc[(frame.h1_bp.lt(0) & frame.surprise.gt(-50)) if forex
                     else frame.group.eq('ordinary')].dropna(subset=[trend, 'fed', ret])
    for date, control in chosen.items():
        r = frame.loc[date]
        key = move if forex or pd.notna(r[move]) else 'daily'
        valid = pool[pool.fed.eq(r.fed) & pool[trend].gt(0).eq(r[trend] > 0)]
        gaps = (valid[key]-r[key]).abs().dropna()
        if pd.isna(r[trend]) or date not in outcomes or gaps.empty or gaps.min() > caliper:
            assert pd.isna(control)
        else:
            assert control == gaps.idxmin(), (date, control, gaps.idxmin())
    used = chosen.dropna()
    treated = outcomes.loc[used.index].gt(0).sum()
    controls = outcomes.loc[used].gt(0).sum()
    assert (len(used), used.nunique(), treated, controls) == expected
    return treated > controls


def current():
    q = read('vix/close_28','symbol')
    old = read('vix/dec28','date')
    vix = q.loc['VIX']
    assert vix.close == old.at['2026-12-28','VIX']
    for symbol, key in [('VXF2027','Jan'), ('VXG2027','Feb')]:
        row = q.loc[symbol]
        earlier = old.loc[old.index < '2026-12-28', key+'_premium'].dropna()
        assert row.expiry == old.at['2026-12-28',key+'_expiry']
        assert isclose(row.premium, row.close - vix.close)
        assert len(earlier) == row.earlier_n and isclose(earlier.median(), row.earlier_median)
        assert earlier.lt(row.premium).sum() == row.earlier_below
        assert row.latest_ny > row.close_ny and f'{row.close:.4f}' in REPORT
    y = read('yen/today').iloc[0]
    g = read('gold/current').iloc[0]
    assert pd.Timestamp(y.release_sgt) == pd.Timestamp(g.release_sgt) == pd.Timestamp('2027-01-08 21:30+08:00')
    assert y.forecast_k - 50 == y.threshold_k == g.miss_boundary_k == g.survey_k - 50
    assert g.bar_volume > 0 and g.GCG27_daily_volume > 0 and isclose(g.close, g.GCG27_daily_close)
    for n in ('50','200'):
        assert isclose(100*(y.close/y['ma'+n]-1), y['vs_ma'+n+'_pct'], abs_tol=1e-6)
        assert isclose(100*(g.close/g['mean'+n]-1), g['gap'+n+'_pct'], abs_tol=1e-6)


def cached_inputs():
    count = 0
    for path, key in [('vix/inputs','key'), ('yen/sources','file'), ('gold/sources','name')]:
        for _, row in read(path).dropna(subset=['sha256']).iterrows():
            file = CACHE / path.split('/')[0] / row[key]
            if row[key] in ('VIX','MOVE','MOVE_named','SPX'):
                file = CACHE / 'vix/.cache/t03' / row[key]
            assert sha256(file.read_bytes()).hexdigest() == row.sha256, file
            count += 1
    assert read('vix/quotes_28').sha256.eq(sha256((CACHE/'vix/vivo_28.json').read_bytes()).hexdigest()).all()
    quotes = read('vix/close_28','symbol')
    for file, field, symbol in [('daily','close','VXF2027'), ('quotes','latest','VXF2027'), ('index','close','VIX')]:
        raw = CACHE/'vix'/('check_'+file+'.csv')
        assert sha256(raw.read_bytes()).hexdigest() == quotes.at[symbol,field+'_sha256']
    print('Source hashes checked (including VX and index snapshots)', count+4)
    # Check the quoted spread contribution where a switched strip loses its outgoing quote.
    for prefix, metal, dataset in [('gc','GOLD','payrolls'), ('gc','GOLD','cpi'), ('si','SILVER','payrolls')]:
        tape = pd.read_csv(CACHE / 'gold' / (metal+'.csv'), parse_dates=['DATETIME'])
        tape = tape.sort_values('DATETIME').set_index('DATETIME')
        eod = tape.groupby(tape.index.normalize()).tail(1).copy()
        eod.index = eod.index.normalize()
        events = read('gold/'+dataset)
        for _, row in events[events[prefix+'_switched'].eq(True) & events[prefix+'_c2'].isna()].iterrows():
            d0, d1, d2 = map(pd.Timestamp, (row.date, row[prefix+'_d1'], row[prefix+'_d2']))
            last = d1 if eod.at[d1,'PRICE_CONTRACT'] == row[prefix+'_entry_contract'] else d0
            assert eod.at[last,'FORWARD_CONTRACT'] == row[prefix+'_exit_active']
            spread = eod.at[last,'FORWARD']-eod.at[last,'PRICE']
            roll = 10000*spread/eod.at[d0,'PRICE']
            strip = 10000*(eod.at[d2,'PRICE']/eod.at[d0,'PRICE']-1)
            assert isclose(strip, row[prefix+'_strip_bp'], abs_tol=1e-6)
            if metal == 'GOLD' and dataset == 'payrolls':
                assert ' | '.join(f'{v:+.2f}' for v in (spread,strip,roll,strip-roll)) in REPORT
            else:
                assert f'{roll:+.2f}' in REPORT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', action='store_true', help='also check original receipts and roll spreads')
    args = parser.parse_args()
    items = publication()
    joint = chance()
    vix = volatility(joint)
    y,g,directions = payroll()
    fx = matches(y, 'yen', 'pre_ma200_pct', 'h1_bp', 'rest_bp', 25, (38,25,23,9))
    gc = matches(g, 'gold', 'ma200', 'h1', 'c2', 50, (44,30,33,20))
    for item, row, (direction, beat) in zip(items, joint.itertuples(),
            [vix, (directions[0],fx), (directions[1],gc)], strict=True):
        assert item['n'] == row.n and row.draws >= 10000
        assert grade(direction, beat, row.search_p, row.BH_q) == item['grade'] == 'C'
    current()
    if args.cache:
        cached_inputs()
    print('Verified publication, claims, matches, net paths, roll, selection, BH, grades and current marks.')


if __name__ == '__main__':
    main()
