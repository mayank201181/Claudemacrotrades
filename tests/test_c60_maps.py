"""Small hand calculations and the optional publication boundary."""
from copy import deepcopy
from datetime import date, timedelta
import hashlib
import math
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from vol import daily, dtcc, engine, maps, maps_audit

D1, D2, D3 = '2026-12-22', '2026-12-23', '2026-12-24'
FRI, MON, TUE = '2026-12-18', '2026-12-21', '2026-12-29'
AS_OF = '2026-12-28'
BUILD = 'a' * 20


def mark(day, t, v, s='EURUSD', **kw):
    return dict(dict(symbol=s, date=day, available_date=str(date.fromisoformat(day)+timedelta(days=1)),
                     tenor=t, iv=v, n=6, n_forward=4, pool_sessions=1), **kw)


def meta(*symbols):
    return [dict(symbol=s, asset_class='fx') for s in symbols]


def panel(root, *symbols):
    return maps.Panel(root, meta(*(symbols or ('EURUSD',))), AS_OF)


def frame(closes, dates=None):
    return pd.DataFrame(dict(close=closes, high=np.array(closes)+1, low=np.array(closes)-1),
                        index=pd.to_datetime(dates) if dates else pd.bdate_range(end=D3, periods=len(closes)))


def write(root, s, f):
    (root/'ohlc').mkdir(exist_ok=True)
    f.to_csv(root/'ohlc'/f'{s}.csv', index_label='date')


def test_midrank_calendar_edges_ties_and_future():
    dates = [engine.day(d) for d in ['2024-12-24','2025-12-23','2025-12-24', D1, D2, D3, AS_OF]]
    out = maps.ranks(2, dates, [7, 7, 1, 2, 3, 0, 0], engine.day(D3))
    assert out['1Y'] == dict(value=2, p=50., n=3, first='2025-12-24')
    assert out['2Y'] == dict(value=2, p=30., n=5, first='2024-12-24')
    assert not maps.ranks(2, dates, [2]*7, dates[0])


def test_watch_strict_score_and_ranking():
    points = [dict(pair=k, **maps.score(x, y)) for k,x,y in
              [('A', 49, 49), ('B', 0, 50), ('C', 90, 100), ('D', 10, 0), ('E', 51, 1)]]
    assert [p['pair'] for p in sorted(points, key=maps.order)] == list('CDABE')
    assert maps.score(10, 20) == {'watch': 'Buy watch', 'score': 70}
    assert maps.score(95, 100) == {'watch': 'Sell watch', 'score': -95}
    assert maps.score(50, 50)['watch'] == 'Mixed'


def test_gamma_entry_anchor_flat_and_last_extreme(tmp_path):
    f = frame([100,100,100,100,100,100,100])
    f.iloc[2, 1] = 110
    f.iloc[4:6, 2] = 97
    write(tmp_path, 'EURUSD', f)
    series = [mark(D2, 5, 12), mark(D3, 5, 10)]
    view = panel(tmp_path).view('gamma', (5,), maps.books(series, AS_OF, AS_OF), {}, False)
    r, = view['1Y']['rows']
    e = r['extra']
    premium = 10*math.sqrt(5/252)*math.sqrt(2/math.pi)
    assert e['range'] == 13 and e['premium'] == pytest.approx(premium)
    assert r['y']['value'] == pytest.approx(premium/13)
    assert e['high_date'] == '2026-12-18' and e['high_out'] == AS_OF  # Christmas
    assert e['low_date'] == D2 and e['low_out'] == '2026-12-31'
    assert e['flat']['value'] == pytest.approx(premium/4)
    assert e['flat']['n'] == 2 and e['flat']['p'] == 100
    assert r['age'] == 4 and r['flags'] and r['date'] == D3
    # The anchor is a close only. A bar that closed at the extreme
    # survives for one extra session as the next anchor.
    f.iloc[2, 0] = 110
    e = maps.gamma_panel(f, D3, 5, 10, [engine.day(D3)], [premium/13])['1Y']
    assert e['high_out'] == '2026-12-29'
    assert e['flat']['value'] == pytest.approx(premium/(100*13/110))


def test_gamma_no_range_or_prior(tmp_path):
    f = frame([100]*8)
    f.iloc[-2, 1] = np.nan
    write(tmp_path, 'EURUSD', f)
    with pytest.raises(maps.Unavailable, match='range'):
        panel(tmp_path).values('gamma', 'EURUSD', (5,), D3, [10])
    v = panel(tmp_path).view('vega', (126, 63),
                             maps.books([mark(D3, t, 10) for t in (126, 63)], AS_OF, AS_OF), {}, False)
    assert 'No earlier' in v['1Y']['missing'][0]['reason']


