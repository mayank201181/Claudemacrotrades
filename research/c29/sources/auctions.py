"""C29 dated sovereign supply and issuer repurchases.

This collector reads contract, schedule and allotment fields only. It never
screens rows on a market move. See auctions.md for evidence and omissions.
"""
from __future__ import annotations

import calendar
import csv
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
import html
import io
import json
import re
import subprocess
from urllib.parse import urljoin
import xml.etree.ElementTree as ET

import pandas as pd

if __package__:
    from . import official as of
else:
    import official as of

ASOF, START, END, NEXT = of.ASOF, of.START, of.END, of.NEXT
DAY, BN, M, number = of.DAY, of.BN, of.M, of.number
FIELDS = of.FIELDS + ['asset_class', 'market']


def record(key, kind, ccy, market, day, public, status, label, source, note,
           amount=None, amount_known=None, known_source='', basis='gross'):
    """The time the date was known can differ from the time the amount was known."""
    sign = 1 if kind.startswith('buyback') else -1
    r = of.event(key, kind, ccy, sign, day, public, status, label, source, note, amount,
                 ccy, basis if amount and amount_known else 'none', known_source)
    if amount_known:
        assert amount and amount_known <= ASOF
    r.update(family='bonds', asset_class='government_bonds', market=market,
             kind='bond_' + kind, amount_known=amount_known.isoformat() if amount_known else '')
    return r


@dataclass(frozen=True)
class Calendar:
    """Announcement of a calendar day. Calendar revisions need independent dates."""
    key: str
    public: date
    day: date
    issue: date
    market: str
    maturity: date | None = None
    announcement: date | None = None
    amount: Decimal | None = None


def quarter_documents(src):
    """Published text, date and XML. Headers are verified against the QRA press date."""
    for y in range(2000, 2027):
        for quarter in range(1, 5):
            tag = f'{y}q{quarter}'
            key = 'qra' + tag
            content = src.read(key).split(b'<article')[-1].split(b'</article>')[0]
            body = of.txt(b'<article' + content)
            pub = datetime.strptime(re.match(r'^\w+ \d+, \d+', body)[0], '%B %d, %Y').date()
            assert pub.year == y
            yield tag, pub, body


def ust_term(text, tips, frn):
    m = re.match(r'(\d+)[ -]([YWD])', text, re.I)
    return 'US' + m[1] + m[2].upper() + ('_TIPS' if tips else '_FRN' if frn else '')


def ust_calendar(src, releases):
    """Full calendars repeat in consecutive quarters. The earliest exact match wins."""
    for tag, pub, _ in releases:
        if tag < '2020q2':
            continue
        key = 'usta' + tag
        doc = ET.fromstring(src.read(key))
        assert DAY(doc.findtext('StartDate')) == pub
        for node in doc.findall('AuctionCalendarDate'):
            x = {a.tag: a.text for a in node}
            if 'HolidayDate' in x:
                continue
            a, i = DAY(x['AuctionDate']), DAY(x['SettlementDate'])
            if a > END:
                continue
            m = DAY(x['MaturityDate']) if x.get('MaturityDate') else None
            market = ust_term(x['SecurityTermWeekYear'], x['TIPS'] == 'Y', x['FloatingRate'] == 'Y')
            yield Calendar(key, pub, a, i, market, m, DAY(x['AnnouncementDate']))


def ust_qra_dates(releases):
    """Match printed short-to-long refunding auction dates to observed issue dates.

    Before 2020 Q2 full machine-readable schedules are missing. Each observed
    auction still has to agree with the tenor-specific date in the statement.
    """
    dates = {}
    for tag, public, body in releases:
        if tag > '2020q1':
            break
        year, quarter = int(tag[:4]), int(tag[-1])
        month = 3 * quarter - 1
        name = calendar.month_name[month]
        if tag == '2001q1':
            assert 'February 6, 7, and 8, respectively' in body
            days = [6, 7, 8]
        else:
            pattern = (r'(?:Mon|Tues|Wednes|Thurs|Fri)day\s*,?\s*' + name +
                       r'\s*(\d{1,2})(?!\d)')
            sequence = [int(d) for d in re.findall(pattern, body)]
            days = list(dict.fromkeys(d for d in sequence if 4 <= d < 15))
        if tag <= '2001q3':
            years = (5, 10) if quarter % 2 == 0 else (5, 10, 30)
        elif tag < '2003q2':
            years = (5, 10)
        elif tag < '2006q1':
            years = (3, 5, 10)
        elif tag in ('2006q2', '2006q4'):
            years = (3, 10)
        elif '2007q3' <= tag < '2008q4':
            years = (10, 30)
        else:
            years = (3, 10, 30)
        # In 2003 Q3/4 a subsequent reference to another weekday is outside
        # the respective auction list. Dates follow the order in each release.
        days = days[:len(years)]
        assert len(days) == len(years) and days == sorted(days), (tag, days)
        for term, day in zip(years, days):
            dates[date(year, month, day), f'US{term}Y'] = ('qra' + tag, public)
    return dates


def latest_offers(releases):
    """Published *anticipated* sizes for the Nov 2026–Jan 2027 refunding quarter."""
    tag, pub, body = releases[-1]
    assert tag == '2026q4' and pub == DAY('2026-11-04')
    terms = ('US2Y', 'US3Y', 'US5Y', 'US7Y', 'US10Y', 'US20Y', 'US30Y', 'US2Y_FRN')
    assert '2-Year 3-Year 5-Year 7-Year 10-Year 20-Year 30-Year FRN' in body
    sizes = {}
    for label, ym in (('Nov-26', '2026-11'), ('Dec-26', '2026-12'), ('Jan-27', '2027-01')):
        vals = re.search(label + 8 * r' (\d+)', body).groups()
        for market, size in zip(terms, vals):
            sizes[ym, market] = number(size) * BN
    for month, ym, market in (('November', '2026-11', 'US10Y_TIPS'),
                               ('December', '2026-12', 'US5Y_TIPS'),
                               ('January', '2027-01', 'US10Y_TIPS')):
        size = re.search(month + r' \d+-year TIPS [\w ]+? auction size at \$(\d+) billion', body)
        sizes[ym, market] = number(size[1]) * BN
    return pub, sizes


