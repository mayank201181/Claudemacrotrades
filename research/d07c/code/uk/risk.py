"""Intraday adverse moves, recovery and put spread expiry economics."""
import itertools

import numpy as np
import pandas as pd
from scipy.special import ndtr

from quotes import OUT, SPREAD, minute, save, spot

VOL_MULTIPLES = (1.0, 1.2, 1.5)
CUTS = ('ny1700','ny1000')
WIDTH = .005


def path(e):
    _, _, start, finish = spot.clocks(e.date)
    a, b = int(start.timestamp())-60, int(finish.timestamp())-60
    bars = minute(e.date.strftime('%Y-%m')).loc[a:b]
    assert bars.index[0]==a and 0 <= b-bars.index[-1] <= 240
    current = bars.close.to_numpy()
    np.testing.assert_allclose(current[[0,-1]], [e.spot, e.end_mark], atol=1e-10)
    times = (bars.index.to_numpy()-a)//60
    j = int(np.argmax(current))
    # Exclude high of the minute whose *close* is our entry. Last active bar is observed.
    high = bars.high.iloc[1:].max()
    inside = np.flatnonzero((current<=current[0]) & (times>times[j]))
    breakeven = int(times[inside[0]]) if j and len(inside) else np.nan
    status = 'no dip' if not j else 'unhealed' if not inside.size else 'recovered'
    gap = np.diff(np.r_[times, e.span_minutes+1]).max()-1
    # Indexing by timestamp avoids counting minutes without trades as instant recovery.
    row = dict(date=e.date, sample=e.sample, revision_pp=e.revision_pp, trade_net_pct=e.net,
               trade_net_pips=e.net_pips, minutes=e.span_minutes, bars_after_entry=len(bars)-1,
               missing_minutes=e.span_minutes-len(bars)+1, largest_gap_minutes=gap,
               mae_pct=100*(current[j]/current[0]-1), mae_pips=1e4*(current[j]-current[0]),
               high_stress_pips=max(0,1e4*(high-current[0])), mfe_pips=1e4*(current[0]-current.min()),
               trough_after_entry_min=times[j], recovery_after_entry_min=breakeven,
               minutes_from_trough=breakeven-times[j], status=status)
    timeline = pd.DataFrame(dict(date=e.date, minute=times, short_gross_pips=1e4*(current[0]-current)))
    return row,timeline


def put_value(k, stdev):
    """Black European put divided by entry spot. Unit forward and discount."""
    d1 = -np.log(k)/stdev + .5*stdev
    return k*ndtr(stdev-d1) - ndtr(-d1)


def debit(s, minutes, sigma):
    v = sigma*np.sqrt(minutes/(252*1440))
    return s*(put_value(1.,v)-put_value(1.-WIDTH,v))+SPREAD


