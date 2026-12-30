"""D08 · Yen across the year turn, January 2000 to January 2026.

Run with python code/t10.py from research/d08 after the shared price and yield build.
"""
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.ticker import MultipleLocator

from common import (BRICK, GREY, NAVY, TEAL, chart, finish, fmt, price, publish, record, states, table)
from sources import CODE, END
from t10_inputs import RBA, acquire, early_lags, intraday, leg, pairs, policy

TOPIC = '10'
TITLE = 'Yen crosses over the turn'
USD = 'USDJPY'
HZ = ['J5', 'J10', 'J5_to_J10']
YEARS = range(2000, 2027)


def save(d, label):
    d.to_csv(CODE / f't10_{label}.csv', index=False, float_format='%.10g', date_format='%Y-%m-%d')


def state(pair, x, noon=False):
    # JGB 2y is the common funding-market control. US controls have a separate ledger.
    z = states(pair, px=x, y2=price('JP2Y'), local=noon)
    trend = z.ma50.map({1: 'A', 0: 'B'}).fillna('?') + z.ma200.map({1: 'A', 0: 'B'}).fillna('?')
    z['trend'] = trend.where(z.ma50.notna() & z.ma200.notna(), '??')
    return z


def windows(x, z, hikes, month=1):
    rows = []
    for year in YEARS:
        first = pd.Timestamp(year, month, 1)
        day24 = first - pd.DateOffset(months=1) + pd.Timedelta(days=23)
        idx = x.index
        i = idx.searchsorted(day24) - 1
        if i < 0:
            continue
        j = idx.searchsorted(first)
        e, d1, last, j5, j10 = idx[[i, i + 1, j - 1, j + 4, j + 9]]
        assert e < day24 <= d1 < last < first <= idx[j] <= j5 < j10 < first + pd.offsets.MonthBegin()
        assert 1 <= (day24 - e).days <= 4 and 0 <= (idx[j] - first).days <= 4
        assert j5.day <= 11 and j10.day <= 19
        ratio = lambda start, stop: (x.at[stop] / x.at[start] - 1) * 100
        hike = next((h for h in hikes if h.to_period('M') == e.to_period('M') and h <= e), pd.NaT)
        r = dict(year=year, month=month, pre=e, entry=e, event=d1, month_end=last, exit5=j5, exit10=j10,
                 hike=hike, dec_hike=pd.notna(hike), J5=ratio(e, j5), J10=ratio(e, j10),
                 J5_to_J10=ratio(j5, j10), to_month_end=ratio(e, last), last_to_J5=ratio(last, j5),
                 last_to_J10=ratio(last, j10), next_to_J5=ratio(d1, j5), next_to_J10=ratio(d1, j10),
                 count_to5=j + 4 - i, count_to10=j + 9 - i)
        rows.append(r)
    d = pd.DataFrame(rows).join(z.drop(columns='pre'), on='pre', validate='one_to_one')
    np.testing.assert_allclose(d.J10, 100 * ((1 + d.J5 / 100) * (1 + d.J5_to_J10 / 100) - 1))
    return d


def annals(px, hikes, noon=False):
    panels, live = {}, {}
    for pair, x in px.items():
        z = state(pair, x, noon)
        d = windows(x, z, hikes)
        first = 2000 if noon else {'CHFJPY': 2003, 'MXNJPY': 2003, 'NZDJPY': 2001}.get(pair, 2000)
        assert d.year.tolist() == list(range(first, 2027))
        assert d[d.dec_hike].year.tolist() == [2026]
        assert d[d.trend.eq('??')].year.tolist() == (
            [2003] if pair in ['CHFJPY', 'MXNJPY'] and not noon else [])
        d['context'] = (d.year.astype(str) + ' · ' + d.trend + ' · ' +
                        d.dec_hike.map({True: 'BoJ hike', False: 'no hike'}))
        panels[pair] = d
        live[pair] = z.iloc[-1]
    return panels, live


