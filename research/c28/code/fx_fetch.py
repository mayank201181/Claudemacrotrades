"""C28 public tape downloads. No market outcomes.

Chart pagination and URL-based scratch cache adapted from research/c23/code/
source_fetch.py, commit b4c4555ac7683de6496729f564091696234231bc. Yahoo ticker
resolution and exchange holiday handling use technicals.feeds on main.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from threading import Lock, local
from time import monotonic, sleep
from urllib.parse import quote, urlencode, urlparse

import requests

OUT = Path(__file__).resolve().parents[1]
REPO = OUT.parents[1]
sys.path.insert(0, str(REPO))
from analogs.reference import H10
from technicals.feeds import yahoo_matches, yahoo_ticker
from figures import FX

ROOT = Path(os.environ.get('C28_WORK', '/workspace/scratch/c28')).resolve()
if ROOT == REPO or REPO in ROOT.parents:
    raise ValueError('Use an external work directory')
RAW = ROOT / 'raw' / 'fx'
START = int(datetime(2000, 1, 1, tzinfo=timezone.utc).timestamp())
END = int(datetime(2026, 12, 25, tzinfo=timezone.utc).timestamp())
DUKA = 'https://freeserv.dukascopy.com/2.0/index.php?'
ECB = 'https://data-api.ecb.europa.eu/service/data/'
YH = 'https://query1.finance.yahoo.com/v8/finance/chart/'
POOL = local()
LOCK = Lock()
CLOCK = {}
RECEIPTS = {}
METALS = ('XAUUSD', 'XAGUSD')
PAIRS = [*FX, *METALS]
ONSHORE = 'USDBRL USDINR USDKRW USDIDR USDTHB USDTWD USDMYR USDPHP'.split()


def get(url, headers=None):
    """Rate-limit by host. Verify every cache read against its receipt."""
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
    for attempt in range(4):
        with LOCK:
            now = monotonic()
            when = max(now, CLOCK.get(domain, now))
            CLOCK[domain] = when + (12 if domain.startswith('datafeed.') else 1 if domain.startswith('query') else .75)
        sleep(when - now)
        try:
            r = POOL.session.get(url, timeout=45, headers=headers, allow_redirects=False)
            if r.status_code == 200:
                raw = r.content
                meta = {'url': url, 'utc': datetime.now(timezone.utc).isoformat(),
                        'sha256': sha256(raw).hexdigest()}
                path.with_suffix('.json').write_text(json.dumps(meta))
                temp = path.with_suffix(f'.{os.getpid()}.tmp')
                temp.write_bytes(raw)
                temp.replace(path)
                RECEIPTS[url] = meta
                return raw
            reason = f'HTTP {r.status_code}'
            if r.status_code == 429:
                sleep(int(r.headers.get('Retry-After', 60)))
            elif r.status_code < 500:
                break
        except requests.RequestException as exc:
            reason = type(exc).__name__
        if attempt < 3:
            sleep(2 ** attempt)
    raise ValueError(f'{domain} {reason}')


def yahoo(symbol, hourly=False):
    ticker = yahoo_ticker(symbol)
    options = dict(interval='1h', range='729d') if hourly else dict(
        interval='1d', period1=START, period2=END, events='div,splits', includeAdjustedClose='true')
    url = YH + quote(ticker, safe='') + '?' + urlencode(options)
    result = json.loads(get(url))['chart']['result'][0]
    meta = result['meta']
    if (not yahoo_matches(symbol, meta) or meta['instrumentType'] != 'CURRENCY'
            or meta['dataGranularity'] not in (('1h', '60m') if hourly else ('1d',))):
        raise ValueError(f'Mismatched Yahoo identity or time frame for {symbol}')
    return result


def chart(symbol, interval, cursor, limit):
    query = dict(path='chart/json3', instrument=symbol[:3] + '/' + symbol[3:],
                 offer_side='BID', interval=interval, time_direction='P',
                 last_update=cursor, limit=limit, splits='true', stocks='true', jsonp='a45')
    raw = get(DUKA + urlencode(query), headers={'Referer': 'https://freeserv.dukascopy.com/'}).strip()
    if raw[:4] != b'a45(' or not raw.endswith(b');'):
        raise ValueError('Unexpected chart envelope')
    return [r for r in (json.loads(raw[4:-2]) or []) if isinstance(r, list) and len(r) == 6]


def dukascopy(symbol):
    cursor = END * 1000
    for _ in range(35):
        rows = chart(symbol, '1HOUR', cursor, 30000)
        if not rows:
            return
        earliest = min(r[0] for r in rows)
        if earliest >= cursor:
            raise ValueError('Non-decreasing chart cursor')
        yield rows
        if earliest < START * 1000:
            return
        cursor = earliest - 1000
    raise ValueError('Dukascopy paging limit exhausted')


def histdata(symbol, year):
    # The clock of this dated archive is tested in fx_sources.archive_clock.
    base = ('https://raw.githubusercontent.com/scottmudge/FX-1-Minute-Data/'
            '16790bee09586373165573f30b6c6bb372897e84/')
    return get(base + f'2000-Jun2019/{symbol.lower()}/DAT_ASCII_{symbol}_M1_{year}.zip')


def binary(symbol, period, day=False):
    suffix = ('BID_candles_day_1.bi5' if day else
              f'{period.month - 1:02}/BID_candles_hour_1.bi5')
    return get(f'https://datafeed.dukascopy.com/datafeed/{symbol}/{period.year}/{suffix}')


def ecb(ccy):
    return get(ECB + f'EXR/D.{ccy}.EUR.SP00.A?format=csvdata')


def prefetch(item):
    source, symbol = item
    try:
        if source == 'Duka':
            n = sum(map(len, dukascopy(symbol)))
        elif source == 'Fed':
            n = len(get(H10))
        elif source == 'ECB':
            n = len(ecb(symbol))
        else:
            n = len(yahoo(symbol, source == 'hourly').get('timestamp', []))
        print(source, symbol, n, flush=True)
    except Exception as e:
        print(source, symbol, type(e).__name__, str(e)[:100], flush=True)


if __name__ == '__main__':
    jobs = [('Fed', 'H10'), ('hourly', 'USDCNH')]
    for pair in ONSHORE:
        jobs.extend([('Duka', pair), ('daily', pair), ('hourly', pair)])
    jobs += [('ECB', s) for s in 'USD IDR PHP'.split()]
    for pair in PAIRS:
        if pair not in ONSHORE:
            jobs += [('Duka', pair)]
            if pair not in METALS:
                jobs += [('daily', pair)]
    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(prefetch, jobs))
