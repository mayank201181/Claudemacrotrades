"""C29 official flow register. Only public contract terms and release dates.

The economic date belongs to the payment system. The common FX engine handles
session alignment. No market observations are read by this module.
"""
from __future__ import annotations

import argparse
import calendar
import csv
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP
from hashlib import sha256
import html
import io
import json
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import pandas as pd
import QuantLib as ql

HERE = Path(__file__).resolve().parent
DAY = date.fromisoformat
START, ASOF, NEXT, END = map(DAY, ('2000-01-01', '2026-12-26', '2026-12-28', '2027-02-27'))
FIELDS = ('event_id family kind ccy sign date known_date knowledge label amount unit '
          'foreign_share usd_m scale_basis source known_source note proxy_share proxy_known amount_known').split()
M = 1_000_000
BN = M * 1000
CALS = {
    'USD': ql.UnitedStates(ql.UnitedStates.FederalReserve),
    'JPY': ql.Japan(),
    'EUR': ql.TARGET(),
    'GBP': ql.UnitedKingdom(ql.UnitedKingdom.Settlement),
    'MXN': ql.Mexico(),
    'CLP': ql.Chile(),
    'BRL': ql.Brazil(ql.Brazil.Exchange),
    'AUD': ql.Australia(ql.Australia.Settlement),
}


def number(v):
    return Decimal(str(v).strip().replace(',', ''))


def printed(value):
    if value is None:
        return ''
    return format(number(value).quantize(Decimal('.01'), rounding=ROUND_HALF_UP), 'f').removesuffix('.00')


def following(d, ccy):
    return CALS[ccy].adjust(ql.Date(d.day, d.month, d.year), ql.Following).to_date()


def asdate(value):
    if isinstance(value, datetime):
        return value.date()
    return datetime.strptime(str(value), '%m/%d/%Y').date()


def txt(raw):
    return ' '.join(html.unescape(re.sub('<[^>]*>', ' ', raw.decode(errors='replace'))).split())


def render(rows, columns=FIELDS):
    f = io.StringIO(newline='')
    w = csv.DictWriter(f, fieldnames=columns, lineterminator='\n')
    w.writeheader()
    w.writerows(sorted(rows, key=lambda r: (r['date'], r['event_id'])))
    return f.getvalue()


class Sources:
    """For replay, changed rolling files fail closed. URLs include pinned mirrors."""
    def __init__(self, root, manifest='official_sources.csv', fetch=False):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        with (HERE / manifest).open(encoding='utf-8') as f:
            self.manifest = {x['key']: x for x in csv.DictReader(f)}
        self.fetch = fetch
        self.verified = set()

    def url(self, key):
        return self.manifest[key]['url']

    def path(self, key):
        p = self.root / key
        if not p.exists() and self.fetch:
            subprocess.run(['curl', '-fsSL', '--max-time', '90', '--retry', '2',
                            '--output', str(p), self.url(key)], check=True)
        if key not in self.verified:
            if sha256(p.read_bytes()).hexdigest() != self.manifest[key]['sha256']:
                raise ValueError(f'Changed source {key}. Use the dated snapshot or the frozen event CSV.')
            self.verified.add(key)
        return p

    def read(self, key):
        return self.path(key).read_bytes()


def event(key, kind, ccy, sign, due, public, status, label, source, note, amount=None,
          unit='', basis='none', when='', proxy='', proxy_date=''):
    assert START <= due <= END and (not public or public <= ASOF)
    assert not public or public <= due or status == 'post'
    assert amount is None or amount > 0
    return dict(event_id=key, family='official', kind='official_' + kind, ccy=ccy,
                sign=sign, date=due.isoformat(), known_date=public.isoformat() if public else '',
                knowledge=status, label=label, amount=printed(amount), unit=unit,
                foreign_share='', usd_m=printed(amount / M) if unit == 'USD' and amount else '',
                scale_basis=basis, source=source, known_source=when, note=note,
                proxy_share=proxy, proxy_known=proxy_date,
                amount_known=(public.isoformat() if amount and public and status != 'post' else ''))


@dataclass(frozen=True)
class Issue:
    key: str
    security: str
    issue: date
    maturity: date
    par: Decimal
    coupon: Decimal | None       # Percent per annum. None for unpriced variable cash.
    form: str                    # bill, fixed, floating, linked
    public: date                 # Schedule known no later than this day
    proxy: Decimal | None = None # Foreign and international allocation at auction
    known_source: str = ''
    status: str = 'by'
    term: str = ''


def contractual_dates(issue, ccy):
    """Coupon boundaries, preserving a US end-of-month anchor across February."""
    d = issue.maturity
    if issue.form == 'bill':
        return
    period = 3 if issue.form == 'floating' else 6
    day = d.day
    if ccy == 'JPY' and day in (21, 22, 23):
        # Older JGB files print the adjusted redemption instead of the 20th.
        day = 20
    index = d.year * 12 + d.month - 1
    while True:
        year, zero = divmod(index, 12)
        month = zero + 1
        dom = calendar.monthrange(year, month)[1] if ccy == 'USD' and day > 15 else day
        due = date(year, month, dom)
        if due <= issue.issue or due < START:
            break
        if due <= END:
            yield due
        index -= period


def auction_issues(src):
    """US Treasury original allotment tables, 2000–2026, in millions then billions."""
    for k in ('ush', 'ushb', 'usc', 'usb'):
        scale = M if k in ('ush', 'ushb') else BN
        table = pd.read_excel(src.path(k), header=None)
        assert ('millions' if scale == M else 'billions') in table.iloc[2, 0]
        if k == 'ush':
            legacy_terms = dict(zip(zip(table[4], table[0]), table[2]))
            table = table.drop(columns=[2])
        assert 'Foreign' in table.iloc[3, 12]
        for row in table.itertuples(index=False, name=None):
            if not isinstance(row[0], datetime):
                continue
            issued, mat = row[0].date(), row[4].date()
            if mat < issued:
                # Excel two-digit year. Term is in the same original offering,
                # hence no future issuance or survivor list is needed.
                if k != 'ush' or row[1] != 'BOND' or not 1936 <= mat.year <= 1939:
                    raise ValueError(row[3])
                mat = mat.replace(year=mat.year + 100)
                assert 29 * 365 < (mat - issued).days < 31 * 366
            kind = ('bill' if k.endswith('b') else 'linked' if 'TIPS' in row[1] else
                    'floating' if 'FRN' in row[1] else 'fixed')
            ticket = number(row[5]) * scale
            foreign = None if pd.isna(row[12]) else number(row[12]) * scale
            assert (foreign is None or 0 <= foreign <= ticket) and issued < mat
            yield Issue(k, row[3], issued, mat, ticket,
                        number(row[2]) if kind == 'fixed' else None, kind, issued, foreign,
                        term=legacy_terms[row[3], row[0]] if k == 'ush' else row[1])


def buybacks(src):
    """Retirements after the 30 November MSPD. Do not alter historical face."""
    deals = pd.read_parquet(src.path('h3_buys'),
                            columns=['operation_date', 'settlement_date', 'par_accepted'])
    by_day = {d.date(): number(v) for d, i, v in deals.itertuples(index=False, name=None)
              if DAY('2026-11-30') < i.date() <= ASOF}
    raw = pd.read_parquet(src.path('h3_bs'),
                          columns=['operation_date', 'cusip_nbr', 'par_amt_accepted'])
    retired, check = defaultdict(Decimal), defaultdict(Decimal)
    for day, code, par in raw.itertuples(index=False, name=None):
        if day.date() in by_day and pd.notna(par):
            retired[code] += number(par)
            check[day.date()] += number(par)
    assert by_day == check and max(check) == DAY('2026-12-22')
    return retired


