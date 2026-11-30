"""Growth rates published by the Bank of Korea, unadjusted period-average monetary aggregates."""
import calendar,io,re,zipfile
from datetime import date
import xml.etree.ElementTree as ET
def parse(body,row):
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        keys=[''.join(s.itertext()) for s in ET.fromstring(z.read('xl/sharedStrings.xml'))]
        root=ET.fromstring(z.read('xl/worksheets/sheet1.xml'))
    name=row['params']['series'];column=None
    for r in root.findall('.//{*}row'):
        values={}
        for c in r:
            k=re.match(r'[A-Z]+',c.get('r','')).group()
            raw=c.findtext('{*}v')
            values[k]=keys[int(raw)] if c.get('t')=='s' and raw is not None else raw
        if values.get('A')=='범례명':
            column=next(k for k,v in values.items() if v==name)
        label=values.get('A') or ''
        if not re.fullmatch(r'\d{4}-\d{2}',label):continue
        if column is None:raise ValueError('Missing national aggregate heading')
        v=values.get(column)
        if v in (None,'','-'):continue
        y,m=map(int,label.split('-'))
        yield date(y,m,calendar.monthrange(y,m)[1]).isoformat(),float(v)
