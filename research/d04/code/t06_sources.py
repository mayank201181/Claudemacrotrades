"""D04 Korea. Verify the public mirrors, preserve FX clocks and isolate the sell runs."""
from __future__ import annotations

import csv
from datetime import UTC, datetime
from hashlib import sha256
from io import TextIOWrapper
import json
import re
from zipfile import ZipFile

import numpy as np
import pandas as pd
import requests

from common import state
from public_us import CUT, WORK, fetch

DIR = WORK / 't06'
CACHE = DIR / 'cache'
FED_END = pd.Timestamp('2026-12-11')  # Last H.10 date published by the study cut
GH = 'https://raw.githubusercontent.com/'
OLD = 'tohichoi/kospi-investor-flow/446ff7c392f6d96111b159e48f1a97da6f24d26e'
NEW = 'Jaey27/kr-flow-dashboard/e1b540545947df54353d7235f5948fd75da1e29a'
RATES = 'dlrjsdndlsepdy/rate-dashboard/5c175fe5749847114c42d5140522ace07748ea85'
URL = {
    'panel.xls': GH + OLD + '/data/시간별 일별동향_20251030_000958.xls',
    'flows.json': GH + NEW + '/data/ledger/daum_investor_kospi.json',
    'index.json': GH + NEW + '/data/ledger/daum_index.json',
    'rates.csv': GH + RATES + '/data/rates.csv',
    'fx.json': ('https://query1.finance.yahoo.com/v8/finance/chart/USDKRW%3DX'
                '?period1=1735084800&period2=1797552000&interval=1h'),
    'h10.html': 'https://www.federalreserve.gov/releases/h10/hist/dat00_ko.htm',
    **{f'{c}.csv': f'https://data-api.ecb.europa.eu/service/data/EXR/D.{c}.EUR.SP00.A?format=csvdata'
       for c in ('USD', 'KRW')},
}
PIN = {
    'panel.xls': '279e9cf6b0aeab6f286072c0716699845e0003cce1e88755190b42ab25c730ab',
    'flows.json': '07f5a72c78dc2b246c213fcc4d5d82bc514180b97091ee1030d2364635a57def',
    'index.json': '9835f4ddfd8974ebc9fb875e898a45b278800270ca94498eabc43e40cc720d98',
    'rates.csv': '1455c4ec71e25f01c61ad6a59f1f30ad01f5b7082346120221289e343175048e',
}
FX_PIN = {
    '17h': '545016cd3b72278110f40d8f9425b250d97baf79bee1974f5d3f5fb0e21874b7',
    '12h': 'bd97a6d75d6b05d5fdcb7ed02cf6ac839b56ff40b6def34fc6f127d87bdbaf5b',
    'H10': '7b10d222e73c478bc08f9cff6fb2c7a4caa8c29470a8a2cce0d7758d1a6a93c0',
}


def source(name):
    CACHE.mkdir(parents=True, exist_ok=True)
    path, meta = CACHE / name, CACHE / (name + '.meta')
    if not path.exists():
        r = requests.get(URL[name], timeout=60, allow_redirects=False,
                         headers={'User-Agent': 'D04-FX-markets-research/1.0'})
        if r.status_code != 200:
            raise RuntimeError(f'{name} HTTP {r.status_code}. For the dated replay omit --fetch.')
        stamp = datetime.now(UTC).isoformat(timespec='seconds')
        meta.write_text(json.dumps(dict(input=name, url=URL[name], fetched_utc=stamp,
                                        sha256=sha256(r.content).hexdigest())))
        path.write_bytes(r.content)
    record = json.loads(meta.read_bytes())
    digest = sha256(path.read_bytes()).hexdigest()
    assert record['url'] == URL[name] and record['sha256'] == digest
    if name in PIN and digest != PIN[name]:
        raise ValueError(f'Source changed: {name}')
    return path


def _daum(name):
    doc = json.loads(source(name).read_bytes())
    assert not doc['prov']
    d = pd.DataFrame.from_dict(doc['rows'], orient='index')
    d.index = pd.to_datetime(d.index)
    return d.sort_index().loc[:CUT]


