"""ISM clocks. Align to the last bar *ending* at 10:00 New York.

Do not join price levels from different instruments inside a return. Keep
daily and pre-release anchors separate, including on dates with both.
"""
from functools import lru_cache
from io import BytesIO
from zipfile import ZipFile
import json

import numpy as np
import pandas as pd
import pandas_market_calendars as mc

from common import blob, state, usdjpy, y2, nearest, FIELDS
from t02_events import C58, CUTOFF, event_list
from t02_clock import es_quotes, gold_checks
from t02_inputs import NY, WORK, DETAIL

SYMBOLS = dict(TU='ZT', TY='ZN', DXY='DX-Y.NYB', USDJPY='USDJPY', ES='ES', Gold='GC', DX='DX-Y.NYB')
TFF = dict(TU='042601',TY='043602',DXY='098662',USDJPY='097741',ES='13874A',Gold=None,DX='098662')
CLOSE = dict(TU='15:00',TY='15:00',DXY='17:00',USDJPY='17:00',ES='16:00',Gold='13:30',DX='15:00')
CUT = CUTOFF+pd.Timedelta('17h')
WINDOWS = ['m30','m60','close','next','after30','daily0','daily1','overnight']
START = pd.Timestamp('2006-01-01')


@lru_cache(None)
def yahoo(ticker, width):
    doc, = json.loads((WORK/f'{ticker}{width}.json').read_text())['chart']['result']
    assert doc['meta']['dataGranularity']==width
    ix = pd.to_datetime(doc['timestamp'],unit='s',utc=True).tz_convert(NY).tz_localize(None)
    x = pd.DataFrame(doc['indicators']['quote'][0], index=ix)
    # Repeated 01:00 on US autumn Sundays is outside every session here.
    x=x[ix.weekday<5]
    ix=x.index
    assert x.index.is_unique and x.index.is_monotonic_increasing
    if width=='1d':
        x = x[(ix.hour<17) & (ix.weekday<5)]
        x.index = x.index.normalize()
        assert x.index.is_unique
    else:
        step = {'5m':5, '1h':60}[width]
        ok = (ix.second==0) & (ix.minute%step==0)
        if ticker not in ['DX-Y.NYB','USDJPY']:
            ok &= x.volume.gt(0).values
        x = x.loc[ok]
        x.index = x.index+pd.Timedelta(minutes=step)
    return x.close.loc[:CUT]


@lru_cache(None)
def settlement_dates():
    # US regular settlement calendar plus any additional dated prints in daily().
    return mc.get_calendar('NYSE').schedule(START,CUTOFF).index


def daily(a):
    if a=='USDJPY':
        return usdjpy().loc[START:CUTOFF]
    x = yahoo(SYMBOLS[a],'1d')
    cal = settlement_dates().union(x[x.notna()].index)
    # No dropping scheduled blanks. Non-settlement holidays only enter on a dated mark.
    return x.reindex(cal).rename(a)


def quote(p, clock):
    x = p.between_time(clock,clock)
    x.index = x.index.normalize()
    assert x.index.is_unique
    return x


def futures(a):
    x = pd.read_csv(WORK/f'{a}.csv')
    if a=='ES':
        # DexWilder 5m NY bar opens.
        t = pd.to_datetime(x.datetime)+pd.Timedelta('5min')
        valid = x.volume.gt(0)&x.close.between(x.low,x.high)
        return pd.Series(x.close.where(valid).values,index=t).sort_index()
    x=x[x.Date.str[-4:].ge('2006')]
    # nl2992 5m closes. DX wall time is NY, notes Chicago (C19 clock audit).
    t=pd.to_datetime(x.Date+' '+x.Time,format='%m/%d/%Y %H:%M')
    if a in ('TU','TY'):
        t += pd.Timedelta('1h')
    valid=x.Volume.gt(0)&x.Close.between(x.Low,x.High)
    return pd.Series(x.Close.where(valid).values,index=t).sort_index()


def fx():
    out=[]
    with ZipFile(WORK/'USDJPY.zip') as z:
        for k in sorted(z.namelist()):
            if '/1/' not in k or not k.endswith('.parquet') or k.split('_')[-1]<'2006':
                continue
            x=pd.read_parquet(BytesIO(z.read(k)))
            t=pd.DatetimeIndex(pd.to_datetime(x.time,unit='s',utc=True)).tz_convert(NY).tz_localize(None)
            valid=x.volume.gt(0)&x.close.between(x.low,x.high)&x.low.gt(0)
            s=pd.Series(x.close.where(valid).values,index=t+pd.Timedelta('1min'))
            out.append(s.between_time('10:00','11:00'))
    return pd.concat(out).sort_index()


