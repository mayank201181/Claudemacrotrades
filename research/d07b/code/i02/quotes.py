"""Public item 2 execution data. Store payloads under D07_WORK, only receipts in Git."""
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
from urllib.parse import quote, urlsplit

import numpy as np
import pandas as pd
import requests

OUT = Path(__file__).resolve().parents[2] / 'i02'
WORK = Path(os.environ['D07_WORK']).resolve()
RAW = WORK / 'i02' / 'cache'
if RAW.is_relative_to(OUT.parents[2]):
    raise ValueError('Keep D07_WORK outside the checkout.')
NY = 'America/New_York'
CUT = pd.Timestamp('2026-12-18')
# Eric-CYT/macro-watch README at 96913a3851b7a781ba6cf43302eb4b817446ccb6.
WEIGHT = {'EURUSD': -.576, 'USDJPY': .136, 'GBPUSD': -.119,
          'USDCAD': .091, 'USDSEK': .042, 'USDCHF': .036}
# Menkhoff et al. BIS WP 366 Table A.1. Historical full quoted bp, fallback only.
BIS_BP = dict(EURUSD=4.99, USDJPY=12.12, GBPUSD=7.01,
              USDCAD=7.60, USDSEK=14.85, USDCHF=16.11)
HOSTS = {'raw.githubusercontent.com', 'query1.finance.yahoo.com'}
RECEIPTS = OUT / 'execution_sources.csv'


def download(name, url):
    """Do not retry via another host. Reject stale cache and redirected/blocked payloads."""
    if Path(name).name != name or urlsplit(url).hostname not in HOSTS or not url.startswith('https://'):
        raise ValueError(url)
    RAW.mkdir(parents=True, exist_ok=True)
    path, meta = RAW / name, RAW / (name + '.meta')
    if not meta.exists():
        response = requests.get(url, timeout=60, allow_redirects=False,
                                headers={'User-Agent': 'D07b-public-research/1.0'})
        body = response.content
        row = dict(file=name, url=url, fetched_utc=datetime.now(timezone.utc).isoformat(timespec='seconds'),
                   status=response.status_code, size=len(body), sha256=sha256(body).hexdigest())
        if response.status_code == 200:
            path.write_bytes(body)
        meta.write_text(json.dumps(row, sort_keys=True))
    row = json.loads(meta.read_text())
    assert row['file'] == name and row['url'] == url
    if row['status'] != 200:
        raise ValueError(f"Unavailable {name}, HTTP {row['status']}. Stop and review.")
    assert sha256(path.read_bytes()).hexdigest() == row['sha256']
    return row


def costs():
    """Freeze the declared BIS fallback at both clocks. The tick source timed out."""
    s = pd.DataFrame({'abs_weight': pd.Series(WEIGHT).abs(), 'full_bp': pd.Series(BIS_BP)})
    assert np.isclose(s.abs_weight.sum(), 1)
    s['weighted_bp'] = s.full_bp * s.abs_weight
    s['start_month'] = s.index.map({'EURUSD': '1999-01', 'USDJPY': '1978-06'}).fillna('1976-01')
    s['end_month'] = '2010-01'
    s['source'] = 'BIS WP 366 Table A.1'
    s.rename_axis('leg').to_csv(OUT / 'costs.csv', float_format='%.9g')
    dx, euro = s.weighted_bp.sum() / 100, BIS_BP['EURUSD'] / 100
    return {'dxy_daily': dx, 'basket_ny17': dx, 'dxy_ny17': dx,
            'eurusd_ny17': euro, 'eurusd_native': euro}


OANDA = {
    'USDCAD': '5684f716c4bfcdd82b01cdc08105ba4d4a43ba64',
    'USDCHF': '406ce0b11ef2cc83d2b7b5ebd7e422b9212867c7',
    'USDSEK': 'b2b598403db291e62e87396217b53871e6cb4a50',
}


def archive_specs():
    yield 'cad_archive.csv', (
        'https://raw.githubusercontent.com/TerryJDeveau/ratesplot/'
        '7043ad04d8d1a34929d765e3c415139de373e102/ratesplot/data/boc/BD.CDN.2YR.DQ.YLD.csv')
    for pair, rev in OANDA.items():
        repo = f'OANDA_{pair}_{pair}'
        for year in (2000, 2010, 2020):
            name = f'{repo}_D_{year}-01-01_to_{year+9}-12-31.parquet'
            yield name, f'https://raw.githubusercontent.com/bunqii/{repo}/{rev}/D/{name}'
    for symbol, start in [('DX-Y.NYB', '2024-12-23'), ('CAD=X', '2026-11-20'),
                          ('CHF=X', '2026-11-20'), ('SEK=X', '2026-11-20')]:
        period1 = int(pd.Timestamp(start, tz='UTC').timestamp())
        period2 = int((CUT.tz_localize('UTC') + pd.Timedelta(days=1)).timestamp())
        yield symbol.replace('=X', '') + '.json', (
            f'https://query1.finance.yahoo.com/v8/finance/chart/{quote(symbol, safe="")}'
            f'?period1={period1}&period2={period2}&interval=1h')