def korea():
    # Drop the leading all-zero investor rows. Require the two mirrors to
    # agree on every overlapping value before appending any new dates.
    old = pd.read_excel(source('panel.xls'), usecols=['날짜', '지수', '외국인', '개인', '기관종합'])
    old.index = pd.to_datetime(old.pop('날짜'), format='%Y/%m/%d')
    old = old.sort_index()
    active = old[['외국인', '개인', '기관종합']].ne(0).any(axis=1)
    assert active.idxmax() == pd.Timestamp('2000-05-04') and active.loc[active.idxmax():].all()
    old_flow = old.loc[active, '외국인'] / 100  # KRW millions to 100 millions
    new, ix = _daum('flows.json'), _daum('index.json').kospi
    both = old.index.intersection(new.index)
    assert len(both) == 260 and ix.index.equals(new.index)
    assert np.array_equal(old_flow.loc[both], new.foreign.loc[both])
    assert np.array_equal(old.loc[both, '지수'], ix.loc[both])
    extra = ix.index > old.index[-1]
    flow = pd.concat([old_flow, new.foreign.loc[extra]])
    kospi = pd.concat([old['지수'], ix.loc[extra]])
    ktb = pd.read_csv(source('rates.csv'), parse_dates=['date'], index_col='date').ktb2.dropna()
    assert ktb.index[0] == pd.Timestamp('2021-03-10')
    assert flow.index.equals(kospi.loc[flow.index[0]:].index) and len(flow) == 6563
    for x in (flow, kospi, ktb):
        assert x.index.is_monotonic_increasing and x.index.is_unique and x.index[-1] == CUT
        assert (x.index.weekday < 5).all() and np.isfinite(x).all()
    return flow, kospi, ktb


def _hourly(obj, hour):
    t = pd.to_datetime(obj['timestamp'], unit='s', utc=True).tz_convert('America/New_York')
    mask = (t.hour == hour - 1) & (t.minute == 0) & (t.second == 0) & (t.weekday < 5)
    q = pd.DataFrame(obj['indicators']['quote'][0], index=t).loc[mask].dropna(subset=['close'])
    q.index = q.index.tz_localize(None).normalize()
    q = q.loc[:CUT]
    assert q.close.between(q.low, q.high).all()
    return q.close


def currency():
    obj, = json.loads(source('fx.json').read_bytes())['chart']['result']
    # Yahoo returns either alias for this chart. Both normalised time series are pinned below.
    meta = obj['meta']
    assert meta['symbol'] in {'USDKRW=X', 'KRW=X'} and meta['dataGranularity'] == '1h'
    assert meta['currency'] == 'KRW' and meta['exchangeName'] == 'CCY'
    prices = {'17h': _hourly(obj, 17), '12h': _hourly(obj, 12)}
    html = source('h10.html').read_text()
    assert 'South Korean won per U.S. dollar' in html
    pairs = re.findall(r'<th [^>]*>\s*(\d+-[A-Z]+-\d{2})\s*</th>\s*<td [^>]*>\s*([0-9.]+)', html)
    d, p = zip(*pairs)
    h10 = pd.Series(np.asarray(p, float), index=pd.to_datetime(d, format='%d-%b-%y'))
    prices['H10'] = h10.sort_index().loc['2000-01-01':FED_END]
    for label, x in prices.items():
        assert x.index.is_monotonic_increasing and x.index.is_unique and x.gt(0).all()
        encoded = x.to_csv(header=False, date_format='%Y-%m-%d', float_format='%.10g',
                           lineterminator='\n').encode()
        if sha256(encoded).hexdigest() != FX_PIN[label]:
            raise ValueError(f'{label} dated prices changed. For the dated replay omit --fetch.')
    # The current noon reference is only for measuring proximity to past noon states.
    # A matched clock still need not produce the same fix as the Fed.
    gap = (prices['12h'] / prices['H10'] - 1).abs().dropna() * 1e4
    assert len(gap) == 485 and round(gap.median(), 2) == .81
    return prices


def control_checks():
    """Check an anomalous fixing and absence of a contract-specific TFF series."""
    def euro(ccy):
        return pd.read_csv(source(ccy + '.csv'), parse_dates=['TIME_PERIOD'],
                           index_col='TIME_PERIOD').OBS_VALUE
    check = (euro('KRW') / euro('USD')).loc['2015-12-22':'2015-12-23']
    assert len(check) == 2 and round((check.iloc[0] / check.iloc[1] - 1) * 100, 2) == -.22
    names = set()
    for key in ['back.zip', *[f'tff{year}.zip' for year in range(2010, 2027)]]:
        with ZipFile(fetch(key)) as z:
            with TextIOWrapper(z.open(z.namelist()[0]), encoding='latin-1') as stream:
                for row in csv.DictReader(stream):
                    if row['As_of_Date_In_Form_YYMMDD'].strip() <= '261214':
                        names.add(row['Market_and_Exchange_Names'].strip().upper())
    assert any(name.startswith('JAPANESE YEN') for name in names)
    assert not any(re.search(r'KOREA|KRW|\bWON\b|KOSPI|KRX', market) for market in names)


