"""Download and freeze the approved public close panel, then re-read thirty source values."""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import sys
import time
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from hps.data import REVERSED_CROSSES, compose_panel, parse_feed, provider
from hps.sources import asset_catalog

START = pd.Timestamp('2010-01-01')
END = pd.Timestamp('2026-12-01')
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/129.0.0.0 Safari/537.36'
SEED = 20261202
CONFIG = ROOT / 'config'


def request(url: str) -> bytes:
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers={'User-Agent': UA}), timeout=40) as response:
                return response.read()
        except (OSError, TimeoutError):
            if attempt == 2:
                raise
            time.sleep(1 + attempt)
    raise RuntimeError('unreachable')


def read_source(item: tuple[str, str], cache: Path, refresh: bool) -> tuple[str, pd.Series, dict]:
    key, url = item
    target = cache / key
    log = {'key': key, 'provider': provider(url), 'url': url, 'status': 'ERROR', 'detail': ''}
    try:
        raw = request(url) if refresh or not target.exists() else target.read_bytes()
        target.write_bytes(raw)
        data = parse_feed(raw, url).loc[START:END]
        log.update(n=len(data), first_date=str(data.index.min().date()),
                   last_date=str(data.index.max().date()), sha256=hashlib.sha256(raw).hexdigest())
        if len(data) < 2:
            raise ValueError(f'Published only {len(data)} downloadable historical observations')
        log['status'] = 'OK'
        return key, data, log
    except Exception as exc:
        log['detail'] = str(exc)
        return key, pd.Series(dtype=float), log


def narrow_url(url: str, date: pd.Timestamp) -> str:
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query))
    day = date.strftime('%Y-%m-%d')
    if 'yahoo.com' in parts.netloc:
        # Adjacent dates allow for venues ahead of UTC.
        query['period1'] = int((date - pd.Timedelta(days=2)).tz_localize('UTC').timestamp())
        query['period2'] = int((date + pd.Timedelta(days=3)).tz_localize('UTC').timestamp())
    elif 'fred.stlouisfed.org' in parts.netloc:
        query.update(cosd=day, coed=day)
    elif 'ecb.europa.eu' in parts.netloc:
        query.update(startPeriod=day, endPeriod=day)
    elif 'bankofengland' in parts.netloc:
        query.update(Datefrom=date.strftime('%d/%b/%Y'), Dateto=date.strftime('%d/%b/%Y'))
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), parts.fragment))


def live_rereads(feeds: dict[str, pd.Series], urls: dict[str, str], panel: pd.DataFrame) -> pd.DataFrame:
    rng = np.random.default_rng(SEED)
    # Thirty distinct native assets, then a uniform observed date per asset. Never sample a synthetic.
    eligible = sorted(set(panel.columns).intersection(feeds) - {'WTI'})
    selected = rng.choice(eligible, size=min(30, len(eligible)), replace=False)
    cases = []
    for key in selected:
        dates = feeds[key].index
        date = dates[rng.integers(len(dates))]
        cases.append((key, date, panel.at[date, key], narrow_url(urls[key], date)))
    def verify(case: tuple) -> dict:
        key, date, baseline, url = case
        row = dict(asset=key, date=str(date.date()), baseline=baseline, live=np.nan, status='FAIL',
                   url=url, detail='')
        try:
            live = float(parse_feed(request(url), url).loc[date])
            row.update(live=live, abs_difference=abs(live-baseline),
                       status='PASS' if np.isclose(live, baseline, rtol=1e-10, atol=1e-10) else 'FAIL')
        except Exception as exc:
            row['detail'] = str(exc)
        return row
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        return pd.DataFrame(list(pool.map(verify, cases)))