@dataclass
class Tender:
    market: str
    code: str
    day: date | None
    issue: date | None
    mat: date | None
    key: str
    public: date | None = None
    offer: Decimal | None = None
    par: Decimal | None = None
    par_source: str = ''
    schedule_only: bool = False


def ust_recent(src):
    """Use issue CUSIP and settlement as key, never an auction rank or yield."""
    recent = {}
    for n in (0, 3, 5, 7, 10, 11, 12, 13, 15, 17, 19, 21, 23, 25, 27, 29):
        key = 'auc_' + str(n)
        for x in json.loads(src.read(key)):
            a, i, m, p = [DAY(x[s][:10]) for s in ('competitiveAuctionCloseDate', 'issueDate',
                                                    'maturityDate', 'announcementDate')]
            if a < DAY('2026-10-01'):
                continue
            assert p <= a <= ASOF and DAY(x['updatedTimestamp'][:10]) <= ASOF
            field = 'securityTerm' if x['securityType'] == 'Bill' else 'originalSecurityTerm'
            market = ust_term(x[field], x['inflationProtected'] == 'Yes', x['floatingRate'] == 'Yes')
            par = None
            if x['totalParAwardedInsideOfOfferingAmount']:
                par = sum(number(x['totalParAwarded' + loc + 'OfOfferingAmount'])
                          for loc in ('Inside', 'Outside'))
            slot = (x['cusip'], i)
            r = Tender(market, x['cusip'], a, i, m, key, p, number(x['offeringAmount']), par, key)
            if slot in recent:
                prev = recent[slot]
                assert (a, i, m, p, r.offer) == (prev.day, prev.issue, prev.mat, prev.public, prev.offer)
                if prev.par:
                    assert not par or prev.par == par
                    continue
            recent[slot] = r
    return recent


def ust_actual(src):
    """Resolve reported sale and payment dates using Treasury security identifiers."""
    tenders = {}
    for rec in of.auction_issues(src):
        if rec.term == 'CASH':
            market = 'US' + str((rec.maturity - rec.issue).days) + 'D'
        else:
            market = ust_term(rec.term, rec.form == 'linked', rec.form == 'floating')
        row = Tender(market, rec.security, None, rec.issue, rec.maturity,
                     rec.key, par=rec.par, par_source=rec.key)
        assert (row.code, row.issue) not in tenders
        tenders[row.code, row.issue] = row

    # FiscalData auction dates. Term on reopened bills is the original term
    # in this mirror. Use the actual offered term in the issuer table above.
    cols = 'auction_date issue_date maturity_date cusip amount_offered'.split()
    key = 'h3_auctions.parquet'
    for auction, issue, mat, code, offer in pd.read_parquet(
            src.path(key), columns=cols).itertuples(index=False, name=None):
        r = tenders[code, issue.date()]
        assert r.mat == mat.date() and r.day is None
        r.day, r.offer, r.key = auction.date(), number(offer), key

    for x in json.loads(src.read('h7_tips'))['data']:
        if DAY(x['auction_date']) < START:
            continue
        r = tenders[x['cusip'], DAY(x['issue_date'])]
        assert r.market.endswith('_TIPS') and r.mat == DAY(x['maturity_date'])
        a = DAY(x['auction_date'])
        if r.day is None:
            r.day, r.key = a, 'h7_tips'
        else:
            assert r.day == a

    for slot, recent in ust_recent(src).items():
        if slot in tenders:
            r = tenders[slot]
            assert (r.mat, r.market) == (recent.mat, recent.market)
            assert not r.day or r.day == recent.day
            if not recent.par:
                recent.par, recent.par_source = r.par, r.par_source
        tenders[slot] = recent

    # A second public archive is used for the auction date alone. Before the
    # FiscalData extract begins, assign the issue leg only on a unique match
    # of offered tenor and settlement interval. Ambiguous records stay split.
    key = 'tony_treasury_auction_history_cache.json'
    reported = {(r.day, r.market) for r in tenders.values() if r.day}
    missing = defaultdict(list)
    for r in tenders.values():
        if not r.day:
            missing[r.market].append(r)
    separate = []
    for name, history in json.loads(src.read(key)).items():
        market = ust_term(name, False, False)
        for entry in history:
            d = DAY(entry[0])
            if d < START or d > ASOF or (d, market) in reported:
                continue
            after = [r for r in missing[market] if r.day is None and
                     0 <= (r.issue - d).days <= (6 if market.endswith('W') else 16)]
            if len(after) == 1:
                after[0].day, after[0].key = d, key
            elif market.endswith('W') and d < DAY('2001-07-31'):
                # The older issuer workbook starts in August 2001. Later
                # unmatched tenor aliases in the secondary series can refer to
                # the same CUSIP and auction as a Treasury reopening.
                separate.append(Tender(market, '', d, None, None, key))
            reported.add((d, market))
    return list(tenders.values()) + separate


