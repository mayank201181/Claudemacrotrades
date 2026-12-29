"""Shuffle the frozen payroll conditions and price the full D15 choice set."""
import ast
from collections import defaultdict
from io import BytesIO
from pathlib import Path
import subprocess

import numpy as np
import pandas as pd
from scipy.stats import hypergeom

ROOT = Path(__file__).resolve().parents[1]
REV = '6bec1974e2bba9f2a9a40d0bf46d443cf84b06ac'
DRAWS = 20_000
SEED = 29121523
TARGETS = {'yen': ('USDJPY', 'to_c'), 'gold': ('Gold', 'c2')}
CUTS = (25, 50, 75, 100)


def original(name):
    return subprocess.check_output(['git', 'show', REV + ':research/d15/' + name], cwd=ROOT)


def definitions():
    """Use the pinned scan's actual masks. Do not execute input downloads or rerun the scan."""
    tree = ast.parse(original('code/t01_scan.py'))
    defs = [n for n in tree.body if (
        isinstance(n, ast.FunctionDef) and n.name in {'labelled', 'splits'}
        or isinstance(n, ast.Assign) and n.targets[0].id in {'WINDOWS', 'USD', 'CUTS'})]
    namespace = {'pd': pd, 'np': np}
    exec(compile(ast.Module(body=defs, type_ignores=[]), 'D15/t01_scan.py', 'exec'), namespace)
    return namespace['splits'], list(namespace['WINDOWS'])


def panels():
    x = pd.read_csv(BytesIO(original('t01_paths.csv')), parse_dates=['date'])
    x = x.set_index('date')
    panel = {a: g.sort_index() for a, g in x.groupby('asset')}
    assert len(panel) == 5 and len(panel['Gold']) == 239
    for g in panel.values():
        assert g.index.is_unique and g.jobs.equals(panel['Gold'].jobs)
        assert (g.d2.isna() | (pd.to_datetime(g.d2).dt.year == g.index.year)).all()
    return panel


def single_sample(name, frame, leg, rng):
    complete = frame[leg].notna()
    if name == 'yen':
        complete &= frame.h1.lt(0)
    y = frame.loc[complete, leg].gt(0).to_numpy()
    miss = frame.jobs[complete].le(-50).to_numpy()
    ordinary = frame.jobs[complete].abs().lt(50).to_numpy()
    n = int(miss.sum())
    k = int(y[miss].sum())
    # Conditional on the eligible roster, each fixed-size subset is equiprobable.
    order = np.argsort(rng.random((DRAWS, len(y))), axis=1)
    successes = y[order[:, :n]].sum(axis=1)
    exact = hypergeom.sf(k-1, len(y), int(y.sum()), n)
    assert exact > 0
    return dict(item=name, n=n, hits=k, ordinary_n=ordinary.sum(), ordinary_hits=y[ordinary].sum(),
                eligible_n=len(y), eligible_hits=y.sum(), draws=DRAWS,
                raw_p=(1 + np.sum(successes >= k))/(1+DRAWS), raw_exact=exact)


def candidates(panel):
    """Index hit vectors by their common eligible payroll dates.

    Conditional n, denominator and splits, including those defined by simultaneous
    announcements, are fixed to D15. No zero return is a hit in either direction.
    """
    splits, legs = definitions()
    groups = defaultdict(set)
    dims = []
    roster = []
    for a, g in panel.items():
        values = g[legs].to_numpy()
        jobs = g.jobs.to_numpy()
        for split, level, keep in splits(g):
            keep = np.asarray(keep, dtype=bool)
            for j, leg in enumerate(legs):
                ok = keep & np.isfinite(values[:, j])
                selected = jobs[ok]
                y = values[ok, j]
                roster.append((a, split, str(level), leg, len(y), (selected <= -50).sum()))
                if len(y) < 2:
                    continue
                key = tuple(np.flatnonzero(ok))
                for threshold in CUTS:
                    m, b = (selected <= -threshold).sum(), (selected >= threshold).sum()
                    for label, i, stop in [('miss', 0, m), ('beat', len(y) - b, len(y)),
                                            ('ordinary', m, len(y) - b)]:
                        if not 0 < stop - i < len(y):
                            continue
                        for flag in (y > 0, y < 0):
                            if flag.any() and not flag.all():
                                groups[key].add((int(i), int(stop), flag.tobytes()))
                                dims.append((a, leg, threshold, label))
    # Confirm that every original denominator and miss count is represented.
    archive = pd.read_csv(BytesIO(original('t01_splits.csv')), dtype={'level':str})
    keys = ['asset', 'split', 'level', 'leg', 'all_n', 'miss_n']
    assert sorted(roster) == sorted(archive[keys].itertuples(index=False, name=None))
    pd.DataFrame(dims, columns=['asset','leg','threshold_k','group']).value_counts().sort_index().rename(
        'directional_tests').to_csv(ROOT / 'payroll_search.csv')
    return groups, len(dims)


def search(groups, u, stop_at=0.):
    """Minimum exact one-sided tail in each permutation. Reuse ranks for all assets.

    For each distinct eligibility set sort once. The bottom m are misses, top b
    beats, middle ordinary. Nested thresholds stay nested within that set.
    """
    best = np.ones(len(u))
    for keys, tests in groups.items():
        M = len(keys)
        by_range = defaultdict(list)
        for i, stop, bits in sorted(tests):
            by_range[i, stop].append(np.frombuffer(bits, dtype=bool))
        # Once a draw is more extreme than every target its two indicators
        # are final. Avoid spending time finding an even smaller probability.
        live = np.flatnonzero(best > stop_at)
        if not len(live):
            break
        order = np.argsort(u[np.ix_(live, keys)], axis=1)
        # The rank of each release within the current eligibility set.
        rank = np.empty(order.shape, dtype=np.uint16)
        np.put_along_axis(rank, order, np.arange(M, dtype=np.uint16)[None, :], axis=1)
        for (i, stop), vectors in by_range.items():
            n = stop - i
            y = np.stack(vectors).astype('f')
            counts = (((rank >= i) & (rank < stop)).astype('f') @ y.T).astype(np.int16)
            K = y.sum(axis=1).astype(int)
            # All counts and matrix products are exact integers below 240.
            lookup = hypergeom.sf(np.arange(n+1)[:, None]-1, M, K[None, :], n)
            p = lookup[counts, np.arange(len(K))[None, :]]
            best[live] = np.minimum(best[live], p.min(axis=1))
    return best


def main():
    panel = panels()
    r1, r2, r3 = [np.random.default_rng(s) for s in np.random.SeedSequence(SEED).spawn(3)]
    rows = [single_sample(name, panel[asset], leg, rng)
            for (name, (asset, leg)), rng in zip(TARGETS.items(), (r1, r2), strict=True)]
    groups, nominal = candidates(panel)
    unique = sum(map(len, groups.values()))
    print(f'{nominal} nonconstant tests, {unique} unique rank/response vectors', flush=True)
    best = search(groups, r3.random((DRAWS, len(panel['Gold']))),
                  min(r['raw_exact'] for r in rows))
    for r in rows:
        r['search_tests'] = nominal
        r['distinct_tests'] = unique
        r['search_p'] = max(r['raw_exact'], (1 + np.sum(best <= r['raw_exact'] + 1e-13))/(DRAWS+1))
    df = pd.DataFrame(rows)
    df.to_csv(ROOT / 'payroll_chance.csv', index=False)
    print(df.to_string(index=False))


if __name__ == '__main__':
    main()
