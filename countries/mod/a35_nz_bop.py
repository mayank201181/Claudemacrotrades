"""Stats NZ balance of payments, joined to national NZD/USD or current-price GDP."""
import calendar
import csv
import datetime
import io
import zipfile
from collections import defaultdict
from statistics import mean
import a35_anz


def discover(body, row):
    bp = row['params']
    p = dict(kind='nz', file=bp['bop_file'])
    if bp['denominator']=='gdp':
        row['_gdp_file'] = a35_anz.discover(body, {**row,'params':dict(kind='nz', file=bp['gdp_file'])})
    return a35_anz.discover(body, {**row, 'params':p})


def table(body):
    """The release CSV. From the September 2026 quarter Stats NZ posts it inside a zip."""
    if not body.startswith(b'PK'):
        return body
    with zipfile.ZipFile(io.BytesIO(body)) as archive:
        names = [n for n in archive.namelist() if n.lower().endswith('.csv')]
        if len(names) != 1:
            raise ValueError('Expected one CSV in the Stats NZ balance of payments archive')
        return archive.read(names[0])


def discover_second(body, row):
    p = row['params']
    lines = defaultdict(dict)
    lookup = p['series']
    for r in csv.DictReader(io.TextIOWrapper(io.BytesIO(table(body)),encoding='utf-8-sig')):
        code = r['Series_reference']
        if code not in lookup or r['Data_value'] in ('','NA','..'):
            continue
        year, month = map(int, r['Period'].split('.'))
        lines[a35_anz.period_end(year, month)][code] = float(r['Data_value'])
    row['_numerator'] = {date:sum(lookup[k]*v for k,v in legs.items())
                         for date,legs in lines.items() if legs.keys()==lookup.keys()}
    return row['_gdp_file'] if p['denominator']=='gdp' else p['fx_url']


def parse(body, row):
    p = row['params']
    numbers = row['_numerator']
    if p['denominator']=='gdp':
        gdp = a35_anz.raw_series(body, dict(kind='nz',series=p['gdp_code']))
        return sorted((date,num/gdp[date]*100) for date,num in numbers.items() if gdp.get(date))
    fx = a35_anz.fed_monthly(body, p['fx_code'])
    months = defaultdict(dict)
    for date, value in fx.items():
        t=datetime.date.fromisoformat(date)
        quarter=a35_anz.period_end(t.year,(1+(t.month-1)//3)*3)
        months[quarter][t.month]=value
    return sorted((date,num*mean(months[date].values())/1000)
                  for date,num in numbers.items() if len(months[date])==3)