def jan_tips(src):
    """31 CFR 356 Appendix B inflation arithmetic on unchanged November TIPS par."""
    ref = {r['cusip']: r for r in csv.DictReader(io.StringIO(src.read('h7_ref').decode()))}
    data = json.loads(src.read('h2_mspd3.json'))['data']
    face, balance = defaultdict(Decimal), {}
    for x in data:
        code = x['security_class2_desc']
        if code not in ref or x['security_class1_desc'] != 'Inflation-Protected Securities':
            continue
        face[code] += number(x['issued_amt']) + number(x['redeemed_amt'])
        if x['outstanding_amt'] != 'null':
            balance[code] = number(x['outstanding_amt'])
            assert ref[code]['maturity_date'] == x['maturity_date']
            assert number(ref[code]['interest_rate']) == number(x['interest_rate_pct'])

    def rounded(n):
        six = n.quantize(Decimal('0.000001'), rounding=ROUND_DOWN)
        return six.quantize(Decimal('0.00001'), rounding=ROUND_HALF_UP)

    # Dated macro observations from BLS via the public FRED CPIAUCNS table,
    # updated 10 Dec 2026 at 08:03 CST. Confirmed in the dated FRED series view
    # and CSV. Treasury interpolates the two NSA monthly observations with a
    # three-month lag. Use original dated-date CPI, including on reopenings.
    assert 'six decimal places' in src.read('h7_cfr').decode()
    aug, sep, oct_, nov = map(number, ('334.980', '336.940', '337.511', '336.040'))
    prior = rounded(aug + (sep - aug) * 29 / 30)
    at_due = rounded(oct_ + (nov - oct_) * 14 / 31)
    totals = {}
    for code, row in ref.items():
        if code not in face:
            continue
        base = number(row['ref_cpi_on_dated_date'])
        assert base > 0
        assert abs(rounded(prior / base) * face[code] - balance[code]) < Decimal('0.0000001')
        if row['maturity_date'][5:] in ('01-15', '07-15'):
            indexed = rounded(at_due / base) * face[code] * M
            totals[code] = {'linked_redemption': max(face[code] * M, indexed),
                            'variable_coupon': indexed * number(row['interest_rate']) / 200}
    assert len(face) == 52 and len(totals) == 23
    return totals


def us_snapshot(src):
    """Outstanding face at 30 Nov plus only subsequent awarded supply in this horizon."""
    data = json.loads(src.read('h2_mspd3.json'))['data']
    full = {r['security_class2_desc']: r for r in data if r['outstanding_amt'] != 'null'
            and re.fullmatch(r'912[A-Z0-9]{6}', r['security_class2_desc'])}
    assert all(x['record_date'] == '2026-11-30' for x in full.values())
    # Secondary copy of the same public table. This checks extraction, not ownership.
    check = json.loads(src.read('h9_us_mspd_table3.json'))['rows']
    check = {x['security_class2_desc']: x for x in check
             if x['security_class2_desc'] in full and x['outstanding_amt'] != 'null'}
    keys = ('record_date', 'outstanding_amt', 'maturity_date')
    repurchases = buybacks(src)
    december = {}
    for k, r in full.items():
        if k in check:
            assert all(check[k][s] == r[s] for s in keys)
        mat = DAY(r['maturity_date'])
        if mat < NEXT:
            continue
        kind = {'Bills Maturity Value': 'bill', 'Notes': 'fixed', 'Bonds': 'fixed',
                'Inflation-Protected Securities': 'linked',
                'Floating Rate Notes': 'floating'}[r['security_class1_desc']]
        issued = DAY(r['issue_date'])
        face = number(r['outstanding_amt']) * M - repurchases.get(k, 0)
        assert face > 0
        rec = Issue('h2_mspd3.json', k, issued, mat, face,
                    number(r['interest_rate_pct']) if kind == 'fixed' else None,
                    kind, issued)
        if kind != 'bill':
            paydates = {r[f'interest_pay_date_{j}'] for j in range(1, 5)}
            for d in contractual_dates(rec, 'USD'):
                if NEXT <= d <= END:
                    assert d.strftime('%m/%d') in paydates
        if kind == 'bill' and mat <= END:
            december[k] = rec
        else:
            yield rec
    # Each release adds par awarded at that auction. totalMarketableAmountOutstanding
    # is NOT the amount of this security. Deduplicate overlapping public snapshots.
    extra, balances = {}, {}
    for key in ('auc_0', 'auc_3', 'auc_5', 'auc_7', 'auc_10', 'auc_11', 'auc_12'):
        for x in json.loads(src.read(key)):
            if x['securityType'] != 'Bill' or not x['totalParAwardedInsideOfOfferingAmount']:
                continue
            mat, issued = DAY(x['maturityDate'][:10]), DAY(x['issueDate'][:10])
            if not NEXT <= mat <= END or issued <= DAY('2026-11-30'):
                continue
            auction = DAY(x['competitiveAuctionCloseDate'][:10])
            assert auction <= ASOF and DAY(x['updatedTimestamp'][:10]) <= ASOF
            face = sum(number(x['totalParAwarded' + loc + 'OfOfferingAmount'])
                       for loc in ('Inside', 'Outside'))
            k = x['cusip']
            assert k in full and full[k]['maturity_date'] == mat.isoformat()
            if (k, issued) in extra:
                assert face == extra[k, issued].par
                continue
            balances[k, issued] = number(x['currentlyOutstanding']) + face
            extra[k, issued] = Issue(key, k, issued, mat, face, None,
                                     'bill', auction, known_source=key)
    assert len(extra) == 14
    for code, opening in december.items():
        legs = [x for (ticker, _), x in extra.items() if ticker == code]
        if not legs:
            yield opening
            continue
        last = max(legs, key=lambda r: r.issue)
        # The reopening release is a more recent face balance than month end.
        # Reconcile the two. A later balance can include small par adjustments.
        updated = balances[code, last.issue]
        assert abs(updated - opening.par - sum(r.par for r in legs)) < M
        yield Issue(last.key, code, opening.issue, last.maturity, updated, None, 'bill',
                    opening.public, known_source=opening.key)



