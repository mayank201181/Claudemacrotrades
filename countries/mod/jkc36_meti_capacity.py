"""Monthly change in METI's national seasonally adjusted manufacturing operating ratio."""
import calendar
import datetime
import io
import json
import re
import xml.etree.ElementTree as ET
import zipfile
from decimal import Decimal,ROUND_HALF_UP
from pathlib import Path

def levels(content):
    with zipfile.ZipFile(io.BytesIO(content)) as z:
        ss=[''.join(t.itertext()) for t in ET.fromstring(z.read('xl/sharedStrings.xml'))]
        tree=ET.fromstring(z.read('xl/worksheets/sheet2.xml'))
    periods={}
    for row in tree.findall('.//{*}row'):
        data={}
        for c in row:
            v=c.findtext('{*}v')
            if v is None:continue
            col=re.match('[A-Z]+',c.get('r'))[0]
            data[col]=ss[int(v)] if c.get('t')=='s' else v
        if data.get('A')=='品目番号':periods={k:v for k,v in data.items() if re.fullmatch(r'\d{6}',v)}
        if data.get('B')=='製造工業' and periods:
            return {periods[k]:v for k,v in data.items() if k in periods and re.fullmatch(r'[-\d.]+',v)}
    raise ValueError('Missing METI monthly manufacturing operating ratio')

def changes(values):
    out={};prior=None;before=None
    for stamp,level in sorted(values.items()):
        year,month=int(stamp[:4]),int(stamp[4:]);n=year*12+month
        val=Decimal(str(level)).quantize(Decimal('0.1'),rounding=ROUND_HALF_UP)
        if prior and n==before+1:
            out[datetime.date(year,month,calendar.monthrange(year,month)[1]).isoformat()]=float(((val/prior-1)*100).quantize(Decimal('0.1'),rounding=ROUND_HALF_UP))
        prior,before=val,n
    return out

def parse(content,row):
    historical=json.loads(Path(__file__).with_name('jkc36_meti_capacity_history.json').read_text())
    return sorted({**historical,**changes(levels(content))}.items())
