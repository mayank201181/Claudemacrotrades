"""D14 02, frozen notice-to-effective-date scan. Run with python -B code/t02.py.

Inputs are keyed manual readings of dated public records and the screened tariff
crosswalk. The information clocks freeze before loading any outcome prices.
"""
import hashlib
from math import comb
from functools import lru_cache
import numpy as np
import pandas as pd
from common import ROOT
from markets import price

OUT = ROOT / 'tables'
D = pd.Timedelta(days=1)
FIRST = pd.Timestamp('2017-01-01')
LAST = pd.Timestamp('2026-12-24')
ASSETS = {'SOX':'^SOX', 'Nasdaq100':'^NDX', 'KOSPI':'^KS11',
          'TAIEX':'^TWII', 'HSCEI':'^HSCE', 'USDCNH':'CNH=X',
          'USDKRW':'KRW=X', 'USDTWD':'TWD=X'}
PINS = {
 'rules':'b6d11a8f5edc6694e0bd0a704f95f8e8b9d8c6da1299c2f01fc23866cffad8cd',
 'answers':'69d802decfda9a0d11e5db76ee6d8223fcf202de0a5e85f4698c2ad23832f5e0',
 'tariff_check':'64c5547447190b29b544abe3aa42df500a9469fd8ff12a284e26b0b6e9b83367',
 'register_check':'70943e3c389be401c3689aa030e9dcbac515ea9744511a76168c431200d604ff'}
# China-facing notices from the frozen calendar, classified by scope.
LINK = set('R04 R07 R09 R11 R13 R16 R18 R19 R21 R26 R27 R31 R35 R36 R37 R38 R39 R41 R44 R48 R49 R54'.split())
# Same-package timing caveat. Separate exposure to unrelated third-country measures.
CLOSE = {'KOSPI':'14:30','TAIEX':'13:30','HSCEI':'16:00'}
US_SHUT = set(pd.to_datetime(['2019-06-01','2019-09-01','2020-02-08',
              '2020-08-16','2022-03-26','2025-01-01','2025-05-03','2025-11-01']))


def save(d, label):
    d.to_csv(OUT/f'02_{label}.csv',index=False,date_format='%Y-%m-%d',
             float_format='%.7g',lineterminator='\n')


def read(label, dates):
    f = OUT/f'02_{label}.csv'
    assert hashlib.sha256(f.read_bytes()).hexdigest() == PINS[label]
    return pd.read_csv(f, parse_dates=dates)


def calendar():
    a=read('rules',['announce','start','signed'])
    c=read('answers',['date'])
    g=read('tariff_check',['announce','start'])
    r=read('register_check',['filed','first_date_in_dates'])
    assert r.loc[r.kind.eq('Listing'),'lag_d'].max()<5
    sources=set(pd.read_csv(OUT/'02_sources.csv').key)
    assert set(' '.join(a.sources).split()) <= sources
    assert ((a.start-a.announce).dt.days==a.notice_days).all()
    assert a.notice_days.min()>=5 and a.id.is_unique and c.date.is_unique
    a['shut']=a.start.isin(US_SHUT)
    a['china_scope']=a.id.isin(LINK)
    # First strictly later observed action within 90d of notice. No causal assignment.
    c['id']=['B%02d'%(i+1) for i in range(len(c))]
    c['late']=c.beijing.ge('14:30')
    a['response_id']=''
    a['answer_day']=pd.NaT
    a['answer']=''
    for i,t in a.iterrows():
        if not t.china_scope:
            continue
        x=c.loc[c.date.gt(t.announce)&c.date.le(t.announce+90*D)]
        if not x.empty:
            z=x.iloc[0]
            a.loc[i,['response_id','answer_day','answer']]=[z.id,z.date,z.action]
    for k in ['announce','signed','start']:
        a['days_from_'+k]=(a.answer_day-a[k]).dt.days.astype('Int64')
    # Give equal weight to each calendar day that allows a full observation.
    pool = pd.date_range(FIRST,LAST - 90*D)
    ii = c.date.searchsorted(pool,side='right')
    dates = c.date.to_numpy()
    lags = np.where(ii<len(c), (dates[np.minimum(ii,len(c)-1)] - pool.to_numpy()) / np.timedelta64(1,'D'), np.nan)
    ordinary = lags[lags<=90]
    lag_panel=[]
    for k,t in a[a.china_scope].iterrows():
        x=ordinary-t.notice_days
        lag_panel.append(dict(id=t.id,notice=t.announce,start=t.start,wait_days=t.days_from_announce,
                              since_signature=t.days_from_signed,since_start=t.days_from_start,
                              base_all_days=len(pool),base_match_days=len(ordinary),
                              base_matched_wait_days=np.median(ordinary),
                              base_matched_since_start_days=np.median(x),
                              base_matched_before_start_pct=100*np.mean(x<0)))
    save(pd.DataFrame(lag_panel),'lag_base')
    save(a,'pairings')
    b=c[c.id.isin(a.response_id)].copy()
    # Public date, then first likely responsive venue date. Unknown time = same
    # issuer day in the US, next Asian day for a US statement.
    a['date']=a.announce + D*(a.issuer.eq('US') & a.clock.eq('late')).astype(int)
    a['asia_date']=a.announce + D*(a.issuer.eq('US')|a.clock.eq('late')).astype(int)
    b['asia_date']=b.date + D*b.late.astype(int)
    s=a.assign(date=a.start,asia_date=a.start,group=np.where(a.shut,'start_shut','start_open'))
    e=pd.concat([a.assign(group='announce'),s,b.assign(group='answer')])
    save(e[['date','asia_date','group']].drop_duplicates().sort_values(['date','group']),'events')
    save(b[['id','date','asia_date','action','beijing','time_basis','D11_keys']],'action_keys')
    tech=g[g.technical].groupby(['announce','start'],as_index=False).GTA_ID.size()
    tech['id']=['G%03d'%(i+1) for i in range(len(tech))]
    save(tech,'technical')
    return a,b,tech


