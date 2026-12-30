"""Additional issuer payment calendars. Also expose issue terms for auctions_extra."""
from __future__ import annotations

import csv
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
import io
import json
import re
import xml.etree.ElementTree as ET

import pandas as pd
import QuantLib as ql

if __package__:
    from . import official as of
else:
    import official as of

DAY, NEXT, END, ASOF, START, M = of.DAY, of.NEXT, of.END, of.ASOF, of.START, of.M
num = of.number
archive_stamp = of.archive_stamp
CAL = {'CAD': ql.Canada(ql.Canada.Settlement), 'CHF': ql.Switzerland(),
       'NZD': ql.NewZealand(), **of.CALS}


def pay(d, ccy):
    return CAL[ccy].adjust(ql.Date.from_date(d), ql.Following).to_date()


def dated(v):
    return v.date() if isinstance(v, datetime) else DAY(str(v)[:10])


def quantitative(x, scale=1):
    if isinstance(x, str) and x.strip().endswith('%'):
        return num(x.strip()[:-1]) * scale / 100
    return num(x) * scale if pd.notna(x) and x not in ('', '-', '–', 'n/a') else None


def table(src, key):
    return list(csv.DictReader(io.StringIO(src.read(key).decode('utf-8-sig'))))


def term(years, days=False):
    """Report residual tenor rounded to a year or the nearest regular bill tenor."""
    if days:
        weeks = min((4, 13, 26, 52), key=lambda w: abs(7 * w - years))
        if abs(weeks * 7 - years) <= 14:
            return f'{weeks}W'
        return f'{years}D'
    return f'{int(years + 0.5)}Y' if years >= .5 else f'{round(years * 12)}M'


@dataclass
class Sale:
    country: str
    ccy: str
    key: str
    name: str
    market: str
    day: date
    issued: date | None
    mat: date | None
    amount: Decimal | None
    form: str                      # bill, fixed, linked
    coupon: Decimal | None = None  # annual rate as a fraction
    stage: str = 'auction'
    code: str = ''
    proxy: Decimal | None = None   # foreign share at allocation
    scheduled: date | None = None
    notice: str = ''
    stock: Decimal | None = None
    neutral: bool = False
    evidence: tuple[str, ...] = ()
    amount_date: date | None = None
    detail: str = ''
    disputed_settlement: date | None = None


def canada(src):
    """BoC auction results, excluding blank group-level header records."""
    original, proof = archive_stamp(src, 'v_nx_14_1')
    last, proof_last = archive_stamp(src, 'v_nx_14_0')
    assert src.read('v_nx_14_0') == src.read('nx_14') and last > original
    provisional = {x['AUC_TBILL_ISIN']: x for x in table(src, 'v_nx_14_1')
                   if x['AUC_TBILL_AUCTION_DATE'] > str(ASOF) and x['AUC_TBILL_ISIN']}
    for key, pre in [('nx_12', 'AUC_BOND_'), ('nx_14', 'AUC_TBILL_'),
                     ('nx_13', 'AUC_BOND_S_')]:
        for row in table(src, key):
            x = {k.removeprefix(pre): v for k, v in row.items()}
            if not x['ISIN']:
                continue
            d, mat = DAY(x['AUCTION_DATE']), DAY(x['MATURITY_DATE'])
            buy = key == 'nx_13'
            settle = x['SETTLEMENT_DATE'] if buy else x['ISSUE_DATE']
            value = DAY(settle) if settle else None
            bill = key == 'nx_14'
            coupon = None if bill else num(x['COUPON_RATE']) / 100
            v = quantitative(x['AMOUNT_REPURCHASED'] if buy else x['AMOUNT'], M)
            proxy = quantitative(x.get('PERCENT_ALLOTTED_TO_FOREIGN'), Decimal('.01'))
            if proxy is not None:
                assert abs(proxy + num(x['PERCENT_ALLOTTED_TO_CANADIAN']) / 100 - 1) < Decimal('.001')
            if buy:
                symbol = 'BB' + term((mat - d).days / 365.25)
            elif bill:
                symbol = term(int(x['TERM_DAYS']), days=True)
            else:
                symbol = x['TERM_YEARS'] + 'Y'
            assert d < mat and (not value or d <= value < mat)
            sale = Sale('CA', 'CAD', key, 'Canada ' + x['ISIN'], 'CA' + symbol, d, value, mat, v,
                        'bill' if bill else 'fixed', coupon, 'buyback' if buy else 'auction',
                        x['ISIN'], proxy, stock=quantitative(x.get('OUTSTANDING_AFTER'), M),
                        neutral=buy and not v)
            if d > ASOF:
                assert bill
                earlier = provisional[x['ISIN']]
                for col in ('AUCTION_DATE', 'ISSUE_DATE', 'MATURITY_DATE'):
                    assert x[col] == earlier[pre + col]
                sale.scheduled, sale.amount_date = original, last
                sale.evidence = proof + proof_last
                prior = of.printed(num(earlier[pre + 'AMOUNT']))
                sale.detail = f'{original} offering CAD {prior}m revised by {last}.'
            yield sale


