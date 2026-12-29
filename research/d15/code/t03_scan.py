"""Descriptive volatility episodes, 1990 to 28 Dec 2026. See t03.md for conventions."""
from __future__ import annotations

from hashlib import sha256
from io import BytesIO
import json

import numpy as np
import pandas as pd
from scipy.stats import binom
from pandas.tseries.holiday import USFederalHolidayCalendar

from common import AUDIT, blob, nearest, state, tff, long_usdjpy, y2, y10
from t03_sources import BASE, CUT, URL, WORK, credit, grid, inventory, regional

C32 = "65ad3d107d51e7077e38ecf4d6c87c9c2107ebb2"
FROZEN = 'd91de2ea718c175665ce9a82e4d74e53436dcf1ddd4909df3f89465319e35f0e'
TFF = {'VIX':'1170E1','SPX':'13874+','JPYRV':'097741','NKY':'240743'}
JOINT = ('Both1','Both5','Prior1')
UNITS = {'VIX':'pt','MOVE':'pt','SPX':'%','JPYRV':'vol pt','HY':'bp','NKY':'%','KOSPI':'%',
         'Size':'%/day','Delayed':'%/day'}
THRESHOLDS = {'w5':0,'w21':0,'ma50':0,'ma200':0,'rv':1,'y5':0,'y21':0,'pos':0,'pctile':50}
H = (0,1,2,5,10)
ALL = '1990-2026'
LATE = '2016-2026'


def write(frame, label):
    frame.to_csv(BASE / f't03_{label}.csv', float_format='%.6g', date_format='%Y-%m-%d', index=False)


def c32_check():
    key='credit.MOVE-VIX.high_low.stock_risk.5'
    tests=pd.read_csv(BytesIO(blob(C32,'research/c32/tests.csv'))).set_index('test')
    ledger=pd.read_csv(BytesIO(blob(C32,'research/c32/thin.csv')))
    y=ledger.loc[ledger.test.eq(key),'y']
    c=tests.loc[key]
    assert len(y)==c.n==15 and (y<c.normal).sum()==13
    assert np.isclose(y.median(),c['median'])
    return c


def prices(p):
    series={k:p[k] for k in ['VIX','MOVE','SPX']}
    fx=long_usdjpy()
    days=pd.bdate_range(fx.index.min(),CUT)
    days=days[~days.strftime('%m-%d').isin(['01-01','12-25'])]
    fx=fx.reindex(days)
    jpyrv=np.log(fx).diff().rolling(20).std()*100*np.sqrt(252)
    series.update(JPYRV=jpyrv,HY=credit(),**regional())
    return series,fx


def regimes(p):
    d=p.index
    y=y10()
    s=pd.DataFrame(index=d)
    for k,x in [('SPX50',p.SPX),('DXY50',p.DXY),('UST10_50',y)]:
        s[k]=x-x.rolling(50).mean()
    s['10y_minus_2y']=y-y2()
    s['10y_minus_5pct']=y-5.
    # A week is short if a US Monday through Friday has no NYSE session.
    # Query the rest of December to avoid calling the last partial data week a holiday.
    import exchange_calendars as xc
    calendar=xc.get_calendar('XNYS',start='1990-01-01',end='2027-01-31')
    full=calendar.sessions
    counts=full.to_series().groupby(full.to_period('W-FRI')).size()
    s['short_week']=np.where(counts.reindex(d.to_period('W-FRI')).values<5,1.,-1.)
    return s


def states(series,fx,d):
    # Previous NYSE close, last scheduled local mark as of that date, at most four days old.
    out={}
    for k,x in series.items():
        src=fx if k=='JPYRV' else x
        if k=='MOVE':
            # Native pre-state only. A Treasury holiday with no Treasury session is not
            # an expected bond observation. Preserve all holes on the fixed NYSE event grid.
            holidays=USFederalHolidayCalendar().holidays(start='1990-01-01',end=CUT)
            closed=src.index.isin(holidays) & ~src.index.isin(y2().index) & ~src.index.isin(y10().index)
            assert (src.isna() & ~closed).sum()==0
            src=src.loc[~closed]
        z=state(src,TFF.get(k),early=k in ('NKY','KOSPI'))
        z['pre_mark']=z.index
        z=z.reindex(d,method='ffill',tolerance=pd.Timedelta(days=4)).shift(1)
        z['date']=d
        out[k]=z
    return out


