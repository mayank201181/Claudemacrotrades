"""Replay agency calendars and statements independently of returns.

The FOMC and RBA records come from direct public HTML. The other documents
are pinned third-party archives. Meeting minutes can corroborate dates but
do not establish the clock of the earlier announcement.
"""
from __future__ import annotations

import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from html import unescape
import gzip
import json
from pathlib import Path
import re
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

import requests

HERE = Path(__file__).resolve().parent
FIELDS = ('event', 'release_local_date', 'release_utc', 'reported_value', 'evidence',
          'file', 'locator', 'official_link')
DOC = ('file', 'kind', 'url', 'sha256', 'retrieved_utc')
BANK_ZONE = {'JP_BOJ': 'Asia/Tokyo',
             'CH_SNB': 'Europe/Zurich', 'CA_BOC': 'America/Toronto'}
BANK_KEYS = {
    ('JPY', 'Monetary Policy Statement'): 'JP_BOJ', ('CHF', 'Libor Rate'): 'CH_SNB',
    ('CHF', 'SNB Policy Rate'): 'CH_SNB', ('CAD', 'Overnight Rate'): 'CA_BOC',
}
C02_FF = 'bd1ae1c482d5c1af28693b30f338bda4fdcdb89b81909bf4ac1b73e86eeab9f5'


def ensure(ok, msg):
    if not ok:
        raise ValueError(msg)


def load_csv(file):
    with file.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def write_csv(file, rows, names):
    file.parent.mkdir(parents=True, exist_ok=True)
    with file.open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=names, lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def iso(stamp):
    ensure(stamp.tzinfo is not None, f'No zone for {stamp}')
    return stamp.astimezone(UTC).isoformat().replace('+00:00', 'Z')


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def obtain(base, pin, offline, *, strict=True):
    """Allow changes to page chrome only when a separate field replay follows."""
    path = base / pin['file']
    address = urlparse(pin['url'])
    ensure(address.scheme == 'https' and address.hostname in {
        'www.federalreserve.gov', 'www.rba.gov.au', 'raw.githubusercontent.com'
    } and base.resolve() in path.resolve().parents, f'Unexpected pin {pin["file"]}')
    if address.hostname == 'raw.githubusercontent.com':
        ensure(re.fullmatch(r'/[^/]+/[^/]+/[0-9a-f]{40}/.+', address.path),
               f'Unpinned archive {pin["file"]}')
    if not path.exists():
        if offline:
            raise FileNotFoundError(path)
        response = requests.get(pin['url'], timeout=60, allow_redirects=False)
        ensure(response.status_code == 200, f'{pin["file"]} HTTP {response.status_code}')
        if strict:
            ensure(sha256(response.content).hexdigest() == pin['sha256'], f'Hash {pin["file"]}')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(response.content)
    checksum = digest(path)
    if strict:
        ensure(checksum == pin['sha256'], f'Hash {path.name}')
    # Cache write time records our own acquisition. It never dates a survey.
    retrieved = iso(datetime.fromtimestamp(path.stat().st_mtime, UTC))
    return dict(pin, sha256=checksum, retrieved_utc=retrieved)


def plain(html):
    s = unescape(re.sub(r'<[^>]+>', ' ', html))
    return ' '.join(s.replace('‑', '-').replace('–', '-').replace('**', '').split())


def frac(raw):
    for char, value in [('¼', ' 1/4'), ('½', ' 1/2'), ('¾', ' 3/4')]:
        raw = raw.replace(char, value)
    return str(float(sum(Fraction(token) for token in raw.replace('-', ' ').split())))


def record(event, day, kind, name, locator, link='', release='', target=''):
    return dict(zip(FIELDS, (event, day.isoformat(), release, target, kind, name, locator, link)))


