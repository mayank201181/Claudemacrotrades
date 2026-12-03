"""Australian growth rates for which D1 supplies no rate. Suppress windows crossing D3 breaks."""
from datetime import date, timedelta
import re

import a35_anz
import fiscal_xlsx


def month_index(iso):
    return int(iso[:4]) * 12 + int(iso[5:7]) - 1


def break_months(body):
    breaks = set()
    for row in fiscal_xlsx.rows(body, 'Series breaks'):
        if row.get('B') not in {'A','B','C'}:
            continue
        stamp = row.get('A', '')
        if re.fullmatch(r'\d{4,5}(?:\.0)?', stamp):
            when = date(1899, 12, 30) + timedelta(days=int(float(stamp)))
            breaks.add(month_index(when.isoformat()))
        # RBA’s July 2019 retrospective notice identifies an earlier month
        # in words. Capture changes with this structure as well as the row date.
        import calendar
        note = ' '.join(row.get(col, '') for col in ('D','E'))
        match = re.search(r'([A-Z][a-z]+) (\d{4}): [Bb]reak', note)
        if match and match[1] in calendar.month_name:
            breaks.add(int(match[2])*12 + list(calendar.month_name).index(match[1]) - 1)
    if not breaks:
        raise ValueError('Expected dated RBA D3 coverage breaks')
    return breaks


def parse(body, row):
    params = row['params']
    levels = a35_anz.raw_series(body, {'kind':'bank_xlsx','series':params['series']})
    break_dates = break_months(body)
    by_month = {month_index(d):v for d,v in levels.items()}
    result = []
    for date_key, value in sorted(levels.items()):
        m = month_index(date_key)
        prior = by_month.get(m - 12)
        if prior is not None and prior != 0 and not any(m-12 < b <= m for b in break_dates):
            result.append((date_key, (value / prior - 1) * 100))
    return result
