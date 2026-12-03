"""Original RBI DBIE stocks, published as INR crore, emitted in INR trillion."""
import csv
import calendar
from datetime import datetime
import io
from a36_rbi_money import _history

def parse(body,row):
    concept=row['params']['code']
    if concept == 'M3':
        return [(d.isoformat(),v/100000) for d,v in sorted(_history(body,'M3').items())]
    if concept == 'nonfood':
        monthly={}
        for rec in csv.DictReader(io.StringIO(body.decode('utf-8-sig'))):
            if rec.get('tab')!='Report 1':
                continue
            try:
                dt=datetime.strptime(rec['c1'].strip(),'%b %d, %Y').date()
            except ValueError:
                continue
            raw=rec['c26'].replace(',','').strip()
            if raw in ('','-'):
                continue
            value=float(raw)
            if value<=0:
                raise ValueError('Negative outstanding Indian non-food credit')
            year,month=dt.year,dt.month
            key=(year,month)
            if key not in monthly or dt>=monthly[key][0]:
                monthly[key]=(dt,value)
        if not monthly:
            raise ValueError('Missing Indian SCB section 42 returns')
        latest=max(monthly)
        result=[]
        for key,(dt,v) in sorted(monthly.items()):
            end=dt.replace(day=calendar.monthrange(*key)[1])
            if (end-dt).days>13 or (key==latest and dt.day<=15):
                continue
            result.append((end.isoformat(),v/100000))
        return result
    if concept != 'reserve':
        raise ValueError('Unknown RBI stock')
    values={}
    seen_header=False
    for rec in csv.DictReader(io.StringIO(body.decode('utf-8-sig'))):
        if rec['tab']!='Report 1 (1)':
            continue
        if rec['c2'].strip()=='Reserve Money':
            seen_header=True
            continue
        if not seen_header:
            continue
        try:
            date=datetime.strptime(rec['c1'].strip(),'%d %b %Y').date().isoformat()
        except ValueError:
            continue
        values[date]=float(rec['c2'].replace(',',''))/100000
    if not values:
        raise ValueError('Missing DBIE reserve money series, crore report')
    return sorted(values.items())