def test_vega_same_date_no_carry_or_late_reports(tmp_path):
    rows = [mark(D1, 63, 10), mark(D1, 126, 9), mark(D2, 63, 8), mark(D2, 126, 10),
            mark(D3, 63, 50), mark(D3, 126, 1, available_date=AS_OF), mark('2027-01-02', 63, 5)]
    p = panel(tmp_path)
    b = maps.books(rows, AS_OF, AS_OF)
    row, = p.view('vega', (126, 63), b, {}, False)['1Y']['rows']
    assert row['date'] == D2 and row['x']['value'] == 10 and row['y']['value'] == 1.25
    assert row['score'] == -100 and row['x']['n'] == 1
    b = maps.books([rows[0], rows[3]], AS_OF, AS_OF)
    assert 'common IV date' in p.view('vega', (126, 63), b, {}, False)['1Y']['missing'][0]['reason']
    assert '2Y' in p.view('vega', (504,63), b, {}, False)['1Y']['missing'][0]['reason']


@pytest.mark.parametrize('label', maps.SPECS['fva'])
def test_fva_structure_and_length_denominator(tmp_path, label):
    terms = maps.SPECS['fva'][label]
    x,y,_ = panel(tmp_path).values('fva','EURUSD',terms,D3,[10,12,8])
    if label == '2M1M':
        assert x == math.sqrt(232) and y == x/8
    else:
        assert x == math.sqrt(188) and y == x/10
    assert maps.forward_vol(1, 4, 10, 5) == 0


def test_latest_negative_not_replaced_and_invalid_history_skipped(tmp_path):
    r = [mark(d,t,v) for d, level in [(D1,9),(D2,8),(D3,2)] for t,v in [(21,10),(42,level)]]
    p = panel(tmp_path)
    bad = p.view('fva', (21,42), maps.books(r, AS_OF, AS_OF), {}, False)
    assert not bad['1Y']['rows'] and 'Negative forward variance' in bad['1Y']['missing'][0]['reason']
    r.extend([mark(AS_OF, 21, 9),mark(AS_OF, 42, 10)])
    good = p.view('fva', (21,42), maps.books(r, AS_OF, '2026-12-29'), {}, False)
    assert good['1Y']['rows'][0]['x']['n'] == 2


def test_correlation_orientation_joint_closes_and_triangle(tmp_path):
    # Aligned log changes are opposite in market quotation and identical in USD per foreign.
    write(tmp_path, 'EURUSD', frame([100, 200, 77, 100], ['2026-12-21', D1, D2, D3]))
    write(tmp_path, 'USDJPY', frame([100, 50, 100], ['2026-12-21', D1, D3]))
    p = panel(tmp_path, 'EURUSD','USDJPY','EURJPY')
    x,y,e = p.values('correlation','EURJPY',(2,),D3,[5,3,4])
    assert x == 0 and y == pytest.approx(-1) and e['realised'] == 1
    assert maps.implied_correlation(1,3,4) == 1
    assert maps.implied_correlation(7,3,4) == -1
    for cross in (.1, 8):
        with pytest.raises(maps.Unavailable, match='outside'):
            p.values('correlation','EURJPY',(2,),D3,[cross,3,4])
    b = maps.books([mark(d,63,8,s) for d,s in [(D1,'EURUSD'),(D1,'EURJPY'),(D2,'USDJPY')]],AS_OF,AS_OF)
    out = p.view('correlation',(63,),b,{},False)['1Y']
    assert out['missing'] == [dict(pair='EURJPY', reason='No common IV date')]
    p.meta['USDJPY']['fx_coverage'] = dict(h10_ranges=[[D1,D1]])
    with pytest.raises(maps.Unavailable, match='common USD closes'):
        p.realised('EURUSD', 'USDJPY', D3, 2)


def test_spread_uses_annualised_log_return_rms_no_demeaning(tmp_path):
    write(tmp_path, 'EURUSD', frame([100,101,102.01,500], [D1,D2,D3,AS_OF]))
    p = panel(tmp_path)
    x,y,e = p.values('spread','EURUSD',(2,),D3,[12])
    assert x == 12 and e['rv'] == pytest.approx(math.log(1.01)*100*math.sqrt(252))
    assert y == pytest.approx(12-e['rv'])
    p = panel(tmp_path)
    p.meta['EURUSD']['fx_coverage'] = dict(h10_ranges=[[D1,D1]])
    with pytest.raises(maps.Unavailable):
        p.values('spread','EURUSD',(2,),D3,[12])


