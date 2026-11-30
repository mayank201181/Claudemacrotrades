"""Publisher-labelled ONS series and SARB current account. Dates are reference-period ends."""
import calendar
import csv
import datetime
import io
import json
import re

def month_end(year, month):
    return datetime.date(year, month, calendar.monthrange(year,month)[1]).isoformat()

def parse(content,row):
    params=row['params']
    if params.get('source')=='sarb':
        records=json.loads(content)
        if not records or not all(x['Timeseries'].startswith('Current account balance (R millions, seasonally adjusted at annual rate)') for x in records):
            raise ValueError('SARB current-account identity changed')
        return sorted((x['Period'][:10],float(x['Value'])/1000) for x in records if x.get('Value') is not None)
    data=list(csv.reader(io.StringIO(content.decode('utf-8-sig'))))
    if not any(len(r)>1 and r[0]=='CDID' and r[1]==params['cdid'] for r in data):raise ValueError('ONS series code mismatch')
    points=[]
    for r in data:
        if len(r)!=2 or not re.fullmatch(r'\d{4} [A-Z]{3}',r[0]) or not r[1].strip():continue
        stamp=datetime.datetime.strptime(r[0],'%Y %b')
        y,m=divmod(stamp.year*12+stamp.month-1+params.get('month_offset',0),12)
        points.append((month_end(y,m+1),float(r[1])))
    return sorted(points)