def gold():
    x=pd.read_parquet(WORK/'gold.parquet', columns=['high','low','close','tick_volume'])
    valid=x.tick_volume.gt(0)&x.close.between(x.low,x.high)&x.low.gt(0)
    s=x.close.where(valid)
    s.index=s.index.tz_convert(NY).tz_localize(None)+pd.Timedelta('1min')
    # The first week and 2 Feb 2018 have a one-hour-late server clock.
    # Check daily maintenance breaks and Friday terminal timestamps first.
    stamp=s.index-pd.Timedelta('1min')
    gap=stamp.to_series().diff().dt.total_seconds()/60
    late=gap[(gap.between(50,70)) & (stamp.hour==19)]
    assert late.index.strftime('%F').tolist()==list(pd.date_range('2017-05-01','2017-05-04').strftime('%F'))
    fridays=stamp[stamp.weekday==4]
    last=fridays.to_series().groupby(fridays.normalize()).max()
    assert list(last.index[last.dt.hour==17].strftime('%F'))==['2017-04-28','2017-05-05','2018-02-02']
    adjust=(stamp<'2017-05-06') | (stamp.normalize()==pd.Timestamp('2018-02-02'))
    s.index=s.index-pd.to_timedelta(adjust.astype(int),unit='h')
    return s.between_time('08:00','16:00')


def clock_checks(a, s, events):
    """Check noon and afternoon *non-ISM* 60m returns against Yahoo H1."""
    h=yahoo(SYMBOLS[a],'1h')
    end=h.index[(h.index.hour>=12)&(h.index.hour<=14)&(~h.index.normalize().isin(events))]
    def moves(src, minutes):
        keys=end+pd.Timedelta(minutes=minutes)
        return pd.Series(src.reindex(keys).values/src.reindex(keys-pd.Timedelta('1h')).values-1)
    base=moves(h,0)
    result=[]
    for offset in [-60,-5,0,5,60]:
        alt=moves(s,offset)
        both=pd.DataFrame(dict(h=base,alt=alt)).dropna()
        result.append(dict(asset=a, minute_shift=offset,n=len(both),corr=both.h.corr(both.alt)))
    df=pd.DataFrame(result)
    assert df.loc[df['corr'].idxmax(),'minute_shift']==0 and df['corr'].max()>.7, df
    return result


