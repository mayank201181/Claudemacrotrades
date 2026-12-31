"""Separately dated public NBS manufacturing PMI check. Never used by a backtest."""
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import argparse
import json
from pathlib import Path
import re

import pandas as pd

from common import CACHE, D, fetch

C = D / 'cases'
RELEASE = pd.Timestamp('2026-12-31T01:30:00Z')
BASE = 'https://raw.githubusercontent.com/'
PREVIEW = {
    'QuarkFX/forex-economic-calendar': 'd779399f9b610124cdba76833fd4ae28bfd60440',
    'worrawoot-git/economic-calendar': 'b95ae7f6af105a5ecce1af15c0645e6f190304b9',
    'asqw77918/Perps-news': '7c2ccf94f7df934b27c4a3577a00c15b1da0140d'
}
FEEDS = {
    'QuarkFX/forex-economic-calendar': [
        ('output/forexfactory_21days.json','Forex Factory','Manufacturing PMI'),
        ('output/myfxbook_21days.json','Myfxbook','NBS Manufacturing PMI (Dec)')],
    'worrawoot-git/economic-calendar': [('data.json','TradingView','NBS Manufacturing PMI')],
    'asqw77918/Perps-news': [('data/news.json','news',None)]
}


def parse_calendar(docs,source,title):
    rows = [e for e in docs['events'] if e.get('country') in ('CN','CNY') and
            e['title']==title and pd.Timestamp(e.get('datetime',e['date']))==RELEASE]
    r, = rows
    assert float(r['previous'])==49.4
    time = docs.get('updated_at')
    if not time:
        time = pd.to_datetime(docs['fetched'],unit='s',utc=True).isoformat()
    return dict(feed=source, item=r['id'], title=title, scheduled_utc=RELEASE.isoformat(),
                feed_asof_utc=time, previous=float(r['previous']), forecast=float(r['forecast']),
                actual=None if r['actual'] in ('',None) else float(r['actual']))


def documents(repo,rev,label):
    for path,src,title in FEEDS[repo]:
        url = BASE+repo+'/'+rev+'/'+path
        key = 'pmi_'+label+'_'+Path(path).name
        raw = fetch(key,url)
        doc = json.loads(raw.read_bytes())
        meta = json.loads((CACHE/(key+'.meta')).read_text())
        yield src,title,doc,meta


def preview():
    feeds, receipts = [], []
    for repo,rev in PREVIEW.items():
        for src,title,doc,meta in documents(repo,rev,'preview'):
            if src=='news':
                continue
            rec = parse_calendar(doc,src,title)
            assert rec['actual'] is None and pd.Timestamp(rec['feed_asof_utc'])<RELEASE
            feeds.append(rec)
            receipts.append(dict(feed=src,**meta))
    assert sorted(r['forecast'] for r in feeds)==[49.3,49.4,49.5]
    pd.DataFrame(feeds).to_csv(C/'pmi_previews.csv',index=False)
    pd.DataFrame(receipts).to_csv(C/'pmi_preview_sources.csv',index=False)


def inspect(repo,label):
    key = 'pmi_scan_'+label+'_'+repo.split('/')[1]+'.json'
    inv = fetch(key,'https://api.github.com/repos/'+repo+'/git/trees/HEAD?recursive=1')
    rev = json.loads(inv.read_bytes())['sha']
    out = []
    for src,title,doc,meta in documents(repo,rev,label):
        stamp = pd.Timestamp(meta['fetched'])
        assert stamp>=RELEASE
        if src=='news':
            latest = max(r['time'] for r in doc)
            matches = [r for r in doc if pd.Timestamp(r['time'])>=RELEASE and
                       re.search('PMI|采购经理',r['title']+' '+r['content'],re.I)]
            print(src,rev,latest,'candidates',len(matches))
            for r in matches[:24]:
                print(r['id'],r['time'],r['source'],r['title'][:115],r['content'][:145])
        else:
            r = parse_calendar(doc,src,title)
            latest = r['feed_asof_utc']
            print(src,rev,latest,'actual',r['actual'])
        out.append(dict(check=label,feed=src,latest_utc=latest,**meta))
    return out


def check(label):
    assert re.fullmatch('[A-Za-z0-9_]+',label)
    assert pd.Timestamp.now('UTC')>=RELEASE
    with ThreadPoolExecutor(3) as ex:
        jobs = [ex.submit(inspect,repo,label) for repo in FEEDS]
        out = []
        for task in jobs:
            try:
                out.extend(task.result())
            except Exception as err:
                print(type(err).__name__,str(err)[:250])
    if out:
        pd.DataFrame(out).to_csv(CACHE/('pmi_checks_'+label+'.csv'),index=False)


def collect():
    checks = pd.concat([pd.read_csv(p) for p in sorted(CACHE.glob('pmi_checks_*.csv'))],ignore_index=True)
    checks.to_csv(C/'pmi_release_sources.csv',index=False)
    return checks


def releases(label,value,items):
    # Item IDs are selected after reading the source and checking the series.
    # The assertions guard dates, headline semantics and numeric transcription.
    all_rows = collect()
    q = all_rows[(all_rows.check==label)&(all_rows.feed=='news')]
    assert len(q)==1
    d = q.iloc[0]
    data = json.loads(fetch(d.file,d.url).read_bytes())
    found = []
    for item in items:
        r, = [r for r in data if r['id']==item]
        stamp = pd.Timestamp(r['time'])
        assert RELEASE<=stamp<=pd.Timestamp(d.fetched)
        message = r['title']+' '+r['content']
        assert ('制造业' in message and ('PMI' in message.upper() or '采购经理' in message))
        assert f'{value:.1f}' in message
        found.append(dict(series='NBS Manufacturing PMI',period='2026-12',published_utc=stamp.isoformat(),
                          source=r['source'],item=item,actual=value,previous=49.4,
                          change=round(value-49.4,1),bucket='below' if value<50 else 'above' if value>50 else 'at',
                          archive_sha256=d.sha256,archive_url=d.url,fetched=d.fetched))
    assert found
    pd.DataFrame(found).to_csv(C/'pmi_release.csv',index=False)


def verify():
    for fname in ['pmi_preview_sources','pmi_release_sources']:
        path = C/(fname+'.csv')
        if not path.exists():
            continue
        for r in pd.read_csv(path).itertuples():
            doc = fetch(r.file,r.url)
            assert sha256(doc.read_bytes()).hexdigest()==r.sha256
    path = C/'pmi_release.csv'
    if path.exists():
        for r in pd.read_csv(path).itertuples():
            q = pd.read_csv(C/'pmi_release_sources.csv')
            row = q[q.url==r.archive_url].iloc[0]
            entry, = [e for e in json.loads((CACHE/row.file).read_bytes()) if e['id']==r.item]
            assert entry['source']==r.source and pd.Timestamp(entry['time'])==pd.Timestamp(r.published_utc)
            assert RELEASE<=pd.Timestamp(r.published_utc)<=pd.Timestamp(r.fetched)
            assert f'{r.actual:.1f}' in entry['content']+entry['title']
    print('PMI snapshots checked')


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--preview',action='store_true')
    p.add_argument('--check')
    p.add_argument('--collect',action='store_true')
    p.add_argument('--record',nargs='+',metavar='FIELD')
    p.add_argument('--verify',action='store_true')
    opt = p.parse_args()
    if opt.preview:
        preview()
    if opt.check:
        check(opt.check)
    if opt.collect:
        collect()
    if opt.record:
        releases(opt.record[0],float(opt.record[1]),opt.record[2:])
    if opt.verify:
        verify()
