"""Freeze auction universe inclusive of off-cycle nominal reopenings, before reading results."""
import io
import json
import re
import xml.etree.ElementTree as ET
import numpy as np
import pandas as pd
from t09_sources import folder, T
from common import C12, gitfile

NY='America/New_York'
TERMS={'2-Year':'2y','5-Year':'5y','7-Year':'7y','4-Year 11-Month':'5y','4-Year 9-Month':'5y'}
THRU=pd.Timestamp('2026-12-25')

def archive():
    raw=pd.read_csv(folder/'fiscal.csv',low_memory=False)
    x=raw[raw['Security Type'].eq('Note')&raw['Auction Date'].ge('2000-01-01')&
          raw['Floating Rate'].eq('No')&raw['Inflation Index Security'].eq('No')&
          raw['Security Term'].isin(TERMS)&raw['Auction Date'].gt(raw['Announcement Date'])]
    a=x[['Security Term','Auction Date','Issue Date','CUSIP','Closing Time (ET) - Competitive','Reopening','Announcement Date']].copy()
    a.columns=['term','date','issue','cusip','stamp','reopened','announcement']
    a['source']='fiscal.csv'
    add=[]
    for k in ['october.json','awards.json']:
        for r in json.loads((folder/k).read_text()):
            t=r['originalSecurityTerm']
            if t in TERMS and r['inflationProtected']==r['floatingRate']=='No' and r['securityType']=='Note':
                add.append(dict(term=t,date=r['competitiveAuctionCloseDate'][:10],issue=r['issueDate'][:10],
                                cusip=r['cusip'],stamp=r['competitiveAuctionCloseTime'],reopened=r['reopening'],
                                announcement=r['announcementDate'][:10],source=k))
    assert len(add)==6
    a=pd.concat([a,pd.DataFrame(add)],ignore_index=True)
    a['asset']=a.term.map(TERMS)
    a['date']=pd.to_datetime(a.date)
    a['cut_et']=pd.to_datetime(a.pop('stamp'),format='%I:%M %p').dt.strftime('%H:%M')
    a['published_time']=a.cut_et.notna()
    a['cut_et']=a.cut_et.fillna('13:00')
    assert not a.duplicated(['asset','date']).any()
    return a.sort_values(['date','asset'])

def staged():
    v=pd.read_csv(folder/'tv.csv')
    v=v[v.title.str.fullmatch('[257]-Year Note Auction')].copy()
    v['asset']=v.title.str[0]+'y'
    s=pd.to_datetime(v.date,utc=True).dt.tz_convert(NY)
    v['date']=s.dt.tz_localize(None).dt.normalize()
    v['tv_et']=s.dt.strftime('%H:%M')
    return v[['asset','date','tv_et']]

def schedule():
    xml=ET.parse(folder/'schedule.xml').getroot()
    q=' '.join(re.sub('<[^>]*>',' ',(folder/'qra.html').read_text()).split())
    assert '2-Year 3-Year 5-Year 7-Year 10-Year 20-Year 30-Year FRN' in q
    qra={pd.to_datetime(m[1],format='%b-%y').strftime('%Y-%m'):dict(zip(
        ['2y','3y','5y','7y','10y','20y','30y','frn'],map(int,m.groups()[1:])))
         for m in re.finditer(r'([A-Z][a-z]{2}-\d\d)'+8*r' (\d+)',q)}
    rows=[]
    for e in xml.findall('AuctionCalendarDate'):
        t=e.findtext('SecurityTermWeekYear')
        d=e.findtext('AuctionDate')
        if t not in TERMS or e.findtext('TIPS')!='N' or e.findtext('FloatingRate')!='N' or not '2026-12-01'<=d<='2027-01-29':
            continue
        rows.append(dict(quarterly_release=xml.findtext('StartDate'),asset=TERMS[t],date=pd.Timestamp(d),
                         announcement=e.findtext('AnnouncementDate'),issue=e.findtext('SettlementDate'),
                         maturity=e.findtext('MaturityDate'),planned_usd_bn=qra[d[:7]][TERMS[t]]))
    return pd.DataFrame(rows).merge(staged(),on=['asset','date'],how='left',validate='1:1')

def add_fed(a):
    f=pd.read_csv(io.BytesIO(gitfile(C12,'research/c12/events.csv')),low_memory=False)
    d=f[f.bank.eq('Fed')&f.kind.eq('decision')][['date','delivered_bp']].copy()
    d['date']=pd.to_datetime(d.date)
    d=d.rename(columns=dict(date='fed_date',delivered_bp='fed_bp')).sort_values('fed_date')
    a=pd.merge_asof(a,d,left_on='date',right_on='fed_date',allow_exact_matches=False)
    last=d[d.fed_bp.ne(0)].rename(columns=dict(fed_date='last_move_date',fed_bp='last_move_bp'))
    a=pd.merge_asof(a,last,left_on='date',right_on='last_move_date',allow_exact_matches=False)
    a['raising']=a.fed_bp.gt(0)
    a['raising_92d']=a.last_move_bp.gt(0)&(a.date-a.last_move_date).dt.days.le(92)
    return a

if __name__=='__main__':
    a=archive()
    v=staged()
    dates=a[a.date.ge('2026-06-01')]
    c=dates.merge(v[v.date.le(THRU)],on=['asset','date'],how='outer',validate='1:1')
    assert c.date.size==18 and c.tv_et.eq(c.cut_et).all()
    a=add_fed(a)
    a['group']=np.where(a.date.dt.month.eq(12)&a.date.dt.day.ge(26),'festive','ordinary')
    a.to_csv(folder/'universe.csv',index=False)
    a=a[a.date.ge('2003-01-01')].copy()
    for k,b in a.groupby('asset'):
        months=pd.period_range({'2y':'2003-01','5y':'2003-01','7y':'2009-02'}[k],'2026-11',freq='M')
        gap=[str(i) for i in months.difference(b.date.dt.to_period('M'))]
        assert gap==(['2003-01','2003-03','2003-04','2003-07'] if k=='5y' else ['2015-10'] if k=='2y' else []), (k,gap)
        assert list(b.date[b.date.dt.to_period('M').duplicated(False)].dt.strftime('%Y-%m-%d'))==(['2015-11-04','2015-11-23'] if k=='2y' else [])
    shared=a.pivot(index='date',columns='asset',values='cut_et').dropna(subset=['2y','5y'])
    print('paired clocks',shared.value_counts(subset=['2y','5y']))
    print(a.groupby(['asset','group','raising']).size())
    print(a.groupby('asset')['date'].agg(['min','max','size']))
    s=add_fed(schedule())
    print(s.to_string(index=False))
    s.to_csv(T/'09_schedule.csv',index=False)
    a.to_csv(T/'09_calendar.csv',index=False)
    a[['date','group','asset']].to_csv(T/'09_events.csv',index=False)
