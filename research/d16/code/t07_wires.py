"""Search dated issue forecasts without price outcomes. Never export full-text wires."""
from zipfile import ZipFile
from io import BytesIO
import re
import pyarrow.compute as pc
import pyarrow.parquet as pq
import pandas as pd
from hashlib import file_digest,sha256
from t07_inputs import ROOT,OUT,json,csv,END
from t09_inputs import WPIN,WURL

EN=r'(?i)investment.grade|high.grade|blue.chip|corporate bond|IG bond|US IG|US credit|US bond|company bond|dollar bond|bond (sale|issuance|supply|pipeline|deluge|rush|flood|feast|avalanche|bonanza|barrage|blitz|binge)|debt (sale|issuance|supply)|syndicate[s]? desk|bond issuance'
CN=r'投资级|高评级|公司债|优质债|企业债|债券发行|垃圾债|发债|美元债|investment.grade|high.grade|corporate bond|bond sales|US IG'
TARGET=r'美国|美元|华尔街|美企|US |U.S.|高等级|高评级|投资级|美债|美银|美国银行'
jobs=[]
coverage=[]


def english():
    path=ROOT.parent/'t09/wires.zip'
    with path.open('rb') as f:
        assert file_digest(f,'sha256').hexdigest()==WPIN
    pieces=[]
    with ZipFile(path) as z:
        for name in sorted(z.namelist()):
            if '/headlines/' not in name or not name.endswith('.parquet'):continue
            for b in pq.ParquetFile(BytesIO(z.read(name))).iter_batches(
                    columns=['article_id','publication_day','provider','headline'],use_threads=False):
                dt=b.column('publication_day').to_pandas().astype(str).str[:10]
                hits=pc.match_substring_regex(b.column('headline'),EN)
                xx=b.filter(hits).to_pandas()
                xx['publication_day']=xx.publication_day.astype(str).str[:10]
                pieces.append(xx)
                src=name.split('/provider=')[1].split('/')[0]
                counts=dt.value_counts()
                keep=xx.publication_day.value_counts().reindex(counts.index,fill_value=0)
                coverage.extend(zip([src]*len(counts),counts.index,counts,keep))
    x=pd.concat(pieces).sort_values('publication_day')
    x=x[x.publication_day<='2026-12-29']
    x.to_csv(ROOT/'wirehits.csv',index=False)
    print('Wire news',len(x),x.publication_day.min(),x.publication_day.max(),flush=True)


def scan(src,day,rows):
    if day>'2026-12-29':return
    h=0
    for key,text in rows:
        if re.search(CN,text,re.I) and re.search(TARGET,text,re.I):
            h+=1
            jobs.append([src,day,key,text])
    coverage.append([src,day,len(rows),h])


def china():
    with ZipFile(ROOT.parent/'t10/news.zip') as z:
        for name in z.namelist():
            m=re.search(r'/(history|archive|assets/\d{4})/(\d{4}-?\d\d-?\d\d)\.json$',name)
            if m:
                rows=[(j,q.get('t') or q.get('title','')) for j,q in enumerate(json.loads(z.read(name)).get('items',[]))]
                scan('macro',str(pd.Timestamp(m[2]).date()),rows)
    for f in sorted((ROOT.parent/'t10/wires').glob('*.csv')):
        with f.open(encoding='utf-8-sig') as h:
            rows=[(j,v[1]) for j,v in enumerate(csv.reader(h)) if j and len(v)>1]
        scan('CLS',str(pd.Timestamp(f.stem).date()),rows)
    seen=set()
    for name in ('news-d15.json','news-recent.json','extra_2026-12-14.json','extra_2026-12-21.json','extra_2026-12-27.json'):
        groups={}
        docs=json.loads((ROOT/name).read_text())
        stamps=pd.to_datetime([r['time'] for r in docs],format='mixed',utc=True,errors='coerce')
        assert stamps.notna().all()
        for q,stamp in zip(docs,stamps):
            if q['id'] in seen:continue
            seen.add(q['id'])
            day=str(stamp.date())
            groups.setdefault(day,[]).append((q['id'],q.get('content') or q.get('title','')))
        for day,rows in groups.items():
            scan('Perps',day,rows)
    pd.DataFrame(jobs,columns=['source','date','id','text']).to_csv(ROOT/'cnhits.csv',index=False)
    print('CN',len(jobs),flush=True)


def report():
    bb=json.loads((ROOT.parent/'t09/wires.zip.meta').read_text())
    news=pd.read_csv(OUT/'t10_sources.csv').iloc[0]
    assert news['url'].endswith('df9fe24cee8dd8984e76d12d3be26bba6c010381')
    base=ROOT.parent/'t10/wires'
    files=sorted(base.glob('*.csv'))
    assert len(files)==2716
    digest=sha256()
    for f in files:
        digest.update(f.read_bytes())
    receipts=[['Bloomberg and Reuters V7',bb['url'],bb['sha256'],'ZIP'],
              ['macro',news['url'],news['sha256'],'ZIP'],
              ['CLS','https://codeload.github.com/Jessica-Zhangyj/dlquant/tar.gz/6b245fa09cb628f3bcb812f0662bfef520e65fb4',
               digest.hexdigest(),'Date CSV members concatenated in ascending filename order']]
    pd.DataFrame(receipts,columns=['source','url','sha256','hash_scope']).to_csv(OUT/'t07_wire_sources.csv',index=False)
    df=pd.DataFrame(coverage,columns=['source','date','rows','matches'])
    df.date=pd.to_datetime(df.date)
    df=df[df.date<=END].groupby(['source','date'],as_index=False).sum()
    df['year']=df.date.dt.year
    df=df[df.date.dt.month.isin([11,12,1])]
    rows=[]
    for (src,yr),g in df.groupby(['source','year']):
        exp=pd.date_range(f'{yr}-01-01',min(END,pd.Timestamp(f'{yr}-12-31')))
        exp=exp[exp.month.isin([11,12,1])]
        gaps=exp.difference(g.date)
        rows.append([src,yr,len(g),g.rows.sum(),g.matches.sum(),g.date.min(),g.date.max(),len(gaps),
                     ' '.join(gaps.strftime('%m-%d'))])
    pd.DataFrame(rows,columns=['source','year','days','items_Nov_Dec_Jan','candidates','first','last','days_without_file_or_items','missing']).to_csv(OUT/'t07_wire_coverage.csv',index=False)


if __name__=='__main__':
    english()
    china()
    report()