def add_positions(d, pair, us, jpy):
    """Keep leg positioning and US yields distinct from direct CFTC and JGB controls."""
    out = d.copy()
    for source, prefix in [(jpy, 'yen'), (us, 'base')]:
        if prefix == 'base' and pair == USD:
            continue
        for col in ['report', 'released', 'net', 'pctile', 'change']:
            out[prefix + '_' + col] = d.pre.map(source[col])
    for col in ['ydate', 'y5', 'y21']:
        out['us_' + col] = d.pre.map(us[col])
    for k in ['yen_released', 'base_released', 'us_ydate']:
        if k in out:
            assert (out[k].isna() | out[k].le(d.pre)).all()
    return out


def register(panels, live):
    jpy = states(USD)
    rows, nearby = [], {}
    for a, d in panels.items():
        base = leg(a[:3])
        us = states(base) if a != USD else jpy
        d = add_positions(d, a, us, jpy)
        panels[a] = d
        first = d.year.min()
        window = (f'January {first}–2026. Spot % in JPY per unit, about 17:00 NY. '
                  'Last shared close before 24 Dec → fifth and tenth shared January closes (J5 and J10). '
                  'J5_to_J10 starts on the fifth close and keeps the same December state. '
                  'The event date is the first session after entry. JGB 2y controls. '
                  'Reference 21 Dec 2026, before the final pre-24 close. ')
        if a == USD:
            window += 'Futures refer to the yen contract. Positive net means long yen.'
        elif a == 'EURJPY':
            window += 'Use direct EURJPY futures only while reported within ten days.'
        else:
            window += 'No direct leveraged-fund contract identified. Yen and base legs are separate in the ledger.'
        nearby[a] = record(TOPIC, a, d, live[a], HZ, window)
        for key in ['yen_net', 'yen_pctile', 'yen_change', 'base_net', 'base_pctile',
                    'base_change', 'us_y5', 'us_y21']:
            if key not in d:
                continue
            threshold = 50 if key.endswith('pctile') else 0
            for mark, test in [('>', d[key] > threshold), ('<=', d[key] <= threshold)]:
                g = d[test]
                rows.append(dict(pair=a, contract_or_rate='USDJPY' if key.startswith('yen') else
                                 'US2Y' if key.startswith('us') else base, condition=key, comparator=mark,
                                 threshold=threshold, n=len(g),
                                 **{f'median_{k}': g[k].median() for k in HZ},
                                 **{f'up_{k}': g[k].gt(0).sum() for k in HZ}))
    save(pd.DataFrame(rows), 'legs')
    return nearby


def risk(usd):
    b, lag = intraday(), early_lags()
    p = price(USD)
    rows = []
    for r in usd.itertuples():
        row = dict(year=r.year, pre=r.pre, level=r.level, trend=r.trend, rv=r.rv, J5=r.J5, J10=r.J10,
                   J5_to_J10=r.J5_to_J10, next_to_J5=r.next_to_J5, next_to_J10=r.next_to_J10)
        if r.pre.year < 2005:
            window = lag.loc[:r.pre].tail(21)
            assert len(window) == 21 and window.index.equals(p.loc[:r.pre].tail(21).index)
            row.update(pre_lag_min=window.iloc[-1], rv_max_lag_min=window.max(),
                       rv_lag_gt5=(window > 5).sum())
        for k in [5, 10]:
            end = getattr(r, 'exit' + str(k))
            x = b[(b.index > r.pre) & (b.index <= end)]
            path = p.loc[r.pre:end].iloc[1:]
            assert path.index.difference(x.index).empty
            lost = x.index.difference(path.index)
            assert all(day.strftime('%m-%d') in ['12-25', '01-01'] or
                       day == pd.Timestamp('2004-12-31') for day in lost)
            row[f'exit{k}'] = end
            row[f'exit{k}_lag_min'] = lag.get(end, np.nan)
            row[f'low{k}_pct'] = (x.low.min() / r.level - 1) * 100
            row[f'high{k}_pct'] = (x.high.max() / r.level - 1) * 100
            row[f'low{k}_day'] = x.low.idxmin()
            row[f'high{k}_day'] = x.high.idxmax()
            row[f'close_low{k}_pct'] = (path.min() / r.level - 1) * 100
            row[f'close_high{k}_pct'] = (path.max() / r.level - 1) * 100
            # A second calculation ignores observations on dates without a regular closing mark.
            y = x.loc[path.index]
            for t in [.01, .02]:
                assert (x.low.min() / r.level <= 1-t) == (y.low.min() / r.level <= 1-t)
                assert (x.high.max() / r.level >= 1+t) == (y.high.max() / r.level >= 1+t)
        rows.append(row)
    r = pd.DataFrame(rows)
    assert r.loc[r.year.eq(2019), 'low5_day'].iat[0] == pd.Timestamp('2019-01-03')
    assert r.loc[r.year.isin([2001, 2002]), 'rv_max_lag_min'].max() == 2
    save(r, 'paths')
    return r


