"""Frozen public source checks for item 4. Adapted from D08 markets.cmt and positions."""

from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
import subprocess
from urllib.parse import urlparse
from zipfile import ZipFile

import numpy as np
import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
SCAN = '590753c4ef3c796014085b8ae2d3c936c4069d47'
END = pd.Timestamp('2026-12-21')
HOSTS = {'home.treasury.gov', 'www.federalreserve.gov', 'www.cftc.gov'}
NEEDED = {'h15.zip', 'tsy2026.csv', *(f'tff{year}.zip' for year in range(2023, 2027))}


def acquire(cache, offline):
    """Never request a failed source or follow a redirect. Preserve dated data outside Git."""
    cache = Path(cache).resolve()
    if cache.is_relative_to(HERE.parents[3]):
        raise ValueError('Pass an external cache folder')
    cache.mkdir(exist_ok=True, parents=True)
    archive = {}
    for row in pd.read_csv(HERE / 'sources.csv', dtype=str).itertuples():
        name = row.file
        assert Path(name).name == name
        if row.status == 'git':
            data = subprocess.check_output(
                ['git', 'cat-file', 'blob', f'{SCAN}:research/d08/code/{name}'], cwd=HERE)
            assert sha256(data).hexdigest() == row.sha256
            if name.endswith('csv'):
                archive[name] = pd.read_csv(BytesIO(data))
        elif name in NEEDED:
            fp = cache / name
            if not fp.exists():
                if offline:
                    raise FileNotFoundError(fp)
                target = urlparse(row.url)
                assert target.scheme == 'https' and target.hostname in HOSTS and row.status == '200'
                r = requests.get(row.url, timeout=120, allow_redirects=False,
                                 headers={'User-Agent': 'D08b-public-research/1.0'})
                if r.status_code != 200:
                    raise ValueError(f'{name} returned {r.status_code}')
                fp.write_bytes(r.content)
    return archive


def h15_and_treasury(cache, scan):
    """D08 590753c markets.py cmt(), now with earlier history, effective funds and 5y."""
    body = ZipFile(cache / 'h15.zip').read('H15_data.xml')

    def h15(code):
        raw = body.split(f'SERIES_NAME="{code}"'.encode(), 1)[1].split(b'</kf:Series>', 1)[0]
        pairs = re.findall(rb'OBS_STATUS="A" OBS_VALUE="([-0-9.]+)" TIME_PERIOD="([0-9-]+)"', raw)
        x = pd.Series({pd.Timestamp(d.decode()): float(v) for v, d in pairs}).sort_index()
        assert len(x) == len(pairs) and x.index.is_unique and np.isfinite(x).all()
        return x.loc[:'2026-12-18']  # Last H.15 mark available at the freeze

    tsy = pd.read_csv(cache / 'tsy2026.csv', index_col='Date', parse_dates=['Date'],
                      date_format='%m/%d/%Y').sort_index().loc[:END]
    out = {}
    for n in [10, 5]:
        base = h15(f'RIFLGFCY{n:02d}_N.B')
        recent = tsy[f'{n} Yr'].dropna()
        overlap = recent.index.intersection(base.index)
        assert len(overlap) == 242 and (base[overlap] == recent[overlap]).all()
        x = recent.combine_first(base)
        assert x.index.is_unique and x.index[-1] == END and x.index[0] == pd.Timestamp('1962-01-02')
        out[n] = x
    check = scan['market_coverage.csv'].set_index('asset').loc['US10Y']
    assert series_hash(out[10].loc['1988':]) == check.sha256
    return out, h15('RIFSPFF_N.B').loc['1962':]


def series_hash(s):
    data = s.rename_axis('date').rename('value').to_csv(float_format='%.12g', lineterminator='\n')
    return sha256(data.encode()).hexdigest()


def positioning(cache, scan):
    """Replicate D08 three-year midrank. Do not double count 14 and 16 Dec."""
    parts = []
    for year in range(2023, 2027):
        raw = pd.read_csv(cache / f'tff{year}.zip', dtype={'CFTC_Contract_Market_Code': str},
                          parse_dates=['Report_Date_as_YYYY-MM-DD'], low_memory=False)
        parts.append(raw[raw.CFTC_Contract_Market_Code == '043602'])
    data = pd.concat(parts).set_index('Report_Date_as_YYYY-MM-DD').sort_index()
    now = pd.Timestamp('2026-12-16')
    pool = data[(data.index > now - pd.DateOffset(years=3)) & (data.index <= now)]
    pool = pool.drop(pd.Timestamp('2026-12-14'))
    net = pool.Lev_Money_Positions_Long_All - pool.Lev_Money_Positions_Short_All
    latest = int(net.loc[now])
    rank = 100 * ((net < latest).sum() + .5 * (net == latest).sum()) / len(net)
    pin = scan['position_check.csv'].set_index('asset').loc['US10Y']
    assert net.index.is_unique and (latest, len(net)) == (pin.net, pin.rank_n)
    assert abs(rank - pin.pctile) < 1e-6 and pin.released == '2026-12-18'
    return latest, float(rank), net


def verify_vintage(yields, funding, net):
    """Allow later updates only if the exact available vintages are unchanged."""
    hashes = pd.read_csv(HERE / 'series.csv').set_index('series')
    for name, x in [('10y', yields[10]), ('5y', yields[5]), ('EFFR', funding), ('TFF_net', net)]:
        if hashes.loc[name, 'sha256'] != series_hash(x):
            raise ValueError(f'{name} revised. Restore 22 Dec vintage before claiming replication.')