def spreads(events, windows):
    rows = []
    eligible = windows.loc[windows.delay.eq(30) & windows.cut.isin(CUTS) & windows.net.notna()]
    for x in eligible.merge(events[['date','pre','revision_pp','rv20']], on='date',
                            validate='many_to_one').itertuples():
        for mult in VOL_MULTIPLES:
            cost = debit(x.spot, x.span_minutes, mult*x.rv20)
            intrinsic = np.clip(x.spot-x.end_mark,0,WIDTH*x.spot)
            assert 0<cost<WIDTH*x.spot and x.pre<x.date
            rows.append(dict(date=x.date, revision_pp=x.revision_pp, cut=x.cut, minutes=x.span_minutes,
                             vol_date=x.pre, rv20_pct=100*x.rv20, mult=mult, vol_pct=100*x.rv20*mult,
                             spot=x.spot, low_strike=(1.-WIDTH)*x.spot, end_mark=x.end_mark,
                             charge_pips=SPREAD*1e4, debit_pips=1e4*cost,
                             intrinsic_pips=1e4*intrinsic, net_pips=1e4*(intrinsic-cost),
                             max_gain_pips=1e4*(WIDTH*x.spot-cost), net=100*(intrinsic-cost)/x.spot,
                             multiple_R=intrinsic/cost-1))
    z = pd.DataFrame(rows).sort_values(['date','cut','mult'])
    save(z,'options.csv.gz')
    summaries = []
    reference = pd.read_csv(OUT/'state.csv').set_index('asset').loc['EURGBP','level']
    for (cut,mult), frame in z.groupby(['cut','mult']):
        for condition in ['up','up1']:
            x = frame if condition=='up' else frame.loc[frame.revision_pp.eq(.1)]
            for label in ['main','holdout']:
                y = x if label=='main' else x.tail((3*len(x)+9)//10)
                at_reference = y.intrinsic_pips*reference/y.spot
                summaries.append(dict(cut=cut, mult=mult, condition=condition, sample=label, n=len(y),
                                      hits=int(y.net.gt(0).sum()), full_losses=int(y.intrinsic_pips.eq(0).sum()),
                                      debit_pips_mean=y.debit_pips.mean(), mean_net_pips=y.net_pips.mean(),
                                      median_net_pips=y.net_pips.median(), mean_net_pct=y.net.mean(),
                                      gross_pips_at_ref_mean=at_reference.mean(),
                                      gross_pips_at_ref_median=at_reference.median(),
                                      gross_pips_at_ref_ex_best=at_reference.nsmallest(len(y)-1).mean(),
                                      mean_R=y.multiple_R.mean(), median_R=y.multiple_R.median(),
                                      max_net_pips=y.net_pips.max(), min_net_pips=y.net_pips.min(),
                                      mean_ex_best_pips=y.net_pips.nsmallest(len(y)-1).mean()))
    save(pd.DataFrame(summaries),'option_summary.csv')
    return z


def scenario():
    state = pd.read_csv(OUT/'state.csv').iloc[0]
    assert state.asset=='EURGBP'
    rv, s = state.rv20_pct/100, state.level
    when = pd.Timestamp(pd.read_csv(OUT/'calendar.csv').iloc[0].release_utc)
    rows = []
    for hour,mult in itertools.product((10,17), VOL_MULTIPLES):
        expiry = pd.Timestamp(f'{when:%F} {hour}:00', tz='America/New_York')
        rem = int((expiry-when).total_seconds()/60)-30
        total = debit(s,rem,rv*mult)
        rows.append(dict(reference_date=state.date, reference=s, entry_utc=(when+pd.Timedelta(minutes=30)).isoformat(),
                         expiry_utc=expiry.tz_convert('UTC').isoformat(), cut=f'ny{hour}00', minutes=rem,
                         strike_hi=s, strike_lo=(1-WIDTH)*s, mult=mult, model_vol_pct=rv*mult*100,
                         debit_pips=total*1e4, package_pips=SPREAD*1e4,
                         break_even=s-total, cap_gain_pips=(s*WIDTH-total)*1e4,
                         max_r=s*WIDTH/total-1))
    save(pd.DataFrame(rows),'scenario.csv')


def main():
    events = pd.read_csv(OUT/'events.csv',parse_dates=['date','pre'])
    windows = pd.read_csv(OUT/'windows.csv.gz',parse_dates=['date'])
    rows, trails = zip(*(path(row) for row in events.itertuples()))
    z = pd.DataFrame(rows)
    save(z,'paths.csv')
    save(pd.concat(trails,ignore_index=True),'trajectories.csv.gz')
    rows = []
    for name,x in [('main',z),('held',z[z['sample'].eq('holdout')]),
                   ('small',z[z.revision_pp.eq(.1)]),('small_held',z[z.revision_pp.eq(.1)].tail((3*z.revision_pp.eq(.1).sum()+9)//10)),
                   ('december',z[z.date.dt.month.eq(12)])]:
        healed = x[x.status.eq('recovered')].minutes_from_trough
        rows.append(dict(sample=name, n=len(x), dips=int(x.mae_pips.gt(0).sum()),
                         median_pips=x.mae_pips.median(), p75_pips=x.mae_pips.quantile(.75),
                         p90_pips=x.mae_pips.quantile(.9), max_pips=x.mae_pips.max(),
                         max_high_pips=x.high_stress_pips.max(), worst_date=x.loc[x.mae_pips.idxmax(),'date'],
                         recovered=len(healed), censored=x.status.eq('unhealed').sum(),
                         median_repair_min=healed.median(), p90_repair_min=healed.quantile(.90)))
    save(pd.DataFrame(rows), 'path_summary.csv')
    spreads(events, windows)
    scenario()


if __name__=='__main__':
    main()
