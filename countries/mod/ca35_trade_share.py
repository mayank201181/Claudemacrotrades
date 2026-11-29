"""Statistics Canada customs exports to mainland China as a share of all destinations."""
import csv,calendar,io,zipfile
from datetime import date
def parse(body,row):
    values={}
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        filename=next(n for n in z.namelist() if n.endswith('.csv') and 'metadata' not in n.lower())
        with io.TextIOWrapper(z.open(filename),encoding='utf-8-sig') as stream:
            for r in csv.DictReader(stream):
                key=r['Principal trading partners']
                if key not in ('All countries','China') or r['GEO']!='Canada' or r['Trade']!='Export' or r['Basis']!='Customs' or r['Seasonal adjustment']!='Unadjusted' or not r['VALUE']:continue
                values.setdefault(r['REF_DATE'],{})[key]=float(r['VALUE'])
    out=[]
    for ym,parts in values.items():
        if 'China' in parts and parts.get('All countries'):
            y,m=map(int,ym.split('-'));out.append((date(y,m,calendar.monthrange(y,m)[1]).isoformat(),100*parts['China']/parts['All countries']))
    return sorted(out)
