"""IBGE quarterly GDP at current prices, domestic currency. Select the named BIFF worksheet."""
import calendar
import re
import struct
from datetime import date
from io import BytesIO
from zipfile import ZipFile
from pub_bot_debt import workbook_file, sst, rk, u32, u16

def cells(body):
    with ZipFile(BytesIO(body)) as archive:
        names=[v for v in archive.namelist() if re.search(r'Tab_Compl_CNT[^/]*\.xls$',v,re.I)]
        if len(names)!=1:raise ValueError('Missing unique quarterly GDP workbook')
        wb=workbook_file(archive.read(names[0]))
    start=None
    offset=0
    strings=[]
    selected={}
    while offset+4<=len(wb):
        code,n=struct.unpack_from('<HH',wb,offset)
        b=wb[offset+4:offset+4+n]
        if code==0x85:
            wide=b[7]&1
            title=b[8:8+b[6]*(1+wide)].decode('utf-16le' if wide else 'latin1')
            if title=='Valores Correntes':start=u32(b,0)
        if code==0xfc:strings=sst(b)
        if start is not None and offset>=start:
            if code==0x0a:break
            if code in (0xfd,0x203,0x27e,0xbd,0x06):
                r,c=struct.unpack_from('<HH',b)
                if code==0xfd:selected[r,c]=strings[u32(b,6)]
                elif code==0x203:selected[r,c]=struct.unpack_from('<d',b,6)[0]
                elif code==0x27e:selected[r,c]=rk(b[6:10])
                elif code==0xbd:
                    for j in range(4,len(b)-2,6):selected[r,c+(j-4)//6]=rk(b[j+2:j+6])
                elif b[12:14]!=b'\xff\xff':selected[r,c]=struct.unpack_from('<d',b,6)[0]
        offset+=n+4
    return selected
def parse(body,row):
    grid=cells(body)
    if grid.get((0,0))!='VALORES CORRENTES' or grid.get((1,0))!='(1.000.000 R$)':
        raise ValueError('Current-price BRL million units changed')
    matches=[c for (r,c),v in grid.items() if r==2 and v=='PIB']
    if len(matches)!=1:raise ValueError('Ambiguous GDP at market prices')
    quarters={'I':3,'II':6,'III':9,'IV':12};out=[]
    for (r,c),label in sorted(grid.items()):
        if c!=0 or not isinstance(label,str):continue
        m=re.fullmatch(r'(\d{4})\.(I|II|III|IV)',label)
        if m:
            y=int(m[1]);month=quarters[m[2]]
            out.append((date(y,month,calendar.monthrange(y,month)[1]).isoformat(),float(grid[r,matches[0]])))
    if not out:raise ValueError('Quarterly GDP heading moved')
    return out
