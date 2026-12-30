"""D15 §12. Freeze the relief ledger and peer map independently of market prices."""
from hashlib import sha256
from pathlib import Path
import json
import re
import pandas as pd

from common import D
from t12_get import TMP, RAW, DEFENSE, PEERS, documents, retrieve, receipts
from wire_archive import headlines

# Calendar date of first verified public reporting. A US filing can be after Asian cash.
# Separate corroborations and legal follow-ups below never add to the number of primary dates.
BATCHES = [
    ('X','2021-03-13','2021-03-13','2021-03-13','investment ban','court suspension report','Reuters e4ea1ba2f'),
    ('L','2021-05-06','2021-05-06','2021-05-07','investment ban','court relief and exchange reversal report','Reuters 4f82a46a4 / 8fc1ba9ac'),
    ('H','2024-10-17','2024-10-17','2024-10-18','1260H','withdrawal and new designation reported same day','Reuters 59f011b8c / c6cc0ce8d and FR 2024-25167'),
    ('D','2024-12-17','2024-12-17','2024-12-18','1260H','filed 08:45 New York, published Dec 18','FR 2024-30018'),
    ('J','2025-01-06','2025-01-06','2025-01-07','1260H','filed 08:45 New York, published Jan 7','FR 2025-00070'),
    ('U','2026-06-08','2026-06-08','2026-06-09','1260H','filed 12:30 New York, published Jun 10','FR 2026-11571'),
    ('W','2026-08-07','2026-08-10','2026-08-10','1260H','preliminary injunction Aug 7, wire Aug 9','FR 2026-22840 and wire 450ab368f'),
    ('N','2026-12-15','2026-12-15','2026-12-16','1260H','reported 22:28 SGT, publication Dec 16','Jiemian archive 1h29hhr / Wallstreetcn 1gmdk26'),
    ('C','2026-12-28','2026-12-29','2026-12-29','1260H','post-close report 23:33 UTC, pending','Eastmoney citing Reuters 0327456c9935115b297a'),
]
FOLLOW = [
    ('X','2021-05-12','2021-05-12','2021-05-12','settlement and removal reports during Asian day','Reuters c0f22aec7 and 6b3c275b0'),
    ('X','2021-05-26','2021-05-26','2021-05-26','formal termination confirmed by company','Reuters 591c586c3'),
    ('H','2024-10-21','2024-10-22','2024-10-22','paired notices filed 16:15 New York','FR 2024-24726 and 2024-24723'),
    ('H','2024-10-23','2024-10-23','2024-10-24','paired notices published in reverse order','FR 2024-24726 and 2024-24723'),
    ('H','2024-10-29','2024-10-29','2024-10-30','corrected sequence effective','FR 2024-25167 / 25168 / 25169'),
    ('D','2024-12-18','2024-12-18','2024-12-19','publication','FR 2024-30018'),
    ('J','2025-01-07','2025-01-07','2025-01-08','publication','FR 2025-00070'),
    ('U','2026-06-10','2026-06-10','2026-06-11','publication','FR 2026-11571'),
    ('W','2026-11-09','2026-11-09','2026-11-10','removal filed 08:45 New York, effective Nov 10','FR 2026-22840 / Wallstreetcn 1ma8fhk'),
    ('N','2026-12-16','2026-12-16','2026-12-17','publication and company confirmation','Wallstreetcn 1gmdk26'),
]
# One primary listing per legal name. No affiliate in issuer aggregates.
FIRMS = [
   ('X','Xiaomi Corporation','1810.HK','','','smartphones'),
   ('L','Luokung Technology Corp.','LKCOF','','','geodata'),
   ('H','Hesai Technology Co., Ltd.','HSAI','','','lidar'),
   ('D','IDG Capital Partners Co., Ltd.','','','','private capital'),
   ('D','Advanced Micro-Fabrication Equipment Inc. China','688012.SS','','','chip tools'),
   ('J','Beijing Megvii Technology Co., Ltd.','','','','vision'),
   ('J','China Marine Information Electronics Company Limited','600764.SS','','','naval electronics'),
   ('J','China Railway Construction Corporation Limited','601186.SS','1186.HK','','construction'),
   ('J','China State Construction Group Co.','','','601668.SS','construction'),
   ('J','China Telecommunications Corporation','','','0728.HK','telecom'),
   ('J','ShenZhen Consys Science & Technology Co., Ltd.','688788.SS','','','radar'),
   ('U','Anhui Sun Create Electronics Co., Ltd.','600990.SS','','','radar'),
   ('U','China International Information Services Ltd.','','','','financial data'),
   ('U','China National Chemical Engineering Co., Ltd.','601117.SS','','','chemical engineering'),
   ('U','China Traffic Construction USA, Inc.','','','','construction'),
   ('U','CNOOC China Limited','','','0883.HK','oil'),
   ('U','CNOOC International Trading Co., Ltd.','','','0883.HK','oil'),
   ('U','COSCO SHIPPING Finance Co., Ltd.','','','','finance'),
   ('U','Costar Group Co., Ltd.','002189.SZ','','','optics'),
   ('U','GLARUN Technology Co., Ltd.','600562.SS','','','radar'),
   ('U','Taiji Computer Co., Ltd.','002368.SZ','','','IT services'),
   ('W','WuXi AppTec Co., Ltd.','603259.SS','2359.HK','','drug services'),
   ('N','Novogene Company Limited','688315.SS','','','genomics'),
   ('C','ChangXin Memory Technologies, Inc.','688825.SS','','','memory'),
]
# Exclusions and unresolved records are explicit. No guesses at a trading day.
OUT = [
    ('2025-11','Arrow China Electronics Trading Co., Ltd.','Entity List',
     'Month-level evidence only. Nov 2025 delisting referenced in August 2026 rule summary. No verified day. No returns.',
     'exports-watch note-37654a6dc23aee63, FR 2026-17231'),
    ('2026-08-24','Arrow Electronics (Hong Kong) Co., Ltd.','Entity List',
     'Address changes, firm retained. No issuer relief.','FR 2026-17231 summary and Dec 19 CSL'),
    ('2026-12-15','54th Research Institute of China','Entity List',
     'ID replacement. Name retained in following list.','list_id_changes.csv'),
    ('2026-12-19','Pt Megaspeed International','Entity List',
     'Malaysian record.','list_id_changes.csv'),
    ('2026-12-01','Unnamed entry','Entity List',
     'No usable entity name.','list_id_changes.csv'),
]
WIRE = (r'(?i)Xiaomi|Luokung|Hesai|WuXi AppTec|Arrow (?:China|Electronics)|China Railway Construction|'
        r'Megvii|Advanced Micro.Fabrication|IDG Capital|ChangXin|(?:U.S.|China|Chinese).*(?:1260h|military companies|'
        r'entity list|black.list|trade ban|trade blacklist|investment blacklist|export blacklist|trade restriction list|investment ban|Pentagon list)|'
        r'CXMT|entity list.*(remov|lift|delet|exempt|drop)|(?:remov|delete|lift|drop|exempt).*(?:entity list|pentagon.*list|military list)|'
        r'(?:China|Chinese).*(?:blacklist|military list|1260H)|(?:remove|delist|lift).*sanction.*(?:china|chinese)')
