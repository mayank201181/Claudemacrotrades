"""Read only public CSV news members from the pinned CLS mirror's compressed tar."""
import re
import tarfile
from urllib.request import urlopen
from hashlib import sha256
import csv
import pandas as pd
from pathlib import Path
from datetime import datetime,timezone
from t10_inputs import C, CL, OUT
from t10_search import BUYER,ACTION

BASE='6b245fa09cb628f3bcb812f0662bfef520e65fb4'
URL=CL+'Jessica-Zhangyj/dlquant/tar.gz/'+BASE


def stream():
    dst=C/'wires'
    dst.mkdir(exist_ok=True)
    print(URL,flush=True)
    with urlopen(URL,timeout=120) as r, tarfile.open(fileobj=r,mode='r|gz') as arch:
        count=0
        for m in arch:
            path=m.name.split('/',1)[-1]
            if path.startswith('data/news/points') or (count>0 and not path.startswith('data/news/')):
                break
            if re.fullmatch(r'data/news/20\d{6}\.csv',path) and m.isfile() and m.size<3000000:
                data=arch.extractfile(m).read()
                (dst/Path(path).name).write_bytes(data)
                count+=1
                if count%300==0:
                    print(count,path,flush=True)
    print('Total',count,flush=True)


def search():
    dst=C/'wires'
    rows=[]; audit=[]
    for f in sorted(dst.glob('*.csv')):
        with f.open(encoding='utf-8-sig') as h:
            for j,row in enumerate(csv.reader(h)):
                if j==0 or len(row)<2:
                    continue
                t=row[1]
                if (re.search(BUYER,t) and re.search(ACTION,t)) or (
                    re.search('中国国新|国新投资|中央汇金|中国诚通|诚旸',t) and
                    re.search('认购|申购|新增持有|扩大投资|购股',t)):
                    rows.append([f.stem,j,row[0],t])
        audit.append([f.stem,j,sha256(f.read_bytes()).hexdigest()])
    for name,headers,data in [('wire_hits.csv',['id','item','clock','text'],rows),('wire_audit.csv',['file','rows','sha256'],audit)]:
        with (C/name).open('w') as f:
            w=csv.writer(f,lineterminator='\n');w.writerow(headers);w.writerows(data)
    x=pd.DataFrame(audit,columns=['date','n','sha256'])
    x['date']=pd.to_datetime(x.date)
    z=pd.DataFrame(rows,columns=['date','i','clock','text'])
    z['date']=pd.to_datetime(z.date)
    grouped=[]
    for y,g in x.groupby(x.date.dt.year):
        expected=pd.date_range(f'{y}-01-01',min(pd.Timestamp(f'{y}-12-31'),pd.Timestamp('2026-12-29')))
        absent=expected.difference(g.date)
        grouped.append(dict(year=y,files=len(g),rows=g.n.sum(),first=g.date.min(),last=g.date.max(),
                            candidates=z.date.dt.year.eq(y).sum(),missing=len(absent),
                            gaps_before_last=' '.join(absent[absent<g.date.max()].strftime('%m-%d')),
                            source=URL))
    pd.DataFrame(grouped).to_csv(OUT/'t10_wire_coverage.csv',index=False)
    print(len(rows),len(audit),flush=True)


if __name__=='__main__':
    if len(list((C/"wires").glob("*.csv")))!=2716:
        stream()
    search()
