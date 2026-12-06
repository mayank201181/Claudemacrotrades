"""Recompute a freshness ledger from the commit actually present on its data branch."""
import argparse
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

from scripts.freshness import PRIMARY, extra_inputs


def verify(branch, output, cutoff):
    ref = 'refs/heads/' + branch + '-data'
    url = f"https://github.com/{os.environ['GITHUB_REPOSITORY']}.git"
    git = ['git', '-C', str(output)]
    # Reuse the just-pushed object store. Only the remote branch ref is authoritative here.
    subprocess.run([*git, 'fetch', '--no-tags', '--depth=1', url, ref], check=True)
    local, remote = subprocess.check_output([*git, 'rev-parse', 'HEAD', 'FETCH_HEAD'], text=True).splitlines()
    if local != remote:
        raise ValueError('Data branch no longer identifies this workflow release')
    with TemporaryDirectory() as temp:
        root = Path(temp)
        # Read from the committed tree even if the workflow's build directory changed.
        primary_path = root / PRIMARY[branch]
        primary_path.write_bytes(subprocess.check_output([*git, 'show', f'{remote}:{PRIMARY[branch]}']))
        paths = [*extra_inputs(branch, json.loads(primary_path.read_bytes())), 'freshness.json']
        raw = subprocess.check_output([*git, 'archive', '--format=tar', remote, '--', *paths])
        with tarfile.open(fileobj=io.BytesIO(raw)) as archive:
            archive.extractall(root, filter='data')
        actual = root / 'recomputed.json'
        subprocess.run([sys.executable, '-m', 'scripts.freshness', '--branch', branch, '--root', str(root),
                        '--out', str(actual), '--as-of', cutoff], check=True)
        if actual.read_bytes() != (root / 'freshness.json').read_bytes():
            raise ValueError('Published freshness report differs from recomputed dates')
        print(f'Verified {branch}-data at {remote}')


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('branch', choices=PRIMARY)
    args.add_argument('output', type=Path)
    args.add_argument('cutoff')
    verify(**vars(args.parse_args()))
