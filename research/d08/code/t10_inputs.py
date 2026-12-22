"""Input checks for D08 section 10. All history is external to the checkout."""
from hashlib import sha256
import json
from pathlib import Path
import re
import tarfile
from urllib.parse import urlsplit
from zipfile import ZipFile

from bs4 import BeautifulSoup
import numpy as np
import pandas as pd
import requests

from common import price
from markets import early_fx, ohlc
from sources import CACHE, CODE, END, NY, PINS, WORK, read_git, verify

ROOT = WORK / 't10'
H10 = {'USD': 'JA', 'EUR': 'EU', 'GBP': 'UK', 'AUD': 'AL',
       'NZD': 'NZ', 'CAD': 'CA', 'CHF': 'SZ', 'MXN': 'MX'}
BASE_FIRST = {'EUR', 'GBP', 'AUD', 'NZD'}
RBA = 'https://www.rba.gov.au/publications/smp/2019/feb/box-b-the-recent-japanese-yen-flash-event.html'


def acquire():
    verify()
    ROOT.mkdir(exist_ok=True, parents=True)
    files = pd.read_csv(CODE / 't10_sources.csv')
    for r in files.itertuples():
        u = urlsplit(r.url)
        assert u.scheme == 'https' and u.hostname in {
            'raw.githubusercontent.com', 'codeload.github.com', 'stats.bis.org', 'www.rba.gov.au'}
        assert Path(r.file).name == r.file
        target = ROOT / r.file
        if r.file == 'c12.csv':
            assert u.path.endswith('/' + PINS['c12'] + '/research/c12/events.csv')
            target.write_bytes(read_git(PINS['c12'], 'research/c12/events.csv'))
        if not target.exists():
            # Prefer already verified D08 copies of common public releases.
            for folder in (WORK / 't08', CACHE, WORK / 't14', WORK / 't18'):
                src = folder / r.file
                if src.is_file() and sha256(src.read_bytes()).hexdigest() == r.sha256:
                    target.write_bytes(src.read_bytes())
                    break
            else:
                res = requests.get(r.url, allow_redirects=False, timeout=120,
                                   headers={'User-Agent': 'D08-public-research/1.0'})
                assert res.status_code == 200 and sha256(res.content).hexdigest() == r.sha256
                target.write_bytes(res.content)
        assert sha256(target.read_bytes()).hexdigest() == r.sha256
    assert files.loc[files.file.eq('rba_201902.html'), 'url'].iat[0] == RBA
    source = BeautifulSoup((ROOT / 'rba_201902.html').read_text(), 'lxml')
    body = ' '.join(source.get_text(' ', strip=True).split())
    assert all(k in body for k in ('carry trade', 'stop loss', 'liquidity was seasonably low', '9:36 am AEDT'))


def policy():
    """Use Tokyo announcements for event alignment. BIS implementation dates can be later."""
    c = pd.read_csv(ROOT / 'c12.csv', low_memory=False)
    c = c[c.kind.eq('decision') & c.bank.eq('BoJ')].copy()
    c['release'] = pd.to_datetime(c.release_utc, utc=True).dt.tz_convert('Asia/Tokyo')
    assert c.date.eq(c.release.dt.strftime('%Y-%m-%d')).all()
    assert c.action.eq('hike').equals(c.delivered_bp.gt(0))
    dec = c[c.release.dt.month == 12]
    assert dec.loc[dec.delivered_bp.gt(0), 'date'].tolist() == ['2025-12-19']
    j = pd.read_csv(ROOT / 'boj.csv', index_col='TIME_PERIOD', parse_dates=['TIME_PERIOD']).OBS_VALUE
    assert j.index.min().year <= 1999 and j.index.max() == pd.Timestamp('2026-12-15')
    assert j[(j.diff() > 0) & (j.index.month == 12)].index.tolist() == [pd.Timestamp('2025-12-22')]
    steps = c.loc[c.delivered_bp.gt(0) & (c.date >= '2006-01-01'), 'date']
    assert (j[j.diff() > 0].index - pd.DatetimeIndex(steps)).days.isin(range(7)).all()
    assert j.iloc[-1] == 1.25
    tv = json.loads((ROOT / 'global.json').read_text())
    assert pd.Timestamp(tv['fetched'], unit='s', tz='UTC') <= END.tz_localize(NY) + pd.Timedelta(hours=17)
    q, = [e for e in tv['events'] if e['id'] == '1001645337901']
    assert q['referenceDate'].startswith('2026-12-18') and q['indicator'].startswith('JP BOJ')
    assert q['actual'] == q['forecast'] == 1.50 and q['previous'] == 1.25
    with tarfile.open(ROOT / 'tape.tar.gz') as z:
        for day in ['10', '18']:
            member, = [m for m in z.getmembers()
                       if m.name.endswith(f'/data/archive/2026/12/2026-12-{day}.json')]
            rows = {r['guid']: r for r in json.load(z.extractfile(member))}
            if day == '10':
                assert '4.00-4.25% range' in rows['9887244']['headline']
            else:
                for k in ['9900011', '9900024']:
                    assert pd.Timestamp(rows[k]['published_at']) == pd.Timestamp('2026-12-18T02:53:06Z')
                assert '1.50% from 1.25%' in rows['9900011']['headline']
                assert '1.5% (Forecast 1.5%' in rows['9900024']['headline']
    us = pd.read_csv(ROOT / 'emcarry_bis.csv').query("REF_AREA == 'US'").iloc[-1]
    assert us.TIME_PERIOD == '2026-12-15' and us.OBS_VALUE == (4 + 4.25) / 2
    # No December hike before 2000 in the BIS coverage. C12 starts in 2000.
    dates = set(pd.to_datetime(dec.loc[dec.delivered_bp.gt(0), 'date']))
    dates.add(pd.Timestamp('2026-12-18'))
    return dates, us.OBS_VALUE, q['actual']


