"""Anonymous, allow-listed replay of every reachable G4 source-map GET.
Run at repo root. Store raw responses only in an external, untracked cache.
Never request the private history route. No redirects outside the audited list.
"""
import concurrent.futures as cf
import csv
import hashlib
import importlib
import json
import os
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit

import requests

random.seed(20261216)
ROOT = Path(os.environ.get('C06_BASE_ROOT', Path(__file__).resolve().parents[3])).resolve()
OUT = Path(__file__).resolve().parent
CACHE = Path(os.getenv('C06_G4_CACHE', ROOT.parent / 'c06-g4-cache')).resolve()
if CACHE.is_relative_to(ROOT):
    raise SystemExit('Keep HTTP bodies outside the checkout')
sys.path.insert(0, str(ROOT / 'countries'))
import fetch_all as feeds

ALLOWED = set('''cdn.cboe.com data-api.ecb.europa.eu fred.stlouisfed.org home.treasury.gov
sdmx.oecd.org stats.bis.org www.bankofengland.co.uk www.federalreserve.gov www.mof.go.jp
www.rba.gov.au www.twse.com.tw'''.split())
# This is the intersection of the audit environment's approved hosts and source_map.csv.
# Include no keys, cookies, browser UAs, unapproved hosts or writes.
_orig_send = requests.sessions.Session.send


def restricted_send(self, request, **options):
    target = urlsplit(request.url)
    if (request.method != 'GET' or target.scheme != 'https' or target.hostname not in ALLOWED
            or {'authorization', 'cookie'} & {k.lower() for k in request.headers}
            or not request.headers.get('User-Agent', '').startswith(('python-requests/', 'country-dashboard/'))):
        raise requests.RequestException('Outside public GET audit scope')
    return _orig_send(self, request, **options)


def key_id(key):
    return hashlib.sha256(json.dumps(key).encode()).hexdigest()


def fetch(key):
    code = key_id(key)
    receipt = CACHE / (code + '.json')
    if receipt.exists():
        info = json.loads(receipt.read_text())
        body = (CACHE / (code + '.body')).read_bytes() if info.get('http') == 200 else b''
        if info.get('http') == 200:
            assert hashlib.sha256(body).hexdigest() == info['sha256']
        return body, info
    if urlsplit(key[1]).hostname not in ALLOWED or key[0] != 'GET' or not key[1].startswith('https://'):
        return b'', {'http': None, 'error': 'outside scope'}
    if '--fetch' not in sys.argv:
        return b'', {'http': None, 'error': 'uncaptured'}
    body, info = feeds.request_body(key)
    if info.get('http') == 200:
        (CACHE / (code + '.body')).write_bytes(body)
    receipt.write_text(json.dumps(info))
    return body, info


def capture():
    CACHE.mkdir(parents=True, exist_ok=True)
    requests.sessions.Session.send = restricted_send
    rows = [r for r in feeds.read_map() if urlsplit(r['url']).hostname in ALLOWED]
    assert all(r['auth_needed'] == 'none' and r['method'] == 'GET' for r in rows)
    groups = defaultdict(list)
    for key in sorted({feeds.spec(r) for r in rows}):
        groups[urlsplit(key[1]).hostname].append(key)
    print('Mapped', len(rows), 'PASS rows,', sum(map(len, groups.values())), 'requests', flush=True)
    # Separate queues. Respect the production spacing and host limits, including OECD.
    def run_host(keys):
        host = urlsplit(keys[0][1]).hostname
        with cf.ThreadPoolExecutor(1 if host == 'sdmx.oecd.org' else 2) as pool:
            outcomes = Counter(meta.get('http') for _, meta in pool.map(fetch, keys))
        print(host, dict(outcomes), flush=True)
    with cf.ThreadPoolExecutor(6) as pool:
        list(pool.map(run_host, sorted(groups.values(), key=len, reverse=True)))
    trace = {}
    for row in rows:
        key = feeds.spec(row)
        for flag in ['discover', 'discover_second']:
            if not row.get(flag):
                break
            body, meta = fetch(key)
            if meta.get('error'):
                break
            try:
                url = getattr(importlib.import_module(row['module']), flag)(body, row)
                key = ('GET', url, json.dumps(row.get('detail_headers') or row.get('headers') or {}, sort_keys=True), 'null')
            except Exception:
                key = None
                break
        if key:
            fetch(key)
        trace[row['country'] + '/' + row['indicator']] = key
    (CACHE / 'trace.json').write_text(json.dumps(trace))
    print('Mapped legs', len(trace))


if __name__ == '__main__':
    capture()
