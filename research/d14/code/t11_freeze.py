"""Before looking at returns, freeze the public takeover ledger and the date gaps.

Run from research/d14 with the C29 ref present. Only derived facts are published.
The ledger deliberately distinguishes legal closes, secondary reports, filing
proxies, disputed dates and a minority stake shown separately.
"""
import csv
from pathlib import Path
from io import StringIO
import subprocess
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'tables'
RAW = 'https://raw.githubusercontent.com/'
PIN = '85e0eaee1f104a1478f2aaca121d048fb825d427'
C29 = 'research/c29/sources/deals_evidence.csv'
REUTERS = RAW+'rcuevass/Reuters-news-NLP-work/796ce5c8ef4228afd7103cd875e5a2dcc63ac27d/data/output/news_data_frame_batch_0'
MA = RAW+'abkd855/ma-tracker/390127c1944fb1bd1ba6061730eaeb5c343ec5e4/deals.csv'
TD = RAW+'yukizi1113/tdnet/dcdc3d7ff3a9d7d4f6cdd52cd75a995c7f92aaea/tekigikaizi/'
DMA = RAW+'padelson/dma_corpus/7708ce0bbe7142b16ecc88b58765d22ea30906ee/'
CHANGE = RAW+'pablowilliams/longstop/050f564d7d11a84ea6c28ada22c57f4137114804/data/universe.jsonl'
PROXY = RAW+'Surojitc/l3vlup-skills/cd8b29d9933158640562f64fbd975bc1845146b6/data/precedent-transactions.auto.json'
GLOBAL = RAW+'Busineessfree/mergers-acquisitions-2019-2026/fb8623e190b18eed1018394620c4297cb22a837f/mergers_acquisitions_2019_2026_sample.csv'
STEN = RAW+'SimonStenelid/Crossborder_M-A_Deals/c9e2143edd897e2be5cc84cf10dcfe2dcc78b3b9/All_data_cleaned_2.xlsx'
BIS = 'https://www.bis.org/publications/202509-commentary-otc-derivatives.pdf'
SOURCE = dict(DMA=DMA+'dma_corpus_metadata.csv', FILING=CHANGE, PROXY=PROXY, MA=MA,
              CROSS=STEN, PRESS=GLOBAL, BIS=BIS, C29=RAW+'mayank201181/Claudemacrotrades/'+PIN+'/'+C29)
SOURCE.update({'R'+str(i):REUTERS+str(i)+'.rds' for i in range(1,7)})
SOURCE.update({
    'T1': TD+'20260213/1911_住友林_米国Tri Pointe Homes, Inc.の株式取得（子会社化）及び特定子会社の異動に関するお知らせ.pdf',
    'T2': TD+'20260507/1911_住友林_財務上の特約が付された金銭消費貸借契約の締結に関するお知らせ.pdf',
    'T3': TD+'20260514_Part1/1911_住友林_(開示事項の経過)米国Tri Pointe Homes, Inc.の株式取得(子会社化)完了に関するお知らせ.pdf',
    'T4': TD+'20260212/9984_ソフトバンクグループ_2026年3月期 第3四半期決算短信〔IFRS〕（連結）.pdf',
    'T5': TD+'20261110/9984_ソフトバンクグループ_2027年3月期 第2四半期（中間期）決算短信〔IFRS〕（連結）.pdf',
    'T6': TD+'20260515_Part1/8306_三菱UFJ_2026年3月期 決算短信〔日本基準〕（連結）.pdf',
    'T7': TD+'20260514_Part3/5020_ENEOS_シンガポール・マレーシア・フィリピン・オーストラリア・ベトナムおよびインドネシアにおけるChevron子会社株式の取得に関するお知らせ.pdf',
    'INDIA':RAW+'NAV-ON-WINDOWS/india-analyzer/686faba0b84fe9bd3a4cbfcf7ec70011324f8c9f/dataset.zip'})
rows=[]

def add(case, label, ccy, day, close, grade, usd, form, ref, note, scope='outbound', hedge='unknown'):
    rows.append(dict(case=case, scope=scope, buyer='JPY', target=ccy, name=label,
                     announced=day, end=close, endpoint=grade, usd_m=round(usd,3),
                     form=form, hedge=hedge, reference=ref, qualification=note))