def changes(s, width, idx, nxt, a, source, final=None):
    assert s.index.is_unique
    start=quote(s,'10:00').reindex(idx)
    q=pd.DataFrame(index=idx)
    for m,clock in [(30,'10:30'),(60,'11:00')]:
        if m%width:
            q[f'm{m}']=np.nan
            continue
        bars=s.between_time('10:00',clock,inclusive='right')
        full=bars.groupby(bars.index.normalize()).count().eq(m//width)
        target=quote(s,clock).where(full)
        q[f'm{m}']=1e4*(target.reindex(idx)/start-1)
    c=quote(s,CLOSE[a]) if final is None else final
    if a in ('TU','TY') and width==5 and source.startswith(('TU','TY')):
        # The 3 July 2007 SIFMA close was 14:00. The dated tape ends there too.
        short=pd.Timestamp('2007-07-03')
        close=mc.get_calendar('SIFMA_US').schedule(short,short,tz=NY).market_close.iloc[0]
        assert close.strftime('%H:%M')=='14:00'
        t=close.tz_localize(None)
        assert s.loc['2007-07-03'].last_valid_index()==t
        c.loc[short]=s[t]
    now=c.reindex(idx)
    later=pd.Series(c.reindex(nxt).values,index=idx)
    q['close']=1e4*(now/start-1)
    q['next']=1e4*(later/start-1).where(now.notna())
    q['source']=source
    return q


def cash_dollar(x):
    # C58 measured exact differences. Convert via the pre-10:00 level of the same tape.
    panel=pd.read_csv(BytesIO(blob(C58,'research/c58/tables/windows.csv.gz')),compression='gzip')
    panel=panel[panel.asset.eq('DXY')&panel.time_utc.isin(x.ff_utc)].copy()
    panel.index=pd.to_datetime(panel.time_utc,utc=True).dt.tz_localize(None).dt.normalize()
    q=pd.DataFrame(index=panel.index)
    for k in ['m30','m60','close','next']:
        q[k]=(1e4*panel[k]/panel.anchor).where(panel[k+'_src'].eq(panel.m60_src))
    q['source']=panel.m60_src
    # C58 can use a different source in the incomplete hour of 2 Dec 2024.
    # Recover the 1m tape's own anchor for its 30m, close and next returns.
    minute=pd.read_csv(WORK/'dxy_minute.csv')
    ts=pd.DatetimeIndex(pd.to_datetime(minute.Datetime,utc=True)).tz_convert(NY).tz_localize(None)
    minute.index=ts+pd.Timedelta('1min')
    anchor=quote(minute.Close.where(minute.Close.between(minute.Low,minute.High)),'10:00')
    fix=q.index[q.m30.isna() & panel.m30.notna()]
    assert list(fix.strftime('%F')) == ['2024-12-02']
    for d in fix:
        for k in ['m30','close','next']:
            assert panel.loc[d,k+'_src']=='kg_DXY_1m'
            q.loc[d,k]=1e4*panel.loc[d,k]/anchor[d]
        q.loc[d,'source']='kg_DXY_1m, 60m only AFRP_DXY_1h'
    q['next']=q.next.where(q.close.notna())
    return q.reindex(x.index)


def intraday(a, events, nxt, checks):
    idx=events.index
    if a=='DXY':
        return cash_dollar(events)
    if a=='USDJPY':
        s=fx()
        d=changes(s,1,idx,nxt,a,'OANDA M1 / NY17',final=usdjpy())
        # A few M1 paths fail the every-minute check, but have all C58 M5
        # closes including both endpoints. Check the pre-release anchor too.
        raw=pd.read_csv(BytesIO(blob(C58,'research/c58/tables/windows.csv.gz')),compression='gzip')
        u=raw[raw.asset.eq('USDJPY') & raw.time_utc.isin(events.ff_utc)].copy()
        u.index=pd.to_datetime(u.time_utc,utc=True).dt.tz_localize(None).dt.normalize()
        u=u.reindex(idx)
        anchor=quote(s,'10:00').reindex(idx)
        for col in ['m30','m60']:
            alt=(100*u[col]/u.anchor).where(u[col+'_src'].eq('USDJPY_OANDA'))
            overlap=(d[col]-alt).abs().dropna()
            assert len(overlap)>180 and overlap.max()<1e-5
            take=d[col].isna() & alt.notna() & (anchor-u.anchor).abs().lt(1e-6)
            d.loc[take,col]=alt[take]
            d.loc[take,'source']='OANDA M1 + C58 M5 / NY17'
    else:
        s=gold() if a=='Gold' else futures(a)
        if a!='DX':
            checks.extend(clock_checks(a,s,idx))
        if a=='Gold':
            gold_checks(s,futures('TY'),idx).to_csv(DETAIL/'t02_xau_clock.csv',index=False,float_format='%.5f')
        d=changes(s,1 if a=='Gold' else 5,idx,nxt,a,
                  'Exness XAU M1' if a=='Gold' else a+' M5')
    if a=='ES':
        old=es_quotes(idx,nxt)
        take=d.m60.isna() & old.m60.notna()
        d.loc[take]=old.loc[take]
    if a!='DX':
        for width,interval in [(5,'5m'),(60,'1h')]:
            sym=SYMBOLS[a]
            bars=yahoo(sym,interval)
            # Gold H1 has no exact 13:30. Use the same contract's settlement.
            final=daily(a) if a=='Gold' and width==60 else None
            later=changes(bars,width,idx,nxt,a,'Yahoo '+sym+' '+interval,final=final)
            take=d[['m30','m60']].isna().all(axis=1) & later.m60.notna()
            d.loc[take]=later.loc[take]
    d.loc[d[['m30','m60','close','next']].isna().all(axis=1),'source']=''
    return d


def turn_legs(dates, asset, s, start, end, name, factor=100, is_yield=False):
    out=[]
    for dt,b,e in zip(dates,start,end):
        if pd.isna(b) or pd.isna(e) or b.year==e.year:
            continue
        pivot=s.index[s.index.searchsorted(pd.Timestamp(b.year,12,31),side='right')-1]
        assert b<=pivot<=e and e.year==b.year+1
        def move(l,r):
            if s.loc[l:r].isna().any():
                return np.nan
            return factor*(s[r]-s[l] if is_yield else s[r]/s[l]-1)
        out.append(dict(event=dt,asset=asset,window=name,start=b,year_end_close=pivot,
                        end=e,start_to_turn=move(b,pivot),turn_to_end=move(pivot,e)))
    return out


def build():
    x=event_list()
    e=x[x.market_ok]
    idx=e.index
    audit,checks,turns,panels,targets,near=[],[],[],[],[],[]
    for a in SYMBOLS:
        s=daily(a)
        assert idx.isin(s.index).all(),(a,idx.difference(s.index))
        z=s.index.get_indexer(idx)
        prev,nxt=s.index[z-1],s.index[z+1]
        d=intraday(a,e,nxt,checks)
        d['after30']=d.close-d.m30
        if a!='DX':
            d['daily0']=(s/s.shift()-1).reindex(idx)*1e4
            d['daily1']=((s.shift(-1)/s.shift()-1).where(s.notna())).reindex(idx)*1e4
            d['overnight']=(s.shift(-1)/s-1).reindex(idx)*1e4
            for tag,ends in [('daily0',idx),('daily1',nxt)]:
                turns.extend(turn_legs(idx,a,s,prev,ends,tag,1e4))
        else:
            d[['daily0','daily1','overnight']]=np.nan
        d['asset']=a
        d['pre_session']=prev
        d['next_session']=nxt
        d['intraday_close_NY']=CLOSE[a]
        d['next_close_NY']=CLOSE[a]
        if a in ('TU','TY'):
            d.loc[d.next_session.eq(pd.Timestamp('2007-07-03')),'next_close_NY']='14:00'
        if a=='ES':
            for col,dates in [('intraday_close_NY',idx),('next_close_NY',nxt)]:
                d.loc[dates.isin(pd.to_datetime(['2018-07-03','2023-07-03'])),col]='13:00'
        d['state_series']=SYMBOLS[a]
        st=state(s,TFF[a])
        d=d.join(st.reindex(prev).set_axis(idx)).join(e[['cell','regime','discord','emp_side','headline','prices','employment','headline_z','prices_z','employment_z']])
        target=st.loc[CUTOFF]
        targets.append(dict(asset=a,date=CUTOFF,**target.to_dict()))
        for k,mask in [('discord',d.discord),('miss_beat',d.cell.eq('miss_beat')),('beat_miss',d.cell.eq('beat_miss'))]:
            match=nearest(d[mask].reset_index(),target)
            match['pool']=k
            near.append(match)
        for n in (5,21):
            turns.extend(turn_legs(idx,a,s,s.index[z-n-1],prev,f'w{n}_pct'))
            y=y2()
            iy=y.index.searchsorted(prev,side='right')-1
            turns.extend(turn_legs(idx,a,y,y.index[iy-n],y.index[iy],f'y{n}_bp',is_yield=True))
        panels.append(d.reset_index())
        for dt in pd.date_range('2026-12-22',CUTOFF):
            audit.append(dict(asset=a,series=SYMBOLS[a],date=dt,close=s.get(dt),status=(
                'closed' if dt not in s.index else 'observed' if pd.notna(s[dt]) else 'unknown'),
                series_end=s.last_valid_index(), intraday_last_event=d.m60.last_valid_index()))
        print(a,d[WINDOWS].count().to_dict(),target.to_dict(),flush=True)
    ledger=pd.concat(panels)
    prior=pd.read_csv(WORK/'c19_events.csv')
    prior=prior[prior.target.eq('M')].copy()
    prior['date']=pd.to_datetime(prior.release_ny.str[:10])
    same=ledger.merge(prior,on=['date','asset'],suffixes=('_new','_old'))
    reconcile=[]
    for a,g in same.groupby('asset'):
        for w in ['m30','m60','close']:
            if a=='DXY' and w=='close':
                continue  # C19 uses a different end mark for the index.
            gap=(g[w+'_new']-g[w+'_old']).abs().dropna()
            assert gap.max()<.01, (a,w,gap.max())
            reconcile.append(dict(asset=a,window=w,paired=len(gap),max_abs_gap_bp=gap.max()))
    pd.DataFrame(reconcile).to_csv(DETAIL/'t02_reconcile.csv',index=False,float_format='%.9f')
    for name,obj in [('reactions',ledger),('nearest',pd.concat(near)),('audit',pd.DataFrame(audit)),
                     ('state_now',pd.DataFrame(targets)),('clock_check',pd.DataFrame(checks)),('turn',pd.DataFrame(turns))]:
        obj.to_csv(DETAIL/f't02_{name}.csv',index=False,float_format='%.7f')


if __name__=='__main__':
    build()
