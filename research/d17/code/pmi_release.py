"""Separately dated public NBS manufacturing PMI check. Never used by a backtest."""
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
    'CharlesAXFerreira/traderglobalnews': [('data/calendar.json','ff_tgn',None)],
    '448776129/news-aggregator': [('data/2026-12-31/finance.json','wire',None)],
    'linxyes/dyxw': [('cls_latest.json','cls',None),('cls_daily.json','cls_daily',None)],
    'choastao/xauusd-truth': [('truth_bundle.json','wscn',None)],
    'cyw0857-rgb/gyben.github.io': [('data/jin10_news.json','jin10',None)],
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


def reported(src,doc):
    """Normalise public observation times. All Chinese local labels in UTC+8."""
    def east(t):
        return pd.Timestamp(t,tz='Asia/Shanghai').tz_convert('UTC').isoformat()
    if src in {'Myfxbook','TradingView','Forex Factory'}:
        rule, = [entry for feeds in FEEDS.values() for entry in feeds if entry[1]==src]
        r = parse_calendar(doc,src,rule[-1])
        rows = [] if r['actual'] is None else [dict(id=str(r['item']),source=src,
            time=r['feed_asof_utc'],title=r['title'],content=str(r['actual']))]
        return r['feed_asof_utc'],rows
    if src=='ff_tgn':
        r, = [e for e in doc['events'] if e.get('cur')=='CNY' and e.get('en')=='Manufacturing PMI'
              and pd.Timestamp(e['t'])==RELEASE and e.get('src')=='ff']
        assert r['k']=='CNY|manufacturing pmi' and float(r['p'])==49.4
        entries = [] if r['a'] in ('',None) else [dict(id=r['id'],time=doc['updated'],
            source='Forex Factory via TraderGlobalNews',title=r['en'],content=str(r['a']))]
        return doc['updated'],entries
    if src=='wire':
        assert doc['date']=='2026-12-31' and doc['timezone']=='Asia/Shanghai'
        rows = [dict(id=sha256(r['id'].encode()).hexdigest()[:24],time=r['published_at'],
                     source=r['source'],title=r['title'] or '',content=r['summary'] or r['content'] or '')
                for r in doc['items'] if r.get('published_at')]
        return max(pd.Timestamp(r['time']).tz_convert('UTC') for r in rows).isoformat(),rows
    if src=='news':
        return max(pd.Timestamp(r['time']).tz_convert('UTC') for r in doc).isoformat(),doc
    if src=='wscn':
        cal = doc['items']['calendar']
        hit = [r for r in cal['data']['items'] if r.get('ticker')=='CN151359'
               and r.get('epoch')==int(RELEASE.timestamp()) and r['country']=='CNY']
        if not hit:
            return cal['fetchedAt'],[]
        r, = hit
        assert r['event']=='12月官方制造业PMI' and float(r['previous'])==49.4
        rows = [] if r['actual'] in ('',None) else [dict(id=r['id'],source='wscn',
                time=cal['fetchedAt'],title=r['event'],content=str(r['actual']))]
        return cal['fetchedAt'],rows
    if src in ['cls','cls_daily']:
        return east(doc['updated']),[dict(id=str(r['id']),time=east(doc['updated'][:10]+' '+r['tm']),
              source='cls',title=r['t'],content=r.get('b') or '') for r in doc['items']]
    if src=='jin10':
        return east(doc['updated']),[dict(id='row-'+str(i),time=east(r['time']),
            source=src,title='',content=r['content']) for i,r in enumerate(doc['items'])]
    raise ValueError(src)


def inspect(repo,label):
    key = 'pmi_scan_'+label+'_'+repo.split('/')[1]+'.json'
    inv = fetch(key,'https://api.github.com/repos/'+repo+'/git/trees/HEAD?recursive=1')
    rev = json.loads(inv.read_bytes())['sha']
    out = []
    for src,title,doc,meta in documents(repo,rev,label):
        stamp = pd.Timestamp(meta['fetched'])
        assert stamp>=RELEASE
        if title is None:
            latest,items = reported(src,doc)
            matches = [r for r in items if pd.Timestamp(r['time'])>=RELEASE and
                       re.search('PMI|采购经理',r['title']+' '+r['content'],re.I)]
            print(src,rev,latest,'candidates',len(matches))
            for r in matches[:24]:
                print(r['id'],r['time'],r['source'],r['title'][:98],r['content'][:112])
        else:
            r = parse_calendar(doc,src,title)
            latest = r['feed_asof_utc']
            print(src,rev,latest,'actual',r['actual'])
        out.append(dict(check=label,feed=src,latest_utc=latest,**meta))
    return out


def check(label):
    assert re.fullmatch('[A-Za-z0-9_]+',label)
    assert pd.Timestamp.now('UTC')>=RELEASE
    with ThreadPoolExecutor(5) as ex:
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
    # Preserve the first byte receipt for each revision and its last recheck.
    same = checks.groupby(['feed','url','sha256'])['fetched']
    checks['last_checked_utc'] = same.transform('max')
    checks['retrievals'] = same.transform('size')
    first = checks.sort_values('fetched').drop_duplicates(['feed','url','sha256'])
    first.to_csv(C/'pmi_release_sources.csv',index=False)
    return checks


def releases(label,value,items):
    # Item IDs are selected after reading the source and checking the series.
    # The assertions guard dates, headline semantics and numeric transcription.
    all_rows = collect()
    found = []
    for spec in items:
        src,item = spec.split(':',1)
        q = all_rows[(all_rows.check==label)&(all_rows.feed==src)]
        assert len(q)==1
        d = q.iloc[0]
        _,data = reported(src,json.loads(fetch(d.file,d.url).read_bytes()))
        r, = [r for r in data if str(r['id'])==item]
        stamp = pd.Timestamp(r['time']).tz_convert('UTC')
        assert RELEASE<=stamp<=pd.Timestamp(d.fetched)
        message = r['title']+' '+r['content']
        if src in {'ff_tgn','wscn','Myfxbook','TradingView','Forex Factory'}:
            assert float(r['content'])==value
        else:
            assert re.search(r'(?<!非)制造业',message)
            assert 'PMI' in message.upper() or '采购经理' in message
            assert f'{value:.1f}' in message
        found.append(dict(series='NBS Manufacturing PMI',period='2026-12',report_or_capture_utc=stamp.isoformat(),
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
            assert row.sha256==r.archive_sha256
            _,items = reported(row.feed,json.loads((CACHE/row.file).read_bytes()))
            entry, = [e for e in items if str(e['id'])==str(r.item)]
            assert entry['source']==r.source and pd.Timestamp(entry['time'])==pd.Timestamp(r.report_or_capture_utc)
            assert RELEASE<=pd.Timestamp(r.report_or_capture_utc)<=pd.Timestamp(r.fetched)
            if row.feed in {'ff_tgn','wscn','Myfxbook','TradingView','Forex Factory'}:
                assert float(entry['content'])==r.actual
            else:
                assert f'{r.actual:.1f}' in entry['content']+entry['title']
            assert abs(r.actual-r.previous-r.change)<1e-7 and r.previous==49.4
            assert r.bucket==('above' if r.actual>50 else 'below' if r.actual<50 else 'at')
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