def us_sales(src, releases):
    tenders = ust_actual(src)
    early = ust_qra_dates(releases)
    quarter, sizes = latest_offers(releases)
    plans = defaultdict(list)
    for item in ust_calendar(src, releases):
        if item.market != 'US0W':
            plans[item.day, item.issue, item.market].append(item)
    for (d, m), (key, _) in early.items():
        matches = [r for r in tenders if r.issue and r.market == m and r.issue.year == d.year
                   and r.issue.month == d.month and 15 <= r.issue.day <= 18]
        assert len(matches) == 1
        r = matches[0]
        if d != r.day:
            # The refunding statement resolves pre-2008 reopenings whose term
            # aliases in the secondary series refer to a different new issue.
            assert d < DAY('2008-04-01')
            r.day, r.key = d, key
    for r in tenders:
        if r.day or not r.issue:
            continue
        candidates = [p for (_, i, m), p in plans.items() if r.market == m and i == r.issue]
        if len(candidates) == 1:
            item = candidates[0][-1]
            assert item.maturity in (None, r.mat)
            r.day, r.key, r.schedule_only = item.day, item.key, True

    # Use the latest vintage for still pending auctions and settlements. The
    # observation date is the earliest vintage that lists the same pair.
    covered = {(r.day, r.issue, r.market) for r in tenders}
    for slot, versions in plans.items():
        item = versions[-1]
        if item.key == 'usta2026q4' and item.issue >= NEXT and slot not in covered:
            tenders.append(Tender(item.market, '', item.day, item.issue, item.maturity,
                                  item.key, schedule_only=True))

    for r in tenders:
        release = early.get((r.day, r.market))
        versions = plans.get((r.day, r.issue, r.market), [])
        proof = ''
        public = None
        status = 'unknown'
        if versions:
            plan = versions[0]
            proof = of.links(src, (plan.key, 'qra' + plan.key[4:]))
            public, status = plan.public, 'by'
        elif release:
            proof = src.url(release[0])
            public, status = release[1], 'exact'
        elif r.public:
            public, status = r.public, 'exact'
            proof = src.url(r.key)
        base = r.code or (str(r.mat) if r.mat else 'date')
        label = 'US Treasury ' + r.market[2:].replace('_', ' ') + (' ' + r.code if r.code else '')
        if r.mat:
            label += ' due ' + r.mat.isoformat()
        for stage, day in (('auction', r.day), ('settlement', r.issue)):
            if not day or day > END:
                continue
            award = stage == 'settlement'
            pub, how = public, status
            sources = [r.key, r.par_source]
            if award and not pub and r.day:
                pub, how = r.day, 'by'
            if award and r.par:
                value, known = r.par, r.day
                note = 'Allotted face, may include official take-up. No cash-price adjustment.'
            elif r.offer:
                value, known = r.offer, r.public or r.day
                note = 'Gross offer. Auction award can differ.'
            else:
                value = known = None
                note = 'No separate offer verified.'
            if r.schedule_only:
                note = 'Scheduled dates. '
                if r.par and award:
                    note += 'Issuer par published later. Auction date from calendar only.'
                    known = None
                else:
                    value = sizes.get((r.day.isoformat()[:7], r.market))
                    if value:
                        sources.append('qra2026q4')
                        known = quarter
                        note += 'QRA anticipated offer. Award can differ.'
                    else:
                        note += 'No amount in tentative calendar.'
            if not pub:
                note += ' Release day unknown.'
            key = f'us_{stage}_{r.market}_{base}_{day}'
            yield record(key, stage, 'USD', r.market, day, pub, how, label, of.links(src, sources),
                         note, value, known, proof, 'estimate' if r.schedule_only else 'gross')


def us_buybacks(src, releases):
    """Distinguish caps offered in advance and principal accepted for settlement."""
    plans = {}
    for tag, pub, _ in releases:
        if tag < '2024q2':
            continue
        key = 'usbuy' + tag
        for node in ET.fromstring(src.read(key)).findall('BuybackCalendarDate'):
            x = {a.tag: a.text for a in node}
            d, i = DAY(x['OperationDate']), DAY(x['SettlementDate'])
            assert d not in plans and pub <= d <= i
            plans[d] = (key, pub, i, x['PurchaseBucketName'], number(x['MaximumPurchaseAmountDollars']))
    columns = ['operation_date', 'settlement_date', 'operation_type', 'security_class',
               'class_assumed', 'maturity_bucket', 'par_accepted', 'max_par_amt_redeemed']
    raw = pd.read_parquet(src.path('h3_buys'), columns=columns)
    # Two copies of 21 August 2024, one before and one after the results.
    assert raw.operation_date.duplicated().sum() == 1
    actual = {}
    for d, i, _, security, assumed, bucket, paid, limit in raw.itertuples(index=False, name=None):
        day = d.date()
        if day in actual and pd.isna(paid):
            continue
        name = '' if assumed else ('TIPS ' if security == 'TIPS' else 'Nominal Coupons ') + bucket
        actual[day] = (i.date(), name, None if pd.isna(paid) else number(paid),
                       None if pd.isna(limit) else number(limit))
    last = max(actual)
    for day in sorted(set(plans) | set(actual)):
        p = plans.get(day)
        if day not in actual and day <= last:
            # Pending calendar moved or superseded. Both records retained in
            # auctions_revisions.csv, with only the reported date in the ledger.
            continue
        links = []
        proof = ''
        if day in actual:
            issue, name, cash, cap = actual[day]
            links.append('h3_buys')
            if p:
                assert p[2] == issue and p[3] == name
        else:
            _, _, issue, name, cap = p
            cash = None
        if p:
            witness, release = p[:2]
            proof = src.url('qra' + witness[5:])
            links.append(witness)
        else:
            release = None
        market = 'USBB' + re.sub(r'[^0-9A-Za-z]', '_', name.replace('Nominal Coupons ', ''))
        label = ('Treasury buyback ' + name).strip()
        for stage, d in (('buyback', day), ('buyback_settlement', issue)):
            public = release
            if stage == 'buyback_settlement' and not public:
                public = day
            known = release
            value = cap
            note = 'Maximum purchase amount. Allocation may differ.'
            if p and day in actual and p[4] != cap:
                assert DAY('2026-09-09') <= day <= DAY('2026-11-04') and cap == 6 * BN
                links.append('buyupd')
                known = day
                note = 'Revised maximum. Original refunding cap was lower.'
            if stage == 'buyback_settlement' and day in actual:
                value, known = cash, day
                note = 'Accepted principal, excludes accrued interest.'
                if cash == 0:
                    # Zero is a reported outcome. Keep the date even though
                    # there is no positive principal to size or sign.
                    note = 'Zero accepted. No principal changed hands.'
                    value = known = None
                elif cash is None:
                    note = 'Settlement scheduled. No award verified.'
            elif day not in actual:
                note = 'Tentative maximum purchase amount. No allocation assumed.'
            if not value:
                known = None
            status = 'by' if public else 'unknown'
            row = record(f'us_{stage}_{d}_{day}', stage, 'USD', market, d, public, status,
                         label, of.links(src, links), note, value, known, proof)
            if cash == 0 and stage == 'buyback_settlement':
                row.update(sign=0, amount='0', usd_m='0', amount_known=day.isoformat())
            yield row


