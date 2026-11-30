"""Read ECOS chart workbook; verify the publisher's Korean legend for each column."""
import calendar
import datetime
import io
import re
import xml.etree.ElementTree as ET
import zipfile

def parse(content,row):
    with zipfile.ZipFile(io.BytesIO(content)) as z:
        strings=[''.join(item.itertext()) for item in ET.fromstring(z.read('xl/sharedStrings.xml'))]
        sheet=ET.fromstring(z.read('xl/worksheets/sheet1.xml'))
    column=None
    for line in sheet.findall('.//{*}row'):
        cells={}
        for cell in line:
            value=cell.findtext('{*}v')
            if value is None:continue
            addr=re.match('[A-Z]+',cell.get('r')).group(0)
            cells[addr]=strings[int(value)] if cell.get('t')=='s' else value
        period=cells.get('A','')
        if period=='범례명':
            column=next(key for key,val in cells.items() if val==row['params']['legend'])
        elif column and column in cells and (m:=re.fullmatch(r'(\d{4})-(Q?)(\d+)',period)):
            year=int(m[1]);month=int(m[3])*(3 if m[2] else 1)
            date=datetime.date(year,month,calendar.monthrange(year,month)[1])
            yield date.isoformat(),float(cells[column])