def japan_allotments(src):
    """Single accepted par per MOF auction, combining the published components."""
    book = pd.ExcelFile(src.path('jc'))
    for s in book.sheet_names:
        frame = book.parse(s, header=None)
        bill = s.strip() == 'TB'
        cols = [j for j, x in frame.iloc[3].items()
                if str(x).startswith(('Amounts of Bids Accepted', 'Amounts of Non-competitive Bids'))]
        assert cols and all('100 million yen' in str(frame.iloc[4, j]) for j in cols)
        form = ('bill' if bill or s == '割3年' else 'linked' if '物価' in s else
                'variable' if '変動' in s else 'fixed')
        for row in frame.iloc[5:].itertuples(index=False, name=None):
            ix = 2 if bill else 1
            if not isinstance(row[ix], datetime):
                continue
            auction, issue, maturity = (x.date() for x in row[ix:ix + 3])
            if maturity < START:
                continue
            # The 3y discount table has “accepted / tendered” in one cell.
            accepted = sum(number(str(row[c]).split("/")[0]) for c in cols if pd.notna(row[c])
                           and row[c] not in ('―', '－', '-')) * 100 * M
            assert accepted > 0 and auction <= issue < maturity
            sec = f'{s.strip()}-{int(row[0])}'
            yield s.strip(), int(row[0]), auction, Issue(
                'jc', sec, issue, maturity, accepted,
                number(row[4]) if form == 'fixed' else None, form, auction)
    for df in pd.read_excel(src.path('jb'), sheet_name=None, header=None).values():
        assert 'billion yen' in df.iloc[2, 5] and 'A+B' in df.iloc[2, 5]
        for row in df.iloc[3:].itertuples(index=False, name=None):
            if not isinstance(row[2], datetime):
                continue
            auction, issue, mat = (x.date() for x in row[2:5])
            assert auction <= issue < mat
            assert abs(number(row[5]) - number(row[7]) - number(row[12])) < Decimal('.011')
            yield row[1], int(row[0]), auction, Issue(
                'jb', f'TB-{int(row[0])}', issue, mat, number(row[5]) * BN, None, 'bill', auction)
    # The vintage spreadsheet stops in October. These two sales mature in February.
    for key in ('jp20261106', 'jp20261113'):
        body = txt(src.read(key))
        row = re.search(r'\b(141[79]) (11/[\d/]+) (11/[\d/]+) (2/[\d/]+) [\d,.]+ '
                        r'([\d,.]+) [\d.%]+ [\d.%]+ [\d.%]+ [\d.%]+ [\d.%]+ ([\d,.]+)', body)
        n, a, i, m, accepted, nca = row.groups()
        auction = asdate(a)
        yield '3-month', int(n), auction, Issue(
            key, 'TB-' + n, asdate(i), asdate(m), (number(accepted) + number(nca)) * BN,
            None, 'bill', auction)


def jp_notice(src, n, issue):
    key = f'jpub{n}'
    text = txt(src.read(key))
    match = re.search(r'\[Provisional Translation\] (\w+ \d+, \d+) Ministry.*?'
                      r'Maturity Date: (\w+ \d+, \d+)', text)
    day, mat = [datetime.strptime(v, '%B %d, %Y').date() for v in match.groups()]
    assert mat == issue.maturity and day <= issue.public
    return day, key


def jgb_issues(src):
    """Use auction par for the history. Upgrade future JGBs to dated outstanding."""
    snap = pd.read_excel(src.path('jm'), header=None, sheet_name=1)
    outstanding = {int(r[2]): (asdate(r[0]), number(r[3]) * 100 * M)
                   for r in snap.itertuples(index=False, name=None)
                   if '2-Year Bonds' in str(r[1]) and isinstance(r[0], datetime)}
    for series, n, auction, issue in japan_allotments(src):
        if series == '2年債' and n in (468, 469, 474, 475, 480, 481, 486, 487):
            # All four coupon tranches in each upcoming 2y payment. Only update
            # par for future payments so the 2026 stock cannot leak backwards.
            yield issue
            mat, par = outstanding.get(n, (issue.maturity, issue.par))
            assert mat == issue.maturity
            pub, notice = jp_notice(src, n, issue)
            key = 'jm' if n in outstanding else issue.key
            yield Issue(key, issue.security, issue.issue, mat, par, issue.coupon, issue.form,
                        pub, known_source=notice, status='exact')
        elif issue.form == 'bill' and NEXT <= issue.maturity <= END:
            pub, notice = jp_notice(src, n, issue)
            yield Issue(issue.key, issue.security, issue.issue, issue.maturity, issue.par,
                        None, 'bill', pub, known_source=notice, status='exact')
        else:
            yield issue


def issue_stream(issue, ccy):
    mat = following(issue.maturity, ccy)
    if START <= mat <= END:
        if issue.form == 'linked':
            yield mat, 'linked_redemption', None
        else:
            yield mat, ('bill' if issue.form == 'bill' else 'redemption'), issue.par
    for d in contractual_dates(issue, ccy):
        due = following(d, ccy)
        if due > END:
            continue
        if issue.form == 'fixed':
            yield due, 'coupon', issue.par * issue.coupon / 200
        else:
            yield due, 'variable_coupon', None


def links(src, keys):
    return '|'.join(src.url(k) for k in sorted(set(keys)) if k)


def archive_stamp(src, key):
    """A public commit bounds availability of the mirrored schedule or balance."""
    sha = src.url(key).split('/')[5]
    stamp = 'stamp_' + sha[:7]
    record = json.loads(src.read(stamp))
    assert record['sha'] == sha
    d = DAY(record['committer']['date'][:10])
    assert d <= ASOF
    return d, (key, stamp)


def debt(src, ccy):
    """Date clusters of gross obligations. Never multiply by ex-post foreign holdings."""
    groups = defaultdict(list)
    original = defaultdict(list)
    if ccy == 'USD':
        tips = jan_tips(src)
        streams = [(auction_issues(src), False), (us_snapshot(src), True)]
    else:
        streams = [(jgb_issues(src), None)]
    for stream, now in streams:
        for issue in stream:
            for due, kind, amount in issue_stream(issue, ccy):
                coming = due >= NEXT
                if ccy == 'USD' and now and due == DAY('2027-01-15') and issue.form == 'linked':
                    amount = tips[issue.security][kind]
                if ccy == 'JPY' and coming != bool(issue.known_source):
                    # Today's stock adjustment must not generate historical coupons.
                    continue
                if ccy == 'USD' and not now and coming:
                    original[due, kind].append((issue, amount))
                if now is not None and now != coming:
                    continue
                groups[due, kind].append((issue, amount))
    labels = dict(bill='Treasury bills', redemption='nominal principal',
                  coupon='fixed coupons', linked_redemption='indexed principal',
                  variable_coupon='floating or indexed interest')
    for (due, kind), legs in sorted(groups.items()):
        rows = [r for r, _ in legs]
        ids = {r.security for r in rows}
        public = max(r.public for r in rows)
        status = 'exact' if all(r.status == 'exact' for r in rows) else 'by'
        sources = {r.key for r in rows}
        if ccy == 'JPY' and kind == 'coupon' and due >= NEXT:
            sources.add('jc')  # rates also needed for the March stock balances
        total = sum(x for _, x in legs) if all(x is not None for _, x in legs) else None
        proxy = proxy_date = ''
        if ccy == 'USD' and total is not None and kind in ('redemption', 'bill', 'coupon'):
            allot = original[due, kind] if due >= NEXT else legs
            if ({r.security for r, _ in allot} == ids and all(r.proxy is not None for r, _ in allot) and
                    not any(r.key.startswith('auc_') for r in rows)):
                denom = sum(x for _, x in allot)
                foreign = sum(r.proxy * r.coupon / 200 if kind == 'coupon' else r.proxy
                              for r, _ in allot)
                proxy = f'{foreign / denom:.9f}'
                if due >= NEXT:
                    proxy_date = '2026-12-07' if kind == 'bill' else '2026-12-22'
                    sources.update(r.key for r, _ in allot)
        if total is None:
            note = 'Pay date only. Floating rate or inflation adjustment not reconstructed.'
        elif due < NEXT:
            note = 'Auction par schedule before buybacks or rollovers. Original allocations only.'
        elif ccy == 'JPY' and kind == 'redemption':
            note = 'FY2025 end balance. Later reopenings and repurchases can change it.'
        elif ccy == 'JPY' and kind == 'coupon':
            note = 'FY2025 end balances plus later auction par. Regular half-year cash only.'
        elif ccy == 'JPY':
            note = 'Accepted bill par. No foreign allocation by line.'
        elif kind == 'bill':
            note = 'Latest pre-award face plus awards or 30 Nov balance. Further reopenings possible.'
        elif kind in ('variable_coupon', 'linked_redemption'):
            sources.update(('h7_ref', 'h7_cfr'))
            note = 'TIPS cash at 30 Nov par. Jan 15 Ref CPI from Oct and Nov CPI-U. No subsequent flows assumed.'
        else:
            sources.update(('h3_bs', 'h3_buys'))
            note = '30 Nov face less repurchases through 22 Dec. No FX conversion assumed.'
        if proxy:
            note += ' Proxy is auction share only.'
        prefix = 'UST' if ccy == 'USD' else 'Japan'
        label = prefix + ' ' + labels[kind] + f' ({len(ids)} ' + ('lines)' if len(ids) > 1 else 'line)')
        row = event(f'gov_{ccy}_{kind}_{due}', kind, ccy, -1, due, public,
                    status, label, links(src, sources), note, total, ccy,
                    'gross' if total is not None else 'none',
                    links(src, (r.known_source for r in rows)), proxy, proxy_date)
        if due >= NEXT and total:
            row['amount_known'] = ASOF.isoformat()
            if ccy == 'USD':
                witness = {'h2_mspd3.json'}
                if kind in ('variable_coupon', 'linked_redemption'):
                    witness.add('h7_ref')
                    row['source'] += '|https://fred.stlouisfed.org/data/cpiaucns'
                elif kind == 'bill':
                    witness.update(r.key for r in rows if r.key.startswith('auc_'))
                else:
                    witness.add('h3_buys')
                proofs = [archive_stamp(src, key) for key in sorted(witness)]
                day = max(d for d, _ in proofs)
                if kind in ('variable_coupon', 'linked_redemption'):
                    day = max(day, DAY('2026-12-10'))  # November CPI release
                row['amount_known'] = str(day)
                row['source'] += '|' + links(src, (proof[1] for _, proof in proofs))
        yield row



