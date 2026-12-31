"""Run from the repository with the D17 common environment. No external writes."""
from __future__ import annotations

import numpy as np
import pandas as pd

import common
from dow_history import dow_close
from t01_engine import HORIZONS, RT_COST, SPECS, Controls, Series, tail

OUT = common.D / 'cases'
SYMS = dict(SPX='^GSPC', Nasdaq='^IXIC', Dow='^DJI', DAX='^GDAXI', Nikkei='^N225',
            FTSE='^FTSE', KOSPI='^KS11', HSI='^HSI')
SPLITS = ('era', 'trend', 'ma50', 'ma200', 'w5', 'w21', 'vix', 'fed')
METHODS = ('A', 'B', 'C', 'D', 'E', 'E_all_dates', 'C_asof', 'D_asof', 'block')


def put(frame, name):
    pd.DataFrame(frame).to_csv(OUT / f't01_{name}.csv', float_format='%.9g', index=False)


def classification(states):
    states = states.copy()
    for j, k in enumerate((50, 200)):
        states['ma' + str(k)] = states.trend.str[j].map({'A': 'above', 'B': 'below'}).fillna('unknown')
    return states[list(SPLITS)]


def stability(data, s, market):
    good = s.j[s.valid]
    ranged = data.high > data.low
    return dict(market=market, mode=s.mode, start=s.day(0), end=s.day(s.n - 1),
                first_valid=s.day(good[0]) if len(good) else None,
                last_valid=s.day(good[-1]) if len(good) else None,
                first_nonflat=s.day(ranged.to_numpy().argmax()) if ranged.any() else None,
                rows=s.n, valid=int(s.valid.sum()), invalid_or_unknown=int((~s.valid).sum()),
                flat_ranges=int(data.high.eq(data.low).sum()),
                unknown_close=int(data.close.isna().sum()))


def form(s, e):
    d = {}
    for attr, source in [('peak', s.h), ('low1', s.l), ('qualify', s.h), ('bounce', s.h),
                         ('undercut', s.l), ('low2', s.l), ('signal', s.c)]:
        k = getattr(e, attr)
        d[attr] = s.day(k)
        d[attr + '_level'] = source[k] if k >= 0 else np.nan
    d['fall_pct'] = 100 * (1 - s.l[e.low1] / s.h[e.peak])
    d['recovered_pct'] = (100 * (s.h[e.bounce] - s.l[e.low1]) /
                          (s.h[e.peak] - s.l[e.low1]) if e.bounce >= 0 else np.nan)
    d['ordering_flag'] = e.ambiguity
    return d


def race(s, e):
    i = e.signal
    hi, lo = s.h[e.peak], s.l[e.low2]
    win = np.nan
    if s.h[i] > hi or s.l[i] < lo:
        result = 'both_at_entry' if s.h[i] > hi and s.l[i] < lo else (
            'record_at_entry' if s.h[i] > hi else 'low_at_entry')
        j = i
    else:
        outcomes, end = s.races([i], hi, lo)
        win, j = outcomes[0], end[0]
        if j == s.stop[i]:
            result = 'open' if j == s.n else 'missing_bar'
            j -= 1
        else:
            result = 'high' if win == 1 else 'low' if win == 0 else 'both_same_bar'
    observed = s.l[i+1:j+1]
    worst = min(s.c[i], observed.min(initial=s.c[i]))
    gross = 100 * (s.c[j] / s.c[i] - 1)
    return dict(race=result, high_first=win, last_observed=s.day(j), sessions=j - i,
                days=(s.index[j] - s.index[i]).days, worst_from_entry_pct=100 * (worst / s.c[i] - 1),
                race_end_close_pct=gross, net_if_resolved_pct=(gross - RT_COST if np.isfinite(win) else np.nan)), j


def distances(s, i, peak, trough):
    return dict(to_H_pct=100 * (s.h[peak] / s.c[i] - 1),
                to_L2_pct=100 * (s.l[trough] / s.c[i] - 1),
                above_L2_pct=100 * (s.c[i] / s.l[trough] - 1))