def test_forward_replay_same_date_not_pooled_and_no_future(tmp_path):
    quotes, tape = {}, {}
    for d, forward, spot in [(D1,9,5),(D2,8,12),(D3,20,30)]:
        tape[d] = [[v, days, 0, flag] for days in (90,180) for v,flag in
                   [(forward,1)]*3 + [(spot,0)]*4]
        group = {('USDJPY',t):[v for v in tape[d] if dtcc.BY_DTE[v[1]] == t] for t in (63,126)}
        for r in dtcc.quote_rows(d, {d:group}):
            quotes['USDJPY',r['tenor'],d] = r
    mix = SimpleNamespace(quotes=quotes, partial={D3}, day=lambda d: ({'USDJPY':tape[d]}, []))
    pure = list(maps.forward_rows(mix))
    assert len(pure) == 4 and all(r['n'] == r['n_forward'] == 3 for r in pure)
    doc = maps.build(tmp_path, meta('USDJPY'), list(quotes.values()), D2,D3,BUILD,mix=mix)
    row, = doc['maps']['vega']['6M']['1Y']['rows']
    assert row['carry'] and row['basis'] == 'forward' and row['x']['value'] == 8
    assert row['comparison']['x']['value'] == 12 and row['comparison']['score'] != row['score']
    quotes['USDJPY',63,D2]['iv'] = 99
    assert len(list(maps.forward_rows(mix))) == 3


def test_optional_audited_file_isolated_and_rejects_raw(tmp_path, monkeypatch):
    stage = tmp_path/'out'
    index = dict(build_id=BUILD, as_of=AS_OF, universe=meta('EURUSD'))
    engine.dump(stage/'vol.json', index)
    original = (stage/'vol.json').read_bytes()
    rows = [mark(d,t,10) for d in [D1,D2] for t in [63,126]]
    args = (stage,tmp_path,index['universe'],rows,AS_OF,None)
    daily.optional_maps(*args)
    path = stage/'maps.json'
    doc = maps_audit.report(path, index)
    for bad in ({'price': 123}, {'extra': {'tape':[1]}}, {'date':'2027-01-01'}, {'score':123}):
        copy = deepcopy(doc)
        copy['maps']['vega']['6M']['1Y']['rows'][0].update(bad)
        monkeypatch.setattr(maps, 'build', lambda *a,**kw: copy)
        daily.optional_maps(*args)
        assert not path.exists()
    monkeypatch.setattr(maps, 'build', lambda *a,**kw: 1/0)
    daily.optional_maps(*args)
    assert not path.exists() and (stage/'vol.json').read_bytes() == original


def test_all_five_maps_round_trip_through_public_guard(tmp_path):
    symbols = ['EURUSD','USDJPY','EURJPY']
    index = dict(build_id=BUILD, as_of=AS_OF, universe=meta(*symbols))
    rows = []
    for i,s in enumerate(symbols):
        write(tmp_path,s,frame(100+np.sin(np.arange(300)+i)))
        for d in [D1,D2,D3]:
            for t in engine.TENORS:
                rows.append(mark(d,t,7+i,s))
    doc = maps.build(tmp_path,index['universe'],rows,AS_OF,AS_OF,BUILD)
    path = tmp_path/'maps.json'
    engine.dump(path,doc)
    # Exact bytes for this synthetic five-map fixture on pre-C61 main (7fb6334).
    assert hashlib.sha256(path.read_bytes()).hexdigest() == (
        '29afe83f1d54cc2107fd8677366c88e2ebc9ddcff8e4addc55094585ad760c0a')
    results = maps_audit.report(path,index)
    for kind, terms in results['maps'].items():
        for term, group in terms.items():
            for look in maps.LOOKS:
                count = 1 if kind == 'correlation' else 0 if term == '2Y' else 3
                assert len(group[look]['rows']) == count
    assert not any(k in path.read_text() for k in ['"close":','"raw":','"atm":','"spot":'])


def test_pure_and_mixed_flags_do_not_drop_thin_points():
    inputs = [dict(n=5,forward=3,pool=1)]
    assert maps.flags(inputs,0,20,[],False) == []
    assert len(maps.flags([dict(n=4,forward=2,pool=3)],1,19,['off its own curve'],False)) == 6
    assert maps.flags(inputs,0,20,[],True) == ['Partial history']


