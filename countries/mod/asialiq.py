"""Public domestic monetary surveys, with strictly calendar-matched growth rates."""
import calendar
import csv
import datetime as dt
import io
import json
import re
from fiscal_xlsx import rows


def eom(year, month):
    return dt.date(year, month, calendar.monthrange(year, month)[1])


def yoy(values):
    out = {}
    for d, v in values.items():
        prev = values.get(eom(d.year - 1, d.month))
        if prev:
            out[d] = 100 * (v / prev - 1)
    return out


def parse(body, row):
    p = row['params']
    values = {}
    if p['feed'] == 'japan':
        entry = next(x for x in json.loads(body)['RESULTSET'] if x['SERIES_CODE'] == p['code'])
        for ym, n in zip(entry['VALUES']['SURVEY_DATES'], entry['VALUES']['VALUES']):
            if n is not None and n != '':
                values[eom(int(str(ym)[:4]), int(str(ym)[4:]))] = float(n)
    elif p['feed'] == 'singstat':
        entry = next(x for x in json.loads(body)['Data']['row'] if x['rowText'] == p['code'])
        for x in entry['columns']:
            d = dt.datetime.strptime(x['key'], '%Y %b')
            try:
                values[eom(d.year, d.month)] = float(x['value'])
            except ValueError:
                continue
    elif p['feed'] == 'bi':
        year, col = None, None
        for x in rows(body, 'CBS (AAB)'):
            label = x.get('D', '').strip()
            if label == 'End of Period':
                col = next((k for k,v in x.items() if v == p['code']), None)
                year = None
            elif re.fullmatch(r'\d{4}', label):
                year = int(label)
            elif col and year and x.get(col):
                # Some historic BI sheets retain Indonesian month labels within the English table.
                abbr = {'Okt': 'Oct', 'Agu': 'Aug', 'Ags': 'Aug', 'Mei': 'May',
                        'Des': 'Dec'}.get(label[:3].title(), label[:3].title())
                if abbr in calendar.month_abbr[1:]:
                    try:
                        values[eom(year, list(calendar.month_abbr).index(abbr))] = float(x[col])
                    except (ValueError, IndexError):
                        continue
    elif p['feed'] == 'bnm':
        for x in csv.DictReader(io.StringIO(body.decode('utf-8-sig'))):
            if not all(x[k] == v for k,v in p['filters'].items()):
                continue
            try:
                n = float(x[p.get('col', 'value')])
                if p.get('den'):
                    n = 100*n/float(x[p['den']])
            except (ValueError, ZeroDivisionError):
                continue
            d = dt.date.fromisoformat(x['date'])
            values[eom(d.year,d.month)] = n
    if p.get('yoy'):
        values = yoy(values)
    return [(d.isoformat(), n) for d,n in sorted(values.items())]
