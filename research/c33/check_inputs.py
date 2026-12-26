"""Offline integrity check of the external cache against this edition's receipts.

Read-only. Run before inventory.py. The two C23 sources are immutable git objects.
Market receipts repeat where a source served more than one loader.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parent
RECEIPTS = ('market_receipts', 'intraday_sources', 'range_sources', 'options_receipts',
            'asia_policy_source')
DIRS = ('md/source/raw', 'intraday_raw', 'options/raw', 'auxiliary/raw/other')
C23 = 'b4c4555ac7683de6496729f564091696234231bc'
GIT_PREFIX = 'https://github.com/mayank201181/Claudemacrotrades/blob/' + C23 + '/research/c23/'


def digest(path):
    with path.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def load(path):
    with path.open(encoding='utf-8', newline='') as handle:
        yield from csv.DictReader(handle)


def check(work, root=ROOT):
    work = work.resolve()
    if work.is_relative_to(ROOT.parents[1]):
        raise ValueError('Keep public prices outside the checkout.')
    files = {digest(p) for folder in DIRS for p in (work/folder).rglob('*')
             if p.is_file() and not p.is_symlink() and p.suffix != '.json'}
    failures = []
    for name in RECEIPTS:
        rows = list(load(root/'sources'/(name+'.csv')))
        if not rows:
            raise ValueError('Empty receipt file ' + name)
        for idx, row in enumerate(rows, 2):
            target = row['sha256']
            if row['url'].startswith(GIT_PREFIX):
                source = row['url'].removeprefix(GIT_PREFIX)
                if source not in {'cftc_clock.csv', 'code/positioning.py'}:
                    raise ValueError('Unexpected C23 source.')
                data = subprocess.check_output(['git','show',C23+':research/c23/'+source], cwd=ROOT)
                valid = hashlib.sha256(data).hexdigest() == target
            else:
                valid = target in files
            if not valid:
                failures.append(f'{name} row {idx}')
        print(f'{name}  {len(rows)} receipts')
    markets = list(load(root/'markets.csv'))
    if len(markets) != 56 or len({r['market'] for r in markets}) != 56:
        raise ValueError('Unexpected market set.')
    for row in markets:
        key = row['market']
        if not re.fullmatch('[A-Z0-9]+', key):
            raise ValueError('Malformed symbol.')
        path = work/'bars'/(key+'.csv')
        if not path.exists() or digest(path) != row['tape_sha256']:
            failures.append(key+' daily tape')
    if failures:
        raise ValueError('Missing or changed bytes for ' + ', '.join(failures))
    print('All market input receipts and 56 daily tape hashes matched.')


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('--work', type=Path, default=os.environ.get('C33_WORK'))
    options = args.parse_args()
    if options.work is None:
        args.error('Set C33_WORK or provide --work.')
    check(options.work)