def leg(a):
    return 'USDJPY' if a == 'USD' else a + 'USD' if a in BASE_FIRST else 'USD' + a


def pairs(noon=False):
    """Form cross rates only on matching dates. Never fill a missing leg."""
    if noon:
        with ZipFile(CACHE / 'h10.zip') as z:
            xml = z.read('H10_data.xml').decode()
    out = {}
    for a, cc in H10.items():
        if noon:
            tag = ('RXI$US_N.B.' if a in BASE_FIRST else 'RXI_N.B.') + cc
            segment = xml.split(f'SERIES_NAME="{tag}"', 1)[1].split('</kf:Series>', 1)[0]
            raw = re.findall(r'OBS_VALUE="([0-9.]+)" TIME_PERIOD="([0-9-]+)"', segment)
            x = pd.Series({pd.Timestamp(t): float(v) for v, t in raw}).sort_index().loc['1998':END]
            assert x.index[-1] == pd.Timestamp('2026-12-18')
        else:
            x = price(leg(a))
            assert x.index[-1] == END
        if a == 'USD':
            p = x
        else:
            p = (out['USDJPY'] * x if a in BASE_FIRST else out['USDJPY'] / x).dropna()
        assert p.index.is_unique and p.gt(0).all()
        out[a + 'JPY'] = p
    return out


def early_lags():
    """C12 end lag in minutes for USDJPY, for both RV and January endpoints."""
    early_fx.TEST_YEARS = (2003, 2004)
    m = early_fx.minute_prices('BoJ', True)
    m = m[m.index.hour == 16]
    last = m.groupby(m.index.normalize()).tail(1)
    age = pd.Series(59 - last.index.minute, index=last.index.normalize())
    last.index = last.index.normalize()
    px = price('USDJPY').loc[:'2004']
    np.testing.assert_allclose(last.loc[px.index], px, rtol=0, atol=1e-8)
    return age.loc[px.index]


def intraday():
    """USDJPY indicative highs and lows between NY closes, used only for excursion checks."""
    years = []
    for y in range(1999, 2005):
        z = pd.read_csv(CACHE / f'USDJPY_PS_M1_{y}.csv.gz',
                        usecols=['ts', 'high', 'low', 'tick_volume'])
        # Same seven-hour MT5 correction and period convention as pinned C12.
        z.index = pd.to_datetime(z.ts, unit='s') - pd.Timedelta(hours=7)
        years.append(z[z.index.month.isin([1, 12])])
    m = pd.concat(years)
    assert m.tick_volume.gt(0).all() and m.index.is_unique
    session = (m.index + pd.Timedelta(hours=7)).normalize()
    early = m.groupby(session).agg(low=('low', 'min'), high=('high', 'max')).loc[:'2004']
    later = ohlc('USDJPY').loc['2005':, ['low', 'high']]
    assert later.high.gt(later.low).all()
    full = pd.concat([early, later])
    full = full[(full.index.weekday < 5) & full.index.month.isin([1, 12])]
    # Include thin holiday ranges in extrema if a quote appears. Never count them as closes.
    p = price('USDJPY')
    overlap = full.join(p).dropna()
    assert overlap.USDJPY.between(overlap.low, overlap.high).all()
    q = pd.read_parquet(ROOT / '2019-01.parquet')
    q.index = pd.to_datetime(q.time, unit='s', utc=True).dt.tz_convert(NY)
    f = q.loc['2019-01-02 17:00':'2019-01-03 16:59']
    assert f.low.idxmin() == pd.Timestamp('2019-01-03 09:36', tz='Australia/Sydney')
    assert f.low.min() == full.at[pd.Timestamp('2019-01-03'), 'low'] == 104.819
    assert f.close.iloc[-1] == p.loc['2019-01-03']
    return full
