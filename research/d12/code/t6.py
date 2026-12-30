"""D12.6 | Two January roll windows, seven nearby futures, 2008–26.

No index P&L or implied fund flow. Build from research/d12 with python code/t6.py.
"""

import pandas as pd

from common import US_END, states, splits, nearest, us
from sources import TABLES
from t6_inputs import NAMES, input_prices, targets


def ret(x, a, b):
    return 100 * (x.at[b]/x.at[a] - 1)


def turn(x, pre, year, y2):
    """Show both legs for lookbacks which start before the last December mark."""
    info = {}
    for key, series in [('px', x), ('y2', y2)]:
        j = series.index.get_loc(pre) if key == 'px' else series.index.searchsorted(pre)-1
        end = series.index[j]
        bound = series.loc[f'{year-1}-12'].index[-1]
        info[key+'_end'] = end
        info[key+'_last_dec'] = bound
        change = ret if key == 'px' else lambda z, a, b: 100*(z.at[b]-z.at[a])
        for k in (5, 21):
            start = series.index[j-k]
            name = f'{key}_{k}_'
            info[name+'start'] = start
            if start < bound < end:
                info[name+'to_dec'] = change(series, start, bound)
                info[name+'from_dec'] = change(series, bound, end)
            else:
                info[name+'one_leg'] = change(series, start, end)
    return info


def simple(x):
    x = x.dropna()
    return len(x), int(x.gt(0).sum()), 100*x.gt(0).mean(), x.median()


def groups(q, field):
    cuts = {'negative':q[field]<0, 'positive':q[field]>0, 'zero':q[field]==0}
    for horizon in ('lead_pct', 'roll_pct'):
        base = simple(q[horizon])
        for name, subset in cuts.items():
            if subset.any():
                vals = q.loc[subset,field]
                yield (horizon, field, name, vals.min(), vals.max(), *simple(q.loc[subset,horizon]), *base)


def ordinary(indexes, past):
    """All comparable calendar slots, including the January observations."""
    rows = []
    for family, first in [('BCOM', 6), ('GSCI', 5)]:
        for month in pd.period_range('2008-01', '2026-01', freq='M'):
            month_dates = indexes['GSCI'].loc[str(month)].index[:10]
            obs = indexes[family].loc[str(month)]
            if not obs.index[:10].equals(month_dates) or obs.iloc[:10].isna().any():
                assert (family, str(month)) == ('BCOM','2014-09')
                continue
            start, end = month_dates[first-1], month_dates[first+3]
            for code, x in past.items():
                before = x.index[x.index.searchsorted(start)-1]
                last = x.loc[str(month-1)].index[-1]
                rows.append((family, NAMES[code], month, last, before, start, end,
                             ret(x,last,before), ret(x,before,end)))
    data = pd.DataFrame(rows, columns=['index','asset','month','last','pre','first','end',
                                       'lead_pct','roll_pct'])
    # Store start/end clocks once per family-month, common to all seven.
    data.loc[data.asset.eq('WTI'),['index','month','last','pre','first','end']].to_csv(
        TABLES/'t6_base_dates.csv', index=False)
    stats = []
    for (idx, asset), group in data.groupby(['index','asset']):
        for leg in ['lead_pct','roll_pct']:
            jan = group.loc[group.month.dt.month.eq(1),leg]
            stats.append((idx, asset, leg, *simple(jan), *simple(group[leg])))
    out = pd.DataFrame(stats,columns=['index','asset','leg','jan_n','jan_up','jan_up_pct',
                                      'jan_median','all_n','all_up','all_up_pct','all_median'])
    out.to_csv(TABLES/'t6_bases.csv', index=False, float_format='%.6f')
    return out


