"""Swiss headline quarterly current account divided by Switzerland's nominal GDP, both in Swiss francs."""
import calendar
import csv
import io
import re
from datetime import date
from html import unescape
from urllib.parse import urljoin
from fiscal_xlsx import rows

def discover(body, row):
    text = body.decode('utf-8-sig')
    records = csv.DictReader(io.StringIO(text[text.index('"Date";'):]), delimiter=';')
    row['_current_account'] = {r['Date']: float(r['Value']) for r in records
                               if r['D0'] == 'L0' and r['D1'] == 'S' and r['Value']}
    if not row['_current_account']:
        raise ValueError('Missing quarterly SNB total current-account balance')
    return row['params']['gdp_page']

def discover_second(body, row):
    hrefs = re.findall(r'href=["\']([^"\']+)', body.decode())
    name = next(link for link in hrefs if link.endswith('/qna_e_na.xlsx'))
    return urljoin(row['params']['gdp_page'], unescape(name))

def parse(body, row):
    table = rows(body, 'nom_q')
    column = next(k for r in table[:12] for k, v in r.items() if v == 'Gross domestic product')
    if not any(r.get(column) == 'B1GQ' for r in table[:15]):
        raise ValueError('SECO GDP column no longer identifies B1GQ')
    for r in table:
        if not re.fullmatch(r'\d{4}', r.get('A','')) or not re.fullmatch('[1-4]',r.get('B','')):
            continue
        year, quarter = int(r['A']), int(r['B'])
        balance = row['_current_account'].get(f'{year}-Q{quarter}')
        if balance is not None and column in r:
            month = quarter * 3
            yield date(year, month, calendar.monthrange(year, month)[1]).isoformat(), 100 * balance / float(r[column])
