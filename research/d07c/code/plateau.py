"""Post-hoc overlap audit. Recount the existing held trades, never change the trading rules."""
import numpy as np
import pandas as pd

from pins import ROOT, verify

KEY = {'uk': 'GDP date', 'gold': 'December year', 'korea': 'first sale of same run'}


def korean(run, x):
    blocks = run[(run.age == x.age) & (run.delay == x.delay)]
    g = blocks[blocks.prior.le(blocks[f'avg{x.fast}']) & blocks.prior.le(blocks[f'avg{x.slow}'])]
    done = g[g[f'end{x.horizon}'].notna()]
    assert len(done) == x.n_all and x.n == (3*len(done)+9)//10
    held = done.tail(x.n)
    assert held.run.is_unique
    r = 100 * (held[f'end{x.horizon}']/held.level - 1) - .02
    np.testing.assert_allclose(r.mean(), x.mean)
    assert held.start.is_unique and held.start.notna().all()
    return '|'.join(held.start), (r.sum()-r.max())/(x.n-1)


def overlap():
    verify()
    anchors = pd.read_csv(ROOT/'korea/sweep_inputs.csv.gz').sort_values(['delay','date'])
    anchors['run'] = anchors.date.where(anchors.age.eq(5)).groupby(anchors.delay).ffill()
    grouped = anchors[anchors.age.between(5,11)].groupby(['delay','run']).age
    assert grouped.agg(lambda s: list(s) == list(range(5, 5+len(s)))).all()
    summary, details = [], []
    for block, key in KEY.items():
        v = pd.read_csv(ROOT/block/'variants.csv.gz')
        near = v[v.neighbor & v.n.ge(3)]
        rows = []
        for x in near.itertuples(index=False):
            if block == 'uk':
                labels, ex_best = x.held_dates, x.ex_best
            elif block == 'gold':
                labels, ex_best = x.held_years, x.drop_best
            else:
                labels, ex_best = korean(anchors, x)
            assert len(set(labels.split('|'))) == x.n
            rows.append(dict(block=block, key=key, variant=x.variant, n=x.n, units=labels,
                             mean=x.mean, held_ex_best=ex_best))
        f = pd.DataFrame(rows)
        sets = [set(x.split('|')) for x in f.units]
        summary.append(dict(block=block, key=key, eligible=len(f), positive=f['mean'].gt(0).sum(),
                            after_drop=f.held_ex_best.gt(0).sum(), unique_subsets=f.units.nunique(),
                            union=len(set.union(*sets)), overlap_all=len(set.intersection(*sets)),
                            all_share='|'.join(sorted(set.intersection(*sets))),
                            held_n_min=f.n.min(), held_n_max=f.n.max(),
                            low=f['mean'].min(), middle=f['mean'].median(), high=f['mean'].max()))
        details.extend(rows)
    pd.DataFrame(details).to_csv(ROOT/'neighbors.csv.gz', index=False, float_format='%.14g',
                                 compression={'method': 'gzip', 'mtime': 0})
    table = pd.DataFrame(summary)
    table.to_csv(ROOT/'overlap.csv', index=False, float_format='%.14g')
    print(table.to_string(index=False))


if __name__ == '__main__':
    overlap()