def statement(pin, html):
    date_text = re.search(r'class="article__time">([^<]+)<', html)[1]
    day = datetime.strptime(date_text.strip(), '%B %d, %Y').date()
    # This matches the committee's own target, before dissents, in all admitted statements.
    m = re.search(r'(?:current (?=[0-9/-]+ to [0-9/-]+ percent target range for the federal funds rate)'
                  r'|target range for the federal funds rate '
                  r'(?:by [0-9/]+ percentage points?,? )?(?:at|to|of) )'
                  r'([0-9/-]+) to ([0-9/-]+) percent', plain(html))
    ensure(m and float(frac(m[2])) - float(frac(m[1])) == .25, f'Fed target {day}')
    main = re.search(r'class="releaseTime">([^<\n]+)', html)[1].strip()
    release, kind = '', 'fed_day_target'
    if main != 'For immediate release':
        mtime = re.fullmatch(r'For release at (\d+:\d+) ([ap])\.m\. (E[DS]T)', main)
        ensure(mtime, f'Fed clock {day}')
        local = datetime.strptime(f'{day} {mtime[1]} {mtime[2]}m', '%Y-%m-%d %I:%M %p')
        local = local.replace(tzinfo=ZoneInfo('America/New_York'))
        ensure(local.tzname() == mtime[3], f'Fed zone {day}')
        release, kind = iso(local), 'fed_time_target'
    return record('US_FED', day, kind, pin['file'], 'article__time/releaseTime/target range',
                  pin['url'], release, frac(m[2]))


def cash_targets(html):
    out = {}
    for block in re.findall(r'(?s)<tr.*?</tr>', html):
        link = re.search(r'href="(/media-releases/\d{4}/mr-[0-9-]+\.html)"', block)
        if link:
            cells = re.findall(r'(?s)<td.*?>(.*?)</td>', block)
            out[link[1]] = plain(cells[1])
    return out


def rba_decisions(pin, html, cash):
    ensure('2.30 pm after each' in plain(html), 'RBA clock')
    entries = re.findall(r'<a href="(/media-releases/\d{4}/mr-[0-9-]+\.html)">(.*?)</a>', html)
    for link, label in entries:
        day = datetime.strptime(label.strip(), '%d %B %Y')
        if day.year > 2026:
            continue
        utc = iso(day.replace(hour=14, minute=30, tzinfo=ZoneInfo('Australia/Sydney')))
        yield record('AU_RBA', day.date(), 'rba_time_target', pin['file'],
                     'rba_cash.html#' + link, 'https://www.rba.gov.au' + link, utc, cash[link])


def archive_dates(ff):
    """Only a date corroboration on an existing survey event, never a forecast source."""
    ensure(digest(ff) == C02_FF, 'Unexpected Forex Factory calendar')
    dates = {e: set() for e in BANK_KEYS.values()}
    with ff.open(encoding='utf-8-sig', newline='') as f:
        for row in csv.reader(f):
            event = BANK_KEYS.get((row[1], row[3]))
            if event and row[0] >= '2009':
                dates[event].add(datetime.fromisoformat(row[0]).astimezone(ZoneInfo(BANK_ZONE[event])).date())
    return dates


def metadata(pin, body, dates):
    event = pin['kind']
    for year, records in json.loads(body).items():
        for i, row in enumerate(records):
            if int(year) < 2009:
                continue
            day = datetime.strptime(row['end_date'], '%d-%m-%Y').date()
            if day not in dates[event]:
                continue
            link = row['minutes_link']
            sent = datetime.strptime(row['release_date'], '%d-%m-%Y').date()
            if event == 'JP_BOJ':
                # File date is the meeting end, unlike the later minutes publication.
                if day.strftime('g%y%m%d') not in link.lower() or sent < day:
                    continue
            yield record(event, day, 'archive_meeting_end', pin['file'],
                         f'{year}[{i}].end_date', link)


def archived_text(pin, body, dates):
    event, file = pin['kind'], pin['file']
    text = plain(body)
    if event == 'CA_BOC':
        day = datetime.strptime(file[-14:-4], '%d-%m-%Y').date()
        if day not in dates[event]:
            return
        r = re.search(r'overnight rate.*? (?:at|to|of) ([\d¼½¾/ ]+?)\s*(?:per ?cent|%)', text[:185])
        if r:
            yield record(event, day, 'archive_dateline_target', file,
                         'filename/opening target', target=frac(r[1]))
    elif event == 'CH_SNB':
        day = datetime.strptime(re.search(r'pre_(\d{8})', file)[1], '%Y%m%d').date()
        if day in dates[event] and day.strftime('%-d %B %Y').lower() in text[:490].lower():
            value = ''
            text = text.replace('−', '-')
            if date(2011, 9, 1) <= day < date(2014, 12, 18):
                value = re.search(r'Libor.{0,105}?(0\.25)%', text, re.I)[1]
            elif date(2015, 1, 16) <= day < date(2019, 6, 13):
                value = re.search(r'sight deposits.{0,140}?(-0\.75)%', text, re.I)[1]
            elif day >= date(2019, 6, 13):
                value = re.search(r'SNB policy rate.{0,140}?(?:to|at|of) (-?[\d.]+)%', text, re.I)[1]
            yield record(event, day, 'archive_assessment', file, 'press release dateline', target=value)


