"""D12 China. Read hash-pinned public mirrors, and check the dated text at BIS."""
from hashlib import sha256
import json
import re
from urllib.parse import urlparse, unquote
import requests
import pandas as pd
from common import END, CHECK, csi, fxclose, headlines
from sources import CODE, WORK, TABLES

FOLDER = WORK / 't1'
FOLDER.mkdir(exist_ok=True)
LEDGER = pd.read_csv(CODE / 't1_sources.csv').set_index('key')
Q3 = '从宏观审慎的角度观察、评估债市运行情况，关注长期收益率的变化。'
Q4 = '从宏观审慎的角度观察、评估债市运行情况，密切关注主要投资者的非理性交易行为。'


def read(name):
    r = LEDGER.loc[name]
    host = urlparse(r.url).hostname
    assert host in {'www.bis.org','raw.githubusercontent.com'}
    assert r.url.startswith('https://') and '/' not in r.file
    f = FOLDER / r.file
    if not f.exists():
        response = requests.get(r.url,timeout=60,allow_redirects=False,
                                headers={'User-Agent':'D12-public-research/1.0'})
        assert response.status_code==200, (name,response.status_code)
        f.write_bytes(response.content)
    if host == 'raw.githubusercontent.com':
        assert sha256(f.read_bytes()).hexdigest()==r.sha256, name
    return f.read_text(encoding='utf-8-sig')


def checks():
    """Dates in Beijing. Dated summaries bound the time, they do not fix announcement seconds."""
    third = {r['id']:r for r in map(json.loads,read('q3').splitlines())}
    fourth = {r['id']:r for r in json.loads(read('q4'))}
    assert third['4000d5ea6ed38afc']['ts']=='2026-09-24T17:20:40+08:00'
    assert Q3 in third['4000d5ea6ed38afc']['content']
    assert '9月19日' in third['572a9abe26bbad7e']['content']
    for key in ('d0b92545b39558ac07a4','86c375ae21e2ac2fcf39','14696d9d0eef6e42a269'):
        assert Q4 in fourth[key]['content']
    assert fourth['d0b92545b39558ac07a4']['time']=='2026-12-25T10:11:16.000Z'
    assert '12月19日' in fourth['14696d9d0eef6e42a269']['content']
    assert '中介服务' in fourth['7cf9992478cc2b133099']['content']
    for key, day, mention in [('pan_june','19 June 2024','upward sloping yield curve'),
                              ('pan_oct','18 October 2024','one-sided downward movement')]:
        doc=' '.join(re.sub(r'<[^>]*>', ' ',read(key)).split())
        assert day in doc and mention in doc
    mpr = ''.join(read('mpr24q2').split())
    assert '7月1日人民银行发布公告宣布开展国债借入操作' in mpr
    assert '7月22日在7天期逆回购操作利率下调后人民银行宣布自当月起有出售中长期债券需求' in mpr
    assert '7月26日人民银行印发关于加强银行间债券市场监督管理' in ''.join(read('mpr24q3').split())
    assert '1月中国人民银行宣布阶段性暂停在公开市场买入国债' in ''.join(read('mpr25q1').split())
    for k,title,clock in [('borrow','央行决定近期开展国债借入操作','2024-07-01 14:30:16'),
                          ('pause','央行暂停在公开市场买入国债','2025-01-10 11:30:57')]:
        q,=[i for i in json.loads(read(k)) if i['title']==title]
        stamp=int(re.search('display_time=([0-9]+)',unquote(q['url']))[1])
        assert pd.Timestamp(stamp,unit='s',tz='UTC').tz_convert('Asia/Shanghai')==pd.Timestamp(clock,tz='Asia/Shanghai')
    wire = headlines('(?i)regional banks. bond investments|money flows into bonds|halt bond bulls',
                     '2024-06-01',pd.Timestamp('2024-08-31'))
    for tag in pd.read_csv(CODE/'t1_calendar.csv').itertuples():
        if tag.source.startswith('wires/'):
            x=wire[wire.article_id.str.startswith(tag.source.split('/')[1])]
            assert len(x)==1 and str(x.iloc[0].publication_day)==tag.date and x.iloc[0].provider=='reuters'


def panels():
    q=json.loads(read('curve'))
    assert q['meta']['dataset']=='gov_ytm' and q['meta']['rateType']=='ytm'
    assert q['meta']['ycDefId'] in read('curve_notes')
    rates=pd.DataFrame(q['rows'],columns=q['terms'],index=pd.to_datetime(q['dates']))
    rates=rates[['2Y','10Y','30Y']].loc[:END]
    eq=csi().loc['2017':]
    cnh=fxclose('USDCNH').loc['2017':]
    assert rates.index.is_monotonic_increasing and rates.index.is_unique
    assert rates.notna().all().all() and eq.notna().all() and cnh.notna().all()
    assert eq.loc['2020':].index.difference(rates.index).empty
    data={'CGB10':rates['10Y'],'CGB30':rates['30Y'],'CSI300':eq,'USDCNH':cnh}
    row=pd.DataFrame({'CGB2':rates['2Y'],**data}).reindex(CHECK)
    assert row.loc[:'2026-12-24'].notna().all().all()
    assert row.loc[END].isna().to_list()==[False,False,False,False,True]
    row.rename_axis('date').to_csv(TABLES/'t1_tail.csv',float_format='%.6f',na_rep='unavailable')
    return data,rates['2Y']
