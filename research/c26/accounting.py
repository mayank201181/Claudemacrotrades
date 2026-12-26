"""Timing reconciliation of already graded moves. No extra hypothesis or grade.

A source reversal measured from a prior cash close cannot be captured from
the later Asian opening signal. Show how much was in the next US cash open.
Similarly split liquid Asian FX gaps at the intervening New York close.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from results import load_cases, projected, split
from panels import move, source, tape
from study import export


def liquid_fx(rows):
    m = rows.loc[(rows.direction == 'east') & (rows.lane == 'direct') & (rows.kind == 'asia')]
    z = projected(m).dropna(subset=['ny17_z','gap_z','day_z'])
    z['bridge'] = z.gap_z - z.ny17_z
    result = []
    for period, frame in split(z,'receipt'):
        for name, group in [('ALL',frame), *frame.groupby('target')]:
            dates = group.groupby('event')[['ny17_z','bridge','gap_z','day_z','day_cost','day_net']].mean()
            result.append(dict(target=name, sample=period, n=len(dates), observations=len(group),
                               first=dates.index.min(), last=dates.index.max(), **dates.mean().to_dict()))
    export(pd.DataFrame(result),'fx_clock.csv',9)


def source_clocks(rows):
    # Source side of the pre-existing cash equity tests only. The leader
    # move starts at its closing mark, strictly before the gap is known.
    universe = rows[(rows.direction == 'east') & (rows['mode']=='NY') & rows.lane.eq('direct')]
    report = []
    for src in ['SPX','NDX','SOX']:
        y = tape(src)
        shock = source(src)
        v = universe[(universe.source == src) & (universe.large | universe.broken)].copy()
        v = v.dropna(subset=['source5','end5'])
        v['last'] = pd.to_datetime(v['last'])
        dates = pd.DatetimeIndex(v['last'])
        next_day = pd.Series(y.index,index=y.index).shift(-1).reindex(dates)
        op = y.open.where(y.usable == 1).shift(-1).reindex(dates)
        pre = move(y.close.reindex(dates), op, src) / shock.sigma.reindex(dates)
        pre = pre.where(next_day.to_numpy() < v.end5.to_numpy())
        sign = np.sign(v.residual) * np.sign(v.beta)
        v['full'] = v.source5 * sign
        v['to_next_open'] = pre.to_numpy() * sign
        v['remaining'] = v.full - v.to_next_open
        v['cost'] = v.source_cost
        v['rest_net'] = v.remaining - v.cost
        masks = {'broken':v.broken, 'opposite':v.opposite, 'under':v.under, 'over':v.over,
                 'news':v.broken & v.news.eq(1),'quiet':v.broken & v.news.eq(0),
                 'unknown':v.broken & v.news.eq(-1),'known':v.broken & v.known.eq(1),
                 'unflagged':v.broken & v.known.eq(0)}
        for group, mask in masks.items():
            for (pid, dst), x in v.loc[mask].groupby(['pid','target']):
                paired = x.dropna(subset=['to_next_open'])
                # Keep this audit a decomposition of established cells. No
                # further thin sample hypotheses, significance or selection.
                if len(paired) < 10:
                    continue
                measures = paired[['full','to_next_open','remaining','cost','rest_net']].mean()
                report.append(dict(test=f'{pid}.{group}_source.all', source=src, target=dst, group=group,
                                   original_n=len(x), n=len(paired), first=paired.event.min(), last=paired.event.max(),
                                   **measures.to_dict()))
    export(pd.DataFrame(report),'source_clock.csv',9)


def payoff_shape():
    """Distribution of already scored single-market days and western windows.

    No new subsets, probabilities of significance, grades or pooled portfolios.
    Use the exact records scored by the engine, including its period boundary.
    """
    from inference import periods
    from study import replay
    catalog, raw, index, _ = replay()
    records = []
    sample = index.loc[index.state.eq('all') & index.test.isin(['day','EU','NY'])]
    for k in sample.itertuples():
        case = raw[k.start:k.start+k.n]
        info = catalog.loc[k.pid]
        for period, r in periods(case):
            if not len(r):
                continue
            z = r['gross'] - r['cost']
            wins = z[z > 0]
            loss = z[z < 0]
            q = np.quantile(z,[.1,.25,.5,.75,.9])
            records.append(dict(test=f'{k.pid}.{k.test}.all',source=info.source,target=info.target,
                                lane=info.lane,kind=info.kind,sample=period,n=len(z),
                                gross=r['gross'].mean(),cost=r['cost'].mean(),net=z.mean(),
                                wins=len(wins),losses=len(loss),hit=len(wins)/len(z),
                                mean_win=wins.mean() if len(wins) else np.nan,
                                mean_loss=loss.mean() if len(loss) else np.nan,
                                p10=q[0],p25=q[1],median=q[2],p75=q[3],p90=q[4]))
    export(pd.DataFrame(records), 'payoffs.csv', 10)


if __name__ == '__main__':
    data = load_cases()
    source_clocks(data)
    liquid_fx(data)
    payoff_shape()