LOCAL = r'军事企业名单|军工企业名单|美国[国战]防部.*名单|1260[Hh]|药明康德.*(?:军|移|名单)|实体清单|实体名单'
ACTION = r'撤销|移除|删除|移出|剔除|除名|取消|驳回|解除|脱离|豁免|军事企业|军工企业'


def read(name):
    return json.loads((TMP/name).read_bytes())


def screen():
    docs=read('notices.json')['documents']
    sources=[]
    for name,meta in docs.items():
        text=(TMP/(name+'.txt')).read_bytes()
        assert sha256(text).hexdigest()==read(name+'.json')['sha256']
        sources.append(dict(key=name,date=meta['publication_date'],citation=meta['citation'],
                            coverage=meta['title'],sha256=sha256(text).hexdigest()))
    for day in ('2021-06-03','2022-10-05','2024-01-31','2025-01-07','2026-06-08'):
        name='dow-'+day
        txt=(TMP/(name+'.txt')).read_bytes()
        assert sha256(txt).hexdigest()==read(name+'.json')['text_sha256']
        sources.append(dict(key=name,date=day,citation='DoD annual PDF text',coverage='list version',
                            sha256=sha256(txt).hexdigest()))
    pd.DataFrame(sources).sort_values('date').to_csv(D/'t12_notices.csv',index=False)
    local=[]
    for d in pd.date_range('2026-10-01','2026-12-28'):
        k=str(d.date())+'.json'
        day='macro' if d.date().isoformat()=='2026-12-28' else k
        file=D/'.cache/t08'/day
        # Reuse the pinned T08 public archive when available.
        url=RAW+'qweeqw231/macro-news/c442bf08e46df308f5d6bd922a5286d521ada130/data/archive/'+k
        if not file.exists():
            file=retrieve('wire_'+k,url)
        else:
            rec=json.loads(file.with_suffix(file.suffix+'.receipt').read_bytes())
            assert url==rec['url'] and sha256(file.read_bytes()).hexdigest()==rec['sha256']
        records=json.loads(file.read_bytes())['items']
        hits=[]
        for r in records:
            words=' '.join(str(r.get(k,'')) for k in ('title','content','summary'))
            if re.search(LOCAL,words,re.I) and re.search(ACTION,words):
                hits.append(r['id'])
        local.append(dict(file=k,items=len(records),ids=' '.join(hits),url=url))
    assert all(any(k in t['ids'] for t in local) for k in ('1h29hhr','1gmdk26','1ma8fhk'))
    pd.DataFrame(local).to_csv(D/'t12_local_screen.csv',index=False)
    news={n['id']:n for n in read('news.json')}
    msg=news['0327456c9935115b297a']
    assert msg['time']=='2026-12-28T23:33:21.000Z' and '长鑫存储' in msg['title']
    assert '移除' in msg['content']
    wire=headlines(WIRE,'2021-01-01')
    ids='e4ea1ba2f 4f82a46a4 8fc1ba9ac 59f011b8c c6cc0ce8d 450ab368f 591c586c3 c0f22aec7 6b3c275b0 50b7584c3'.split()
    keep=wire.article_id.str.slice(0,9).isin(ids)
    assert keep.sum()==len(ids)
    wire[keep].drop(columns='headline').to_csv(D/'t12_wire_keys.csv',index=False)
    counts=wire.assign(year=wire.publication_day.astype(str).str[:4]).groupby(['year','provider'])
    stats=counts.publication_day.agg(['min','max','size'])
    stats.to_csv(D/'t12_wire_coverage.csv')
    print('Wire screen',len(wire),wire.publication_day.min(),wire.publication_day.max())
    # Record controls on legal status, without equating addresses or changed IDs to removals.
    revisions=read('changes.json')['events']
    commerce=[r for r in revisions if r['s']=='BIS Entity List']
    assert not [r for r in commerce if r['op']=='-' and r['cc'] in ('CN','MO','HK')]
    assert len(omitted:=read('rules.json'))==103
    arrow=next(n for n in omitted if n['id']=='note-37654a6dc23aee63')
    assert 'November 2025 removal of Arrow China' in arrow['what_changed']
    controls=pd.read_csv(D/'list_id_changes.csv')
    assert 'review' not in controls.outcome.values
    print('CSL and change controls',len(controls),len(commerce),len(omitted))


