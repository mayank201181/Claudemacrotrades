"""In-memory inputs. Only the public product register and portfolio weights persist."""
import csv
import io
import json
import time
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import numpy as np
import pandas as pd
import requests

from . import diagnostics as diag

ROOT = Path(__file__).parent
AGENT = 'Macro-Desk-A68/1.0'
GMO = 'https://forex-api.coin.z.com/public/v1/klines'
NY = 'America/New_York'


def register():
    funds = list(csv.DictReader((ROOT / 'funds.csv').read_text().splitlines()))
    if len(set(r['id'] for r in funds)) != len(funds):
        raise ValueError('Duplicate class')
    return funds


@lru_cache(None)
def robots(domain):
    rule = RobotFileParser()
    r = requests.get('https://' + domain + '/robots.txt', headers={'User-Agent': AGENT},
                     timeout=25, allow_redirects=False)
    diag.record(domain, 'policy', r.status_code)
    if r.status_code in (404, 410):
        rule.parse([])
    elif r.status_code == 200 and '<html' not in r.text[:500].lower():
        rule.parse(r.text.splitlines())
    else:
        raise Refused(r.status_code)
    return rule


class Refused(PermissionError):
    def __init__(self, status):
        self.code = 'source_policy' if status == 200 else diag.safe_code(f'source_http_{status}')
        super().__init__(self.code)


class Unavailable(diag.Fault):
    """A server-side error (5xx) from an issuer, e.g. planned maintenance."""


def download(url):
    host = urlsplit(url).netloc
    rule = robots(host)
    if not url.startswith('https://') or not rule.can_fetch(AGENT, url):
        raise PermissionError('Not permitted')
    time.sleep(max(.6, rule.crawl_delay(AGENT) or 0))
    r = requests.get(url, headers={'User-Agent': AGENT}, timeout=45, allow_redirects=False)
    diag.record(host, 'files', r.status_code)
    if r.status_code in (401, 403, 429, 451):
        raise Refused(r.status_code)
    if 500 <= r.status_code < 600:
        raise Unavailable(f'source_http_{r.status_code}')
    if r.status_code != 200:
        raise diag.Fault(f'source_http_{r.status_code}')
    return r.content


def _validated(q):
    if len(q) < 2 or q.index.has_duplicates or q.index.hasnans:
        raise ValueError('Bad fund dates')
    if not np.isfinite(q).all().all() or (q < 0).any().any() or (q.nav <= 0).any():
        raise ValueError('Invalid issuer data')
    return q.sort_index()


def amone(data):
    d = pd.read_csv(io.BytesIO(data), encoding='utf-8-sig', thousands=',', dtype=str)
    if list(d) != ['基準日', '基準価額（円）', '純資産額（億円）', '分配金']:
        raise ValueError('Unexpected fund fields')
    d.columns = ['day', 'nav', 'assets', 'cash']
    d.index = pd.to_datetime(d.pop('day'), format='%Y/%m/%d')
    q = _validated(d.replace({'-':'0'}).replace(',', '', regex=True).astype(float))
    q.assets *= 100_000_000
    # A positive distribution requires a reinvested series. Do not create a payout-day flow.
    q['tr'] = q.nav if not q.cash.any() else ((q.nav + q.cash) / q.nav.shift()).fillna(1.).cumprod()
    return q


def ssga(data, fund):
    sheet = pd.read_excel(io.BytesIO(data), header=None, engine='openpyxl', sheet_name='navhist')
    if (sheet.iat[1, 1] != fund['id'] or sheet.iat[3, 1] != fund['currency'] or
            list(sheet.iloc[5, :3]) != ['Date', 'NAV', 'Shares Outstanding'] or
            sheet.iat[5, 3] not in ('Share Class Assets','Total Net Assets')):
        raise ValueError('Class, denomination or header changed')
    q = sheet.iloc[6:, :4].copy()
    q.columns = ['day', 'nav', 'shares', 'assets']
    q = q.loc[q.day.astype(str).str.match(r'^\d{1,2}-[A-Za-z]{3}-\d{4}$')]
    q.index = pd.to_datetime(q.pop('day'), format='%d-%b-%Y')
    # '-' often appears before seeding. Never infer shares from total-fund assets.
    q = _validated(q.mask(q.eq('-')).dropna().astype(float))
    q = q[q.shares > 0]
    if ((q.nav * q.shares - q.assets).abs() > np.maximum(q.assets * .002, 10)).any():
        raise ValueError('Share-class reconciliation failed')
    return q


def gmo_bar(data, interval, now):
    """Only completed 17:00 ET endpoints, never a fixed UTC boundary in winter."""
    obj = json.loads(data)
    if obj['status'] != 0:
        raise ValueError('FX source error')
    out = {}
    for row in obj['data']:
        end = pd.Timestamp(int(row['openTime']), unit='ms', tz='UTC') + pd.Timedelta(interval)
        t = end.tz_convert(NY)
        if end > now or (t.hour, t.minute, t.second) != (17, 0, 0) or t.weekday() > 4:
            continue
        rate = float(row['close'])
        if not 0 < float(row['low']) <= rate <= float(row['high']):
            raise ValueError('Bad FX close')
        out[pd.Timestamp(t.date())] = rate
    return out


def quote(pair, key):
    interval = '1day' if len(key) == 4 else '1hour'
    return f'{GMO}?symbol={pair[:3]}_{pair[3:]}&priceType=BID&interval={interval}&date={key}'


def ny_rates(pair, start, now, get=download):
    rates = {}
    for year in range(max(2023, start.year), now.year+1):
        rates.update(gmo_bar(get(quote(pair, str(year))), '24h', now))
    # Winter 16 NY equals JST 06 on the next calendar date.
    for d in pd.date_range(max(pd.Timestamp('2023-10-27'), start), now.date(), freq='B'):
        t = d.tz_localize(NY) + pd.Timedelta(hours=17)
        if t > now or d in rates or t.dst() or d.weekday() == 4:
            continue
        key = t.tz_convert('Asia/Tokyo').strftime('%Y%m%d')
        rates.update(gmo_bar(get(quote(pair, key)), '1h', now))
    return pd.Series(rates, dtype=float).sort_index()


def amova(data):
    raw = pd.read_csv(io.BytesIO(data), encoding='cp932', skiprows=[1], usecols=[0,1,9,10,11])
    if (raw.columns[0] != 'Date' or raw.columns[2] != 'Shares Outstanding'
            or raw.columns[3] != 'ETF Net Asset (Total)'):
        raise ValueError('Amova header')
    raw.columns = ['day','nav','shares','assets','order']
    raw.index = pd.to_datetime(raw.pop('day'), format='%Y-%m-%d')
    orders = raw.pop('order')
    q = _validated(raw.astype(float))
    if ((q.shares*q.nav - q.assets).abs() > q.assets * .001).any():
        raise ValueError('Amova class check')
    q['order'] = orders
    return q


def parse(raw, fund):
    if fund['issuer'] == 'ssga':
        return ssga(raw, fund)
    if fund['issuer'] in ('amova','amone'):
        return {'amova': amova, 'amone': amone}[fund['issuer']](raw)
    from . import trusts
    return trusts.parse(raw,fund)