def windows(s, e, last):
    """All cross-year windows. Pivot prices in HL mode are extremes, endpoints otherwise closes."""
    i = e.signal
    measures = [('H_L1', e.peak, e.low1, s.h[e.peak], s.l[e.low1]),
                ('L1_B', e.low1, e.bounce, s.l[e.low1], s.h[e.bounce]),
                ('B_L2', e.bounce, e.low2, s.h[e.bounce], s.l[e.low2]),
                ('L2_entry', e.low2, i, s.l[e.low2], s.c[i]),
                ('race_or_censor', i, last, s.c[i], s.c[last])]
    for k in (5, 21):
        if i >= k and i < s.stop[i-k]:
            measures.append((f'prior_{k}', i-k, i, s.c[i-k], s.c[i]))
    for k in HORIZONS:
        if i+k < s.stop[i]:
            measures.append((f'forward_{k}', i, i+k, s.c[i], s.c[i+k]))
    for label, start, end, x, y in measures:
        for leg_no, row in enumerate(s.turns(start, end)):
            a, b = row.pop('start_close'), row.pop('end_close')
            if leg_no == 0:
                a = x
            if row['leg_to'] == s.day(end):
                b = y
            row.update(from_level=a, to_level=b, leg_pct=100*(b/a - 1))
            yield dict(window=label, leg=leg_no + 1, window_start=s.day(start), window_end=s.day(end),
                       full_pct=100*(y/x-1), **row)


def summarize_numbers(raw, prefix):
    vals = np.asarray(raw)
    vals = vals[np.isfinite(vals)]
    n = len(vals)
    return {prefix + '_n': n,
            prefix + '_median_net_pct': np.median(vals) if n else np.nan,
            prefix + '_mean_net_pct': vals.mean() if n else np.nan,
            prefix + '_positive_net': (vals > 0).mean() if n else np.nan}


def summaries(series, ordinary, indexed, extra):
    """Every split has a contemporaneously defined ordinary-date pool and a geometry base."""
    if not indexed:
        return [], []
    base = pd.DataFrame(indexed)
    splits, daily = [], []
    for key in ['all', *SPLITS]:
        for group in (['all'] if key == 'all' else sorted(base[key].unique())):
            part = base if key == 'all' else base[base[key] == group]
            pos = np.ones(len(ordinary), bool) if key == 'all' else ordinary[key].eq(group).to_numpy()
            chosen = ordinary.index.to_numpy()[pos]
            field = {**extra, 'split': key, 'bucket': group, 'signals': len(part)}
            done = part[part.high_first.notna()]
            q = len(done)
            wins = int(done.high_first.sum())
            row = dict(**field, resolved=q, wins=wins, high_first=wins/q if q else np.nan,
                       open_or_unknown=len(part)-q)
            for target in METHODS:
                x = done.get('p_' + target, pd.Series(dtype=float))
                row['n_' + target] = x.count()
                row['matched_' + target] = x.mean()
            c_by_state = done.get('C_in_' + key, pd.Series(dtype=float))
            row['same_bucket_C'] = c_by_state.mean()
            row['same_bucket_covered'] = c_by_state.count()
            row['same_bucket_rows'] = done.get('n_C_in_' + key, pd.Series(dtype=float)).sum()
            fast = part[part.high_first_by_63.notna()]
            row['resolved_63'] = len(fast)
            row['wins_63'] = int(fast.high_first_by_63.sum())
            row['matched_C_63'] = fast.get('p_63_C', pd.Series(dtype=float)).mean()
            splits.append(row)
            for k in HORIZONS:
                sig = part[f'net_{k}_pct']
                eligible = part.loc[sig.notna()]
                desc = dict(**field, sessions=k, cost_bp=5,
                            **summarize_numbers(sig, 'signal'),
                            **summarize_numbers(series.fwd[k][chosen] - RT_COST, 'ordinary'))
                # The same control can appear more than once. Weight once per matched event.
                dsub = eligible[eligible[f'D_{k}_n'] > 0]
                desc.update(D_covered_signals=len(dsub),
                            D_control_rows=int(dsub[f'D_{k}_n'].sum()),
                            D_avg_event_median_net_pct=dsub[f'D_{k}_median_net_pct'].mean(),
                            D_avg_event_positive_net=dsub[f'D_{k}_positive_net'].mean(),
                            paired_avg_excess_pp=(dsub[f'net_{k}_pct'] - dsub[f'D_{k}_mean_net_pct']).mean())
                daily.append(desc)
    return splits, daily


