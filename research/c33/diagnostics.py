"""Frozen descriptive counts and timing comparisons. No new hypotheses."""
from __future__ import annotations
import numpy as np
import pandas as pd

from rules import PERIODS, ROOT, write_csv


def subset(group, period):
    if period=='all':
        return group
    return group.loc[group.date.lt('2019') == (period=='early')]


def describe(moves):
    out, timing = [], []
    for (kind,market), g in moves.groupby(['kind','market']):
        for period in PERIODS:
            x = subset(g,period)
            y = x[x.precision.ne('retrospective')]
            row = dict(kind=kind,market=market,period=period,public_dates=len(y),
                       minute_dates=y.precision.eq('minute').sum(),
                       confirmed_later=len(x)-len(y))
            for h in ('h1','close','next','d5','d20'):
                row[h+'_observed'] = y[h+'_z'].count()
                row[h+'_matched'] = y.dropna(subset=[h+'_z', h+'_matched_z']).shape[0]
            row['big_closes'] = int(y.big_close.sum())
            row['big_rate'] = y.big_close.mean()
            row['fade_paths'] = y.half_by_5.count()
            row['fade_paired'] = y.half_control.count()
            row['hour_fade_paths'] = y.h1_half_by_5.count()
            row['hour_fade_paired'] = y.h1_half_control.count()
            row['asof_observed'] = y.asof_close_z.count()
            row['cot_state'] = y.cot_tail.count()
            row['sb_state'] = y.stock_bond_corr.count()
            out.append(row)
            if kind not in (3,4,5,6):
                continue
            matched = y.dropna(subset=['h1_z','h1_matched_z','close_z','close_matched_z'])
            r = dict(kind=kind,market=market,period=period,paired=len(matched))
            for h in ('h1','close'):
                signed = matched.expected * matched[h+'_z']
                fees = matched[h+'_cost_z']
                r[h+'_median'] = signed.median()
                r[h+'_control'] = (matched.expected*matched[h+'_matched_z']).median()
                r[h+'_hit'] = (signed>0).mean()
                r[h+'_control_hit'] = matched[h+'_base_hit'].mean()
                r[h+'_cost_z'] = fees.median()
                r[h+'_net_z'] = (signed-fees).median()
                r[h+'_control_cost_z'] = matched[h+'_control_cost_z'].median()
            timing.append(r)
    return pd.DataFrame(out), pd.DataFrame(timing)


def retention(table):
    x = table[table['rank'] > 0].copy()
    x['early_lift'] = x.early_hit-x.early_base
    x['later_lift'] = x.later_hit-x.later_base
    x['comparable'] = (x.selected_by.eq('early Wilson rank') & (x.early_n>=5)
                       & (x.later_n>=5) & (x.early_lift > 0))
    x['positive_again'] = np.where(x.comparable,(x.later_lift>0).astype(float), np.nan)
    return x[['kind','rank','market','window','early_n','early_lift','later_n','later_lift',
              'comparable','positive_again','hit_grade']]


def run():
    support,timing = describe(pd.read_csv(ROOT/'moves.csv'))
    write_csv(support,'support.csv')
    write_csv(timing,'timing.csv')
    write_csv(retention(pd.read_csv(ROOT/'rankings.csv')),'retention.csv')


if __name__=='__main__':
    run()
