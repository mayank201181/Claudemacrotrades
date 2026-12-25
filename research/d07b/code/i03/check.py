"""Read-only verification of the published gold files. No network or raw inputs."""
from math import ceil, comb, prod
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image
from scipy.stats import t as student

OUT = Path(__file__).resolve().parents[2] / 'i03'


def read(name, dates=None):
    return pd.read_csv(OUT / (name + '.csv'), parse_dates=dates)


def close(x, y):
    np.testing.assert_allclose(x, y, rtol=2e-8, atol=2e-8)


def check_stats(r, x):
    n = len(x)
    assert r.n == n == r.disjoint and r.lag_days == 60
    assert r.hits == (x.net > 0).sum()
    if n:
        close([r.hit_pct, r.mean, r.median, r.gross_mean, r.avg_cost, r.worst, r.best],
              [100 * r.hits / n, x.net.mean(), x.net.median(), x.gross.mean(),
               x.cost.mean(), x.net.min(), x.net.max()])
    # These annual windows are separated by far more than one HAC bandwidth.
    if n > 1:
        assert x.entry.sort_values().diff().dropna().dt.days.min() > 60
        se = x.net.std(ddof=1) / np.sqrt(n)
        t = x.net.mean() / se
        close([r.se, r.t, r.p], [se, t, student.sf(t, n - 1)])
    else:
        assert pd.isna(r.t) and pd.isna(r.p)