def regimes(d):
    up, quiet, high = d.trend.eq('AA'), d.rv.le(1), d.rv.gt(1)
    return {'All': d, 'Above both · low RV': d[up & quiet],
            'Above both · high RV': d[up & high], 'Other trend · low RV': d[~up & quiet],
            'Other trend · high RV': d[~up & high], 'All low RV': d[quiet], 'All high RV': d[high]}


def other_months(d, hikes):
    p = price(USD)
    z = state(USD, p)
    g = pd.concat([windows(p, z, hikes, month=m) for m in range(2, 13)], ignore_index=True)
    assert len(g) == 297 and g.pre.min() > d.pre.min() and g.exit10.max() <= END
    cols = ['year', 'month', 'pre', 'event', 'exit5', 'exit10', 'trend', 'rv'] + HZ
    save(g[cols], 'other_months')
    return g


def scenarios():
    """Rerun the 23 Dec uptrend and RV screens for hypothetical 22 Dec returns."""
    p = price(USD)
    r = np.log(p).diff().dropna()
    z = []
    for move in [-.005, 0., .005]:
        tuesday = p.iloc[-1] * (1 + move)
        a = pd.concat([r, pd.Series([np.log1p(move)])], ignore_index=True)
        threshold = a.rolling(20).std().tail(252).median()
        # For 19 known changes, adding x increases SSE by 19/20 times (x - known mean)^2.
        v = a.tail(19)
        radius = np.sqrt((19*threshold**2 - ((v - v.mean())**2).sum()) * 20/19)
        lo, hi = tuesday * np.exp(v.mean() + np.array([-radius, radius]))
        ma50, ma200 = [(p.tail(n-2).sum() + tuesday) / (n-1) for n in [50, 200]]
        for limit in [lo, hi]:
            q = np.r_[v.to_numpy(), np.log(limit / tuesday)]
            assert np.isclose(np.std(q, ddof=1), threshold, rtol=0, atol=1e-12)
        z.append(dict(assumed_22_pct=move*100, close_22=tuesday, ma50_break=ma50,
                      ma200_break=ma200, rv_cut=threshold*np.sqrt(252)*100, rv_low=lo, rv_high=hi))
    out = pd.DataFrame(z)
    save(out, 'scenarios')
    return out


def summary(g):
    return f'{fmt(g.J5.median())} / {fmt(g.J10.median())} ({len(g)})'


def pair_table(panels, live=None):
    rows = []
    for name, d in panels.items():
        state_label = f' {live[name].trend}' if live is not None else ''
        cells = [summary(s) for s in (d[d.trend.eq('AA')], d[d.trend.isin(['AB', 'BA'])],
                                       d[d.trend.eq('BB')], d[~d.dec_hike], d[d.dec_hike])]
        rows.append([name + state_label, *cells])
    return table(['Pair' if live is None else 'Pair · now', 'Above both', 'Mixed', 'Below both',
                  'No Dec hike', 'Dec hike'], rows)


def regime_table(d):
    rows = []
    for name, g in regimes(d).items():
        rows.append([name, len(g), fmt(g.J5.median()), g.J5.gt(0).sum(), fmt(g.J10.median()),
                     g.J10.gt(0).sum(), fmt(g.J5_to_J10.median()), g.J5_to_J10.gt(0).sum()])
    return table(['USDJPY', 'n', 'E → 5', 'Up', 'E → 10', 'Up', '5 → 10', 'Up'], rows)


