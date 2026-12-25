"""One D07c family. Use the pinned D07b adjustment and grade decision on replay."""
from __future__ import annotations

from io import BytesIO
import numpy as np
import pandas as pd
from scipy.stats import t as student

from pins import ROOT, PREVIOUS, git, verify

BLOCKS = ['uk', 'controls', 'g10', 'gold', 'korea']
# Primary keys, D07 scan labels and the size of each fixed local box, excluding its center.
LEADS = {
    'uk': ('eurgbp_up', 'EURGBP', 62),
    'gold': ('gold_up63', 'Gold', 80),
    'korea': ('i04_k10_h60', 'KOSPI', 161),
}
COLUMNS = ['variant', 'primary', 'neighbor', 'unit', 'direction', 'n_all', 'mean_all',
           'n', 'hits', 'mean', 'median', 'se', 't', 'p_for_bh']


def write(x, name):
    x.to_csv(ROOT/name, index=False, float_format='%.15g',
             compression={'method': 'gzip', 'mtime': 0} if name.endswith('.gz') else None)


def load_trials():
    trials = []
    for block in BLOCKS:
        x = pd.read_csv(ROOT/block/'variants.csv.gz', usecols=COLUMNS)[COLUMNS]
        assert x.variant.is_unique and x.variant.notna().all()
        assert x.primary.dtype == x.neighbor.dtype == bool
        assert x.loc[x.primary, 'variant'].tolist() == ([LEADS[block][0]] if block in LEADS else [])
        assert x.neighbor.sum() == (LEADS[block][2] if block in LEADS else 0)
        assert not (x.neighbor & x.primary).any()
        assert x.hits.between(0, x.n).all() and x.n.between(0, x.n_all).all()
        p = np.where((x.n >= 3) & np.isfinite(x.t), student.sf(x.t, x.n-1), 1.)
        np.testing.assert_allclose(x.p_for_bh, p, rtol=1e-9, atol=1e-11)
        x.insert(0, 'block', block)
        trials.append(x)
    r = pd.concat(trials, ignore_index=True)
    assert r.variant.is_unique
    return r


def tabulate(x):
    rows = []
    for tag, z in [*x.groupby('block', sort=False), ('all', x)]:
        tested = z[(z.n >= 3) & z.t.notna()]
        rows.append(dict(block=tag, registered=len(z), tested=len(tested),
                         assigned_one=len(z)-len(tested), positive=int((tested['mean'] > 0).sum()),
                         bh10=int(z.bh10.sum()), by10=int((z.q_by <= .10).sum()),
                         testable_bh10=int((z.q_if_testable_only <= .10).sum()),
                         min_p=z.p_for_bh.min(), min_q=z.q.min()))
    return pd.DataFrame(rows)


def grade(x, decision):
    """Mirror D07b family.grades with separate tables and one proxy pre-sample."""
    selected = pd.read_csv(ROOT/'selection/summary.csv')
    old = pd.read_csv(BytesIO(git('cat-file', 'blob',
                                  PREVIOUS['D07b']+':research/d07b/grades.csv'))).set_index('variant')
    rows = []
    for block, (variant, label, _) in LEADS.items():
        z = x[x.block == block]
        y = z[z.primary].squeeze(axis=0)
        r = pd.read_csv(ROOT/block/('robustness.csv' if block == 'uk' else 'robustness.csv.gz'))
        s = pd.read_csv(ROOT/block/('summary.csv' if block == 'uk' else 'primary.csv'))
        s = s[s.variant == variant].set_index('sample')
        # London survey proxies are a separately logged pre-test, never a direct sample.
        expected = {'is', 'holdout', 'main'} | (set() if block == 'gold' else {'pre'})
        assert s.index.is_unique and set(s.index) == expected
        h = s.loc['holdout']
        for field in ('n','hits','mean','median','se','t'):
            assert np.isclose(y[field], h[field], rtol=1e-9), (block, field)
        r = r[r.variant == variant]
        drop = r[r.split == 'drop_best'].set_index('sample')['mean']
        groups = r[(r['sample'] == 'main') & (r.n >= 3) & (r.split != 'drop_best')
                   & (r.bucket != 'unknown')]
        gaps = [f'{u.split}={u.bucket}' for u in groups.itertuples() if u.mean <= 0]
        if not s.at['is', 'mean'] > 0:
            gaps.append('training mean')
        if h.disjoint < 3:
            gaps.append('fewer than 3 disjoint holds')
        for k in ('main', 'holdout'):
            if not drop.get(k, np.nan) > 0:
                gaps.append(k + ' ex best')
        if block != 'gold' and s.at['pre', 'n'] >= 3 and s.at['pre', 'mean'] <= 0:
            gaps.append('earlier direct history')
        hold = h.n >= 3 and h['mean'] > 0 and h['median'] > 0
        nulls = h.n >= 3 and h.matched_p <= .05 and h.shuffle_p <= .05
        passed = decision(hold, nulls, y.bh10, not gaps, h.n, h['mean'])
        scan = selected.loc[(selected['mode'] == 'wild_july') & (selected.name == label)
                            & (selected.benchmark == 'scan_best')].squeeze(axis=0)
        assert scan.trials == 1000
        near = z[z.neighbor & (z.n >= 3)]
        rows.append(dict(block=block, variant=variant, prior_grade=old.at[variant, 'grade'],
                         grade=passed, H=hold, N=nulls, F=y.bh10, robustness=not gaps,
                         gaps=' | '.join(gaps), held_n=int(h.n), hits=int(h.hits),
                         mean=h['mean'], median=h['median'], disjoint=int(h.disjoint),
                         training_mean=s.at['is','mean'], main_ex_best=drop['main'],
                         held_ex_best=drop['holdout'], matched_p=h.matched_p,
                         shuffled_p=h.shuffle_p, p=y.p_for_bh, prior_q=old.at[variant,'q'],
                         q=y.q, q_by=y.q_by, q_if_testable_only=y.q_if_testable_only,
                         scan_label=label, scan_rank_pct=scan.rank_pct,
                         scan_p=scan.p, neighbors=int(z.neighbor.sum()), eligible=len(near),
                         positive=int((near['mean'] > 0).sum()),
                         plateau_pct=100*(near['mean'] > 0).mean()))
    return pd.DataFrame(rows)


def main():
    verify()
    from family import primary_grade
    from inference import bh

    f = load_trials()
    f['q'] = bh(f.p_for_bh)
    f['bh10'] = f.q <= .10
    # Arbitrary-dependence sensitivity only. This column never changes the frozen grade.
    f['q_by'] = np.minimum(1., f.q * (1/np.arange(1, len(f)+1)).sum())
    # Post-hoc denominator sensitivity. H/N/F always use the full family above.
    testable = f.n.ge(3) & f.t.notna()
    f.loc[testable, 'q_if_testable_only'] = bh(f.loc[testable, 'p_for_bh'])
    g = grade(f, primary_grade)
    b = tabulate(f)
    write(f, 'variants.csv.gz')
    # Expose shared calendars and capped option outcomes among passing cells.
    survivors = f[f.bh10].copy()
    gold = pd.read_csv(ROOT/'gold/variants.csv.gz', usecols=['variant','family','held_years'])
    survivors = survivors.merge(gold, on='variant', how='left', validate='1:1')
    write(survivors.sort_values(['q','variant']), 'bh10.csv')
    write(g, 'grades.csv')
    write(b, 'counts.csv')
    print(b.to_string(index=False))
    print(g.to_string(index=False))


if __name__ == '__main__':
    main()