def aus_syndications(src):
    """AOFM syndication-specific sheets report settlement and offshore allocations."""
    out = {}
    for key, form in (('nx_04', 'fixed'), ('nx_05', 'linked')):
        book = pd.ExcelFile(src.path(key))
        for sheet in (1, 2):
            data = book.parse(sheet, header=None)
            assert data.iloc[1, 0].strip() == 'Pricing Date'
            assert data.iloc[2, 0].strip() == 'Settlement Date'
            assert data.iloc[13, 0].strip() == 'Offshore'
            for j in range(1, len(data.columns)):
                name, day, issue, size = data.iloc[:4, j]
                dom, offshore = map(num, data.iloc[12:14, j])
                assert abs(dom + offshore - 100) <= Decimal('0.1')
                assert (form, dated(day)) not in out
                out[form, dated(day)] = (key, name, dated(issue), num(size) * M, offshore / 100)
    return out


def australia(src):
    """AOFM supply and repurchase records with explicit date conflict checks."""
    syndications = aus_syndications(src)
    for key, form, buyback in (('nx_32', 'fixed', False), ('nx_33', 'linked', False),
                               ('nx_34', 'bill', False), ('nx_10', 'fixed', True),
                               ('nx_11', 'linked', True)):
        book = pd.read_excel(src.path(key), header=None)
        assert book.iloc[1, -1] == 'Date Settled'
        col = 5 if buyback or form == 'bill' else 6
        assert book.iloc[1, col] == ('Amount Repurchased' if buyback else 'Amount Allotted')
        assert book.iloc[2, col] == '$'
        for r in book.itertuples(index=False, name=None):
            if not isinstance(r[0], datetime):
                continue
            d, mat = r[0].date(), r[2].date()
            if mat < START:
                continue
            value = r[-1].date() if pd.notna(r[-1]) else None
            v = quantitative(r[col])
            c = num(r[3]) / 100 if form != 'bill' else None
            isin = r[3 if form == 'bill' else 4]
            name = 'Australia ' + str(r[1]).strip()
            if pd.notna(isin):
                name += ' ' + isin.strip()
            stage = ('buyback' if buyback else 'syndication' if 'SYN' in str(r[1]) else
                     'conversion' if 'CON' in str(r[1]) else 'auction')
            tenor = term((mat - d).days, True) if form == 'bill' else term((mat - d).days / 365.25)
            market = 'AU' + tenor + ('_IL' if form == 'linked' else '')
            assert d < mat and (not value or d <= value <= mat)
            sale = Sale('AU', 'AUD', key, name, market, d, value, mat, v, form, c, stage,
                        str(isin).strip(), neutral=not v or stage == 'conversion')
            if stage == 'syndication' and (form, d) in syndications:
                proof, title, issue, amount, offshore = syndications.pop((form, d))
                assert str(mat.year) in title and pay(issue, 'AUD') == issue
                sale.notice = proof
                if issue != value:
                    sale.detail = 'Settlement from dedicated syndication sheet.'
                    sale.disputed_settlement = value
                    sale.issued = issue
                if v == amount:
                    sale.proxy = offshore
                    sale.detail += ' Offshore share at pricing. Release time unverified.'
                else:
                    assert d == DAY('2012-02-21')
                    sale.detail += ' Allotted AUD 910m. Syndication sheet says 900m. Proxy omitted.'
            if buyback and str(r[1]).strip() == 'RBA':
                sale.neutral = True
                sale.detail = 'RBA counterparty. Retained without a market supply sign.'
            if value and d >= START and not sale.disputed_settlement and pay(value, 'AUD') != value:
                sale.disputed_settlement = value
                sale.issued = None
                sale.detail += ' Non-business settlement date in AOFM history. No assumed replacement.'
            yield sale
    assert not syndications


