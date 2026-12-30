"""Native units at exact closes. Controls selected without looking at price availability."""
from study import *
from events import ff

TS=BASE/'prices'
MIN=pd.Timedelta('1min')
ALLH=['pre',*HORIZONS,'after_close','after_next']
DAILY=['US2','US10','SPXd','DXYd','BB2','BB10','DE2','DE10','FGBLset','FGBSset']


def meetings(f):
    tv=read('input/us_calendar_tradingview_20261226',True)
    last=tv[(tv.title=='Interest Rate')&tv.date.str.startswith('2026-12-09')].iloc[0]
    fed=f[(f.currency=='USD')&(f.name=='Federal Funds Rate')][['time_utc','actual','previous']].copy()
    for col in ['actual','previous']:
        fed[col]=fed[col].str.strip('<%>').astype(float)
    fed.loc[len(f)+1]=[pd.Timestamp(last.date),float(last.actual),float(last.previous)]
    fed['move']=(fed.actual-fed.previous).round(5)
    fed['hike']=(fed.move>0)
    fed['cycle']=fed.move.replace(0,np.nan).ffill()>0
    return save('fomc',fed)


def schedule(x,daily):
    f=ff().sort_values('time_utc')
    fed=meetings(f)
    cal=x[['time_utc','eu']].drop_duplicates().sort_values('time_utc')
    cal=pd.concat([cal,pd.DataFrame({'time_utc':[CUT],'eu':[False]})],ignore_index=True)
    out=[]
    us=f[f.currency.eq('USD')]
    evs=x.groupby(['eu','time_utc']).release.agg('+'.join).to_dict()
    for euro,group in cal.groupby('eu'):
        relevant=f[(f.currency==('EUR' if euro else 'USD')) & f.impact.str.match('High|Medium')]
        avoid=pd.DatetimeIndex(relevant.time_utc)
        zone=DE if euro else NY
        for t in group.time_utc:
            loc=t.tz_convert(zone)
            ref=pd.NaT
            for j in range(1,11):
                k=(loc-pd.DateOffset(days=j)).tz_convert('UTC')
                if k.weekday()<5 and avoid.searchsorted(k-60*MIN)==avoid.searchsorted(k+60*MIN):
                    ref=k
                    break
            dollar=us.iloc[us.time_utc.searchsorted(t):us.time_utc.searchsorted(t+60*MIN)]
            other=relevant.iloc[relevant.time_utc.searchsorted(t):relevant.time_utc.searchsorted(t+60*MIN)]
            out.append(dict(time_utc=t,packet=evs.get((euro,t),'ASOF'),eu=euro,control=ref,
                            usd_hour='|'.join(dollar.name),local_hour='|'.join(other.name)))
    c=pd.DataFrame(out).sort_values('time_utc').reset_index(drop=True)
    c=pd.merge_asof(c,fed.rename(columns={'time_utc':'fomc_utc','actual':'upper'})[
          ['fomc_utc','upper','hike','cycle']],left_on='time_utc',right_on='fomc_utc',allow_exact_matches=False)
    date=c.time_utc.dt.tz_convert(NY).dt.tz_localize(None).dt.normalize()
    for asset in ['US10','DXY','SPX']:
        s=daily[asset].dropna()
        i=s.index.searchsorted(date)-1
        assert (i>=49).all() and (s.index[i]<date).all()
        c[asset+'_day']=s.index[i]
        c[asset]=s.to_numpy()[i]
        c[asset+'_ma']=s.rolling(50).mean().to_numpy()[i]
    c['bond']=c.US10>c.US10_ma
    c['dollar']=c.DXY>c.DXY_ma
    c['stock']=(c.SPX/c.SPX_ma-1).abs()<=.01
    c['joint']=c[['hike','bond','dollar','stock']].all(axis=1)
    assert (c.fomc_utc<c.time_utc).all() and ((c.control<c.time_utc)|c.control.isna()).all()
    save('clocks',c)
    return c[c.packet!='ASOF']


def empty(times,asset):
    v=pd.DataFrame({'time_utc':times,'asset':asset,'unit':UNITS[asset][0],'cost':UNITS[asset][2]})
    for k in ALLH:
        v[k]=np.nan
        v[k+'_src']=''
    return v


