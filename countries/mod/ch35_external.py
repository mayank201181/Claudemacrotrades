"""SNB original quarterly BoP transactions and Federal Reserve Board monthly CHF per US dollar."""
import csv,calendar,io,statistics
from datetime import date

def discover(body,row):
    p=row['params']
    text=body.decode('utf-8-sig')
    if '"CubeId";"'+p['cube']+'"' not in text:
        raise ValueError('Unexpected SNB cube')
    text=text[text.index('"Date";'):]
    native={}
    for x in csv.DictReader(io.StringIO(text),delimiter=';'):
        if (x['D0'],x.get('D1'))!=(p['d0'],p.get('d1')) or not x['Value']:continue
        native[x['Date']]=float(x['Value'])
    if not native:raise ValueError('SNB component missing')
    row['_franc_millions']=native
    return p['fx_url']

def parse(body,row):
    rs=csv.reader(io.StringIO(body.decode('utf-8-sig')));cols=None;fx={}
    for x in rs:
        if x and x[0]=='Time Period':cols=x.index(row['params']['fx_code']);continue
        if cols is None or len(x)<=cols or x[cols] in ('','NA','ND'):continue
        y,m=map(int,x[0].split('-'));fx[y,m]=float(x[cols])
    data={}
    for d,n in row['_franc_millions'].items():
        year,quarter=map(int,d.split('-Q'));m=quarter*3
        if all((year,month) in fx for month in range(m-2,m+1)):
            e=statistics.mean(fx[year,mm] for mm in range(m-2,m+1))
            data[date(year,m,calendar.monthrange(year,m)[1]).isoformat()]=n/(1000*e)
    return sorted(data.items())
