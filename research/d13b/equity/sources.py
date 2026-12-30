"""Acquire public inputs only. No returns, rankings or signals computed here."""
from concurrent.futures import ThreadPoolExecutor
import ast
from datetime import datetime, timezone
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
from urllib.parse import quote
from urllib.request import Request, urlopen
import time

import pandas as pd

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / '.cache'
CACHE.mkdir(exist_ok=True)
D13 = '5205a4d9ca2bd47aacc48511af12c3b03ad902cf'


def d13(path):
    return subprocess.check_output(['git', 'show', f'{D13}:research/d13/{path}'], cwd=ROOT)


def read(name):
    return pd.read_csv(io.BytesIO(d13('data/t05_' + name + '.csv')))


def mapping(name, module='t05_inputs'):
    for st in ast.parse(d13(f'code/{module}.py')).body:
        if isinstance(st, ast.Assign) and getattr(st.targets[0], 'id', '') == name:
            return ast.literal_eval(st.value)
    raise KeyError(name)


EQUITY = mapping('EQUITIES')
ETFS = 'EWA EWO EWK EWC EWD EWG EWH EWI EWJ EWM EWW EWN EWS EWP EWL EWU EWQ EWZ EWY EWT EZA EIDO INDA MCHI THD EPHE EIS ENZL EPU ECH TUR EIRL EPOL EDEN EFNL ENOR'.split()
SYMBOLS = [s for s, v in EQUITY.values()] + ETFS + ['DX-Y.NYB', '^VIX', '^990100-USD-STRD']
URLS = {symbol: 'https://query1.finance.yahoo.com/v8/finance/chart/' + quote(symbol, safe='=.-')
        + '?period1=0&period2=1798243200&interval=1d' for symbol in SYMBOLS}
URLS.update({r.key: r.source for r in read('sources').itertuples()
             if r.key.startswith('twse_') or r.key == 'nifty_full.csv'})
URLS.update({'H10.zip': 'https://www.federalreserve.gov/datadownload/Output.aspx?rel=H10&filetype=zip',
             'ecb.csv': 'https://data-api.ecb.europa.eu/service/data/EXR/D.USD+GBP+JPY+AUD+CHF+CAD+BRL+CNY+INR+IDR+SGD+KRW+HKD.EUR.SP00.A?format=csvdata&detail=dataonly&endPeriod=2026-12-25'})

URLS['vam.xlsx'] = 'https://www.aqr.com/-/media/AQR/Documents/Insights/Data-Sets/Value-and-Momentum-Everywhere-Factors-Monthly.xlsx'
URLS['vam_portfolio.xlsx'] = 'https://www.aqr.com/-/media/AQR/Documents/Insights/Data-Sets/Value-and-Momentum-Everywhere-Portfolios-Monthly.xlsx'
URLS['tsmom.xlsx'] = 'https://www.aqr.com/-/media/AQR/Documents/Insights/Data-Sets/Time-Series-Momentum-Factors-Monthly.xlsx'

URLS['tax.html'] = 'https://www.nber.org/papers/w6616'
URLS['season.html'] = 'https://www.nber.org/papers/w20815'
URLS['prices.html'] = 'https://www.aqr.com/Insights/Research/Journal-Article/Value-and-Momentum-Everywhere'
URLS['time.html'] = 'https://www.aqr.com/Insights/Research/Journal-Article/Time-Series-Momentum'
URLS['dollar.html'] = 'https://www.bis.org/publ/qtrpdf/r_qt2012b.htm'

URLS['bis.zip'] = 'https://data.bis.org/static/bulk/WS_XRU_csv_flat.zip'

def acquire(key):
    url = URLS[key]
    p = CACHE / key
    m = CACHE / (key + '.metadata')
    if p.exists() and m.exists():
        info = json.loads(m.read_text())
        if info['source'] == url and info['sha256'] == sha256(p.read_bytes()).hexdigest():
            return p
    for i in range(3):
        try:
            req = Request(url, headers={'User-Agent': 'Mozilla/5.0 D13b Research'})
            with urlopen(req, timeout=55) as stream:
                b = stream.read()
            if not b:
                raise ValueError('empty data')
            if key in SYMBOLS:
                assert json.loads(b)['chart']['result'][0]['timestamp']
            p.write_bytes(b)
            meta = dict(key=key, source=url, fetched_utc=datetime.now(timezone.utc).isoformat(timespec='seconds'),
                        sha256=sha256(b).hexdigest())
            m.write_text(json.dumps(meta))
            print(key, len(b), flush=True)
            return p
        except Exception as exc:
            if getattr(exc, 'code', 0) in [403, 404] or i == 2:
                print('Unavailable', key, str(exc), flush=True)
                return None
            time.sleep(3 * (i + 1))


def fetch():
    with ThreadPoolExecutor(max_workers=4) as pool:
        return dict(zip(URLS, pool.map(acquire, URLS)))


if __name__ == '__main__':
    fetch()
