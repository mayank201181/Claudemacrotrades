"""National Canadian tables, the University of Michigan, and identified regional releases."""
import calendar,csv,io,json
from datetime import date,datetime

def end(y,m):
    return date(y,m,calendar.monthrange(y,m)[1]).isoformat()
def parse(content,row):
    p=row['params'];kind=p['kind']
    if kind=='statcan':
        records=csv.DictReader(io.StringIO(content.decode('utf-8-sig')))
        points={}
        for r in records:
            if r['VECTOR']!=p['vector'] or not r['VALUE']: continue
            y,m=map(int,r['REF_DATE'].split('-')[:2])
            if p.get('quarter'):m+=2
            points[y,m]=float(r['VALUE'])
        for (y,m),v in sorted(points.items()):
            if p.get('transform')=='yoy':
                if (y-1,m) not in points:continue
                v=(v/points[y-1,m]-1)*100
            yield end(y,m),v
    elif kind=='michigan':
        for r in csv.DictReader(io.StringIO(content.decode('utf-8-sig'))):
            yield end(int(r['YYYY']),datetime.strptime(r['Month'],'%B').month),float(r['ICS_ALL'])
    else:raise ValueError('Unknown A36 American publisher series '+kind)