def gilt_rate(text):
    fractions = {'¼': '.25', '½': '.50', '¾': '.75', '⅛': '.125', '⅜': '.375',
                 '⅝': '.625', '⅞': '.875'}
    part = text.split('%')[0].strip()
    if part[-1] in fractions:
        return number(part[:-1].strip() or '0') + number(fractions[part[-1]])
    if '/' in part:
        whole, frac = part.split()
        num, den = frac.split('/')
        return number(whole) + number(num) / number(den)
    return number(part)


def european_debt(src):
    """Dated issuer stock tables. No backward projection of today's bond universe."""
    legs = defaultdict(list)

    def put(key, ccy, issuer, kind, due, public, cash, evidence):
        if NEXT <= due <= END:
            legs[issuer, ccy, kind, following(due, ccy), key, evidence].append((public, cash))

    key = 'nx_15'
    assert src.read('v_nx_15_0') == src.read(key)
    uk_day, uk_sources = archive_stamp(src, 'v_nx_15_0')
    balances = {key: (uk_day, uk_sources)}
    for node in ET.fromstring(src.read(key)):
        assert node.get('CLOSE_OF_BUSINESS_DATE')[:10] == '2026-12-24'
        mat, issued = (DAY(node.get(k)[:10]) for k in ('REDEMPTION_DATE', 'FIRST_ISSUE_DATE'))
        title = node.get('INSTRUMENT_NAME')
        indexed = 'index-linked' in node.get('INSTRUMENT_TYPE').lower()
        face = number(node.get('TOTAL_AMOUNT_IN_ISSUE')) * M
        note = 'UK DMO D1A at 24 Dec 2026'
        put(key, 'GBP', 'UK gilt', 'linked_redemption' if indexed else 'redemption',
            mat, issued, None if indexed else face, note)
        match = re.fullmatch(r'(\d+) ([A-Za-z]{3})/([A-Za-z]{3})', node.get('DIVIDEND_DATES', '').strip())
        if not match:
            continue
        dom, m1, m2 = match.groups()
        months = [datetime.strptime(m, '%b').month for m in (m1, m2)]
        for month in months:
            if month not in (1, 2):
                continue
            d = date(2027, month, int(dom))
            if issued < d <= mat:
                pay = None if indexed else face * gilt_rate(title) / 200
                put(key, 'GBP', 'UK gilt', 'variable_coupon' if indexed else 'coupon',
                    d, issued, pay, note)
    key = 'h9_de_einzelaufstellung_en.xlsx'
    meta = key + '.meta.json'
    balances[key] = (DAY(json.loads(src.read(meta))['fetched']), (meta,))
    de = pd.read_excel(src.path(key), header=None)
    assert str(de.iloc[12, 8])[:10] == '2026-11-30'
    de[0] = de[0].ffill()
    for r in de.itertuples(index=False, name=None):
        if not str(r[1]).startswith('DE') or pd.isna(r[8]) or re.search('strip|inflation', r[0], re.I):
            continue
        mat, issued = DAY(str(r[4])[:10]), DAY(str(r[3])[:10])
        face = number(r[8])
        if face <= 0:
            continue
        note = 'Finanzagentur at 30 Nov 2026'
        put(key, 'EUR', 'Germany', 'bill' if 'discount' in r[0] else 'redemption',
            mat, issued, face, note)
        if mat.month not in (1, 2) or pd.isna(r[2]) or number(r[2]) <= 0:
            continue
        # Avoid extrapolating irregular first-payment accrual from a new bond.
        d = mat.replace(year=2027)
        if d <= mat and issued.year <= d.year - 2:
            put(key, 'EUR', 'Germany', 'coupon', d, issued, face * number(r[2]) / 100, note)
        elif issued < d <= mat:
            put(key, 'EUR', 'Germany', 'initial_coupon', d, issued, None, note)
    key = 'h9_fr_encours_oat.html'
    meta = key + '.meta.json'
    fetched = DAY(json.loads(src.read(meta))['fetched'])
    assert fetched == DAY('2026-11-04')
    balances[key] = fetched, (meta,)
    body = txt(src.read(key))
    oat = re.findall(r'FR[A-Z0-9]{10} OAT ([\d.]+)\s*% (\d+) (January|February) '
                     r'(\d{4}) ([\d,]+\.\d\d)', body)
    assert len(oat) == 4
    for rate, day, month, year, face in oat:
        mat = datetime.strptime(f'{day} {month} {year}', '%d %B %Y').date()
        note = 'AFT snapshot fetched 4 Nov 2026'
        put(key, 'EUR', 'France OAT', 'redemption', mat, DAY('2026-11-04'), number(face), note)
        if number(rate) > 0:
            put(key, 'EUR', 'France OAT', 'coupon', mat.replace(year=2027), DAY('2026-11-04'),
                number(face) * number(rate) / 100, note)
    for (issuer, ccy, kind, due, key, note), rows in legs.items():
        cash = sum(a for _, a in rows) if all(a is not None for _, a in rows) else None
        label = f'{issuer} {kind.replace("_", " ")}'
        basis = 'Gross schedule before later stock changes.' if cash else 'Index uplift unknown.'
        if kind == 'initial_coupon':
            basis = 'First coupon accrual period unverified.'
        row = event(f'gov_{issuer[:2]}_{kind}_{due}', kind, ccy, -1, due, max(d for d, _ in rows),
                    'by', label, src.url(key), f'{note}. {len(rows)} securities. {basis}',
                    cash, ccy, 'gross' if cash else 'none')
        if cash:
            witnessed, files = balances[key]
            row['amount_known'] = witnessed.isoformat()
            row['source'] += '|' + links(src, files)
        if issuer == 'Germany' and kind == 'coupon' and due.month == 2:
            row['note'] += ' Potentially irregular first coupon shown separately.'
        yield row