def mro_rate(text):
    """Take the rate named in the MRO list position, even as its ordering changes."""
    # Splitting at sentence ends excludes the September 2024 discussion of
    # spreads before the separate announcement of the new rate levels.
    for phrase in re.split(r'\. ', ' '.join(text.replace(' per cent', '%').split())):
        m = re.search(r'main refinancing operations?\b.{0,150}?(?:at|to|of) '
                      r'([-+]?\d+(?:\.\d+)?)%(?:, ([-+]?\d+(?:\.\d+)?)%)?', phrase)
        if m:
            return m[2] if 'deposit facility,' in phrase[:m.start()] else m[1]
    raise ValueError('Unparsed ECB rate')


def boe_rate(title):
    m = re.search(r'Bank Rate.{0,75}?(?:to|at) (\d+(?:\.\d+)?)%', title, re.I)
    return m[1] if m else ''


def european_statements(pin, base):
    import pyarrow.parquet as pq

    columns = ['doc_id', 'bank', 'date', 'language', 'doc_type', 'url', 'title', 'text']
    table = pq.read_table(base / pin['file'], columns=columns)
    for item in table.to_pylist():
        bank, day = item['bank'], item['date']
        if bank not in {'boe', 'ecb'} or day.year < 2009 or item['language'] != 'en' \
                or item['doc_type'] != 'statement':
            continue
        event = 'EA_ECB' if bank == 'ecb' else 'GB_BOE'
        rate = mro_rate(item['text']) if bank == 'ecb' else boe_rate(item['title'])
        ensure(rate or (event == 'GB_BOE' and day.isoformat() in {
            '2017-08-03', '2017-09-14', '2020-03-11'}), f'Missing decision {day}')
        # published_at_utc in this archive is rule-based. In particular
        # some 2020 BoE decisions were announced before midday London.
        yield record(event, day, 'archived_bank_statement', pin['file'], item['doc_id'],
                     item['url'], target=rate)


def ons_table(path):
    """Load ONS CDIDs including the quoted, multiline footnotes."""
    with gzip.open(path, 'rt', encoding='utf-8-sig', newline='') as f:
        it = csv.reader(f)
        meta = [next(it) for _ in range(7)]
        ensure(meta[1][0] == 'CDID' and meta[4][0] == 'Release Date', 'ONS metadata')
        codes = ('D7G7', 'D7NN') if 'mm23' in path.name else ('KAI9', 'MGSX')
        positions = {c: meta[1].index(c) for c in codes}
        day, = set(meta[4][i] for i in positions.values())
        table = {code: {} for code in codes}
        for row in it:
            if re.fullmatch(r'\d{4} [A-Z]{3}', row[0]):
                for code, i in positions.items():
                    if row[i]:
                        table[code][row[0]] = row[i]
    return datetime.strptime(day, '%d-%m-%Y').date(), table