def audit(p,series,fx):
    rows=[]
    for k,x in {**series,'USDJPY':fx,'DXY':p.DXY,'US2':y2(),'US10':y10()}.items():
        row={'series':k,'first':x.first_valid_index(),'last':x.last_valid_index(),
             'holes_between':x.loc[x.first_valid_index():x.last_valid_index()].isna().sum()}
        for dt in AUDIT:
            row[str(dt.date())]=('closed' if dt not in x.index else
                                 'unknown' if pd.isna(x.loc[dt]) else 'present')
        rows.append(row)
    for k,code in TFF.items():
        x=tff(code)
        row={'series':k+' TFF '+code,'first':x.index.min(),'last':x.index.max(),'holes_between':'weekly'}
        for dt in AUDIT:
            row[str(dt.date())]='released' if dt in x.index else 'no release'
        rows.append(row)
    write(pd.DataFrame(rows),'availability')
    rows=[{'id':k,**json.loads((WORK/(k+'.receipt')).read_text())} for k in URL]
    write(pd.DataFrame(rows),'sources')


def change(k,a,b):
    if k in ('SPX','NKY','KOSPI'):
        return 100*(b/a-1)
    return b-a


def movement(x,start,end):
    """C32 equity size, as a daily percentage. Require every daily increment."""
    a=x.iloc[start:end+1]
    if end<=start or a.isna().any():
        return np.nan
    return 1.2533*100*np.abs(np.diff(np.log(a.to_numpy()))).mean()


def outcomes(series,d):
    frames={}
    turns=[]
    dates={}
    for h in H:
        f=pd.DataFrame(index=d)
        for k in UNITS:
            size=k in ('Size','Delayed')
            if k=='Delayed' and h not in (5,10):
                continue
            x=series['SPX' if size else k]
            lead=2 if k=='Delayed' else (-1 if h==0 else 0)
            span=h or 1
            start=x.shift(-lead)
            end=x.shift(-lead-span)
            valid=x.rolling(span+1).count().shift(-lead-span).eq(span+1)
            sd=x.index.to_series().shift(-lead)
            ed=x.index.to_series().shift(-lead-span)
            if size:
                value=1.2533*100*np.log(x).diff().abs().rolling(span).mean().shift(-lead-span)
            else:
                value=change(k,start,end)
            cross=sd.dt.year.ne(ed.dt.year) & valid
            f[k]=value.where(valid & ~cross)
            dates[h,k]=ed.reindex(d)
            for t in x.index[cross & x.index.isin(d)]:
                i=x.index.get_loc(t)+lead
                j=i+span
                y=x.index[i].year
                cut=x.index.searchsorted(pd.Timestamp(y,12,31),side='right')-1
                a=movement(x,i,cut) if size else change(k,x.iloc[i],x.iloc[cut])
                b=movement(x,cut,j) if size else change(k,x.iloc[cut],x.iloc[j])
                if not size:
                    merged=(100*((1+a/100)*(1+b/100)-1) if k in ('SPX','NKY','KOSPI') else a+b)
                    assert np.isclose(merged,value.loc[t])
                turns.append((t,h,k,x.index[i],x.index[cut],x.index[j],cut-i,j-cut,a,b))
        frames[h]=f
    turn=pd.DataFrame(turns,columns=['anchor','h','asset','start','year_end','finish','h1','h2','leg1','leg2'])
    return frames,turn,dates


def direction(asset,x,c):
    if asset in ('Size','Delayed'):
        return x<c
    if asset=='MOVE':
        return x<0
    return x>0


def metric(asset,x,base):
    a=x.dropna()
    b=base.dropna()
    med=b.median() if len(b) else np.nan
    n=len(a)
    hits=int(direction(asset,a,med).sum())
    norm=int(direction(asset,b,med).sum())
    thin=0<n<10
    if thin:
        pr=norm/len(b)
        tail=binom.sf(hits-1,n,pr) if hits>=n*pr else binom.cdf(hits,n,pr)
    return dict(n=n,hits=hits,rate_pct=(100*hits/n if n else np.nan),
                median=(a.median() if n else np.nan),all_n=len(b),all_hits=norm,
                all_rate_pct=(100*norm/len(b) if len(b) else np.nan),all_median=med,
                flag='THIN' if thin else '',chance_pct=100*tail if thin else np.nan,
                dates=' '.join(a.index.strftime('%Y-%m-%d')) if thin else '')