def reaction_dates(asset,a,b,g):
    """Date-only CN cases use the documented clock or Beijing-noon approximation."""
    domestic=asset in CLOSE
    earlier=domestic or asset=='USDKRW'
    ann=(a.asia_date if earlier else a.date).copy()
    if domestic and asset=='TAIEX':
        ann.loc[a.id=='R42']+=D
    ans=b.date + D*(b.beijing.ge(CLOSE.get(asset,'24:00'))).astype(int)
    ta=g.announce + D*int(earlier)
    return ann,a.start,ans,ta,g.start


def run():
    a,b,g=calendar()
    us=price('^NDX').loc[FIRST:LAST]
    assert us.index.equals(price('^SOX').loc[FIRST:LAST].index)
    assert set(a.loc[~a.start.isin(us.index),'start'])==US_SHUT
    records=[]
    paired=[]
    for asset,sym in ASSETS.items():
        x=price(sym).loc['2016-12-01':LAST]
        assert x.index.is_unique and x.index.is_monotonic_increasing
        days=x.index
        v=x.to_numpy(float)
        missing=np.r_[0,np.cumsum(~np.isfinite(v)|(v<=0))]
        assert x.loc['2026-12-22':'2026-12-24'].notna().sum()==3
        turn_index={y:days.searchsorted(pd.Timestamp(y,12,31),side='right')-1
                    for y in range(2016,2027)}
        all_days=pd.date_range(FIRST,LAST)
        # Count a comparable market response just once, even for two closure days.
        reopen=np.unique(days.searchsorted(all_days[~all_days.isin(us.index)]))-1
        open_dates=np.unique(days.searchsorted(us.index))-1
        whole=np.arange(days.searchsorted(FIRST)-1,len(x)-1)
        @lru_cache(None)
        def ordinary(span,group):
            start={'shut':reopen,'open':open_dates}.get(group,whole)
            start=start[(start>=0)&(start+span<len(v))]
            fin=start+span
            clear=(missing[fin+1]==missing[start])
            d=(v[fin[clear]]/v[start[clear]]-1)*100
            return len(d),np.median(d),np.mean(d>0)*100,np.median(abs(d))
        def emit(key,phase,group,begin,end):
            if begin<0 or end>=len(v) or end<begin:
                raise ValueError((asset,key,phase,begin,end))
            y=days[begin].year
            split=days[end].year!=y
            mid=turn_index[y] if split else None
            assert not split or begin<=mid<end
            def pct(i,j):
                if missing[j+1]!=missing[i]:return np.nan
                return (v[j]/v[i]-1)*100
            span=end-begin
            comparison=group if phase=='start' else 'all'
            bn,bmd,bup,babs=ordinary(span,comparison)
            records.append(dict(asset=asset,id=key,phase=phase,group=group,
                           from_close=days[begin],to_close=days[end],sessions=span,
                           pct=pct(begin,end),dec_close=days[mid] if split else pd.NaT,
                           to_dec_pct=pct(begin,mid) if split else np.nan,
                           from_dec_pct=pct(mid,end) if split else np.nan,
                           base= comparison,base_n=bn,base_median= bmd,
                           base_up_pct=bup,base_abs_median=babs))
        ann,starts,answers,ta,ts=reaction_dates(asset,a,b,g)
        for batch,public,start in [(a,ann,starts),(g,ta,ts)]:
            for i,t in batch.iterrows():
                left=days.searchsorted(public[i])
                right=days.searchsorted(start[i])
                tag='shut' if start[i] not in us.index else 'open'
                for h in range(3):
                    emit(t.id,'notice',tag,left-1,left+h)
                    emit(t.id,'start',tag,right-1,right+h)
                emit(t.id,'next_only',tag,right,right+1)
                emit(t.id,'between',tag,left,right-1)
        for i,t in b.iterrows():
            ix=days.searchsorted(answers[i])
            for h in range(3):
                emit(t.id,'answer','response',ix-1,ix+h)
        # Pair first notice with each unique first affected start close. Match
        # the same own-session distance using only two valid one-day moves.
        daily = x.pct_change(fill_method=None).abs().to_numpy()*100
        tagged = a.assign(pub=days.searchsorted(ann),begin=days.searchsorted(starts))
        for subset in ['all','shut','open']:
            begin_pool = {'shut':reopen,'open':open_dates}.get(subset,whole)+1
            ts = tagged if subset=='all' else tagged[tagged.shut.eq(subset=='shut')]
            for row in ts.sort_values(['pub','id']).drop_duplicates('begin').itertuples():
                span = row.begin-row.pub
                assert span>=0
                i = begin_pool[(begin_pool-span>=days.searchsorted(FIRST))&(begin_pool<len(x))]
                delta = daily[i]-daily[i-span]
                delta = delta[np.isfinite(delta)]
                paired.append(dict(asset=asset,group=subset,id=row.id,public_close=days[row.pub],
                      first_close=days[row.begin],lag_sessions=span,
                      difference_pp=daily[row.begin]-daily[row.pub],
                      base_n=len(delta),base_abs_difference_pp=np.median(delta),
                      base_start_smaller_pct=np.mean(delta<0)*100))
        ordinary.cache_clear()
    d=pd.DataFrame(records)
    r=d.dec_close.notna()&d.pct.notna()
    assert np.allclose(d.loc[r,'pct'],100*((1+d.loc[r,'to_dec_pct']/100)*(1+d.loc[r,'from_dec_pct']/100)-1))
    save(d,'windows')
    save(pd.DataFrame(paired),'paired_size')
    summarize(d)


