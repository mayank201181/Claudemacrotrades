"""Daily response grids and C12 state splits, after frozen annual-plan roster."""
import numpy as np
import pandas_market_calendars as pmc
import common as cm
from t09_inputs import *
from t11_roster import CACHE as JP
R_SHA='f600afd1281301880750f070a56abdb54792483bc70733143932f1c316e698f6'
CAL={'JP':'JPX','KR':'XKRX','UK':'XLON','DE':'XETR','IT':'XMIL','ID':'XIDX','IN':'XBOM'}
TEN=['2','3','10','30']
MKT=['3','10','30','10s30s']
STATES=['w5','w21','ma50','ma200','rv','y5','y21']
DAILY=['D0','D1','D2','through1','through2','through2_dec','through2_jan','before10','before10_dec','before10_jan','to_dec','january','jan_announcement']


def save(d,name):
    d.to_csv(O/f't09_{name}.csv',index=False,float_format='%.8g')


def load(f,**kw):
    d=pd.read_csv(C/f,index_col=0,**kw)
    d.index=pd.to_datetime(d.index)
    return d.sort_index().loc['2008':END]


def vendor(f):
    q=pd.read_csv(C/f,index_col=0)
    q.index=pd.to_datetime(q.index,format='%m/%d/%Y')
    assert q.index.is_unique and pd.api.types.is_numeric_dtype(q.Price)
    return q.Price.sort_index().loc[:END]


def prices():
    # Keep true closure days, explicit gaps and no carry-forward.
    raw={}
    jp=[]
    for nm in ['long','short']:
        q=pd.read_csv(JP/(nm+'.csv'),skiprows=1,index_col=0,encoding='cp932',na_values='-')
        q.index=pd.to_datetime(q.index,format='%Y/%m/%d',errors='coerce')
        jp.append(q[q.index.notna()])
    raw['JP']=pd.concat(jp).loc['2008':END,[t+'Y' for t in TEN]].set_axis(TEN,axis=1)
    raw['DE']=pd.DataFrame({t:load('fresh_de'+t+'.csv',comment='#').value for t in TEN})
    previous_de=pd.DataFrame({t:load('de'+t+'.csv',comment='#').value for t in TEN})
    assert previous_de.equals(raw['DE'].loc[:'2026-12-28'])
    for t in TEN:
        check=load('fresh_jp'+t+'.csv',comment='#').value
        assert raw['JP'][t].equals(check)
    raw['KR']=load('kr_rates.csv')[['ktb'+t for t in TEN]].set_axis(TEN,axis=1)
    old=load('uk_full.csv')[['y2','y10','y30']].rename(columns=lambda k:k[1:])
    new=load('GeorgeWG123-BoE_spot_curve.csv')[[t+'.0' for t in TEN]].set_axis(TEN,axis=1)
    delta=(old-new[old.columns]).abs().stack()
    assert len(delta)>6000 and delta.quantile(.99)<.001,delta.describe()
    full=load('uk_ak.csv')[[t+'.00000' for t in TEN]].set_axis(TEN,axis=1)
    assert (full-new).abs().stack().quantile(.99)<.001
    raw['UK']=full
    it=load('it_jul.csv')[['3Y','10Y','30Y']].set_axis(['3','10','30'],axis=1)
    it['2']=vendor('TahaAghlotat29-IT_2Y.csv')
    raw['IT']=it
    recent_rows=[]
    for stamp in cm.AUDIT:
        f=C/f'in_ccil_{stamp.date()}.json'
        if f.exists():
            obj=json.loads(f.read_text())['curve']
            assert obj['date']==str(stamp.date())
            recent_rows.append({'date':stamp,**{r['bucket']:r['ytm'] for r in obj['points'] if r['issuer']=='Centre'}})
    save(pd.DataFrame(recent_rows).set_index('date').reindex(cm.AUDIT).reset_index(names='date'),'ccil')
    raw['ID']=pd.DataFrame({t:vendor('ID'+t+'.csv') for t in ['3','10','30']})
    # Use cash benchmarks through the end of 2024, then CCIL fitted spots. Never cross this break.
    incash=pd.DataFrame({t:vendor('IN'+t+'.csv') for t in TEN}).loc[:'2024-12-31']
    recent=pd.read_csv(C/'in_spot.csv',index_col=0)[TEN]
    recent.index=pd.to_datetime(recent.index,format='%d-%m-%Y')
    assert recent.index.is_unique and recent.index.min()==pd.Timestamp('2024-01-01')
    raw['IN']=pd.concat([incash,recent.sort_index().loc['2025':]])
    grids={};coverage=[];audit=[]
    for country,x in raw.items():
        grid=pmc.get_calendar(CAL[country]).valid_days('2008-01-01','2027-02-05').tz_localize(None)
        x=x.reindex(columns=TEN)
        if country in ('JP','KR','DE','UK'):
            extra=x.index[x.notna().any(axis=1) & (x.index.weekday<5)]
            grid=grid.union(extra).sort_values()
        p=x.reindex(grid)
        assert p.index.is_unique and p.index.is_monotonic_increasing
        p['10s30s']=p['30']-p['10']
        grids[country]=p
        for m in [*TEN,'10s30s']:
            z=p[m].loc['2010':END]
            src='missing'
            if z.notna().any():
                src=z.last_valid_index().date().isoformat()
            coverage.append(dict(country=country,market=m,from_date=z.first_valid_index(),last=src,
                               n=z.notna().sum(),missing_between=int(z.loc[z.first_valid_index():z.last_valid_index()].isna().sum()) if src!='missing' else None,
                               unpriced_to_cut=z.isna().sum()))
        f=p.reindex(cm.AUDIT)
        f.insert(0,'country',country)
        f['grid']=np.where(f.index.isin(grid),'session','closed')
        f['status']=np.select([~f.index.isin(grid),f[TEN].isna().all(axis=1),f[TEN].isna().any(axis=1)],
                              ['closed','blank','incomplete'],default='complete')
        audit.append(f.reset_index(names='date'))
    save(pd.DataFrame(coverage),'coverage')
    save(pd.concat(audit),'audit')
    return grids