def summarize(eligible,starts,frames,reg,states_):
    rows=[]
    groups=[]
    pre=[]
    pair=[]
    d=eligible.index
    for era,limit in [(ALL,1990),('1990-2015',1990),(LATE,2016)]:
        use=eligible & (d.year>=limit) & (d.year<=(2015 if era=='1990-2015' else 2026))
        for h,f in frames.items():
            plain=f.loc[use]
            for tag in starts:
                case=use & starts[tag]
                events=f.loc[case]
                for k in f:
                    rows.append(dict(era=era,screen=tag,h=h,asset=k,unit=UNITS[k],
                                     **metric(k,events[k],plain[k])))
                if tag not in JOINT:
                    continue
                for name,pool in [('episode',events),('all',plain)]:
                    matched=pool[['VIX','MOVE']].dropna()
                    a=matched.VIX.gt(0)
                    b=matched.MOVE.lt(0)
                    both=int((a&b).sum())
                    one=int((a&~b).sum())
                    two=int((~a&b).sum())
                    other=int((~a&~b).sum())
                    assert both+one+two+other==len(matched)
                    if name=='episode':
                        val=[len(matched),both,one,two,other]
                    else:
                        pair.append([era,tag,h,*val,len(matched),both,one,two,other])
                if h not in (5,10):
                    continue
                for col,level in reg.items():
                    for side,mask in [('positive',level.gt(0)),('nonpositive',level.le(0))]:
                        sets=f.loc[case & mask]
                        controls=f.loc[use & mask]
                        for k in f:
                            if k=='Delayed':
                                continue
                            res=metric(k,sets[k],controls[k])
                            # Also hold the unconditional era size threshold fixed for a nested comparison.
                            fixed=plain[k].median()
                            res['fixed_hits']=int(direction(k,sets[k].dropna(),fixed).sum())
                            res['fixed_base_hits']=int(direction(k,controls[k].dropna(),fixed).sum())
                            if 0<res['n']<10:
                                n=res['n']
                                fh=res['fixed_hits']
                                bp=res['fixed_base_hits']/res['all_n']
                                tail=binom.sf(fh-1,n,bp) if fh>=n*bp else binom.cdf(fh,n,bp)
                                res['fixed_chance_pct']=100*tail
                            groups.append(dict(era=era,screen=tag,h=h,regime=col,side=side,asset=k,
                                               unit=UNITS[k],**res))
                if era!=ALL:
                    continue
                for k,s in states_.items():
                    for field,threshold in THRESHOLDS.items():
                        if field in ('pos','pctile') and k not in TFF:
                            continue
                        for side,mask in [('above',s[field]>threshold),('at_or_below',s[field]<=threshold)]:
                            pre.append(dict(screen=tag,h=h,asset=k,unit=UNITS[k],field=field,side=side,
                                            threshold=threshold,**metric(k,f.loc[case&mask,k],f.loc[use&mask,k])))
    pair=pd.DataFrame(pair,columns=['era','screen','h','n','both','VIX_up_only','MOVE_down_only','neither',
                                    'all_n','all_both','all_VIX_up_only','all_MOVE_down_only','all_neither'])
    return pd.DataFrame(rows), pd.DataFrame(groups), pd.DataFrame(pre), pair


def split_turns(turn,starts,eligible,series):
    # Keep the two year-turn legs separate. Matched ordinary dates have the exact same leg lengths.
    a=turn[turn.anchor.isin(eligible.index[eligible])].copy()
    legs=[]
    for k,g in a.groupby(['asset','h','h1','h2'],sort=False):
        stats={}
        for col in ('leg1','leg2'):
            z=g[col].dropna()
            stats[col+'_all_n']=len(z)
            stats[col+'_all_median']=z.median() if len(z) else np.nan
        for t in g.itertuples():
            tags=starts.loc[t.anchor]
            if not tags.any():
                continue
            legs.append(dict(screens='+'.join(tags[tags].index),
                             **{k:v for k,v in t._asdict().items() if k!='Index'},**stats))
    result=pd.DataFrame(legs).sort_values(['anchor','asset','h'])
    write(result,'turns')
    # Upcoming New Year shape, three US closes to Dec 31 then two / seven to the target.
    # These are controls within the already frozen eligible grid, never extra event dates.
    matched=[]
    for h in [5,10]:
        for k in ('VIX','MOVE','SPX','Size'):
            window=a[(a.h==h)&(a.h1==3)&(a.asset==k)]
            for tag in JOINT:
                cases=window[window.anchor.isin(starts.index[starts[tag]])]
                for leg in ('leg1','leg2'):
                    v=cases.set_index('anchor')[leg]
                    w=window.set_index('anchor')[leg]
                    matched.append(dict(screen=tag,asset=k,h=h,leg=leg,
                                        length=3 if leg=='leg1' else h-3,**metric(k,v,w)))
    write(pd.DataFrame(matched),'upcoming')
    controls=[]
    annual=[]
    for k in ('VIX','MOVE','SPX'):
        x=series[k]
        for h,leg in [(5,'leg1'),(5,'leg2'),(10,'leg2')]:
            length=3 if leg=='leg1' else h-3
            window=a[(a.h==h)&(a.h1==3)&(a.asset==k)].set_index('anchor')[leg]
            valid=eligible & x.rolling(length+1).count().shift(-length).eq(length+1)
            if leg=='leg1':
                # Compare December legs with other same-year, same-length intervals.
                valid &= x.index.to_series().shift(-length).dt.year.eq(x.index.year)
            else:
                # January legs start at the previous year's final close, no pre-turn span.
                valid &= x.index.to_series().shift(-length).dt.year.eq(x.index.to_series().shift(-1).dt.year)
            other=change(k,x,x.shift(-length))[valid]
            for era,year in [(ALL,1990),(LATE,2016)]:
                controls.append(dict(era=era,asset=k,leg=leg,length=length,
                                     **metric(k,window[window.index.year>=year],
                                              other[other.index.year>=year])))
            if leg=='leg2':
                annual.append(a[(a.h==h)&(a.h1==3)&(a.asset==k)])
    write(pd.concat(annual).sort_values(['anchor','h','asset']),'annual_legs')
    write(pd.DataFrame(controls),'season')
    return result


