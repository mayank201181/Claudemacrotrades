"""Public inputs only. Fetch to a scratch directory outside the repository.

Invocation from repository root with Python 3.12: see sources.py.
No history, levels, downloaded files or private store in the checkout.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from functools import lru_cache
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from threading import Lock, local
from time import monotonic, sleep
from urllib.parse import quote, urlencode, urlparse

import requests

OUT = Path(__file__).resolve().parents[1]
REPO = OUT.parents[1]
sys.path.insert(0, str(REPO))

from analogs.markets import MARKETS
from technicals.feeds import YAHOO

TECH = '42aca5a51022c8baa44376c2bfb3ae48fcd24445'
AS_OF = '2026-12-24'
END = int(datetime(2026, 12, 25, tzinfo=timezone.utc).timestamp())
ROOT = Path(os.environ.get('C23_WORK', '/workspace/scratch/c23')).resolve()
if ROOT == REPO or REPO in ROOT.parents:
    raise ValueError('Use an external work directory')
RAW = ROOT / 'source' / 'raw'
BARS = ROOT / 'bars'
FUNDS = {k: v for k, v in MARKETS.items() if v[1:3] == ('US', 'E') and k not in {'LQD', 'HYG'}}
TICKERS = YAHOO | {k: v[0] for k, v in FUNDS.items()}
NY = 'America/New_York'
DUKA = 'https://freeserv.dukascopy.com/2.0/index.php?'
ECB = 'https://data-api.ecb.europa.eu/service/data/'
POOL = local()
LOCK = Lock()
CLOCK = {}
RECEIPTS = {}


@lru_cache
def universe():
    def read(*args):
        return subprocess.check_output(['git', *args], cwd=REPO)
    rows = json.loads(read('show', TECH + ':index.json'))['assets']
    assets = {x['id']: x for x in rows}
    inventory = {Path(f).stem for f in read('ls-tree', '-r', '--name-only', TECH, 'assets').decode().splitlines()}
    if inventory != assets.keys():
        raise ValueError('Mixed Technicals edition')
    for symbol, (_, _, _, name) in FUNDS.items():
        assets.setdefault(symbol, dict(id=symbol, name=name, instrumentType='etf', group='Funds'))
    return assets


def get(url, *, timeout=40, headers=None, **_):
    """Rate-limit by host. Cache successful responses by exact public URL."""
    domain = urlparse(url).hostname
    path = RAW / str(domain) / sha256(url.encode()).hexdigest()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raw = path.read_bytes()
        meta = json.loads(path.with_suffix('.json').read_text())
        if meta['url'] != url or sha256(raw).hexdigest() != meta['sha256']:
            raise ValueError('Cache digest mismatch')
        RECEIPTS[url] = meta
        return raw
    if not hasattr(POOL, 'session'):
        POOL.session = requests.Session()
        POOL.session.headers['User-Agent'] = 'Mozilla/5.0'
    for attempt in range(3):
        with LOCK:
            now = monotonic()
            when = max(now, CLOCK.get(domain, now))
            CLOCK[domain] = when + (.65 if domain.startswith(('query', 'freeserv')) else .4)
        sleep(when - now)
        try:
            response = POOL.session.get(url, timeout=max(timeout, 25), headers=headers, allow_redirects=False)
            if response.status_code == 200:
                raw = response.content
                meta = {'url': url, 'utc': datetime.now(timezone.utc).isoformat(), 'sha256': sha256(raw).hexdigest()}
                path.with_suffix('.json').write_text(json.dumps(meta))
                temp = path.with_suffix(f'.{os.getpid()}.tmp')
                temp.write_bytes(raw)
                temp.replace(path)
                RECEIPTS[url] = meta
                return raw
            if response.status_code < 500:
                raise ValueError(f'{domain} HTTP {response.status_code}')
            reason = f'HTTP {response.status_code}'
        except requests.RequestException as exc:
            reason = type(exc).__name__
        if attempt < 2:
            sleep(2 ** attempt)
    raise ValueError(f'{domain} {reason}')


def yahoo(ticker, hourly=False):
    options = dict(interval='1h', range='729d') if hourly else dict(
        interval='1d', period1=-2208988800, period2=END, events='div,splits', includeAdjustedClose='true')
    url = 'https://query1.finance.yahoo.com/v8/finance/chart/' + quote(ticker, safe='') + '?' + urlencode(options)
    result = json.loads(get(url))['chart']['result'][0]
    meta = result['meta']
    pair = ticker.removesuffix('=X')
    if meta['symbol'].upper() != ticker.upper() and not (
            ticker.endswith('=X') and pair.startswith('USD') and meta['symbol'] == pair[3:] + '=X'
            and any(str(meta.get(k, '')).replace('/', '') == pair for k in ('shortName', 'longName'))):
        raise ValueError('Mismatched Yahoo ticker')
    return result


def dukascopy(symbol):
    cursor = END * 1000
    for _ in range(20):
        query = dict(path='chart/json3', instrument=symbol[:3] + '/' + symbol[3:],
                     offer_side='BID', interval='1HOUR', time_direction='P',
                     last_update=cursor, limit=30000, splits='true', stocks='true', jsonp='a45')
        raw = get(DUKA + urlencode(query), headers={'Referer': 'https://freeserv.dukascopy.com/'}).strip()
        if raw[:4] != b'a45(' or not raw.endswith(b');'):
            raise ValueError('Unexpected chart envelope')
        rows = [r for r in (json.loads(raw[4:-2]) or []) if isinstance(r, list) and len(r) == 6]
        if not rows:
            break
        earliest = min(r[0] for r in rows)
        if earliest >= cursor:
            raise ValueError('Non-decreasing chart cursor')
        yield rows
        cursor = earliest - 1000


def prefetch(symbol):
    try:
        if symbol in TICKERS:
            entry = yahoo(TICKERS[symbol])
            times = entry.get('timestamp', [])
            print(symbol, len(times), *[datetime.fromtimestamp(t, timezone.utc).date()
                  for t in times[0:1] + times[-1:]], flush=True)
        else:
            print(symbol, 'Dukascopy', sum(map(len, dukascopy(symbol))), flush=True)
    except Exception as e:
        print(symbol, type(e).__name__, str(e)[:100], flush=True)


def download():
    assets = universe()
    fx = [s for s, m in assets.items() if m['instrumentType'] in ('spot_metal', 'spot_fx')]
    priority = ['XAGUSD', 'XAUUSD', 'EURUSD', 'USDJPY']
    names = ['SILVER_FUT', 'SPX', 'XLK', 'WTI', 'NATGAS', 'BRENT', 'GOLD_FUT', 'COPPER']
    with ThreadPoolExecutor(6) as pool:
        jobs = []
        for series in (names + sorted(set(TICKERS) - set(names)), priority + sorted(set(fx) - set(priority))):
            jobs.extend(pool.submit(lambda seq: list(map(prefetch, seq)), series[i::3]) for i in range(3))
        for job in jobs:
            job.result()


if __name__ == '__main__':
    download()