def jp_xls(src):
    """Official results. Keep offered par separate from accepted tranches."""
    offers = {}
    for sheet, frame in pd.read_excel(src.path('jc'), sheet_name=None, header=None).items():
        series = sheet.strip()
        col = next(j for j, v in frame.iloc[3].items() if str(v).strip() == 'Offering Amount')
        assert '100 million yen' in frame.iloc[4, col]
        for r in frame.iloc[5:].itertuples(index=False, name=None):
            d = r[2 if series == 'TB' else 1]
            if not isinstance(d, datetime) or d.date() < START:
                continue
            term = ''
            if series == 'TB':
                term = re.search(r'(\d+)-(month|year)', r[1])[0]
            offers[series, d.date()] = (number(r[col]) * 100 * M, term)
    for series, n, day, issue in of.japan_allotments(src):
        if day < START:
            continue
        offer, term = offers.get((series, day), (None, ''))
        if issue.form == 'bill' and series != '割3年':
            name = term or series
            market = jp_market('Treasury Discount Bills (' + name + ')')
        else:
            market = 'JP' + re.search(r'\d+', series)[0] + 'Y'
            if series.startswith('GX'):
                market += '_GX'
            elif '物価' in series:
                market += '_IL'
            elif '変動' in series:
                market += '_FRN'
            elif series == '割3年':
                market += '_DISCOUNT'
        yield Tender(market, str(n), day, issue.issue, issue.maturity, issue.key,
                     offer=offer, par=issue.par, par_source=issue.key)
    frame = pd.read_excel(src.path('jq'), header=None)
    assert 'Bids Accepted (billion yen)' in frame.iloc[1, 3]
    for a, i, _, par in frame.iloc[2:-1, :4].itertuples(index=False, name=None):
        d, issue = of.asdate(a), of.asdate(i)
        assert d < issue
        yield Tender('JPLE', '', d, issue, None, 'jq', par=number(par) * BN, par_source='jq')


def jp_market(name):
    name = name.lower()
    if 'liquidity' in name:
        band = re.search(r'([\d.]+)-([\d.]+) years', name)
        return 'JPLE_' + band[1].replace('.', 'p') + '_' + band[2].replace('.', 'p') + 'Y'
    term = re.search(r'(\d+)-(year|month)', name)
    if 'discount' in name:
        return 'JPTB' + term[1] + ('Y' if term[2] == 'year' else 'M')
    suffix = '_GX' if 'climate' in name else '_IL' if 'inflation' in name else ''
    return 'JP' + term[1] + 'Y' + suffix


def upper_date(value):
    """English calendar cells, including irregular non-breaking spaces."""
    match = re.search(r'([A-Za-z]{3})[a-z]*\s*\.?\s*(\d{1,2})\s*,\s*(20\d\d)', value)
    return date(int(match[3]), datetime.strptime(match[1], '%b').month, int(match[2]))


def jp_calendar(src):
    """Yield row-level notice and result links, even for unpriced plans."""
    for year in range(2023, 2028):
        for month in range(1, 13):
            if date(year, month, 1) > END:
                break
            key = f'jcal{year % 100:02}{month:02}'
            page = src.read(key).decode(errors='replace')
            posted = DAY(re.search(r'<meta name="date" content="([0-9-]+)"', page)[1])
            for line in re.findall(r'<tr\b[^>]*>(.*?)</tr>', page, re.I | re.S):
                if 'Detail' not in line:
                    continue
                cells = [of.txt(x.encode()) for x in re.findall(
                    r'<t[dh]\b[^>]*>(.*?)</t[dh]>', line, re.I | re.S)]
                d = upper_date(cells[0])
                title = cells[1]
                market = jp_market(title)
                n = re.search(r'\((\d+)\)', title)
                urls = [urljoin(src.url(key), url) for url in re.findall(r'href="([^"]*)"', line)]
                notice = next((u for u in urls if re.search(r'/auct20', u)), '')
                result = [u for u in urls if '/eresul20' in u]
                if market.startswith('JPLE'):
                    result = result[:1]  # second page lists reopened issues
                yield d, market, n[1] if n else '', key, posted, notice, result


def jp_timing(src, notice):
    """Parse the written release date and stated offer, not the calendar filename."""
    t = of.txt(src.read(notice))
    t = t[t.rfind('Provisional Translation'):]
    public = upper_date(t)
    sale = upper_date(t.split('Auction Date')[-1])
    issue = upper_date(t.split('Issue Date')[-1])
    amount = re.search(r'Offering Amount[\s:]*?(?:About\s*)?([\d,.]+)\s*billion yen', t, re.I)
    offer = number(amount[1]) * BN if amount else None
    mat = upper_date(t.split('Maturity Date')[-1]) if 'Maturity Date' in t else None
    assert public <= sale <= issue
    return public, sale, issue, mat, offer


def jp_late_par(src, key, day, market):
    """Late-2026 results before they reach the rolling workbook."""
    body = src.read(key).decode(errors='replace')
    for line in re.findall(r'<tr\b[^>]*>(.*?)</tr>', body, re.I | re.S):
        fields = [of.txt(x.encode()) for x in re.findall(
            r'<t[dh]\b[^>]*>(.*?)</t[dh]>', line, re.I | re.S)]
        a = next((i for i, v in enumerate(fields) if re.fullmatch(r'\d+/\d+/\d{4}', v)), None)
        if a is None or of.asdate(fields[a]) != day:
            continue
        issue = of.asdate(fields[a + 1])
        if market.startswith('JPLE'):
            values = [fields[a + 3]]
        elif market.startswith('JPTB'):
            values = [fields[a + 4], fields[-1]]
        elif market.endswith(('_GX', '_IL')):
            values = [fields[a + 5]]
        else:
            values = [fields[a + 5]] + fields[a + 11:]
        par = sum(number(v) for v in values if v not in ('', '-', '－', '―')) * BN
        assert par > 0
        return issue, par
    raise ValueError((key, day, market))