def probabilities(done, info, family):
    """Bounds assign all unsupported effects to zero/one without silently losing a race."""
    out = []
    for method in METHODS:
        vals = done.get('p_' + method, pd.Series(dtype=float)).to_numpy(float)
        n, w = len(done), int(done.high_first.sum())
        p = vals[np.isfinite(vals)]
        missing = n - len(p)
        lo, hi = np.r_[p, np.zeros(missing)], np.r_[p, np.ones(missing)]
        p0, p1 = tail(lo, w), tail(hi, w)
        matched = done.loc[np.isfinite(vals)]
        row = dict(**info, method=method, signals_resolved=n, wins=w,
                   observed=w/n if n else np.nan, supported_n=len(p),
                   supported_wins=int(matched.high_first.sum()),
                   empirical_zero_or_one=int(((p == 0) | (p == 1)).sum()),
                   thin=int(n < 10),
                   expected_supported=p.sum() if len(p) else np.nan,
                   expected_low=lo.sum() if n else np.nan, expected_high=hi.sum() if n else np.nan,
                   chance_low=p0, chance_high=p1,
                   family_cap=family, adjusted_low=np.minimum(1., p0*family),
                   adjusted_high=np.minimum(1., p1*family))
        if n >= 9:
            x = vals[:9]
            a, b = tail(np.nan_to_num(x, nan=0.), 8), tail(np.nan_to_num(x, nan=1.), 8)
            row.update(first9_wins=int(done.iloc[:9].high_first.sum()), p8of9_low=a, p8of9_high=b,
                       p8of9_adj_low=min(1., family*a), p8of9_adj_high=min(1., family*b))
        out.append(row)
    return out


def aggregate_clusters(events, grid):
    """Chronologically first representative per anchored 63-US-session cluster."""
    keep = events[(events.fall == 10) & (events.bounce_rule == 50) &
                  events["mode"].isin(['C', 'HL']) & events.market.isin(SYMS)]
    rows = []
    for mode in ['C', 'HL']:
        for group in ['ex_SPX', 'with_SPX']:
            f = keep[keep['mode'] == mode]
            if group == 'ex_SPX':
                f = f[f.market != 'SPX']
            anchor = -999
            episode = 0
            for r in f.sort_values(['signal', 'market']).itertuples():
                pos = grid.searchsorted(pd.Timestamp(r.signal), side='right') - 1
                first = pos - anchor > 63
                if first:
                    anchor = pos
                    episode += 1
                rows.append(dict(pool=group, mode=mode, cluster=episode, selected=int(first),
                                 market=r.market, signal=r.signal, event_id=r.event_id,
                                 US_sessions_from_anchor=pos-anchor, race=r.race, high_first=r.high_first,
                                 p_A=r.p_A, p_C=r.p_C, p_D=r.p_D))
    return pd.DataFrame(rows)


def prospective(start):
    """Upcoming trading dates only. Actual index prices stop at the source cut."""
    import exchange_calendars as xc
    venue = xc.get_calendar('XNYS', start='2026-01-01', end='2028-01-31')
    grid = venue.sessions
    boundary = grid[grid.year == 2026][-1]
    for origin in (pd.Timestamp(start), common.END, boundary):
        a = grid.get_loc(origin)
        for target, day in [(f'+{h}', grid[a+h]) for h in HORIZONS] + [
                ('window_end', pd.Timestamp('2027-03-31'))]:
            turn = min(boundary, day)
            yield dict(start=origin.date(), target=target, leg1_end=turn.date(), end=day.date(),
                       leg1_sessions=grid.get_loc(turn)-a, leg2_sessions=grid.get_loc(day)-grid.get_loc(turn),
                       total_sessions=grid.get_loc(day)-a, calendar='XNYS ' + xc.__version__)