def subgroup(x, r):
    if r.split == 'drop_best':
        best = x.net.idxmax()
        assert x.at[best, 'date'] == pd.Timestamp(r.dropped)
        return x.drop(best)
    label = r.bucket
    if r.split == 'decade':
        return x[(x.date.dt.year // 10) * 10 == int(label[:-1])]
    if r.split == 'w':
        return x[x.w > 0] if label == 'up' else x[x.w <= 0]
    if r.split in ('ma50', 'ma200'):
        col = x[r.split]
        return x[col.isna()] if label == 'unknown' else x[col == int(label == 'above')]
    assert r.split == 'trend'
    if label == 'unknown':
        return x[x.ma50.isna() | x.ma200.isna()]
    flags = {'below_both': (0, 0), 'above_both': (1, 1),
             'above_50_only': (1, 0), 'above_200_only': (0, 1)}
    a, b = flags[label]
    return x[(x.ma50 == a) & (x.ma200 == b)]


def matched_audit(cells, summary):
    a = read('matched_exact').iloc[0]
    freq = read('matched_histogram')
    matched = cells.query("variant == 'gold_up63' and sample == 'holdout' and null == 'matched'")
    hold = summary.query("variant == 'gold_up63' and sample == 'holdout'").iloc[0]
    assert a.combinations == prod(comb(r.pool, r.events) for r in matched.itertuples())
    assert a.combinations == freq['count'].sum() == 24033240
    assert a.at_least == freq.loc[freq.lower >= a.mean_pct, 'count'].sum() == 2029948
    assert a.dates == 105 and a.dates_overlapping_holdout == 56
    close(a.at_least / a.combinations, a.exact_p)
    close(a.mean_pct, hold['mean'])
    close(a.mc_p, hold.matched_p)
    assert a.exact_p > .05 and a.mc_p > .05 and hold.shuffle_p <= .05
    assert abs(a.exact_p - a.mc_p) < 6 * a.mc_se


def check():
    dates = ['date', 'entry', 'exit', 'year_end', 'rate_date', 'base_date']
    evt = read('events', dates)
    cal = read('calendar', ['entry', 'year_end', 'exit'])
    assert cal.entry.dt.year.tolist() == list(range(1975, 2026))
    assert cal.loc[cal.fixed_hour.isna(), 'entry'].dt.year.tolist() == [1976, 2024, 2025]
    assert (evt.date == evt.entry).all() and (evt.base_date < evt.rate_date).all()
    assert (evt.rate_date < evt.entry).all() and (evt.entry < evt.year_end).all()
    assert (evt.year_end < evt.exit).all() and evt.date.dt.month.eq(12).all()
    assert evt.date.dt.day.between(19, 21).all() and evt.exit.dt.month.eq(1).all()
    assert (evt.exit.dt.year == evt.entry.dt.year + 1).all()
    assert (evt.sessions.astype(str) + 'd' == evt.stratum).all()
    assert (evt.era.eq('pre') == (evt.date.dt.year < 2000)).all()
    assert evt.cost.gt(0).all() and evt.direction.eq(1).all() and evt.unit.eq('%').all()
    close(evt.gross - evt.cost, evt.net)
    assert not evt.duplicated(['variant', 'date']).any()

    base = evt[evt.variant == 'gold_calendar'].sort_values('entry')
    assert base.entry.tolist() == cal.entry.tolist()
    close(base.bp63, cal.bp63)
    up = base.bp63 > 0
    included = set(cal.entry[cal.fixed_hour.notna()])
    membership = {
        'gold_calendar': base.bp63.notna(), 'gold_up63': up, 'gold_not_up63': ~up,
        'gold_up63_z_high': up & (base.z21 > 1), 'gold_up63_z_other': up & (base.z21 <= 1),
        'gold_up63_april': up & base.entry.isin(included),
    }
    summary, cells, splits = read('summary'), read('cells'), read('robustness')
    assert set(evt.variant) == set(membership) == set(summary.variant)
    assert len(summary) == 24 and not summary.duplicated(['variant', 'sample']).any()
    for variant, mask in membership.items():
        x = evt[evt.variant == variant].sort_values('date')
        assert x.date.tolist() == base.date[mask].tolist()
        values = ['bp63', 'bp21', 'w', 'm', 'z21', 'ma50', 'ma200']
        if variant != 'gold_up63_april':
            values.extend(['net', 'cost'])
        close(x[values], base.loc[mask, values])
        main = x[x.era == 'main']
        h = ceil(.3 * len(main))
        assert main['sample'].tolist() == ['is'] * (len(main) - h) + ['holdout'] * h
        for r in summary[summary.variant == variant].itertuples():
            s = main if r.sample == 'main' else x[x['sample'] == r.sample]
            check_stats(r, s)
            groups = splits[(splits.variant == variant) & (splits['sample'] == r.sample)]
            for row in groups.itertuples():
                check_stats(row, subgroup(s, row))
            support = cells[(cells.variant == variant) & (cells['sample'] == r.sample)]
            for kind in ('matched', 'shuffle'):
                table = support[support.null == kind]
                assert table.events.sum() == len(s) and table.non_events.gt(0).all()
                assert getattr(r, kind + '_draws') == 1000
                below = getattr(r, kind + '_below')
                ties = getattr(r, kind + '_tied')
                close(getattr(r, kind + '_rank'), (below + .5 * ties) / 10)
                close(getattr(r, kind + '_p'), (1001 - below) / 1001)
    matched_audit(cells, summary)

    audit = read('proxy_audit', ['entry'])
    assert audit.entry.dt.year.tolist() == list(range(1999, 2023))
    close(audit.sign_match, (np.sign(audit.tips_bp63) == np.sign(audit.proxy_bp63)).astype(int))
    close(audit.up_match, ((audit.tips_bp63 > 0) == (audit.proxy_bp63 > 0)).astype(int))
    assert audit.up_match.iloc[1:].sum() == 12 and audit.sign_match.iloc[1:].sum() == 11
    joint = base[up & (base.bp21 < 0) & base.era.eq('main')]
    assert len(joint) == 4 and joint.z21.gt(1).all()
    live = read('current').iloc[0]
    assert live.pre == live.same_real_date == live.late_released == '2026-12-18'
    close(live.same_real63_bp, 100 * (live.same_real_pct - live.same_real63_base))
    close(live.same_real21_bp, 100 * (live.same_real_pct - live.same_real21_base))
    close(live.next_z21_gain, 100 * (live.next_z21_cross / live.level - 1))
    assert live.level < live.mean50 < live.mean200 and live.zm < 1
    with Image.open(OUT.parent / 'charts' / 'i03.png') as image:
        assert image.width >= 1400 and image.height >= 740
        image.verify()
    print(f'Gold verified · {len(cal)} calendars, {len(evt)} event rows, '
          f'{len(summary)} summaries, {len(splits)} stability checks, {len(cells)} null cells')


if __name__ == '__main__':
    check()