def swaps(src, gb, evidence):
    # The BoE liquidity provided to banks is a USD repo. It is distinct from a
    # Federal Reserve swap draw even when amount and maturity happen to match.
    assert 'allocated' in gb.columns[6] and '$mn' in gb.columns[6]
    terms = defaultdict(list)
    for r in gb.itertuples(index=False, name=None):
        if r[6] > 0:
            slot = r[0].date(), r[2].date(), r[3].date()
            terms[r[3].date()].append((slot, number(r[6]) * M))
    for d, rows in terms.items():
        op = max(slot[0] for slot, _ in rows)
        notices = [evidence[slot] for slot, _ in rows if slot in evidence]
        note = f'Operations through {op}. Allocated principal, no netting of rolls.'
        if op >= DAY('2014-11-05'):
            pub = op
            proof = src.url('boenotice' if pub >= DAY('2020-03-16') else 'boe14')
        else:
            pub = max((day for day, _ in notices), default=None)
            proof = links(src, (key for _, key in notices))
            if notices:
                note += f' Advance terms for {len(notices)} of {len(rows)} legs. Amount retrospective.'
        row = event(f'boe_usd_{d}', 'repo', 'GBP', -1, d, pub,
                    'by' if pub else 'unknown', 'BoE dollar repo maturity', src.url('boer'),
                    note, sum(v for _, v in rows), 'USD', 'gross', proof)
        if op < DAY('2014-11-05'):
            row['amount_known'] = ''
            row['scale_basis'] = 'none'
        yield row
    for r in list(csv.reader(io.StringIO(src.read('rbarepo').decode('utf-8-sig'))))[11:]:
        if not r or number(r[7]) == 0:
            continue
        operation, due = (datetime.strptime(r[ix], '%d-%b-%Y').date() for ix in (1, 5))
        yield event(f'rba_usd_{due}', 'repo', 'AUD', -1, due, None, 'unknown',
                    'RBA dollar repo maturity', src.url('rbarepo'),
                    f'Operation {operation}. Allotment release day unverified. Gross USD principal.',
                    number(r[7]) * BN, 'USD', 'gross', src.url('rbap'))

    currency = {'European Central Bank': 'EUR', 'Bank of England': 'GBP',
                'Swiss National Bank': 'CHF', 'Bank of Japan': 'JPY', 'Bank of Korea': 'KRW',
                'Reserve Bank of Australia': 'AUD', 'Sveriges Riksbank': 'SEK',
                'Norges Bank': 'NOK', 'Banco de Mexico': 'MXN', 'Danmarks Nationalbank': 'DKK'}
    swaps_due = defaultdict(list)
    for r in list(csv.reader(io.StringIO(src.read('fed08').decode('utf-8-sig'))))[2:]:
        if not r or not r[0]:
            continue
        mat = datetime.strptime(r[4], '%b %d %Y').date()
        swaps_due[mat, r[0]].append((number(r[5]) * M, r[2]))
    for (d, bank), rows in swaps_due.items():
        ccy = currency[bank]
        yield event(f'fed_swap_{ccy}_{d}', 'swap', ccy, -1, d, DAY('2010-12-01'),
                    'post', bank + ' returns USD to Fed', src.url('fed08'),
                    'Retrospective transaction disclosure. Trade day is not a release day. '
                    'Contracted reversal at original FX, not a new spot order.',
                    sum(v for v, _ in rows), 'USD', 'gross', src.url('feddates'))



def empty_tenders(src, gb, evidence):
    """For calendar audit, preserve even tenders that created no dollar debt."""
    australian = csv.reader(io.StringIO(src.read('rbarepo').decode('utf-8-sig')))
    tenders = []
    for r in gb.itertuples(index=False, name=None):
        if r[6]:
            assert (r[3] - r[2]).days == r[1]
            continue
        op, due = r[0].date(), r[3].date()
        note = ''
        if (r[3] - r[2]).days != r[1]:
            # Keep every operation but never repair contradictory maturities by fiat.
            note = f'Operation date only. Stated {r[1]}d from {r[2].date()} conflicts with {due}.'
            due = op
        early = evidence.get((op, r[2].date(), r[3].date())) if not note else None
        tenders.append(('GBP', op, due, 'boer', note, r[3].date(), early))
    for r in list(australian)[11:]:
        if r and number(r[7]) == 0:
            op, due = (datetime.strptime(r[ix], '%d-%b-%Y').date() for ix in (1, 5))
            tenders.append(('AUD', op, due, 'rbarepo', '', due, None))
    for ccy, op, due, key, note, published_due, early in tenders:
        explicit = ccy == 'GBP' and op >= DAY('2014-11-05')
        notice = 'boenotice' if op >= DAY('2020-03-16') else 'boe14'
        name = ('BoE' if ccy == 'GBP' else 'RBA') + ' dollar repo with zero allotment'
        published, source = early or ((op, notice) if explicit else (None, ''))
        row = event(f'empty_usd_{ccy}_{op}_{published_due}', 'repo_empty', ccy, 0, due,
                    published, 'by' if published else 'unknown', name, src.url(key),
                    note or f'Operation {op}. Contractual maturity date only. No principal due.',
                    unit='USD', when=src.url(source) if source else '')
        row.update(amount='0', usd_m='0', amount_known=str(op) if explicit else '')
        yield row


def korea(src):
    """Separate domestic BOK auction and withdrawal dates from the Fed swap leg."""
    key = 'supp_krs_0'
    body = subprocess.check_output(['pdftotext', '-layout', str(src.path(key)), '-']).decode()
    for day, label, cap in (
            ('2008-10-17', 'BOK reserve-funded USD swap facility', 10 * BN),
            ('2008-10-30', 'BOK and finance ministry announce Fed swap line', None),
            ('2008-11-27', 'BOK USD lending auctions using Fed swap proceeds', None),
            ('2008-12-12', 'BOK swap lines with China and Japan', None)):
        yield event('krw_signal_' + day, 'announcement', 'KRW', 1, DAY(day), DAY(day),
                    'exact', label, src.url(key), 'BIS WP344 Table 1. Facility announcement.',
                    cap, 'USD' if cap else '')
    for n, phrase, name in (
            (2, 'List of auctions using the Bank of Korea swap facility', 'reserve-funded swaps'),
            (3, 'List of auctions using the Bank of Korea loan facility', 'Fed-funded loans')):
        section = body.split(phrase)[1].split('Source: Bank of Korea.')[0]
        counts = [0, 0]
        stock = Decimal()
        for line in section.splitlines():
            date_match = re.search(r'\b(\d\d\.\d\d\.\d\d)\b', line)
            if not date_match:
                if 'No allocation' in line:
                    assert '1-week' in line and '0.0 bn' in line
                    empty = event('bok_empty_2008-10-28', 'bank_dollar_tender', 'KRW', 0,
                                  DAY('2008-10-28'), None, 'post', 'BOK one-week FX swap',
                                  src.url(key), 'Table 2. No allocation.', unit='USD')
                    empty.update(amount='0', usd_m='0')
                    yield empty
                continue
            d = datetime.strptime(date_match[1], '%y.%m.%d').date()
            cells = [number(v) * BN for v in re.findall(r'(\d+\.\d+) bn', line)]
            assert len(cells) in (1, 4)
            award = cells[2] if len(cells) == 4 else 0
            withdrawn = stock + award - cells[-1]
            stock = cells[-1]
            assert withdrawn >= 0
            for j, (stage, amount) in enumerate((('allocation', award), ('retirement', withdrawn))):
                if not amount:
                    continue
                counts[j] += 1
                yield event(f'bok_{n}_{stage}_{d}', 'bank_dollar_' + stage, 'KRW', 1 - 2 * j,
                            d, None, 'post', 'BOK ' + name, src.url(key),
                            f'Table {n}. Auction/withdrawal day. Gross principal from '
                            'balance identity. Separate from Fed value date.', amount, 'USD')
        assert stock == 0 and counts == ([11, 11] if n == 2 else [19, 19])


