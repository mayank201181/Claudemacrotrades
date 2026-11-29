import calendar,datetime,re
from asia import discover as index_discover,nbs_table,plain,enddate
def discover(b,row):
    return index_discover(b,{'params':{'kind':'nbs','match':row['params']['match']},'url':row['url']})
def parse(b,row):
    p=row['params'];text,title,tables=nbs_table(b);months='|'.join(calendar.month_name[1:])
    mm=re.search('('+months+r')\s+(20\d\d)',title,re.I) or re.search('in ('+months+r')\s*.*?((?:20)\d\d)',plain(text),re.I)
    if not mm and p['kind']=='servicegrowth':
        mm=re.search(r'((?:20)\d\d)-(\d{2})-\d\d',plain(text))
        if not mm:raise ValueError('NBS publication month unavailable')
        pub=int(mm[1]);match=re.search(r'In ('+months+r'), the Index of Services Production',plain(text));m=list(calendar.month_name).index(match[1].title());year=pub-(m>int(mm[2]));date=enddate(year,m)
    else:
        if not mm:raise ValueError('NBS reference period absent')
        date=enddate(int(mm[2]),list(calendar.month_name).index(mm[1].title()))
    if p['kind']=='service':
        subject=re.escape(p['label'])
        for node in re.findall('<p\\b[^>]*>(.*?)</p>',text,re.I|re.S):
            para=plain(node)
            if not re.search(subject+r' for the construction industry',para,re.I):continue
            match=re.search(r'(?:that|'+subject+r') for the service industry (?:was|stood at)\s*([\d.]+)\s*%',para,re.I)
            if match:return [(date,float(match[1]))]
        return []
    if p['kind']=='servicegrowth':
        match=re.search(r'the Index of Services Production (grew|increased|declined|decreased|fell) by ([\d.]+) percent year on year',plain(text),re.I)
        return [(date,(-1 if match[1].lower() in ('fell','declined','decreased') else 1)*float(match[2]))] if match else []
    if p['kind']=='table':
        for t in tables:
            for r in t:
                if r and r[0]==p['label']:return [(date,float(r[p['column']].replace(',','')))]
        return []
    table=next(t for t in tables if any(p['anchor'] in r for r in t[:3]));head=next(r for r in table[:3] if p['field'] in r)
    idx=head.index(p['field'])+p['offset'];out=[];y=None
    for r in table:
        if not r:continue
        m=re.fullmatch(r'(?:(\d{4})\s*[-–]\s*)?('+months+')',r[0],re.I)
        if not m:continue
        if m[1]:y=int(m[1])
        if y:out.append((enddate(y,list(calendar.month_name).index(m[2].title())),float(r[idx])))
    if not out or out[-1][0]!=date:raise ValueError('NBS table vintage mismatch')
    return out
