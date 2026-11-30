"""Explicit national monetary, output, trade and labour series with calendar-aligned changes."""
import calendar,csv,io,json,zipfile
import xml.etree.ElementTree as ET
from datetime import date

def end(n):
    y,m=divmod(n,12);m+=1
    return date(y,m,calendar.monthrange(y,m)[1]).isoformat()
def parse(data,row):
    p=row['params']; kind=p['kind']; values={}
    if kind=='sgs':
        for x in json.loads(data):
            _,m,y=map(int,x['data'].split('/'))
            values[y*12+m-1]=float(x['valor'])
    elif kind=='statcanzip':
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            sheet=next(i for i in archive.namelist() if i.endswith('.csv') and 'Meta' not in i and 'metadata' not in i.lower())
            with archive.open(sheet) as raw:
                for r in csv.DictReader(io.TextIOWrapper(raw,encoding='utf-8-sig')):
                    if r['VECTOR']!=p['vector'] or not r['VALUE']:continue
                    y,m=map(int,r['REF_DATE'].split('-'));values[y*12+m-1]=float(r['VALUE'])
    elif kind=='enoe':
        chart=json.loads(data)[0]['Data'][0]
        if chart['MetaData']['Name']!='Ocupada' or chart['MetaData']['Indicador']!=p['code']:raise ValueError('ENOE selector changed')
        for x in chart['Serie']['Obs']:
            if not x['CurrentValue']:continue
            y,q=map(int,x['TimePeriod'].split('/'));values[y*12+q*3-1]=float(x['CurrentValue'])
    elif kind=='banxico_m4':
        from am35 import mexican_table
        prices=dict(mexican_table(data,p['deflator']))
        for day,amount in mexican_table(data,p['money']):
            if day not in prices:continue
            y,m,_=map(int,day.split('-'));values[y*12+m-1]=amount/prices[day]
        p={**p,'lag':12}
    elif kind=='bise_m':
        chart=json.loads(data)[0]['Data'][0]
        meta=chart['MetaData']
        if meta['Name']!=p['name'] or meta['Indicador']!=p['code']:raise ValueError('INEGI selector changed')
        for x in chart['Serie']['Obs']:
            if not x['CurrentValue']:continue
            y,m=map(int,x['TimePeriod'].split('/'));values[y*12+m-1]=float(x['CurrentValue'])
    elif kind=='infolaboral':
        chart=json.loads(data)
        dims={d['code']:d['label'] for d in chart['stub']}
        if dims!={'Indicador':[p['label']],'Área geográfica':['Nacional'],'Sexo':['Total'],'Tipo de dato':['Valores absolutos']} or chart['rowCount']!=1:
            raise ValueError('Unexpected national employment survey dimensions')
        periods=chart['heading'][0]['label']
        if len(periods)!=len(chart['data']):raise ValueError('Incomplete quarterly employment history')
        for period,obs in zip(periods,chart['data']):
            y,q=period.split()
            try:v=float(obs['value'])
            except (TypeError, ValueError):continue
            values[int(y)*12+int(q.rstrip('T'))*3-1]=v
    elif kind=='boc_q':
        for x in json.loads(data)['observations']:
            if p['code'] not in x:continue
            y,m,_=map(int,x['d'].split('-'));values[y*12+m+1]=float(x[p['code']]['v'])
    elif kind=='nipaq':
        for r in csv.reader(io.StringIO(data.decode('utf-8-sig'))):
            if r[0]!=p['code']:continue
            y,q=map(int,r[1].split('Q'));values[y*12+q*3-1]=float(r[2].replace(',',''))
    elif kind=='emec':
        root=ET.fromstring(data)
        if root.findtext('.//Nemonic')!='VENMEN_M_D':raise ValueError('Wrong INEGI series')
        for x in root.findall('.//Obs'):
            y,m=map(int,x.get('TimePeriod').split('/'));values[y*12+m-1]=float(x.get('CurrentValue'))
    else:raise ValueError('Unknown source')
    lag=p.get('lag',0)
    for n,v in sorted(values.items()):
        if lag:
            if n-lag not in values:continue
            if p.get('gap')=='enoe' and (end(n)=='2020-06-30' or end(n-lag)=='2020-06-30'):continue
            x=values[n-lag];v=(v-x)/p['divisor'] if 'divisor' in p else 100*(v/x-1)
        yield end(n),v