def pending_tenders(src):
    """Keep a scheduled tender's three dates distinct until an allotment exists."""
    key = 'supp_off26_0'
    text = txt(src.read(key))
    assert 'last updated 01 December 2026' in text
    day = r'(\d{1,2} \w+ 2027)'
    block = re.findall(day + r' 7 days ' + day + ' ' + day, text)
    count = 0
    for values in block:
        op, start, due = [datetime.strptime(t, '%d %B %Y').date() for t in values]
        if op > END:
            continue
        assert (due - start).days == 7 and (start - op).days == 1
        for stage, d in (('operation', op), ('settlement', start), ('maturity', due)):
            if d > END:
                continue
            count += 1
            yield event(f'boe_pending_{op}_{stage}', 'repo_scheduled', 'GBP', 0, d,
                        DAY('2026-12-01'), 'by', 'BoE USD repo ' + stage, src.url(key),
                        f'Tender {op}. Value {start}. Due {due}. Allotment pending.', unit='USD')
    assert count == 23


def ecb_usd(src):
    """Eurosystem USD tenders. An SDMX update filter supplies a dated upper bound."""
    key = 'ecbomo_hist'
    rows = list(csv.DictReader(io.StringIO(src.read(key).decode('utf-8-sig'))))
    operations = defaultdict(list)
    for row in rows:
        assert row['UNIT'] == row['CURRENCY'] == 'USD' and row['UNIT_MULT'] == '6'
        operations[row['TENDER_REF']].append(row)
    for tender, group in sorted(operations.items()):
        terms = {(x['MATURITY_DATE'], x['SETTLEMENT_DATE'], x['ALLOTTED_AMOUNT']) for x in group}
        assert len(terms) == 1
        maturity, start, allotted = terms.pop()
        first = min(x['TIME_PERIOD'] for x in group)
        witness = following(DAY(first) + timedelta(days=1), 'EUR')
        if tender == '20260109':
            # Earliest successful query demonstrating the upper bound.
            witness = DAY('2026-12-14')
        code = 'ecbpub' + witness.isoformat()
        later = list(csv.DictReader(io.StringIO(src.read(code).decode('utf-8-sig'))))
        # With updatedAfter set to the end of this day UTC the earliest
        # outstanding row has dropped out, and later rows remain. Do not use
        # the operation start as the release date.
        assert later and all(x['TENDER_REF'] != tender or x['TIME_PERIOD'] != first for x in later)
        assert any(x['TIME_PERIOD'] > first for x in later)
        yield event('ecb_usd_' + tender, 'repo', 'EUR', -1, DAY(maturity), witness,
                    'by', 'Eurosystem USD tender ' + tender, src.url(key),
                    f'Settled {start}. ECB OMO updates bound public date. Gross dollars before rolls.',
                    number(allotted) * M, 'USD', 'gross', src.url(code))


def programmes(src):
    """Daily scheduled caps. Calendar opens are tests, subsequent days evidence."""
    plans = (
        # BIS WP427 pp 3, 20. First programme halted after the September 29 auction.
        ('CLP', '2008-04-10', '2008-04-14', '2008-09-29', 5, 50, 'supp_clps_0', 'supp_clps_1'),
        ('CLP', '2011-01-03', '2011-01-05', '2011-12-16', 5, 50, 'supp_clps_0', ''),
        # BIS WP429 p11, corroborated by the 2012 Santaella presentation, slide 15.
        ('MXN', '2009-03-05', '2009-03-09', '2009-06-08', 5, 100, 'bis_mx_2', 'bis_mx_1'),
        ('MXN', '2009-05-29', '2009-06-09', '2009-09-08', 5, 50, 'bis_mx_2', ''),
        ('MXN', '2009-09-01', '2009-09-09', '2009-09-30', 5, 50, 'bis_mx_2', ''),
        # BIS WP1059 Table 7. 23 August is a Friday, outside the Mon–Thu swap offer.
        ('BRL', '2013-08-22', '2013-08-23', '2013-12-31', 4, 500, 'bis_br_1', 'bis_br_0'),
        ('BRL', '2013-12-18', '2014-01-02', '2014-06-30', 5, 200, 'bis_br_1', 'bis_br_0'),
        ('BRL', '2014-06-14', '2014-07-01', '2014-12-31', 5, 200, 'bis_br_1', ''),
    )
    mexico_m = 0
    chile_m = defaultdict(int)
    for ccy, release, first, last, days, limit, key, notice in plans:
        d = DAY(first)
        opener = True
        while d <= DAY(last):
            if d.weekday() < days and following(d, ccy) == d:
                if ccy == 'CLP':
                    label = 'Central Bank of Chile USD purchase auction'
                    detail = ('USD 8bn programme halted after 29 Sep operations.' if d.year == 2008
                              else 'USD 12bn programme. First execution 5 Jan per WP427.')
                    chile_m[d.year] += limit
                elif ccy == 'MXN':
                    label = 'Banxico USD auction without minimum price'
                    detail = 'Scheduled sale limit, no trigger.'
                    mexico_m += limit
                else:
                    label = 'BCB scheduled FX swap auction'
                    detail = 'Scheduled notional. BRL settlement. No outright dollars.'
                if first == '2014-07-01':
                    detail += ' Press date as printed in Table 7.'
                yield opener, event(f'fx_plan_{ccy}_{d}', 'intervention', ccy, -1 if ccy == 'CLP' else 1, d,
                                    DAY(release), 'exact', label, src.url(key), detail,
                                    limit * M, 'USD', 'programme' if ccy in ('MXN', 'CLP') else 'gross',
                                    src.url(notice) if notice else '')
                opener = False
            d += timedelta(days=1)
    assert dict(chile_m) == {2008: 5750, 2011: 12000}
    assert mexico_m == 10250  # independently stated total tendered, BIS WP429


def latin_schedules(src):
    """When public timing is partial, retain a dated boundary or programme excerpt."""
    # These excerpts are already in progress on the date a federal report names
    # both the daily amount and its horizon. Never infer the original launch day.
    for release, last, limit, key in (
            ('2015-04-09', '2015-06-08', 52, 'ax_mxn3_0'),
            ('2015-10-19', '2015-11-30', 200, 'ax_mxn3_1')):
        d = DAY(release)
        while d < DAY(last):
            d += timedelta(days=1)
            if following(d, 'MXN') == d:
                yield event(f'fx_plan_MXN_{d}', 'intervention', 'MXN', 1, d, DAY(release),
                            'by', 'Banxico USD auction without minimum price', src.url(key),
                            'Ongoing programme in U.S. Treasury report. Excludes conditional tranche.',
                            limit * M, 'USD', 'programme')


