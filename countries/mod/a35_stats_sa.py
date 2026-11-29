"""Stats SA COICOP monthly release ZIP, located with the South African national SDDS index."""
import csv
import datetime
import io
import json
import re
import zipfile
from functools import lru_cache
import a35_anz
import fiscal_xlsx


def discover(body,row):
    dates=[r['ValueDate'][:10] for r in json.loads(body)
           if r.get('TsCode')==row['params']['locator'] and r.get('TheValue') is not None]
    date=datetime.date.fromisoformat(max(dates))
    return row['params']['archive_template'].format(period=date.strftime('%Y%m'))


@lru_cache(maxsize=1)
def workbook(body):
    with zipfile.ZipFile(io.BytesIO(body)) as src:
        name=next(s for s in src.namelist() if s.lower().endswith('.xlsx'))
        return fiscal_xlsx.rows(src.read(name),'Excel table from 2008')


def parse(body,row):
    r=workbook(body);p=row['params']
    values=next(x for x in r if x.get('C')==p['series'])
    points={}
    for col,tag in r[0].items():
        m=re.fullmatch(r'MO(\d\d)(\d{4})',tag)
        if m and values.get(col,'') not in ('','..'):
            points[a35_anz.period_end(int(m[2]),int(m[1]))]=float(values[col])
    result=[]
    for date,value in points.items():
        stamp=datetime.date.fromisoformat(date)
        y,m=divmod(stamp.year*12+stamp.month-1-p['months'],12)
        old=points.get(a35_anz.period_end(y,m+1))
        if old:result.append((date,(value/old-1)*100))
    return sorted(result)