def change(asset,book,times):
    v=empty(times,asset)
    factor=UNITS[asset][1]
    for b in book.itertuples():
        p=pd.read_parquet(TS/(b.tape+'.parquet'))
        if not ((times>=p.index.min())&(times<=p.index.max())).any():
            continue
        day=times.tz_convert(b.zone).tz_localize(None).normalize()
        closes=day+pd.Timedelta(b.close+':00')
        def local(stamp):
            return stamp.tz_localize(b.zone).tz_convert('UTC')
        close=local(closes)
        nxt=local(closes+pd.offsets.BDay(1))
        pre=local(closes-pd.offsets.BDay(2))
        # No opening auction or stale SPX as the pre-release print.
        start=p.index.get_indexer(times)
        raw=p.price.to_numpy()
        first=raw[start]
        eligible=start>=0
        if asset=='SPX':
            eligible&=times>local(day+pd.Timedelta('09:30:00'))
        contract=p.contract.to_numpy() if b.contracts else None
        mid=np.full(len(times),np.nan)
        for k,target in zip(['m5','m15','m30','m60','close','next','pre'],
                            [times+MIN*m for m in [5,15,30,60]]+[close,nxt,pre]):
            end=p.index.get_indexer(target)
            good=eligible & (end>=0)
            if k.startswith('m'):
                width=int(k[1:])
                good&=(end-start)*b.step==width
            else:
                good&=target<times if k=='pre' else target>times
            if contract is not None:
                good&=contract[start]==contract[end]
            r=(raw[end]-first)*factor*(-1 if k=='pre' else 1)
            if k=='m15':
                mid[good]=r[good]
            ix=good&v[k].isna().to_numpy()
            v.loc[ix,k]=r[ix]
            v.loc[ix,k+'_src']=b.tape
            if k=='m60':
                v.loc[ix,'anchor']=first[ix]
                v.loc[ix,'endpoint']=raw[end][ix]
            if k in ('close','next'):
                # Follow/fade must start and finish on the same feed as the 15m return.
                take=good&np.isfinite(mid)&(v.m15_src==b.tape).to_numpy()
                v.loc[take,'after_'+k]=(r-mid)[take]
                v.loc[take,'after_'+k+'_src']=b.tape
    return v


def daily_moves(asset,times,daily):
    v=empty(times,asset)
    zone=NY if asset in USAS else DE
    day=times.tz_convert(zone).tz_localize(None).normalize()
    hour='16:00' if zone==NY else '12:00'
    p=None
    if asset.endswith('set'):
        f='BUND' if asset=='FGBLset' else 'SHATZ'
        p=pd.read_csv(M/('f_'+f+'.csv'),index_col='DATETIME',parse_dates=True)
        p=p[['PRICE','PRICE_CONTRACT']].dropna().between_time('23:00','23:00')
        p.index=p.index.normalize()
        s=p.PRICE
        hour='17:15'
    else:
        s=daily[asset.removesuffix('d')].dropna()
    if asset=='DXYd':
        hour='17:00'
    mark=(day+pd.Timedelta(hour+':00')).tz_localize(zone).tz_convert('UTC')
    # Noon series has no same-day post-release observation for a 14:00 CPI.
    earlier=mark<=times
    base=day.where(earlier,day-pd.offsets.BDay(1))
    for k,end in [('close',day),('next',day+pd.offsets.BDay(1))]:
        ok=(mark>times) if k=='close' else np.ones(len(day),bool)
        a=s.reindex(base).to_numpy()
        b=s.reindex(end).to_numpy()
        if p is not None:
            ok&=p.PRICE_CONTRACT.reindex(base).to_numpy()==p.PRICE_CONTRACT.reindex(end).to_numpy()
        v.loc[ok,k]=((b-a)*UNITS[asset][1])[ok]
        v.loc[v[k].notna(),k+'_src']=asset+'_'+hour
    return v


def verify(w):
    rows=[]
    t=w.set_index(['time_utc','asset'])
    def check(field,time,asset,x,y):
        if np.isfinite(y) and np.isfinite(x):
            rows.append(dict(test=field,time_utc=time,asset=asset,c58=x,ref=y,absdiff=abs(x-y)))
    for r in read('c21/tables/market_windows',True).itertuples():
        if r.asset not in ['TU','TY','DX','ES','SPX'] or pd.isna(r.m60):
            continue
        tm=pd.Timestamp(r.time_utc)
        if (tm,r.asset) in t.index:
            p=t.loc[(tm,r.asset)]
            if p.m60_src==r.m60_feed:
                check('C21 same feed 60',tm,r.asset,p.m60,(r.m60_to-r.m60_from)*UNITS[r.asset][1])
    for r in read('c19/tables/market_events',True).itertuples():
        tm=pd.Timestamp(r.release_ny).tz_convert('UTC')
        if r.asset in ('TY','TU','DX') and (tm,r.asset) in t.index:
            p=t.loc[(tm,r.asset)]
            if p.m60_src==r.asset:
                check('C19 same feed 60',tm,r.asset,(p.endpoint/p.anchor-1)*10000,r.m60)
    for r in read('c45/tables/market_euro_unanimous',True).itertuples():
        if r.release=='ea' and r.horizon=='60m' and r.asset=='EUR' and r.unanimous3==1:
            tm=pd.Timestamp(r.time_utc)
            p=t.loc[(tm,'EURUSD')]
            check('C45 EUR 60',tm,'EURUSD',np.log(p.endpoint/p.anchor)*10000,r.change)
    a=save('clock_check',rows)
    print(a.groupby('test').absdiff.agg(['size','max']))