def scan():
    calendar, past, live, indexes = input_prices()
    weights = targets()
    assert weights.index.is_unique
    y2 = us()['2y']
    baselines = ordinary(indexes, past)
    frame, matches, pre_split, factors, watch, turn_parts = [], [], [], [], [], []
    for family in ('BCOM', 'GSCI'):
        dates = calendar[calendar['index'].eq(family)].set_index('year')
        for code, asset in NAMES.items():
            x = past[code]
            now = live[code]
            ytd = ret(now, pd.Timestamp('2025-12-31'), US_END)
            tgt = states(now, pd.Series([US_END]), local=True).iloc[0]
            forward = dates.loc[2027]
            proposed = weights.loc[(family, 2027, code)]
            watch.append(dict(index=family, asset=asset, asof=US_END,
                              ytd_from='2025-12-31', ytd_pct=ytd, **tgt.to_dict(),
                              weight_pct=proposed.weight_pct, change_pp=proposed.change_pp,
                              measure=proposed.measure, first_projected=forward.d0, last_projected=forward.d4))
            results = []
            for year, row in dates.loc[:2026].iterrows():
                prev = x.loc[f'{year-2}-12'].index[-1]
                dec = x.loc[f'{year-1}-12'].index[-1]
                pre = x.index[x.index.searchsorted(row.d0)-1]
                end = row.d4
                assert x.reindex([row[f'd{i}'] for i in range(5)]).notna().all()
                assert prev < dec < pre < row.d0 < end
                span = x.index.get_loc(end)-x.index.get_loc(pre)
                lead = x.index.get_loc(pre)-x.index.get_loc(dec)
                values = weights.reindex([(family, year, code)]).iloc[0]
                results.append(dict(year=year, prior_start=prev, dec=dec, pre=pre, first=row.d0, end=end,
                                    prior_px=x.at[prev], dec_px=x.at[dec], pre_px=x.at[pre], end_px=x.at[end],
                                    lead_sessions=lead, roll_sessions=span, prior_year_pct=ret(x,prev,dec),
                                    lead_pct=ret(x,dec,pre), roll_pct=ret(x,pre,end),
                                    weight_pct=values.weight_pct, previous_pct=values.previous_pct,
                                    change_pp=values.change_pp))
                turn_parts.append(dict(index=family, asset=asset, year=year, **turn(x,pre,year,y2)))
            q = pd.DataFrame(results).set_index('year')
            assert len(q) == 19 and q[['lead_pct','roll_pct','prior_year_pct']].notna().all().all()
            state = states(x,q.pre,local=True)
            # April 2020's negative WTI print has no log change. Still use its
            # observed price in a simple arithmetic mean, where it is valid.
            if code == 'CL':
                avg = x.rolling(200).mean()
                state['ma200'] = [(x.at[d] > avg.at[d])*1.0 for d in q.pre]
            pairs = q[['roll_pct']]
            q = q.join(state)
            frame.append(q.reset_index().assign(index=family, asset=asset))
            grid = splits(state, pairs)
            grid = grid.loc[~grid.feature.str.startswith('lev')]
            pre_split.append(grid.assign(index=family, asset=asset))
            analogues = nearest(state, tgt, pairs)
            assert len(analogues) == 5
            analogues = analogues.join(q[['pre','first','end']])
            matches.append(analogues.reset_index().assign(index=family, asset=asset, rank=range(1,6),
                                                         target=US_END))
            for factor in ('prior_year_pct', 'change_pp'):
                for record in groups(q, factor):
                    factors.append((family, asset, *record))
    headers = ['index','asset','leg','condition','sign','min','max','n','up','up_pct','median',
               'base_n','base_up','base_up_pct','base_median']
    by_factor = pd.DataFrame(factors,columns=headers)
    panels = dict(windows=pd.concat(frame), nearest=pd.concat(matches), pre=pd.concat(pre_split),
                  splits=by_factor, current=pd.DataFrame(watch), turn=pd.DataFrame(turn_parts))
    for key,v in panels.items():
        order = ['index','asset']+[c for c in v.columns if c not in ('index','asset')]
        v[order].to_csv(TABLES / f't6_{key}.csv', index=False, float_format='%.6f')
    cross = by_factor.merge(baselines, on=['index','asset','leg'], validate='many_to_one')
    assert len(panels['nearest']) == 70 and len(panels['windows']) == 266
    assert cross['base_median'].eq(cross.jan_median).all() and cross.base_up.eq(cross.jan_up).all()
    return panels


if __name__ == '__main__':
    from t6_plot import chart
    scan()
    chart()