def valid(x,c,i,j):
    return 0<=i<=j<len(x) and x.index[j]<=END and x.iloc[i:j+1].notna().all() and not (
        c=='IN' and x.index[i]<pd.Timestamp('2025-01-01')<=x.index[j])


def move(x,c,i,j):
    if valid(x,c,i,j):
        return round(100*(x.iloc[j]-x.iloc[i]),7)
    return np.nan


def turns(x,c,i,j,r,label,pieces):
    if x.index[i].year==x.index[j].year:
        return move(x,c,i,j)
    cut=x.index.searchsorted(pd.Timestamp(x.index[j].year,1,1))-1
    assert x.index[i].year==x.index[cut].year
    r[label+'_dec']=move(x,c,i,cut)
    r[label+'_jan']=move(x,c,cut,j)
    pieces.append(dict(country=c,date=r['date'],market=r['market'],window=label,start=x.index[i],turn=x.index[cut],
                       end=x.index[j],to_turn=r[label+'_dec'],from_turn=r[label+'_jan']))
    return np.nan


def observations(a,grids):
    rows=[];pieces=[]
    for (c,g) in a.groupby('country'):
        p=grids[c]
        for m in MKT:
            x=p[m]
            s=cm.state(x,rates=p['2'],yield_asset=True)
            if c=='IN':
                # Restart all state indicators at the source change.
                later=p.loc['2025':]
                s.loc[later.index]=cm.state(later[m],rates=later['2'],yield_asset=True)
            for e in g.itertuples():
                d=e.date
                shift=1 if c=='KR' and e.annual else 0
                i=x.index.searchsorted(d+pd.Timedelta(days=shift))
                prev=i-1
                r=dict(country=c,date=d,fy=e.fy,market=m,quality=e.quality,annual=e.annual,share=e.share_cut,
                       net_change=e.change_net,long_change=e.change_long_amount,share_change=e.change_long_pct,
                       vanilla_change=e.change_vanilla_pct,previous=x.index[prev],start10=x.index[i-11],D0_date=x.index[i],
                       D1_date=x.index[i+1],D2_date=x.index[i+2],prior_pct=x.iloc[prev],**s.iloc[prev][STATES].round(8).to_dict())
                for k in [0,1,2]:
                    r[f'D{k}']=move(x,c,i+k-1,i+k)
                for label,j,b in [('before10',i-11,prev),('from_Dminus10',i-10,prev),('through1',prev,i+1),('through2',prev,i+2)]:
                    r[label]=turns(x,c,j,b,r,label,pieces)
                # An event in January is measured only to the end of that January.
                yr=d.year+int(d.month!=1)
                year_end=x.index.searchsorted(pd.Timestamp(yr,1,1))-1
                end=x.index.searchsorted(pd.Timestamp(yr,2,1))-1
                r['jan_end']=x.index[end]
                if d.month==1:
                    r['jan_announcement']=move(x,c,prev,end)
                else:
                    r['year_end']=x.index[year_end]
                    r['to_dec']=move(x,c,prev,year_end)
                    r['january']=move(x,c,year_end,end)
                # Retain the sign only for persistence across a turn.
                for key,j in [('held_to_jan',end),('lower_through2',i+2)]:
                    ch=move(x,c,prev,j)
                    r[key]=int(ch<0) if pd.notna(ch) else np.nan
                for k,z in [('w',x),('y',p['2'])]:
                    for n in (5,21):
                        field=k+str(n)
                        if x.index[prev-n].year!=x.index[prev].year:
                            parts={**r}
                            turns(z,c,prev-n,prev,parts,field,pieces)
                            r[field+'_turn']=1
                rows.append(r)
    panel=pd.DataFrame(rows)
    out=panel.copy()
    for f in ['w5','w21','y5','y21']:
        out[f+'_sign']=np.sign(panel[f])
        if f+'_turn' in out:
            out.loc[out[f+'_turn'].eq(1),f]=np.nan
            out=out.drop(columns=f+'_turn')
    save(out,'windows')
    save(pd.DataFrame(pieces),'turns')
    return panel


