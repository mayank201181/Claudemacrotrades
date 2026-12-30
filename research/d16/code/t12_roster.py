"""Freeze HK window days and operational comparisons separately before testing prices."""
from subprocess import check_output
from pathlib import Path
import csv
import re
import json
import exchange_calendars as xc
import pandas as pd
import numpy as np

from common import END
from t12_inputs import C,OUT

HK=xc.get_calendar('XHKG',start='2002-01-01',end=END).sessions
START=pd.Timestamp('2005-01-01')


def build():
    liq=pd.read_csv(C/'liquidity.csv',index_col=0,parse_dates=True).loc[START:]
    assert liq.index.is_unique and liq.index.is_monotonic_increasing
    assert liq.index.equals(pd.DatetimeIndex(liq.date))
    assert 'daily-figures-interbank-liquidity' in (C/'liquidity_source.txt').read_text()
    use=liq.discount_window_activities
    rev=liq.discount_window_reversal
    assert use.notna().all() and use.min()>=0
    hist=HK[(HK>=START)&(HK<=liq.index.max())]
    assert hist.difference(liq.index).empty
    rows=[]
    for year in range(2005,2027):
        z=liq[liq.index.year==year]
        grid=HK[HK.year==year]
        missing=grid.difference(z.index)
        rows.append(dict(year=year,scheduled=len(grid),n=len(z),first=z.index.min(),last=z.index.max(),
                         extra_records=len(z.index.difference(grid)),not_covered=len(missing),
                         first_uncovered=missing.min(),last_uncovered=missing.max(),
                         over_5000_in_file=(z.discount_window_activities>5000).sum(),
                         reversal_mismatches=((rev+use.shift()).abs()>0).reindex(z.index).sum()))
    pd.DataFrame(rows).to_csv(OUT/'t12_hk_coverage.csv',index=False)
    observed=use[use>5000]
    assert (rev.shift(-1).loc[observed.index]==-observed).all()
    ipo=pd.read_csv(C/'ipo.csv',low_memory=False)
    ali=ipo[ipo.company_name.str.contains('Alibaba Group',na=False)].iloc[0]
    assert ali.listing_date=='2019-11-26' and ali.funds_raised_total_hkd==101200000000
    causes={
        '2018-09-28':'Quarter-end and National Day weekend. Calendar coincidence only.',
        '2019-11-27':'One day after Alibaba listing (ipo.csv). Share-sale connection possible, unproven.',
        '2019-12-31':'Quarter-end and year-end. Calendar coincidence only.',
        '2025-02-18':'Unknown. CLS 20250219#343 reports amount, no specific trigger.'}
    events=[]
    for i,(date,value) in enumerate(observed.items(),1):
        j=liq.index.get_loc(date)
        day=str(date.date())
        events.append(dict(id=f'H{i}',date=day,hkd_m=value,kind='HKMA export',cause=causes[day],
                           reversal_date=liq.index[j+1].date(),reversal_hkd_m=rev.iloc[j+1],
                           market_hkd_m=liq.market_activities.iloc[j],source='liquidity.csv',record=day))
    cn=pd.read_csv(C/'cn.csv').set_index('item')
    assert '55亿港元' in cn.loc['20250219#343','text']
    refs=[('2026-11-12','2026-11-12#59','76.6亿港元',7660,'Unknown. Thursday overnight inferred from Friday morning report.'),
          ('2026-12-28','2026-12-28#45','353亿港元',35300,'Bank payment delay reported, system functioning. Monday overnight per Tuesday morning report.')]
    for idx,(day,item,key,amount,comment) in enumerate(refs,5):
        row=cn.loc[item]
        assert key in row.text and '贴现窗' in row.text
        assert pd.Timestamp(row.stamp).date()==(pd.Timestamp(day)+pd.Timedelta(days=1)).date()
        events.append(dict(id=f'H{idx}',date=day,hkd_m=amount,kind='Reported, rounded',cause=comment,
                           source='news.zip '+item,record=row.url))
    assert '系统运作一切正常' in cn.loc['2026-12-28#12','text']
    wanted=['2026-12-28#12','2026-12-28#45','2026-12-28#36','2026-11-12#59','20250219#343',
            '2026-12-29#1000','20210225#276','20211001#22','20230828#207']
    cn.loc[wanted,['stamp','src','url']].to_csv(OUT/'t12_reports.csv')
    frame=pd.DataFrame(events)
    assert len(frame)==6 and frame.date.is_unique
    frame.to_csv(OUT/'t12_hk.csv',index=False,float_format='%.0f')

    def pdf(name):
        return ' '.join(check_output(['pdftotext',str(C/(name+'.pdf')),'-']).decode().split())
    blue=pdf('fomc19851217bluebook19851213')
    assert 'Bank of New York on November 21' in blue and '$22.6 billion' in blue
    assert 'the transfer of a large volume of securities' in pdf('fomc19851217gbpt219851211')
    assert 'billion for one day at the discount window' in pdf('FOMC19851217material')
    sg=pd.read_csv(C/'sg2023-11-06.csv')
    dbs=' '.join(sg.loc[sg.Topic_CID.eq('014-002-095-115-004'),'Text'])
    assert '14 October 2023' in dbs and '2.5 million payment and ATM' in dbs and 'cooling system' in dbs
    wire=pd.read_csv(C/'wire.csv')
    analogues=[]
    def add(day,institution,rate,fx,note,kind,ref):
        if ref.startswith('wire:'):
            line,=wire.index[wire.article_id.str.startswith(ref[5:])]
            assert wire.publication_day.loc[line]==day
            ref=wire.provider.loc[line]+' '+wire.article_id.loc[line]
        analogues.append(dict(id='A'+str(len(analogues)+1),date=day,institution=institution,
                              rate=rate,fx=fx,case=note,kind=kind,ref=ref))

    add('1985-11-21','Bank of New York','FedFunds','USDJPY_noon','Treasury clearance failure, USD22.6bn overnight discount loan','bank settlement','Fed Dec 1985 Bluebook and Greenbook II, Desk briefing')
    add('2016-12-08','BNY Mellon','FedFunds','USDJPY','Payments technology incident, onset not resolved','report only','wire:f2290da2e4')
    add('2018-08-30','Australia','AONIA','AUDUSD','Power failure affected RBA payments','system','wire:821bd135cd')
    add('2021-02-24','Fedwire','FedFunds','USDJPY','US payment services interrupted, restored the same day','system','wire:335776d7c5')
    add('2021-08-10','ECB','ESTR','EURUSD','ECB payments interruption, onset not resolved','report only','wire:2a8ef2bb24')
    assert '387笔外汇交易' in cn.loc['20211001#22','text'] and '9月30日' in cn.loc['20211001#22','text']
    add('2021-09-30','Mizuho','JGB2','USDJPY','387 FX remittances delayed. JGB 2y substitutes for overnight.','bank settlement','CLS 20211001#22')
    add('2021-11-24','DBS','SORA','USDSGD','Two-day technology outage. Report date only.','report only','wire:551305ecca')
    assert '8月28日早上' in cn.loc['20230828#207','text']
    add('2023-08-28','OCBC','SORA','USDSGD','Morning interruption to multiple banking services','access','CLS 20230828#207')
    add('2023-10-14','DBS and Citi','SORA','USDSGD','Data-centre cooling malfunction disrupted payments and ATMs on Saturday','retail payments','SG Hansard 2023-11-06 topic 014-002-095-115-004')
    add('2023-11-10','ICBC US','FedFunds','USDJPY','Manual settlement during ransomware incident. Report date only.','report only','wire:dd37174ad2')
    add('2024-07-18','UK CHAPS','SONIA','GBPUSD','CHAPS restored after systems failure','system','wire:4aa366643d')
    add('2026-07-06','ECB T2','ESTR','EURUSD','Payment system resumed after brief interruption','system','wire:8065ec49c5')
    assert '此前一天' in cn.loc['2026-12-29#1000','text']
    add('2026-12-28','Standard Chartered SG','SORA','USDSGD','Online access problem, no identified wholesale delay','access','news.zip 2026-12-29#1000')
    pd.DataFrame(analogues).to_csv(OUT/'t12_analogues.csv',index=False)
    print('HK roster',len(frame),'operational comparisons',len(analogues))


if __name__=='__main__':
    build()
