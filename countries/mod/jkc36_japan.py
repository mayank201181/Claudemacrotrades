"""Official Bank of Japan time-series API and e-Stat dashboard monthly observations."""
import calendar,json
from datetime import date

def month_end(year, month):
    return date(year, month, calendar.monthrange(year, month)[1]).isoformat()

def parse(content, row):
    data=json.loads(content)
    p=row['params']
    if p['format']=='boj':
        if data.get('NEXTPOSITION') is not None:
            raise ValueError('BOJ returned incomplete paginated series')
        series=next(x for x in data['RESULTSET'] if x['SERIES_CODE']==p['series'])
        periods=series['VALUES']['SURVEY_DATES']
        for d,v in zip(periods,series['VALUES']['VALUES'],strict=True):
            if v is not None:
                year,period=divmod(int(d),100)
                yield month_end(year,period*(3 if p['quarterly'] else 1)),float(v)
        return
    for item in data['GET_STATS']['STATISTICAL_DATA']['DATA_INF']['DATA_OBJ']:
        v=item['VALUE']
        if v['@cycle']=='1' and v['@isSeasonal']=='1' and v['@regionCode']=='00000' and v['@indicator']==p['series']:
            day=v['@time']
            if v.get('$') not in ('','***','-','X',None):
                yield month_end(int(day[:4]),int(day[4:6])),float(v['$'])
