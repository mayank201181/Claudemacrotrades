"""Additional issuer supply ledgers, with the economic day distinct from the release."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import timedelta
from decimal import Decimal
import re
import xml.etree.ElementTree as ET

if __package__:
    from . import official as of, official_sov as sov
else:
    import official as of
    import official_sov as sov

DAY, START, ASOF, END, M = of.DAY, of.START, of.ASOF, of.END, of.M
num = of.number


def make(key, stage, ccy, symbol, label, d, public, value, date_amount, source, note,
         sign=-1, proof='', proxy=None, proxy_when=None, scheduled=False):
    if value is None:
        date_amount = None
    if not value and value is not None:
        sign = 0
    scale = ('estimate' if scheduled else 'gross') if date_amount and value and sign else 'none'
    r = of.event(key, stage, ccy, sign, d, public, 'by' if public else 'unknown',
                 label, source, note, value or None, ccy, scale, proof)
    r.update(family='bonds', kind='bond_' + stage, asset_class='government_bonds', market=symbol,
             amount_known=str(date_amount) if date_amount else '',
             proxy_share=format(proxy, 'f') if proxy is not None else '',
             proxy_known=str(proxy_when) if proxy is not None and proxy_when else '')
    if value == 0:
        r['amount'] = '0'
    assert not date_amount or date_amount <= min(d, ASOF)
    return r


def sale_rows(src, sales):
    counts = Counter()
    for r in sales:
        d, i, m = r.day, r.issued, r.mat
        if d > END:
            continue
        base = f'sale_{r.country}_{d}_{m or r.market}'
        counts[base] += 1
        if counts[base] > 1:
            base += f'_{counts[base]}'
        note = {
            'AU': 'AOFM actual principal. Tender or syndication date.',
            'CA': 'BoC issue amount. Any foreign percentage is at allocation.',
            'CH': 'Federal Finance Administration issue volume.',
            'SNB': 'SNB own bill. Separate from Confederation debt.',
            'UK': 'DMO D22D. Tender size in GBP millions.',
            'NZ': 'NZDM volume accepted.',
            'DE': 'Finanzagentur market allotment excludes issuer retention.',
        }.get(r.country, 'Issuer results in public archive. Nominal issued, including partial taps.')
        if r.stage == 'retention':
            note = 'Finanzagentur own holding. Excluded from market supply.'
        if r.stage == 'buyback':
            note = ('Buyback result. Principal repurchased.' if r.amount else
                    'Security listed by issuer. No positive repurchase confirmed.')
        if r.country == 'CH' and not m and not r.scheduled:
            note += ' Conflicting tenor or maturity omitted.'
        if r.scheduled:
            note = 'Schedule in dated public archive. ' + ('Size pending.' if not r.amount else
                                                             'Announced principal.')
        if r.country in ('CA', 'CH', 'NZ', 'AU') and r.amount == 0:
            note += ' Zero allocation.'
        if r.detail:
            note += ' ' + r.detail.strip()
        sources = of.links(src, (r.key, r.notice))
        proof = of.links(src, r.evidence) if r.evidence else src.url(r.key)
        announced = r.amount_date or r.scheduled
        sign = 0 if r.neutral else 1 if r.stage == 'buyback' else -1
        name = r.name + (f' due {m}' if m else '')
        if d >= START:
            yield make(base, r.stage, r.ccy, r.market, name, d, r.scheduled, r.amount,
                       announced, sources, note, sign=sign,
                       proof=proof if r.scheduled else '', proxy=r.proxy,
                       proxy_when=i if r.country == 'CA' else None, scheduled=bool(r.scheduled))
        if r.disputed_settlement and START <= r.disputed_settlement <= END:
            yield make(base + '_conflict', 'schedule_revision', r.ccy, r.market,
                       'Disputed settlement ' + name, r.disputed_settlement, None,
                       None, None, sources, note, sign=0)
        if not i or not START <= i <= END:
            continue
        stage = 'buyback_settlement' if r.stage == 'buyback' else 'settlement'
        public = r.scheduled or d
        if not r.scheduled:
            note += ' Settlement in issue record. Auction day as latest calendar bound.'
        # Allotment, where evidenced, is known no later than settlement.
        # Avoid any use of the eventual acceptance amount to select an earlier date.
        bound = (announced or min(i, ASOF)) if r.amount is not None else None
        yield make(base + '_value', stage, r.ccy, r.market, name, i, public, r.amount, bound,
                   sources, note, sign=sign, proof=proof,
                   proxy=r.proxy, proxy_when=i if i <= ASOF and r.country == 'CA' else None,
                   scheduled=bool(r.scheduled))


def uk_gilts(src, supplemental):
    """D21A tenders, D21E issuance and DMO quarterlies. No T+1 assumption."""
    rows = [r for r in supplemental if not r['label'].startswith('UK bill')]
    candidates = {r['date']: r for r in rows if r['kind'] == 'bond_auction'}
    actual = defaultdict(list)
    for x in sov.table(src, 'nx_19'):
        d = DAY(x['date'])
        if d < START:
            continue
        value = num(x['nominal_total_m']) * M
        title = x['gilt']
        candidate = candidates.get(x['date'])
        if candidate:
            if candidate['amount']:
                assert abs(num(candidate['amount']) - value) <= 110_000
            data = dict(candidate)
            data.update(label=title, amount=of.printed(value),
                        source=candidate['source'] + '|' + src.url('nx_19'),
                        note='D21A outright auction including PAOF. ' + (
                            'DMO additional-details date is a public upper bound.'
                            if candidate['known_date'] else 'Release date unverified.'))
            if not data['market'].endswith('Y'):
                data['market'] = gilt_symbol(title, d)
        else:
            data = make(f'uk_outright_{d}_{len(actual[d])}', 'auction', 'GBP', gilt_symbol(title, d), title, d,
                        None, value, None, src.url('nx_19'),
                        'DMO D21A including PAOF. Earlier release not verified.')
        actual[d].append(data)
        yield data
    for r in rows:
        d = DAY(r['date'])
        if r['kind'] == 'bond_settlement' or r['kind'] == 'bond_auction' and d in actual:
            continue
        yield r
    dated_ops = [r for r in rows if r['kind'] in ('bond_tender', 'bond_syndication')]
    grouped = defaultdict(list)
    for node in ET.fromstring(src.read('nx_17')):
        i, title = sov.dated(node.get('ACTUAL_DATE')), node.get('INSTRUMENT_NAME')
        if START <= i <= END:
            grouped[i, title, node.get('ISSUANCE_TYPE')].append(node)
    for n, ((i, title, form), nodes) in enumerate(sorted(grouped.items())):
        amount = sum(num(node.get('NOMINAL_ISSUED')) * M for node in nodes)
        sign = -1 if amount > 0 else 1
        public, source, proof = None, src.url('nx_17'), ''
        name = title
        symbol = gilt_symbol(title, i)
        if form == 'Outright':
            matches = [(d, r) for j in range(1, 8) for d in [i - timedelta(days=j)]
                       for r in actual.get(d, []) if equivalent(r, title, amount)]
            if len(matches) == 1:
                public, auction = matches[0]
                symbol, proof = auction['market'], src.url('nx_19')
        if form in ('Outright', 'Syndication') and not public:
            match = [r for r in dated_ops if 0 < (i - DAY(r['date'])).days <= 14 and
                     equivalent(r, title, amount)]
            if len(match) == 1:
                public, proof = DAY(match[0]['date']), match[0]['source']
        stage = 'settlement' if sign < 0 else 'buyback_settlement'
        if form not in ('Outright', 'Syndication', 'Reverse Auction'):
            sign, stage = 0, 'debt_adjustment'
        note = 'DMO D21E ' + form + '. Actual issue day.'
        if not public:
            note += ' No independently matched offer day.'
        yield make(f'uk_issue_{i}_{n}', stage, 'GBP', symbol, name, i, public,
                   abs(amount), i, source, note, sign=sign, proof=proof)


def equivalent(row, name, value):
    def normalized(x):
        x = x.replace(' ', '').lower()
        for a, b in zip('⅛¼⅜½⅝¾⅞', ('1/8', '1/4', '3/8', '1/2', '5/8', '3/4', '7/8')):
            x = x.replace(a, b)
        return x
    return (row['amount'] and abs(num(row['amount']) - value) <= 110_000
            and normalized(row['label']) == normalized(name))


def gilt_symbol(title, d):
    m = re.search(r'(20\d\d|19\d\d)\b', title)
    term = str(int(m[1]) - d.year) + 'Y' if m and int(m[1]) > d.year else ''
    return 'UK' + term + ('_IL' if 'index-linked' in title.lower() else '')


def canada_stock_dates(src, terms):
    """Additional first issues from the dated GoC register, kept as context."""
    covered = {(r.code, r.issued, r.mat) for r in terms if r.country == 'CA' and r.issued}
    for row in sov.table(src, 'nx_57'):
        code = row['isin']
        d, m = DAY(row['issue_date']), DAY(row['maturity'])
        if d < START or (code, d, m) in covered:
            continue
        covered.add((code, d, m))
        days = (m - d).days
        bill = row['instrument_type'] == 'MM-TBILL'
        tenor = f'{days}D' if bill else sov.term(days / 365.25)
        suffix = '_IL' if row['instrument_type'] == 'BD-REAL' else ''
        yield make(f'ca_first_{code}_{d}', 'settlement', 'CAD', 'CA' + tenor + suffix,
                   f'Canada {code} due {m}', d, None, None, None, src.url('nx_57'),
                   'GoC stock register. First issuance only. Sale, initial amount and release unverified.',
                   sign=0)


def french_placements(src):
    """AFT gives the settlement day for these syndications and exchanges."""
    data = sov.pd.read_excel(src.path('nx_24'), header=None)
    assert 'settlement date' in data.iloc[0, 2]
    assert 'amount issued' in data.iloc[0, 11]
    grouped = defaultdict(int)
    for r in data.iloc[1:].itertuples(index=False, name=None):
        day, amount = sov.dated(r[2]), num(r[11]) * M
        if START <= day <= END:
            grouped[day, r[5], r[6], r[0], amount > 0] += amount
    for (d, code, title, form, issue), amt in grouped.items():
        tenor = int(title.strip()[-4:]) - d.year
        market = 'FR' + str(tenor) + 'Y' + ('_IL' if form == 'synd_I' else '')
        stage = 'settlement' if issue else 'buyback_settlement'
        yield make(f'aft_synd_{d}_{code}_{stage}', stage, 'EUR', market,
                   title + ' ' + code, d, None, abs(amt), None, src.url('nx_24'),
                   'AFT syndication. Settlement only. No advance publication day verified.',
                   sign=-1 if issue else 1)


def nz_nonmarket(src):
    """NZDM intra-government transfers have no assumed private market effect."""
    key = 'nx_62'
    tab = sov.pd.read_excel(src.path(key), header=None)
    assert tab.iloc[2, 0] == 'Published: 24 November 2026'
    assert tab.iloc[7, 4] == '(Millions)'
    balances = defaultdict(int)
    for n, (d, m, form, party, amt) in enumerate(tab.iloc[9:].itertuples(index=False, name=None)):
        d, m = sov.dated(d), sov.dated(m)
        amt = num(amt) * M
        if m > d:
            balances[m, form, party] += amt
        if d < START:
            continue
        name = f'NZDM {party} {form}'
        if m > d:
            name += ' due ' + str(m)
        note = 'Nonmarket transfer. No private supply inferred. Signed file amount ' + of.printed(amt) + '.'
        if m <= d:
            note += ' Reported maturity predates settlement. Maturity excluded.'
        yield make(f'nzdm_nonmarket_{n}', 'nonmarket_settlement', 'NZD', 'NZ', name,
                   d, None, abs(amt), None, src.url(key), note, sign=0)
    for n, ((d, form, party), amount) in enumerate(sorted(balances.items())):
        if not START <= d <= END:
            continue
        public = DAY('2026-11-24') if d > ASOF else None
        yield make(f'nzdm_nonmarket_mat_{n}', 'nonmarket_redemption', 'NZD', 'NZ',
                   f'NZDM {party} {form}', d, public, abs(amount), public, src.url(key),
                   'Nonmarket maturity. Absolute net signed issuance, separate from market tenders.',
                   sign=0, proof=src.url(key) if public else '')


def assemble(src, old_uk, other):
    terms = list(sov.all_terms(src))
    rows = list(sale_rows(src, terms))
    rows += list(uk_gilts(src, old_uk))
    rows += list(french_placements(src))
    rows += list(canada_stock_dates(src, terms))
    rows += list(nz_nonmarket(src))
    # Retain additional markets and any issuer-mirror records missing from the
    # broader snapshots. Materially different maturities on one day are distinct.
    coverage = {(r.country, str(r.day), str(r.mat)) for r in terms}
    for r in other:
        if r['event_id'].startswith('de_issue_'):
            continue  # all uniquely identified first issues are in the direct workbook
        _, country, day, mat = r['event_id'].split('_')
        if (country, day, mat) not in coverage:
            rows.append(r)
    return rows