def jp_future(src):
    """Read the revised FY2026 plan alongside the 24 December quarterly releases."""
    plan = of.txt(src.read('jnewplan'))
    assert 'December 25, 2026' in plan and 'second supplementary budget' in plan
    pdf = subprocess_text(src, 'jpc26rev')
    assert '2nd Supplementary Budget' in pdf
    sizes = {}
    for year in (40, 30, 20, 10, 5):
        size = re.search(fr'\b{year}-Year ([\d.]+) × \d+ times [\d.]+ ([\d.]+) ×', pdf)
        assert size[1] == size[2]
        sizes[f'JP{year}Y'] = number(size[2]) * 1000 * BN
    # Ten FY2026 issues at 2.8tn through January settlement leave February
    # and March as the two 2.6tn issues in the revised plan.
    assert '2.8 10 2-Year 2.8 × 12 times 33.6 × times 33.2 -0.4 2.6 2' in pdf
    sizes['JP2Y'] = number('2.6') * 1000 * BN
    assert '10Y ） 0.25 2' in pdf and '10-Year Japan Climate Transition Bonds will be issued' in pdf
    sizes['JP10Y_GX'] = 250 * BN
    inflation = of.txt(src.read('jil'))
    assert 'December 24, 2026' in inflation and 'February 2027 will be about 250 billion' in inflation
    sizes['JP10Y_IL'] = 250 * BN
    amounts = of.txt(src.read('jliquidity'))
    assert 'December 24, 2026' in amounts
    for band, cap in (('1-5', 700), ('5-11', 500), ('11-39', 250)):
        assert re.search(f'maturities of {band} years.*?Approximately {cap} billion', amounts)
        sizes['JPLE_' + band.replace('-', '_') + 'Y'] = cap * BN
    return sizes


def subprocess_text(src, key):
    data = subprocess.check_output(['pdftotext', '-layout', str(src.path(key)), '-'])
    return ' '.join(data.decode().split())


def jp_news_days(src):
    """Only a published, dated bulletin can bring an auction's public day forward."""
    first = {}
    for year in range(2023, 2027):
        press = f'jnews{year}'
        body = src.read(press).decode(errors='replace')
        for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>', body, re.I | re.S):
            link = re.search(r'newsletter/jgb(20\d\d)_(\d\d)e\.pdf', tr)
            if not link:
                continue
            release = upper_date(of.txt(tr.encode()))
            pdf = 'jnl' + link[1] + link[2]
            raw = subprocess.check_output(['pdftotext', '-layout', str(src.path(pdf)), '-'])
            # Limit to the auction calendar page. Require a date and tenor
            # in the same row. Multi-line labels revert to the written notice.
            pages = [p for p in raw.decode().split('\f') if re.search(
                r'(?:Primary Market|Market).*?Auction Calendar\s*\n', p, re.I)]
            for page in pages:
                for m in re.finditer(r'(?<![\d/])(\d{1,2})/(\d{1,2})(?:\([A-Za-z]{3}\))?[ \t]+'
                                     r'(\d{1,2}-year\b|T-Bills? \(\d+-(?:month|year)\))',
                                     page, re.I):
                    month, dom = int(m[1]), int(m[2])
                    issued_month = int(link[2])
                    if month not in (issued_month % 12 + 1, (issued_month + 1) % 12 + 1):
                        continue
                    d = date(int(link[1]) + int(month < issued_month), month, dom)
                    market = jp_market(m[3].replace('T-Bills', 'Treasury Discount Bills')
                                        .replace('T-Bill', 'Treasury Discount Bill'))
                    if not release < d or (d - release).days > 100:
                        continue
                    if (d, market) not in first or first[d, market][0] > release:
                        first[d, market] = release, pdf, press
    return first