def test_iv_newer_than_spot_uses_last_complete_tuple(tmp_path):
    write(tmp_path, 'EURUSD', frame([100,101,100,102,101,104,100]))
    book = maps.books([mark(D2,5,8),mark(D3,5,9),mark(AS_OF,5,30)], AS_OF, '2026-12-29')
    row, = panel(tmp_path).view('gamma',(5,),book,{},False)['1Y']['rows']
    assert row['date'] == D3 and row['age'] == 4
    assert row['x']['value'] == 9 and row['x']['n'] == 1 and row['flags']


def smoothed(rows):
    return maps.five_session_book(maps.books(rows, TUE, '2026-12-30'))


def test_fx_sessions_edges_three_quotes_no_pools_late_or_closed_days():
    assert maps.fx_window(AS_OF) == (MON, D1, D2, D3, AS_OF)
    assert maps.fx_window('2027-01-04') == (AS_OF, TUE, '2026-12-30', '2026-12-31', '2027-01-04')
    rows = [mark(FRI, 21, 100), mark(D1, 21, 90, available_date=D3), mark(D2, 21, 8),
            mark(D3, 21, 70, pool_sessions=3), mark('2026-12-25', 21, 60),
            mark('2026-12-26', 21, 50), mark(AS_OF, 21, 9, n=3, n_forward=2)]
    key = 'EURUSD', 21
    assert AS_OF not in smoothed(rows)[key]  # two quotes, Friday is one session too old
    rows.append(mark(MON, 21, 11, n=20))
    result = smoothed(rows)[key]
    assert maps.leg_input(*key, result[AS_OF]) == dict(
        symbol='EURUSD', tenor='1M', iv=9, days=3, first=MON, last=AS_OF, last_iv=9,
        prints=29, n=3, forward=2, pool=1)
    assert '2026-12-25' not in result and '2026-12-26' not in result


def test_median_outlier_even_window_and_no_lookahead():
    rows = [mark(d, 21, v) for d, v in zip([MON, D1, D2, D3, AS_OF, TUE], [7, 8, 199, 9, 9, 12])]
    key = 'EURUSD', 21
    before = smoothed(rows)[key]
    assert [before[d]['iv'] for d in [D2, D3, AS_OF, TUE]] == [8, 8.5, 9, 9]
    rows[2]['iv'] = 9
    assert smoothed(rows)[key][AS_OF]['iv'] == 9
    for i in range(1, len(rows)):
        altered = deepcopy(rows)
        altered[i]['iv'] = 300
        assert {d: r for d, r in smoothed(altered)[key].items() if d < rows[i]['date']} == smoothed(rows[:i])[key]


def test_two_leg_windows_require_one_fresh_leg_and_prior_medians(tmp_path):
    rows = [mark(d, 126, v) for d, v in [(FRI, 6), (MON, 8), (D2, 10), (AS_OF, 12)]]
    rows += [mark(d, 63, v) for d, v in [(D1, 7), (D2, 8), (D3, 11)]]
    rows += [mark(TUE, 21, 9)]  # an unrelated tenor cannot advance this tuple
    p = panel(tmp_path)
    b = smoothed(rows)
    r, = p.view('vega', (126, 63), b, {}, False)['1Y']['rows']
    assert r['date'] == AS_OF and r['x'] == dict(value=10, p=100, n=1, first=D3)
    assert r['y']['value'] == 1.25
    assert [(i['days'], i['first'], i['last'], i['last_iv']) for i in r['inputs']] == [
        (3, MON, AS_OF, 12), (3, D1, D3, 11)]
    # The 3M alone cannot roll to Monday even though it still has three quotes.
    write(tmp_path, 'EURUSD', frame(100+np.sin(np.arange(300))))
    with pytest.raises(maps.Unavailable, match='common IV date'):
        p.series('spread', 'EURUSD', (63,), b, required=AS_OF)
    rows.extend([mark(D1, 126, 9), mark(D3, 126, 11)])
    with pytest.raises(maps.Unavailable, match='common IV date'):
        p.series('vega', 'EURUSD', (126, 63), smoothed(rows), required=TUE)


