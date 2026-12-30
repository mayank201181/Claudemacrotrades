"""C26 engine. Run only after the freeze. External work files contain no executable objects."""
from __future__ import annotations

import argparse
from collections import defaultdict
from pathlib import Path
import time

import numpy as np
import pandas as pd

from definitions import GRID, STATES, cost_table
from inference import (CASES, adjust, assess, calendar_shifts, grade, panel_blocks, thin_rows)
from panels import east_panel, east_specs, west_panel, west_specs, source
from public import ROOT

WORK = ROOT / 'replay'
TABLES = ROOT / 'tables'
PUBLIC = ['event', 'first', 'last', 'legs', 'shocks', 'holiday', 'shock', 'x', 'beta', 'pred',
          'vix', 'move', 'corr', 'side', 'gap', 'day', 'ny17', 'next1', 'next4', 'next5', 'after',
          'after5', 'total', 'residual', 'large', 'under', 'over', 'broken', 'opposite', 'news',
          'known', 'hit0', 'first_cross', 'when', 'source5', 'source_part', 'target_part',
          'source_at_hit', 'target_at_hit', 'sync', 'sync_part', 'session', 'end1', 'end4', 'end5']


def export(d, filename, precision=7):
    """Tables are stable across repeated runs, including gzip headers."""
    TABLES.mkdir(parents=True, exist_ok=True)
    compressed = {'method': 'gzip', 'mtime': 0} if filename.endswith('.gz') else None
    d.to_csv(TABLES / filename, index=False, float_format=f'%.{precision}g', date_format='%Y-%m-%d',
             compression=compressed)


def events(d, pid, costs):
    chosen = d.loc[d.shocks > 0]
    finals = chosen.reindex(columns=PUBLIC).copy()
    for f in ('holiday', 'large', 'under', 'over', 'broken', 'opposite'):
        finals[f] = finals[f].astype('boolean')
    for f in ('end1', 'end4', 'end5'):
        finals[f] = pd.to_datetime(finals[f])
    finals.insert(0, 'pid', pid)
    finals.insert(2, 'receipt', finals.index)
    finals['target_cost'] = costs[d.attrs['target']] / chosen.sigma
    finals['source_cost'] = costs[d.attrs['source']] * chosen.get('source_rounds', 1) / chosen.source_sigma
    return finals.reset_index(drop=True)


def carry_ledger(d, pid, name, mode):
    s = source(name, mode)
    for day, r in d.loc[(d.shocks > 0) & d.holiday].iterrows():
        batch = s.z.loc[r['first']:r['last']]
        yield dict(pid=pid, source_date=r.event, receipt=day, sessions=len(batch), shocks=int(r.shocks),
                   dates='|'.join(batch.index.strftime('%Y-%m-%d')),
                   z='|'.join(f'{v:.5g}' if np.isfinite(v) else '?' for v in batch))


