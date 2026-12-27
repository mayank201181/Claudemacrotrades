"""D13 T04 | public inputs. Run from any directory. Raw responses stay in .cache."""
from functools import lru_cache
import hashlib
import json
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / '.cache' / 't04'
CACHE.mkdir(parents=True, exist_ok=True)
TREASURY = 'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rate-archives/'
FED = 'https://www.federalreserve.gov/datadownload/Output.aspx?rel={}&filetype=zip'
EIA = 'https://www.eia.gov/dnav/pet/hist_xls/{}d.xls'
SOURCES = {'cl1.xls': EIA.format('RCLC1'), 'H10.zip': FED.format('H10'), 'H15.zip': FED.format('H15'),
           'wti.xls': EIA.format('RWTC'), 'brent.xls': EIA.format('RBRTE')}
SOURCES['fx.csv'] = ('https://data-api.ecb.europa.eu/service/data/EXR/D.CAD+NOK+USD.EUR.SP00.A'
                     '?format=csvdata&startPeriod=1999-01-01&endPeriod=2026-12-25')
for stem, history in [('par','1990-2023'), ('par-real','2003-2023')]:
    for yr in [history, 2024, 2025, 2026]:
        name = f'{stem}-yield-curve-rates-{yr}.csv'
        SOURCES[name] = TREASURY + name


def load(name):
    path = CACHE / name
    if not path.exists():
        url = SOURCES[name]
        with urlopen(Request(url,headers={'User-Agent':'D13 public research'}),timeout=60) as response:
            data = response.read()
        meta = dict(url=url, fetched=datetime.now(timezone.utc).isoformat(timespec='seconds'),
                    bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
        path.with_suffix('.json').write_text(json.dumps(meta))
        path.write_bytes(data)
    meta = json.loads(path.with_suffix(".json").read_text())
    assert meta["url"] == SOURCES[name] and meta["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    return path


if __name__ == '__main__':
    for name in SOURCES:
        try:
            path = load(name)
            print(name, path.stat().st_size, path.read_bytes()[:60], flush=True)
        except OSError as exc:
            print(name,exc,flush=True)


def treasury():
    """US Treasury published yield dates, 2y and 10y yields, implied 10y BE in pct.

    Adapted from hybrid/us_inflation.py. Real yields begin in 2003.
    """
    frames = []
    for stem in ('par', 'par-real'):
        years = []
        for name in SOURCES:
            if not name.startswith(stem+'-yield-'):
                continue
            table = pd.read_csv(load(name))
            table.columns = table.columns.str.lower()
            table.index = pd.to_datetime(table['date'], format='%m/%d/%Y')
            keep = {'2 yr': '2y', '10 yr': '10y'} if stem=='par' else {'10 yr':'real'}
            years.append(table[list(keep)].rename(columns=keep).astype(float))
        frames.append(pd.concat(years,verify_integrity=True).sort_index())
    panel = pd.concat(frames, axis=1).loc[:'2026-12-25']
    panel['be'] = (panel['10y'] - panel['real']).round(2)
    return panel[['2y','10y','be']]


@lru_cache(maxsize=2)
def fed(key):
    """Fed H.10/H.15 daily series by publisher name. Non-A status is NaN.

    Adapted from analogs/reference.py and research/c17/check_real_rates.py.
    """
    assert key in ('H10','H15')
    series = {}
    with zipfile.ZipFile(load(key+'.zip')) as z, z.open(key+'_data.xml') as stream:
        for _, e in ET.iterparse(stream):
            if not e.tag.endswith('}Series'):
                continue
            n = e.get('SERIES_NAME')
            if (key=='H10' and '.B.' in n) or (n.startswith('RIFLGFCY') and n.endswith('.B')):
                obs = {r.get('TIME_PERIOD'): float(r.get('OBS_VALUE')) if r.get('OBS_STATUS')=='A' else float('nan')
                       for r in e if r.tag.endswith('}Obs')}
                x = pd.Series(obs, dtype=float, name=n)
                x.index = pd.to_datetime(x.index,format='%Y-%m-%d')
                series[n] = x.sort_index().loc[:'2026-12-25']
            e.clear()
    return series


def eia(label):
    """EIA daily assessment or futures close ending at date of observation. No imputation."""
    raw = pd.read_excel(load(label+'.xls'), sheet_name=1, header=2, index_col='Date').iloc[:,0]
    assert raw.index.is_unique and raw.index.is_monotonic_increasing
    return raw.astype(float).loc[:'2026-12-25'].rename(label)