def policy_boundaries(src):
    yield event('fx_signal_MXN_2015-07-30', 'announcement', 'MXN', 1, DAY('2015-07-30'),
                DAY('2015-10-19'), 'post', 'Mexican FX Commission expands USD auctions',
                src.url('ax_mxn3_1'), 'New daily base size. Triggered tranche excluded.',
                200 * M, 'USD')
    yield event('fx_signal_BRL_2014-12-30', 'announcement', 'BRL', 1, DAY('2014-12-30'),
                DAY('2014-12-30'), 'by', 'BCB announces further FX swap auctions',
                links(src, ('bis_br_1', 'fxr_brl3_0')), 'WP1059 start after end in Table 7. '
                'Amount estimates differ. No schedule inferred.')
    yield event('fx_actual_CLP_2023-06-13', 'intervention', 'CLP', -1, DAY('2023-06-13'),
                DAY('2023-06-20'), 'post', 'Central Bank of Chile USD purchase auction',
                src.url('fxr_clp3_0'), 'Testimony confirms launch. Daily target, adjustable. '
                'No extrapolation across subsequent policy changes.', 40 * M, 'USD')
    for start, last in (('2008-06-24', '2008-10-06'), ('2010-03-03', '2010-06-30'),
                        ('2010-09-15', '2011-09-30'), ('2012-02-06', '')):
        key = 'fxr_cop2_0' if not last else 'supp_clps_1'
        for stage, d in (('start', start), ('end', last)):
            if d:
                yield event(f'fx_actual_COP_{d}', 'intervention', 'COP', -1, DAY(d), None,
                            'post', 'Banco de la República USD purchases ' + stage, src.url(key),
                            'Programme boundary. USD 20m target. Residual carried forward. '
                            'First public day unverified.', 20 * M, 'USD')


def announcements(src):
    # Signals and announcements with no verified advance schedule stay in the register.
    signals = (
        ('2008-09-29', 'CLP', 1, 'Chile suspends intervention programme',
         'supp_clps_0', 'Release 17:40–17:48 local time. No further purchases in this programme.'),
        ('2004-08-26', 'NOK', -1, 'Norges Bank confirms resumed daily foreign currency buys',
         'nk2004', 'Speech date. July restart reported without day or daily size.'),
        ('2023-05-09', 'NOK', -1, 'Norges Bank explains current krone sales',
         'nk2023', 'Governor testimony on petroleum conversions. No daily amount.'),
        ('2009-03-12', 'CHF', -1, 'SNB large foreign currency purchases begin',
         'bis_ssn9_1', 'Decision day in SNB retrospective. No preset size.'),
        ('2011-08-03', 'CHF', -1, 'SNB announces CHF liquidity expansion',
         'sx_snb7a_1', 'Sight deposit target. No FX amount.'),
        ('2011-08-10', 'CHF', -1, 'SNB starts FX swaps as liquidity measures expand',
         'sx_snb7a_0', 'Danthine remarks. Quarter-end stock only, no daily amount.'),
        ('2011-08-17', 'CHF', -1, 'SNB expands liquidity target again',
         'sx_snb7a_1', 'Sight deposit target across instruments. No FX amount.'),
        ('2011-09-06', 'CHF', -1, 'SNB introduces EUR floor',
         'bis_snb2011_3', 'Immediate contingent commitment. No daily purchase amount.'),
        ('2015-01-15', 'CHF', 1, 'SNB removes EUR floor',
         'bis_snb_2', 'Immediate withdrawal of commitment. No trade amount.'),
        ('2022-06-16', 'CHF', 0, 'SNB signals two-way intervention',
         'sx_snb5a_0', 'Both purchase and sale conditional on exchange rate.'),
        ('2023-06-22', 'CHF', 1, 'SNB emphasizes sales of foreign currency',
         'sx_snb6a_1', '10:00 local. Confirms focus, no daily amount.'),
        ('2023-12-14', 'CHF', -1, 'SNB ends focus on FX sales',
         'px_snb2a_0', '10:00 local. Stance only. No daily intervention size.'),
        ('2026-03-19', 'CHF', -1, 'SNB confirms greater willingness to resist appreciation',
         'px_snb3a_2', '10:00 local. Statement only. Earlier change reported in June.'),
        ('2026-06-18', 'CHF', -1, 'SNB reiterates increased willingness to intervene',
         'px_snb3a_1', '10:00 local. Reiterates change in early March. No daily intervention size.'),
        ('2026-09-24', 'CHF', 0, 'SNB retains discretion to intervene',
         'bs_snb_1', 'News conference. Direction, amount and operation date unspecified.'),
        ('2026-12-10', 'CHF', 0, 'SNB retains discretion to intervene',
         'bs_snb_0', 'News conference. Direction, amount and operation date unspecified.'),
        ('2015-03-27', 'NOK', 1, 'Norges Bank governor describes shift to buying NOK',
         'bis_norges_1', 'Speech date only. Fiscal conversions. No monthly amount in this source.'),
        ('2015-08-11', 'CNH', 0, 'PBoC revises fixing mechanism',
         'bis_pboc2_0', 'BIS Quarterly Review p7. Onshore rule, no signed transaction.'),
        ('2020-03-19', 'NOK', 1, 'Norges Bank signals possible NOK intervention',
         'bis_nk_0', 'Discretionary response. Governor reports a cumulative total only.'),
    )
    for s, ccy, sign, name, key, note in signals:
        yield event(f'fx_signal_{ccy}_{s}', 'announcement', ccy, sign, DAY(s), DAY(s),
                    'exact', name, src.url(key), note)
    yield event('imf_IDR_2006-10-12', 'imf', 'IDR', -1, DAY('2006-10-12'), DAY('2008-01-18'),
                'post', 'Indonesia clears remaining IMF debt', src.url('bis_imf_0'),
                'Governor Abdullah confirms early payment. No advance release or FX order verified.')
    yield event('imf_EUR_2015-07-20', 'imf', 'EUR', -1, DAY('2015-07-20'), None,
                'post', 'Greece clears IMF arrears', src.url('grmo0'),
                'U.S. Treasury August 2015 report. EFSM bridge. About USD 2.2bn in missed '
                'payments per report. Exact principal at clearance and conversion unknown.')
    assert 'December 13, 2005' in txt(src.read('imb'))
    yield event('imf_BRL_2005-12-13', 'imf_announcement', 'BRL', -1, DAY('2005-12-13'),
                DAY('2005-12-13'), 'by', 'Brazil announces early repayment to IMF', links(src, ('imb', 'bis_imf_3')),
                'JS-4319 public acknowledgement. BIS reports USD 15.5bn in December. '
                'Payment day and any spot execution unverified.', when=src.url('imb'))
    for s in ('2016-02-17', '2017-01-09', '2017-01-10'):
        size = 2 * BN if s.startswith('2016') else None
        note = 'BIS Papers 90. ' + ('Local banks.' if size else 'Two days combined USD 2bn only.')
        yield event(f'fx_actual_MXN_{s}', 'spot', 'MXN', 1, DAY(s), None, 'post',
                    'Banxico direct USD sale', src.url('bis_mx_0'), note, size, 'USD', 'none')


def cctv(src, public, required):
    """Cross-check manual extraction against the archived dated CCTV bulletin."""
    key = 'ccnews.zip'
    with ZipFile(src.path(key)) as z:
        text = z.read('cctv/' + public.replace('-', '') + '.csv').decode()
        for word in required:
            assert word in text, (public, word)
    return src.url(key)


