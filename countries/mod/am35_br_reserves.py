"""Brazil IRFCL national reserves on the international-liquidity FX definition."""
import calendar
import datetime
from xml.etree import ElementTree as ET

def parse(body,row):
    components={}
    for series in ET.fromstring(body).iter():
        code=series.get('INDICATOR')
        if (not series.tag.endswith('Series') or code not in ('RAFAFX_USD','RAFAO_USD')
            or series.get('FREQ')!='M' or series.get('REF_AREA')!='BR' or series.get('COUNTERPART_AREA')!='_Z'):
            continue
        if code in components or series.get('UNIT_MULT')!='6':
            raise ValueError('Unexpected BCB reserve units or duplicate sector')
        values={}
        for obs in series:
            value=obs.get('OBS_VALUE')
            if value is None:continue
            period=obs.get('TIME_PERIOD');year,month=map(int,period.split('-'))
            date=datetime.date(year,month,calendar.monthrange(year,month)[1]).isoformat()
            if date in values:raise ValueError('Duplicate BCB reserve month')
            values[date]=float(value)
        components[code]=values
    if set(components)!={'RAFAFX_USD','RAFAO_USD'}:raise ValueError('Missing national reserve component')
    fx=components['RAFAFX_USD'];other=components['RAFAO_USD']
    if set(fx)!=set(other):raise ValueError('Different available months for reserve components')
    return [(date,(fx[date]+other[date])/1000) for date in sorted(fx)]
