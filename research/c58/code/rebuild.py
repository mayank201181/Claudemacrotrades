"""Repeat the research from the committed ledgers. Optional hash-checked raw regeneration."""
import argparse
import csv
import hashlib
import os
from pathlib import Path
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from acquire import BASE, M, T, ROOT, get, repos, ready

os.chdir(ROOT)


def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def step(*cmd):
    print('Running',*cmd,flush=True)
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',
             TMPDIR=str(BASE),PYTHONUNBUFFERED='1')
    subprocess.run([sys.executable,'-B',*cmd],env=env,check=True)


def inputs():
    files={}
    for path in sorted([T/'sources.csv',*T.glob('*_sources.csv')]):
        with path.open() as f:
            for r in csv.DictReader(f):
                if not r.get('sha256'):
                    continue
                key=('charts/' if path.name=='chart_sources.csv' else '')+r['file']
                if key in files:
                    assert files[key][-1]==r['sha256']
                assert (M/key).resolve().is_relative_to(M.resolve())
                files[key]=(key,r['url'],r['sha256'])
    return files


def materialize():
    files=inputs()
    def verify(t):
        key,target,checksum=t
        if not (M/key).is_file():
            if key.startswith('charts/'):
                return key
            get(t)
        if not (M/key).is_file() or digest(M/key)!=checksum:
            return key
        return None
    with ThreadPoolExecutor(max_workers=4) as pool:
        bad=list(filter(None,pool.map(verify,files.values())))
    if any(k.startswith('charts/') for k in bad):
        step('code/charts.py','--verify')
        bad=[k for k in bad if verify(files[k])]
    if bad:
        raise RuntimeError(f'{len(bad)} raw files absent or changed, starting with {bad[:4]}. '
                           'Use the committed event and window replay to preserve the vintage.')
    print('Matched raw files',len(files),flush=True)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--raw',action='store_true',help='Recut all clocks and re-extract from validated raw downloads')
    ap.add_argument('--refresh-git',action='store_true',help='Unpack the original pinned trees again')
    args=ap.parse_args()
    BASE.mkdir(exist_ok=True)
    if args.refresh_git or not ready():
        repos()
    if args.raw:
        materialize()
        # Pinned issue-day ALFRED cells are a primary ledger. Revalidate the
        # selection, even if direct download of a historical URL is unavailable.
        step('code/events.py')
        step('code/prices.py')
        step('code/windows.py')
        step('code/price_audit.py')
        step('code/consensus.py')
        step('code/components.py')
        step('code/template.py')
    else:
        step('-c','import sys; sys.path.insert(0,"code"); import windows; windows.replay()')
        step('-c','import sys; sys.path.insert(0,"code"); import consensus; consensus.run(True)')
        step('-c','import sys; sys.path.insert(0,"code"); import components; components.run(True)')
    for name in ['jobs','dallas','europe','market','study']:
        step('code/'+name+'.py')
    step('code/reference.py',*(['--raw'] if args.raw else []))
    step('code/diagnostics.py',*(['--raw'] if args.raw else []))
    step('code/reaction.py')
    step('code/update.py','--baseline')
    step('code/test_update.py')
    step('code/checks.py')


if __name__=='__main__':
    main()
