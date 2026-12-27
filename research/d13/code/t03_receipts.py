"""Locate hand-reviewed dates in public archives. Never execute source payloads."""
from functools import lru_cache
from pathlib import Path
import html
import re
import json
import urllib.request
import zipfile
import pandas as pd
from common import ROOT

WORK = ROOT/'.cache'/'t03'
RAW = 'https://raw.githubusercontent.com/'
PINS = {
    'ETFs':('zoeyzhu97/etf-monitor','b98daec7aa91ef62fe65b45be7ad7a878d8d9fdd','zoeyzhu97_etf-monitor.zip'),
    'wire':('mike0sv/Reuters-full-data-set','f364f74ff3ac1652f16ac9127405684d000230b7',''),
    'macro':('qweeqw231/macro-news','4a14431301aa3333d53ce1e81d0ba8ad97609578','macro.zip'),
    'TV':('china-data/xwlb','d57595ffd2d0ebe12912d8e157baff61424cf9d8','xwlb.zip')
}


def local(filename,url):
    WORK.mkdir(exist_ok=True,parents=True)
    p = WORK/filename
    if filename=='xwlb.zip' and (ROOT/'.cache'/'t02'/filename).exists():
        p = ROOT/'.cache'/'t02'/filename
    if not p.exists():
        with urllib.request.urlopen(url,timeout=190) as obj:
            p.write_bytes(obj.read())
    return p


@lru_cache(None)
def archive(key):
    repo,pin,name = PINS[key]
    p = local(name,f'https://codeload.github.com/{repo}/zip/{pin}')
    return zipfile.ZipFile(p)


def read(key,path):
    repo,pin,_ = PINS[key]
    address = RAW+repo+'/'+pin+'/'+path
    if key=='wire':
        # Plain byte search on ASCII protocol-0 records only.
        return local('wire-'+Path(path).name+'.txt',address).read_bytes(),address
    z = archive(key)
    return z.read(repo.split('/')[1]+'-'+pin+'/'+path).decode(),address


def receipt(day,ref,anchor):
    """Date-only archive rows have no intraday inference. Ignore imputed noon stamps."""
    d = pd.Timestamp(day).strftime('%Y-%m-%d')
    clock,attribution,stamp = '', '', d
    if ref.startswith(('H','A')):
        mode = 'history' if ref[0]=='H' else 'archive'
        text,url = read('macro',f'data/{mode}/{d}.json')
        item = json.loads(text)['items'][int(ref[1:])]
        attribution = item.get('u') or item['url']
        source = item.get('o') or item['source']
        title = item.get('t') or item['title']
        if ref[0]=='A':
            stamp,clock = item['time'][:10],item['time'][11:19]
        elif source in ('东方财富','华尔街见闻','新浪财经') and item.get('p'):
            tm = pd.to_datetime(item['p'],unit='s',utc=True).tz_convert('Asia/Shanghai')
            if tm.strftime('%T')!='12:00:00':
                stamp,clock = tm.strftime('%Y-%m-%d'),tm.strftime('%T')
        assert stamp==d,(ref,stamp,d)
    elif ref=='ETF':
        text,url = read('ETFs','report.html')
        title = next(line for line in text.splitlines() if '中央汇金'+d+'公告' in line)
        attribution = re.search('href="([^"]+)"',title).group(1)
        source = 'Dated Huijin announcement list'
    elif ref.startswith('R'):
        fileid,idx = ref[1:].split('.')
        raw,url = read('wire',f'data/{fileid}.pkl')
        record = raw.split(b'sa(dp')[int(idx)-1]
        parts = re.findall(rb"^S['\"](.*)['\"]$",record,re.M)
        attribution = parts[0].decode('ascii',errors='replace').split('idUS')[-1]
        assert attribution.endswith(d.replace('-','')),attribution
        title = parts[-1].decode('ascii',errors='replace')
        source,stamp = 'Reuters headline',pd.Timestamp(fileid).strftime('%Y-%m-%d')
    else:
        refid = ref
        if ref.startswith('T'):
            fileid,refid = ref[1:].split('.')
            stamp = pd.Timestamp(fileid).strftime('%Y-%m-%d')
        text,url = read('TV',f"assets/{stamp[:4]}/{stamp.replace('-','')}.json")
        item = next(q for q in json.loads(text)['videoList'] if str(q['num'])==refid)
        clock = item['pub_date'][11:] if stamp==d else ''
        assert item['pub_date'][:10]==stamp
        title = html.unescape(re.sub('<[^>]+>','',(item.get('video_detail') or {}).get('content') or item.get('brief') or ''))
        attribution = item.get('video_url','')
        source = 'CCTV'
    assert anchor in title,(d,ref,anchor,title[:100])
    return dict(report=d,clock_bj=clock,kind=source,ref=ref,anchor=anchor,
                source=url,archive_date=stamp,attribution=attribution)


if __name__=='__main__':
    data = pd.read_csv(ROOT/'data'/'t03_sources.csv',dtype=str,keep_default_na=False)
    for row in data.itertuples():
        for k,v in receipt(row.report,row.ref,row.anchor).items():
            assert getattr(row,k)==v,(row.id,k,v)
    print('Checked',len(data),'archived receipts')
