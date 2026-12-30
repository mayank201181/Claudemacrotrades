"""Fetch only public inputs. Run first. No outcomes are computed in this module."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from urllib.parse import quote
import exchange_calendars as xc
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / '.cache/vix'
OUT = ROOT / 'vix'
SCAN = '6bec1974e2bba9f2a9a40d0bf46d443cf84b06ac'
CAL = '7347b50e9ea982b251341c058608c93cbc1b2d0a'
CUTOFF = pd.Timestamp('2026-12-28')
CACHE.mkdir(parents=True, exist_ok=True)


def blob(rev, file):
    return subprocess.check_output(['git', 'show', rev + ':' + file], cwd=ROOT)


def scan_table(file):
    return pd.read_csv(BytesIO(blob(SCAN, 'research/d15/t03_' + file + '.csv')))


def d15():
    # Import pinned screen, grid and input readers unchanged. Cache only under D15b.
    folder = CACHE / 'code'
    folder.mkdir(exist_ok=True)
    (folder / 't03_sources.py').write_bytes(blob(SCAN, 'research/d15/code/t03_sources.py'))
    sys.path.insert(0, str(folder))
    import t03_sources
    return t03_sources


def expiry(year, month):
    """Standard VX expires 30 days before next month's third Friday, holiday adjusted."""
    cal = xc.get_calendar('XNYS', start='1990', end='2028')
    first = pd.Timestamp(year, month, 1) + pd.offsets.MonthBegin(1)
    fri = first + pd.offsets.WeekOfMonth(week=2, weekday=4)
    fri = cal.date_to_session(fri, direction='previous')
    return cal.date_to_session(fri - pd.Timedelta(days=30), direction='previous')


def contracts():
    return {expiry(x.year, x.month): x for x in pd.date_range('2004-05-01', '2027-02-01', freq='MS')}


def sources():
    urls = {}
    for date, stamp in contracts().items():
        base = 'https://cdn.cboe.com/'
        code = 'FGHJKMNQUVXZ'[stamp.month-1] + stamp.strftime('%y')
        if stamp < pd.Timestamp(2014, 1, 1):
            url = base + 'resources/futures/archive/volume-and-price/CFE_' + code + '_VX.csv'
        else:
            url = base + f'data/us/futures/market_statistics/historical_data/VX/VX_{date.date()}.csv'
        urls['vx_' + str(date.date())] = url
    for k, sym in dict(VIXY='VIXY', VXX='VXX', VXN='^VXN', RVX='^RVX', VXO='^VXO',
                       VSTOXX='^V2TX', VDAX='^VDAX', VIX_live='^VIX', PUT='^PUT').items():
        url = 'https://query1.finance.yahoo.com/v8/finance/chart/' + quote(sym, safe='')
        urls[k] = url + ('?interval=1m&range=5d' if k == 'VIX_live' else
                         '?interval=1d&period1=473385600&period2=1798502400')
    urls['NikkeiVI'] = 'https://indexes.nikkei.co.jp/nkave/historical/nikkei_stock_average_vi_daily_en.csv'
    raw = 'https://raw.githubusercontent.com/'
    urls['CboeSpot'] = raw + 'manumartinb/vix-term-structure/871e9494f1db72abb5c1a24809b407a3f70db087/data/vix_spot_cboe.csv'
    urls['VDAX_history'] = raw + 'mauriceschmetzer/Interest-Rates/6c72ec967312192f732473f3862d3390ee82e0ca/Clean_Data/VDAX.csv'
    rvx = raw + 'Dhruv-cs50/autonomous-volatility-forecasting/fb17b216bffbe3f7cf413564eb6d8e8fbe9791fd/data/vendor_payloads/cboe_vix/RVX/20261217T124707Z'
    urls['RVX_history'] = rvx + '.csv.gz'
    urls['RVX_meta'] = rvx + '.meta.json'
    for key in ('VXOCLS','VIXCLS'):
        urls[key] = raw + 'Rayyan-Oumlil/risk-engine-cpp/e5d2c43052d1611688e64e7fcb938df7a6c60d88/data/raw/' + key + '.csv'
    urls['v2tx_old'] = raw + 'yhilpisch/eurexas/580b80b4153db98c6b0f62d5dc0a53da26c3e7cc/vstoxx/data/vs.csv'
    urls['v2tx'] = raw + 'GiovaBela03/Deep_Hedging_EURO_STOXX/a52a468c600ce231a5921f9c0b4d08a1d95bc53a/data/vstoxx.csv'
    urls['auction_old'] = raw + 'mrgeneko/wealth-tracker/aff7b68e2da41fbd86613d78a822091fadaa989c/config/Auctions_Query_19791115_20251215.csv'
    urls['auction'] = raw + 'skanderbellil/Bayes-ically-Rich/78328bc8428223287bdcf16cab4fc700bde59ee3/datasets/treasury_auctions.csv.gz'
    base = 'https://www.federalreserve.gov/monetarypolicy/'
    urls['Fed'] = base + 'fomccalendars.htm'
    for year in range(1990,2021):
        urls['Fed'+str(year)] = base + f'fomchistorical{year}.htm'
    for k in ('VIX','VXO','RVX'):
        urls['fred_'+k] = 'https://fred.stlouisfed.org/graph/fredgraph.csv?id=' + k + 'CLS'
        urls['cboe_'+k] = 'https://cdn.cboe.com/api/global/us_indices/daily_prices/' + k + '_History.csv'
    return urls


def get(pair):
    key, url = pair
    path = CACHE / key
    receipt = CACHE / (key + '.json')
    if path.is_file() and receipt.is_file():
        meta = json.loads(receipt.read_text())
        if meta['url']==url and sha256(path.read_bytes()).hexdigest()==meta['sha256']:
            return
    meta = dict(key=key, url=url, fetched_utc=datetime.now(timezone.utc).isoformat())
    try:
        r = requests.get(url, headers={'User-Agent':'Mozilla/5.0'}, timeout=24, allow_redirects=False)
        meta['status'] = r.status_code
        if r.status_code == 200:
            path.write_bytes(r.content)
            meta['sha256'] = sha256(r.content).hexdigest()
    except requests.RequestException as e:
        meta['status'] = type(e).__name__
    receipt.write_text(json.dumps(meta))


if __name__ == '__main__':
    scan = d15()
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(scan.fetch, ['VIX','SPX','MOVE','MOVE_named']))
        list(pool.map(get, sources().items()))
