"""Calendar contrasts paired within year. Do not count nested categories twice."""
import numpy as np
import pandas as pd

from fx import TABLE, DIRECTIONS, save

SEED = 261227


def compare():
    df = pd.read_csv(TABLE/'fx_months.csv')
    turns = pd.read_csv(TABLE/'fx_turns.csv')
    rng = np.random.default_rng(SEED)
    comparisons = []
    for (s,p),data in df.groupby(['sample','pair']):
        d = DIRECTIONS[p]
        monthly = data.pivot(index='year',columns='month',values='ret_pct')
        other = [1,2,4,5,7,8,10,11]
        t = turns[(turns.pair==p)&(turns['sample']==s)].set_index('year').ret_pct
        levels = {'ordinary_end':monthly[other],'other_quarter':monthly[[3,6,9]],
                  'Dec_fixed':monthly[[12]],'Dec_actual':t.to_frame()}
        for a,b in [('other_quarter','ordinary_end'),('Dec_fixed','other_quarter'),
                    ('Dec_fixed','ordinary_end'),('Dec_actual','other_quarter')]:
            l,r = levels[a],levels[b]
            years = l.dropna().index.intersection(r.dropna().index)
            if not len(years):
                continue
            l,r = l.loc[years],r.loc[years]
            diff = (l*d>0).mean(axis=1)-(r*d>0).mean(axis=1)
            returns = d*(l.mean(axis=1)-r.mean(axis=1))
            ids = rng.integers(0,len(years),size=(10000,len(years)))
            lo,hi = np.quantile(diff.to_numpy()[ids].mean(axis=1),[.025,.975])
            a0,b0 = np.quantile(returns.to_numpy()[ids].mean(axis=1),[.025,.975])
            comparisons.append(dict(sample=s,pair=p,comparing=a,against=b,years=len(years),
                                    in_direction_lift_pp=100*diff.mean(),lift_lo=100*lo,lift_hi=100*hi,
                                    signed_return_difference_pct=returns.mean(),ret_lo=a0,ret_hi=b0,
                                    anchors='|'.join(map(str,years))))
    save('fx_calendar_contrasts',comparisons)


if __name__=='__main__':
    compare()
