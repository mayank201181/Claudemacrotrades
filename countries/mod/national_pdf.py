"""Extract the two PPAC metropolitan price tables from Excel-exported, text-based PDFs."""
import re,zlib,collections
from datetime import datetime
def streams(pdf):
    for obj in re.finditer(rb'\d+ 0 obj(.*?)endobj',pdf,re.S):
        stream=re.search(rb'stream\r?\n(.*?)\r?\nendstream',obj[1],re.S)
        if not stream:continue
        try:body=zlib.decompress(stream[1])
        except zlib.error:continue
        if b'\nBT' in body or b' BT' in body:yield body
def cells(body):
    for obj in re.findall(rb'\bBT\s+(.*?)\s+ET\b',body,re.S):
        position=re.search(rb'1 0 0 1 ([-\d.]+) ([-\d.]+) Tm',obj)
        if not position:continue
        chars=re.findall(rb'\(((?:\\.|[^\\)])*)\)',obj)
        text=b''.join(chars).decode('latin1').strip()
        if text:yield float(position[1]),float(position[2]),text
def ppac(body,product,city='Delhi'):
    result={}
    for stream in streams(body):
        entries=list(cells(stream))
        labelled={t:x for x,y,t in entries if t.startswith('Retail Selling Price of ')}
        if 'Retail Selling Price of '+product not in labelled:continue
        sides=sorted(labelled,key=labelled.get)
        if len(sides)!=2:continue
        side=sides.index('Retail Selling Price of '+product)
        cities=['Delhi','Mumbai','Chennai','Kolkata'];names=[t for x,y,t in sorted(entries,key=lambda z:z[0]) if t in cities]
        if names!=cities+cities:continue
        values=collections.defaultdict(list)
        for x,y,t in entries:values[y].append((x,t))
        for line in values.values():
            fields=[t for _,t in sorted(line)];matches=[j for j,t in enumerate(fields) if re.fullmatch(r'\d{1,2}-[A-Za-z]{3}-\d\d',t)]
            if len(matches)!=2:continue
            ix=matches[side];prices=fields[ix+1:ix+5]
            if len(prices)!=4 or not all(re.fullmatch(r'\d+\.\d+',t) for t in prices):continue
            day=datetime.strptime(fields[ix],'%d-%b-%y').date().isoformat();price=float(prices[cities.index(city)])
            if day in result and result[day]!=price:raise ValueError('Conflicting same-day PPAC gas price')
            result[day]=price
    if not result:raise ValueError('PPAC table layout changed or no four-metro prices found')
    return sorted(result.items())
def doe_ncr(body,product):
    for stream in streams(body):
        entries=list(cells(stream))
        if not any('PREVAILING RETAIL PRICES OF PETROLEUM PRODUCTS NCR' in t for x,y,t in entries):continue
        head=next(((x,y) for x,y,t in entries if t=='Common Price'),None)
        if not head:continue
        labels=[(x,y) for x,y,t in entries if t.replace('\\','')==product and y<head[1]]
        if len(labels)!=1:continue
        vals=[(x,t) for x,y,t in entries if abs(y-labels[0][1])<2 and x>labels[0][0] and re.fullmatch(r'\d+\.\d+',t)]
        if len(vals)!=3:continue
        x,price=max(vals)
        if x<head[0]:raise ValueError('NCR common price column ambiguous')
        for xx,yy,s in entries:
            if 'for the week of' not in s.lower():continue
            mt=re.search(r'week of ([A-Za-z]+) \d+(?:\s*[-–]\s*)(?:([A-Za-z]+)\s+)?(\d+),? (20\d\d)',s,re.I)
            if mt:
                d=datetime.strptime((mt[2] or mt[1])+' '+mt[3]+' '+mt[4],'%B %d %Y').date()
                return [(d.isoformat(),float(price))]
    raise ValueError('DOE NCR summary, current reporting range, or common price not found')
