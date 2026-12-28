"""TU price path, NY stamps, cash endpoint bounds and independent roll check."""
import json
from pathlib import Path
import numpy as np
import pandas as pd

from sale_inputs import C

TICKS=256
NY='America/New_York'
COST_TICKS=2.
CASH_COST_BP=.25


def archive():
    # D14 intraday.five volume and duplication checks, additionally keep high and low.
    f=pd.read_csv(Path('.cache/min')/'TU-5minHLV.csv')
    t=pd.DatetimeIndex(pd.to_datetime(f.Date+' '+f.Time,format='%m/%d/%Y %H:%M'))
    f.index=t.tz_localize('America/Chicago',ambiguous='NaT',nonexistent='NaT').tz_convert(NY).tz_localize(None)
    ok=(f.Volume.gt(0)|f.High.gt(f.Low)) & f.Close.between(f.Low,f.High) & f.index.notna()
    return f.loc[ok & ~f.index.duplicated(keep=False)].sort_index()


def yahoo(filename,intraday=False):
    data=json.loads((C/filename).read_text())['chart']['result'][0]
    t=pd.to_datetime(data['timestamp'],unit='s',utc=True).tz_convert(NY).tz_localize(None)
    frame=pd.DataFrame(data['indicators']['quote'][0],index=t if intraday else t.normalize())
    return frame[~frame.index.duplicated(keep=False)&frame.close.notna()].sort_index()


def clock_checks(s,b):
    # Validate the timestamp-to-NY offset excluding the entire holiday test interval.
    # Match price CHANGES, because the five-minute series is continuous/back-adjusted.
    y=s[s.index.minute==0]
    y=y[(y.index.hour>=10)&(y.index.hour<=15)]
    y=y[~((y.index.month==12)&(y.index.day>=24))]
    deltas=y-y.reindex(y.index-pd.Timedelta(hours=1)).to_numpy()
    validated={}
    checks=[]
    for year,g in deltas.groupby(deltas.index.year):
        if not b.index.min().year<=year<=b.index.max().year:
            continue
        scores=[]
        for offset in range(-8,9):
            idx=g.index+pd.Timedelta(hours=offset)
            p=b.reindex(idx)
            m=b.reindex(idx-pd.Timedelta(hours=1))
            x=pd.Series(np.where(p.PRICE_CONTRACT.to_numpy()==m.PRICE_CONTRACT.to_numpy(),
                                 p.PRICE.to_numpy()-m.PRICE.to_numpy(),np.nan),index=g.index)
            n=(x.notna()&g.notna()).sum()
            rho=x.corr(g) if n>=100 and x.std()>0 else np.nan
            if pd.notna(rho):
                scores.append((rho,offset,n))
        if scores:
            scores.sort(reverse=True)
            rho,offset,n=scores[0]
            runner=scores[1][0] if len(scores)>1 else np.nan
            good=rho>=.8 and rho-runner>=.1
            checks.append([year,offset,n,rho,runner,good])
            if good:
                validated[year]=offset
    pd.DataFrame(checks,columns='year archive_minus_NY_hours n correlation runner_up accepted'.split()).to_csv(
        'tables/1_clocks.csv',index=False,float_format='%.7g')
    return validated


def price(q,date,minute):
    return q.get(date+pd.Timedelta(minutes=minute),np.nan)


def move(a,b):
    return np.round((a-b)*TICKS,5)


