"""Bank of England Credit Conditions Survey. Use the archive even after the RSS item expires."""
import csv
from datetime import datetime
import io
import math
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import zipfile

from detail_micro import period
from us_peers import sheet_rows, text

ROOT = 'https://www.bankofengland.co.uk'
ANNEX = r'/-/media/boe/files/credit-conditions-survey/(20\d\d)/ccs-\1-q([1-4])-annex\.xlsx'
CONCEPT = 'BoE survey concept changed or unverified'
DIRECTION = ('Positive balances indicate that lenders, on balance, reported/expected '
             'demand/credit availability/defaults to be higher')


def discover(body, row):
    # Future release stubs also appear here. Require an attached annex.
    year, q = max(re.findall(re.escape(ROOT) + ANNEX, body.decode()), default=(None, None))
    if not year:
        raise ValueError('No BoE survey annex in archive')
    row['_quarter'] = year + '-Q' + q
    return f'{ROOT}/credit-conditions-survey/{year}/{year}-q{q}'


def discover_second(body, row):
    page = body.decode()
    edition = row['_quarter']
    if 'Credit Conditions Survey - ' + edition.replace('-', ' ') not in text(page):
        raise ValueError('Survey release heading mismatch')
    name = edition.replace('-', ' ')
    if re.search(rf'{name} \((?:to be|will be) published|{name} (?:Credit Conditions Survey )?will be published', text(page), re.I):
        raise ValueError('Survey announcement only')
    annex = re.search(ANNEX, page)
    if not annex or '-Q'.join(annex.groups()) != edition:
        raise ValueError('Survey release and annex disagree')
    published = text(page)
    def read_date(label):
        match = re.search(label + r' (\d{1,2} [A-Za-z]+ \d{4})', published)
        return datetime.strptime(match[1], '%d %B %Y').date().isoformat() if match else None

    issue = read_date('Published on')
    due = read_date('Next publication date:')
    if not issue or issue < period(edition):
        raise ValueError('Missing or premature survey publication date')
    row['_survey'] = dict(published=issue, due=due if due and due > issue else None, quarter=edition,
                          link=ROOT + annex[0])
    return row['_survey']['link']


def released(survey, cutoff, london):
    issue = survey['published']
    if issue != london.date().isoformat() or issue > cutoff:
        return issue < london.date().isoformat() and issue <= cutoff
    with (Path(__file__).resolve().parents[1] / 'calendar.csv').open(encoding='utf-8-sig') as f:
        clocks = [r['release_time_local'] for r in csv.DictReader(f)
                  if r['country'] == 'United Kingdom' and r['publisher_event'] == 'Credit Conditions Survey'
                  and r['period_covered'] == survey['quarter'].replace('-', ' ') and r['release_date'] == issue
                  and r['tz'] == 'Europe/London' and r['release_time_local']]
    return not clocks or london.strftime('%H:%M') >= max(clocks)


def workbook(body):
    # A 200 HTML block page cannot advance the file-receipt clock.
    try:
        with zipfile.ZipFile(io.BytesIO(body)) as book:
            return ET.fromstring(book.read('xl/workbook.xml')).tag.rsplit('}', 1)[-1] == 'workbook'
    except (zipfile.BadZipFile, KeyError, ET.ParseError, RuntimeError, OSError, ValueError):
        return False


def parse(body, row):
    p = row['params']
    try:
        rows = list(sheet_rows(body, p['sheet']))
        header = next(i for i, x in enumerate(rows) if x.get('C') == 'Q2' and x.get('D') == 'Q3')
        data, = [x for x in rows if x.get('A') == p['label'] and x.get('B') == 'Past three months']
        if not any(x.get('A', '').startswith(DIRECTION) for x in rows[:header]):
            raise ValueError(CONCEPT)
    except (StopIteration, ValueError, RuntimeError) as error:
        raise ValueError(CONCEPT) from error

    year = previous_quarter = None
    out = []
    for col, q in rows[header].items():
        q = q.strip()
        if not re.fullmatch('Q[1-4]', q):
            continue
        year = rows[header-1].get(col, year)
        if not year:
            raise ValueError('Survey year missing')
        index = 4*int(year) + int(q[-1])
        if previous_quarter is not None and index != previous_quarter + 1:
            raise ValueError('Non-consecutive survey quarter headings')
        previous_quarter = index
        stamp = period(year + '-' + q)
        try:
            value = float(data.get(col, ''))
        except ValueError:
            continue
        if not math.isfinite(value) or abs(value) > 100:
            raise ValueError(CONCEPT)
        out.append((stamp, value))
    if not out or out[-1][0] != period(row['_quarter']) or stamp != out[-1][0]:
        raise ValueError('Incomplete or mismatched survey quarter')
    return out