def counts(v):
    z=v.dropna()
    return dict(n=len(z),lower=int((z<0).sum()),higher=int((z>0).sum()),median=z.median() if len(z) else None)


def summarize(panel):
    rows=[]
    for (c,m),g in panel.groupby(['country','market']):
        for label,scope in [('annual',g[g.annual]),('context_only',g[~g.annual])]:
            if not len(scope):continue
            splits=[('all','all',scope)]
            if label=='annual':
                for key in ['share','net_change','long_change','vanilla_change',*STATES]:
                    v=scope[key]
                    if v.isna().all():continue
                    if key=='share':group=v
                    else:
                        h=1 if key=='rv' else 0
                        group=np.select([v.isna(),v<h,v>h],['unknown','below','above'],default='equal')
                    for value,sub in scope.groupby(group):
                        splits.append((key,value,sub))
            base={w:counts(scope[w]) for w in DAILY}
            for col,bkt,sub in splits:
                for w in DAILY:
                    if not base[w]['n']:continue
                    rows.append(dict(country=c,market=m,sample=label,split=col,bucket=bkt,events=len(sub),window=w,
                               **counts(sub[w]),**{'all_'+k:v for k,v in base[w].items()}))
    save(pd.DataFrame(rows),'summary')


def neighbours(panel):
    rows=[]
    for m in MKT:
        p=panel[(panel.market==m)&panel.annual]
        for c in ['KR','JP','DE','UK','IN','ID']:
            anchor=p[p.country==c].sort_values('date').iloc[-1]
            if anchor[STATES].notna().sum()<3:continue
            for scope in ['domestic','pooled']:
                candidates=p[p.date<anchor.date]
                if scope=='domestic':candidates=candidates[candidates.country==c]
                if not len(candidates):continue
                hits=cm.nearest(candidates,anchor)
                if len(candidates)==1 and not len(hits):
                    # Report the single domestic precedent and its distance on pooled scales.
                    scales=p[(p.date<anchor.date)]
                    if len(scales)>1:
                        one=candidates.iloc[0]
                        errs=[]
                        for block in [('w5','w21'),('ma50','ma200'),('y5','y21'),('rv',)]:
                            z=[((one[v]-anchor[v])/scales[v].std())**2 for v in block
                               if pd.notna(one[v]) and pd.notna(anchor[v]) and scales[v].std()>0]
                            if z:errs.append(np.mean(z))
                        if len(errs)>=3:
                            hits=candidates.assign(blocks=len(errs),distance=np.sqrt(np.mean(errs)))
                            scope='domestic_single_pooled_scale'
                for j,h in enumerate(hits.itertuples(),1):
                    rows.append(dict(target=c,target_event=anchor.date,target_pre=anchor.previous,market=m,scope=scope,
                                rank=j,country=h.country,date=h.date,blocks=h.blocks,distance=h.distance,share=h.share,
                                D0=h.D0,D1=h.D1,D2=h.D2,through2=h.through2,through2_dec=h.through2_dec,
                                through2_jan=h.through2_jan,january=h.january,jan_announcement=h.jan_announcement))
    save(pd.DataFrame(rows),'nearest')


if __name__=='__main__':
    path=O/'t09_roster.csv'
    assert sha256(path.read_bytes()).hexdigest()==R_SHA
    a=pd.read_csv(path,parse_dates=['date'])
    grids=prices()
    panel=observations(a,grids)
    print(panel[panel.annual].groupby(['country','market'])[['D0','D1','D2','january']].count())
    summarize(panel)
    neighbours(panel)