def tu_paths(events,curves):
    f=archive()
    s=f.Close
    yd=yahoo('y_ZT=F_1d')
    hr=yahoo('zt_1h',True)
    b=pd.read_csv(C/'roll.csv',parse_dates=['DATETIME'],index_col='DATETIME').sort_index()
    b=b[~b.index.duplicated(keep=False)]
    offset=clock_checks(s,b)
    day=f[f.index.hour<=15].groupby(f[f.index.hour<=15].index.normalize())
    adr=(day.Low.min().rsub(day.High.max())*TICKS).where(day.size().ge(30))
    daily=(yd.high-yd.low)*TICKS
    cash=curves['2y']
    records=[]
    for a in events.itertuples():
        d=a.date
        pre=a.pre
        nxt=a.d1_date
        if pd.isna(pre):
            continue
        cut=a.cut_et if pd.notna(a.cut_et) else '13:00'
        cutoff=sum(int(x)*w for x,w in zip(str(cut).split(':'),[60,1]))
        preclock=780 if pre.strftime('%m-%d')=='12-24' and pd.isna(price(s,pre,900)) else 900
        p=price(s,pre,preclock)
        mid=price(s,d,510)
        late=price(s,d,660)
        bid=price(s,d,cutoff)
        close=price(s,d,900)
        after=price(s,nxt,900)
        if pd.isna(after) and nxt.strftime('%m-%d')=='12-31':
            after=price(s,nxt,780)
        one=move(p,close)
        r=dict(date=d,pre=pre,next_date=nxt,cash_d0_bp=a.d0,cash_d1_bp=a.d1,
               cash_d1_dec_bp=a.d0 if nxt.year!=d.year else np.nan,
               cash_d1_jan_bp=a.d1-a.d0 if nxt.year!=d.year else np.nan,
               prior_clock=f'{preclock//60:02d}:00',deadline_et=cut,verified_cut=a.published_time,
               prior_px=p,px0830=mid,px1100=late,bid_px=bid,close_px=close,next_px=after,
               prior_0830=move(p,mid),prior_1100=move(p,late),prior_bid=move(p,bid),prior_close=one,
               m0830_1100=move(mid,late),m1100_bid=move(late,bid),bid_close=move(bid,close),
               m0830_close=move(mid,close),m1100_close=move(late,close),bid_next=move(bid,after),prior_next=move(p,after),
               bid_next_dec=move(bid,close) if nxt.year!=d.year else np.nan,
               bid_next_jan=move(close,after) if nxt.year!=d.year else np.nan,
               prior_next_dec=one if nxt.year!=d.year else np.nan,
               prior_next_jan=move(close,after) if nxt.year!=d.year else np.nan)
        # Independent contract/date mapping. Never presume a zero roll from the M5 label.
        def contract(day):
            series=b.PRICE_CONTRACT.loc[day:day+pd.Timedelta(hours=23)].dropna().unique()
            return int(series[0]) if len(series)==1 else np.nan
        old,cur,new=map(contract,[pre,d,nxt])
        r.update(prev_contract=old,contract=cur,next_contract=new,
                 roll_ticks=0 if old==cur else np.nan,roll_next_ticks=0 if cur==new else np.nan)
        # The Yahoo daily open is a session-open proxy only, never assigned to 18:00.
        py=yd.close.get(pre,np.nan)
        op=yd.open.get(d,np.nan)
        cy=yd.close.get(d,np.nan)
        r.update(settle_proxy=py,first_daily_px=op,last_daily_px=cy,
                 prior_open_proxy=move(py,op),open_close_proxy=move(op,cy),settle_close=move(py,cy))
        # Only exact NY hour stamps qualify. Annual offsets validated outside holiday dates.
        asia=d-pd.Timedelta(hours=2)
        # 11 SGT on Monday = 22 NY Sunday in December.
        r.update(reopen_1800=np.nan,asia_px=np.nan,asia_close=np.nan,asia_bid=np.nan,prior_asia=np.nan,
                 asia_previous_px=np.nan,asia_close_px=np.nan,asia_source='')
        if d.year in offset:
            delta=pd.Timedelta(hours=offset[d.year])
            ah=asia+delta
            ch=d+pd.Timedelta(hours=15)+delta
            ph=pre+pd.Timedelta(minutes=preclock)+delta
            bh=d+pd.Timedelta(minutes=cutoff)+delta
            v=b.PRICE.get(ah,np.nan)
            if pd.notna(v) and b.PRICE_CONTRACT.get(ah)==cur:
                vclose=b.PRICE.get(ch,np.nan)
                vprior=b.PRICE.get(ph,np.nan) if old==cur else np.nan
                r.update(asia_px=v,asia_previous_px=vprior,asia_close_px=vclose,asia_close=move(v,vclose),
                         asia_bid=move(v,b.PRICE.get(bh,np.nan)),prior_asia=move(vprior,v),asia_source='US2 hourly')
        if d>=hr.index.min():
            # Yahoo hourly labels the beginning of an interval.
            v=hr.close.get(asia-pd.Timedelta(hours=1),np.nan)
            vclose=hr.close.get(d+pd.Timedelta(hours=14),np.nan)
            if pd.notna(v):
                r.update(asia_px=v,asia_close_px=vclose,asia_close=move(v,vclose),asia_source='Yahoo hourly')
            r['reopen_1800']=hr.open.get(d-pd.Timedelta(hours=6),np.nan)
        r['asia_close_net']=r['asia_close']-COST_TICKS
        h=f.loc[pre+pd.Timedelta(minutes=preclock+5):d+pd.Timedelta(hours=15)]
        days=cash.loc[:pre].tail(20).index
        denom=adr.reindex(days).mean(skipna=False)
        abs_cash=cash.diff().abs().loc[:pre].tail(20).mean(skipna=False)*100
        r.update(bars=len(h),rth_adr20_ticks=denom,daily_adr20_ticks=daily.reindex(days).mean(skipna=False),
                 cash_avg_abs20_bp=abs_cash,cash_net_bp=a.d0-CASH_COST_BP,
                 min_rth_net_ticks=move(p,max(h.High.max(),p))-COST_TICKS,
                 max_rth_net_ticks=move(p,min(h.Low.min(),p))-COST_TICKS,
                 min_daily_net_ticks=move(py,max(yd.high.get(d,np.nan),py))-COST_TICKS,
                 max_daily_net_ticks=move(py,min(yd.low.get(d,np.nan),py))-COST_TICKS)
        for key in ['min','max']:
            cash_bound=(min if key=='min' else max)(a.d0,0)-CASH_COST_BP
            r[key+'_cash_bound_net_bp']=cash_bound
            r[key+'_cash_over_abs20']=cash_bound/abs_cash
            for label in ['daily','rth']:
                ticks=r[f'{key}_{label}_net_ticks']
                r[f'{key}_{label}_net_price_bp']=ticks*100/TICKS
                r[f'{key}_{label}_net_adr']=ticks/r[label+'_adr20_ticks'] if r[label+'_adr20_ticks']>0 else np.nan
        records.append(r)
    return pd.DataFrame(records)


def latest():
    rows=[]
    for ticker in ('ZT=F','ZTH27.CBT'):
        if not (C/ticker).exists():
            print('Dated quote unavailable. Leaving the original 28 December snapshot in place.')
            return
        m=json.loads((C/ticker).read_text())['chart']['result'][0]['meta']
        seen=pd.Timestamp(m['regularMarketTime'],unit='s',tz='UTC').tz_convert('Asia/Singapore')
        if seen.strftime('%Y-%m-%d')!='2026-12-28' or 'Mar-2027' not in m['shortName']:
            print('Quote belongs to another session or contract. Leaving the dated snapshot in place.')
            return
        rows.append(dict(symbol=ticker,contract=m['shortName'],price=m['regularMarketPrice'],previous_close=m['previousClose'],
                         asof_sgt=pd.to_datetime(m['regularMarketTime'],unit='s',utc=True).tz_convert('Asia/Singapore')))
    pd.DataFrame(rows).to_csv('tables/1_quote.csv',index=False)