def summarize(d):
    # One independent price window per asset, clock and date pair.
    out=[]
    for sample,keep in [('policy',~d.id.str.startswith('G')),('technical',d.id.str.startswith('G')),
                        ('china_scope',d.id.isin(LINK)),('technology',d.id.isin(read('rules',[]).loc[lambda x:x.kind.isin(['investment','export']),'id']))]:
        cases=d.loc[keep & d.pct.notna()]
        for (asset,phase,h),rows in cases.groupby(['asset','phase',np.where(cases.phase.eq('between'),-1,cases.sessions)]):
            for grp in ['all','shut','open']:
                if phase=='answer' and grp!='all':continue
                if phase=='start' and grp=='all':
                    # Pool alongside matching controls from all own dates. Retrieve
                    # this asset's unrestricted controls from its notice panel.
                    base=d.loc[d.asset.eq(asset)&d.phase.eq('notice')&d.sessions.eq(h)].iloc[0]
                else:base=None
                x=(rows if grp=='all' else rows[rows.group.eq(grp)]).drop_duplicates(['from_close','to_close'])
                if x.empty:continue
                y=x.pct
                def comparator(k):
                    if base is not None:return base[k]
                    return x[k].median()
                k,n=(y>0).sum(),len(y)
                p=comparator('base_up_pct')/100
                tail=range(k,n+1) if k>=p*n else range(k+1)
                thin=n<=10
                out.append(dict(sample=sample,asset=asset,phase=phase,group=grp,
                    thin='THIN' if thin else '',first_or_end_dates=' '.join(str(dt.date()) for dt in x.to_close) if thin else '',
                    iid_direction_chance=sum(comb(n,j)*p**j*(1-p)**(n-j) for j in tail) if thin else np.nan,
                    sessions=h,n=len(y),up_n=(y>0).sum(),up_pct=100*(y>0).mean(),
                    base_up_pct=comparator('base_up_pct'),median_pct=y.median(),
                    base_median_pct=comparator('base_median'),abs_median_pct=y.abs().median(),
                    base_abs_median_pct=comparator('base_abs_median'),base_n_min=base.base_n if base is not None else x.base_n.min(),
                    base_n_max=base.base_n if base is not None else x.base_n.max()))
    save(pd.DataFrame(out),'stats')


if __name__=='__main__':
    run()
