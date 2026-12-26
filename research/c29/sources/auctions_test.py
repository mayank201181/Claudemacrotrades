"""Offline checks for C29 government sales, settlements and corrections."""
from collections import Counter
from datetime import date

from research.c29.sources import auctions, auctions_loans, official_sov
from research.c29.sources.official_test import check_ledger, forward, rows


def test_launch_dates_and_currency_units():
    sets = []
    for k in ('auctions', 'auctions_revisions', 'auctions_loans'):
        check_ledger(k, 'auctions')
        data = rows(k)
        sets.extend(r['event_id'] for r in data)
        assert all(r['family'] == 'bonds' and r['market'] and r['unit'] == r['ccy'] for r in data)
    assert len(sets) == len(set(sets))
    data = rows('auctions')
    assert len(data) == 81081
    assert all(date.fromisoformat(r['date']).weekday() < 5 for r in data
               if r['kind'] in ('bond_auction', 'bond_settlement', 'bond_buyback_settlement'))
    future = forward(data)
    assert len(future) == 292 and sum(bool(r['amount']) for r in future) == 100
    assert Counter(r['kind'] for r in future) == {
        'bond_auction': 143, 'bond_settlement': 130, 'bond_buyback': 9,
        'bond_buyback_settlement': 9, 'bond_nonmarket_redemption': 1}


def test_sale_and_value_day_are_distinct():
    data = rows('auctions')
    awards = {r['event_id']: r for r in data if r['event_id'].startswith('sale_')}
    for key, r in awards.items():
        if not key.endswith('_value'):
            continue
        sale = awards.get(key[:-6])
        if not sale:
            assert r['date'].startswith('2000-01')
            continue
        assert sale['date'] <= r['date'] and sale['label'] == r['label']
        assert sale['market'] == r['market'] and sale['amount'] == r['amount']
        assert sale['sign'] == r['sign']
        assert r['known_date'] <= sale['date']
    assert sum(r['kind'] == 'bond_settlement' and k.startswith('sale_DE_')
               for k, r in awards.items()) == 121
    assert sum(r['kind'] == 'bond_settlement' and k.startswith('sale_UK_')
               for k, r in awards.items()) == 3789
    assert sum(r['event_id'].startswith('uk_issue_') and bool(r['known_date']) for r in data) == 1252


def test_us_quarterly_calendar_and_zero_buyback():
    data = {r['event_id']: r for r in rows('auctions')}
    jan = data['us_auction_US10Y_2036-11-15_2027-01-12']
    assert jan['amount'] == '39000000000' and jan['scale_basis'] == 'estimate'
    assert jan['known_date'] == '2026-08-05' and jan['amount_known'] == '2026-11-04'
    feb = data['us_auction_US10Y_2037-02-15_2027-02-10']
    assert feb['known_date'] == '2026-11-04' and not feb['amount']
    zero = data['us_buyback_settlement_2024-07-25_2024-07-24']
    assert zero['amount'] == '0' and zero['sign'] == '0' and zero['scale_basis'] == 'none'
    offers = [r for r in forward(data.values()) if r['kind'] == 'bond_buyback']
    assert len(offers) == 9 and all('maximum' in r['note'] and r['sign'] == '1' for r in offers)


def test_japanese_announcements_and_units():
    assert auctions.jp_market('Treasury Discount Bill (3-month)') == 'JPTB3M'
    assert auctions.upper_date('December  24, 2026') == date(2026, 12, 24)
    assert auctions_loans.yen('1兆2,345億6,789万円') == 1_234_567_890_000
    upcoming = {r['event_id']: r for r in forward(rows('auctions')) if r['ccy'] == 'JPY'}
    assert len(upcoming) == 47
    new = upcoming['jp_auction_JP10Y_2027-01-05']
    assert (new['known_date'], new['amount_known']) == ('2026-10-07', '2026-12-25')
    assert new['amount'] == '2600000000000'
    offer = upcoming['jp_auction_JP2Y_2027-01-28']
    settle = upcoming['jp_settlement_JP2Y_2027-01-28']
    assert offer['amount'] == settle['amount'] == '2600000000000'
    assert settle['date'] == '2027-02-01'
    loans = forward(rows('auctions_loans'))
    assert Counter(r['kind'] for r in loans) == {'loan_auction': 11, 'loan_settlement': 10,
                                                'loan_redemption': 9}
    assert all(r['sign'] == '0' and r['asset_class'] == 'government_loans' for r in loans)
    assert all(bool(r['amount']) == (r['kind'] == 'loan_redemption') for r in loans)


def test_early_archives_and_original_allotments():
    data = rows('auctions')
    future = forward(data)
    ca = [r for r in future if r['ccy'] == 'CAD' and r['kind'] == 'bond_auction']
    assert {r['market'] for r in ca} == {'CA13W', 'CA26W', 'CA52W'}
    assert sum(int(r['amount']) for r in ca) == 23_000_000_000
    assert all(r['known_date'] == '2026-12-15' and r['amount_known'] == '2026-12-22' for r in ca)
    assert all('revised' in r['note'] for r in ca)
    ch = [r for r in future if r['ccy'] == 'CHF']
    assert sum(r['market'].startswith('SNB') for r in ch) == 36
    assert all(r['known_date'] == '2026-12-07' and not r['amount'] for r in ch)
    assert sum(r['ccy'] == 'AUD' and r['kind'] == 'bond_syndication' and bool(r['proxy_share'])
               for r in data) == 44
    # Foreign take-up in a BoC award is retrospective at its auction.
    lagged = [r for r in data if r['proxy_known'] > r['date']]
    assert len(lagged) == 251
    assert all(r['ccy'] == 'CAD' and r['kind'] == 'bond_auction'
               and r['scale_basis'] == 'none' for r in lagged)


def test_duplicate_vintages_and_internal_placements():
    data = rows('auctions')
    sample = [r for r in data if 'EU000A3K4DW8' in r['label'] and r['date'].startswith('2025-10')]
    assert [(r['date'], r['amount']) for r in sample if r['kind'] == 'bond_settlement'] == [
        ('2025-10-22', '1798000000'), ('2025-10-23', '300000000')]
    assert not any(r['amount'] == '2098000000' for r in sample)
    assert all(not r['amount'] for r in data if 'Conflicting reported sizes' in r['note'])
    assert all(r['sign'] == '0' for r in data if r['kind'].startswith('bond_nonmarket')
               or r['kind'] == 'bond_retention' or r['ccy'] == 'AUD' and 'RBA' in r['label'])
    internal = [r for r in forward(data) if r['kind'] == 'bond_nonmarket_redemption']
    assert [(r['date'], r['amount']) for r in internal] == [('2027-02-10', '144000000')]
    revised = rows('auctions_revisions')
    assert Counter(r['ccy'] for r in revised) == {'AUD': 249, 'USD': 19, 'JPY': 1, 'KRW': 1}
    assert all(r['sign'] == '0' and r['kind'] == 'bond_schedule_revision' for r in revised)


def test_tenors():
    assert official_sov.term(91, days=True) == '13W'
    assert official_sov.term(350, days=True) == '52W'
    assert official_sov.term(7, days=True) == '7D'
    assert official_sov.term(9.75) == '10Y'
    assert official_sov.term(.25) == '3M'
