"""D13 T05. Calendar-year rank, trailing June control and all month-end reference.

Run t05_report.py to rebuild this scan, including the exhibits. Ranking never
uses availability of a forward return. Subject to available daily observations.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from states import panel, nearest, THRESH
from event_stats import thin_context
from t05_inputs import DATA, SCRATCH, inputs, COMMODITIES, TFF, CUT

CLASSES = ['G10 FX', 'Asia FX', 'Equities', 'Commodities', '10Y yields']
DECS = pd.period_range('1994-12', '2026-12', freq='M')
NOW = DECS[-1]
KEY = ['group', 'turn']
ANCHORS = {'January': 12, 'July': 6, 'All': 0}
FLAGS = dict(spx50=0, dxy50=0, us10_50=0, slope_bp=50, slope_change_bp=0, vix_ratio=1, move_ratio=1)
ASSET_FLAGS = ['large', 'near', 'aligned']
SETUP = list(THRESH)


def export(df, name):
    if 'turn' in df:
        df = df.assign(turn=df.turn.astype(str))
    df.to_csv(DATA / ('t05_' + name + '.csv'), index=False, float_format='%.6g', date_format='%Y-%m-%d')


def month_positions(x):
    # Take the final dated row. groupby.last() would silently skip a blank.
    keys = x.index.to_period('M')
    return np.flatnonzero(~keys.duplicated(keep='last'))


def regime(bars):
    """Synchronized on the month, each US series at its own last available session."""
    frame = pd.DataFrame(index=DECS)

    def last(s):
        idx = s.index[month_positions(s)]
        values = s.loc[idx]
        age = ((idx + pd.offsets.MonthEnd(0)).where(idx.to_period('M') != NOW, CUT) - idx).days
        return pd.Series(values.where(age <= 7).values, index=idx.to_period('M'))

    for label, a in [('spx50', 'S&P 500'), ('dxy50', 'DXY'), ('us10_50', 'US')]:
        x = bars[a]
        frame[label] = last(x - x.rolling(50).mean())
    slope = (bars['US'] - bars['US2Y']) * 100
    frame['slope_bp'] = last(slope.round(4))
    frame['slope_change_bp'] = last(slope.diff(63).where(slope.rolling(64).count() == 64).round(4))
    for label, a in [('vix_ratio', 'VIX'), ('move_ratio', 'MOVE')]:
        x = bars[a]
        frame[label] = last(x / x.shift(1).rolling(252).median())
    export(frame.rename_axis('turn').reset_index(), 'regime')
    return frame


def single(group, name, x, source):
    """Exact calendar endpoints for formation. Session horizons require a complete strip."""
    rates = group == '10Y yields'
    if group == 'Commodities' and COMMODITIES[name][1]:
        # Switch all available archive contracts at the same formation month,
        # after a clean calendar year of Yahoo coverage for platinum.
        switch = '2011-01'
    else:
        switch = None
    # Use the C12 state functions. For yields the economically signed series
    # is the yield itself. Use first differences in bp, including for RV.
    state = panel(x, code=TFF.get(name), early=True)
    if rates:
        for col, h in (('week',5), ('month',21)):
            state[col] = (100 * x.diff(h)).where(x.rolling(h+1).count() == h+1)
        vol = x.diff().rolling(20).std()
        state['rv'] = vol / vol.shift(1).rolling(252).median().replace(0, np.nan)
    idx = month_positions(x)
    days = x.index[idx]
    key = days.to_period('M')
    z = state.iloc[idx].set_axis(key).copy()
    z['date'] = days
    z['mark'] = x.iloc[idx].values
    z = z.reindex(pd.period_range(key[0], NOW, freq='M'))
    month_end = z.index.to_timestamp('M').where(z.index != NOW, CUT)
    stale = (month_end - z.date).dt.days.gt(7)
    stale |= (z.index == NOW) & (z.date < pd.Timestamp('2026-12-23'))
    valid = z.mark.where(~stale)
    z['stale'] = stale
    z['unit'] = 'bp' if rates else '%'

    def change(start, end):
        return 100 * (end - start if rates else end / start.replace(0, np.nan) - 1)

    z['start'] = z.date.shift(12)
    z['start_mark'] = valid.shift(12)
    z['final_month'] = change(valid.shift(1), valid)
    z['formation'] = change(valid.shift(12), valid)
    # All non-December trailing-year formation intervals cross one December.
    # Store both parts. Require a dated split mark, including in the June control.
    year_cut = pd.PeriodIndex([f'{p.year-1}-12' for p in z.index], freq='M')
    cut_prices = valid.reindex(year_cut).set_axis(z.index)
    cross = z.index.month != 12
    z['dec_cut'] = z.date.reindex(year_cut).set_axis(z.index).where(cross)
    z['to_dec'] = change(valid.shift(12), cut_prices).where(cross)
    z['after_dec'] = change(cut_prices, valid).where(cross)
    z.loc[cross & cut_prices.isna(), 'formation'] = np.nan
    for high, extreme in [(True, x.rolling(252).max()), (False, x.rolling(252).min())]:
        ext = extreme.iloc[idx].set_axis(key).reindex(z.index)
        z['dist_high' if high else 'dist_low'] = change(ext, valid).abs()
    for h in (5, 20):
        end = x.shift(-h).iloc[idx].set_axis(key).reindex(z.index)
        close = x.index.to_series().shift(-h).iloc[idx].set_axis(key).reindex(z.index)
        entire = x.rolling(h+1).count().shift(-h).iloc[idx].set_axis(key).reindex(z.index)
        gap = x.index.to_series().diff().dt.days.rolling(h).max().shift(-h).iloc[idx].set_axis(key).reindex(z.index)
        ok = (entire == h+1) & (gap <= 14) & ((close - z.date).dt.days <= (18 if h == 5 else 45))
        # Exclude incomplete windows from all-date reference. In particular,
        # do not let a November +20 cross 31 December as an undivided return.
        ok &= (close.dt.year == z.date.dt.year) | (z.index.month == 12)
        z['end'+str(h)] = close.where(ok)
        z['ret'+str(h)] = change(valid, end).where(ok)
    # Where a venue has fewer than 20 sessions in the next calendar
    # month, expose the month-end outcome separately. No interpolation.
    dates = pd.Series(idx, index=key).reindex(z.index)
    length = dates.shift(-1) - dates
    nulls = x.isna().cumsum().iloc[idx].set_axis(key).reindex(z.index)
    gaps = x.index.to_series().diff().dt.days.gt(14).cumsum().iloc[idx].set_axis(key).reindex(z.index)
    shorter = (length >= 10) & (length < 20) & (nulls.shift(-1) == nulls) & (gaps.shift(-1) == gaps)
    shorter &= (z.index + 1 != NOW)
    z['end_cap20'] = z.end20.where(~shorter, z.date.shift(-1))
    z['cap20'] = z.ret20.where(~shorter, change(valid, valid.shift(-1)))
    z.loc[z.end_cap20.dt.to_period('M') != z.index + 1, ['cap20']] = np.nan
    z['end_cap20'] = z.end_cap20.where(z.cap20.notna())
    z = z.reindex(DECS)
    if switch:
        z = z.loc[(z.index < pd.Period(switch)) == (source == 'archive')]
    z['group'], z['asset'], z['source'] = group, name, source
    return z.rename_axis('turn').reset_index()


def build():
    series = inputs()
    regimes = regime({a: x for _, a, x, s in series if s == 'main'})
    df = pd.concat([single(*item) for item in series if item[0] != 'Regime'], ignore_index=True)
    assert not df.duplicated(KEY+['asset']).any()
    # Break exact ties alphabetically. No forward field in this ordering.
    df = df.sort_values(KEY+['asset']).reset_index(drop=True)
    by = df.groupby(KEY, observed=True)
    df['rank'] = by.formation.rank(method='first', ascending=False)
    df['universe'] = by.formation.transform('count')
    third = df.universe // 3
    df['side'] = np.select([df['rank'].isna(), df['rank'] <= third,
                            df['rank'] > df.universe-third], ['unknown','best','worst'], 'middle')
    df['distance'] = df.dist_high.where(df.side == 'best', df.dist_low.where(df.side == 'worst'))
    size = df.formation.abs()
    threshold = size.groupby([df.group, df.turn]).transform('median')
    df['large'] = (size > threshold).astype(float).where(size.notna())
    df['near'] = (df.distance <= np.where(df.group == '10Y yields', 25., 5.)).astype(float).where(df.distance.notna())
    direction = df.final_month.where(df.side == 'best', -df.final_month.where(df.side == 'worst'))
    df['aligned'] = (direction > 0).astype(float).where(direction.notna())
    df = df.join(regimes, on='turn', validate='m:1')
    columns = ['group','turn','asset','source','unit','date','mark','stale','start','start_mark',
               'dec_cut','to_dec','after_dec','formation','rank','universe','side','final_month',
               'dist_high','dist_low','large','near','aligned','end5','ret5','end20','ret20','end_cap20','cap20',
               *SETUP,'yield_date','published','position']
    export(df.loc[df.turn == NOW, columns].sort_values(['group','rank']), 'current')
    export(df.loc[(df.turn < NOW) & df.turn.dt.month.isin([6,12]), columns], 'windows')
    return df


def spreads(df, masks=None):
    """Equal-weight legs. Require at least one selected name per side and all its marks."""
    keep = df.side.isin(['best','worst']) & (df.turn < NOW)
    idx = KEY + ['side']
    groups = df.loc[keep]
    blocks = []
    for rule, mask in (masks or {'rank': keep}).items():
        rows = groups.loc[mask.reindex(groups.index).fillna(False)]
        g = rows.groupby(idx, observed=True)
        v = g.size().rename('n').to_frame()
        for h in (5,20):
            col = 'ret'+str(h)
            v[col] = g[col].mean().where(g[col].count() == v.n)
            # Secondary strict interpretation: all selected legs finish inside Jan/Jul.
            valid = rows['end'+str(h)].dt.to_period('M') == rows.turn + 1
            v['strict'+str(h)] = v[col].where(valid.groupby([rows[k] for k in idx]).all())
        v['cap20'] = g['cap20'].mean().where(g['cap20'].count() == v.n)
        a = v.unstack('side')
        out = pd.DataFrame(index=a.index)
        for side in ('best','worst'):
            out['n_'+side] = a.get(('n',side),np.nan)
            for h in (5,20):
                out[side+str(h)] = a.get(('ret'+str(h),side),np.nan)
        for h in (5,20):
            out['spread'+str(h)] = out['best'+str(h)] - out['worst'+str(h)]
            out['strict'+str(h)] = a.get(('strict'+str(h),'best'), np.nan) - a.get(('strict'+str(h),'worst'),np.nan)
        out['cap20'] = a.get(('cap20','best'), np.nan) - a.get(('cap20','worst'),np.nan)
        out['rule'] = rule
        blocks.append(out.reset_index())
    return pd.concat(blocks, ignore_index=True)


def masks(df):
    cuts = {'rank': df.side.isin(['best', 'worst'])}
    for key in ASSET_FLAGS:
        for v in (1, 0):
            cuts[f'{key}={v}'] = df[key] == v
    cuts['large+near'] = cuts['large=1'] & cuts['near=1']
    cuts['large+near+aligned'] = cuts['large+near'] & cuts['aligned=1']
    for key, cut in FLAGS.items():
        for v, selector in [('>', df[key]>cut), ('<=', df[key]<=cut)]:
            cuts[f'{key}{v}{cut}'] = selector
    # Count exact current matches without filling an unavailable regime bit.
    today = df.loc[df.turn == NOW].iloc[0]
    joint = pd.Series(True, index=df.index)
    for k, threshold in FLAGS.items():
        if pd.isna(today[k]):
            joint &= False
        else:
            joint &= (df[k] > threshold) if today[k] > threshold else (df[k] <= threshold)
    cuts['all seven as today'] = joint
    cuts['large+near+aligned+today'] = cuts['large+near+aligned'] & joint
    return cuts


def stats(s):
    s = s.dropna()
    return dict(n=len(s), positive=int((s>0).sum()), up=(s>0).mean(),
                median=s.median() if len(s) else np.nan, mean=s.mean())


def summarise(all_spreads, rules):
    records = []
    for group in CLASSES:
        data = all_spreads.loc[all_spreads.group == group]
        ranked = data[data.rule == 'rank']
        for h in (5,20):
            name = f'spread{h}'
            universe = stats(ranked[name])
            for month, m in ANCHORS.items():
                use = data if not m else data[data.turn.dt.month == m]
                plain = use[use.rule == 'rank']
                base = stats(plain[name])
                for rule in rules:
                    subset = use[use.rule == rule]
                    reference = stats(data.loc[data.rule == rule, name])
                    result = stats(subset[name])
                    turn_dates = subset.loc[subset[name].notna(),'turn']
                    small = thin_context(result['positive'],result['n'],base['positive'],base['n'],turn_dates)
                    records.append(dict(group=group, entry=month, horizon=h, rule=rule,
                                        **result, **small,
                                        **{'same_rule_all_turns_'+k:v for k,v in reference.items()},
                                        **{'same_season_'+k:v for k,v in base.items()},
                                        **{'all_turns_'+k:v for k,v in universe.items()}))
    layer = pd.DataFrame(records)
    export(layer, 'layers')
    return layer


def setup_splits(df):
    """Pre-event controls on individual formation tails, with distinct turn counts."""
    records = []
    history = df[(df.turn < NOW) & df.side.isin(['best','worst'])]
    for (group, side), g in history.groupby(['group','side']):
        for h in (5,20):
            col = 'ret'+str(h)
            base = stats(g[col])
            for month, m in [('January',12), ('July',6)]:
                subset = g[g.turn.dt.month == m]
                unfiltered = stats(subset[col])
                for k, t in THRESH.items():
                    for desc, select in [('>',subset[k]>t),('<=',subset[k]<=t)]:
                        cells = subset.loc[select & subset[col].notna()]
                        observations = (str(r.turn)+'/'+str(r.asset).replace(' ','_') for r in cells.itertuples())
                        small = thin_context((cells[col]>0).sum(),len(cells),unfiltered['positive'],
                                             unfiltered['n'],observations)
                        records.append(dict(group=group, side=side, entry=month, horizon=h,
                                            setup=f'{k}{desc}{t}', distinct_turns=cells.turn.nunique(),
                                            **stats(cells[col]), **small,
                                            **{'same_season_'+a:v for a,v in unfiltered.items()},
                                            **{'all_turns_'+a:v for a,v in base.items()}))
    splits = pd.DataFrame(records)
    export(splits, 'pre')
    matched = []
    for (group, asset), g in df.groupby(['group','asset']):
        target = g.loc[g.turn == NOW].iloc[0]
        if pd.isna(target.formation):
            continue
        for month, m in [('January',12), ('July',6)]:
            # Selection by pre-state only. Keep missing forward legs visible.
            hist = g.loc[(g.turn < NOW) & (g.turn.dt.month == m) & g.formation.notna()]
            z = nearest(hist, target).copy()
            z['reference_close'] = target.date
            z['season'] = month
            z['today_side'] = target.side
            matched.append(z[['group','asset','reference_close','today_side','season','turn','date','blocks',
                              'distance','side','unit',*SETUP,'end5','ret5','end20','ret20']])
    export(pd.concat(matched), 'nearest')
    return splits


def run(df=None):
    if df is None:
        df = build()
    rules = masks(df)
    calc = spreads(df, rules)
    export(calc.loc[calc.rule == 'rank'], 'spreads')
    summary = summarise(calc, rules)
    pre = setup_splits(df)
    return df, calc, summary, pre


if __name__ == '__main__':
    frame, paths, table, pre = run()
    print(table.loc[table.rule == 'rank', ['group','entry','horizon','positive','n','median','mean']].to_string(index=False))
