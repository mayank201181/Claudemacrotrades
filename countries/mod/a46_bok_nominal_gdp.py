"""Seasonally adjusted Korean expenditure GDP at current prices; BoK ECOS quarterly flows."""
import calendar
from datetime import date
import json
from pathlib import Path
from urllib.parse import urlsplit
from pub35_aux import request

def series(body):
    rows=json.loads(body)['StatisticSearch']['row'];result={}
    for r in rows:
        if r['STAT_CODE']!='200Y107' or r['ITEM_NAME1']!='Expenditure on GDP' or r['UNIT_NAME']!='Bil.Won':
            raise ValueError('Unexpected Korean quarterly national account definition or unit')
        y,q=r['TIME'].split('Q');year,month=int(y),int(q)*3
        result[date(year,month,calendar.monthrange(year,month)[1]).isoformat()]=float(r['DATA_VALUE'])/1000
    return result

def geturl(source,stat,item,start,end):
    return source.split('/api/')[0]+f'/api/StatisticSearch/sample/json/en/1/10/{stat}/Q/{start}/{end}/{item}'

def discover(body,row):
    r=next(r for r in json.loads(body)['StatisticItemList']['row'] if r['ITEM_NAME']=='Expenditure on GDP' and r['CYCLE']=='Q')
    year=int(r['END_TIME'][:4])
    row['params']['_stat']=r['STAT_CODE'];row['params']['_item']=r['ITEM_CODE']
    return geturl(row['url'],r['STAT_CODE'],r['ITEM_CODE'],f'{year-1}Q1',r['END_TIME'])

def parse(body,row):
    recent=series(body);archive=json.loads(Path(__file__).with_name('a46_bok_gdp_history.json').read_text())
    cutoff=max(archive);first=min(recent)
    if first[:7]>cutoff[:7] and int(first[:4])>int(cutoff[:4]):
        y0=int(cutoff[:4])
        for y in range(y0,int(first[:4])+1,2):
            u=geturl(row['url'],row['params']['_stat'],row['params']['_item'],f'{y}Q1',f'{y+1}Q4')
            archive.update(series(request('GET',u)))
    return sorted({**archive,**recent}.items())