def normalize(name):
    return re.sub('[^a-z0-9]','',name.lower())


def ledger():
    sources={'D':'2024-30018','J':'2025-00070','U':'2026-11571','H':'2024-24726','W':'2026-22840',
             'N':'2026-11571','C':'2026-11571'}
    records={k:normalize((TMP/(v+'.txt')).read_text()) for k,v in sources.items()}
    # Full name equality only. An affiliate's listing on another schedule is not a relisting.
    ns={normalize(r['entity_name']) for r in read('cmic.json')['entities']}
    assert len(ns)==68
    b=pd.DataFrame(BATCHES,columns=['batch','reported','us_from','asia_from','list','report_type','evidence'])
    f=pd.DataFrame(FIRMS,columns=['batch','firm','ticker','second_line','affiliate_only','industry'])
    f=f.merge(b,on='batch',validate='many_to_one')
    f['cmic_match']=f.firm.map(lambda name:normalize(name) in ns)
    assert f.cmic_match.sum()==4
    f['case']=[f'C{i:02}' for i in range(1,len(f)+1)]
    f['peer_symbols']=f.industry.map(PEERS)
    f['observed_return_to_list']=f.batch.map({'H':'same day, new record','C':'pending'}).fillna('none seen, censored')
    f['days_to_reinstatement']=f.batch.map({'H':0})
    assert f.peer_symbols.notna().all()
    for row in f.itertuples():
        if row.batch in records:
            assert normalize(row.firm) in records[row.batch],row.firm
    # Search following versions for the same legal name in designation sections, before removals.
    june=(TMP/'2026-11571.txt').read_text().split('previously listed entities should be removed')[0]
    for firm in f[f.batch.isin(['D','J'])].firm:
        assert normalize(firm) not in normalize(june)
    assert 'Hesai Group' in june and 'Hesai Technology' in (TMP/'2025-00070.txt').read_text()
    assert 'new record' in (TMP/'2024-25167.txt').read_text()
    assert len(f)==24 and f.groupby('batch').size().to_dict()==dict(X=1,L=1,H=1,D=2,J=6,U=10,W=1,N=1,C=1)
    f.to_csv(D/'t12_ledger.csv',index=False)
    pd.DataFrame(FOLLOW,columns=['batch','reported','us_from','asia_from','report_type','evidence']).to_csv(
        D/'t12_followups.csv',index=False)
    outside=OUT.copy()
    for r in read('history-decisions.json')['decisions']:
        if r['kind']!='listed_elsewhere':
            outside.append((r['transition'],r['name'],'1260H',r['kind']+' · no verified removal notice',r['id']))
    pd.DataFrame(outside,columns=['period','name','list','reason','evidence']).to_csv(D/'t12_unresolved.csv',index=False)
    print('Frozen ledger',sha256((D/'t12_ledger.csv').read_bytes()).hexdigest())
    receipts()


if __name__=='__main__':
    documents()
    screen()
    ledger()
