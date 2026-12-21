"""Apply the frozen cross-item family and grade the prespecified primaries."""
from __future__ import annotations

import itertools
from pathlib import Path

import numpy as np
import pandas as pd

from inference import ROOT, SAMPLES, bh, export
from inputs_d07 import FREEZE, git, verify

PRIMARY = {'i01': 'eurgbp_up', 'i02': 'dxy_daily_10', 'i03': 'gold_up63',
           'i04': 'i04_k10_h60', 'i05': 'wti_1824', 'i06': 'tw20'}
SPECS = {
    'i01': {f'{a}_{r}{c}' for a, r, c in itertools.product(
        ['eurgbp', 'gbpusd', 'uk2y'], ['up', 'up1', 'up2', 'flat', 'down', 'down1', 'down2'],
        ['', '_ca', '_no_ca'])},
    'i02': {f'{a}_{h}{s}' for a, h, s in itertools.product(
        ['dxy_daily', 'dxy_ny17', 'basket_ny17', 'eurusd_ny17', 'eurusd_native'],
        [10, 20], ['', '_stop'])},
    'i03': {'gold_up63', 'gold_up63_z_high', 'gold_up63_z_other', 'gold_calendar',
            'gold_not_up63', 'gold_up63_april'},
    'i04': {f'i04_{a}{d}_h{h}' for a, d, h in itertools.product('kdf', [10, 11], [20, 60])},
    'i05': {'wti_1824', 'wti_other', 'wti_excess', 'wti_liquidity', 'wti_fixed', 'wti_next', 'wti_wide'},
    'i06': {a + s for a, s in itertools.product(['tw20', 'twye'], ['', '_chip', '_clear'])},
}
assert sum(map(len, SPECS.values())) == 114


def freeze_index():
    paths = ['rules.md'] + [f'{key}/rules.md' for key in PRIMARY]
    stamp = git('show', '-s', '--format=%cI', FREEZE).decode().strip()
    return pd.DataFrame([dict(file=k, commit=FREEZE, committed_utc=pd.Timestamp(stamp).tz_convert('UTC').isoformat(),
                              git_blob=git('rev-parse', f'{FREEZE}:research/d07b/{k}').decode().strip())
                         for k in paths])


def read(item, table):
    return pd.read_csv(ROOT / item / (table + '.csv'))


def collect():
    frames = []
    for item, primary in PRIMARY.items():
        d = read(item, 'summary')
        keys = set(itertools.product(SPECS[item], SAMPLES))
        if set(zip(d.variant, d['sample'])) != keys or len(d) != len(keys):
            raise ValueError(f'{item}: discrepancy in the registered family')
        held = d[d['sample'].eq('holdout')].copy()
        held.insert(0, 'item', item)
        held.insert(2, 'primary', held.variant.eq(primary))
        frames.append(held)
    df = pd.concat(frames, ignore_index=True)
    df['p_for_bh'] = df.p.where((df.n >= 3) & df.p.notna(), 1.)
    df['q'] = bh(df.p_for_bh)
    df['bh10'] = df.q <= .10
    df['positive_holdout'] = (df.n >= 3) & df['mean'].gt(0) & df['median'].gt(0)
    df['both_nulls'] = (df.n >= 3) & df.matched_p.le(.05) & df.shuffle_p.le(.05)
    return df[['item', 'variant', 'primary', 'description', 'direction', 'unit',
               'first', 'last', 'n', 'disjoint', 'hits', 'hit_pct', 'mean', 'median', 't', 'se',
               'matched_rank', 'shuffle_rank', 'matched_p', 'shuffle_p', 'p', 'p_for_bh', 'q',
               'positive_holdout', 'both_nulls', 'bh10']]


def primary_grade(h, n, f, robust, count, mean):
    gates = int(h) + int(n) + int(f)
    if gates == 3 and robust:
        return 'A'
    if gates >= 2:
        return 'B'
    if gates == 0 and count >= 3 and mean <= 0:
        return 'D'
    return 'C'


def grades(family):
    rows = []
    for y in family[family.primary].itertuples(index=False):
        item = y.item
        summary = read(item, 'summary')
        x = summary[summary.variant.eq(y.variant)].set_index('sample')
        checks = read(item, 'robustness')
        r = checks.loc[checks.variant.eq(y.variant)]
        drop = r[r.split.eq('drop_best')].set_index('sample')['mean']
        groups = r[(r['sample'] == 'main') & (r.n >= 3) & (r.split != 'drop_best') & (r.bucket != 'unknown')]
        failed = [f'{a.split}={a.bucket}' for a in groups.itertuples() if a.mean <= 0]
        if not x.at['is', 'mean'] > 0:
            failed.append('training mean')
        if y.disjoint < 3:
            failed.append('fewer than 3 disjoint holds')
        for k in ('main', 'holdout'):
            if not drop.get(k, np.nan) > 0:
                failed.append(k + ' ex best')
        # Gold uses an inflation proxy and London spot. Early EIA dates are a bulletin proxy.
        comparable = item not in ('i03', 'i05') and x.at['pre', 'n'] >= 3
        if comparable and x.at['pre', 'mean'] <= 0:
            failed.append('earlier direct history')
        grade = primary_grade(y.positive_holdout, y.both_nulls, y.bh10, not failed, y.n, y.mean)
        rows.append(dict(item=item, variant=y.variant, grade=grade,
                         holdout_pass=y.positive_holdout, null_pass=y.both_nulls,
                         bh_pass=y.bh10, q=y.q, robustness_pass=not failed,
                         main_ex_best_mean=drop.get('main'), held_ex_best_mean=drop.get('holdout'),
                         failed_checks=' | '.join(failed)))
    return pd.DataFrame(rows)


if __name__ == '__main__':
    verify()
    f = collect()
    g = grades(f)
    export(freeze_index(), ROOT / 'freeze.csv')
    export(f, ROOT / 'variants.csv')
    export(g, ROOT / 'grades.csv')
    print(g.to_string(index=False))
    print(f'BH 10% · {int(f.bh10.sum())}/{len(f)}')
    print(f.loc[f.bh10, ['item', 'variant', 'n', 'p', 'q']].to_string(index=False))
