"""Read the Bank of Korea annual rate-setting table embedded in its English PDF."""
import calendar,re,zlib
from datetime import date
def text_blocks(body):
    objects=dict(re.findall(rb'(\d+)\s+0\s+obj\s*(.*?)endobj',body,re.S))
    def stream(obj):
        raw=re.search(rb'stream\r?\n(.*?)\r?\nendstream',obj,re.S)
        if not raw:return b''
        return zlib.decompress(raw[1]) if b'/FlateDecode' in obj[:raw.start()] else raw[1]
    maps={}
    for obj in objects.values():
        ref=re.search(rb'/ToUnicode\s+(\d+)\s+0 R',obj)
        name=re.search(rb'/Name\s+/(F\d+)',obj)
        if not ref or not name:continue
        cm=stream(objects[ref[1]]);mapping={}
        for seg in re.findall(rb'beginbfchar(.*?)endbfchar',cm,re.S):
            for a,b in re.findall(rb'<([0-9a-fA-F]+)>\s*<([0-9a-fA-F]+)>',seg):mapping[int(a,16)]=bytes.fromhex(b.decode()).decode('utf-16-be')
        for seg in re.findall(rb'beginbfrange(.*?)endbfrange',cm,re.S):
            for a,b,c in re.findall(rb'<([0-9a-fA-F]+)>\s*<([0-9a-fA-F]+)>\s*<([0-9a-fA-F]+)>',seg):
                for n in range(int(a,16),int(b,16)+1):mapping[n]=chr(int(c,16)+n-int(a,16))
        maps[name[1]]=mapping
    blocks=[]
    for obj in objects.values():
        ref=re.search(rb'/Contents\s+(\d+)\s+0 R',obj)
        if not ref:continue
        for block in re.findall(rb'\bBT\b(.*?)\bET\b',stream(objects[ref[1]]),re.S):
            font=re.search(rb'/(F\d+)\s+[.\d]+\s+Tf',block)
            if not font:continue
            chars=[]
            for a in re.findall(rb'<([0-9a-fA-F]+)>',block):
                chars.extend(maps.get(font[1],{}).get(int(a[i:i+4],16),'?') for i in range(0,len(a),4))
            text=''.join(chars).strip()
            if text:blocks.append(text)
    return blocks
def decision_dates(body):
    text=' '.join(text_blocks(body))
    year=re.search(r'for\s+(20\d{2})',text)
    if not year:raise ValueError('Unsupported Bank of Korea annual schedule')
    dates=[]
    for name,num in re.findall(r'('+'|'.join(calendar.month_name[1:])+r')\s+(?:Monday|Tuesday|Wednesday|Thursday|Friday)\s+(\d{1,2})',text):
        dates.append(date(int(year[1]),list(calendar.month_name).index(name),int(num)).isoformat())
    if len(set(dates))!=8:raise ValueError('Expected all eight monetary policy decision rows')
    return sorted(set(dates))
def parse(body,row):
    today=date.today().isoformat()
    return [(today,next(d for d in decision_dates(body) if d>=today))]
