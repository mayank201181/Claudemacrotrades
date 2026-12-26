"""Publisher alternatives to blocked FRED CSV legs. No private history.
G.17 month-end and SLOOS quarter-end labels map to period starts for these
two FRED series. A date convention is not an extra release or a delay.
"""
from datetime import date, datetime
from io import BytesIO
import math
import zipfile

from lxml import etree, html
import requests

from check_feeds import CEILING, lagged, monthly, rows, series, text_rows, write
from daily import capture
import publishers as pub

FED = {
    ('G17','IP_MAJOR_INDUSTRY_GROUPS','IP.B50001.S'):('industrial_production','annual'),
    ('G17','CAPUTL','CAPUTL.B50001.S'):('capacity_utilisation','level'),
    ('G19','CCOUT','DTCTL.M'):('consumer_credit','annual'),
    ('H41','H41','RESPPMA_N.WW'):('cb_balance_sheet','52 weeks'),
    ('SLOOS','','SUBLPDCILS_N.Q'):('bank_lending_survey','level'),
}


def receipt(key,source,code,unit,op,values,info):
    target = series[key]
    d = target['observation_date']
    last = max(x for x in values if x<=CEILING)
    matched = d in values and math.isclose(target['value'], values[d], abs_tol=.000051, rel_tol=1e-10)
    result = 'feed_newer' if last>d else 'feed_older' if last<d else 'match' if matched else 'different'
    return dict(key=key,source=source,code=code,raw_unit=unit,transform=op,old=d,latest=last,
                comparison=result,matched=matched,utc=info['fetch_utc'],digest=info['sha256'][:16])


def fed():
    for rel in sorted(set(k[0] for k in FED)):
        url=f'https://www.federalreserve.gov/datadownload/Output.aspx?rel={rel}&filetype=zip'
        b,m=capture(url)
        with zipfile.ZipFile(BytesIO(b)) as z, z.open(rel+'_data.xml') as f:
            for _,x in etree.iterparse(f,tag='{*}Series'):
                code=x.get('SERIES_NAME')
                group='' if rel=='SLOOS' else x.getparent().get('id')
                rule = FED.get((rel,group,code))
                if rule:
                    name,op=rule
                    data={}
                    for v in x:
                        if not v.get('TIME_PERIOD') or v.get('OBS_STATUS')!='A':
                            continue
                        dt=date.fromisoformat(v.get('TIME_PERIOD'))
                        if name=='industrial_production':
                            dt=dt.replace(day=1)
                        if name=='bank_lending_survey':
                            dt=dt.replace(month=dt.month-2,day=1)
                        data[dt.isoformat()]=float(v.get('OBS_VALUE'))
                    if name=='bank_lending_survey':
                        assert 'tightening standards for C&I loans to large and middle-market' in ' '.join(x.itertext())
                    if op!='level':
                        data=lagged(data,12,week=op=='52 weeks')
                    yield receipt('United States/'+name,rel,code,x.get('UNIT'),op,data,m)
                x.clear()


def oecd():
    url = rows['France/yield_10y']['url'].replace('DEU+FRA+ITA+ESP','AUS+MEX+KOR+ZAF')
    body,m=capture(url)
    for iso,c in [('AUS','Australia'),('MEX','Mexico'),('KOR','South Korea'),('ZAF','South Africa')]:
        values = {}
        for r in text_rows(body):
            if r['REF_AREA']!=iso or r['MEASURE']!='IRLT' or r['UNIT_MEASURE']!='PA' or not r['OBS_VALUE']:
                continue
            day=monthly(r['TIME_PERIOD'])
            assert day not in values and r['FREQ']=='M'
            values[day]=float(r['OBS_VALUE'])
        yield receipt(c+'/yield_10y','OECD FINMARK',iso+'.M.IRLT.PA','percent per annum','monthly mean',values,m)


def gasoline():
    pub.ALLOWED.add('www.eia.gov')
    code='EMM_EPMR_PTE_NUS_DPG'
    body,m=capture(f'https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s={code}&f=W')
    tree=html.fromstring(body)
    assert 'Regular All Formulations Retail Gasoline Prices' in tree.findtext('.//title')
    values={}
    for month in tree.xpath('//td[@class="B6"]'):
        year = month.text_content().strip().split('-')[0]
        for day in month.getparent().xpath('./td[@class="B5"]'):
            date_label=day.text_content().strip()
            if date_label and day.getnext() is not None:
                amount=day.getnext().text_content().strip()
                if amount.replace('.','').isdigit():
                    dt=datetime.strptime(year+'-'+date_label,'%Y-%m/%d')
                    values[dt.date().isoformat()]=float(amount)
    return receipt('United States/retail_fuel_price','US EIA',code,'USD per gallon',
                   '52 weeks',lagged(values,12,week=True),m)


if __name__=='__main__':
    requests.sessions.Session.send = pub.restricted_send
    checks=sorted([gasoline(),*fed(),*oecd()],key=lambda r:r['key'])
    assert len(checks)==len(FED)+5
    write('alternatives.csv', checks)
    for r in checks:
        print(r['key'],r['comparison'])
