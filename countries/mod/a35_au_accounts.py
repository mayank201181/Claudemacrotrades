"""ABS original trade and balance-of-payments flows in USD and current-account share."""
import csv
import math
from datetime import date
import io
from collections import defaultdict
from statistics import mean
import a35_anz


def discover(body, row):
    p = row['params']
    row['_native'] = a35_anz.raw_series(body, dict(kind='abs',series=p['series']))
    return p['second_url']


def parse(body, row):
    p = row['params']
    native = row['_native']
    if p['denominator']=='gdp':
        gdp = a35_anz.raw_series(body, dict(kind='abs',series=p['gdp_code']))
        return sorted((d,n/gdp[d]*100) for d,n in native.items() if gdp.get(d))
    reader = csv.reader(io.TextIOWrapper(io.BytesIO(body),encoding='utf-8-sig'))
    # FRED EXUSAL republishes the Fed G.5 monthly mean in USD per AUD.
    # ABS supplies AUD millions. Use a period key, never forward fill an FX rate.
    if p['fx_code'] != 'EXUSAL' or next(reader, []) != ['observation_date', 'EXUSAL']:
        raise ValueError('Missing Fed G.5 EXUSAL (USD per AUD) monthly column')
    monthly = {}
    for record in reader:
        if not record:
            continue
        stamp, rate = record
        if rate in ('', '.', 'NA'):
            continue
        d = date.fromisoformat(stamp)
        value = float(rate)
        if d.day != 1 or value <= 0 or not math.isfinite(value) or (d.year, d.month) in monthly:
            raise ValueError('Invalid EXUSAL month or value')
        monthly[d.year, d.month] = value
    if not monthly:
        raise ValueError('No EXUSAL observations')
    grouped=defaultdict(dict)
    for (y,m),val in monthly.items():
        last=(1+(m-1)//3)*3 if p['period']=='Q' else m
        grouped[a35_anz.period_end(y,last)][m]=val
    need=3 if p['period']=='Q' else 1
    return sorted((d,n*p['sign']*mean(grouped[d].values())/1000)
                  for d,n in native.items() if len(grouped[d])==need)