def checks(panels, noon, risk_table, live):
    d, n = panels[USD], noon[USD]
    g, v = regimes(d), regimes(n)
    for tag, count, up in [('Above both · low RV', 8, 7), ('Above both · high RV', 4, 0)]:
        assert len(g[tag]) == count and g[tag].J10.gt(0).sum() == up
        assert g[tag].year.tolist() == v[tag].year.tolist()
        assert (np.sign(g[tag].J10) == np.sign(v[tag].J10)).all()
    assert len(g['All high RV']) == 15 and g['All high RV'].J10.lt(0).sum() == 14
    assert g['All high RV'].J5_to_J10.lt(0).sum() == 14
    assert d[d.rv.isna()].year.tolist() == [2000]
    assert d.y5.notna().all() and d.y5.max() < live[USD].y5
    assert d.loc[d.dec_hike, 'hike'].iat[0] == pd.Timestamp('2025-12-19')
    assert all(len(t[t.dec_hike & (t.trend == 'AA')]) == 1 for t in panels.values())
    assert sum(q.trend == 'AA' for q in live.values()) == 1 and live[USD].trend == 'AA'
    assert live['GBPJPY'].trend == 'BB'
    assert not (d.trend.eq('AA') & panels['GBPJPY'].trend.eq('BB')).any()
    a = risk_table[risk_table.year.isin(g['Above both · low RV'].year)]
    assert (a.low5_pct.le(-1).sum(), a.low10_pct.le(-1).sum()) == (2, 3)
    assert (a.next_to_J10 > 0).sum() == 7
    assert risk_table.low10_pct.le(-1).sum() == 18
    print(f'T10 · {sum(len(t) for t in panels.values())} NY closes and {sum(len(t) for t in noon.values())} noon comparisons')


def figure(d, px):
    fig, left = chart('USDJPY rose in 7 of 8 quiet uptrends by January’s tenth close',
                      '17:00 NY · Last close before 24 Dec to January sessions 5 and 10 · Positive means yen weakness',
                      height=4.9)
    left.set_position([.084, .215, .39, .50])
    right = fig.add_axes([.583, .215, .38, .50])
    left.set_title('Return to session 10 (%)', fontsize=11, pad=12)
    right.set_title('Median path from entry (%)', fontsize=11, pad=12)
    g = regimes(d)
    styles = [('All high RV', BRICK, 'o', 'High RV'),
              ('Other trend · low RV', GREY, 's', 'Low RV, other'),
              ('Above both · low RV', TEAL, 'D', 'Low RV, above both')]
    left.axvline(1, color=GREY, lw=.9, ls='--', zorder=1)
    left.axhline(0, color=GREY, lw=.85, zorder=1)
    left.set_xlim(.35, 2.24)
    left.set_ylim(-7.3, 6.45)
    left.set_xticks([.5, 1, 1.5, 2], ['0.5×', '1×', '1.5×', '2×'])
    left.yaxis.set_major_locator(MultipleLocator(2))
    left.set_xlabel('20-day RV / prior 252-day median', labelpad=6)
    # Two nearly coincident turns finish within 0.03pp of one another.
    small = g['Above both · low RV'].query('year in [2014, 2020]')
    left.annotate('2014 and 2020', xy=(small.rv.mean(), small.J10.mean()),
                  xytext=(1.11, .82), ha='left', fontsize=7.6, color=TEAL,
                  arrowprops=dict(arrowstyle='-', color=TEAL, lw=.7, shrinkB=5), zorder=5)
    right.grid(axis='y')
    right.axhline(0, color=GREY, lw=.8, zorder=1)
    right.axvline(6, color=GREY, lw=.8, ls='--', zorder=1)
    right.set_xticks([0, 1, 3, 6, 8, 11], ['E', 'YE', '2', '5', '7', '10'])
    right.set_xlim(-.33, 13.8)
    right.set_xlabel('Entry, year-end, then January session', labelpad=6)
    handles = []
    for label, col, marker, legend in styles:
        z = g[label]
        left.scatter(z.rv, z.J10, c=col, marker=marker, s=43, edgecolors='white', linewidths=.6, zorder=4)
        handles.append(Line2D([], [], color=col, marker=marker, lw=1.6, label=f'{legend} (n={len(z)})', ms=6))
        paths = []
        for r in z.itertuples():
            series = px.loc[r.month_end:r.exit10]
            assert len(series) == 11
            paths.append(np.r_[0., (series.to_numpy()/r.level-1)*100])
        med = np.median(paths, axis=0)
        np.testing.assert_allclose(med[[6, 11]], z[['J5', 'J10']].median())
        right.plot(np.arange(12), med, lw=2, color=col, marker=marker, markevery=[6, 11], ms=5)
        right.text(11.35, med[-1], fmt(med[-1]), color=col, fontsize=9, va='center', weight='bold')
    right.set_ylim(-2.1, 1.7)
    right.yaxis.set_major_locator(MultipleLocator(.5))
    fig.legend(handles=handles, bbox_to_anchor=(.50, .835), loc='center', ncol=3,
               borderaxespad=0, fontsize=9)
    finish(fig, TOPIC, 'January 2001–26. January 2000 lacks an RV baseline. High RV pools all trends. '
           'Above both means above the 50- and 200-session averages. The first segment spans the remaining '
           'December closes. Source · C12 minute archive and OANDA.')


