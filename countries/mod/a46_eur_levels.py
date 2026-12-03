"""Read national Swiss quarterly GDP, Spanish bulletin CSVs and weekly central-bank balance sheet items."""
import calendar
import csv
import io
import re
import zipfile
from collections import defaultdict
from datetime import date, datetime, timedelta

SPANISH_MONTHS = 'ENE FEB MAR ABR MAY JUN JUL AGO SEP OCT NOV DIC'.split()


def parse(body,row):
    p=row['params']
    kind=p['kind']
    if kind=='buba':
        result=[]
        for r in csv.reader(io.StringIO(body.decode('utf-8-sig'))):
            if not r or not re.fullmatch(r'\d{4}-\d{2}',r[0]) or not r[1] or r[1]=='.':continue
            year,month=map(int,r[0].split('-'));result.append((date(year,month,calendar.monthrange(year,month)[1]).isoformat(),float(r[1])))
        return result
    if kind=='buba_sectors':
        records=csv.reader(io.StringIO(body.decode('utf-8-sig')))
        fields=next(records)
        codes=p['codes']
        columns=[fields.index(code) for code in codes]
        result=[]
        for r in records:
            if not r or not re.fullmatch(r'\d{4}-\d{2}',r[0]):continue
            if any(r[col] in ('','.','..') for col in columns):continue
            year,month=map(int,r[0].split('-'))
            result.append((date(year,month,calendar.monthrange(year,month)[1]).isoformat(),sum(float(r[col]) for col in columns)))
        return result
    if kind=='bdi':
        with zipfile.ZipFile(io.BytesIO(body)) as z:
            data=z.read(p['cube']+'_DATA.csv').decode('utf-8-sig')
        return [(r['DATA_OSS'].replace('/','-'),float(r[p['code']])) for r in csv.DictReader(io.StringIO(data),delimiter=';') if r[p['code']] not in ('','..')]
    if kind=='seco_nominal':
        records=csv.DictReader(io.StringIO(body.decode('utf-8-sig')))
        result=[]
        for item in records:
            if (item['structure'],item['type'],item['seas_adj'])!=('gdp','nom','na'):continue
            d=date.fromisoformat(item['date'])
            month=d.month+2
            result.append((date(d.year,month,calendar.monthrange(d.year,month)[1]).isoformat(),float(item['value'])))
        return result
    if kind=='bde':
        records=csv.reader(io.StringIO(body.decode('latin1')))
        column=next(records).index(p['code'])
        result=[]
        for r in records:
            label=r[0].split()
            if len(label)!=2 or label[0] not in SPANISH_MONTHS or not label[1].isdigit() or r[column] in ('','_','..'):continue
            year=int(label[1]);month=SPANISH_MONTHS.index(label[0])+1
            result.append((date(year,month,calendar.monthrange(year,month)[1]).isoformat(),float(r[column])))
        return result
    if kind=='boe_base':
        rs=csv.DictReader(io.StringIO(body.decode('utf-8-sig')))
        return [(datetime.strptime(x['DATE'],'%d %b %Y').date().isoformat(),float(x['RPWB55A'])+float(x['RPWB56A'])) for x in rs if x.get('RPWB55A') and x.get('RPWB56A')]
    if kind=='ecb_weekly':
        points=defaultdict(dict)
        for x in csv.DictReader(io.StringIO(body.decode('utf-8-sig'))):
            if x['BS_ITEM'] not in p['items'] or not x.get('OBS_VALUE'):continue
            year,week=map(int,x['TIME_PERIOD'].split('-W'))
            key=date.fromisocalendar(year,week,5).isoformat()
            points[key][x['BS_ITEM']]=float(x['OBS_VALUE'])
        return [(d,sum(v.values())/p.get('divisor',1)) for d,v in sorted(points.items()) if set(v)==set(p['items'])]
    raise ValueError('Unknown A46 national source '+kind)
