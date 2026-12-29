"""Build and audit the issuer list separately. No studied asset or PBoC outcomes in this file."""
import json
import re
import subprocess
from hashlib import sha256

import pandas as pd

from t08_fetch import D, W, RAW, fetch, save

RBA='https://www.rba.gov.au/publications/fsr/'
REPO=RAW+'JennyCCDD/jsfund_bond_default/83deab6466bef8e33d9d32f6a3e498c63f3f3713/'
NEWS=RAW+'qweeqw231/macro-news/c442bf08e46df308f5d6bd922a5286d521ada130/data/archive/'
WIND='违约债券报表'
DOC='20210225_华创证券_债券专题_周冠南杜渐靳晓航_【华创固收】火烧连营：违约影响的传染路径分析——债券违约复盘系列之十一20210225.pdf'
URLS={
    'defaults.xlsx':REPO+'信用风险传染/data/'+WIND+'.xlsx',
    'subset':RAW+'williamyan24/ChinaBondDefaultPrediction/82a46b25c13aeb43085aed4b33df95d6328555a9/Subset.xlsx',
    'study0.pdf':REPO+DOC,
    'global2019oct':RBA+'2019/oct/global-financial-environment.html',
    'global2021apr':RBA+'2021/apr/global-financial-environment.html',
    'global2021oct':RBA+'2021/oct/global-financial-environment.html',
    'baoshang':RAW+'SilverRicher/Loser-s-Economics-and-works-of-neo-anderson/HEAD/README.md',
    'huarong':'https://query1.finance.yahoo.com/v8/finance/chart/2799.HK?interval=1d&period1=1577836800&period2=1643673600',
    'current':RAW+'asqw77918/Perps-news/c9d2cb11780aa3a2c1526f62f9ff7754db61c7c0/data/news.json',
    'macro':NEWS+'2026-12-28.json'}
for day in pd.date_range('2026-10-01','2026-12-27'):
    if str(day.date())!='2026-10-18':  # raw archive responded 503
        name=f'{day.date()}.json'
        URLS[name]=NEWS+name


def audit_wires():
    dated=[]
    for k in ['macro']+[key for key in URLS if key.startswith('2026-')]:
        rows=json.loads((W/k).read_bytes())['items']
        hits=[]
        for r in rows:
            if r['ts']>1798502399:
                continue
            title=(r.get('title') or '')+' '+(r.get('summary') or '')
            if re.search('华发|国企|国有|国资|城投',title) and re.search(
                    '冻结|违约|流动性|国资|国有|国企|逾期|兑付|展期|筹资|紧张|债务',title):
                if '华发' in title or re.search('欠息|逾期|兑付|违约|债务展期',title):
                    hits.append(r['id'])
        dated.append(dict(day=k[:10] if k!='macro' else '2026-12-28',items=len(rows),
                          candidates=len(hits),ids=' '.join(hits)))
    x=pd.DataFrame(dated).sort_values('day')
    assert x.candidates.sum()==21
    save(x,'wire_audit')
    q={r['id']:r for r in json.loads((W/'current').read_bytes())
       if r['time']<'2026-12-29' and re.search('华发|Guangdong|违约|逾期|兑付|流动性紧张|债券展期',str(r))}
    assert q['75cd15e9675316b2d32d']['time']=='2026-12-28T03:23:01.000Z'
    assert '12月21日晚间' in q['db28cdcf6f0696523b89']['content']
    assert 'AA+' in q['09a017a9f46367b07e54']['content']
    # The earliest dated flag here is an offer of support, not itself a missed payment.
    assert '1c5820m' in x.loc[x.day=='2026-11-04','ids'].item()


