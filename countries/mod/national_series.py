"""National publication readers, independent of browser state and external parsers."""
import calendar, re, io, zipfile, posixpath, json, csv
from datetime import date,datetime
from zoneinfo import ZoneInfo
from xml.etree import ElementTree as ET
from html import unescape
from urllib.parse import urljoin
def flat(v):
    return ' '.join(unescape(re.sub(r'<[^>]*>',' ',v)).split())
def refs(b):
    t=b.decode(errors='replace')
    return [(unescape(u),flat(label)) for u,label in re.findall(r'''<a\b[^>]*href\s*=\s*["']([^"']+)["'][^>]*>(.*?)</a>''',t,re.I|re.S)]
def discover(b,r):
    p=r['params']; links=refs(b)
    if p['kind']=='phfuel':
        entries=[]
        for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>',b.decode(errors='replace'),re.S|re.I):
            cell=re.search(r'<td\b[^>]*>(.*?)</td>',tr,re.S|re.I)
            if not cell or not re.fullmatch(r'20\d\d',flat(cell[1])):continue
            year=int(flat(cell[1]))
            for ref,txt in refs(tr.encode()):
                mt=re.fullmatch(r'([A-Za-z]+) (\d{1,2}) to (?:([A-Za-z]+) )?(\d{1,2})',txt,re.I)
                if not mt:continue
                startmon=datetime.strptime(mt[1],'%B').month
                endmon=datetime.strptime(mt[3] or mt[1],'%B').month
                # Table year is the end-month grouping for comparisons spanning December to January.
                enddate=date(year,endmon,int(mt[4]))
                if enddate<=datetime.now(ZoneInfo('Asia/Manila')).date():entries.append((enddate,ref))
        if not entries:raise ValueError('No completed Philippine DOE week in archive')
        return urljoin(r['url'],max(entries)[1])
    elif p['kind']=='ppac':
        u=next(u for u,label in links if label=='Current' and u.lower().endswith('.pdf') and 'dailyprice' in u.lower())
    elif p['kind']=='ca':
        # Monthly bulletin only: the list also holds the yearly 'by industry: Provinces and territories' one.
        u=next(u for u,label in links if '/daily-quotidien/' in u and re.match(r'Gross domestic product by industry,?\s+(?:'+'|'.join(calendar.month_name[1:])+r')\b',label,re.I))
        # The release list links from the /n1 root without naming it.
        if u.startswith('/daily-quotidien/'):u='/n1'+u
    else:
        u=next(u for u,label in links if label.lower()=='statistical tables' and re.search(r'\.xlsx(?:$|\?)',u,re.I))
    return urljoin(r['url'],u)
