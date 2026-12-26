"""Offline checks for C29 official flows. No raw market series or network needed."""
import csv
from collections import Counter
from datetime import date
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
import re
from urllib.parse import urlsplit

from research.c29.sources import official as flow

HERE = Path(__file__).resolve().parent
ISSUERS = {
    'api.github.com', 'raw.githubusercontent.com', 'home.treasury.gov',
    'www.mof.go.jp', 'www.bis.org', 'www.bankofengland.co.uk',
    'www.rba.gov.au', 'www.federalreserve.gov', 'data-api.ecb.europa.eu',
}
CPI = 'https://fred.stlouisfed.org/data/cpiaucns'


@lru_cache(maxsize=None)
def rows(stem):
    with (HERE / (stem + '.csv')).open(encoding='utf-8') as f:
        return list(csv.DictReader(f))


def forward(data):
    return [r for r in data if '2026-12-28' <= r['date'] <= '2027-02-27']


def check_ledger(stem, source_stem):
    manifest = rows(source_stem + '_sources')
    assert len({s['key'] for s in manifest}) == len(manifest)
    for s in manifest:
        u = urlsplit(s['url'])
        assert u.scheme == 'https' and u.netloc in ISSUERS
        if u.netloc == 'raw.githubusercontent.com':
            assert re.fullmatch('[a-f0-9]{40}', u.path.split('/')[3])
        assert re.fullmatch('[a-f0-9]{64}', s['sha256'])
        assert Path(s['key']).name == s['key']
    allowed = {s['url'] for s in manifest}
    if source_stem == 'official':
        allowed.add(CPI)
    data = rows(stem)
    assert len(data) == len({r['event_id'] for r in data})
    assert all(r['source'] for r in data)
    assert all(r['foreign_share'] == '' for r in data)
    for r in data:
        key = r['event_id']
        assert '2000-01-01' <= r['date'] <= '2027-02-27', key
        assert date.fromisoformat(r['date']).isoformat() == r['date']
        for field in ('source', 'known_source'):
            if r[field]:
                assert set(r[field].split('|')) <= allowed, key
        for field in ('known_date', 'amount_known', 'proxy_known'):
            if r[field]:
                assert date.fromisoformat(r[field]) <= date(2026, 12, 26), key
        if r['knowledge'] in ('exact', 'by'):
            assert r['known_date'] and r['known_date'] <= r['date'], key
        elif r['knowledge'] == 'post':
            assert not r['known_date'] or r['known_date'] > r['date'], key
        else:
            assert r['knowledge'] == 'unknown' and not r['known_date'], key
        if r['amount_known']:
            assert r['amount'] and r['amount_known'] <= r['date'], key
        if r['proxy_known']:
            assert r['proxy_share'], key
        if r['proxy_share']:
            assert 0 <= Decimal(r['proxy_share']) <= 1
        if r['amount']:
            amount = Decimal(r['amount'])
            assert amount >= 0 and (amount or r['sign'] == '0'), key
            if r['unit'] == 'USD':
                assert abs(Decimal(r['usd_m']) - amount / 1_000_000) <= Decimal('0.005'), key
        if r['date'] >= '2026-12-28':
            assert r['known_date'] and r['knowledge'] in ('by', 'exact'), key
            assert not r['amount'] or r['amount_known'], key
            assert not r['proxy_share'] or r['proxy_known'], key


def test_official_register():
    for stem in ('official', 'official_schedule', 'official_empty_tenders'):
        check_ledger(stem, 'official')
    future = forward(rows('official'))
    assert len(future) == 159 and sum(bool(r['amount']) for r in future) == 102
    assert all(r['sign'] == '0' for r in future if r['kind'] == 'official_coupon_anniversary')


def test_calendar_conventions():
    d = date.fromisoformat
    term = flow.Issue('key', 'id', d('2025-02-28'), d('2027-02-28'), Decimal('100'),
                      Decimal('4'), 'fixed', d('2025-02-28'))
    assert list(flow.contractual_dates(term, 'USD')) == [
        d('2026-08-31'), d('2026-02-28'), d('2025-08-31')]
    assert flow.following(d('2027-02-15'), 'USD') == d('2027-02-16')
    assert flow.following(d('2027-01-01'), 'JPY') == d('2027-01-04')
    assert flow.following(d('2027-01-31'), 'GBP') == d('2027-02-01')
    assert flow.gilt_rate('4 7/8% Treasury Gilt 2036') == flow.gilt_rate('4⅞% Treasury Gilt 2036')


