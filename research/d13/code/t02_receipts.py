"""Optional integrity check for manually coded, pinned event receipts.

The source URL names the exact archive object. 'attribution' is metadata only.
No code or pickle deserialization. Only quoted ASCII fields for legacy headlines.
"""
from functools import lru_cache
import html
import json
import re
import sys
from urllib.parse import urlsplit, unquote
import zipfile

import pandas as pd

from t02_markets import ROOT, source

ZIP = {'china-data/xwlb':'xwlb.zip', 'lawtext/gov':'gov.zip',
       'Gollum-code/finance-news-bot':'finance-news-bot.zip',
       'z562261070/Cailianpress-Feishu-Bot':'Cailianpress-Feishu-Bot.zip'}


@lru_cache(None)
def archive(repo,pin):
    url = f'https://codeload.github.com/{repo}/zip/{pin}'
    return zipfile.ZipFile(source(ZIP[repo],url))


def check(row):
    u = urlsplit(row.source)
    assert u.scheme=='https' and u.hostname=='raw.githubusercontent.com'
    _,owner,name,pin,path = unquote(u.path).split('/',4)
    assert re.fullmatch('[0-9a-f]{40}',pin)
    repo = owner+'/'+name
    if repo in ZIP:
        text = archive(repo,pin).read(name+'-'+pin+'/'+path).decode()
    elif repo=='mike0sv/Reuters-full-data-set':
        raw = source('wire-'+path.split('/')[-1]+'.txt',row.source).read_bytes()
        # Index counts the protocol-0 ASCII row separator, starting at 1.
        item = raw.split(b'sa(dp')[int(row.ref[1:])-1]
        assert row.attribution.encode('ascii') in item
        text = item.decode('ascii',errors='replace')
    else:
        raise ValueError(repo)
    if row.kind=='CCTV':
        segment = next(q for q in json.loads(text)['videoList'] if str(q['num'])==row.ref)
        assert segment['pub_date']==row.archive_date+' '+row.clock_bj
        text = html.unescape(re.sub('<[^>]+>','',(segment.get('video_detail') or {}).get('content') or segment.get('brief') or ''))
    if row.kind=='Work report':
        d = pd.Timestamp(row.report)
        assert re.search(fr'{d.year}年\s*{d.month}月\s*{d.day}日',text[:225])
    if row.kind=='Eastmoney archive':
        segment = json.loads(text)[int(row.ref[1:])]
        assert segment['publish_time']==row.archive_date+' '+row.clock_bj
        text = segment['title']+segment['content']
    if row.kind=='CLS archive':
        i,j = map(int,row.ref[1:].split('-'))
        text = json.loads(text)['data'][i]['stock_list'][j]['reason_info']
    assert row.anchor in text, row.id


if __name__=='__main__':
    topic = sys.argv[1] if len(sys.argv)>1 else 't02'
    data = pd.read_csv(ROOT/'data'/f'{topic}_sources.csv',dtype=str,keep_default_na=False)
    for item in data.itertuples():
        check(item)
    print('Verified',len(data),'date and text anchors')
