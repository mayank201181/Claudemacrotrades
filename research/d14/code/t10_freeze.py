"""Statement evidence only. No market reactions or subsequent decisions in classification."""
from common import ROOT, CACHE, C12, gitfile, get
import pandas as pd, hashlib, io, re
from concurrent.futures import ThreadPoolExecutor
from lxml import html
T=ROOT/'tables'
W=ROOT/'.work/10'
W.mkdir(parents=True,exist_ok=True)
cb_url='https://raw.githubusercontent.com/thanatchon36/cbtone/490403d7c471e229adb2d491f8e95a2152a58b79/data/corpus/documents.parquet'
boc_url='https://raw.githubusercontent.com/colekorchinski/boc-sentiment/ce727a21ab77972343b662401090ebbb401bdc28/boc_statements.csv'
def cbtone():
    raw=get(cb_url,'t10_cb.parquet')
    assert hashlib.sha256(raw).hexdigest()=='00d6af80ea455953ac8cb46ec0ab8a6d632c26f8b0cbe1b2f27846104f3f4c31'
    f=pd.read_parquet(io.BytesIO(raw)).query("doc_type=='statement' and language=='en'").copy()
    f['date']=f.date.astype(str)
    return f
def decisions():
    c=pd.read_csv(io.BytesIO(gitfile(C12,'research/c12/events.csv')),usecols=['bank','date','kind','release_utc','delivered_bp'])
    c=c[c.kind=='decision'].copy()
    x=pd.read_csv(io.BytesIO(gitfile(C12,'research/c12/code/west_exclusions.csv')),usecols=['bank','date','release_utc','delivered_bp'])
    c=pd.concat([c,x]).sort_values(['bank','date'])
    c=c[c.bank.isin(['Fed','ECB','BoC','BoE','RBA'])]
    c['last']=c.groupby('bank').delivered_bp.transform(lambda s:s.where(s!=0).ffill().shift())
    c['prior']=c.groupby('bank').date.shift()
    assert not c.duplicated(['bank','date']).any()
    return c
def boe(args):
    date,url=args
    try:
        raw=get(url,'t10_boe_'+date,retries=0,timeout=22)
        doc=html.fromstring(raw)
        return date,' '.join(' '.join([p.text_content() for p in doc.xpath('//p')]).split())
    except Exception as exc:
        print(date,str(exc)); return date,''
def fetch():
    f=cbtone()
    c=decisions()
    b=c[(c.bank=='BoE')&(c.date>='2005')&(c['last']>0)]
    dates=set(b.date)|set(b.prior)
    with ThreadPoolExecutor(4) as pool:
        result=dict(pool.map(boe,f[(f.bank=='boe')&f.date.isin(dates)][['date','url']].values))
    print('BoE',len(result),len(dates))
    return result
def statements():
    f=cbtone()
    f=f[f.bank.isin(['fed','rba','ecb','boe'])].copy()
    f['bank']=f.bank.map({'fed':'Fed','rba':'RBA','ecb':'ECB','boe':'BoE'})
    f.loc[f.bank=='BoE','text']=f.date.map(fetch())
    f.loc[f.bank=='BoE','text']=f.loc[f.bank=='BoE','text'].fillna('').str.split(r' 1:\s| 1\. The Committee',regex=True).str[0]
    b=pd.read_csv(io.BytesIO(get(boc_url,'t10_boc.csv')))
    b['bank']='BoC'
    df=pd.concat([f,b])[['bank','date','url','text']]
    df['text']=df.text.str.replace(r'\s+',' ',regex=True)
    print('dupes',df.loc[df.duplicated(['bank','date']),['bank','date']])
    return df.drop_duplicates(['bank','date']).set_index(['bank','date'])
def roster(f):
    c=decisions()
    c=c[(c['last']>0)&(c.date>='2005')&(c.delivered_bp>=0)]
    c=c.join(f,on=['bank','date']).join(f.add_prefix('prior_'),on=['bank','prior'])
    c['paired']=c.text.str.len().gt(300)&c.prior_text.str.len().gt(300)
    return c