def test_contract_terms_and_no_double_count():
    events = {r['event_id']: r for r in forward(rows('official'))}
    assert events['gov_USD_bill_2027-01-26']['amount'] == '282543078200'
    assert events['gov_USD_linked_redemption_2027-01-15']['amount'] == '80095448624.61'
    jan = events['gov_USD_variable_coupon_2027-01-15']
    assert jan['amount'] == '6289096499.63' and jan['amount_known'] == '2026-12-14'
    assert CPI in jan['source']
    assert events['gov_USD_variable_coupon_2027-02-16']['amount'] == ''
    assert events['gov_UK_redemption_2027-01-29']['amount'] == '32407950000'
    assert events['gov_JPY_redemption_2027-01-04']['amount'] == '2604300000000'
    assert events['gov_JPY_coupon_2027-02-01']['amount'] == '63151465000'
    assert events['gov_CH_CHF_coupon_2027-01-06']['amount'] == '107111600'
    assert events['gov_CA_CAD_initial_coupon_2027-02-01']['amount'] == ''
    german = [r for r in events.values() if r['label'].startswith('Germany bill')]
    assert sorted(r['amount'] for r in german) == ['16500000000', '17000000000']
    for d in ('2027-01-06', '2027-01-27'):
        assert not events['gov_FR_EUR_bill_' + d]['amount']


def test_nonresident_proxies():
    data = forward(rows('official'))
    assert Counter(r['ccy'] for r in data if r['proxy_share']) == {'CAD': 5, 'NZD': 2, 'USD': 11}
    for r in data:
        if r['ccy'] == 'NZD':
            assert r['proxy_share'] == f'{1027 / 4719:.9f}' and r['proxy_known'] == '2026-12-16'
        if r['ccy'] == 'CAD' and r['proxy_share']:
            assert r['proxy_known'] == '2026-12-22'
    # A 2005 bill shared this ISIN. Only the three tranches maturing in 2026 belong.
    ca = next(r for r in data if r['event_id'] == 'gov_CA_CAD_bill_2026-12-30')
    assert ca['proxy_share'] == f'{(3600*.1353 + 4000*.2612 + 14600*.0209) / 22200:.9f}'


def test_programme_caps_and_phase_openers():
    schedule = rows('official_schedule')
    active = {r['event_id'] for r in rows('official')}
    assert len(schedule) == 886
    assert sum(r['event_id'] in active for r in schedule) == 8
    assert all(r['known_date'] < r['date'] for r in schedule)
    for ccy, year, n, usd_m in (('CLP', '2008', 115, 5750), ('CLP', '2011', 240, 12000),
                                ('MXN', '2009', 143, 10250)):
        phase = [r for r in schedule if r['ccy'] == ccy and r['date'].startswith(year)]
        assert len(phase) == n and sum(int(r['usd_m']) for r in phase) == usd_m
    assert all(date.fromisoformat(r['date']).weekday() < 4
               for r in schedule if r['ccy'] == 'BRL' and r['date'][:4] == '2013')


def test_retroactive_disclosures_and_zero_allotments():
    data = rows('official')
    assert all(r['knowledge'] == 'post' for r in data
               if r['kind'] in ('official_spot', 'official_swap', 'official_imf'))
    assert sum(r['kind'] == 'official_swap' for r in data) == 436
    for n in ('2', '3'):
        bok = [r for r in data if r['event_id'].startswith('bok_' + n + '_')]
        assert sum(int(r['sign']) * int(r['amount']) for r in bok) == 0
    zero = rows('official_empty_tenders')
    assert len(zero) == 1016 and all(r['amount'] == '0' and r['sign'] == '0' for r in zero)
    assert sum('conflicts with' in r['note'] for r in zero) == 12
    assert forward(zero)[0]['event_id'] == 'empty_usd_GBP_2026-12-16_2027-01-07'
    assert sum(r['kind'] == 'official_repo_scheduled' for r in forward(data)) == 23
    actual = [r for r in forward(data) if r['kind'] == 'official_repo']
    assert [(r['date'], r['amount']) for r in actual] == [('2027-01-07', '347000000')]


def test_jgb_turnover_units():
    values = rows('official_jgb_turnover')
    assert [int(r['fiscal_year']) for r in values] == list(range(2020, 2026))
    for r in values:
        assert r['known_date'] > f"{int(r['fiscal_year']) + 1}-03-31"
        expected = Decimal(r['total_jpy_tn']) * 10**12 / int(r['sessions'])
        assert abs(Decimal(r['total_daily_jpy']) - expected) < Decimal('0.01')


def test_early_boe_calendars_do_not_backdate_allocations():
    data = rows('official')
    prior = [r for r in data if r['event_id'].startswith('boe_usd_') and
             r['date'] < '2014-01-01' and r['known_date']]
    assert len(prior) == 52
    assert all(not r['amount_known'] and r['scale_basis'] == 'none' for r in prior)
    first = next(r for r in prior if r['date'] == '2008-09-19')
    assert first['known_date'] == '2008-09-18' and first['amount'] == '14050000000'
    term = next(r for r in prior if r['date'] == '2009-02-13')
    assert term['known_date'] == '2008-12-19' and '1 of 2 legs' in term['note']
    changed = [r for r in data if r['kind'] == 'official_repo_plan_change']
    assert len(changed) == 14
    assert all(r['sign'] == '0' and not r['amount'] for r in changed)