def ons(pin, base):
    name = pin['file']
    events = {'KAI9': 'GB_PAY', 'MGSX': 'GB_UNEMP', 'D7G7': 'GB_CPI', 'D7NN': 'GB_SERVICES'}
    path = base / name
    if name.endswith('html'):
        for tr in re.findall(r'(?s)<tr.*?</tr>', path.read_text(encoding='utf-8-sig')):
            if 'Scheduled update/revision' not in plain(tr):
                continue
            m = re.search(r'aria-label="Download the (\d+ [A-Z][a-z]+ \d+) as xls"', tr)
            href = re.search(r'uri=([a-z/0-9]+/timeseries/kai9/lms/previous/v\d+)', tr)
            if m and href:
                day = datetime.strptime(m[1], '%d %B %Y').date()
                if day < date(2026, 8, 1):  # later endpoints are available as CSV
                    yield record('GB_PAY', day, 'ons_kai9_series_date', name, m[1],
                                 'https://www.ons.gov.uk' + href[1])
    elif name.endswith('gz'):
        day, table = ons_table(path)
        for code, col in table.items():
            period = next(reversed(col))
            yield record(events[code], day, 'ons_release_endpoint', name, f'{code} {period}',
                         target=col[period])
    else:
        with path.open(encoding='utf-8-sig', newline='') as f:
            fields = dict(csv.reader(f))
        code = fields['CDID']
        ensure(code in ('KAI9', 'MGSX'), 'Regular pay or unemployment required')
        day = datetime.strptime(fields['Release date'], '%d-%m-%Y').date()
        period = next(reversed(fields))
        ensure(re.fullmatch(r'2026 [A-Z]{3}', period), f'ONS last record {code}')
        yield record(events[code], day, 'ons_release_endpoint', name, f'{code} {period}',
                     target=fields[period])


def statcan_tables(base):
    """Read the first change column in each all-Canada table."""
    name = 'agencies/statcan-lfs-sources.json'
    for i, x in enumerate(json.loads((base / name).read_bytes())['sources']):
        match = re.search(r'/daily-quotidien/(\d{6})/t001a-eng.htm$', x['url'])
        if match:
            day = datetime.strptime(match[1], '%y%m%d').date()
            text = plain(x['body'])
            ensure('seasonally adjusted' in text and 'change in thousands' in text, 'LFS units')
            value = re.search(r'Employment [\d,]+\.\d [\d,]+\.\d [\d.]+ (-?[\d.]+) ', text)[1]
            yield ('CA_EMP', day), (name, f'sources[{i}] Employment', x['url'], value)
    for month in ['august', 'september']:
        name = f'agencies/statcan-cpi-{month}-nsa.html'
        body = (base / name).read_text(encoding='utf-8-sig')
        day = date.fromisoformat(re.search(r'dcterms.issued" [^>]*content="([\d-]+)"', body)[1])
        href = re.search(r'https://www150.statcan.gc.ca/n1/daily-quotidien/\d+/t001a-eng.htm', body)[0]
        ensure(day.strftime('%y%m%d') in href, 'StatCan table link')
        value = re.search(r'All-items [\d.]+ [\d.]+ [\d.]+ (-?[\d.]+) ', plain(body))[1]
        yield ('CA_CPI', day), (name, 'All-items, monthly % change', href, value)


def canada(pin, body, base):
    clock = plain((base / 'agencies/statcan-cpi-clock.html').read_text(encoding='utf-8-sig'))
    ensure('8:30 a.m. Eastern time each working day' in clock, 'The Daily clock')
    tables = dict(statcan_tables(base))
    codes = {'Consumer Price Index': 'CA_CPI', 'Labour Force Survey': 'CA_EMP'}
    for i, x in enumerate(json.loads(body)):
        if x['title'] not in codes or '(corrected)' in x['description']:
            continue
        # The 00:00:0x suffix orders releases and is not a release clock.
        day = date.fromisoformat(x['date'][:10])
        if day > date(2026, 12, 14):
            continue
        url = 'https://www150.statcan.gc.ca/n1' + x['url'] if x['url'] else ''
        when = ''
        if day >= date(2012, 4, 1):
            when = iso(datetime(day.year, day.month, day.day, 8, 30, tzinfo=ZoneInfo('America/Toronto')))
        kind = 'the_daily_link' if url else 'the_daily_schedule'
        event = codes[x['title']]
        if (event, day) in tables:
            name, loc, link, value = tables.pop((event, day))
            yield record(event, day, 'the_daily_table', name, loc, link, when, value)
        else:
            yield record(event, day, kind, pin['file'], f'[{i}] {x["description"]}', url, when)
    ensure(not tables, 'Unmatched StatCan table')


