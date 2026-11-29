"""Read quarterly endpoints from the BSP's whole-banking-system monthly regulatory archive."""
from datetime import date,timedelta
from fiscal_xlsx import rows

def parse(body,row):
    sheet=rows(body,'PBS PI')
    labels={r.get('B') for r in sheet}
    if 'Philippine Banking System' not in labels or 'amounts in thousand Pesos, ratios in percent (%)' not in labels:
        raise ValueError('BSP sector or units changed')
    date_row=next(r for r in sheet if r.get('B')=='Selected Accounts')
    key=row['params']['ratio']
    components={'npl_gross_to_tlp_gross':('npl_gross','tlp_gross'),'loans_to_deposit':('tlp_gross','deposit_liab')}
    numerator,denominator=components[key]
    index=next(i for i,r in enumerate(sheet) if r.get('A')==key)
    ratio,num,den=sheet[index:index+3]
    if num.get('A')!=numerator or den.get('A')!=denominator:raise ValueError('BSP ratio components changed')
    points=[]
    for column,text in date_row.items():
        if not text.isdigit():continue
        day=date(1899,12,30)+timedelta(days=int(text))
        if day.month%3 or (day+timedelta(days=1)).day!=1:continue
        value=ratio.get(column,'')
        if value in ('','-','...'):continue
        observed=float(value)
        if abs(observed-100*float(num[column])/float(den[column]))>.003:raise ValueError('BSP ratio does not reconcile to source amounts')
        points.append((day.isoformat(),observed))
    return sorted(points)