def switzerland(src):
    """EFV auction results and separate forward calendars in the dated SNB mirror."""
    for key in ('nx_38', 'nx_39', 'nx_54'):
        assert src.read(key) == src.read('v_' + key + '_0')
    cal_2026 = json.loads(src.read('v_nx_54_0'))
    for key, bill in (('nx_27', False), ('nx_36', True)):
        sheets = pd.read_excel(src.path(key), sheet_name=None, header=None)
        seen = {}
        for sheet in sheets.values():
            header = list(map(str, sheet.iloc[10]))
            vcol = next(j for j, value in enumerate(header) if value.startswith('Amount of issue'))
            codecol = header.index('ISIN' if bill else 'prov. ISIN')
            for r in sheet.itertuples(index=False, name=None):
                if not isinstance(r[0], datetime):
                    continue
                d, i, m = (v.date() if isinstance(v, datetime) else
                           datetime.strptime(v, '%d.%m.%Y').date() for v in r[:3])
                assert d <= i
                if bill and int(r[3]) != (m - i).days:
                    # Keep auction and settlement. Never fabricate a contradictory maturity.
                    m = None
                v = quantitative(r[vcol], M)
                code = str(r[codecol]).strip()
                if (d, code) in seen:
                    assert seen[d, code] == (i, m, v)
                    continue
                seen[d, code] = (i, m, v)
                market = 'CH' + (term(int(r[3]), True) if bill else term((m - i).days / 365.25))
                sale = Sale('CH', 'CHF', key, 'Swiss Confederation ' + code, market,
                            d, i, m, v, 'bill' if bill else 'fixed',
                            None if bill else num(r[6]), code=code, neutral=not v and d <= ASOF)
                if d > ASOF:
                    assert bill and any(x['isin'] == code and x['_date'] == str(d)
                                        and x['settlement_date'] == str(i)
                                        and x['maturity_date'] == str(m) for x in cal_2026)
                    sale.scheduled, sale.evidence = archive_stamp(src, 'v_nx_54_0')
                yield sale
    release, evidence = archive_stamp(src, 'v_nx_38_0')
    for r in json.loads(src.read('nx_38')):
        d = DAY(r['_date'])
        if d <= END:
            assert not r.get('optional')
            yield Sale('CH', 'CHF', 'nx_38', 'Swiss Confederation bond', 'CH', d, None, None,
                       None, 'fixed', scheduled=release, evidence=evidence)
    release, evidence = archive_stamp(src, 'v_nx_39_0')
    for r in json.loads(src.read('nx_39')):
        d = DAY(r['_date'])
        if d <= END:
            m, i = DAY(r['maturity_date']), DAY(r['settlement_date'])
            assert (m - i).days == r['term_days']
            yield Sale('CH', 'CHF', 'nx_39', 'Swiss Confederation ' + r['isin'],
                       'CH' + term(r['term_days'], True), d, i, m, None, 'bill',
                       code=r['isin'], scheduled=release, evidence=evidence)


def snb(src):
    """SNB own bills outstanding or planned. Separate from Confederation paper."""
    assert src.read('v_nx_44_0') == src.read('nx_44')
    release, evidence = archive_stamp(src, 'v_nx_44_0')
    scheduled = {(x['isin'], x['date'], x['settlement_date'], x['maturity_date'])
                 for x in json.loads(src.read('v_nx_44_0'))}
    seen = set()
    for key in ('nx_45', 'nx_44'):
        for row in json.loads(src.read(key)):
            code = row['isin']
            if code in seen:
                continue
            seen.add(code)
            d, i, m = map(DAY, (row['date'], row['settlement_date'], row['maturity_date']))
            if d > END:
                continue
            assert d <= i < m
            planned = (code, str(d), str(i), str(m)) in scheduled and d > release
            if d > ASOF:
                assert planned
            yield Sale('SNB', 'CHF', key, 'SNB bill ' + code, 'SNB' + term((m - i).days, True),
                       d, i, m, None, 'bill', code=code, scheduled=release if planned else None,
                       evidence=evidence if planned else ())