def neighbours(frames,starts,states_,dates):
    all_rows=[]
    for tag in JOINT:
        for k,s in states_.items():
            valid=starts[tag] & frames[5][k].notna() & frames[10][k].notna()
            item=nearest(s[valid],s.loc[CUT])
            for rank,(dt,z) in enumerate(item.iterrows(),1):
                r=dict(screen=tag,asset=k,rank=rank,**z.to_dict())
                for h in (5,10):
                    r[f'to_{h}']=dates[h,k].loc[dt]
                    r[f'change_{h}']=frames[h].at[dt,k]
                    for other in ['VIX','MOVE','SPX']:
                        r[f'{other}_{h}']=frames[h].at[dt,other]
                all_rows.append(r)
    n=pd.DataFrame(all_rows)
    assert not n.duplicated(['screen','asset','date']).any()
    assert len(n)==len(JOINT)*len(states_)*5
    write(n,'nearest')
    write(pd.DataFrame([{'asset':k,**s.loc[CUT].to_dict()} for k,s in states_.items()]),'target')
    return n


def paths(frames,starts,dates):
    """Episode dates, endpoints and outcomes. Whole year-crossing intervals live only in turns."""
    rows=[]
    for tag in JOINT:
        for dt in starts.index[starts[tag]]:
            for h,f in frames.items():
                row={'screen':tag,'anchor':dt,'h':h}
                for k in f:
                    row[k]=f.at[dt,k]
                    row[k+'_end']=dates[h,k].loc[dt]
                rows.append(row)
    write(pd.DataFrame(rows),'paths')


def first_response(p,starts,eligible):
    """Which index reverses first? First close back through t, capped at h, allow ties."""
    rows=[]
    for h in [5,10]:
        ok=(p.MOVE.rolling(h+1).count().shift(-h).eq(h+1) &
            (p.index.year==p.index.to_series().shift(-h).dt.year) & eligible)
        v=np.stack([(p.VIX.shift(-i)>p.VIX).to_numpy() for i in range(1,h+1)],axis=1)
        m=np.stack([(p.MOVE.shift(-i)<p.MOVE).to_numpy() for i in range(1,h+1)],axis=1)
        a=np.where(v.any(axis=1),v.argmax(axis=1)+1,h+1)
        b=np.where(m.any(axis=1),m.argmax(axis=1)+1,h+1)
        def counts(flag):
            mask=ok.to_numpy() & flag
            return [mask.sum(),(mask&(a<b)).sum(),(mask&(b<a)).sum(),(mask&(a==b)&(a<=h)).sum(),
                    (mask&(a==b)&(a>h)).sum()]
        for era,period in [(ALL,p.index.year>=1990),(LATE,p.index.year>=2016)]:
            for tag in JOINT:
                rows.append([era,tag,h,*counts(period & starts[tag].to_numpy()),*counts(period)])
    y=pd.DataFrame(rows,columns=['era','screen','h','n','VIX_first','MOVE_first','tie','neither',
                                 'all_n','all_VIX_first','all_MOVE_first','all_tie','all_neither'])
    write(y,'first')
    return y


def run():
    p,eligible,starts,checks=inventory()
    if sha256((BASE/'t03_dates.csv').read_bytes()).hexdigest()!=FROZEN:
        raise ValueError('Date inventory changed. Resolve source revisions before interpreting the scan.')
    c=c32_check()
    series,fx=prices(p)
    s=states(series,fx,p.index)
    reg=regimes(p)
    audit(p,series,fx)
    frames,turn,dates=outcomes(series,p.index)
    legs=split_turns(turn,starts,eligible,series)
    n=neighbours(frames,starts,s,dates)
    paths(frames,starts,dates)
    first=first_response(p,starts,eligible)
    summaries,groups,pre,pairs=summarize(eligible,starts,frames,reg,s)
    for k,t in [('summary',summaries),('regimes',groups),('pre',pre),('joint',pairs)]:
        write(t,k)
    return p,eligible,starts,checks,c,series,s,reg,frames,legs,n,first,summaries,groups,pre,pairs


if __name__=='__main__':
    run()