def sheet_rows(b,name):
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        sh=[''.join(v.itertext()) for v in ET.fromstring(z.read('xl/sharedStrings.xml'))] if 'xl/sharedStrings.xml' in z.namelist() else []
        w=ET.fromstring(z.read('xl/workbook.xml'));rel=ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))
        sheet=next(v for v in w.findall('.//{*}sheet') if v.get('name')==name)
        target=next(x.get('Target') for x in rel if x.get('Id')==sheet.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'))
        path=target.lstrip('/') if target.startswith('/') else posixpath.normpath('xl/'+target)
        out=[]
        for row in ET.fromstring(z.read(path)).findall('.//{*}row'):
            cell={}
            for c in row.findall('{*}c'):
                val=c.findtext('{*}v')
                if c.get('t')=='inlineStr':val=''.join(c.find('{*}is').itertext())
                if val is not None:cell[re.match('[A-Z]+',c.get('r'))[0]]=sh[int(val)] if c.get('t')=='s' else val
            if cell:out.append(cell)
        return out
def end(y,m):return date(y,m,calendar.monthrange(y,m)[1]).isoformat()
def parse(b,r):
    p=r['params'];k=p['kind']
    if k=='phfuel':
        from national_pdf import doe_ncr
        return doe_ncr(b,p['product'])
    if k=='ppac':
        from national_pdf import ppac
        return ppac(b,p['product'],p['city'])
    if k=='twfuel':
        vals={};today=datetime.now(ZoneInfo('Asia/Taipei')).date().isoformat()
        for r in ET.fromstring(b).iter():
            if r.findtext('產品名')!=p['prod']:continue
            if r.findtext('計價單位','').strip()!='元/公升':raise ValueError('Unexpected CPC pricing unit')
            d=r.findtext('牌價生效時間')[:10]
            if d<=today:vals[d]=float(r.findtext('參考牌價'))
        return sorted(vals.items())
    if k=='sgtariff':
        text=flat(b.decode(errors='replace'))
        section=p['section']
        mt=re.search(r'([\d.]+) cents/kWh \(w/o GST\) '+section+r' TARIFF \(wef (\d{1,2} [A-Za-z]{3}) ?[-–] ?\d{1,2} [A-Za-z]{3} (\d{2,4})\)',text,re.I)
        if not mt:raise ValueError('Tariff price or effective quarter not found')
        yy=mt[3] if len(mt[3])==4 else '20'+mt[3]
        return [(datetime.strptime(mt[2]+' '+yy,'%d %b %Y').date().isoformat(),float(mt[1]))]
    if k=='trade_rank':
        rows=sheet_rows(b,p['sheet'])
        header=rows[0]['A']
        if p['title'].lower() not in header.lower() or 'million USD' not in rows[1].get('A',''):raise ValueError('Expected PSA monthly trade ranking missing')
        years=[(int(y),c) for c,y in rows[2].items() if re.fullmatch(r'20\d\d',y)]
        year,col=max(years)
        month=datetime.strptime(re.match('[A-Za-z]+',rows[3][col])[0],'%B').month
        observations=[(r.get('B','').strip(),float(r[col])) for r in rows if re.fullmatch(r'\d+',r.get('A','')) and r.get('B') and re.fullmatch(r'[0-9.Ee+-]+',r.get(col,''))]
        observations.sort(key=lambda v:-v[1])
        if len(observations)<5:raise ValueError('Fewer than five published groups')
        if p['measure']=='ranking':
            value=json.dumps([{'name':n,'usd_million':round(v,6)} for n,v in observations[:5]],ensure_ascii=False,separators=(',',':'))
        elif p['measure']=='semis':
            value=float(next(r[col] for r in rows if 'Semiconductors' in r.get('B','')))
        else:
            total=float(next(r[col] for r in rows if r.get('B','').startswith('Total ')))
            if p['measure']=='share_china':
                china=next(v for n,v in observations if n=="People's Republic of China")
                value=100*china/total
            else:value=100*sum(v for _,v in observations[:5])/total
        return [(end(year,month),value)]
    if k=='myenergy':
        rows=csv.DictReader(io.StringIO(b.decode('utf-8-sig')));out=[]
        for line in rows:
            if any(line.get(key)!=wanted for key,wanted in p['where'].items()) or line.get(p['field']) in ('',None):continue
            d=date.fromisoformat(line['date'])
            out.append((end(d.year,d.month) if p.get('monthly') else d.isoformat(),float(line[p['field']])))
        return sorted(out)
    if k=='sgenergy':
        data=json.loads(b)['Data'];rr=next(r for r in data['row'] if r['seriesNo']==p['series'])
        if rr['rowText']!=p['label']:raise ValueError('SingStat series label changed')
        out=[]
        for point in rr['columns']:
            t=point['key'];value=point['value']
            if not re.fullmatch(r'[+-]?[\d,.]+',value):continue
            if re.fullmatch(r'\d{4} [A-Za-z]+',t):
                d=datetime.strptime(t,'%Y %b')
                period=end(d.year,d.month)
            elif re.fullmatch(r'\d{4} [1-4]Q',t):
                period=end(int(t[:4]),int(t[5])*3)
            elif re.fullmatch(r'\d{4}',t): period=end(int(t),12)
            else:continue
            out.append((period,float(value.replace(',',''))))
        return sorted(out)
    if k=='phtrade':
        rows=sheet_rows(b,p['sheet']);header=' '.join(x.get('A','') for x in rows[:3])
        if p['test_title'].lower() not in header.lower() or 'million USD' not in header:raise ValueError('Expected Philippine trade measure and unit absent')
        y=None;out=[]
        for v in rows:
            t=v.get('A','').strip()
            if re.fullmatch('20[0-9]{2}',t):y=int(t);continue
            month=next((i for i,n in enumerate(calendar.month_name) if n and re.match(r'^'+n+r'(?:\s|$|[*p/r]+$)',t,re.I)),None)
            if month and y and v.get('B') and re.fullmatch(r'[-+\d.eE]+',v['B']):out.append((end(y,month),float(v['B'])))
        return sorted(out)
    t=b.decode(errors='replace');txt=flat(t)
    if k=='ca':
        hr=re.search(r'Advance estimate for real gross domestic product by industry for (\w+) (20\d\d)',txt,re.I)
        if not hr:raise ValueError('Advance estimate reference period missing')
        y=int(hr[2]);m=datetime.strptime(hr[1],'%B').month
        sent=re.search(r'Advance information (?:indicates|suggests).{0,300}?(?:\.|$)(?=\s+[A-Z]|$)',txt,re.I)
        if not sent:raise ValueError('Advance estimate sentence missing')
        phrase=sent[0]
        if re.search(r'(unchanged|flat|essentially unchanged)',phrase,re.I) and not re.search(r'\d[.]\d+%',phrase):value=0
        else:
            sign=re.search(r'(increased|rose|grew|expanded|decreased|fell|declined|contracted|down|up)\s+(?:by\s+)?([\d.]+)\s*(?:%|per\s*cent)',phrase,re.I)
            if not sign:raise ValueError('Unrecognised monthly advance-estimate wording')
            value=float(sign[2])*(-1 if sign[1].lower() in ['fell','declined','contracted','down','decreased'] else 1)
        return [(end(y,m),value)]
    if k=='psei':
        d=re.search(r'As of\s+([A-Za-z]+ \d+, 20\d\d)',txt,re.I);v=re.search(r'\bPSEi\s+([\d,]+\.\d+)',txt);return [(datetime.strptime(d[1],'%b %d, %Y').date().isoformat(),float(v[1].replace(',','')))]
    tables=[]
    for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>',t,re.I|re.S):
        cc=[(flat(inner),int(re.search(r'colspan\s*=\s*["\x27]?(\d+)',attrs,re.I)[1]) if re.search('colspan',attrs,re.I) else 1) for attrs,inner in re.findall(r'<t[dh]\b([^>]*)>(.*?)</t[dh]>',tr,re.I|re.S)];tables.append([label for label,span in cc for _ in range(span)])
    a=next(i for i,row in enumerate(tables) if row and row[0]=='Current Account')
    quarters=next(rr for rr in reversed(tables[:a]) if any(re.fullmatch(r'Q[1-4]',w) for w in rr))
    years=next(rr for rr in reversed(tables[:a]) if any(re.fullmatch('20[0-9]{2}(?: [pr])?',w,re.I) for w in rr) and rr!=quarters)
    rdata=tables[a];out={}
    for i,(q,y) in enumerate(zip(quarters,years)):
        if re.fullmatch('Q[1-4]',q) and re.search('20[0-9]{2}',y) and rdata[i].strip(' -'):
            out[end(int(y[:4]),int(q[-1])*3)]=float(rdata[i].replace(',',''))
    return sorted(out.items())