def new_zealand(src):
    def short(x):
        return datetime.strptime(x, '%d %b %Y').date()

    for key, listing, bill in (('nx_41', 'nx_42', False), ('nx_49', 'nx_51', True)):
        page = of.txt(src.read(listing))
        stamp = re.search(r'Last updated \w+, (\d+ \w+ 2026)', page)[1]
        asof = datetime.strptime(stamp, '%d %B %Y').date()
        matches = re.findall(r'(\d+) (\d+ \w+ \d{4}) (\d+ \w+ \d{4}) View details', page)
        settled = {(n, short(d)): short(i) for n, d, i in matches}
        assert len(settled) == 15
        item = r'(\d+) (\d+) (\d+ \w+ 2027) (\d+ \w+ 2027) (\d+ \w+ 2027)'
        records = re.findall(item, page)
        assert len(records) == 2
        for n, size, announcement, d, i in records:
            assert asof < short(announcement) <= short(d) < short(i)
            yield Sale('NZ', 'NZD', listing,
                       ('NZ T-bill' if bill else 'NZGB') + f' #{n} all lines, details {announcement}',
                       'NZTB' if bill else 'NZGB', short(d), short(i), None, num(size) * M,
                       'bill' if bill else 'fixed', scheduled=asof)
        for sheet in pd.read_excel(src.path(key), header=None, sheet_name=None).values():
            cols = [' '.join(str(x).split()) for x in sheet.iloc[4]]
            mat = cols.index('Maturity Date')
            accepted = next(j for j, name in enumerate(cols) if name.startswith('Volume Accepted'))
            tender = cols.index('Tender No')
            for r in sheet.iloc[5:].itertuples(index=False, name=None):
                if not isinstance(r[0], datetime) or not isinstance(r[mat], datetime):
                    continue
                d, m = r[0].date(), r[mat].date()
                if m < START:
                    continue
                n = str(int(r[tender]))
                linked = mat == 2
                c = quantitative(r[mat + 1]) if not bill else None
                v = quantitative(r[accepted], M)
                i = settled.get((n, d))
                tenor = term((m - d).days, True) if bill else term((m - d).days / 365.25)
                symbol = 'NZ' + tenor + ('_IL' if linked else '')
                form = 'bill' if bill else 'linked' if linked else 'fixed'
                yield Sale('NZ', 'NZD', key, ('NZ T-bill ' if bill else 'NZGB ') + '#' + n,
                           symbol, d, i, m, v, form, c, notice=listing if i else '', neutral=not v)
    syn = pd.read_excel(src.path('nx_50'), header=None)
    assert 'Settlement' in syn.iloc[5, 1] and 'NZ$m' in syn.iloc[5, 5]
    for r in syn.iloc[5:].itertuples(index=False, name=None):
        if not isinstance(r[0], datetime):
            continue
        d, i, m = (v.date() for v in r[:3])
        linked = 'Inflation' in r[4]
        yield Sale('NZ', 'NZD', 'nx_50', 'NZGB syndication',
                   'NZ' + term((m - d).days / 365.25) + ('_IL' if linked else ''), d, i, m,
                   num(r[5]) * M, 'linked' if linked else 'fixed', num(r[3]), 'syndication')


def uk_bills(src):
    for issue in ET.fromstring(src.read('nx_18')):
        m = dated(issue.get('MATURITY_DATE'))
        for tender in issue:
            d = dated(tender.get('TENDER_DATE'))
            for holding in tender:
                i = dated(holding.get('ISSUE_DATE'))
                size = num(holding.get('SIZE_MILLIONS')) * M
                assert d <= i < m and size >= 0
                yield Sale('UK', 'GBP', 'nx_18', 'UK Treasury bill ' + issue.get('TBILL_MATURITY_TYPE', ''),
                           'UK' + term((m - i).days, True), d, i, m, size, 'bill', neutral=not size)



def german_sales(src):
    """Federal Finance Agency. Keep retentions separate from public supply."""
    book = pd.read_excel(src.path('nx_47'), header=None)
    assert 'Allotted' in book.iloc[7, 13]
    first = pd.read_excel(src.path('nx_46'), header=None)
    observed = {r[1]: dated(r[3]) for r in first.itertuples(index=False, name=None)
                if str(r[1]).startswith('DE') and re.fullmatch(r'\d{4}-\d\d-\d\d', str(r[3]))}
    for r in book.itertuples(index=False, name=None):
        if not isinstance(r[1], datetime):
            continue
        d, m = dated(r[1]), dated(r[5])
        code, name, mode = r[2], r[3], r[9]
        assert d < m
        bill = name == 'Bubill'
        market = 'DE' + r[6].replace(' ', '') + ('_IL' if name == 'ILB' else '')
        if name == 'USD-Bond':
            market += '_USD'
        stage = {'Auc': 'auction', 'M-A': 'auction', 'Syn': 'syndication', 'OH': 'retention'}[mode]
        face = quantitative(r[17] if stage == 'retention' else r[13], M)
        if face and face < 0:
            assert stage == 'retention'
            face = abs(face)
            name += ' own holdings reduction'
        issue = observed.get(code)
        if not issue or r[8] != 'N' or not 1 <= (issue - d).days <= 8:
            issue = None
        ccy = 'USD' if name == 'USD-Bond' else 'EUR'
        yield Sale('DE', ccy, 'nx_47', 'Germany ' + name + ' ' + code, market, d, issue, m,
                   None if ccy == 'USD' else face,
                   'bill' if bill else 'linked' if name == 'ILB' else 'fixed',
                   quantitative(r[4]), stage, code, notice='nx_46' if issue else '',
                   neutral=stage == 'retention',
                   detail='EUR equivalent only. USD face unverified.' if ccy == 'USD' else '')