def document_map(catalog: pd.DataFrame, logs: pd.DataFrame, panel: pd.DataFrame) -> pd.DataFrame:
    all_rows = []
    for asset in catalog.to_dict('records'):
        key = asset['id']
        note, source, time_ref, public_series = '', '', '', ''
        if key in logs.index:
            feed = logs.loc[key]
            source, public_series = feed.provider, feed.url
            if 'yahoo' in source:
                time_ref = 'exchange-local session close, Yahoo OHLC close; split-adjusted, no distributions'
            elif 'fred' in source:
                time_ref = ('H.10 New York noon buying rate' if asset['asset_class']=='fx' else
                            'US Treasury daily constant-maturity indicative quotes' if asset['asset_class']=='rates'
                            else 'CBOE daily closing level')
            elif 'ecb' in source:
                time_ref = 'ECB modeled euro-area AAA sovereign zero-coupon spot yield'
                note = 'AAA euro benchmark proxy for German government bond'
            elif 'bankofengland' in source:
                time_ref = 'UK daily fitted 10-year nominal par gilt yield'
            elif 'mof.go.jp' in source:
                time_ref = 'Japan MoF daily 10-year JGB constant-maturity yield'
                public_series += ' | '+logs.loc['jp_latest','url']
            if feed.status != 'OK':
                note = feed.detail
        elif key in ['USDPHP','USDIDR','USDTRY','USDHUF']:
            source = 'ECB EXR'
            public_series = ' | '.join(logs.loc[['ecb'+key[3:],'ecbUSD'],'url'])
            time_ref = 'same ECB afternoon reference fixing, ratio of two official EUR legs'
            note = 'No Fed H.10 series for this currency'
        elif asset['compute_method']:
            source, public_series = 'computed', asset['leg1']+' | '+asset['leg2']
            time_ref = 'same observation date; see both components'
            if key=='EURHUF':
                note = 'mixed ECB afternoon / H.10 noon fixings; second private HUF ID inferred'
            if key in REVERSED_CROSSES:
                note = 'Named ratio in prices.csv; May TS divides in reverse. legacy_panel restores snapshot.'
        elif key == 'USDCNH':
            source = 'unavailable'
            public_series = 'https://www.federalreserve.gov/releases/h10/current/ | https://www.bankofengland.co.uk/markets/market-notices/2016/exchange-rate-information-for-calculation-of-the-sdr-october-2016'
            note = 'Unavailable in main H.10 panel; DEXCHUS and ECB CNY are onshore. BoE submits offshore SDR observations to the IMF, with possible source fallback; see CNH supplement.'
        elif key == 'AU10Y':
            source = 'unavailable'
            public_series = 'https://fred.stlouisfed.org/series/IRLTLT01AUM156N'
            note = 'Permitted OECD/FRED yield is monthly. RBA F2 daily series outside specified publisher list.'
        else:
            source = 'unidentified'
            note = 'No symbol supplied for private-universe slot.'
        if key in ['GOLD','SILVER']:
            note = 'Yahoo continuous front futures proxy for snapshot cash metal; includes futures basis and roll.'
        if key=='USO' or key=='WTI':
            note = 'WTI and USO share identical USO ETF as in snapshot; duplicate candidate.'
        values = panel[key].dropna() if key in panel else pd.Series(dtype=float)
        if values.empty and asset['compute_method']:
            note += ' CNH component unavailable in primary panel.'
        all_rows.append({**asset, 'provider':source,'public_series_or_legs':public_series,
                         'observation_reference':time_ref,'availability':'available' if len(values) else 'unavailable',
                         'n':len(values),'first_date':str(values.index[0].date()) if len(values) else '',
                         'last_date':str(values.index[-1].date()) if len(values) else '', 'implementation_note':note})
    return pd.DataFrame(all_rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, default=ROOT.parent/'a37cache')
    parser.add_argument('--refresh', action='store_true', help='force network re-fetch of all source series')
    parser.add_argument('--skip-live-check', action='store_true')
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    (ROOT/'data').mkdir(exist_ok=True)
    catalog = asset_catalog()
    urls = pd.read_csv(CONFIG/'input_feeds.csv').set_index('key').url.to_dict()
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(lambda item: read_source(item, args.cache, args.refresh), urls.items()))
    feeds = {k: s for k, s, log in results if log['status']=='OK'}
    logs = pd.DataFrame([i[2] for i in results]).set_index('key')
    logs.to_csv(ROOT/'data_sources.csv')
    panel = compose_panel(feeds, catalog)
    panel.to_csv(ROOT/'data/prices.csv', float_format='%.15g')
    document_map(catalog, logs, panel).to_csv(ROOT/'data_map.csv', index=False)
    if not args.skip_live_check:
        live_rereads(feeds, urls, panel).to_csv(ROOT/'live_rereads.csv', index=False, float_format='%.15g')
    print(f'{len(panel)} observation dates, {len(panel.columns)} assets with historical data, {len(catalog)} mapped slots.')


if __name__ == '__main__':
    main()
