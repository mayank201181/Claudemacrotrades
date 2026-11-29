"""New Zealand gross official reserves excluding gold, SDR and IMF position, USD at last trading day."""
import calendar
import datetime
import re
import fiscal_xlsx


def monthend_fx(body):
    data=fiscal_xlsx.rows(body,'Data')
    column=next(c for c,v in data[1].items() if v=='United States dollar')
    out={}
    for row in data:
        dt=row.get('A','');rate=row.get(column,'')
        if not dt.isdigit() or rate in ('','-','NA'):continue
        stamp=datetime.date(1899,12,30)+datetime.timedelta(days=int(dt));month=stamp.strftime('%Y-%m')
        if month not in out or stamp.isoformat()>out[month][0]:out[month]=(stamp.isoformat(),float(rate))
    return out


def discover(body,row):
    row['_fx']=monthend_fx(body)
    return row['params']['current_daily']


def discover_second(body,row):
    row['_fx'].update(monthend_fx(body))
    return row['params']['e1']


def parse(body,row):
    tables=fiscal_xlsx.rows(body,'Treasury')
    assert 'Reserve' in tables[3].get('E','') and 'Special' in tables[3].get('F','') and 'Total' in tables[2].get('J','')
    result=[]
    for r in tables:
        if not r.get('A','').isdigit() or not all(r.get(c,'') for c in ['J','E','F']):continue
        d=datetime.date(1899,12,30)+datetime.timedelta(days=int(r['A']));tag=d.strftime('%Y-%m');end=datetime.date(d.year,d.month,calendar.monthrange(d.year,d.month)[1]).isoformat()
        if tag in row['_fx']:result.append((end,(float(r['J'])-float(r['E'])-float(r['F']))*row['_fx'][tag][1]/1000))
    return sorted(result)