def other_euro(src):
    """The issuer mirror has actual settlement fields outside Germany.

    Use the EU release where two Qlik snapshots include/exclude a later
    noncompetitive tranche. Keep separately dated settlement of the latter.
    For conflicting amounts with no second source, keep one unpriced day.
    """
    def identity(x):
        placement = x['source'].endswith(('#supplementary', '#noncomp'))
        return (x['issuer'], x['auction'], x['settlement'], x['maturity'], x['isin'], placement)

    data = table(src, 'nx_58')
    eu = {identity(x): x for x in table(src, 'nx_21')}
    assert len(eu) == 194
    aft = {(x['auction'], x['isin'], x['maturity']) for x in data
           if x['source'].startswith('aft_hist')}
    groups = defaultdict(list)
    for x in data:
        if x['issuer'] == 'DE':
            continue  # direct workbook above, no vendor T+2 imputation
        if x['source'] == 'aft_html' and (x['auction'], x['isin'], x['maturity']) in aft:
            continue
        groups[identity(x)].append(x)
    assert eu.keys() <= groups.keys()
    for ix, rows in groups.items():
        x = eu.get(ix, rows[0])
        key = 'nx_21' if ix in eu else 'nx_58'
        country = x['issuer']
        disputed = len({num(z['nominal']) for z in rows}) > 1 and ix not in eu
        assert not disputed or country in ('FR', 'ES')
        if ix in eu:
            assert any(num(z['nominal']) == num(x['nominal']) for z in rows)
        d, i, m = map(DAY, (x['auction'], x['settlement'], x['maturity']))
        assert d <= i < m
        bill = x['kind'] == 'bill'
        years = (m - d).days / 365.25
        symbol = country + (term((m - d).days, True) if bill else term(years))
        name = {'FR': 'France', 'IT': 'Italy', 'ES': 'Spain', 'EU': 'EU', 'ESM': 'ESM'}[country]
        name += ' ' + (x['isin'] or x['source'])
        if ix[-1]:
            name += ' supplementary'
            stage = 'placement'
        elif x['source'].endswith(':syndication'):
            stage = 'syndication'
        else:
            stage = 'auction'
        amount = None if disputed else num(x['nominal']) * M
        detail = 'Conflicting reported sizes.' if disputed else (
            'Supplement linked to parent auction day.' if ix[-1] else '')
        yield Sale(country, 'EUR', key, name, symbol, d, i, m, amount,
                   'bill' if bill else 'fixed', stage=stage, code=x['isin'], detail=detail)


def stabilisation_bonds(src):
    """Dated ESM and EFSF placements. Outstanding issues only."""
    for x in table(src, 'nx_60'):
        if x['Instrument'] == 'Bill':
            continue  # covered by the ESM bill auction and settlement register
        day, mat = (datetime.strptime(x[k], '%d/%m/%Y').date()
                    for k in ('Pricing/Auction', 'Maturity'))
        region, ccy, code = x['Issuer'], x['Currency'], x['ISIN code']
        assert region in ('ESM', 'EFSF') and day < mat
        tenor = term((mat - day).days / 365.25)
        yield Sale(region, ccy, 'nx_60', f"{region} {x['Type']} {code}", region + tenor,
                   day, None, mat, num(x['Amount bn']) * of.BN, 'fixed',
                   quantitative(x['Coupon %'], Decimal('0.01')), 'placement', code,
                   detail='Pricing or auction date. Supranational outstanding lines only.')


def all_terms(src):
    for generate in (uk_bills, australia, canada, switzerland, new_zealand,
                     german_sales, other_euro, stabilisation_bonds, snb):
        yield from generate(src)


def coupon_days(mat, after, count):
    """Only scheduled boundaries. Amount uses regular periods, with stubs flagged."""
    index = mat.year * 12 + mat.month - 1
    while True:
        y, m = divmod(index, 12)
        # Six-month cycles on the 31st can have a short month at the other end.
        last = of.calendar.monthrange(y, m + 1)[1]
        d = date(y, m + 1, min(mat.day, last))
        if d <= after or d < START:
            return
        if d <= END:
            yield d
        index -= 12 // count


def uk_names(text):
    return text.strip().replace(' ', '').lower()