def freeze():
    rows.clear()
    c29=csv.DictReader(StringIO(subprocess.check_output(['git','show',PIN+':'+C29],cwd=ROOT,text=True)))
    universe='millennium beam protective hcc arm endurance idt dialog globallogic iveric ussteel altium ampere abbrush aethon'.split()
    for x in c29:
        k=x['case']
        if k not in universe: continue
        grade={'15':'dereg','501':'filing','notice':'notice','audit':'close','td':'close',
               'steel':'close','press':'reported','':'unknown'}[x['evidence']]
        end=x['endpoint']
        if k=='idt': end,grade='2019-03-29','dereg'
        note=' '.join([x['screen_basis'],x['terms'],x['caveat']]).strip()
        if k=='iveric': note+=' Signing only, 2023-04-28. No D0 inferred.'
        if k=='abbrush': note+=' Announced only. Swiss seller, USD headline.'
        add(k,x['label'],'CHF' if k=='abbrush' else x['ccy'],x['announcement'],end,grade,
            float(x['screen_usd_m']),'unknown' if k in ['globallogic','abbrush','aethon'] else 'cash',
            'C29 '+k,note,hedge=('FX forwards disclosed, date and amount unknown' if k=='ussteel' else 'unknown'))
    assert len(rows)==15
    add('mirant','TEPCO and Marubeni / Mirant Philippines','PHP','2006-12-11','','unknown',3400,
        'debt + equity package','R1 UST34180020061211','Philippine assets of US seller. Intended non-recourse debt about 75%. No known PHP funding.','Asia')
    add('gallaher','Japan Tobacco / Gallaher','GBP','2006-12-15','','unknown',14700,
        'cash','R1 UST8540520061215','Agreed GBP7.5bn. Approach reported earlier.')
    add('mgi','Eisai / MGI Pharma','USD','2007-12-10','2008-01-23','filing',3900,
        'cash','R2 USTKV00291420071210 + FILING 702131','5.01, then 2.01 on 28 January.')
    add('ranbaxy','Daiichi Sankyo / Ranbaxy','INR','2008-06-11','','unknown',3400,
        'cash','R2 UST34755720080611 + INDIA 20080611 and 20080923','USD3.4–4.6bn, lower end shown. INR737 per share, founders plus open offer. Loans and cash. Delay reported, no payment date.','Asia')
    add('union','MUFG / UnionBanCal minorities','USD','2008-08-12','2008-11-04','filing',3000,
        'cash','R2 UST36622420080812 + USTKF00300220080818 + FILING 1011659','Existing control. Public bid for remaining 35%, raised to USD3.5bn 18 August. Endpoint 2.01.')
    add('osi','Astellas / OSI','USD','2010-05-17','2010-06-09','filing',4000,
        'cash','R4 USTRE64G06J20100517 + FILING 729922','Agreed bid, not earlier hostile launch.')
    add('nycomed','Takeda / Nycomed','CHF','2011-05-19','','unknown',13700,
        'cash','R5 USTRE74I15620110519','Swiss home, EUR9.6bn including EUR3.6bn debt, partial JPY funding planned.')
    add('gavilon','Marubeni / Gavilon','USD','2012-05-29','','unknown',3600,
        'unknown','R6 USBRE84S09220120529 + USBRE84S0CH20120529','Original 100% terms. Partial borrowing.')
    add('sprint','SoftBank / Sprint','USD','2012-10-15','2013-07-11','filing',20100,
        'cash, stock election and debt conversion','R6 USBRE89A0I520121015 + FILING 101830','Original terms after leaks. 5.01 8-K12B threshold.')
    for key, label, day, stamp, cik, file, price, shares in [
        ('phly','Tokio Marine / Philadelphia Consolidated','2008-07-23','2008-12-01',909109,'000095013308002427..w63791exv2w1.htm',61.5,71503346),
        ('avanir','Otsuka / Avanir','2014-12-02','2015-01-13',858803,'000119312514430241..d829607dex21.htm',17,193773703),
        ('ariad','Takeda / ARIAD','2017-01-09','2017-02-16',884731,'000110465917001730..a17-1652_1ex2d1.htm',24,194389661)]:
        SOURCE[key]=DMA+f'contracts/{cik}..{file}'
        add(key,label,'USD',day,stamp,'filing',price*shares/1e6,'cash',f'DMA + {key} + FILING {cik}',f'USD{price} × {shares:,} outstanding, excludes options.')
    for key,label,day,stamp,cik,doc,val in [
        ('stancorp','Meiji Yasuda / StanCorp','2015-07-23','2016-03-07',1079577,'0001193125-15-323801',4853.9),
        ('symetra','Sumitomo Life / Symetra','2015-08-11','2016-02-01',1403385,'0001047469-15-007608',3716.3),
        ('intersil','Renesas / Intersil','2016-09-12','2017-02-27',1096325,'0001193125-16-752346',3048.7)]:
        add(key,label,'USD',day,stamp,'filing',val,'cash',f'DMA + PROXY {doc} + FILING {cik}','Proxy equity value. DMA dates, change-of-control filing.')
    add('fortress','SoftBank / Fortress','USD','2017-02-14','2017-12-28','filing',3300,
        'cash','DMA 1380393..000119312517045384..d327463dex21.htm + CROSS 2017 + FILING 1380393','USD8.08 Class A, valuation from annual cross-border file.')
    add('panasonic','Panasonic / Blue Yonder','USD','2021-04-21','2021-09-17','notice',7100,
        'unknown','MA Blue Yonder + CROSS 2021','Remaining 80%. Archive date and completion notice, neither a verified transfer time.')
    add('bungie','Sony / Bungie','USD','2022-01-31','2022-07-15','reported',3700,
        'unknown','MA Bungie','Press value. Completion date from archive notes.')
    add('dell','NTT Data / Dell Services','USD','','','unknown',3100,
        'unknown','MA Dell Services (Perot Systems)','March 2016. Archive flags day unconfirmed, unscored.')
    add('tri','Sumitomo Forestry / Tri Pointe Homes','USD','2026-02-13','2026-05-14','close',4003,
        'cash','T1 + T2 + T3','USD47 per share. Completion amount excludes fees. JPY835.1bn facility cap includes refinancing. Draw planned 11 May.')
    add('digital','SoftBank / DigitalBridge','USD','2025-12-29','2026-09-30','close',3100,
        'cash','T4 + T5 + MA DigitalBridge','US subsidiary. Actual cash paid for shares, not enterprise value.')
    add('shire','Takeda / Shire','GBP','','2019-01-08','reported',58420,
        'unknown','PRESS 640927702f18','Completion story correctly used only for close. GBP listing proxy, not settlement currency.')
    add('nimbus','Takeda / Nimbus Lakshmi','USD','2022-12-13','2023-02-08','reported',6000,
        'unknown','PRESS e7f11a117afa','Reported headline, contingent amounts not separated. Secondary date.')
    add('dulux','Nippon Paint / DuluxGroup','AUD','2019-04-16','','unknown',3800,
        'unknown','PRESS c85ebec0228e','Reported date and price. Local date uncertain.')
    add('resolution','Nippon Life / Resolution Life','USD','','','unknown',8200,
        'cash','PRESS abf6dc0ad83e + 7fa3b2e62a34','10 and 12 December 2024 reports with conflicting country fields. Unscored.')
    add('shriram','MUFG / Shriram Finance (20%)','INR','2025-12-19','2026-04-08','close',0,
        'primary placement','T6','JPY706.9bn paid. Contract date, not necessarily first report. Minority, excluded from control pool.','minority')
    df=pd.DataFrame(rows).sort_values('case')
    assert df.case.is_unique
    df.loc[df.case=='shriram','usd_m']=float('nan')
    df.to_csv(OUT/'11_ledger.csv',index=False)
    pd.DataFrame(SOURCE.items(),columns=['code','url']).to_csv(OUT/'11_sources.csv',index=False)
    years=list(range(2003,2027))
    counts=pd.DataFrame(index=years)
    for key in ['announced','end']:
        for scope in ['outbound','Asia','minority']:
            times=pd.to_datetime(df.loc[df.scope==scope,key])
            counts[key+'_'+scope]=times.dt.year.value_counts().reindex(years,fill_value=0)
    counts.to_csv(OUT/'11_gaps.csv',index_label='year')
    events=[]
    for row in df.itertuples():
        if row.scope=='minority': continue
        for day,group in [(row.announced,'announcement'),(row.end,row.endpoint)]:
            if not day or group in ['notice','filing','dereg']: continue
            events.append((day,group,'JPY=X',row.case))
    pd.DataFrame(sorted(events),columns=['date','group','asset','case']).to_csv(OUT/'11_events.csv',index=False)
    print(df.groupby(['scope','endpoint']).size(),counts)

if __name__=='__main__': freeze()
