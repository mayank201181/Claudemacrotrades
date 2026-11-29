"""ONS gross external debt stock by original maturity, converted with BoE quarter-end FX."""
import calendar,csv,io
from datetime import date,datetime
from decimal import Decimal,InvalidOperation
from xml.etree import ElementTree as ET

def discover(body,row):
    params=row['params'];sectors={}
    for line in ET.fromstring(body).iter('Series'):
        code=line.get('INDICATOR')
        if code not in params['codes']:continue
        if line.get('FREQ')!='Q' or line.get('REF_AREA')!='GB' or line.get('DATA_DOMAIN')!='EXD':raise ValueError('Unexpected ONS series dimensions')
        values={}
        for observation in line.findall('Obs'):
            year,q=map(int,observation.get('TIME_PERIOD').split('-Q'))
            try:value=Decimal(observation.get('OBS_VALUE'))*(Decimal(10)**int(line.get('UNIT_MULT')))
            except InvalidOperation:continue
            if value.is_finite():values[(year,q)]=value
        sectors[code]=values
    if set(sectors)!=set(params['codes']):raise ValueError('One or more required UK debt sectors missing')
    keys=set.intersection(*(set(s) for s in sectors.values()))
    row['_ons_quarterly_stock']={k:sum(s[k] for s in sectors.values()) for k in keys}
    return params['fx_url']

def parse(body,row):
    stock=row['_ons_quarterly_stock'];output={}
    for cell in csv.DictReader(io.StringIO(body.decode('utf-8-sig'))):
        if not cell.get('XUQLUSS'):continue
        dt=datetime.strptime(cell['DATE'],'%d %b %Y');q=(dt.month-1)//3+1;k=(dt.year,q)
        if k not in stock:continue
        month=q*3;period=date(dt.year,month,calendar.monthrange(dt.year,month)[1]).isoformat()
        if period in output:raise ValueError('Duplicate Bank of England rate for quarter')
        output[period]=float(stock[k]*Decimal(cell['XUQLUSS']))
    return sorted(output.items())
