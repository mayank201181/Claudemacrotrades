"""Public inputs for the EM spot diagnostic. The strict rule has zero complete forward fills."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import urlparse

import holidays
import numpy as np
import pandas as pd
import QuantLib as ql
import requests

from weights import elapsed, weights

HERE = Path(__file__).resolve().parent
ASOF = pd.Timestamp('2026-12-21')
CORE = ['BR', 'MX', 'ZA', 'IN', 'ID']
EXTRA = ['KR', 'PL', 'HU', 'CZ']
CCY = dict(zip(CORE + EXTRA, 'BRL MXN ZAR INR IDR KRW PLN HUF CZK'.split()))
HOSTS = {'stats.bis.org', 'raw.githubusercontent.com', 'data-api.ecb.europa.eu',
         'query1.finance.yahoo.com', 'www.cftc.gov', 'pypi.org'}


def save(frame, name):
    frame.to_csv(HERE / (name + '.csv'), index=False, date_format='%Y-%m-%d',
                 float_format='%.12g', lineterminator='\n')


def download(cache, live=False):
    """Inputs as recorded, fail closed after a denial or vintage mismatch."""
    if cache.is_relative_to(HERE.parents[3]):
        raise ValueError('Use a cache outside the checkout.')
    cache.mkdir(parents=True, exist_ok=True)
    with (HERE / 'sources.csv').open() as f:
        for source in csv.DictReader(f):
            name, url = source['name'], source['url']
            if not live and name not in ('prices.csv', 'policy.csv'):
                continue
            assert name == Path(name).name
            assert urlparse(url).hostname in HOSTS and urlparse(url).scheme == 'https'
            path = cache / name
            if not path.exists():
                r = requests.get(url, timeout=180, allow_redirects=False,
                                 headers={'User-Agent': 'D08b-public-research/1.0'})
                if r.status_code != 200:
                    raise RuntimeError(f'{name} returned {r.status_code}')
                path.write_bytes(r.content)
            # Yahoo's metadata changes even when minute bars are identical.
            if urlparse(url).hostname != 'query1.finance.yahoo.com':
                if sha256(path.read_bytes()).hexdigest() != source['sha256']:
                    raise RuntimeError(f'{name} vintage changed, use the 22 December 2026 capture')


def panels(cache):
    coverage = []
    def panel(file):
        z = pd.read_csv(cache/file, parse_dates=['TIME_PERIOD'])
        assert z.FREQ.eq('D').all() and z.TIME_PERIOD.max() <= ASOF
        if file == 'prices.csv':
            assert (z.REF_AREA.map(CCY) == z.CURRENCY).all() and z.COLLECTION.eq('A').all()
            assert z.OBS_VALUE.dropna().gt(0).all()
        x = z.pivot(index='TIME_PERIOD', columns='REF_AREA', values='OBS_VALUE').sort_index()
        for c in x:
            series = x[c].dropna()
            coverage.append(dict(file=file, area=c, first=series.index[0], last=series.index[-1],
                                 observations=len(series), age_days=(ASOF-series.index[-1]).days))
        return x
    p, r = panel('prices.csv'), panel('policy.csv')
    assert sorted(p) == sorted(CCY) and sorted(r) == sorted([*CCY, 'US'])
    assert r.ID.first_valid_index() == pd.Timestamp('2005-07-05')
    save(pd.DataFrame(coverage), 'coverage')
    return p, r


def calendars():
    """Exchange proxies where settlement calendars are unavailable. No observed-price rollbacks."""
    assert ql.__version__ == '1.44' and holidays.__version__ == '0.110'
    venues = dict(BR=ql.Brazil(ql.Brazil.Settlement), MX=ql.Mexico(), ZA=ql.SouthAfrica(),
                  IN=ql.India(), ID=ql.Indonesia(), PL=ql.Poland(), CZ=ql.CzechRepublic(),
                  HU=ql.Hungary(), KR=ql.SouthKorea(ql.SouthKorea.Settlement),
                  GB=ql.UnitedKingdom(ql.UnitedKingdom.Settlement),
                  US=ql.UnitedStates(ql.UnitedStates.FederalReserve))
    dates = pd.bdate_range('1997-01-01', '2027-01-31')
    ix = [ql.Date(d.day, d.month, d.year) for d in dates]
    flags = pd.DataFrame(index=dates)
    for c, venue in venues.items():
        if c in ('US', 'GB'):
            off = set()
        else:
            cat = ('public', 'government') if c == 'ID' else ('public',)
            off = set(holidays.country_holidays(c, years=range(2001 if c == 'IN' else 1997, 2028), categories=cat))
        flags[c] = [venue.isBusinessDay(q) and d.date() not in off for d,q in zip(dates, ix)]
    # Independent checks on the current holidays. Neither source proves FX trading hours.
    assert not venues['ID'].isBusinessDay(ql.Date(24, 12, 2026))
    assert 'Christmas Joint Holiday' in holidays.country_holidays(
        'ID', categories=('government', 'public'), years=2026, language='en_US')['2026-12-24']
    assert '2027-01-15' not in holidays.country_holidays('IN', subdiv='MH', years=2027)
    assert 'Pongal' in holidays.country_holidays('IN', subdiv='TN', years=2027,
                                                language='en_US')['2027-01-15']
    assert 'Makar Sankranti' in holidays.country_holidays(
        'IN', categories='optional', years=2027, language='en_US')['2027-01-15']
    assert flags.loc['2026-12-24', CORE + ['US','GB']].eq(False).sum() == 1
    local = flags.loc['2026-12-21':'2027-01-15', CORE + ['GB', 'US']].astype(int)
    save(local.assign(joint=local.min(axis=1)).rename_axis('weekday').reset_index(), 'clock')
    return flags


def decision_marks(cache, policy):
    """D08 t18.py decision overlays, checked against each dated bulletin."""
    r = policy.ffill().iloc[-1][CORE + ['US']].copy()
    dates = {k: policy[k].last_valid_index() for k in r.index}
    def item(file, identifier):
        doc = json.loads((cache / file).read_text())
        hit, = [x for x in doc['items'] if x['id'] == 'jin10:' + identifier]
        assert pd.Timestamp(hit['published_at']) <= pd.Timestamp(doc['generated_at']) <= (
            ASOF.tz_localize('America/New_York') + pd.Timedelta(hours=17))
        return hit['title']
    assert 'holds benchmark rate at 6.25%' in item('mx.json', '20261218030848490800')
    assert 'Selic利率 13.75%' in item('br.json', '20261210055327261800')
    assert 'by 25 bps to 6.25%' in item('bi.json', '20261216152022331800')
    rbi = (cache / 'rbi64116.md').read_text()
    assert 'Press-Releases_2026_64116' in rbi and 'by 50 bps to 6.00 per cent' in rbi
    assert r.BR == 13.75 and r.MX == 6.25 and r.ID == 6.0 and r.IN == 5.5
    dates.update(IN=pd.Timestamp('2026-12-04'), ID=pd.Timestamp('2026-12-16'),
                 MX=pd.Timestamp('2026-12-17'))
    r.update(pd.Series(dict(IN=6., ID=6.25)))
    return r, dates


def spot(cache, c):
    """D08 markets.final_minute and markets.idr. No rolling regularMarketPrice."""
    if c == 'ID':
        def euro(file, currency):
            raw = pd.read_csv(cache / file, parse_dates=['TIME_PERIOD'])
            assert raw.CURRENCY.eq(currency).all() and raw.CURRENCY_DENOM.eq('EUR').all()
            assert raw.TIME_PERIOD.iloc[-1] == ASOF
            return raw.OBS_VALUE.iloc[-1]
        return euro('USDIDR', 'IDR') / euro('ECB_USD.csv', 'USD'), '14:15 CET ECB'
    name = 'USD' + CCY[c] + ('_early.json' if c == 'IN' else '_last.json')
    j, = json.loads((cache / name).read_text())['chart']['result']
    assert j['meta']['symbol'] == CCY[c] + '=X'
    t = pd.to_datetime(j['timestamp'], unit='s', utc=True).tz_convert('America/New_York').tz_localize(None)
    x = pd.Series(j['indicators']['quote'][0]['close'], index=t).dropna()
    x = x[(x.index.normalize() == ASOF) & (x.index.hour < 17)]
    assert x.index[-1].hour >= (14 if c == 'IN' else 16)
    return x.iloc[-1], x.index[-1].strftime('%H:%M NY')


def live_snapshot(cache, rates, days):
    r, dates = decision_marks(cache, rates)
    w = weights(r[CORE] - r.US)
    tape = (cache / 'financial_lf121626.htm').read_text(encoding='latin-1')
    assert 'Futures Only Positions as of December 16, 2026' in tape and 'Updated December 18, 2026' in tape
    codes = {'BR': '102741', 'MX': '095741', 'ZA': '122741'}
    rows = []
    for c in CORE:
        px, cut = spot(cache, c)
        row = dict(ccy=CCY[c], area=c, spot_date=ASOF, spot=px, cut=cut, policy=r[c],
                   policy_date=dates[c], age_days=(ASOF-dates[c]).days, usd=r.US, usd_date=dates['US'],
                   gap=r[c]-r.US, weight=w[c], static_carry=elapsed(r[c],r.US,days))
        if c in codes:
            part = tape.split('CFTC Code #' + codes[c])[1].split('Changes from:')[0].replace(',', '')
            oi = int(re.search(r'Open Interest is\s+(\d+)',part)[1])
            legs = list(map(int, part.split('Positions')[1].split()))
            assert len(legs) == 14 and max(legs) <= oi
            row.update(tff_code=codes[c], lf_net=legs[6]-legs[7], oi=oi,
                       lf_net_pct_oi=100*(legs[6]-legs[7])/oi)
        rows.append(row)
    return pd.DataFrame(rows)