def pboc(src):
    changes = (
        ('2020-10-11', '2020-10-12', 'by', -1, 'Forward FX sales reserve cut to zero',
         'Eases USD forward buying.', ['自12日起', '20%下调为0']),
        ('2021-05-31', '2021-06-15', 'by', -1, 'FX deposit reserve raised to 7%',
         'More FX cash held in reserve.', ['2021年6月15日', '5%', '7%']),
        ('2022-09-05', '2022-09-15', 'exact', 1, 'FX deposit reserve cut to 6%',
         'Releases FX liquidity.', ['今天（9月5日）', '2022年9月15日', '8%', '6%']),
    )
    for public, due, status, sign, name, note, required in changes:
        link = cctv(src, public, required)
        yield event(f'pboc_reserve_{due}', 'fx_reserve', 'CNH', sign, DAY(due), DAY(public),
                    status, 'PBoC ' + name, link,
                    f'CCTV {public}. {note} Onshore requirement, CNH response hypothesis.')
    assert '自2026年11月15日起' in src.read('cc_recent_1103').decode()
    yield event('pboc_reserve_2026-11-15', 'fx_reserve', 'CNH', -1, DAY('2026-11-15'),
                DAY('2026-11-03'), 'by', 'PBoC FX deposit reserve raised to 6%',
                src.url('cc_recent_1103'),
                'CCTV 2026-11-03. Effective Sunday. More FX held in reserve. Onshore rule.')
    bills = (
        ('2020-06-23', '2020-06-23', 10),
        ('2020-11-12', '2020-11-12', 25),
        ('2022-05-23', '2022-05-23', 25),
        ('2022-11-22', '2022-11-21', 25),
    )
    for public, due, size in bills:
        link = cctv(src, public, ['香港成功发行', f'{size * 10}亿元', '央行票据'])
        yield event(f'pboc_bill_{due}', 'offshore_bill', 'CNH', 1, DAY(due), DAY(public),
                    'by' if public == due else 'post', 'PBoC bills sold in Hong Kong', link,
                    f'CCTV {public}. Gross RMB issuance, no net drain or spot order inferred.',
                    size * BN, 'CNH', 'gross')


def spot(src):
    # MOF releases trade detail after the quarter ends. Keep the operation day
    # but do not pass it as a public schedule. Pair is needed on dual-currency days.
    witness = {}
    for key in ('jfx20242', 'jfx20243', 'jfx20262', 'jfx20263'):
        body = txt(src.read(key)).split('X Post')[-1]
        match = re.search(r'(\w+ \d+, \d{4}) Ministry of Finance', body)
        witness[key[3:]] = (datetime.strptime(match[1], '%B %d, %Y').date(), key)
    rows = csv.reader(io.StringIO(src.read('jfx').decode('cp932')))
    year = month = None
    for r in rows:
        if len(r) < 9 or not r[5].isdigit():
            continue
        if r[3]:
            year = int(r[3])
        if r[4]:
            month = datetime.strptime(r[4], '%b').month
        d = date(year, month, int(r[5]))
        if d < START:
            continue
        usd = 'US dollar' in r[8]
        assert (usd or 'Euro' in r[8]) and 'Japanese yen' in r[8]
        counter = 'USD' if usd else 'EUR'
        sign = 1 if 'yen (bought)' in r[8] else -1
        assert sign == 1 or 'yen (sold)' in r[8]
        pub, proof = witness.get(f'{year}{1 + (month - 1) // 3}', (None, ''))
        yield event(f'fx_actual_JPY_{counter}_{d}', 'spot', 'JPY', sign, d, pub, 'post',
                    'Japan MOF intervention vs ' + counter, src.url('jfx'),
                    'Actual trade, disclosed retrospectively. No verified advance programme.',
                    number(r[6]) * 100 * M, 'JPY', 'none', src.url(proof) if proof else '')
    sheets = pd.read_excel(src.path('rbafx'), sheet_name=None, header=None)
    assert 'Australian dollar purchases' in sheets['Notes'].iloc[4, 0]
    for d, v in sheets['Data'].iloc[11:].itertuples(index=False, name=None):
        if d.date() >= START and v:
            yield event(f'fx_actual_AUD_{d.date()}', 'spot', 'AUD', 1 if v < 0 else -1,
                        d.date(), None, 'post', 'RBA intervention', src.url('rbafx'),
                        'Table A5 reconstructed trades. Annual release after annual report.',
                        abs(number(v)) * M, 'AUD', 'none')


def jgb_turnover(src):
    """Use each edition's own JSDA vintage and the English page metadata date."""
    b = io.StringIO(newline='')
    w = csv.writer(b, lineterminator='\n')
    w.writerow(('fiscal_year', 'known_date', 'knowledge', 'sessions', 'total_jpy_tn',
                'super_long_jpy_tn', 'long_jpy_tn', 'medium_jpy_tn', 'short_jpy_tn',
                'total_daily_jpy', 'ex_short_daily_jpy', 'long_daily_jpy',
                'source', 'known_source'))
    for y in range(2021, 2027):
        index = f'jdmr{y}'
        pdf = {2025: 'jdmr2025_3-3', 2026: 'jvol3-2'}.get(y, index + '_3-2')
        page = src.read(index).decode(errors='replace')
        release = re.search(r'<meta name="date" content="([0-9-]+)"', page)[1]
        assert src.url(pdf).split('/')[-1] in page
        text = subprocess.check_output(['pdftotext', '-layout', str(src.path(pdf)), '-']).decode()
        text = text.split('Trading Volume of Yen Bonds')[-1].split('Gensaki')[0]
        year = y - 1
        match = re.search(fr'FY{year}\s+[\d,.]+' + 5 * r'\s+([\d,.]+)', text)
        total, verylong, long, medium, short = (number(x) for x in match.groups())
        assert abs(total - verylong - long - medium - short) <= Decimal('0.2')
        n = CALS['JPY'].businessDaysBetween(ql.Date(1, 4, year), ql.Date(1, 4, y), True, False)
        daily = [printed(v * 10 ** 12 / n) for v in (total, total - short, long)]
        w.writerow((year, release, 'by', n, total, verylong, long, medium, short, *daily,
                    src.url(pdf), src.url(index)))
    return b.getvalue()


def collect(src):
    if __package__:
        from . import official_sov, official_boe
    else:
        import official_sov
        import official_boe
    rows = list(debt(src, 'USD')) + list(debt(src, 'JPY')) + list(european_debt(src))
    rows += list(official_sov.extra_cash(src))
    gb = pd.read_excel(src.path('boer'), header=1)
    early, changed = official_boe.audit(src, gb)
    rows += changed + list(swaps(src, gb, early)) + list(ecb_usd(src)) + list(announcements(src))
    rows += list(policy_boundaries(src))
    rows += list(pboc(src)) + list(spot(src)) + list(pending_tenders(src)) + list(korea(src))
    schedule = list(latin_schedules(src))
    for first, r in programmes(src):
        schedule.append(r)
        if first:
            rows.append(r)
    assert len({r['event_id'] for r in rows}) == len(rows)
    return {'official.csv': render(rows), 'official_schedule.csv': render(schedule),
            'official_jgb_turnover.csv': jgb_turnover(src),
            'official_empty_tenders.csv': render(empty_tenders(src, gb, early))}


def cli(build, manifest):
    parser = argparse.ArgumentParser()
    parser.add_argument('cache', type=Path, help='External directory of dated public source files')
    parser.add_argument('--fetch', action='store_true', help='Try to fetch missing public inputs')
    parser.add_argument('--check', action='store_true', help='Verify instead of overwriting')
    args = parser.parse_args()
    src = Sources(args.cache, manifest, args.fetch)
    for k in src.manifest:
        src.path(k)
    generated = build(src)
    for name, data in generated.items():
        p = HERE / name
        if args.check:
            assert p.read_text(encoding='utf-8') == data, f'Difference in {name}'
        else:
            p.write_text(data, encoding='utf-8')


if __name__ == '__main__':
    cli(collect, 'official_sources.csv')
