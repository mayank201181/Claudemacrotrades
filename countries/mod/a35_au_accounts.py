"""ABS original trade and balance-of-payments flows in USD and current-account share."""
import csv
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
    idx = None
    monthly = {}
    for record in reader:
        if not record:continue
        if record[0].strip()=='Time Period':
            idx = record.index(p['fx_code'])
            continue
        if idx is None or len(record)<=idx or record[idx] in ('','ND','NA'):continue
        y,m = map(int,record[0].strip().split('-'))
        monthly[(y,m)] = float(record[idx])
    grouped=defaultdict(dict)
    for (y,m),val in monthly.items():
        last=(1+(m-1)//3)*3 if p['period']=='Q' else m
        grouped[a35_anz.period_end(y,last)][m]=val
    need=3 if p['period']=='Q' else 1
    return sorted((d,n*p['sign']*mean(grouped[d].values())/1000)
                  for d,n in native.items() if len(grouped[d])==need)
