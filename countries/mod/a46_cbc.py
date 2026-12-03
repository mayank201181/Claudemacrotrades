"""CBC's historical monthly workbooks use BIFF8 with continued shared-string tables."""
import calendar
import re
import struct
from datetime import date
from pub_bot_debt import workbook_file, rk, u16, u32

def shared_strings(chunks):
    i = 0
    offset = 8
    count = u32(chunks[0], 4)
    def read(n):
        nonlocal i, offset
        parts = []
        while n:
            if offset == len(chunks[i]):
                i += 1
                offset = 0
            take = min(n, len(chunks[i]) - offset)
            parts.append(chunks[i][offset:offset+take])
            offset += take
            n -= take
        return b''.join(parts)
    out = []
    for _ in range(count):
        length, flag = struct.unpack('<HB', read(3))
        runs = u16(read(2),0) if flag & 8 else 0
        ext = u32(read(4),0) if flag & 4 else 0
        text = []
        while length:
            if offset == len(chunks[i]):
                i += 1
                offset = 0
                flag = read(1)[0]
            width = 2 if flag & 1 else 1
            n = min(length, (len(chunks[i])-offset)//width)
            if n <= 0:
                raise ValueError('Invalid continuation in CBC workbook')
            text.append(read(n*width).decode('utf-16le' if width == 2 else 'latin1'))
            length -= n
        read(runs*4+ext)
        out.append(''.join(text))
    return out

def table(body):
    book=workbook_file(body)
    records=[]
    pos=0
    while pos+4<=len(book):
        op,size=struct.unpack_from('<HH',book,pos)
        records.append((op,book[pos+4:pos+4+size]))
        pos+=4+size
    strings=[]
    cells={}
    active=False
    for i,(op,b) in enumerate(records):
        if op==0xfc:
            chunks=[b]
            for nxt,chunk in records[i+1:]:
                if nxt!=0x3c:break
                chunks.append(chunk)
            strings=shared_strings(chunks)
        if op==0x809:
            active=u16(b,2)==0x10
        if not active or op not in (0xfd,0x203,0x27e,0xbd,6):continue
        row,col=struct.unpack_from('<HH',b)
        if op==0xfd:cells[row,col]=strings[u32(b,6)]
        elif op==0x27e:cells[row,col]=rk(b[6:10])
        elif op==0xbd:
            for j in range(4,len(b)-2,6):cells[row,col+(j-4)//6]=rk(b[j+2:j+6])
        elif op==0x203 or b[12:14]!=b'\xff\xff':cells[row,col]=struct.unpack_from('<d',b,6)[0]
    return cells

def parse(body,row):
    p=row['params']
    g=table(body)
    title=p['title']
    positions=[(r,c) for (r,c),v in g.items() if v==title and r<4]
    if len(positions)!=1:raise ValueError('CBC table heading missing or ambiguous: '+title)
    _,first=positions[0]
    month_row=next(r for (r,c),v in g.items() if c==0 and v=='Month')
    col=next(c for c in range(first,first+3) if g.get((month_row,c))==p['column'])
    if not any(isinstance(v,str) and ('million' in v.lower() or 'hundred' in v.lower()) and ('nt$' in v.lower() or 'n.t.' in v.lower()) for (r,_),v in g.items() if r<2):
        raise ValueError('CBC source unit changed')
    for (r,c),value in sorted(g.items()):
        if c!=0:continue
        m=re.fullmatch(r'(\d{4})\.(\d{2})',str(value))
        if not m:continue
        n=g.get((r,col))
        if isinstance(n,(int,float)):
            y,mon=map(int,m.groups());yield date(y,mon,calendar.monthrange(y,mon)[1]).isoformat(),float(n)/p.get("divisor",1)