import json,subprocess
rbi_url='https://raw.githubusercontent.com/VeDaAnT-171/central-bank-language-tracker/aefacb23b0eb187f163ca55334dc29102af7af62/data/raw/rbi_statements.json'
kr_repo='https://raw.githubusercontent.com/simonkim88/bok_policy_analyzer_v3/2dcc01e835811ba9af2a14b142f0f33726b58e11/'
kr_url='https://raw.githubusercontent.com/vx1224/kr-finance-data/a932b2435606de7aabf80505313fc54eeb25b149/data/rates/'
def korean_pdf(path):
    url=kr_repo+path
    date=path[-14:-4].replace('_','-')
    key='t10_'+path.split('/')[-1]
    get(url,key)
    txt=' '.join(subprocess.check_output(['pdftotext',str(CACHE/key),'-'],stderr=subprocess.DEVNULL).decode().split())
    (W/(date+'.txt')).write_text(txt)
    return date,url,txt
def korean():
    tree=json.loads(get('https://api.github.com/repos/simonkim88/bok_policy_analyzer_v3/git/trees/2dcc01e835811ba9af2a14b142f0f33726b58e11?recursive=1','t10_kr_tree.json'))
    paths=[r['path'] for r in tree['tree'] if r['path'].startswith('data/pdfs/minutes_') and '2021_08'<=r['path'][-14:-4]<='2024_10_11']
    with ThreadPoolExecutor(5) as pool:
        return pd.DataFrame(pool.map(korean_pdf,paths),columns=['date','url','text'])
EXTRA={
 ('BoE','2026-11-05'):('boe_2026-11-05','https://www.bankofengland.co.uk/monetary-policy-summary-and-minutes/2026/november-2026'),
 ('BoE','2026-12-17'):('boe_2026-12-17','https://www.bankofengland.co.uk/monetary-policy-summary-and-minutes/2026/december-2026'),
 ('RBA','2026-11-03'):('rba_nov','https://www.rba.gov.au/media-releases/2026/mr-26-30.html'),
 ('RBA','2026-12-08'):('rba_dec','https://www.rba.gov.au/media-releases/2026/mr-26-33.html'),
 ('Fed','2026-10-28'):('fed_oct','https://www.federalreserve.gov/newsevents/pressreleases/monetary20261028a.htm'),
 ('Fed','2026-12-09'):('fed_dec','https://www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm')}
def joined():
    c=decisions()
    f=statements()
    for (bank,d),(key,url) in EXTRA.items():
        doc=html.fromstring(get(url,'t10_'+key))
        t=' '.join(' '.join(p.text_content() for p in doc.xpath('//p')).split()).split(' 1: ')[0]
        f.loc[(bank,d),:]=[url,t]
    r=pd.read_json(io.BytesIO(get(rbi_url,'t10_rbi.json'))).sort_values('date')
    r['date']=r.date.dt.strftime('%Y-%m-%d')
    r['delivered_bp']=r.rate_change_bps
    r['text']=r.raw_text.str.replace(r'\s+',' ',regex=True)
    k=korean();k['bank']='BoK'
    rates=pd.read_csv(io.BytesIO(get(kr_url+'base_rate.csv','t10_base_rate.csv')),index_col=0)
    k['delivered_bp']=k.date.map((100*rates.value.diff()).round(3))
    assert set(rates.index[(rates.index>='2021-08-26')&(rates.index<='2024-10-11')&(rates.value.diff()!=0)])<=set(k.date)
    a=pd.concat([k,r])
    f=pd.concat([f,a.set_index(['bank','date'])[['url','text']]])
    c=pd.concat([c[['bank','date','delivered_bp']],a[['bank','date','delivered_bp']],
                 pd.DataFrame([dict(bank='BoE',date='2026-12-17',delivered_bp=0)])]).sort_values(['bank','date'])
    c['last']=c.groupby('bank').delivered_bp.transform(lambda s:s.where(s!=0).ffill().shift())
    c['prior']=c.groupby('bank').date.shift()
    c=c.join(f,on=['bank','date']).join(f.add_prefix('prior_'),on=['bank','prior'])
    c['paired']=c.text.str.len().gt(300)&c.prior_text.str.len().gt(300)
    assert not c.duplicated(['bank','date']).any()
    return c
