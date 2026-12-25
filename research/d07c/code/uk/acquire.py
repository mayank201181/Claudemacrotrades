"""Acquire public, date-pinned OANDA EURGBP M1 records. No proxy substitution or redirects."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha1, sha256
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[2]
DEST = Path(os.environ['D07_WORK']).resolve() / 'primary'
PIN = 'fed8ea3f10eacd0adbbc915b616cd739206d2c7a'
OWNER = 'bunqii/OANDA_EURGBP_EURGBP'
MFB = 'https://raw.githubusercontent.com/QuarkFX/forex-economic-calendar/e94414f534bcdff24769a35573a7ce9df9e0743c/output/myfxbook_21days.json'
TREE = f'https://api.github.com/repos/{OWNER}/git/trees/{PIN}?recursive=1'
HOSTS = {'raw.githubusercontent.com', 'api.github.com'}
CATALOG = ROOT / 'sources' / 'cross.csv.gz'


def fetch(job):
    name, url, blob = job
    assert name == Path(name).name and urlsplit(url).hostname in HOSTS and url.startswith('https://')
    path = DEST / name
    meta = DEST / (name + '.meta')
    if not path.exists():
        response = requests.get(url, timeout=100, allow_redirects=False)
        if response.status_code != 200:
            raise RuntimeError(f'{name} HTTP {response.status_code}')
        b = response.content
        receipt = dict(file=name, url=response.url, http_status=response.status_code,
                       fetched_utc=datetime.now(timezone.utc).isoformat(timespec='seconds'),
                       sha256=sha256(b).hexdigest(), bytes=len(b))
        path.write_bytes(b)
        meta.write_text(json.dumps(receipt))
    r = json.loads(meta.read_text())
    b = path.read_bytes()
    assert r['url'] == url and r['file'] == name and r['sha256'] == sha256(b).hexdigest()
    if blob:
        assert sha1(f'blob {len(b)}\0'.encode() + b).hexdigest() == blob
    return r | {'git_blob': blob}


def main():
    assert not DEST.is_relative_to(ROOT.parent.parent)
    DEST.mkdir(exist_ok=True, parents=True)
    rows = [fetch(('cross_tree.json', TREE, None)), fetch(('myfx_new.json', MFB, None))]
    follow = pd.read_csv(ROOT/'sources/checks.csv').set_index('file').loc['te_updated.json']
    updated = fetch(('te_updated.json', follow.url, None))
    assert updated['sha256'] == follow.sha256 and updated['bytes'] == follow.bytes
    tree = json.loads((DEST/'cross_tree.json').read_text())
    assert not tree['truncated']
    table = {r['path']: r['sha'] for r in tree['tree']}
    jobs = []
    for m in pd.period_range('2002-05', '2026-12', freq='M'):
        key = f'1/OANDA_EURGBP_EURGBP_1_{m.start_time:%F}_to_{m.end_time:%F}.parquet'
        if key not in table:
            print('No file', m, flush=True)
            continue
        jobs.append((f'EURGBP-{m}.parquet', f'https://raw.githubusercontent.com/{OWNER}/{PIN}/{key}', table[key]))
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows.extend(pool.map(fetch, jobs))
    data = pd.DataFrame(rows).sort_values('file')
    data.to_csv(DEST / 'cross_receipts.csv', index=False)
    if CATALOG.exists():
        old = pd.read_csv(CATALOG)
        fields = ['file', 'url', 'sha256', 'bytes']
        assert data[fields].reset_index(drop=True).equals(old[fields])
    else:
        data.to_csv(CATALOG, compression=dict(method='gzip', mtime=0), index=False)
    print(f'Checked {len(jobs)} OANDA cross files against Git blobs and recorded SHA-256')


if __name__ == '__main__':
    main()
