"""Fixed-rule diagnostics. No different direction, trading screen or optimized exit."""
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parents[2] / 'uk'


def exact():
    """Enumerate the D07b reserve calendar, keeping both clock and weekday."""
    x = pd.read_csv(OUT/'held_pool.csv.gz', parse_dates=['date'])
    x['weekday'] = x.date.dt.weekday
    x['month'] = x.date.dt.month
    y = x[x.actual]
    summed = np.zeros(1)
    for (clock,weekday,month),h in y.groupby(['stratum','weekday','month']):
        v = x[(~x.actual)&(x.stratum==clock)&(x.weekday==weekday)&(x.month==month)].net
        possibilities = [sum(s) for s in combinations(v,len(h))]
        summed = np.add.outer(summed,possibilities).ravel()
    draws = summed/len(y)
    actual = y.net.mean()
    ge = int((draws>=actual-1e-12).sum())
    return dict(held=len(y),observed=actual,expected=draws.mean(),sets=len(draws),ge=ge,p=ge/len(draws),
                p05=np.quantile(draws,.05),p95=np.quantile(draws,.95))


def cohorts():
    u = pd.read_csv(OUT/'events.csv',parse_dates=['date'])
    small = u[u.revision_pp.eq(.1)]
    held = u[u['sample'].eq('holdout')]
    before = u[u['sample'].eq('is')]
    dec = u[u.date.dt.month.eq(12)]
    for k, z in [('is',before),('main',u),('held',held),
                 ('small',small),('small_held',small.tail((len(small)*3+9)//10)),
                 ('held_small_only',held[held.revision_pp.eq(.1)]),
                 ('held_large_only',held[held.revision_pp.gt(.1)]),
                 ('dec',dec),('dec_small',dec[dec.revision_pp.eq(.1)])]:
        win,loss = z[z.net>0],z[z.net<0]
        yield dict(cohort=k,n=len(z),hits=len(win),mean_pct=z.net.mean(),median_pct=z.net.median(),
                   mean_net_pips=z.net_pips.mean(),median_net_pips=z.net_pips.median(),
                   pos_pips=win.net_pips.mean(),neg_pips=loss.net_pips.mean(),
                   avg_win_to_loss=-win.net_pips.mean()/loss.net_pips.mean(),
                   break_even_cost_pips=-z.gross_pips.mean(),
                   ex_best_pips=z.net_pips.nsmallest(len(z)-1).mean(),
                   share_sum_held=z.net.sum()/held.net.sum() if k.startswith('held') else np.nan,
                   n_07=z.stratum.eq('07:00').sum(), last_weekday=z.weekday_end.sum(),
                   dates='|'.join(z.date.dt.strftime('%Y-%m-%d')))


def main():
    pd.DataFrame([exact()]).to_csv(OUT/'exact_matched.csv',index=False,float_format='%.12g')
    pd.DataFrame(cohorts()).to_csv(OUT/'cohorts.csv',index=False,float_format='%.12g')


if __name__=='__main__':
    main()
