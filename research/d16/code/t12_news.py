"""Search public archives for window use and named operational interruptions before prices."""
from io import BytesIO
from zipfile import ZipFile
from collections import Counter
import csv
import re
import json
import pyarrow.compute as pc
import pyarrow.parquet as pq
import pandas as pd

from common import D, END
from t09_inputs import WURL,WPIN,get
from t10_inputs import C as C10, OUT

C=D/'.cache/t12'
C.mkdir(exist_ok=True,parents=True)

LOANS=r'(?i)discount window|HKMA|hong kong monetary authority|hong kong banks|H\.K\. banks|HK banks|Hibor|Hong Kong lenders'
PAY=r'(?i)ECB.{0,40}(glitch|outage|payment|settlement)|payment.{0,30}(glitch|outage|delay|down)|dbs.bank|DBS group|\bDBS\b|bank of new york|Zengin|fedwire|payment system|settlement system|\bCHAPS\b|\bRTGS\b|\bTARGET2\b|interbank transfer|bank.{0,25}(outage|payment failure|payment glitch|technical glitch|payments disruption|payment delay)|ICBC.{0,50}(hack|cyber|ransom)'
CN1=r'贴现窗|貼現窗|贴现借|貼現借|贴现贷款|貼現貸款|金管局.{0,25}(借款|借入|借出|借贷|支付|清算|还款|融资|流动性|贷款|故障)|港元.{0,16}(拆息|流动性|银行借)|HIBOR|HKMA'
CN2=r'星展银行|星展銀行|银行.{0,16}(支付故障|支付失败|支付系统中断|付款失败|系统故障|技术故障|转账故障)|全银系统|支付系统.{0,15}(事故|宕机|故障|中断)|工行.{0,20}(勒索|攻击)'


def archive():
    records=[]; coverage=[]
    with ZipFile(get('wires.zip',WURL,WPIN)) as z:
        for file in sorted(z.namelist()):
            if '/headlines/' not in file or not file.endswith('.parquet'):
                continue
            f=pq.ParquetFile(BytesIO(z.read(file)))
            for t in f.iter_batches(columns=['article_id','provider','publication_day','headline'],batch_size=65536,use_threads=False):
                title=t.column('headline')
                sel=pc.or_(pc.match_substring_regex(title,LOANS),pc.match_substring_regex(title,PAY))
                records.append(t.filter(sel).to_pandas())
                mon=pd.Series(t.column('publication_day').to_pandas()).astype(str).str[:7]
                for month,count in mon.value_counts().items():
                    coverage.append((file.split('provider=')[1].split('/')[0],month,count))
    df=pd.concat(records).sort_values('publication_day',kind='stable')
    df.to_csv(C/'wire.csv',index=False)
    print(len(df),'English candidates',flush=True)
    return coverage


def chinese():
    items=[];coverage=[]
    def visit(stamp,article,body,src,headline,url):
        if (re.search(CN1,body,re.I) or re.search(CN2,body)):
            items.append([stamp,article,src,headline,url,body])
    with ZipFile(C10/'news.zip') as z:
        for name in sorted(z.namelist()):
            m=re.search(r'/data/(archive|history)/(20.+)\.json$',name)
            if not m:
                continue
            pool=json.loads(z.read(name))['items']
            src='Macro '+m[1]
            day=m[2]
            coverage.append((src,day[:7],len(pool)))
            for i,x in enumerate(pool):
                head=x.get('title') or x.get('t') or ''
                t=x.get('time') or x.get('p') or day
                if str(t).isnumeric():
                    t=str(pd.to_datetime(int(t),unit='s',utc=True).tz_convert('Asia/Hong_Kong'))
                if str(t)[:10]>'2026-12-29':
                    continue
                content=x.get('content') or x.get('c') or ''
                visit(t,day+'#'+str(i),head+' '+str(content),src,head,x.get('url') or x.get('u'))
    for f in sorted((C10/'wires').glob('*.csv')):
        with f.open(encoding='utf-8-sig') as h:
            for i,row in enumerate(csv.reader(h)):
                if i>0 and len(row)>1:
                    visit(row[0],f.stem+'#'+str(i),row[1],'CLS',row[1][:75],'')
            coverage.append(('CLS',f.stem[:4]+'-'+f.stem[4:6],i))
    print(len(items),'Chinese candidates',flush=True)
    pd.DataFrame(items,columns=['stamp','item','src','title','url','text']).to_csv(C/'cn.csv',index=False)
    return coverage


if __name__=='__main__':
    coverage=archive()+chinese()
    df=pd.DataFrame(coverage,columns=['source','month','n'])
    x=df.groupby(['month','source']).n.sum().unstack().reindex(
        pd.period_range('2005-01','2026-12',freq='M').astype(str))
    x.fillna(0).astype(int).to_csv(OUT/'t12_wire_coverage.csv',index_label='month')
