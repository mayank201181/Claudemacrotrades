"""Pin the C32 readers by Git commit and file digest. No remote code imports."""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from types import ModuleType, SimpleNamespace

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[3]
C32 = '65ad3d107d51e7077e38ecf4d6c87c9c2107ebb2'
C31 = 'bbdcb0a69eeeb47621f85adeb3a6f2a21cda634c'
PINS = {
    'fx': '7bbb86d83f84b2ec8dd482588647239bab61f009f35af9d79d49073dffe7bd86',
    'sources': '41358efc57d3d505ca374a8d3866ab450ce063f0ee4dbb57f283f48bb2537e5b',
    'instruments': '1973973b42934e85acfd90d4a94267ac65a9e604c4983965baae9c399ece5581',
}
COSTS = '6537d0b698a779795b417dd0445c67a085b51acf94aff69935f4a51d75ea77f9'
CONTEXT = {
    'AQR': 'https://www.aqr.com/-/media/AQR/Documents/Insights/Journal-Article/AQR-JPM-Fall-2017.pdf',
    'BIS': 'https://www.bis.org/publications/foreign-exchange-markets-asia-pacific.pdf',
    'FED': ('https://www.federalreserve.gov/econres/notes/feds-notes/'
            'what-do-quoted-spreads-tell-us-about-machine-trading-market-stress-march-2020-20200925.html'),
}
NY = 'America/New_York'
OHLC = ['open', 'high', 'low', 'close']


def directory(work):
    root = (Path(work) / 'markets').resolve()
    if root.is_relative_to(ROOT):
        raise ValueError('Keep market responses outside the repository.')
    root.mkdir(parents=True, exist_ok=True)
    return root


def git_blob(commit, path, digest):
    data = subprocess.check_output(['git', 'cat-file', 'blob', f'{commit}:{path}'], cwd=ROOT)
    if sha256(data).hexdigest() != digest:
        raise ValueError('Source digest mismatch for ' + path)
    return data


def readers(root):
    # C31 staging convention, in a private namespace. Exclude sibling analyses.
    package = '_c44_inputs_' + C32
    if package not in sys.modules:
        folder = root / 'readers' / C32
        folder.mkdir(exist_ok=True, parents=True)
        pkg = sys.modules[package] = ModuleType(package)
        pkg.__path__ = []  # only the three already checked modules below
        try:
            for name, digest in PINS.items():
                path = folder / f'{name}.py'
                if not path.exists():
                    path.write_bytes(git_blob(C32, f'research/c32/{name}.py', digest))
                if sha256(path.read_bytes()).hexdigest() != digest:
                    raise ValueError('Reader digest mismatch for ' + name)
                spec = spec_from_file_location(package + '.' + name, path)
                module = sys.modules[spec.name] = module_from_spec(spec)
                spec.loader.exec_module(module)
                setattr(pkg, name, module)
            pkg.fx.REPO = pkg.sources.ROOT = ROOT
        except Exception:
            for m in [package, *(package + '.' + n for n in PINS)]:
                sys.modules.pop(m, None)
            raise
    pkg = sys.modules[package]
    fees = git_blob(C31, 'research/c31/markets/costs.csv', COSTS)
    costs = pd.read_csv(BytesIO(fees), index_col='market')
    return SimpleNamespace(fx=pkg.fx, sources=pkg.sources, instruments=pkg.instruments, costs=costs)


def cached(root, key, url, receipts, offline, **headers):
    """C28 Dukascopy and cost context bodies, with a verified receipt per URL."""
    path = root / key
    meta = path.with_suffix('.json')
    if not (path.exists() and meta.exists()):
        if offline:
            raise FileNotFoundError(url)
        path.parent.mkdir(exist_ok=True, parents=True)
        r = requests.get(url, headers={'User-Agent': 'Mozilla/5.0', **headers},
                         timeout=60, allow_redirects=False)
        if r.status_code != 200:
            raise OSError(f'{key} returned HTTP {r.status_code}')
        path.write_bytes(r.content)
        meta.write_text(json.dumps(dict(url=url, sha256=sha256(r.content).hexdigest(),
                                        fetched_utc=datetime.now(timezone.utc).isoformat())))
    row, raw = json.loads(meta.read_text()), path.read_bytes()
    if row['url'] != url or sha256(raw).hexdigest() != row['sha256']:
        raise ValueError('Receipt mismatch for ' + key)
    receipts[url] = dict(url=url, sha256=row['sha256'], bytes=len(raw),
                          fetched_utc=row.get('fetched_utc', row.get('utc')))
    return raw