def uk_history(src):
    """UK DMO issuance dates plus the principal actually outstanding at redemption."""
    redemption = pd.read_excel(src.path('nx_16'), header=None)
    current = ET.fromstring(src.read('nx_15'))
    dates = {uk_names(x.get('INSTRUMENT_NAME')): dated(x.get('REDEMPTION_DATE'))
             for x in current}
    history = {}
    for r in redemption.itertuples(index=False, name=None):
        if not isinstance(r[0], datetime) or r[0].date() < START:
            continue
        d, title, principal = r[0].date(), r[1], quantitative(r[2], M)
        k = uk_names(title)
        dates[k] = d
        history[k] = d, title, principal
    records = defaultdict(list)
    for node in ET.fromstring(src.read('nx_17')):
        title = node.get('INSTRUMENT_NAME')
        k = uk_names(title)
        if k not in dates:
            continue
        d = dated(node.get('ACTUAL_DATE'))
        par = num(node.get('NOMINAL_ISSUED')) * M
        records[k].append((d, par, title))
    for ix, (k, (d, title, principal)) in enumerate(history.items()):
        initial = min((day for day, v, _ in records[k] if v > 0), default=None)
        linked = 'index-linked' in k
        # Callable and undated stocks need an independent notice of redemption.
        public = initial if k.endswith(str(d.year)) and initial and initial < d else None
        kind = 'linked_redemption' if linked else 'redemption'
        item = of.event(f'gov_UK_retired_{d}_{ix}', kind, 'GBP',
                       -1, d, public, 'by' if public else 'unknown', title,
                       of.links(src, ('nx_16', 'nx_17')),
                       'DMO D1C redemption day. Nominal outstanding reported retrospectively. '
                       'Index uplift unpriced.' if linked else
                       'DMO D1C redemption day. Face outstanding reported retrospectively.',
                       None if linked else principal, 'GBP')
        item['amount_known'] = ''
        yield item
    for k, rows in records.items():
        mat = dates[k]
        if not k.endswith(str(mat.year)) or not rows or 'undated' in k:
            continue
        linked = 'index-linked' in k
        for d, par, name in rows:
            if d >= mat or not par:
                continue
            rate = None if linked else of.gilt_rate(name) / 100
            if rate == 0:
                continue
            yield Sale('UK', 'GBP', 'nx_17', name, 'UK', d, d, mat, par,
                       'linked' if linked else 'fixed', rate,
                       notice='nx_16' if k in history else 'nx_15')



def nz_nonresident(src):
    """D30 exposure by broad security type from separately dated releases."""
    vintages = {}
    for j in range(5):
        key = f'v_nx_61_{j}'
        sheets = pd.read_excel(src.path(key), header=None, sheet_name=None)
        desc, data = sheets['Table Description'], sheets['Data']
        assert desc.iloc[3, 0] == 'Published Date'
        public = dated(desc.iloc[3, 1])
        end = dated(data.iloc[-1, 0])
        assert end < public <= ASOF
        by_form = {}
        for kind, total, foreign in (('fixed', 2, 12), ('linked', 16, 26), ('bill', 30, 39)):
            assert 'Total' in data.iloc[1, total] and 'Non-residents' in data.iloc[1, foreign]
            assert data.iloc[0, total] == data.iloc[0, foreign]
            assert data.iloc[3, total] == data.iloc[3, foreign] == 'NZDm'
            fraction = num(data.iloc[-1, foreign]) / num(data.iloc[-1, total])
            assert 0 <= fraction <= 1
            by_form[kind] = fraction
        vintages[public] = key, end, by_form
    return vintages