def build():
    start = time.monotonic()
    WORK.mkdir(exist_ok=True, parents=True)
    spec = [(False, *v) for v in east_specs()] + [(True, *v) for v in west_specs()]
    catalog, ledger, cases, blocks = [], [], [], []
    budgets = cost_table()
    export(budgets.reset_index(), 'costs.csv')
    costs = budgets.round_trip.to_dict()
    with (WORK / 'paths.bin').open('wb') as fp, (WORK / 'blocks.bin').open('wb') as fc:
        for pid, (rev, src, dst, mode, kind, lane) in enumerate(spec):
            d = (west_panel if rev else east_panel)(src, dst, mode, kind)
            info = dict(pid=pid, direction='west' if rev else 'east', source=src, target=dst,
                        mode=mode, kind=kind, lane=lane, sessions=len(d), n_big=0, n_beta=0, n_open=0)
            catalog.append(info)
            if d.empty:
                continue
            if not d.index.is_monotonic_increasing or not d.event.is_monotonic_increasing:
                raise ValueError('Non-chronological ' + str(info))
            sel = d.shocks.gt(0)
            info['n_big'] = int(sel.sum())
            info['n_beta'] = int((sel & d.pred.notna()).sum())
            key = 'session' if rev else 'gap'
            info['n_open'] = int((sel & d[key].notna() & d.pred.notna()).sum())
            cases.append(events(d, pid, costs))
            ledger.extend(carry_ledger(d, pid, src, 'Asia' if rev else mode))
            paths = []
            offset = fp.tell() // (8 * len(GRID))
            for (test, state), block in panel_blocks(d, pid, costs, paths, rev):
                block['path'] += offset
                blocks.append(dict(pid=pid, test=test, state=state, start=fc.tell() // CASES.itemsize, n=len(block)))
                fc.write(block.tobytes())
            for path in paths:
                fp.write(path.tobytes())
            if pid % 40 == 0:
                print(f'Prepared {pid+1}/{len(spec)} panels in {time.monotonic()-start:.1f}s', flush=True)
    export(pd.DataFrame(catalog), 'coverage.csv')
    export(pd.concat(cases, ignore_index=True), 'events.csv.gz', 10)
    export(pd.DataFrame(ledger), 'holiday_dates.csv.gz')
    pd.DataFrame(blocks).to_csv(WORK / 'blocks.csv', index=False)
    print('Panels', len(catalog), 'cells', len(blocks), 'in', round(time.monotonic() - start, 1))


def replay():
    lookup = pd.read_csv(TABLES / 'coverage.csv').set_index('pid')
    block = np.memmap(WORK / 'blocks.bin', dtype=CASES, mode='r')
    paths = np.memmap(WORK / 'paths.bin', dtype='float64', mode='r').reshape(-1, len(GRID))
    blocks = pd.read_csv(WORK / 'blocks.csv')
    return lookup, block, blocks, paths


def combine(records):
    r = np.concatenate(records)
    return r[np.argsort(r['date'], kind='stable')]


def used_in_pool(x):
    if x['lane'] not in ('direct', 'proxy'):
        return []
    return ['timed', 'direct'] if x['lane'] == 'direct' else ['timed']


def score():
    start = time.monotonic()
    lookup, block, blocks, paths = replay()
    meta = lookup.to_dict(orient='index')
    shifts = calendar_shifts()
    grades, rare = [], []
    groups = defaultdict(list)
    for i, cell in enumerate(blocks.itertuples()):
        spec = meta[cell.pid]
        r = block[cell.start:cell.start + cell.n]
        if len(r) > 1 and np.any(np.diff(r['date']) <= 0):
            raise ValueError('Duplicate pair event')
        ident = f'{cell.pid}.{cell.test}.{cell.state}'
        label = dict(test=ident, direction=spec['direction'], source=spec['source'], target=spec['target'],
                     mode=spec['mode'], kind=spec['kind'], lane=spec['lane'], measure=cell.test,
                     state=cell.state)
        stat = assess(r, label, paths, shifts)
        grades.append(stat)
        if min(stat['n'], stat['to18_n'], stat['from19_n']) <= 9:
            rare.extend(thin_rows(stat, r))
        if cell.test.startswith('close'):
            continue
        for family in used_in_pool(spec):
            key = (spec['direction'], family, cell.test, cell.state)
            groups[(*key, 'ALL')].append(r)
            if cell.test in ('open', 'day', 'after', 'EU', 'NY'):
                groups[(*key, spec['target'])].append(r)
        if i and (i % 5000 == 0):
            print('Individual', i, '/', len(blocks), 'elapsed', round(time.monotonic()-start, 1), flush=True)
    for i, ((direction, pool, measure, state, target), collection) in enumerate(sorted(groups.items())):
        r = combine(collection)
        label = dict(test='.'.join([direction, pool, target, measure, state]), direction=direction, source='ALL',
                     target=target, mode='pool', kind='pool', lane=pool, measure=measure, state=state)
        grades.append(assess(r, label, paths, shifts, pooled=True))
        if i and i % 250 == 0:
            print('Pools', i, '/', len(groups), 'elapsed', round(time.monotonic()-start, 1), flush=True)
    for prefix in ['', 'to18_', 'from19_']:
        qs = adjust([r[prefix + 'p'] for r in grades])
        for row, q in zip(grades, qs, strict=True):
            row[prefix + 'q'] = q
    for row in grades:
        row.update(grade(row))
    frame = pd.DataFrame(grades)
    cols = [x for x in frame if x.startswith('ex_')]
    export(frame.loc[frame.kind == 'pool', ['test', 'n', 'net', *cols]], 'drop_classes.csv')
    export(frame.drop(columns=cols), 'tests.csv', 9)
    export(pd.DataFrame(rare), 'thin.csv')
    print('Scored', len(grades), 'rows in', round(time.monotonic()-start, 1), 'seconds')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', nargs='?', choices=['build', 'score', 'both'], default='both')
    opt = parser.parse_args()
    if opt.stage != 'score':
        build()
    if opt.stage != 'build':
        score()
