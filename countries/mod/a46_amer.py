"""National reserve, money and credit measures for the Americas."""
import calendar
import csv
import io
import json
import re
import zipfile
import xml.etree.ElementTree as ET
from datetime import date,timedelta
from functools import lru_cache
from am35 import mexican_table

def month_end(year,month):
    return date(year,month,calendar.monthrange(year,month)[1]).isoformat()
def end_month(label,quarter=False):
    y,m=map(int,label[:7].split('-'))
    return month_end(y,m+2 if quarter else m)
def transform(history,operation,breaks=()):
    if operation=='value':
        return sorted(history.items())
    result=[]
    for day,value in sorted(history.items()):
        y,m=map(int,day[:7].split('-'))
        base=(date.fromisoformat(day)-timedelta(weeks=52)).isoformat() if operation=='year_week' else month_end(y-1,m)
        if base not in history or history[base]<=0 or any(base[:7]<stop<=day[:7] for stop in breaks):
            continue
        result.append((day,100*(value/history[base]-1)))
    return result

@lru_cache(maxsize=2)
def fed_archive(body,code):
    values={}
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        filename=next(n for n in z.namelist() if n.endswith('_data.xml'))
        with z.open(filename) as f:
            selected=False
            for event,node in ET.iterparse(f,events=('start','end')):
                tag=node.tag.rsplit('}',1)[-1]
                if event=='start' and tag=='Series':
                    selected=node.get('SERIES_NAME')==code
                elif event=='end':
                    if selected and tag=='Obs' and node.get('OBS_VALUE'):
                        v=node.get('OBS_VALUE')
                        if v not in ('ND','NA','NC','.'):
                            d=node.get('TIME_PERIOD')
                            if len(d)==7:d=end_month(d)
                            val=float(v)
                            if d in values and values[d]!=val:raise ValueError('Discordant repeated Fed series')
                            values[d]=val
                    node.clear()
    if not values:raise ValueError('No Fed observations for '+code)
    return values

def parse(body,row):
    p=row['params'];kind=p['kind'];code=p['code'];method=p.get('operation','value')
    if kind=='frb_xml':
        obs=fed_archive(body,code)
    elif kind=='frb_csv':
        rr=csv.reader(io.StringIO(body.decode('utf-8-sig')))
        ids=next(r for r in rr if r and r[0]=='Time Period')
        col=ids.index(code);obs={end_month(r[0]):float(r[col]) for r in rr if r and r[col] not in ('','ND','NA','.')}
    elif kind=='can_valet':
        j=json.loads(body)
        if code not in j['seriesDetail']:raise ValueError('Invalid Bank of Canada series')
        obs={(r['d'] if p.get('weekly') else end_month(r['d'])):float(r[code]['v']) for r in j['observations'] if r.get(code,{}).get('v') not in ('',None)}
    elif kind=='can_zip':
        with zipfile.ZipFile(io.BytesIO(body)) as z:
            name=next(n for n in z.namelist() if n.endswith('.csv') and 'MetaData' not in n)
            with z.open(name) as f:
                rows=csv.DictReader(io.TextIOWrapper(f,encoding='utf-8-sig'))
                if p.get('addends'):
                    weights=p['addends']
                    parts={key:{} for key in weights}
                    for r in rows:
                        if r['VECTOR'] in weights and r['VALUE']:
                            parts[r['VECTOR']][end_month(r['REF_DATE'])]=float(r['VALUE'])
                    dates=set.intersection(*(set(hist) for hist in parts.values()))
                    obs={d:sum(weights[key]*hist[d] for key,hist in parts.items()) for d in dates}
                else:
                    obs={end_month(r['REF_DATE'],p.get('quarter',False)):float(r['VALUE']) for r in rows if r['VECTOR']==code and r['VALUE']}
    elif kind=='bcb_sgs':
        obs={}
        for item in json.loads(body):
            d,m,y=map(int,item['data'].split('/'));day=month_end(y,m)
            if day>=p.get('from','') and item.get('valor') is not None and float(item['valor'])>0:obs[day]=float(item['valor'])/p.get('divisor',1)
    elif kind=='banxico':
        obs=dict(mexican_table(body,code))
        if method=='real':
            cpi=dict(mexican_table(body,'SP1'));obs={d:v/cpi[d] for d,v in obs.items() if d in cpi and cpi[d]>0};method='year'
    elif kind=='ibge':
        j=json.loads(body)[0]['resultados'][0]['series']
        if len(j)!=1:raise ValueError('Expected a single national GDP series')
        obs={month_end(int(d[:4]),int(d[-2:])*3):float(v) for d,v in j[0]['serie'].items() if v not in ('-','..','...','X')}
    else:raise ValueError('Unknown national feed')
    if not obs:raise ValueError('Empty national series '+code)
    if p.get('output_divisor'):
        obs={d:v/p['output_divisor'] for d,v in obs.items()}
    if p.get('chain'):
        idx={};value=100;previous=None
        for day,rate in sorted(obs.items()):
            y,m=map(int,day[:7].split('-'));serial=y*12+m
            if previous is not None and serial!=previous+1:raise ValueError('Gap in break-adjusted Fed monthly growth')
            value*=1+rate/1200;idx[day]=value;previous=serial
        obs=idx
    return transform(obs,method,p.get('breaks',[]))