def test_forward_and_mixed_medians_rank_separately(tmp_path):
    quotes, tape = {}, {}
    for d, fwd, spot in zip([FRI, MON, D1, D2, D3, AS_OF], [8, 10, 9, 10, 80, 2], [6, 7, 9, 6, 7, 2]):
        tape[d] = [[v, days, 0, flag] for days in (90, 180)
                   for v, flag in [(fwd, 1)]*3 + [(spot, 0)]*4]
        group = {('USDJPY', t): [v for v in tape[d] if dtcc.BY_DTE[v[1]] == t] for t in (63, 126)}
        for r in dtcc.quote_rows(d, {d: group}):
            quotes['USDJPY', r['tenor'], d] = r
    mix = SimpleNamespace(quotes=quotes, partial={AS_OF}, day=lambda d: ({'USDJPY': tape[d]}, []))
    doc = maps.build(tmp_path, meta('USDJPY'), list(quotes.values()), AS_OF, TUE, BUILD, mix=mix, five_day=True)
    r, = doc['maps']['vega']['6M']['1Y']['rows']
    assert r['date'] == D3 and r['basis'] == 'forward'
    assert r['x'] == dict(value=10, p=100, n=2, first=D1)
    assert r['comparison']['x'] == dict(value=7, p=75, n=2, first=D1)
    assert r['inputs'][0]['prints'] == 15 and r['inputs'][0]['last_iv'] == 80


def test_five_day_file_audit_and_independent_failures(tmp_path, monkeypatch):
    stage = tmp_path/'out'
    index = dict(build_id=BUILD, as_of=AS_OF, universe=meta('EURUSD'))
    engine.dump(stage/'vol.json', index)
    rows = [mark(d, t, 10) for d in [MON, D1, D2, D3, AS_OF] for t in (63, 126)]
    args = stage, tmp_path, index['universe'], rows, TUE, None
    daily.optional_maps(*args)
    core, one, five = [stage/name for name in ('vol.json', 'maps.json', 'maps5.json')]
    original = {path: path.read_bytes() for path in (core, one, five)}
    doc = maps_audit.report(five, index)
    for bad in [dict(days=2), dict(days=6), dict(first=FRI), dict(last=TUE), dict(prints=17),
                dict(last_iv=0), dict(pool=3), dict(tape=[1])]:
        forged = deepcopy(doc)
        forged['maps']['vega']['6M']['1Y']['rows'][0]['inputs'][0].update(bad)
        engine.dump(five, forged)
        with pytest.raises(ValueError):
            maps_audit.report(five, index)
    for leg in doc['maps']['vega']['6M']['1Y']['rows'][0]['inputs']:
        leg.update(days=4, last=D3)
    engine.dump(five, doc)
    with pytest.raises(ValueError, match='no fresh'):
        maps_audit.report(five, index)
    build = maps.build
    for fail, good in [(five, one), (one, five)]:
        def broken(*args, **kwargs):
            if kwargs['five_day'] == (fail == five):
                raise ValueError('synthetic failure')
            return build(*args, **kwargs)
        monkeypatch.setattr(maps, 'build', broken)
        daily.optional_maps(*args)
        assert not fail.exists() and good.read_bytes() == original[good]
        assert core.read_bytes() == original[core]


def test_five_day_iv_keeps_daily_range_rv_and_correlation_through_stamp(tmp_path):
    symbols = ['EURUSD', 'USDJPY', 'EURJPY']
    rows = []
    for i, s in enumerate(symbols):
        closes = 100 + np.sin(np.arange(300)+i)
        closes[-1] += 10  # large final move must be fully present in the realised windows
        write(tmp_path, s, frame(closes))
        for d in [FRI, MON, D1, D2, D3]:
            rows.extend(mark(d, t, 20 if d == D3 else 10, s) for t in (21, 63))
    args = tmp_path, meta(*symbols), rows, AS_OF, AS_OF, BUILD
    daily_maps = maps.build(*args)['maps']
    five = maps.build(*args, five_day=True)['maps']
    for kind, term, field in [('gamma', '1M', 'range'), ('spread', '3M', 'rv'),
                              ('correlation', '3M', 'realised')]:
        def cross(report):
            return next(r for r in report[kind][term]['1Y']['rows'] if r['pair'] == 'EURJPY')
        old, new = cross(daily_maps), cross(five)
        assert new['date'] == old['date'] == D3
        assert new['extra'][field] == old['extra'][field]
        assert all(i['iv'] == 10 and i['last_iv'] == 20 for i in new['inputs'])
        assert new['x']['n'] == 2 and old['x']['n'] == 4


def test_unrelated_quotes_do_not_refresh_an_old_curve_warning():
    rows = [mark(d, 10, 40) for d in ('2026-12-14', '2026-12-15', '2026-12-16')]
    rows += [mark(d, 21, 8) for d in (D1, D2, D3)]
    # The last neighbour is eight calendar days old. A valid resting window
    # on Friday from a different pair must not move it inside seven days.
    for extra in ([], [mark(FRI, 21, 10, 'GBPUSD')]):
        assert maps.curve_issue(smoothed(rows+extra), 'EURUSD', 21, D3) is None
