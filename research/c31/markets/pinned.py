"""Import only the audited public source readers from the C28 draft.

Read Git objects without checking out a sibling branch. A shallow clone can
retrieve these exact files from GitHub. The hashes are checked before import.
"""
from __future__ import annotations

from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import requests

ROOT = Path(__file__).resolve().parents[3]
C28 = '094c4b9e114c2d076da24462e370964c656d7b98'
URL = 'https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/'
MODULES = {
    'figures': 'afcd55ca25daf7294f0930f975dc8b37d2a60a6927bad140cbff87fb2cb0a3f2',
    'fx_fetch': '0a4fac8764326f46582d004c26fa60fa6dc03ea598002ae8464ab0b6031e0129',
    'fx_bars': '753e4f12b815570addc76c31a58cb3c8c98775affe24215311013f165ef1a925',
    'fx_sources': '3f08b2692972465a4df103cc030a0485a43f79bc29ed48e966ee7c0118f9b583',
    'other_fetch': '511d495b4932ea03c8966d180510880bc4162712912374c46c9cd8a9a705b466',
    'other_roll': '56ab3338fa97f5ddc0b209ac77596d51fa80e25dd3cad69d0b81f6709099879c',
    'other_yields': 'aaef1524e95db378b7143970d442ab4c487338cd4af08fc2ad86820adfec17a4',
    'other_sources': '4298f57998542ea62b3d6f4620b0f135b92ee7d735cf0d8306119110097ef72e',
}


def source(name):
    path = f'research/c28/code/{name}.py'
    cmd = subprocess.run(['git', 'cat-file', 'blob', f'{C28}:{path}'],
                         cwd=ROOT, capture_output=True)
    if cmd.returncode:
        response = requests.get(f'{URL}{C28}/{path}', timeout=40, allow_redirects=False)
        response.raise_for_status()
        body = response.content
    else:
        body = cmd.stdout
    if sha256(body).hexdigest() != MODULES[name]:
        raise ValueError(f'C28 source digest mismatch for {name}')
    return body


def readers(work):
    import importlib
    cache = work / 'markets' / 'cache'
    base = work / 'markets' / 'readers' / C28
    code = base / 'research' / 'c28' / 'code'
    code.mkdir(parents=True, exist_ok=True)
    for name, fingerprint in MODULES.items():
        target = code / f'{name}.py'
        if not target.exists():
            target.write_bytes(source(name))
        if sha256(target.read_bytes()).hexdigest() != fingerprint:
            raise ValueError(f'Unexpected C28 file in {base}')
        loaded = sys.modules.get(name)
        if loaded and Path(loaded.__file__) != target:
            raise ValueError(f'Conflicting {name} module. Run as a separate process.')
    os.environ['C28_WORK'] = str(cache)
    sys.path[:0] = [str(code), str(ROOT)]
    return SimpleNamespace(**{k: importlib.import_module(k) for k in MODULES})
