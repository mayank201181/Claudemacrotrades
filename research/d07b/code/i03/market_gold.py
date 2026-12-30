"""Pinned gold inputs additional to D07. Run from research/d07b/."""
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZipFile
import re

import numpy as np
import pandas as pd
import requests

from common import price
from inputs_d07 import HISTORY as INPUTS, verify
from sources import CACHE, WORK, read_git

OUT = Path('i03')
RAW = WORK / 'i03'
PST = 'bbf5cf823e16be1cca27493a94099eb8cf33f6e7'
CARRONE = '6c55fac8986b651594580dd550109e0c8e9ddfc2'


def checked_inputs():
    """Check task and committed rules, then verify additional external inputs."""
    verify()
    RAW.mkdir(exist_ok=True, parents=True)
    receipts = pd.concat([
        pd.read_csv(OUT / 'sources.csv'),
        pd.read_csv(OUT / 'prior_receipts.csv').query("file in ['config', 'spreads']")
    ]).set_index('file', verify_integrity=True)
    for name in ('GOLD.csv', 'lbma_gold_daily.csv', 'shiller_ie.xls', 'config', 'spreads'):
        row = receipts.loc[name]
        dest = RAW / name
        if not dest.exists():
            if name == 'shiller_ie.xls':
                payload = read_git(INPUTS, 'history/shiller_ie.xls')
            else:
                u = urlsplit(row.url)
                assert u.scheme == 'https' and u.hostname == 'raw.githubusercontent.com'
                assert u.path.split('/')[3] == (CARRONE if name == 'lbma_gold_daily.csv' else PST)
                reply = requests.get(row.url, timeout=120, allow_redirects=False,
                                     headers={'User-Agent': 'D07b-public-research/1.0'})
                if reply.status_code != 200:
                    raise ValueError(f'{name} HTTP {reply.status_code}')
                payload = reply.content
            assert sha256(payload).hexdigest() == row.sha256, name
            dest.write_bytes(payload)
        assert sha256(dest.read_bytes()).hexdigest() == row.sha256, name
    assert read_git(INPUTS, 'history/shiller_ie.xls') == (RAW / 'shiller_ie.xls').read_bytes()


def round_trip():
    """USD per troy ounce. Two executions per round trip."""
    meta = pd.read_csv(RAW / 'config', index_col='Instrument').loc['GOLD']
    spread = pd.read_csv(RAW / 'spreads', index_col='Instrument').at['GOLD', 'SpreadCost']
    assert (meta.Currency, meta.Pointsize, meta.PerBlock, spread) == ('USD', 100, 2.47, .096)
    return 2 * (spread + meta.PerBlock / meta.Pointsize)


def london_pm():
    source = pd.read_csv(RAW / 'lbma_gold_daily.csv', index_col='date', parse_dates=['date'])
    x = source.gold_pm_usd.sort_index().dropna().loc[:'2000-03']
    assert x.index.is_unique and x.gt(0).all() and x.index.weekday.max() < 5
    return x


def contracts():
    chain = pd.read_csv(RAW / 'GOLD.csv', index_col='DATETIME', parse_dates=['DATETIME'])
    chain = chain[chain.index.strftime('%H:%M:%S').isin(['23:00:00', '21:00:00'])]
    assert chain.index.is_unique
    return chain


def nominal():
    """Same H.15 key and status filter as D07 markets.cmt, without the 1998 truncation."""
    xml = ZipFile(CACHE / 'h15.zip').read('H15_data.xml')
    block = xml.split(b'SERIES_NAME="RIFLGFCY10_N.B"', 1)[1].split(b'</kf:Series>', 1)[0]
    values = re.findall(rb'OBS_STATUS="A" OBS_VALUE="([-0-9.]+)" TIME_PERIOD="([0-9-]+)"', block)
    series = pd.Series({pd.Timestamp(d.decode()): float(v) for v, d in values}).sort_index()
    assert len(series) == len(values) and series.index.min().year <= 1974
    shared = price('US10Y').loc[:'2022']
    np.testing.assert_allclose(series.loc[shared.index], shared)
    return series.loc['1974':'2022']


def proxy_yield():
    """CMT 10y less 12m inflation, lagged two months at BOTH ends of every comparison."""
    nom = nominal()
    sheet = pd.read_excel(RAW / 'shiller_ie.xls', sheet_name='Data', header=None,
                          usecols=[0, 4], names=['period', 'cpi'])
    periods = pd.to_numeric(sheet.period, errors='coerce')
    cpi = pd.to_numeric(sheet.cpi, errors='coerce')
    ok = periods.between(1972, 2023) & cpi.notna()
    yyyymm = np.rint(100 * periods.loc[ok]).astype(int)
    months = pd.to_datetime(yyyymm.astype(str), format='%Y%m').dt.to_period('M')
    cpi = pd.Series(cpi.loc[ok].to_numpy(), index=pd.PeriodIndex(months))
    assert cpi.index.equals(pd.period_range(cpi.index[0], cpi.index[-1], freq='M'))
    yoy = 100 * (cpi / cpi.shift(12) - 1)
    lag = nom.index.to_period('M') - 2
    inflation = yoy.loc[lag].to_numpy()
    assert np.isfinite(inflation).all()
    return nom - inflation
