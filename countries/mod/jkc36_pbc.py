"""PBoC monetary growth, preserving original published annual rates across coverage changes."""
import calendar,datetime,html,json,re,unicodedata
from pathlib import Path
from urllib.parse import urljoin
from pub35_aux import request

def parse_release(body):
    s=unicodedata.normalize('NFKC',' '.join(html.unescape(re.sub('<[^>]+>',' ',body.decode('utf-8-sig'))).split()))
    title=re.search(r'(20\d\d)年([^<>]{0,15}?)金融统计数据报告',s)
    m=re.search(r'(\d{1,2})月末.{0,12}?(?:广义货币|货币供应量)',s)
    if not title:return None,{}
    if m:month=int(m[1])
    else:
        explicit=re.search(r'(\d+)月',title[2])
        if explicit:month=int(explicit[1])
        elif '一季度' in title[2]:month=3
        elif '三季度' in title[2]:month=9
        elif '上半年' in title[2]:month=6
        elif title[2]=='':month=12
        else:return None,{}
    year=int(title[1]);month_end=datetime.date(year,month,calendar.monthrange(year,month)[1]).isoformat();values={}
    for name,w in [('m1','狭义货币'),('m2','广义货币')]:
        pat=w+r'(?:供应量)?\s*\(M[12]\)\s*余额[^,。;]{0,35},\s*同比(增长|下降|减少|增加)\s*([\d.]+)%'
        z=re.search(pat,s,re.I)
        if z:values[name]=float(z[2])*(-1 if z[1] in ('下降','减少') else 1)
    return month_end,values

def parse(body,row):
    code=row['params']['code']
    archive=json.loads(Path(__file__).with_name('jkc36_pbc_history.json').read_text())[code]
    cutoff=max(archive)
    want=set(sorted(archive)[-3:])
    current={}
    page=body
    source=row['url']
    for _ in range(50):
        seen=False
        for url,title in re.findall(r'<a\b[^>]*href=["\x27]([^"\x27]+)["\x27][^>]*>(.*?)</a>',page.decode('utf8'),re.S|re.I):
            t=html.unescape(re.sub('<[^>]*>','',title)).strip()
            if not re.fullmatch(r'20\d\d年.{0,15}金融统计数据报告',t):continue
            seen=True
            day,points=parse_release(request('GET',urljoin(source,html.unescape(url))))
            if not day or code not in points:raise ValueError('Unrecognised PBoC report or code in '+t)
            current[day]=points[code]
            if day<=cutoff and want<=current.keys():
                return sorted({**archive,**current}.items())
        nxt=re.search(r"""queryArticleByCondition\(this,'([^']+)'\)[^>]*>下一页""",page.decode('utf8'),re.I)
        if not seen or not nxt:break
        page=request('GET',urljoin(source,nxt[1]))
    raise ValueError('Unable to roll PBoC reports back to the verified archive')
