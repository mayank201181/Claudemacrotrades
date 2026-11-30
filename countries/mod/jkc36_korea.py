"""Original monthly statistics tables published by the Korean government indicator portal."""
import calendar,datetime,html,re

def parse(content,row):
    p=row['params']
    page=content.decode('utf-8-sig')
    for body in re.findall(r'<tr\b[^>]*>(.*?)</tr>',page,re.I|re.S):
        cells=re.findall(r'<t[hd]\b([^>]*)>(.*?)</t[hd]>',body,re.I|re.S)
        if not cells:
            continue
        clean=lambda s:' '.join(html.unescape(re.sub('<[^>]*>','',s)).split())
        if clean(cells[0][1])!=p['label']:
            continue
        for attrs,vt in cells[1:]:
            dt=re.search(r'''item-id=['"](\d{4})(\d{2})M['"]''',attrs)
            vt=clean(vt).replace(',','')
            if not dt or vt in ('','-','…','...'):
                continue
            yyyy,mm=map(int,dt.groups())
            yield datetime.date(yyyy,mm,calendar.monthrange(yyyy,mm)[1]).isoformat(),float(vt)
        return
    raise ValueError('Series row is absent from the national monthly table: '+p['label'])
