"""Public, digest-checked cache. Adapted from C23 source_fetch at b4c4555.
All candles and downloaded responses stay outside the repository.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
import atexit
import os
from pathlib import Path
import sys
from threading import Lock, local
from time import monotonic, sleep
from urllib.parse import quote, urlencode, urlparse

import numpy as np
import pandas as pd
import requests

OUT = Path(__file__).resolve().parent
REPO = OUT.parents[1]
sys.path.insert(0, str(REPO))
ROOT = Path(os.environ.get('C26_WORK', '/workspace/scratch/c26')).resolve()
if ROOT == REPO or REPO in ROOT.parents:
    raise ValueError('Use an external work directory')
RAW = ROOT / 'raw'
BARS = ROOT / 'bars'
AS_OF = '2026-12-25'  # Asian markets with local Dec 25 trading
NY_CUT = '2026-12-24'
END = int(datetime(2026, 12, 26, tzinfo=timezone.utc).timestamp())
NY = 'America/New_York'
DUKA = 'https://freeserv.dukascopy.com/2.0/index.php?'
POOL = local()
LOCK = Lock()
CLOCK = {}
RECEIPTS = {}
INPUTS = '7347b50e9ea982b251341c058608c93cbc1b2d0a'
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
        interval='1d', period1=946684800, period2=END, events='div,splits', includeAdjustedClose='true')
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
    for _ in range(48):
        query = dict(path='chart/json3', instrument=symbol if '/' in symbol else symbol[:3] + '/' + symbol[3:],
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



def save(symbol, frame, source, clock, notes='', kind='daily'):
    """Keep a private, machine-readable local-date table and publishable receipt."""
    dest = BARS / kind
    dest.mkdir(parents=True, exist_ok=True)
    idx = frame.index
    if (not isinstance(idx, pd.DatetimeIndex) or idx.tz is not None or not idx.is_unique
            or not idx.is_monotonic_increasing or not idx.equals(idx.normalize()) or idx.hasnans):
        raise ValueError(f'Invalid dates for {symbol} {kind}')
    d = frame.loc['2000-01-01':AS_OF].copy()
    for col in ('open', 'high', 'low', 'close'):
        if col not in d:
            d[col] = np.nan
        d[col] = d[col].astype(float)
    if d.empty:
        raise ValueError(f'Empty {symbol} {kind}')
    payload = d.to_csv(index_label='date', float_format='%.15g').encode()
    (dest / f'{symbol}.csv').write_bytes(payload)
    record = dict(market=symbol, kind=kind, source=source, clock=clock, notes=notes,
                  first=str(d.index.min().date()), last=str(d.index.max().date()), rows=len(d),
                  closes=int(d.close.count()), opens=int(d.open.count()),
                  ohlc=int(d[['open', 'high', 'low', 'close']].notna().all(axis=1).sum()),
                  sha256=sha256(payload).hexdigest())
    (dest / f'{symbol}.json').write_text(json.dumps(record, ensure_ascii=False))
    return record


def read(symbol, kind='daily'):
    dest = BARS / kind
    path = dest / f'{symbol}.csv'
    if sha256(path.read_bytes()).hexdigest() != json.loads(path.with_suffix('.json').read_bytes())['sha256']:
        raise ValueError('Bad file digest: ' + symbol)
    return pd.read_csv(path, index_col='date', parse_dates=['date'])


@atexit.register
def keep_receipts():
    name = os.environ.get('C26_RECORD')
    if name and name.isidentifier() and RECEIPTS:
        folder = ROOT / 'receipts'
        folder.mkdir(parents=True, exist_ok=True)
        (folder / (name + '.json')).write_text(json.dumps(sorted(RECEIPTS)))