def note(panels, live, noon, paths, controls, scenarios_df, us, jp, near):
    d, a = panels[USD], live[USD]
    quiet = regimes(d)['Above both · low RV']
    loud = regimes(d)['All high RV']
    last = d.loc[d.dec_hike].iloc[0]
    flash = paths.loc[paths.year.eq(2019)].iloc[0]
    events = ['# 10 · Yen across the turn',
              '[Scan](../stands_out.md) · [All pre-event splits and nearest setups](t10_states.md) · '
              '[Turn ledger](t10_events.csv) · [Source receipts](t10_sources.csv) · '
              '[Price archives](market_sources.csv) · [Chart](../charts/t10.png)',
              '## The decision after US core PCE',
              f'**Limit the premium on USD calls and avoid a downside knock-out.** At the 21 Dec 2026 NY close '
              f'USDJPY was {a.level:.3f}, above its 50-day {a.mean50:.3f} and 200-day {a.mean200:.3f}. '
              f'Its RV ratio was {a.rv:.2f}×. The BoJ delivered the expected +25 bp on 18 Dec. '
              f'Leveraged funds were short {int(-a.net):,} yen contracts as of 16 Dec, released 18 Dec '
              f'(net p{a.pctile:.0f} over three years). That is a smaller short than the '
              f'{int(-last.net):,} contracts at the sole previous hike entry on {last.pre:%d %b %Y} '
              f'(p{last.pctile:.0f}).',
              '**The analogy breaks on breadth and rates.** All eight pairs were above both moving averages '
              'at that 2025 entry. Only USDJPY is there now. None of the 27 pre-holiday setups had USDJPY '
              'above both averages and GBPJPY below both. The JGB 2y move over the five observations to '
              f'21 Dec was {fmt(a.y5,1)} bp versus a maximum of {fmt(d.y5.max(),1)} bp in those setups. '
              'Treat the December hike as a single observation. A large yen rally alongside another jump in '
              'short yields could make the position painful.',
              '### Trigger levels for Wednesday 23 Dec',
              'Use 17:00 New York marks. Assume the indicated change from Monday to Tuesday. The Wednesday '
              'close must exceed **both** rolling mean thresholds and stay inside the inclusive RV interval '
              'for a low-RV uptrend. Recompute both conditions once the actual Tuesday move is known. '
              'These are [scenarios](t10_scenarios.csv), with no PCE forecast embedded.',
              table(['22 Dec move %', '22 Dec level', '23 Dec 50d', '23 Dec 200d', 'RV lower', 'RV upper'],
                    [[fmt(r.assumed_22_pct), *(fmt(v, 3, False) for v in (r.close_22, r.ma50_break, r.ma200_break,
                                                                       r.rv_low, r.rv_high))]
                     for r in scenarios_df.itertuples()]),
              'For an n-day mean the break price is the average of the n−1 preceding observations. For the '
              'RV bounds, solve for the Wednesday log change that puts the 20-day sample SD at its preceding '
              '252-observation median. All inputs stop on Tuesday apart from the proposed Wednesday close.',
              f'**Carry illustration.** The BIS US rate of {us:.3f}% on 15 Dec agrees with the midpoint of '
              f'the Fed range announced on 9 Dec. Against the BoJ’s {jp:.2f}%, simple ACT/365 accrual would '
              f'favour long USD by {(us-jp)*100*16/365:.1f} bp on 23 Dec → 8 Jan and {(us-jp)*100*23/365:.1f} bp '
              'on 23 Dec → 15 Jan. This assumes constant policy rates. Tradable tom-next, spot date rolls, '
              'turn basis and option skew are unavailable. All historical tables use spot only.',
              '## USDJPY by entry trend and volatility',
              'E is the final 17:00 NY close strictly before 24 Dec. 5 and 10 are the fifth and tenth January '
              'closes. For the 2026–27 turn, 23 Dec → 8 Jan fits the PM window. Session 10 would be 15 Jan. '
              'Returns below are median spot % with counts of positive outcomes. Low RV means a 20-day log '
              'return SD at or below its preceding 252-session median. The 2000 turn lacks this history. '
              'Subsets overlap the totals.',
              regime_table(d),
              f'Of the {len(loud)} high-RV turns, {int((loud.J10 < 0).sum())} closed lower at 10. Excluding '
              f'January 2019 leaves {fmt(loud.loc[loud.year.ne(2019), "J10"].median())}% (n={len(loud)-1}). '
              f'The only positive E → 10 was January {int(loud.loc[loud.J10.gt(0), "year"].iat[0])}. '
              'From the fifth close to the tenth alone, USDJPY fell on 14 of 15 high-RV turns. '
              'That second week lies outside the 8 January horizon.',
              '### Changing the entry',
              'All January outcomes are 2000–26, medians in %. E+1 is the next regular NY close after E, '
              'and YE is the final December close. The first three rows always use the information at E. '
              'The nearest row uses all available pre-state blocks, which can select both RV groups. '
              'Delaying entry by one close still leaves seven of eight low-RV uptrends positive at 10.',
              table(['Entry state', 'n', 'E+1 → 5 / 10', 'YE → 5 / 10', 'E → 5 / 10'],
                    [[label, len(x), f'{fmt(x.next_to_J5.median())} / {fmt(x.next_to_J10.median())}',
                      f'{fmt(x.last_to_J5.median())} / {fmt(x.last_to_J10.median())}',
                      f'{fmt(x.J5.median())} / {fmt(x.J10.median())}']
                     for label, x in [('Above both · low RV', quiet), ('High RV', loud), ('All', d),
                                      ('Nearest to 21 Dec', near)]]),
              '### Intraday risk versus close-to-close returns',
              'For each year start at E and end on the indicated January close. Low / high is the median '
              'of each turn’s minimum / maximum spot move during the interval. Down and up counts are '
              'observed excursions of at least 1% from E. A gap can cross a level without a fill. '
              '[Annual observations, dates and early lags](t10_paths.csv).',
              table(['Group', 'Exit', 'n', 'Final % min / median / max', 'Low / high %', 'Down 1%', 'Up 1%'],
                    [[name, k, len(x), ' / '.join(fmt(v) for v in x[f'J{k}'].agg(['min', 'median', 'max'])),
                      f'{fmt(x[f"low{k}_pct"].median())} / {fmt(x[f"high{k}_pct"].median())}',
                      int(x[f'low{k}_pct'].le(-1).sum()), int(x[f'high{k}_pct'].ge(1).sum())]
                     for name, x in [('Above both · low RV', paths[paths.year.isin(quiet.year)]),
                                     ('High RV', paths[paths.year.isin(loud.year)]), ('All', paths)] for k in [5, 10]]),
              f'On 3 Jan 2019 the USDJPY low of 104.819 at 09:36 Sydney was {fmt(flash.low5_pct)}% from E '
              f'on {flash.pre:%d %b %Y}. Session 5 closed {fmt(flash.J5)}% from E. A 1% downside knock-out '
              'would also have been exposed on two of the eight low-RV uptrends by session 5, despite '
              'no session-5 finish that low in the group.',
              f'**Mechanism.** The [RBA’s account of 3 January 2019]({RBA}) describes retail carry liquidations '
              'and stop-loss orders hitting a thin market between the US close and the Tokyo open. That '
              'explains jump risk. The direction of the ten-session drift is less clear.',
              '### Ordinary calendar comparison',
              'For each February–December 2000–26, use the same USDJPY rule from the last close before the '
              '24th of the previous month to the fifth / tenth close of the stated month. This comparison '
              'holds the trend and RV definitions constant. Calendar spans and holidays differ. '
              '[Dates and moves](t10_other_months.csv).',
              regime_table(controls),
              '## Other yen pairs and the December hike',
              'A means above and B at or below the 50- and 200-session means in that order. All figures are '
              'spot % from E to the fifth / tenth January closes, with n in parentheses. The mixed trends '
              'are separated below. Each trend and hike classification uses the entry date. The last two '
              'columns in the main report are separate splits.',
              table(['Pair', 'AA', 'AB', 'BA', 'BB', 'Unknown', 'All'],
                    [[a, *(summary(d[d.trend.eq(c)]) for c in ['AA', 'AB', 'BA', 'BB', '??']), summary(d)]
                     for a, d in panels.items()]),
              'Each cross is formed from same-date legs on the shared New York series, without filling. '
              'EUR, GBP, AUD and NZD multiply their USD rate by USDJPY. CAD, CHF and MXN divide USDJPY '
              'by the corresponding US dollar quote. A higher number means yen weakness. Joint outcomes '
              'share the same yen leg. An individual cross also embeds the foreign leg’s return.',
              '### H.10 noon comparison on the full 2000–26 calendar',
              'Rebuild contemporaneous noon crosses from the Fed’s H.10 and count observed US fixes. '
              'The origin remains the last available mark strictly before 24 Dec. Session 5 / 10 can '
              'fall on different dates. The comparison covers all 27 turns for each pair. '
              '[Annual records at noon](t10_noon.csv).',
              pair_table(noon),
              'For USDJPY all 12 years above both averages retain their entry RV classification and '
              'their session-10 sign on the noon convention. A different fixing time still changes some '
              'states and magnitudes. Noon and closing data cover the same dates in many years.',
              regime_table(noon[USD]),
              '## Sources and timing checks',
              '- **Market clock.** [Common sources](market_sources.csv) and [history lengths](market_coverage.csv). '
              'Primary prices exclude 25 Dec and 1 Jan. Use NY 17:00 OANDA bars from 2005, with Yahoo '
              'from 2 Dec 2026. On 21 Dec the last available quote was at 16:58 for AUD and NZD, 16:59 '
              'for the other legs. Before 2005 use the final timed minute in the preceding hour where '
              'available. MXN and CHF use snapshots of uncertain time through 2004. The first January '
              'is 2001 for NZD, 2003 for CHF and MXN, and 2000 otherwise. The 2003 CHF and MXN entries '
              'lack a full 200-session mean. The noon table provides a separate full-history comparison.\n'
              '- **Early quotes.** [Clock diagnostics](market_clocks.csv) and [turn-specific check](t10_paths.csv). '
              'In January 2000 the RV lookback would contain four marks ending over five minutes early. '
              'The prior 252-observation RV median was unavailable. The two earliest qualifying low-RV uptrends were '
              'January 2001 and 2002. Every one of their 21 entry-window marks ended within two minutes '
              'of 17:00 NY. The pre-2005 entry and January exit lags never exceed one minute.\n'
              '- **Intraday.** For USDJPY only, use the C12 early MT5 bars through 2004, grouped by the '
              'following 17:00 NY cut. Use OANDA trading-day ranges thereafter. Report all observed '
              'weekday ranges, including thin holiday quotes if present. Confining extrema to dates with '
              'a regular close leaves the 1% and 2% excursion counts unchanged. One-minute OANDA data '
              'verify the 2019 low. Venue ranges are indicative and cannot certify barrier events.\n'
              '- **BoJ.** C12 decision dates in Tokyo, corroborated by BIS effective rates. The only '
              'historical December hike came on 19 Dec 2025, effective 22 Dec. The latest BIS observation '
              'was 15 Dec 2026. Use FinancialJuice reports 9900011 and 9900024 at 02:53:06 UTC on '
              '18 Dec 2026. TradingView ID 1001645337901 confirms the decision and forecast. The Fed range '
              'is in report 9887244. [Dated receipts](t10_sources.csv).\n'
              '- **Controls.** JGB 2y, last available through each NY close. Direct leveraged funds appear '
              'for yen futures and intermittently for EURJPY. [Additional leg splits](t10_legs.csv) give '
              'the US 2y and both currencies’ futures separately, with percentages and horizons as in '
              'the turn ledger. Positive base-leg positions mean long the currency against USD. The '
              'yen leg always uses the JPY futures sign. Untimed or stale direct crosses remain empty.'
              ]
    (CODE / 't10_turns.md').write_text('\n\n'.join(events) + '\n')


