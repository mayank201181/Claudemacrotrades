"""Additional diagnostics for the requested Brent matches, no change to grade.

The revised marks reuse 11 May 2026 five times. Keep dates, cases, control
universe, pooled scales, two eras and 1.5 marginal-SD caliper as specified
in oil/design.md. On each opening clock, use a control at most once within
the era. Maximize cardinality, then minimize the sum of Euclidean distances
among admissible edges. Also display the same assignment after requiring
both formation weeks to be free of scheduled rolls. Always hold the scales
fixed before this filter. Compare paired outcomes after assigning dates.
"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment

OIL = Path(__file__).resolve().parent
COLS = ['gap_pct','week','ovx']


def assign(frame, features, clean):
    reports = frame.loc[frame.report]
    comparisons = frame.loc[~frame.report]
    a = features.loc[reports.index].to_numpy()
    b = features.loc[comparisons.index].to_numpy()
    delta = b[None,:,:]-a[:,None,:]
    admissible = (np.abs(delta) <= 1.5).all(axis=2)
    if clean:
        admissible &= ~(reports.week_switch.to_numpy()[:,None] | comparisons.week_switch.to_numpy()[None,:])
    n = len(reports)
    distances = np.sqrt((delta**2).sum(axis=2))
    # A missed match costs more than the total distance of any feasible set.
    penalty = (n+1)*3.
    real = np.where(admissible, distances, 2*penalty)
    cost = np.concatenate([real, np.full((n,n),penalty)], axis=1)
    rows, cols = linear_sum_assignment(cost)
    for i,j in zip(rows,cols):
        event = reports.iloc[i]
        record = dict(case=event.name.date(),hit=int(event.hit),prior_week_roll=event.week_switch,
                      options=int(admissible[i].sum()),accepted=j<len(comparisons),
                      **{c:event[c] for c in COLS})
        if j<len(comparisons):
            other = comparisons.iloc[j]
            assert admissible[i,j]
            record.update(control=other.name.date(),control_hit=int(other.hit),
                          control_week_roll=other.week_switch,distance=distances[i,j],
                          **{'control_'+c:other[c] for c in COLS},
                          **{'delta_sd_'+c:v for c,v in zip(COLS,delta[i,j])})
        yield record


def run():
    data = pd.read_csv(OIL/'eligible_gaps.csv',parse_dates=['session']).set_index('session')
    output = []
    for name in ('D13 Brent','Dated Brent'):
        z = data[(data.test==name)&~data.linked].sort_index()
        assert z.index.is_unique
        features = z[COLS].copy()
        features[['gap_pct','ovx']] = np.log(features[['gap_pct','ovx']])
        features /= features.std()
        for era,m in [('pre-2026',z.index.year<2026), ('2026',z.index.year==2026)]:
            for clean in (False,True):
                pairs = list(assign(z[m],features,clean))
                output.extend(dict(test=name,era=era,exclude_prior_rolls=clean,**r) for r in pairs)
                accepted = [r for r in pairs if r['accepted']]
                assert len(set(r['control'] for r in accepted))==len(accepted)
                print(name,era,clean,len(accepted),sum(r['hit'] for r in accepted),
                      sum(r['control_hit'] for r in accepted),
                      'discordant',sum(r['hit']>r['control_hit'] for r in accepted),
                      sum(r['hit']<r['control_hit'] for r in accepted))
    pd.DataFrame(output).to_csv(OIL/'distinct_matches.csv',index=False,float_format='%.9g')


if __name__ == '__main__':
    run()