def australia(pin, body):
    text, name = plain(body), pin['file']
    cpi = 'abs-cpi' in name
    codes = ['AU_CPI_M', 'AU_CPI_Q'] if cpi else ['AU_EMP', 'AU_UNEMP']
    href = re.search(r'<link rel="canonical" href="([^"]+)"', body)[1]
    zone = ZoneInfo('Australia/Sydney')
    if name.endswith('archive.html'):
        m = re.search(r'Australia, October 2026 Release date (\d{2}/11/2026) 11:30am AEDT', text)
        stamp = datetime.strptime(m[1], '%d/%m/%Y').replace(hour=11, minute=30, tzinfo=zone)
        for event in codes[:1] if cpi else codes:
            yield record(event, stamp.date(), 'abs_schedule', name, 'October 2026', href, iso(stamp))
        return
    month = re.search(r'<meta name="dcterms.temporal" content="([^"]+)"', body)[1]
    label = re.search(r'<meta name="dcterms.issued" content="([^"]+)"', body)[1]
    stamp = datetime.strptime(label, '%a, %d/%m/%Y - %H:%M').replace(tzinfo=zone)
    ensure(stamp.strftime('%d/%m/%Y %I:%M%p %Z').lower() in text.lower(), f'ABS clock {name}')
    if cpi:
        annual = re.search(r'Consumer Price Index \(CPI\) rose (\d+\.\d+)%', text)[1]
        values = [annual]
        if datetime.strptime(month, '%B %Y').month % 3 == 0:
            values.append('')  # date of the quarterly tables, not their outcome
    else:
        section = re.search(r'Seasonally adjusted .{0,180}Employed people '
                            r'[\d,]+ [\d,]+ (-?[\d,]+) .{0,240}Unemployment rate '
                            r'[\d.]+% ([\d.]+)%', text)
        values = [str(Decimal(section[1].replace(',', '')) / 1000), section[2]]
    for event, value in zip(codes, values):
        yield record(event, stamp.date(), 'abs_release', name, month, href, iso(stamp), value)


def agency(pin, body, base):
    kind, name = pin['kind'], pin['file']
    if kind == 'STATCAN':
        yield from canada(pin, body, base)
    elif kind == 'ABS':
        yield from australia(pin, body)
    elif kind == 'BOC_TABLE':
        table = plain(body).split('Date* Target (%) Change (%) ')[1].split('*As of ')[0]
        href = re.search(r'<link rel="canonical" href="([^"]+)"', body)[1]
        for label, value in re.findall(r'([A-Z][a-z]+ \d+, \d{4}) ([\d.]+)', table):
            day = datetime.strptime(label, '%B %d, %Y').date()
            yield record('CA_BOC', day, 'archived_target_table', name, label, href, target=value)
    elif kind in ('BOE_NEWS', 'ECB_NEWS'):
        href = re.search(r'<link rel="canonical" href="([^"]+)"', body)[1]
        if kind == 'ECB_NEWS':
            day = date.fromisoformat(re.search(r'property="article:published_time"\s+content="([^"]+)"', body)[1])
            event, rate = 'EA_ECB', mro_rate(plain(body))
        else:
            label = re.search(r'Published on (\d+ [A-Z][a-z]+ \d{4})', plain(body))[1]
            day = datetime.strptime(label, '%d %B %Y').date()
            event, rate = 'GB_BOE', boe_rate(plain(body)[:160])
        yield record(event, day, 'archived_bank_statement', name, day.isoformat(), href, target=rate)
    elif kind == 'BOJ_NEWS':
        data = json.loads(body)
        day = date.fromisoformat(data['event']['meeting']['end'])
        txt = data['extraction']['text']
        ensure(day.strftime('%B %-d, %Y') in txt[:60] and day.strftime('k%y%m%d') in data['url'],
               'BoJ statement date')
        target = re.search(r'overnight call rate to remain at around ([\d.]+) percent', txt)[1]
        yield record('JP_BOJ', day, 'archived_bank_statement', name, 'extraction.text',
                     data['url'], target=target)
    elif kind == 'JP_SCHEDULE':
        schedule = json.loads(body)['sources']['schedule']
        for i, tr in enumerate(re.findall(r'(?s)<tr>.*?</tr>', schedule)[1:12], 1):
            cells = [plain(x) for x in re.findall(r'(?s)<td[^>]*>(.*?)</td>', tr)]
            for event, n in [('JP_CPI', 1), ('JP_TOKYO_CPI', 3)]:
                label = cells[n].split(',')[0] + ' 2026'
                day = datetime.strptime(label, '%B %d %Y').date()
                yield record(event, day, 'reduced_japan_schedule', name, f'tr[{i}].td[{n}]')
    elif kind == 'EUROSTAT':
        for i, item in enumerate(re.findall(r'(?s)<entry>(.*?)</entry>', body)):
            if 'flash estimate' not in item:
                continue
            value = re.search(r'Euro area annual inflation is expected to be ([\d.]+)%', item)[1]
            stamp = re.search(r'<published>([^<]+)</published>', item)[1]
            href = re.search(r'<id>([^<]+)</id>', item)[1]
            day = date.fromisoformat(stamp[:10])
            ensure(day.strftime('%d%m%Y') in href, 'Eurostat release link')
            yield record('EA_HICP', day, 'eurostat_flash', name, f'entry[{i}]', href, stamp, value)
    elif kind == 'STATSNZ':
        for entry in body.split('BEGIN:VEVENT')[1:]:
            m = re.search(r'SUMMARY:(Consumers price index|Labour market statistics): September 2026 quarter', entry)
            if m:
                event = 'NZ_CPI' if m[1].startswith('Consumers') else 'NZ_UNEMP'
                clock = re.search(r'DTSTART;TZID=Pacific/Auckland:(\d+T\d+)', entry)[1]
                local = datetime.strptime(clock, '%Y%m%dT%H%M%S').replace(tzinfo=ZoneInfo('Pacific/Auckland'))
                yield record(event, local.date(), 'stats_nz_schedule', name, clock, release=iso(local))
    else:
        raise ValueError(f'Unexpected agency {kind}')


