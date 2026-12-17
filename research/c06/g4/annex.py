"""Independent UK survey check after the press releases left the mapped RSS window."""
import calendar
from datetime import date
from io import BytesIO
import math
import re

from openpyxl import load_workbook

from check_feeds import CEILING, rows, series, write
from daily import capture
import publishers as pub


def check():
    pub.requests.sessions.Session.send = pub.restricted_send
    page, _ = capture('https://www.bankofengland.co.uk/sitemap/credit-conditions-survey')
    matches = re.findall(r'https://www.bankofengland.co.uk/-/media/boe/files/credit-conditions-survey/(\d{4})/ccs-\1-q([1-4])-annex\.xlsx', page.decode('utf-8-sig'))
    year, q = max(matches)
    link = f'https://www.bankofengland.co.uk/-/media/boe/files/credit-conditions-survey/{year}/ccs-{year}-q{q}-annex.xlsx'
    book, receipt = capture(link)
    wb = load_workbook(BytesIO(book), data_only=True)
    records = []
    for key, row in sorted(rows.items()):
        if row['module'] != 'detail_boe_survey':
            continue
        p = row['params']
        cells = list(wb[p['sheet']].values)
        header = next(i for i,r in enumerate(cells) if r[2:4] == ('Q2','Q3'))
        # Each sheet is block-headed by year, one data column per quarter.
        idx = max(i for i,v in enumerate(cells[header]) if v in ('Q1','Q2','Q3','Q4'))
        expected_year = int([v for v in cells[header-1][:idx+1] if v][-1])
        month = int(cells[header][idx][1]) * 3
        assert (expected_year, month) == (int(year), int(q)*3)
        latest = date(expected_year, month, calendar.monthrange(expected_year,month)[1]).isoformat()
        assert latest <= CEILING
        (value,) = [r[idx] for r in cells if r[:2] == (p['label'], 'Past three months')]
        row = series[key]
        match = row['observation_date'] == latest and math.isclose(value,row['value'],abs_tol=5e-5)
        records.append(dict(key=key, latest=latest, comparison='match' if match else 'different',
                            utc=receipt['fetch_utc'], digest=receipt['sha256'][:16], url=link))
    return records


if __name__ == '__main__':
    out = check()
    write('annex.csv',out)
    print(len(out), 'UK survey checks,', sum(r['comparison']=='match' for r in out), 'matches')