def build():
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda pair: fetch(*pair), URLS.items()))
    audit_wires()
    t=pd.read_excel(W/'defaults.xlsx',sheet_name=WIND)
    assert len(t)==813
    s=t[t.公司属性.isin(['中央国有企业','地方国有企业']) & t.发生日期.ge('2015-01-01')].copy()
    assert len(s)==176 and s.发行人.nunique()==42
    s['owner']=s.公司属性.map({'中央国有企业':'central','地方国有企业':'local'})
    s['source']='defaults.xlsx'
    s['row']=s.index+2
    s=s.rename(columns={'代码':'instrument','名称':'name','发生日期':'date','发行人':'issuer'})
    # Independent sample. Only issuers that match the ownership-tagged workbook exactly.
    b=pd.read_excel(W/'subset',usecols=range(7))
    b=b[b.日期.ge('2015-01-01') & b.是否违约.eq(1) & b.发行人.isin(s.issuer)].copy()
    b['row']=b.index+2
    b=b.rename(columns={'代码':'instrument','债券简称':'name','日期':'date','发行人':'issuer'})
    b=b.drop_duplicates(['instrument','date','issuer'])
    b['owner']=b.issuer.map(s.drop_duplicates('issuer').set_index('issuer').owner)
    b['source']='subset'
    ix=['issuer','date','owner']
    cols=ix+['source','instrument','name','row']
    records=pd.concat([s[cols],b[cols]],ignore_index=True).sort_values(ix)
    save(records,'instruments')
    entries=[]
    for (issuer,date,owner),grp in records.groupby(ix):
        primary=grp.source.eq('defaults.xlsx').any()
        entries.append(dict(date=date,issuer=issuer,owner=owner,kind='default register' if primary else 'additional flag',
                            clock='unknown',ref=' '.join(grp.instrument.drop_duplicates()),
                            register=primary))
    assert len(entries)==123
    body=subprocess.check_output(['pdftotext','-layout',str(W/'study0.pdf'),'-'],text=True)
    assert re.search('2020 年 11 月 10 日.{0,10}20 永煤 SCP003',body)
    assert 'Baoshang' in (W/'global2019oct').read_text()
    assert '5月24日傍晚' in (W/'baoshang').read_text()
    assert 'Huarong' in (W/'global2021oct').read_text()
    h=json.loads((W/'huarong').read_bytes())['chart']['result'][0]
    assert h['meta']['symbol']=='2799.HK'
    idx=pd.to_datetime(h['timestamp'],unit='s',utc=True).tz_convert('Asia/Hong_Kong').tz_localize(None).normalize()
    activity=pd.Series(h['indicators']['quote'][0]['volume'],index=idx)
    active=activity[activity.gt(0)].index
    assert active[active<'2021-04-01'][-1]==pd.Timestamp('2021-03-31')
    assert active[active>='2021-04-01'][0]==pd.Timestamp('2022-01-05')
    for day,name,owner,kind,clock,ref in [
            ('2019-05-24','Baoshang Bank','private','takeover','evening','baoshang 2019-05-27, global2019oct'),
            ('2020-11-10','Yongcheng Coal','local','missed payment','unknown','study0.pdf p37 20永煤SCP003'),
            ('2021-04-01','China Huarong','state','trading halt proxy','09:30','huarong 2799.HK activity, global2021oct'),
            ('2026-11-04','Zhuhai Huafa','state-linked','city support','16:07','2026-11-04.json 1c5820m'),
            ('2026-12-21','Zhuhai Huafa','state-linked','equity freeze','evening','current db28cdcf6f0696523b89'),
            ('2026-12-23','Zhuhai Huafa','state-linked','subsidiary downgrade','20:34','current 09a017a9f46367b07e54'),
            ('2026-12-28','Zhuhai Huafa','state-linked','additional freeze report','11:23','current 75cd15e9675316b2d32d')]:
        entries.append(dict(date=pd.Timestamp(day),issuer=name,owner=owner,kind=kind,clock=clock,ref=ref,register=False))
    p=pd.DataFrame(entries).sort_values(['date','issuer']).reset_index(drop=True)
    # Prioritise the documented register where the auxiliary labels diverge on first default.
    p['core']=p.register|p.kind.isin(['missed payment','trading halt proxy','equity freeze'])
    p['first']=p.core & ~p.where(p.core).issuer.duplicated()
    p['local_late']=p.clock.isin(['evening','16:07','20:34'])
    p['asia_day']=p.date+pd.to_timedelta(p.local_late.astype(int),unit='D')
    p['id']=['CN%03d'%(n+1) for n in range(len(p))]
    assert p['first'].sum()==45
    save(p[['id','date','issuer','owner','kind','clock','ref','register','core','first','asia_day']],'events')
    panel=[]
    for yr in range(2015,2027):
        a=p[p.date.dt.year==yr]
        panel.append(dict(year=yr,items=len(a),register=int(a.register.sum()),initial=int(a['first'].sum()),
                          dates=a.date.nunique(),first_date=a.date.min(),last_date=a.date.max()))
    save(pd.DataFrame(panel),'audit')
    save(pd.DataFrame([json.loads((W/(key+'.receipt')).read_text()) for key in URLS]),'event_sources')
    return p


if __name__=='__main__':
    case=build()
    print(case.groupby('kind').size())
    print(sha256((D/'t08_events.csv').read_bytes()).hexdigest())
