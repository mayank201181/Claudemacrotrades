"""Public marks for D04. Refuse redirects. Cache raw sources only below ignored work/."""
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import json
import re

import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'work'
US = WORK / 'public_us'
CUT = pd.Timestamp('2026-12-17')
SOURCES = {
    'h15.zip': 'https://www.federalreserve.gov/datadownload/Output.aspx?rel=H15&filetype=zip',
    'treasury.csv': ('https://home.treasury.gov/resource-center/data-chart-center/interest-rates/'
                     'daily-treasury-rates.csv/2026/all?type=daily_treasury_yield_curve'
                     '&field_tdr_date_value=2026&page&_format=csv'),
    'hy_archive.json': ('https://raw.githubusercontent.com/GeromicG/geromicg.github.io/'
                        'cfcb3592dff011712406d1181ca063d5c7b8e43e/BAMLH0A0HYM2.json'),
    'hy_update.csv': ('https://raw.githubusercontent.com/achl0902-web/back-testing/'
                      'c624a4ce3d774cc6bb77300503ad6212545225c8/qld/data/macro/BAMLH0A0HYM2.csv'),
}
SYMBOLS = {'SOX': '%5ESOX', 'SPX': '%5EGSPC'}
for key, sym in SYMBOLS.items():
    SOURCES[f'{key}.json'] = (f'https://query1.finance.yahoo.com/v8/finance/chart/{sym}'
                              '?period1=567993600&period2=1797552000&interval=1d')
for year in range(2010, 2027):
    SOURCES[f'tff{year}.zip'] = f'https://www.cftc.gov/files/dea/history/fut_fin_txt_{year}.zip'
SOURCES['back.zip'] = 'https://www.cftc.gov/files/dea/history/fin_fut_txt_2006_2016.zip'


def fetch(key):
    US.mkdir(exist_ok=True, parents=True)
    path = US / key
    meta = US / (key + '.meta')
    url = SOURCES[key]
    if not path.exists():
        r = requests.get(url, timeout=90, headers={'User-Agent': 'D04-public-research/1.0'},
                         allow_redirects=False)
        if r.status_code != 200:
            raise ValueError(f'{key} HTTP {r.status_code}')
        info = dict(input=key, url=url, fetched_utc=datetime.now(UTC).isoformat(timespec='seconds'),
                    sha256=sha256(r.content).hexdigest())
        meta.write_text(json.dumps(info))
        path.write_bytes(r.content)
    rec = json.loads(meta.read_text())
    assert rec['url'] == url and rec['sha256'] == sha256(path.read_bytes()).hexdigest()
    return path


@lru_cache
def yields():
    """C12 rates.us_data with a 10y column and the D04 close."""
    raw = ZipFile(fetch('h15.zip')).read('H15_data.xml')
    recent = pd.read_csv(fetch('treasury.csv'), index_col='Date', parse_dates=['Date'],
                         date_format='%m/%d/%Y').sort_index().loc[:CUT]
    result = {}
    for years in (2, 10):
        code = f'RIFLGFCY{years:02}_N.B'
        series = raw.split(f'SERIES_NAME="{code}"'.encode(), 1)[1].split(b'</kf:Series>', 1)[0]
        pairs = re.findall(r'OBS_STATUS="A" OBS_VALUE="([-0-9.]+)" TIME_PERIOD="([0-9-]+)"', series.decode())
        old = pd.Series({pd.Timestamp(d): float(v) for v, d in pairs}).sort_index().loc[:CUT]
        new = recent[f'{years} Yr'].dropna()
        both = new.index.intersection(old.index)
        assert len(both) >= 200 and np.allclose(new[both], old[both], atol=.010001)
        result[years] = new.combine_first(old)
    return pd.DataFrame(result).sort_index()


def index_close(key):
    raw, = json.loads(fetch(key + '.json').read_bytes())['chart']['result']
    assert raw['meta']['symbol'] == SYMBOLS[key].replace('%5E', '^')
    assert raw['meta']['dataGranularity'] == '1d'
    dates = pd.to_datetime(raw['timestamp'], unit='s', utc=True).tz_convert(
        'America/New_York').tz_localize(None).normalize()
    x = pd.Series(raw['indicators']['quote'][0]['close'], index=dates).dropna().loc[:CUT]
    x = x.loc[x.index.weekday < 5]
    assert x.index.is_unique and x.index.is_monotonic_increasing and x.gt(0).all()
    import exchange_calendars as xc
    sessions = xc.get_calendar('XNYS', start='1988-01-01', end=CUT).sessions
    assert x.index.equals(sessions[sessions >= x.index[0]])
    return x.round(2)


if __name__ == '__main__':
    def acquire(k):
        try:
            print(k, fetch(k).stat().st_size, flush=True)
        except Exception as exc:
            print(k, exc, flush=True)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(acquire, SOURCES))
    print(yields().tail())
    for name in SYMBOLS:
        x = index_close(name)
        print(name, x.index.min(), x.tail(4), x.pct_change().tail(2) * 100)
