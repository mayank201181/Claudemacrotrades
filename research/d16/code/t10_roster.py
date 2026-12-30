"""Manually adjudicated announcement screen, before price tests, IDs reference raw receipts."""
import csv
import re
import pandas as pd

from t10_inputs import C, OUT, docket


def roster():
    found=pd.read_csv(C/'find.csv')
    events=[]

    def add(source,location,anchor,stamp,actor,action,category='core',timing='wire',url=''):
        events.append(dict(id=f'E{len(events)+1:02d}',reported_bj=pd.Timestamp(stamp),
                           timing=timing,category=category,actor=actor,action=action,
                           source=source,ref=location,anchor=anchor,attribution=url))

    def cls(day,i,key,actor,action,category='core',stamp=None,source='cls'):
        file=(C/f'cls{day}.csv' if source=='cls' else C/'wires'/f'{day}.csv')
        line=list(csv.reader(file.open(encoding='utf-8-sig')))[i]
        assert key in line[1], (day,i,key,line)
        add(str(file.relative_to(C)),i,key,stamp or line[0],actor,action,category,
            'date only' if stamp and stamp.startswith('2015') else
            'after close' if stamp else 'wire')

    def archive(i,key,actor,action,category='core',timing='wire'):
        r=found.iloc[i]
        assert key in r.headline
        ts=(pd.to_datetime(int(r.time),unit='s',utc=True) if r.time.isnumeric()
            else pd.Timestamp(r.time))
        if ts.tzinfo is not None:
            ts=ts.tz_convert('Asia/Shanghai').tz_localize(None)
        if timing=='date only':
            ts=ts.normalize()+pd.Timedelta(hours=23,minutes=59)
        add(r.source+'.zip',r.member+' #'+str(r['item']),key,ts,actor,action,category,timing,r.url)

    def wire(day,i,key,actor,action,category='core'):
        fname=day+'.txt'
        record=(C/fname).read_bytes().split(b'sa(dp')[i-1]
        parts=re.findall(rb"""^S['"](.*)['"]$""",record,re.M)
        attr=parts[0].decode('ascii',errors='ignore').split('idUS')[-1]
        title=parts[-1].decode('ascii',errors='replace')
        assert key in title
        add(fname,i,key,attr[-8:]+' 23:59',actor,action,category,'date only',attr)

    wire('20150705',228,'pledge','Brokers','Industry pledge to buy shares','broad')
    cls('20231024',385,'2015年7月5日','Huijin','ETF purchase announcement dated by later CICC research',stamp='2015-07-05 23:59')
    archive(79,'支持国有金融企业','MOF','Support financial SOE additions below fair value',timing='recap')
    archive(79,'支持中央企业增持','SASAC','Encourage additions where prices diverge from value',timing='recap')
    archive(79,'加大对股价严重偏离','Central firms','Joint undertaking to increase holdings in undervalued subsidiaries',timing='recap')
    wire('20150709',3236,'encourages','CSRC','Executives and shareholders encouraged to buy','broad')
    wire('20150709',86,'subscribe','CSRC / CSF','State margin lender to subscribe to funds, equity mix unknown')
    wire('20150710',2980,'vow','Policy banks','Xinhua reports commitment to buy shares')
    wire('20150728',1003,'continue','CSRC','Continuation of state stock purchases')
    wire('20150902',81,'pledge','Brokers','Additional industry pledge to buy stocks','broad')
    cls('20231012',299,'昨晚中国银行','Huijin','Four state banks report additions and six-month intention',stamp='2023-10-11 23:59')
    cls('20231024',401,'10月23日盘后','Huijin','ETFs bought, more intended',stamp='2023-10-23 23:59')
    cls('20231201',64,'国新投资','China Reform','Central enterprise technology funds bought')
    cls('20240124',246,'市场化的增持','SASAC','Use additions and repurchases in value management')
    cls('20240206',286,'扩大ETF','Huijin','Expanded ETF buying, more intended')
    archive(43,'坚定支持中央汇金','CSRC','Back further Huijin additions, same-day follow-up to E15','follow-up',timing='date only')
    cls('20240206',269,'更大力度入市','CSRC','Encourage institutional investors to enter market','broad')
    cls('20240412',48,'截至2024年4月10日','Huijin via BOC','Completion of earlier six-month plan','retrospective')
    cls('20240925',517,'诚旸投资增持','Chengtong','Chengyang added SOE theme ETFs')
    cls('20241217',79,'常态化股票回购增持机制','SASAC','Establish routine repurchase and addition mechanism')
    cls('20250407',141,'再次增持','Huijin','ETF additions, continuation')
    cls('20250408',558,'诚通金控','Chengtong','ETF and central enterprise stock purchases')
    cls('20250408',511,'增持中央企业','China Reform','Central enterprise and technology stocks, ETFs')
    cls('20250408',494,'800亿元','China Reform','RMB80bn planned first tranche')
    cls('20250408',366,'将坚定增持','Huijin','Expand ETF purchases across styles')
    cls('20250408',360,'坚定支持','PBOC','Support further Huijin ETF purchases')
    cls('20250408',168,'加大增持回购','SASAC','Support additions and repurchases')
    cls('20250408',33,'1000亿元','Chengtong','RMB100bn proposed loan-funded additions')
    cls('20250408',30,'继续大额增持','Chengtong','Further additions confirmed')
    archive(56,'新增15家','CNS','Reports of 15 more firms announcing additions or buybacks','retrospective','date only')
    cls('20250412',221,'48家中央企业','SASAC','48 firms announced additions or buybacks since 7 Apr','retrospective')
    archive(65,'中国国新','China Reform','Financing deployed, continuing use, additions also reported by Xinhua')
    archive(64,'中国诚通','Chengtong','Large stock additions, also reported by Xinhua')
    archive(76,'拟自公告披露','Chengtong','Tiandi Technology single-company plan','single issuer')
    archive(78,'累计增持','Chengtong','Tiandi Technology progress disclosure','single issuer')
    archive(39,'非理性下跌','SASAC','Conditional additions on irrational declines, standing mechanism')

    def w(day,i,k,actor,comment,category='core'):
        cls(day,i,k,actor,comment,category,source='wires')
    w('20220412',445,'鼓励长期资金','CSRC / SASAC','Encourage long-term investor entry','broad')
    w('20220518',179,'适时增持价值低估','SASAC','Parent firms asked to buy undervalued listed companies')
    w('20230823',431,'国新投资拟增持','China Reform','Qilianshan purchase plan','single issuer')
    w('20231020',396,'10月16日','Central firms','16 and 19 Oct cluster of buybacks or additions, mix unclear','retrospective')
    w('20240413',223,'四大行集体公告','Huijin','Completion filings by four banks','retrospective')
    w('20240619',245,'认购3只','China Reform','Subscriptions for three HK central SOE dividend ETFs')
    w('20240924',233,'支持汇金公司','CSRC','Encourage Huijin additions and broader mandate')
    w('20241225',350,'股份回购增持','SASAC','Report of 24 Dec request to use additions and buybacks')
    w('20250103',73,'达到5%','Chengtong','Tiandi Technology direct stake after 31 Dec purchase','single issuer')
    w('20250408',143,'研究建立','Sinomach','Study standing repurchase and addition mechanism','broad')
    w('20250409',570,'基础性制度','Shanghai SASAC','Standing repurchases and additions','local')
    w('20250410',545,'适时增持股票','Beijing SASAC','Request state shareholders add opportunistically','local')
    w('20250507',240,'在必要时实施','PBOC','Back Huijin index purchases if necessary')
    w('20250524',151,'认购了三家','Chengtong','SOE digital economy ETF subscriptions')
    w('20251029',43,'回购增持','Beijing CSRC','Encourage eligible listed companies to buy back or add','local')

    # Cross-check prior research candidates independently of the market test.
    review=[r for r in docket() if re.search('buy|purchas|ETF|Chengtong|Huijin|China Reform|sharehold',
                                             r['actor']+' '+r['event'],re.I)]
    print('D13 candidates reviewed:',len(review))
    frame=pd.DataFrame(events).sort_values('reported_bj',kind='stable')
    assert frame.reported_bj.max()<pd.Timestamp('2026-12-30')
    frame.to_csv(OUT/'t10_notices.csv',index=False)
    print(frame.groupby([frame.reported_bj.dt.year,'category']).size())


if __name__=='__main__':
    roster()