def jp_offers(src):
    """Reconcile primary notices and workbook results against monthly calendars."""
    tender = {(r.day, r.market, r.code): r for r in jp_xls(src)}
    newsletters = jp_news_days(src)
    sizes = jp_future(src)
    evidence = {}
    for d, m, n, key, posted, u, results in jp_calendar(src):
        if d == DAY('2023-01-10') and n == '1131':
            # The next calendar entry explicitly replaces this date.
            continue
        slot = (d, 'JPLE' if m.startswith('JPLE') else m, n)
        if d > ASOF:
            assert not u and not results and posted <= ASOF
            if m.startswith('JPTB'):
                issue = None
            elif m == 'JP2Y':
                issue = of.following(date(d.year + d.month // 12, d.month % 12 + 1, 1), 'JPY')
            else:
                issue = of.following(d + timedelta(days=1), 'JPY')
            amount_known = proof = None
            if m.startswith('JPLE') or m == 'JP10Y_IL':
                amount_known = DAY('2026-12-24')
                proof = ('jliquidity' if m.startswith('JPLE') else 'jil',)
            elif m in sizes:
                amount_known, proof = DAY('2026-12-25'), ('jnewplan', 'jpc26rev')
            r = Tender(m, '', d, issue, None, key, posted, sizes.get(m), schedule_only=True)
            tender[slot] = r
            evidence[slot] = (key, proof or (), amount_known)
        else:
            name = u.split('/')[-1].split('.')[0]
            notice = 'jmfn_' + ('TB_' if '/etbillauct/' in u else 'JGB_') + name
            assert src.url(notice) == u
            p, sale, issue, mat, offered = jp_timing(src, notice)
            assert sale == d
            if d >= DAY('2026-11-01'):
                result = f'jlate_{m}_{d}'
                assert src.url(result) == results[-1]
                actual_day, par = jp_late_par(src, result, d, m)
                assert actual_day == issue
                if slot in tender:
                    assert par == tender[slot].par
                tender[slot] = Tender(m, n, d, issue, mat, result, par=par, par_source=result)
            r = tender[slot]
            assert r.issue == issue and r.mat == mat
            if r.offer and offered:
                assert r.offer == offered
            r.market, r.public = m, p
            r.offer = offered if offered else r.offer
            evidence[slot] = key, (notice,), p if offered else d

    # Check the year-to-date ten auctions used in the residual 2y calculation.
    ytd = [r for r in tender.values() if r.market == 'JP2Y' and r.issue and
           DAY('2026-04-01') <= r.issue < DAY('2027-02-01')]
    assert len(ytd) == 10 and all(r.offer == 2800 * BN for r in ytd)
    for slot, r in tender.items():
        m, d, i = r.market, r.day, r.issue
        cal, extras, amount_date = evidence.get(slot, ('', (), d))
        if m.startswith('JPLE'):
            label = 'Japan liquidity enhancement ' + m[5:].replace('_', ' ').replace('p', '.')
        elif m.startswith('JPTB'):
            label = 'Japan T-bill ' + m[4:]
        else:
            label = 'Japan JGB ' + m[2:].replace('_', ' ')
        if r.code:
            label += ' #' + r.code
        if r.mat:
            label += ' due ' + r.mat.isoformat()
        for stage, day in (('auction', d), ('settlement', i)):
            if not day or day > END:
                continue
            settlement = stage == 'settlement'
            public, status = r.public, 'exact' if r.public else 'unknown'
            proof = (cal,) if r.schedule_only else extras
            links = [cal, r.key]
            if r.schedule_only:
                status = 'by'
                links.extend(extras)
                if settlement:
                    links.append('jd')
                amount, known = r.offer, amount_date
                note = 'Tentative date. ' + ('Planned per-auction par.' if amount
                                              else 'No per-auction size verified.')
                if settlement:
                    note += ' Settlement rule in MOF report p66.'
            else:
                if settlement:
                    amount, known = r.par, d
                    note = 'Accepted principal including reported noncompetitive tranches.'
                    if not public:
                        public, status = d, 'by'
                else:
                    amount, known = r.offer, amount_date if r.offer else None
                    note = 'Offered principal.' if amount else 'No dated offer amount verified.'
                    if extras:
                        links.extend(extras)
            if not settlement and (d, m) in newsletters:
                pressdate, bulletin, index = newsletters[d, m]
                if not public or pressdate < public:
                    public, status = pressdate, 'by'
                    proof = (bulletin, index)
            key = f'jp_{stage}_{m}_{d}'
            yield record(key, stage, 'JPY', m, day, public, status, label,
                         of.links(src, links), note, amount, known, of.links(src, proof),
                         'estimate' if r.schedule_only else 'gross')


def jp_buybacks(src):
    """Dated Japanese-language debt redemption fund awards, not BoJ operations."""
    seen = set()
    for year in range(2023, 2027):
        for month in range(1, 13):
            key = f'jpn{year % 100:02}{month:02}'
            body = src.read(key).decode(errors='replace')
            for code in re.findall(r'/syokyaku/(resul\d+)\.htm', body):
                if code in seen:
                    continue
                seen.add(code)
                notice = 'jpn' + code
                text = of.txt(src.read(notice))
                # Reiwa year 1 is 2019. Every result is denominated in 100 million yen.
                dates = [date(int(y) + 2018, int(m), int(d)) for y, m, d in
                         re.findall(r'令和(\d+)年(\d+)月(\d+)日', text)]
                d, i = dates[-2:]
                assert d.year == year and d.month == month and d < i
                amount = number(re.search(r'買入決定額 額面金額で([\d,]+)億円', text)[1]) * 100 * M
                for stage, day in (('buyback', d), ('buyback_settlement', i)):
                    yield record(f'jp_{stage}_{code}', stage, 'JPY', 'JPBB10Y_IL', day, d, 'by',
                                 'Japan MOF indexed JGB buyback', of.links(src, (key, notice)),
                                 'Accepted face. Result day verified, earlier notice missing.',
                                 amount, d)


# Additional recent issuer results. The public mirror groups by remaining
# maturity, so its tenor is a bucket rather than a CUSIP-level security name.
COUNTRIES = {
    'australia': ('AU', 'AUD'), 'austria': ('AT', 'EUR'), 'belgium': ('BE', 'EUR'),
    'canada': ('CA', 'CAD'), 'czechia': ('CZ', 'CZK'), 'denmark': ('DK', 'DKK'),
    'eu': ('EU', 'EUR'), 'finland': ('FI', 'EUR'), 'france': ('FR', 'EUR'),
    'germany': ('DE', 'EUR'), 'greece': ('GR', 'EUR'), 'hungary': ('HU', 'HUF'),
    'ireland': ('IE', 'EUR'), 'italy': ('IT', 'EUR'), 'korea': ('KR', 'KRW'),
    'lithuania': ('LT', 'EUR'), 'netherlands': ('NL', 'EUR'), 'norway': ('NO', 'NOK'),
    'poland': ('PL', 'PLN'), 'slovakia': ('SK', 'EUR'), 'slovenia': ('SI', 'EUR'),
    'spain': ('ES', 'EUR'), 'switzerland': ('CH', 'CHF'), 'uk': ('UK', 'GBP'),
}


def uk_dmo(src):
    """Gilt auction calendars, completed schedules and reported bill tenders."""
    calendar_data = {}
    tenders = {}
    sold = {}
    for k in ('h9_jan-mar-2026.pdf', 'h9_apr-jun-2026a.pdf'):
        text = subprocess.check_output(['pdftotext', '-layout', str(src.path(k)), '-']).decode()
        section = ''
        for raw in text.splitlines():
            line = ' '.join(raw.split())
            if line.startswith('Auction calendar'):
                section = 'calendar'
            elif line.startswith('Programmatic tender calendar'):
                section = 'p_tender'
            elif line.startswith('Planned syndications'):
                section = ''
            elif line in ('Auction(s)', 'Syndication(s)', 'Tender(s)'):
                section = line.lower().split('(')[0]
            elif line == 'Treasury Bill Operations':
                section = 'bills'
            date_fmt = r'(?:Mon|Tues|Wednes|Thurs|Fri)day (\d+ [A-Za-z]+)'
            if section == 'calendar':
                match = re.fullmatch(date_fmt + r' 10\.00am (.+) ' + date_fmt, line)
                if match:
                    d, release = (datetime.strptime(m + ' 2026', '%d %B %Y').date()
                                  for m in (match[1], match[3]))
                    calendar_data[d] = (k, release, match[2])
            elif section == 'p_tender':
                match = re.match(date_fmt + r' (.*?) At least two business days', line)
                if match:
                    d = datetime.strptime(match[1] + ' 2026', '%d %B %Y').date()
                    tenders[d] = k
            elif section in ('auction', 'syndication', 'tender'):
                match = re.match(r'(\d\d-\w{3}-26) (.*?(?:Gilt|Stock) 20\d\d) '
                                 r'([\d,.]+) ([-\d,.]+)', line)
                if match:
                    d = datetime.strptime(match[1], '%d-%b-%y').date()
                    value = number(match[3]) * M
                    if section == 'auction' and match[4] != '-':
                        value += number(match[4]) * M
                    sold[d, match[2]] = (section, value, k)
            elif section == 'bills':
                match = re.match(r'(\d\d-\w{3}-26)' + 3 * r' £([\d.]+)bn', line)
                if match:
                    d = datetime.strptime(match[1], '%d-%b-%y').date()
                    for months, amount in zip((1, 3, 6), match.groups()[1:]):
                        sold[d, f'UK bill {months}M'] = ('auction', number(amount) * BN, k)
    assert len(calendar_data) == 26
    # Annual report Table 12 extends the syndicated issues backwards.
    k = 'h9_gar2026.pdf'
    text = subprocess_text(src, k)
    rows = re.findall(r'(\d+ \w{3} 202[56]) ([^\s]+% .*?Gilt 20\d\d) ([\d,]+)', text)
    assert len(rows) == 7
    for date_str, name, size in rows:
        d = datetime.strptime(date_str, '%d %b %Y').date()
        if (d, name) in sold:
            assert sold[d, name][1] == number(size) * M
        else:
            sold[d, name] = ('syndication', number(size) * M, k)
    return calendar_data, tenders, sold


def uk_auctions(src):
    calendar_data, tenders, sold = uk_dmo(src)
    key = 'dur_uk'
    records = list(csv.DictReader(io.StringIO(src.read(key).decode('utf-8-sig'))))
    regular = {DAY(x['auction_date']): x for x in records}
    assert len(regular) == len(records)
    used = set()
    for (d, name), (kind, value, k) in sold.items():
        if kind == 'auction' and 'Index-linked' not in name and not name.startswith('UK bill'):
            x = regular[d]
            assert x['maturity_date'][:4] == name[-4:]
            assert abs(number(x['accepted']) - value) <= 110_000
            used.add(d)
        yield from uk_stage(src, d, name, kind, value, k, regular, calendar_data)
    for d, x in regular.items():
        if d in used:
            continue
        title = 'UK gilt ' + x['maturity_date'][:4]
        yield from uk_stage(src, d, title, 'auction', number(x['accepted']), key, regular,
                            calendar_data)
    # Some schedules have no corroborating result in the retrieved archive.
    for d, (k, release, title) in calendar_data.items():
        if d in regular or any(day == d for day, _ in sold):
            continue
        yield record(f'uk_plan_{d}', 'auction', 'GBP', 'UK_IL' if 'Index-linked' in title else 'UK',
                     d, None, 'unknown', title, src.url(k),
                     f'Scheduled. Details due {release}. Result and first release unverified.')
    for d, k in tenders.items():
        if not any(day == d for day, _ in sold):
            yield record(f'uk_tender_{d}', 'tender', 'GBP', 'UK', d, None, 'unknown',
                         'DMO programmatic tender', src.url(k),
                         'Conditional schedule. Actual allocation not verified.')


def uk_stage(src, d, name, kind, value, key, regular, calendar_data):
    proof = ''
    date_known = None
    sources = [key]
    if name.startswith('UK bill'):
        market = 'UK' + name.split()[-1]
    elif kind == 'auction' and d in regular:
        market = 'UK' + regular[d]['tenor'].split('-')[0] + 'Y'
        sources.append('dur_uk')
    else:
        market = ('UK_IL_' if 'Index-linked' in name else 'UK_') + name[-4:]
    if kind == 'auction' and d in calendar_data and not name.startswith('UK bill'):
        book, date_known, _ = calendar_data[d]
        proof = src.url(book)
    status = 'by' if date_known else 'unknown'
    note = 'Allotted par' + (' including reported PAOF.' if kind == 'auction' and
                             not name.startswith('UK bill') else '.')
    if date_known:
        note += ' DMO calendar gives announcement of further details.'
    key_id = f'uk_{kind}_{market}_{d}'
    yield record(key_id, kind, 'GBP', market, d, date_known, status, name,
                 of.links(src, sources), note, value, None, proof)
    # Only first issues have an independently observed issue date in D1A.
    if not name.startswith('UK bill'):
        stock = 'h9_gilts-in-issue.xls'
        df = pd.read_excel(src.path(stock), header=None)
        matches = [r for r in df.itertuples(index=False, name=None)
                   if isinstance(r[3], datetime) and r[3].year >= 2025
                   and r[3].date() == of.following(d + timedelta(days=1), 'GBP')
                   and str(r[0]).endswith(name[-4:])]
        if len(matches) == 1:
            row = matches[0]
            yield record(key_id + '_settle', 'settlement', 'GBP', market, row[3].date(), d, 'by',
                         row[0], of.links(src, sources + [stock]),
                         'DMO D1A first issue date. Unique same-maturity match on T+1.',
                         value, None, src.url(key))


def other_auctions(src):
    stock = 'h9_de_einzelaufstellung_en.xlsx'
    de = pd.read_excel(src.path(stock), header=None)
    de[0] = de[0].ffill()
    first_issues = defaultdict(list)
    for r in de.itertuples(index=False, name=None):
        if str(r[1]).startswith('DE') and not re.search(r'strip|inflation', str(r[0]), re.I):
            first_issues[str(r[4])[:10]].append((DAY(str(r[3])[:10]), r[1]))
    for nation, (prefix, ccy) in COUNTRIES.items():
        if nation == 'uk':
            continue
        key = 'dur_' + nation
        for x in csv.DictReader(io.StringIO(src.read(key).decode('utf-8-sig'))):
            d, mat = DAY(x['auction_date'][:10]), x['maturity_date'][:10]
            parts = x['tenor'].split('-')
            market = prefix + parts[0].replace('.', 'p') + parts[1][0].upper()
            amount = number(x['accepted'])
            name = ('EU' if nation == 'eu' else nation.title()) + ' ' + x['tenor'] + ' bucket'
            note = 'Allotment in public issuer-results mirror. Bucketed tenor, first release missing.'
            conflict = d.weekday() >= 5
            if conflict:
                note += ' Weekend date without issuer confirmation. Calendar only.'
            stage = 'schedule_revision' if conflict else 'auction'
            result = record(f'dur_{prefix}_{d}_{mat}', stage, ccy, market, d, None,
                            'unknown', name, src.url(key), note, amount)
            if conflict:
                result['sign'] = 0
            yield result
            if nation == 'germany':
                # Keep exact issuance days in the agency stock file only on a
                # unique match of maturity and the proximate initial auction.
                match = [(i, code) for i, code in first_issues[mat] if 1 <= (i - d).days <= 4]
                if len(match) == 1:
                    i, code = match[0]
                    yield record(f'de_issue_{code}_{i}', 'settlement', ccy, market, i, d, 'by',
                                 'Germany ' + code, of.links(src, (key, stock)),
                                 'Finanzagentur first issuance date. Auction par excludes retention.',
                                 amount, None, src.url(key))


def hk_china(src):
    # Dated Ministry of Finance sales as reported by the public CCTV bulletin.
    # Sizes are in units of RMB 100 million in the original releases.
    rows = (
        ('2020-07-18', '2020-07-23', 50), ('2020-09-21', '2020-09-21', 50),
        ('2020-11-25', '2020-11-25', 50), ('2021-09-23', '2021-09-23', 80),
        ('2022-06-15', '2022-06-15', 75), ('2023-06-14', '2023-06-14', 120),
        ('2023-08-02', '2023-08-02', 120), ('2024-03-13', '2024-03-13', 120),
        ('2024-06-05', '2024-06-05', 110), ('2024-07-10', '2024-07-10', 90),
        ('2024-08-14', '2024-08-14', 90), ('2024-12-05', '2024-12-11', 60),
        ('2025-02-05', '2025-02-19', 125), ('2026-08-05', '2026-08-05', 150),
    )
    for public, due, size in rows:
        d = DAY(due)
        required = ['人民币国债', '香港', f'{d.month}月{d.day}日', f'{size}亿元']
        if public == '2026-08-05':
            assert all(w in src.read('cc_recent_0805').decode() for w in required)
            link = src.url('cc_recent_0805')
        else:
            link = of.cctv(src, public, required)
        yield record(f'hk_mof_{d}', 'auction', 'CNH', 'CNHK', d, DAY(public), 'by',
                     'China government RMB issuance in Hong Kong', link,
                     f'CCTV {public}. Aggregate across tenors. No foreign uptake inferred.',
                     size * 100 * M, DAY(public))


def revisions(src, releases, ledger):
    """Retain dated plans displaced by a later schedule or issue result."""
    actual = {(r['date'], r['market'], r['kind']) for r in ledger}
    seen = set()
    for p in ust_calendar(src, releases):
        for stage, d in (('auction', p.day), ('settlement', p.issue)):
            slot = (d.isoformat(), p.market, 'bond_' + stage)
            if d > END or slot in actual or slot in seen:
                continue
            seen.add(slot)
            yield abandoned('us', stage, d, p.market, p.public, src.url(p.key),
                            src.url('qra' + p.key[4:]))
    for tag, pub, _ in releases:
        if tag < '2024q2':
            continue
        k = 'usbuy' + tag
        for node in ET.fromstring(src.read(k)).findall('BuybackCalendarDate'):
            asset = node.findtext('PurchaseBucketName').replace('Nominal Coupons ', '')
            m = 'USBB' + re.sub('[^0-9A-Za-z]', '_', asset)
            for stage, field in (('buyback', 'OperationDate'),
                                 ('buyback_settlement', 'SettlementDate')):
                d = DAY(node.findtext(field))
                if (str(d), m, 'bond_' + stage) not in actual and d <= END:
                    yield abandoned('us', stage, d, m, pub, src.url(k), src.url('qra' + tag))
    for d, m, n, key, _, u, _ in jp_calendar(src):
        if d == DAY('2023-01-10') and n == '1131':
            notice = 'jmfn_TB_' + u.split('/')[-1].split('.')[0]
            public, announced, _, _, _ = jp_timing(src, notice)
            assert announced == d
            yield abandoned('jp', 'auction', d, m, public, src.url(key), src.url(notice))


def abandoned(country, stage, d, market, pub, link, proof):
    r = record(f'rev_{country}_{stage}_{market}_{d}', 'schedule_revision',
               'USD' if country == 'us' else 'JPY', market, d, pub, 'by',
               f'Superseded or unmatched {stage.replace("_", " ")}', link,
               'Tentative calendar only. No matching reported operation or current plan.',
               known_source=proof)
    r['sign'] = 0
    return r


def collect(src):
    releases = list(quarter_documents(src))
    rows = list(us_sales(src, releases)) + list(us_buybacks(src, releases))
    rows += list(jp_offers(src)) + list(jp_buybacks(src))
    if __package__:
        from . import auctions_extra, auctions_loans
    else:
        import auctions_extra, auctions_loans
    rows += auctions_extra.assemble(src, uk_auctions(src), other_auctions(src))
    rows += list(hk_china(src))
    loans = list(auctions_loans.loans(src))
    changes = [r for r in rows if r['kind'] == 'bond_schedule_revision']
    rows = [r for r in rows if r['kind'] != 'bond_schedule_revision']
    changes += list(revisions(src, releases, rows))
    assert len({r['event_id'] for r in rows + changes + loans}) == len(rows + changes + loans)
    return {'auctions.csv': of.render(rows, FIELDS),
            'auctions_loans.csv': of.render(loans, FIELDS),
            'auctions_revisions.csv': of.render(changes, FIELDS)}


if __name__ == '__main__':
    of.cli(collect, 'auctions_sources.csv')