def extra_cash(src):
    """Aggregate gross payments by issuer, event class, currency and local payment day."""
    groups = defaultdict(list)
    allocations = defaultdict(list)
    nz = nz_nonresident(src)

    def push(r, d, kind, amt, public=None):
        due = pay(d, r.ccy)
        if START <= due <= END:
            day = public or r.scheduled or (r.issued if r.issued and r.issued <= ASOF else r.day)
            groups[r.country, r.ccy, due, kind].append((r, amt, day))

    def add(r, mode='history'):
        if not r.mat or r.stage in ('buyback', 'conversion', 'retention'):
            return
        if r.amount == 0:
            return
        if r.amount is None and r.country not in ('SNB', 'FR', 'ES', 'DE'):
            return
        mat = pay(r.mat, r.ccy)
        if r.form == 'bill':
            if r.country not in ('CA', 'DE') or mat < NEXT or mode == 'current':
                push(r, r.mat, 'bill', r.amount)
            return
        if r.country in ('ESM', 'EFSF') and r.key == 'nx_60':
            # An outstanding-stock table would select survivors in a historical test.
            # Retain only forward anniversaries, with unverified coupons unpriced.
            if r.ccy == 'EUR' and r.coupon:
                for d in coupon_days(r.mat, r.day, 1):
                    if pay(d, r.ccy) >= NEXT:
                        push(r, d, 'coupon_anniversary', None)
            return
        if r.country == 'UK':
            # Redeemed principal from D1C. Current stock and payments from D1A.
            pass
        elif r.country in ('FR', 'IT', 'ES', 'EU', 'ESM'):
            if r.country == 'FR' and mat >= NEXT:
                return  # the current OAT register has precedence in this window
            # Partial tap history, some indexed or with uncertain principal terms.
            push(r, r.mat, 'redemption', None)
            return
        elif mode == 'current' or r.country not in ('DE', 'CA') or mat < NEXT:
            if r.form == 'linked':
                push(r, r.mat, 'linked_redemption', None)
            else:
                push(r, r.mat, 'redemption', r.amount)
        if r.country not in ('DE', 'AU', 'UK', 'CA', 'CH', 'NZ') or r.ccy == 'USD':
            return
        count = (1 if r.ccy in ('CHF', 'EUR') else
                 4 if r.form == 'linked' and r.ccy in ('NZD', 'AUD') else 2)
        if r.coupon == 0:
            return
        for d in coupon_days(r.mat, r.issued or r.day, count):
            due = pay(d, r.ccy)
            if mode == 'current' and due < NEXT:
                continue
            if mode != 'current' and due >= NEXT and r.country in ('UK', 'DE', 'CA', 'CH'):
                continue
            if r.form == 'linked' or r.coupon is None:
                push(r, d, 'variable_coupon', None)
            elif mode == 'current' and (d - r.issued).days < 360 / count:
                # First short coupon cannot be priced from the face and annual rate alone.
                push(r, d, 'initial_coupon', None)
            else:
                push(r, d, 'coupon', r.amount * r.coupon / count)

    for r in all_terms(src):
        if r.country == 'CA' and r.form == 'bill' and r.stage == 'auction':
            # Bill ISINs are reused. CA1350Z7ER12, for example, matured in
            # January 2005 and was reassigned to a December 2026 bill.
            allocations[r.code, r.mat].append(r)
        add(r)
    for r in uk_history(src):
        if isinstance(r, Sale):
            add(r)
        else:
            yield r

    # Replace Canadian upcoming cash by the more recent issue-level stock.
    ca_day, ca_evidence = archive_stamp(src, 'v_nx_57_0')
    assert src.read('v_nx_57_0') == src.read('nx_57')
    for row in table(src, 'nx_57'):
        if row['isin'] == 'CA1350Z7FU32' and row['asof'] == '2026-11-30':
            # A short bill missing from the auction file. Retrospective only,
            # since we lack a dated release for this November stock table.
            d = DAY(row['maturity'])
            assert (row['isin'], d) not in allocations
            yield of.event('gov_CA_CAD_short_bill_' + str(d), 'bill', 'CAD', 0, d, None,
                           'unknown', 'Canada short bill ' + row['isin'], src.url('nx_57'),
                           '30 Nov face outside auction history. Publication time unverified.',
                           num(row['outstanding']) * M, 'CAD')
        if row['asof'] != '2026-12-23':
            continue
        first, m = DAY(row['issue_date']), DAY(row['maturity'])
        code = row['isin']
        form = {'BD-FIX': 'fixed', 'BD-REAL': 'linked', 'MM-TBILL': 'bill'}[row['instrument_type']]
        if form == 'linked':  # Canada real return bonds reset in June and December
            assert m.month in (6, 12)
            continue
        add(Sale('CA', 'CAD', 'nx_57', 'Canada ' + code, 'CA', first, first, m,
                 num(row['outstanding']) * M, form, num(row['coupon']) / 100,
                 code=code), 'current')

    # Commission Qlik register carries rounded coupon rates. Keep the calendar
    # day without backfilling the earlier sample from this survivor list.
    for x in table(src, 'nx_59'):
        if x['Instrument'] == 'Bills' or x['Coupon'] == '-' or not quantitative(x['Coupon']):
            continue
        mat = datetime.strptime(x['Maturity'], '%d/%m/%Y').date()
        if mat.month not in (1, 2):
            continue
        witness = [y for y in table(src, 'nx_59') if y['ISIN'] == x['ISIN']
                   and y['Date of data'] == '09/12/2026' and y['Outstanding amount'] != '-']
        assert len(witness) == 1
        date_bound = DAY('2026-12-09')
        r = Sale('EU', 'EUR', 'nx_59', 'EU ' + x['ISIN'], 'EU', date_bound, None,
                 mat, None, 'fixed')
        push(r, mat.replace(year=2027), 'coupon_anniversary', None)

    # The Swiss issuer splits own holdings from placed amount in the same row.
    # Use gross face placed with the market, independent of beneficial owner.
    ch_day, ch_evidence = archive_stamp(src, 'v_nx_37_0')
    assert src.read('v_nx_37_0') == src.read('nx_37')
    ch = pd.read_excel(src.path('nx_37'), header=None)
    assert 'placed on the market' in ch.iloc[10, 5]
    for r in ch.iloc[11:].itertuples(index=False, name=None):
        if not isinstance(r[2], datetime):
            continue
        m = r[2].date()
        if m.month not in (1, 2) or num(r[3]) == 0:
            continue
        issue = re.search(r'\b(\d\d)\.(\d\d)\.(\d\d)/\d\d', r[1])
        day = datetime.strptime('.'.join(issue.groups()), '%d.%m.%y').date()
        add(Sale('CH', 'CHF', 'nx_37', r[1], 'CH', day, day, m, num(r[5]) * M,
                 'fixed', num(r[3]), code=r[0]), 'current')

    entities = {'CA': 'Canada', 'UK': 'UK', 'NZ': 'New Zealand', 'AU': 'Australia',
                'CH': 'Swiss Confederation', 'SNB': 'SNB', 'FR': 'France', 'DE': 'Germany',
                'IT': 'Italy', 'ES': 'Spain', 'ESM': 'ESM', 'EFSF': 'EFSF', 'EU': 'EU'}
    for (region, ccy, due, kind), legs in sorted(groups.items()):
        face = sum(a for _, a, _ in legs) if all(a is not None for _, a, _ in legs) else None
        if face is not None and face <= 0:
            # Net-zero issue stock has no coupon to pay. Keep the calendar boundary.
            face = None
        release = max(j for _, _, j in legs)
        sources = {r.key for r, _, _ in legs} | {r.notice for r, _, _ in legs if r.notice}
        title = entities[region] + ' ' + kind.replace('_', ' ')
        if region == 'SNB':
            note = 'SNB bill maturity. Different instrument from Confederation financing.'
        elif kind == 'coupon_anniversary':
            note = 'Supranational fixed bond anniversary. Cash terms unverified. Calendar only.'
        elif not face:
            note = ('Payment date. First coupon may be irregular.' if kind == 'initial_coupon'
                    else 'Date only. Partial issuance, unresolved terms or indexation.')
        elif due >= NEXT and region == 'CH' and kind == 'coupon':
            note = 'EFV market-placed balance at 30 Nov 2026. Annual contractual coupon.'
        elif due >= NEXT and region == 'CA':
            note = '23 Dec 2026 outstanding principal. Further issuance possible.'
        elif kind == 'bill':
            note = 'Gross accepted par in available tenders. Reopenings may change the total.'
        elif region == 'UK':
            note = 'DMO D21E net signed issues. Regular coupons, no stub adjustment.'
        elif kind == 'coupon':
            note = 'Regular coupon on reported award par, before buybacks or stub adjustments.'
        else:
            note = 'Gross reported issuance. Partial history before first available tender.'
        label = title + f' ({len(legs)} ' + ('entry)' if len(legs) == 1 else 'entries)')
        tag = f'gov_{region}_{ccy}_{kind}_{due}'
        neutral = region == 'SNB' or kind == 'coupon_anniversary'
        row = of.event(tag, kind, ccy, 0 if neutral else -1, due, release,
                       'by', label, of.links(src, sources), note, face, ccy,
                       'gross' if face else 'none')
        if face and due >= NEXT:
            row['amount_known'] = str(ASOF)
        if face and due >= NEXT and region == 'CA':
            row['amount_known'] = str(ca_day)
            row['source'] += '|' + of.links(src, ca_evidence)
        if face and due >= NEXT and region == 'CH' and kind == 'coupon':
            row['amount_known'] = str(ch_day)
            row['source'] += '|' + of.links(src, ch_evidence)
        if region == 'NZ':
            latest = max((d for d in nz if d < due), default=None)
            forms = {r.form for r, _, _ in legs}
            if latest and len(forms) == 1:
                key, end, shares = nz[latest]
                form = next(iter(forms))
                row.update(proxy_share=f'{shares[form]:.9f}', proxy_known=str(latest))
                row['source'] += '|' + src.url(key)
                row['note'] += f' D30 {end} aggregate nonresident share by security type.'
        if region == 'CA' and kind == 'bill' and face:
            codes = {(r.code, r.mat) for r, _, _ in legs}
            lots = [lot for code in codes for lot in allocations[code]]
            if (all(allocations[code] for code in codes)
                    and all(lot.proxy is not None and lot.amount for lot in lots)
                    and sum(lot.amount for lot in lots) == face):
                foreign = sum(lot.proxy * lot.amount for lot in lots)
                row['proxy_share'] = f'{foreign / face:.9f}'
                row['note'] += ' Proxy is original foreign allocation only.'
                if due >= NEXT:
                    stamp, evidence = archive_stamp(src, 'v_nx_14_0')
                    row['source'] += '|' + of.links(src, evidence)
                    row['proxy_known'] = str(stamp)
        if region == 'SNB':
            row['known_source'] = of.links(src, (key for r, _, _ in legs for key in r.evidence))
        yield row
