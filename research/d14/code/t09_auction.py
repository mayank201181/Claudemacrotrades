"""Auction results, five-auction statistics and archived TreasuryDirect current announcements."""
import json
import pandas as pd
import numpy as np
from t09_list import folder,T,NY,TERMS,THRU,schedule,add_fed

def save(df,name):
    df.to_csv(T/('09_'+name+'.csv'),index=False,float_format='%.9g')

def awards():
    a=pd.read_csv(folder/'universe.csv')
    x=pd.read_csv(folder/'fiscal.csv',low_memory=False)
    cols={'CUSIP':'cusip','Auction Date':'date','Offering Amount':'amount','High Yield':'stop_pct',
          'Bid To Cover Ratio':'btc','Direct Bidder Accepted':'direct','Indirect Bidder Accepted':'indirect',
          'Primary Dealer Accepted':'dealer','Competitive Accepted':'competitive'}
    y=x[list(cols)].rename(columns=cols)
    latest=[]
    for k in ['october.json','awards.json']:
        for r in json.loads((folder/k).read_text()):
            if r['originalSecurityTerm'] not in TERMS or r['inflationProtected']!='No' or r['floatingRate']!='No' or r['securityType']!='Note':
                continue
            latest.append(dict(cusip=r['cusip'],date=r['competitiveAuctionCloseDate'][:10],amount=int(r['offeringAmount']),
                               stop_pct=float(r['highYield']),btc=float(r['bidToCoverRatio']),
                               direct=int(r['directBiddersCompetitiveParAwarded']),
                               indirect=int(r['indirectBiddersCompetitiveParAwarded']),
                               dealer=int(r['primaryDealersCompetitiveParAwarded']),
                               competitive=int(r['subtotalCompetitiveParAwardedInsideOfOfferingAmount'])))
    d=a.merge(pd.concat([y,pd.DataFrame(latest)]),on=['date','cusip'],how='left',validate='1:1')
    assert d.btc.notna().all() and d.stop_pct.notna().all()
    assert (d.dealer+d.direct+d.indirect).equals(d.competitive)
    d['pd_pct']=100*d.dealer/d.competitive
    d['usd_bn']=d.amount/1e9
    d['prior5_dates']=d.groupby('asset').date.transform(lambda x:x.shift(5))
    for k in ['pd_pct','btc']:
        d[k+'_last5']=d.groupby('asset')[k].transform(lambda x:x.shift().rolling(5,min_periods=5).mean())
        d[k+'_vs5']=(d[k]-d[k+'_last5']).round(10)
    d=d[d.date.ge('2003-01-01')].copy()
    assert d[['date','asset','group']].reset_index(drop=True).equals(pd.read_csv(T/'09_events.csv')[['date','asset','group']])
    z=pd.read_csv(folder/'crosscheck.csv')
    z=z[z.type.eq('Note')&z.term.isin(TERMS)&z.auction_date.between('2003-01-01','2026-12-25')]
    z=z.rename(columns={'auction_date':'date'})
    j=d.merge(z,on=['date','cusip'],how='outer',validate='1:1')
    assert len(j)==len(d) and j.btc.eq(j.bid_to_cover).all() and j.stop_pct.eq(j.yield_pct).all()
    assert j.dealer.fillna(-1).eq(j.primary_dealers_usd.fillna(-1)).all()
    v=pd.read_csv(folder/'tv.csv')
    for label,k in [('','stop_pct'),(' Bid-to-Cover','btc')]:
        f=v[v.title.str.fullmatch('[257]-Year Note Auction'+label)&v.actual.notna()].copy()
        f['date']=pd.to_datetime(f.date,utc=True).dt.tz_convert(NY).dt.strftime('%Y-%m-%d')
        f['asset']=f.title.str[0]+'y'
        m=f.merge(d,on=['asset','date'],validate='1:1')
        assert len(m)==18 and np.allclose(m.actual.astype(float),m[k])
    y=pd.read_parquet(folder/'treasurydirect_recent.parquet')
    y['date']=y.competitiveAuctionCloseDate.str[:10]
    b=y.merge(d,on=['date','cusip'])
    assert len(b)==21 and b.stop_pct.eq(b.highYield.astype(float)).all() and b.dealer.eq(b.primaryDealersCompetitiveParAwarded.astype(float)).all()
    return d.drop(columns=['amount','direct','dealer','indirect','competitive'])

def upcoming(d):
    a=add_fed(schedule()).rename(columns={'announcement':'qra_announcement'})
    t=pd.read_parquet(folder/'treasurydirect_upcoming.parquet')
    t=t[t.securityType.eq('Note')&t.securityTerm.isin(TERMS)].copy()
    t['date']=pd.to_datetime(t.competitiveAuctionCloseDate.str[:10])
    t['asset']=t.securityTerm.map(TERMS)
    t['announced_usd_bn']=t.offeringAmount.astype(float)/1e9
    t['cut_et']=pd.to_datetime(t.competitiveAuctionCloseTime,format='%I:%M %p').dt.strftime('%H:%M')
    t['announcement']=t.announcementDate.str[:10]
    t['issue']=t.issueDate.str[:10]
    t['notice']=t.treasuryOfferingAnnouncementPressReleaseFileName
    t['cut_sgt']=pd.to_datetime(t.date.dt.strftime('%Y-%m-%d')+' '+t.cut_et).dt.tz_localize(NY).dt.tz_convert('Asia/Singapore').dt.strftime('%Y-%m-%d %H:%M')
    a=a.merge(t[['date','asset','issue','announcement','announced_usd_bn','cusip','notice','cut_et','cut_sgt']],on=['date','asset','issue'],how='left',validate='1:1')
    assert len(t)==3 and a.announced_usd_bn.eq(a.planned_usd_bn).sum()==3
    # Only December has a five-auction benchmark and a known last decision.
    ix=a.date.gt('2026-12-31')
    a.loc[ix,['fed_date','fed_bp','last_move_date','last_move_bp']]=[pd.NaT,np.nan,pd.NaT,np.nan]
    for k in ['raising','raising_92d']:
        a[k]=a[k].astype('boolean').mask(ix)
    prior=d.groupby('asset').tail(5).groupby('asset')[['btc','pd_pct']].mean()
    for k in prior:
        a[k+'_last5']=a.asset.map(prior[k]).mask(ix)
    save(a,'schedule')

if __name__=='__main__':
    d=awards()
    upcoming(d)
    save(d,'results')
    print(d.groupby('asset')[['btc','pd_pct','btc_vs5','pd_pct_vs5']].count())
    print(pd.read_csv(T/'09_schedule.csv').head(3).to_string(index=False))
