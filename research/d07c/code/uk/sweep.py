"""Every candidate and empty cell in the UK design, including all cost and expiry cases."""
from itertools import product

import numpy as np
import pandas as pd
from scipy.stats import t as student

from quotes import ENTRIES, EXITS, SCENARIOS, SCREENS, OUT, PRIMARY, save


def labels(z):
    x = z.revision_pp
    buckets = (x.gt(0),x.eq(.1),x.ge(.2),x.ge(.4),x.eq(0),x.lt(0))
    tests = (x.notna(),z.surprise_pp.gt(0),z.surprise_pp.le(0),z.weekday_end,~z.weekday_end,
             z.date.dt.month.eq(12),z.w.gt(0),z.w.le(0),z.ma50.eq(1)&z.ma200.eq(1),z.ma50.eq(0)&z.ma200.eq(0))
    for (b,select),(s,screen) in product(zip(SCENARIOS,buckets,strict=True),zip(SCREENS,tests,strict=True)):
        yield b,s,(select&screen).to_numpy()


def score(dates,values):
    """Quarterly releases are disjoint and farther apart than D07b's 7-day Bartlett lag."""
    assert not np.isnan(values).any()
    total = len(values)
    n = (3*total+9)//10
    held = values[total-n:]
    train = values[:total-n]
    test_dates = dates[total-n:]
    se = float(held.std(ddof=1)/np.sqrt(n)) if n>=2 and np.ptp(held)>0 else np.nan
    t = held.mean()/se if se>0 else np.nan
    p = student.sf(t,n-1) if np.isfinite(t) and n>=3 else 1.
    return dict(n=n, hits=(held>0).sum(), mean=held.mean() if n else np.nan,
                median=np.median(held) if n else np.nan, t=t, p_for_bh=p, se=se,
                n_all=total, mean_all=values.mean() if total else np.nan, hits_all=(values>0).sum(),
                mean_train=train.mean() if len(train) else np.nan,
                ex_best=np.sort(held)[:-1].mean() if n>=2 else np.nan,
                first=test_dates[0] if n else '', last=test_dates[-1] if n else '',
                held_dates='|'.join(test_dates), all_dates='|'.join(dates))


def variants():
    events = pd.read_csv(OUT/'calendar_history.csv', parse_dates=['date'])
    events = events.loc[events.era.eq('main')].reset_index(drop=True)
    assert events.date.diff().dt.days.dropna().gt(7).all()
    windows = pd.read_csv(OUT/'windows.csv.gz',parse_dates=['date'])
    mask_rows = list(labels(events))
    dated = events.date.dt.strftime('%Y-%m-%d').to_numpy()
    for (delay,cut),group in windows.groupby(['delay','cut'],sort=True):
        assert np.array_equal(group.date,events.date)
        ret = group.net.to_numpy()
        for bucket,screen,select in mask_rows:
            ok = select & np.isfinite(ret)
            anchor = (delay,cut,bucket,screen)==(30,'ny1700','up','all')
            neighbor = (15<=delay<=45 and cut in ('ny1600','ny1630','ny1700') and
                        bucket in ('up','up1','up2') and screen=='all' and not anchor)
            name = PRIMARY if anchor else f'uk_d{delay:03}_{cut}_{bucket}_{screen}'
            yield dict(variant=name,primary=anchor,neighbor=neighbor,instrument='EURGBP',
                       delay=delay,cut=cut,bucket=bucket,screen=screen,mult=np.nan,
                       eligible_dates=select.sum(), **score(dated[ok],ret[ok]))
    options = pd.read_csv(OUT/'options.csv.gz')
    for (cut,mult),x in options.groupby(['cut','mult']):
        for label in ('up','up1'):
            z = x if label=='up' else x.loc[x.revision_pp.eq(.1)]
            yield dict(variant=f'uk_put_{cut}_v{int(mult*100)}_{label}',
                       primary=False,neighbor=False,instrument='put_spread',
                       delay=30,cut=cut,bucket=label,screen='all',mult=mult,
                       eligible_dates=23 if label=='up' else 17,
                       **score(z.date.to_numpy(),z.net.to_numpy()))
    direct = pd.read_csv(OUT/'events.csv')
    yield dict(variant='uk_original_legs',primary=False,neighbor=False,instrument='D07_proxy',
               delay=30,cut='ny1700',bucket='up',screen='all',mult=np.nan,eligible_dates=23,
               **score(direct.date.to_numpy(),direct.proxy_net.to_numpy()))


def breadth(df):
    all_spot = df[df.instrument.eq('EURGBP')]
    near = all_spot[all_spot.neighbor]
    groups = {'full':all_spot, 'near':near,
              'local_any':near[near.bucket.eq('up')], 'local_small':near[near.bucket.eq('up1')],
              'local_large':near[near.bucket.eq('up2')],
              'upgrades_full':all_spot[all_spot.bucket.str.startswith('up')],
              'any_all_clocks':all_spot[(all_spot.bucket=='up') & (all_spot.screen=='all')],
              'small_all_clocks':all_spot[(all_spot.bucket=='up1') & (all_spot.screen=='all')]}
    for k,x in groups.items():
        y=x[x.n.ge(3)]
        yield dict(group=k,total=len(x), eligible=len(y),sparse=len(x)-len(y),
                   positive=int(y['mean'].gt(0).sum()), positive_pct=100*y['mean'].gt(0).mean(),
                   train_and_held=int((y['mean'].gt(0)&y.mean_train.gt(0)).sum()),
                   ex_best_positive=int(y.ex_best.gt(0).sum()), distinct_held_dates=y.held_dates.nunique(),
                   worst_held_mean=y['mean'].min(), median_held_mean=y['mean'].median(),
                   best_held_mean=y['mean'].max())


def main():
    frame = pd.DataFrame(variants())
    assert len(frame) == len(ENTRIES)*len(EXITS)*len(SCENARIOS)*len(SCREENS)+13
    assert frame.variant.is_unique and frame.primary.sum()==1 and frame.neighbor.sum()==62
    assert frame.p_for_bh.between(0,1).all()
    frame['unit']='%'
    frame['direction']=-1
    primary = pd.read_csv(OUT/'summary.csv').set_index('sample').loc['holdout']
    for field in ['n','hits','mean','median','t','se']:
        np.testing.assert_allclose(frame.loc[frame.primary,field],primary[field],atol=1e-10)
    save(frame, 'variants.csv.gz')
    report = pd.DataFrame(breadth(frame))
    save(report,'plateau.csv')
    save(frame.loc[(frame.delay==30)&(frame.cut=='ny1700')&(frame.screen=='all'),
                   ['variant','n_all','mean_all','n','hits','mean','median','ex_best','t','p_for_bh']],
         'reference.csv')
    print(report.to_string(index=False))


if __name__=='__main__':
    main()