def episodes(flow):
    """Known on day 0: current run, first qualifying day. Ex post: last sell."""
    assert flow.notna().all()
    selling = flow.lt(0)
    groups = (~selling).cumsum()
    streak = selling.astype(int).groupby(groups).cumsum()
    dates = flow.index.to_series()
    first = dates.where(streak.eq(1)).ffill().where(selling)
    next_session = dates.shift(-1)
    status = pd.Series('continued', index=flow.index)
    status.loc[flow.shift(-1).ge(0)] = 'ended'
    status.loc[next_session.isna()] = 'unconfirmed'
    return pd.DataFrame(dict(streak=streak, start=first, next_krx=next_session, status=status))


# Features needed by common.appendix, plus the start dates for the displayed returns.
FEATURES = ['pre_date', 'fx_5d_start', 'fx_21d_start', 'fx_5d_pct', 'fx_21d_pct', 'fx_63d_pct',
            'z_5d', 'z_21d', 'z_63d', 'above_50', 'above_200', 'mom_20_sign',
            'from_high_pct', 'from_low_pct', 'rv_ratio', 'y2_date', 'y2_5_bp', 'y2_21_bp']


def feature(asset, column):
    return asset + '_' + column.removeprefix('fx_')


def derive():
    control_checks()
    flow, kospi, ktb = korea()
    runs = episodes(flow)
    history = runs.loc[runs.streak.ge(8)]
    assert len(history) == 391 and history.status.eq('ended').sum() == 82
    assert history.at[CUT, 'streak'] == 10 and round(flow.tail(10).sum() / 1e4, 2) == -11.87
    panels = []
    for clock, px in currency().items():
        # The FX hurdle is measured in USD per won. Pre-state and outcomes
        # are in USDKRW quote direction as requested.
        daily = (px.shift(1) / px - 1) * 100
        candidate = history.loc[history.index.isin(daily.dropna().index)].copy()
        if clock == '12h':
            candidate = candidate.loc[[CUT]]
        else:
            observed = (len(candidate), int(candidate.status.eq('ended').sum()))
            assert observed == {'17h': (39, 7), 'H10': (377, 78)}[clock]
        rising = daily.reindex(candidate.index).ge(1)
        if clock == 'H10':
            # Descriptive comparison only. These days never enter an event
            # statistic, a split or a neighbour calculation.
            other = candidate.index[candidate.status.eq('ended') & ~rising]
            assert len(other) == 72
            for horizon, count, median in [(5, 46, -.28), (20, 44, -.36)]:
                ret = ((px.shift(-horizon) / px - 1) * 100).loc[other]
                assert ret.notna().all() and ret.lt(0).sum() == count
                assert round(ret.median(), 2) == median
            assert round(daily.loc['2025-04-09'], 2) == .35
            assert round(daily.loc['2015-12-23'], 2) == 2.51
        hits = candidate.loc[rising].copy()
        hits['clock'] = clock
        hits['krw_pct'] = daily
        hits['kospi_pct'] = (kospi / kospi.shift() - 1) * 100
        for a, prices in (('fx', px), ('ko', kospi)):
            pre = state(prices, y2=ktb)[FEATURES].reindex(hits.index)
            assert pre.pre_date.lt(hits.index).all()
            hits = hits.join(pre.rename(columns=lambda col: feature(a, col)))
            for h in (1, 5, 20):
                hits[f'{a}{h}_date'] = prices.index.to_series().shift(-h)
                hits[f'{a}{h}'] = 100 * (prices.shift(-h) / prices - 1)
            for h in (5, 20):
                hits[f'{a}1to{h}'] = 100 * (prices.shift(-h) / prices.shift(-1) - 1)
        panels.append(hits.rename_axis('date').reset_index())
    return pd.concat(panels, ignore_index=True)