# Paired wording changes hand-coded from consecutive statements. Keep the ambiguous days separate.
PAIRS={
 '2007-03-21':('Fed','additional firming','Future policy adjustments'),
 '2019-01-30':('Fed','further gradual increases','will be patient'),
 '2024-01-31':('Fed','additional policy firming','adjust the stance'),
 '2007-09-05':('BoC','modest further increase','monitor evolving economic'),
 '2011-09-07':('BoC','stimulus currently in place will be withdrawn','need to withdraw monetary policy stimulus has diminished'),
 '2013-10-23':('BoC','gradual normalization of policy interest rates','stimulus currently in place remains appropriate'),
 '2019-04-24':('BoC','timing of future rate increases','evaluate the appropriate degree'),
 '2024-01-24':('BoC','prepared to raise the policy rate','sustained easing in core inflation'),
 '2024-02-01':('BoE','Further tightening in monetary policy','how long Bank Rate should be maintained'),
 '2024-03-19':('RBA','further increase in interest rates cannot be ruled out','not ruling anything in or out'),
 '2024-01-11':('BoK','추가 인상 필요성을 판단해 나갈 것이다','면밀히 점검해 나갈 것이다'),
 '2024-10-09':('RBI','withdrawal of accommodation','stance to ‘neutral’'),
 '2006-05-24':('BoC','modest further increase','now at a level'),
 '2023-06-07':('BoC','prepared to raise the policy rate','continue to assess the dynamics'),
 '2010-11-02':('RBA','higher interest rates will be required','early, modest tightening'),
 '2026-11-03':('RBA','increasing the cash rate target further','will be attentive to the data'),
 '2022-08-04':('BoE','further increases in Bank Rate','act forcefully in response'),
 '2023-03-16':('ECB','expects to raise them further','data-dependent approach')}
ASSETS={'BoC':('CADREF','^GSPTSE'),'BoE':('GBP=X','^FTSE'),'BoK':('KRW=X','^KS11'),
        'RBA':('AUD=X','^AXJO'),'Fed':('DX-Y.NYB','^GSPC'),'RBI':('INR=X','^NSEI'),'ECB':('EURUSD=X','^STOXX50E')}
def freeze():
    c=joined()
    c=c[(c['last']>0)&(c.date>='2005')&(c.delivered_bp>=0)].copy()
    c['group']='ordinary'
    for d,(bank,old,new) in PAIRS.items():
        ok=(c.bank==bank)&(c.date==d)&c.paired
        assert ok.sum()==1,(d,bank)
        x=c.loc[ok].iloc[0]
        for needle,body in [(old,x.prior_text),(new,x.text)]:
            assert needle.lower() in body.lower(),(bank,d,needle)
        c.loc[ok,'removed']=old
        c.loc[ok,'replacement']=new
        c.loc[ok,'group']='hike day' if x.delivered_bp>0 else 'hold'
    c['uncertain']=c.date.isin(['2011-09-07','2022-08-04'])&c.group.ne('ordinary')
    cols=['bank','date','prior','delivered_bp','last','paired','group','uncertain','removed','replacement','prior_url','url']
    out=c[cols].sort_values(['bank','date'])
    out.to_csv(T/'10_screen.csv',index=False)
    print(out.groupby(['bank','group','paired']).size())
    ev=[dict(date=x.date,asset=a,group=x.group,bank=x.bank) for x in out.itertuples() if x.group!='ordinary' for a in ASSETS[x.bank]]
    pd.DataFrame(ev).to_csv(T/'10_events.csv',index=False)
    print(hashlib.sha256((T/'10_screen.csv').read_bytes()).hexdigest())
if __name__=='__main__': freeze()
