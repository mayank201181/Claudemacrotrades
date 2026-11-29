"""Brazil's PNAD Contínua employment change across non-overlapping survey quarters."""
import calendar
import json
from datetime import date

def parse(body,row):
    data=json.loads(body)
    if len(data)!=1 or len(data[0]['resultados'])!=1:
        raise ValueError('Unexpected PNAD classification count')
    record=data[0]
    if str(record['id'])!='4090' or 'Mil pessoas' not in record['unidade']:
        raise ValueError('PNAD person-scale/measure changed')
    result=record['resultados'][0]
    series=result['series']
    if len(series)!=1 or str(series[0]['localidade']['id'])!='1':
        raise ValueError('Expected IBGE Brasil total')
    levels={}
    for key,raw in series[0]['serie'].items():
        year,month=int(key[:4]),int(key[4:])
        if month not in (3,6,9,12) or raw in ('-','...','..','X',''):
            continue
        levels[year*4+month//3-1]=float(raw)*1000
    out=[]
    for period,value in sorted(levels.items()):
        if period-1 not in levels:continue
        year,q0=divmod(period,4);month=(q0+1)*3
        out.append((date(year,month,calendar.monthrange(year,month)[1]).isoformat(),value-levels[period-1]))
    return out

def mexico(body,row):
    data=json.loads(body)
    if len(data)!=1 or len(data[0]['Data'])!=1:
        raise ValueError('Unexpected ENOE row count')
    chart=data[0]['Data'][0];meta=chart['MetaData']
    if meta['Indicador']!='446565' or meta['Unit']!='Número de personas' or meta['Freq']!='Trimestral' or meta['Name']!='Ocupada':
        raise ValueError('Unexpected INEGI indicator, unit or frequency')
    levels={}
    for obs in chart['Serie']['Obs']:
        year,quarter=map(int,obs['TimePeriod'].split('/'))
        if obs['CurrentValue'] is None:continue
        levels[year*4+quarter-1]=float(obs['CurrentValue'])
    out=[]
    for t,v in sorted(levels.items()):
        y,q0=divmod(t,4);month=(q0+1)*3
        # INEGI identifies Q2 2020 as telephone ETOE, Q3 2020–Q4 2022 as ENOE Nueva Edición.
        if t-1 not in levels or (y,q0+1) in ((2020,2),(2020,3),(2023,1)):continue
        out.append((date(y,month,calendar.monthrange(y,month)[1]).isoformat(),v-levels[t-1]))
    return out
