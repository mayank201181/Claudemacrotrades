"""Calendar discovery only. Raw titles stay local. Export identifiers and sweep coverage."""
from io import BytesIO
from zipfile import ZipFile
import csv,re
import pyarrow.parquet as pq
import pyarrow.compute as pc
from t09_inputs import *
COUNTRY = r'(?i)Korea|KTBs?|Seoul|Japan|JGBs?|Tokyo|India|Modi|Indonesia|Jakarta|gilt|U\.?K\.?\b|Britain|British|DMO|German|Bunds?\b|Schatz|BTPs?\b|Ital(?:y|ian)|Rome|Finanzagentur'
CAND = r'(?i)borrow|bond sale|debt sale|new debt|bond suppl|issuance|issue.{0,20}(debt|gilts?|bond)|funding plan|bond plan|funding need|finance plan|debt plan|debt supply|budget.{0,30}(debt|bond)|sell.{0,20}(bond|debt|gilt)|gilts?.{0,15}sale|debt offer|auction plan|remit|financing need|funding program|longer-dated|sale of gilts|annual bond|issue.{1,35}billion|issu.{1,30}securities|budget|borrowing|financing target|debt management|debt strategy|Treasury guidelines|sales plan|sold.{1,15}debt|bond offering'
CN = r'(韩国|韩债|日本|日债|印度|印尼|德国|德债|意大利|意债|英国|英债)'
CONF = r'国债|发债|发行|计划借|举债|融资计划|筹资计划|借款|预算'
CN2 = r'发行|借款|融资计划|发债|计划借|举债|筹资计划|预算'
FRESH='df9fe24cee8dd8984e76d12d3be26bba6c010381'


def english():
    results=[];coverage=[]
    with ZipFile(C/'wires.zip') as z:
        for n in sorted(z.namelist()):
            if '/headlines/' not in n or not n.endswith('.parquet'):
                continue
            f=pq.ParquetFile(BytesIO(z.read(n)))
            for t in f.iter_batches(columns=['article_id','provider','publication_day','headline'],batch_size=65536,use_threads=False):
                title=t.column('headline')
                keep=pc.and_(pc.match_substring_regex(title,COUNTRY),pc.match_substring_regex(title,CAND))
                results.append(t.filter(keep).to_pandas())
                x=t.column('publication_day')
                coverage.append([n.split('provider=')[1].split('/')[0],pc.min(x).as_py(),pc.max(x).as_py(),len(t),pc.sum(keep).as_py()])
    q=pd.concat(results)
    q=q.sort_values('publication_day')
    q.to_csv(C/'english.csv',index=False)
    print('English',len(q))
    return pd.DataFrame(coverage,columns=['provider','first','last','rows','hits'])


def chinese():
    wire=D/'.cache/t10/wires'
    if len(list(wire.glob('*.csv')))!=2716:
        from t10_wire import stream
        stream()
    hits=[];coverage=[]
    def scan(day,id,t,source):
        if re.search(CN,t) and re.search(CONF,t) and re.search(CN2,t):
            hits.append([day,id,t,source]);return 1
        return 0
    for p in sorted(wire.glob('*.csv')):
        found=0;day=pd.Timestamp(p.stem).date()
        with p.open(encoding='utf-8-sig') as h:
            for i,r in enumerate(csv.reader(h)):
                if i and len(r)>1:found+=scan(day,i,r[1],'CLS')
        coverage.append(['CLS',day,day,i,found])
    f=D/'.cache/t10/news.zip'
    if not f.exists():
        get('news.zip','https://codeload.github.com/qweeqw231/macro-news/zip/'+FRESH)
        f=C/'news.zip'
    with ZipFile(f) as z:
        for name in sorted(z.namelist()):
            if re.search('/data/archive/20.+json$',name):
                obj=json.loads(z.read(name));found=0
                day=pd.Timestamp(obj['day']).date()
                for a in obj['items']:
                    if pd.Timestamp(a['time']).tz_convert('UTC').tz_localize(None)>END+pd.Timedelta(hours=22):
                        continue
                    found+=scan(day,a['id'],a.get('title','')+' '+a.get('content',''),'macro-news')
                coverage.append(['macro-news',day,day,len(obj['items']),found])
    pd.DataFrame(hits,columns=['day','id','text','source']).to_csv(C/'chinese.csv',index=False)
    print('Chinese',len(hits))
    return pd.DataFrame(coverage,columns=['provider','first','last','rows','hits'])


if __name__=='__main__':
    x=pd.concat([english(),chinese()])
    x['year']=pd.to_datetime(x['first']).dt.year
    out=x.groupby(['provider','year']).agg(first=('first','min'),last=('last','max'),n=('rows','sum'),candidates=('hits','sum'))
    out.to_csv(O/'t09_wires.csv')