def panel():
    x=read('events')
    x.time_utc=utc(x.time_utc)
    x=x[x.year.between(2010,2026)&x.market_ok&x.actual.notna()&x.consensus.notna()].copy()
    daily=pd.read_parquet(TS/'daily.parquet')
    c=schedule(x,daily)
    idx=read('tape_index')
    books=[]
    for asset in UNITS:
        if asset in ['EURCHF','EURJPY']:
            need=c[c.eu]
        else:
            need=c[(c.eu&(asset in EUAS))|(~c.eu&(asset in USAS))]
        times=pd.DatetimeIndex(pd.concat([need.time_utc,need.control]).dropna().unique()).sort_values()
        if asset in DAILY:
            v=daily_moves(asset,times,daily)
        else:
            v=change(asset,idx[idx.asset==asset],times)
        books.append(v.dropna(subset=ALLH,how='all'))
    for block in books:
        block['cost']=block.cost.astype(float)
    w=pd.concat(books,ignore_index=True)
    for k in ALLH:
        w[k]=w[k].round(7)
    assert not w.duplicated(['time_utc','asset']).any()
    save('windows',w,True)
    verify(w)
    assemble(x,c,w)


def replay():
    x=read('events')
    x.time_utc=utc(x.time_utc)
    x=x[x.year.between(2010,2026)&x.market_ok&x.actual.notna()&x.consensus.notna()].copy()
    c=read('clocks').query('packet!="ASOF"').copy()
    c.time_utc=utc(c.time_utc)
    c.control=utc(c.control)
    w=read('windows')
    w.time_utc=utc(w.time_utc)
    assemble(x,c,w)


def assemble(x,c,w):
    mw=w.drop(columns=['anchor','endpoint']+[k+'_src' for k in ALLH])
    x=x.merge(c[['time_utc','eu','hike','cycle','bond','dollar','stock','joint','control','usd_hour']],
              on=['time_utc','eu'],validate='m:1').merge(mw,on='time_utc',how='inner')
    x=x[(x.eu&x.asset.isin(EUAS+['EURJPY','EURCHF']))|(~x.eu&x.asset.isin(USAS))]
    x=x.merge(mw[['time_utc','asset',*ALLH]].rename(columns={'time_utc':'control',**{k:'c_'+k for k in ALLH}}),
              on=['asset','control'],how='left',validate='m:1')
    x['polarity']=np.where(x.asset.isin(['TU','TY','US2CFD','US10CFD','FGBL','FGBS','BundCFD','FGBLset','FGBSset'])|
           (x.asset.eq('EURUSD')&~x.eu)|
           (x.asset.isin(['ES','SPX','SPXd','SPCFD'])&x.release.isin(['M_prices','S_prices','AHE'])),-1,1)
    x.loc[x.release=='U3','polarity']*=-1
    x['direction']=x.polarity*np.sign(x.surprise)
    x['pre_signed']=x.direction*x.pre
    for k in ['close','next']:
        for prefix in ['','c_']:
            move=x[prefix+'m15']
            rest=x[prefix+'after_'+k]
            z=np.sign(move).where(move!=0)*rest
            x[prefix+'follow_'+k]=z-x.cost
            x[prefix+'fade_'+k]=-z-x.cost
    x=x.sort_values(['release','asset','time_utc'])
    x.to_parquet(BASE/'market.parquet',index=False)
    save('market_events',x.drop(columns=['source','time_sgt','clock','market_ok','change']),True)
    print(x.groupby('asset')[['m5','m15','m60','close','next']].count())
    print(c[['hike','cycle','bond','dollar','stock','joint']].sum())


if __name__=='__main__':
    panel()
