"""Quarterly national, current-price GDP, individual quarter flow, in domestic trillions."""
import calendar
from datetime import date
import json
from pathlib import Path
import re

def qdate(year,month):
    return date(year,month,calendar.monthrange(year,month)[1]).isoformat()

def indian_points(obj,base):
    points={}
    for rec in obj['data']:
        if rec['base_year']!=base or rec['unit']!='₹ Crore' or rec['indicator']!='Gross Domestic Product' or rec['frequency']!='Quarterly':
            raise ValueError('MoSPI quarterly GDP series or units changed')
        year=int(rec['year'][:4])
        q=int(rec['quarter'][1:])
        month=(q%4+1)*3
        if q==4:
            year+=1
        if rec['current_price'] is not None:
            points[qdate(year,month)]=float(rec['current_price'])/100000
    return points

def parse(body,row):
    p=row['params']
    data=json.loads(body)
    if p['economy']=='IN':
        current=indian_points(data,p['base'])
        archived=json.loads(Path(__file__).with_name('a46_mospi_gdp_history.json').read_text())
        if min(current)>archived['successor_first']:
            raise ValueError('MoSPI new-base data window has moved past historical anchor')
        return sorted({**archived['points'],**current}.items())
    if p['economy']!='CN' or not data.get('success'):
        raise ValueError('NBS GDP request unsuccessful')
    result={}
    for obs in data['data']:
        code=obs['code']
        if not re.fullmatch(r'\d{4}0[1-4]SS',code):
            continue
        cell=next((v for v in obs['values'] if v.get('_id')==p['series_id']),None)
        if cell is None or cell.get('du_name')!='亿元' or cell.get('da_name')!='全国' or '国内生产总值当季值' not in cell.get('i_showname',''):
            raise ValueError('NBS national current-price quarterly GDP identifier or units changed')
        val=cell.get('value')
        if val not in (None,'','-','--'):
            result[qdate(int(code[:4]),int(code[4:6])*3)]=float(val)/10000
    return sorted(result.items())