def extract(base, pins, ff):
    cash = cash_targets((base / 'official/rba_cash.html').read_text(encoding='utf-8-sig'))
    dates = archive_dates(ff)
    out = {}
    for pin in pins:
        kind = pin['kind']
        if kind == 'CBTONE':
            rows = european_statements(pin, base)
        elif kind == 'ONS':
            rows = ons(pin, base)
        elif kind in ('AU_TARGETS', 'STATCAN_CLOCK', 'STATCAN_PRINT'):
            continue
        else:
            body = (base / pin['file']).read_text(encoding='utf-8-sig')
            if kind == 'US_FED':
                rows = [statement(pin, body)]
            elif kind == 'AU_RBA':
                rows = rba_decisions(pin, body, cash)
            elif kind == 'JP_BOJ':
                rows = metadata(pin, body, dates)
            elif kind in ('CA_BOC', 'CH_SNB'):
                rows = archived_text(pin, body, dates)
            else:
                rows = agency(pin, body, base)
        for row in rows:
            key = row['event'], row['release_local_date']
            if key in out:
                ensure(out[key]['file'] == pin['file'], f'Conflicting agency evidence {key}')
            else:
                out[key] = row
    return [out[key] for key in sorted(out)]


def audit(cache, offline, exact_bytes=False):
    base = cache / 'g10'
    pins = load_csv(HERE / 'g10_documents.csv')

    def fetch(pin):
        return obtain(base, pin, offline, strict=exact_bytes or not pin['file'].startswith('official/'))

    with ThreadPoolExecutor(max_workers=3) as pool:
        receipt = list(pool.map(fetch, pins))
    write_csv(base / 'documents_replay.csv', receipt, DOC)
    changed = sum(p['sha256'] != r['sha256'] for p, r in zip(pins, receipt))
    rows = extract(base, pins, cache / 'raw' / 'gb_events.csv')
    write_csv(base / 'official_replay.csv', rows, FIELDS)
    ensure(rows == load_csv(HERE / 'g10_official.csv'), 'Agency evidence changed')
    print(f'{len(rows)} dates verified from {len(pins)} documents, {changed} HTML hashes changed')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cache', type=Path, required=True)
    p.add_argument('--offline', action='store_true')
    p.add_argument('--exact-bytes', action='store_true')
    args = p.parse_args()
    audit(args.cache, args.offline, args.exact_bytes)