def fetch():
    records = pd.DataFrame(download(name, url) for name, url in archive_specs())
    records = records.set_index('file', verify_integrity=True).sort_index()
    if RECEIPTS.exists():
        old = pd.read_csv(RECEIPTS).set_index('file')
        assert old.url.equals(records.url)
        for name in old.index:
            # Yahoo metadata varies. Also pin the dates and closes below.
            if not name.endswith('.json'):
                assert old.at[name, 'sha256'] == records.at[name, 'sha256']
    else:
        records.to_csv(RECEIPTS)


def hourly(symbol, hour=16):
    """Read only the final printed mark of a precisely timed hourly bar."""
    path = RAW / (symbol.replace('=X', '') + '.json')
    data, = json.loads(path.read_bytes())['chart']['result']
    assert data['meta']['symbol'] == symbol
    t = pd.to_datetime(data['timestamp'], unit='s', utc=True).tz_convert(NY)
    x = pd.Series(data['indicators']['quote'][0]['close'], index=t).dropna()
    x = x[(x.index.hour == hour) & (x.index.minute == 0) & (x.index.weekday < 5)]
    x.index = x.index.tz_localize(None).normalize()
    x = x.loc[:CUT]
    assert x.index.is_unique and x.index.is_monotonic_increasing and x.gt(0).all()
    assert x.index[-1] == CUT
    return x


def foreign_leg(pair):
    """Apply D07 markets.ohlc and fx_price conventions to the other three legs."""
    files = sorted(RAW.glob(f'OANDA_{pair}_*.parquet'))
    assert len(files) == 3
    bars = pd.concat([pd.read_parquet(path) for path in files]).sort_values('time')
    t = pd.to_datetime(bars.time, unit='s', utc=True).dt.tz_convert(NY)
    assert t.dt.hour.eq(17).all() and t.dt.minute.eq(0).all()
    bars.index = t.dt.tz_localize(None).dt.normalize() + pd.Timedelta(days=1)
    x = bars[bars.index.weekday < 5].close.dropna().loc['2005':CUT]
    assert x.index.is_unique and x.gt(0).all()
    x = x[~x.index.strftime('%m-%d').isin(['12-25', '01-01'])]
    y = hourly(pair[3:] + '=X').loc['2026-12-02':]
    assert y.index.equals(pd.bdate_range('2026-12-02', CUT))
    gaps = ((x / y - 1) * 1e4).dropna().abs()
    assert len(gaps) >= 7 and gaps.max() < 50
    return pd.concat([x[x.index < y.index[0]], y]), gaps


def observations():
    """Validate daily-vs-hourly basis and the closest exact Canadian benchmark archive."""
    from common import price
    import t06

    fetch()
    cad = pd.read_csv(RAW / 'cad_archive.csv', comment='#', parse_dates=['date'], index_col='date').value
    assert cad.index.min() == pd.Timestamp('2001-01-02')
    assert cad.index.equals(price('CA2Y').index)
    np.testing.assert_allclose(cad, price('CA2Y'), atol=1e-10, rtol=0)
    coverage = []

    def track(name, x, gaps=None):
        data = x.rename_axis('date').rename('value').to_csv(float_format='%.12g').encode()
        row = dict(asset=name, start=x.index.min().date(), end=x.index.max().date(), n=len(x),
                   sha256=sha256(data).hexdigest())
        if gaps is not None:
            row.update(overlap_n=len(gaps), median_abs_gap_bp=gaps.median(),
                       p95_abs_gap_bp=gaps.quantile(.95), max_abs_gap_bp=gaps.max())
        coverage.append(row)

    track('Canada 2y archive', cad, (cad - price('CA2Y')).abs() * 100)
    d = price('DXY')
    _, median_gaps, _ = t06.clocks(RAW / 'DX-Y.NYB.json', d)
    assert median_gaps.idxmin() == 'NY15'
    for cut in (14, 15, 16, 17):
        dx = hourly('DX-Y.NYB', cut - 1)
        track(f'DXY NY{cut} vs daily', dx, ((dx / d - 1) * 1e4).abs().dropna())
    legs = {}
    for pair in WEIGHT:
        if pair in OANDA:
            legs[pair], gaps = foreign_leg(pair)
            track(pair, legs[pair], gaps)
        else:
            legs[pair] = price(pair).loc['2005':]
    complete = pd.DataFrame(legs).dropna()
    basket = 50.14348112 * complete.pow(pd.Series(WEIGHT)).prod(axis=1, skipna=False)
    gaps = ((basket / dx - 1) * 1e4).abs().dropna()
    assert len(gaps) > 450
    track('Basket vs DXY NY17', basket, gaps)
    table = pd.DataFrame(coverage)
    path = OUT / 'coverage.csv'
    if path.exists():
        old = pd.read_csv(path)
        assert old.asset.equals(table.asset) and old.sha256.equals(table.sha256)
    else:
        table.to_csv(path, index=False, float_format='%.9g')
    return dx, basket