def main():
    all_events, all_forms, all_tests, all_splits, all_forward = [], [], [], [], []
    today, structure, coverage, legs, matched_D = [], [], [], [], []
    grid = None
    # 8 assets x 2 clocks x 6 rules, 12 SPX pre-1950 strata, 2 SPX & 6 original Dow clock sensitivities.
    slots = (len(SYMS) + 1) * 2 * len(SPECS) + 2 + len(SPECS)
    family = slots * len(METHODS) * 2  # observed count and >=8 of first nine
    for asset_no, (market, symbol) in enumerate(SYMS.items()):
        raw = common.daily(symbol).loc[:common.END].copy()
        early = market in {'DAX', 'FTSE', 'Nikkei', 'KOSPI', 'HSI'}
        state = classification(common.states(raw.close, early=early))
        if market == 'SPX':
            grid = raw.index
        print(market, raw.shape, raw.close.last_valid_index(), flush=True)
        scopes = [(market, 'C', raw, SPECS), (market, 'HL', raw, SPECS)]
        if market == 'SPX':
            scopes += [('SPX_reset', 'C', raw.loc['1950':], SPECS[:1]),
                       ('SPX', 'HL_vendor', raw, SPECS[:1])]
        if market == 'Dow':
            # Retain the initial, shorter vintage as six sensitivities.
            scopes = [('Dow','C',dow_close(raw),SPECS), ('Dow','HL',raw,SPECS),
                      ('Dow_short','C',raw,SPECS)]
        for name, mode, data, specs in scopes:
            quotes = data.copy()
            if mode == 'HL':
                quotes.loc[quotes.high <= quotes.low, ['high', 'low']] = np.nan
            s = Series(quotes, 'HL' if mode.startswith('HL') else 'C')
            st = (classification(common.states(data.close)) if name=='Dow' and mode=='C'
                  else state.reindex(data.index))
            coverage.append({**stability(data, s, name), 'mode': mode, 'symbol': symbol})
            for fall, bounce in specs:
                ep, record, trough, normal = s.episodes(fall, bounce)
                spec = dict(market=name, mode=mode, fall=fall, bounce_rule=bounce)
                for e in ep:
                    all_forms.append(dict(**spec, **form(s, e), end=s.day(e.last), exit=e.exit,
                                          last_stage=('signal' if e.signal != -1 else
                                                      'undercut' if e.low2 != -1 else
                                                      'bounce' if e.bounce != -1 else 'drawdown')))
                samples = [('full', np.ones(s.n, bool))]
                if name == 'SPX':
                    samples = [('1950+', s.index.year >= 1950)]
                    if mode != 'HL_vendor':
                        samples.append(('1928-49', (s.index.year >= 1928) & (s.index.year < 1950)))
                for sample, mask in samples:
                    info = dict(**spec, sample=sample)
                    ctrl = Controls(s, record, trough, normal, mask)
                    ordinary = st.iloc[ctrl.starts].copy()
                    ordinary.index = ctrl.starts
                    seed = 17000000 + 100000 * asset_no + (30000 if mode.startswith('HL') else 0)
                    selected = [e for e in ep if e.signal >= 0 and mask[e.signal]]
                    rows = []
                    main_spec = (fall, bounce) == SPECS[0]
                    for e in selected:
                        i = e.signal
                        eid = f"{name}_{mode}_{fall}_{bounce}_{s.day(i)}"
                        result, j = race(s, e)
                        event = dict(event_id=eid, **info, **form(s, e), **distances(s, i, e.peak, e.low2),
                                     **result, **st.iloc[i].to_dict())
                        if result['race'].endswith('at_entry') or not s.l[e.low2] < s.c[i] < s.h[e.peak]:
                            dpos = np.array([], dtype=int)
                            event.update({'p_' + key: np.nan for key in METHODS})
                        else:
                            estimates, dpos = ctrl.estimate(i, s.h[e.peak], s.l[e.low2], seed+i)
                            event.update(estimates)
                            if main_spec:
                                for key in ('all', *SPLITS):
                                    ok = np.isfinite(ctrl.projected)
                                    if key != 'all':
                                        ok &= ordinary[key].eq(event[key]).to_numpy()
                                    event['C_in_' + key] = ctrl.projected[ok].mean() if ok.any() else np.nan
                                    event['n_C_in_' + key] = int(ok.sum())
                        event['high_first_by_63'] = (int(result['high_first'] == 1 and j <= i+63)
                                                     if i+63 < s.stop[i] and
                                                     (j > i+63 or np.isfinite(result['high_first'])) else np.nan)
                        for k in (5, 21):
                            if i >= k and i < s.stop[i-k]:
                                event[f'prior_{k}_pct'] = 100*(s.c[i] / s.c[i-k] - 1)
                        for k in HORIZONS:
                            r = s.fwd[k][i]
                            event[f'end_{k}'] = s.day(i+k) if np.isfinite(r) else ''
                            event[f'gross_{k}_pct'] = r
                            event[f'net_{k}_pct'] = r - RT_COST
                            event.update(summarize_numbers(s.fwd[k][dpos] - RT_COST, f'D_{k}'))
                        if main_spec and name == 'SPX' and mode in ['C', 'HL']:
                            dmask = np.isin(ctrl.starts, dpos)
                            for k in np.flatnonzero(dmask):
                                start = ctrl.starts[k]
                                matched_D.append(dict(event_id=eid, start=s.day(start),
                                                      own_H=s.day(record[start]), own_low=s.day(trough[start]),
                                                      above_own_low_pct=100 * ctrl.above[k],
                                                      to_H_pct=100 * ctrl.up[k],
                                                      resolved=s.day(ctrl.end[k]) if np.isfinite(ctrl.d[k]) else '',
                                                      high_first=ctrl.d[k]))
                        for leg in windows(s, e, j):
                            legs.append(dict(event_id=eid, **leg))
                        rows.append(event)
                    all_events.extend(rows)
                    done = pd.DataFrame([r for r in rows if np.isfinite(r['high_first'])])
                    if done.empty:
                        done = pd.DataFrame(columns=['high_first'])
                    all_tests.extend(probabilities(done, info, family))
                    if main_spec:
                        split, forward = summaries(s, ordinary, rows, info)
                        all_splits.extend(split)
                        all_forward.extend(forward)
                    structure.append(dict(**info, signals=len(rows), resolved=len(done),
                                          wins=int(done.high_first.sum()), normal_dates=len(ctrl.starts)))
                    if main_spec and name == 'SPX' and mode != 'HL_vendor' and sample == '1950+':
                        i = s.n-1
                        if record[i] < 0 or s.index[i] != common.END:
                            today.append(dict(**info, status='unknown'))
                            continue
                        r, t = record[i], trough[i]
                        active = next((e for e in ep if e.peak == r), None)
                        status = ('no correction' if active is None else 'open signal' if active.signal >= 0 else
                                  'await breakout' if active.low2 >= 0 else 'await undercut' if active.bounce >= 0
                                  else 'await bounce')
                        snapshot = dict(**info, status=status, date=s.day(i), close=s.c[i], H=s.h[r], H_date=s.day(r),
                                        low=s.l[t], low_date=s.day(t), **distances(s, i, r, t),
                                        **st.iloc[i].to_dict(), sma50=s.c[i-49:i+1].mean(),
                                        sma200=s.c[i-199:i+1].mean())
                        if s.l[t] < s.c[i] < s.h[r]:
                            estimates, _ = ctrl.estimate(i, s.h[r], s.l[t], seed+i)
                            snapshot.update(estimates)
                        today.append(snapshot)
    cases = pd.DataFrame(all_events)
    clusters = aggregate_clusters(cases, grid)
    assert len(structure) == slots
    put(cases, 'cases')
    put(all_forms, 'funnel')
    put(all_tests, 'tests')
    put(all_splits, 'splits')
    put(all_forward, 'forward')
    put(today, 'today')
    put(coverage, 'coverage')
    put(legs, 'year_legs')
    put(structure, 'specs')
    put(clusters, 'clusters')
    put(matched_D, 'correction_controls')
    latest = cases[(cases.market == 'SPX') & (cases['mode'] == 'C') &
                   (cases.fall == 10) & (cases.bounce_rule == 50)].signal.max()
    put(list(prospective(latest)), 'prospective')
    print('Topic 1', len(cases), 'cases across', len(structure), 'specifications')


if __name__ == '__main__':
    main()
