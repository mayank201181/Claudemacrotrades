"""Swiss National Bank monetary-base and monetary-aggregate stocks, CHF millions."""
import calendar
import csv
import io
from datetime import date


def parse(body, row):
    p = row['params']
    text = body.decode('utf-8-sig')
    data = csv.DictReader(io.StringIO(text[text.index('"Date";'):]), delimiter=';')
    result = []
    for item in data:
        if item['D0'] != p['row_code'] or ('measure' in p and item.get('D1') != p['measure']) or not item.get('Value'):
            continue
        year, month = map(int, item['Date'].split('-'))
        result.append((date(year, month, calendar.monthrange(year, month)[1]).isoformat(), float(item['Value'])))
    return result