def report(panels, live, near, paths, scenarios_df):
    x = live[USD]
    d = panels[USD]
    quiet = regimes(d)['Above both · low RV']
    high = regimes(d)['Above both · high RV']
    mark = scenarios_df[scenarios_df.assumed_22_pct.eq(0)].iloc[0]
    msg = f'''**Lean long USDJPY if the uptrend stays quiet after PCE.** The 21 Dec NY close of {x.level:.3f} was above both means with 20-day RV at {x.rv:.2f}× its trailing median. In quiet uptrends USDJPY rose {int(quiet.J5.gt(0).sum())}/{len(quiet)} times to January session 5 (median {fmt(quiet.J5.median())}%) and {int(quiet.J10.gt(0).sum())}/{len(quiet)} to session 10 ({fmt(quiet.J10.median())}%). In high-RV uptrends it fell {int(high.J10.lt(0).sum())}/{len(high)} times to 10 ({fmt(high.J10.median())}%). The seven nearest setups across all controls gave {fmt(near.J5.median())}% / {fmt(near.J10.median())}%.

Last shared 17:00 NY close before 24 Dec → fifth / tenth January close, median spot % (n). January 2000–26, NZD from 2001, CHF and MXN from 2003 with the first trend missing. A/B means above / at or below the 50d then 200d mean. All eight pairs were above both at the only prior December hike turn, 2025–26.

{pair_table(panels, live)}

Assuming a flat Tuesday, require a 23 Dec close above {mark.ma50_break:.3f} and at most {mark.rv_high:.3f}. For a 15 Jan USD call spread from spot to 1% above spot, pay ≤⅓ of width for maximum net upside of at least 2× the debit. Premium unquoted. Review on 8 Jan, session 5. Session 10 is beyond the scan window. Avoid downside knock-outs. USDJPY traded 1% lower by session 5 in {int(paths.loc[paths.year.isin(quiet.year), 'low5_pct'].le(-1).sum())}/{len(quiet)} quiet uptrends.

**Mechanism.** [RBA, Feb 2019]({RBA}) describes carry stops in thin holiday liquidity. [Carry, breadth, repricing levels and range checks](code/t10_turns.md)'''
    headline = (f'With USDJPY above both averages and RV at or below its trailing median, the last NY close '
                f'before 24 Dec to January closes 5 / 10 gave {fmt(quiet.J5.median())}% / {fmt(quiet.J10.median())}% '
                f'median. USDJPY rose in {int(quiet.J5.gt(0).sum())}/{len(quiet)} and {int(quiet.J10.gt(0).sum())}/{len(quiet)} turns.')
    caveat = (f'One prior December BoJ hike. The seven nearest states gave {fmt(near.J10.median())}% by '
              'session 10, beyond 8 January. Recheck trend and RV after PCE.')
    publish(TOPIC, TITLE, msg, headline, len(quiet), caveat, list(panels),
            ['Timed NY closes through 2004 for CHF and MXN, pre-2000 NZD and executable '
             'USDJPY turn points, option premiums and barrier prints. H.10 noon covers all 27 turns separately.'])


def main():
    acquire()
    hikes, us, jp = policy()
    prices = pairs()
    panels, live = annals(prices, hikes)
    noon, _ = annals(pairs(noon=True), hikes, noon=True)
    save(pd.concat([d.assign(pair=a) for a, d in noon.items()], ignore_index=True)[
        ['pair', 'year', 'pre', 'entry', 'event', 'month_end', 'exit5', 'exit10', 'ma50', 'ma200', 'trend',
         'rv', 'hike', 'dec_hike', *HZ, 'next_to_J5', 'next_to_J10']], 'noon')
    paths = risk(panels[USD])
    controls = other_months(panels[USD], hikes)
    scenarios_df = scenarios()
    checks(panels, noon, paths, live)
    near = register(panels, live)[USD]
    assert len(near) == 7
    figure(panels[USD], prices[USD])
    note(panels, live, noon, paths, controls, scenarios_df, us, jp, near)
    report(panels, live, near, paths, scenarios_df)


if __name__ == '__main__':
    main()
