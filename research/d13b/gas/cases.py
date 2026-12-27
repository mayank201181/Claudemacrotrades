"""Price ledgers and paths. A futures roll is a change in delivery, not a return."""
import json
import numpy as np
import pandas as pd
from inputs import CACHE, BASE, common, t04_sources, SYMS, EXTRA

NAN = float('nan')
UNITS = {'TTF':'EUR/MWh','UKG=F':'UKG quote','NBP=F':'NBP quote','NG=F':'USD/MMBtu',
         'CPO=F':'USD/t','NICK.L':'USD/share','HO=F':'USD/gal','BZ=F':'USD/bbl',
         'MTF=F':'USD/t','Brent':'USD/bbl','TTF=F':'EUR/MWh'}


def save(x, name):
    pd.DataFrame(x).to_csv(BASE/(name+'.csv'),index=False,date_format='%Y-%m-%d',float_format='%.9g')


def sources():
    curve = pd.read_csv(common.CACHE/'curve.csv',index_col='trade_date',parse_dates=True)
    curve['WS'] = (curve.WIN1 - curve.SUM1).round(8)
    events = pd.read_csv(CACHE/'events.csv',parse_dates=['effective'])
    scan = pd.read_csv(CACHE/'paths.csv')
    assert len(scan[(scan.group=='advance') & (scan.asset=='M1_pct') & (scan.window=='D1')]) == 13
    frames = {}
    records = []
    for k in SYMS:
        q = common.yahoo(k)
        assert q.loc[q.index.dayofweek>=5].close.isna().all()
        # UKG, NBP, MTF and CPO have explicit empty Sundays. Those are
        # outside the venue's session calendar. Preserve all weekday blanks.
        frames[k] = q[q.index.dayofweek<5].copy()
        receipt = json.loads((common.CACHE/f'y_{k}_1d.json').read_text())
        tag = json.loads((common.CACHE/f'y_{k}_1d.audit').read_text())
        records.append(dict(**receipt, **tag))
    frames['TTF'] = curve[['M1']].rename(columns={'M1':'close'})
    frames['Brent'] = t04_sources.eia('brent').loc['2005-07-01':].to_frame('close')
    for name,k,path in [('Brent','brent',t04_sources.CACHE/'brent.json'),
                        ('TTF','curve',common.CACHE/'curve.csv.json'),
                        ('EU18','storage',common.CACHE/'storage_raw.csv.json')]:
        receipt = json.loads(path.read_text())
        s = (frames[name].close if name!='EU18' else
             pd.read_csv(common.CACHE/'storage_raw.csv',index_col='day',parse_dates=True).full_pct)
        records.append(dict(**receipt,asset=name,first=str(s.first_valid_index())[:10],
                            last=str(s.last_valid_index())[:10],prints=s.count(),null_rows=s.isna().sum()))
    for name in [*EXTRA,'cvu.xlsx']:
        receipt = json.loads((common.CACHE/(name+'.json')).read_text())
        records.append(dict(**receipt,asset=name))
    for file in sorted(t04_sources.CACHE.glob('par-*.json')):
        records.append(dict(**json.loads(file.read_text()),asset=file.stem))
    save(records,'sources')
    return curve,events,frames


def schedule(events):
    """D13 cases have one row per cutoff. Never count the second quote as a second event."""
    for x in events.itertuples():
        if x.group not in ['advance','policy','scheduled','context']:
            continue
        use = x.group!='advance' or not pd.Timestamp('2022-05-12')<=x.effective<=pd.Timestamp('2022-06-30')
        for k in ('TTF','UKG=F','NBP=F','TTF=F'):
            yield dict(effective=x.effective,report=x.report,event=x.name,group=x.group,asset=k,
                       source=x.source,check=x.crosscheck,evidence=x.evidence,
                       counted=bool(use and x.group=='advance' and k=='TTF'),
                       fresh=bool(use and x.group=='advance' and k=='UKG=F'))
    yield from gassco()
    more = pd.read_csv(BASE/'cutoffs.csv',parse_dates=['effective'])
    for x in more.itertuples():
        if x.group=='planned':
            assert pd.Timestamp(x.report)<x.effective
        if x.market=='Brent':
            tickers = ('Brent','BZ=F')
        elif x.group.startswith('outage'):
            tickers = ('NG=F','UKG=F','NBP=F','TTF')
        else:
            tickers = (x.market,)
        for k in tickers:
            yield dict(effective=x.effective,report=x.report,event=x.name,
                       group=x.group,asset=k,source=x.source,counted=False,
                       fresh=bool(k==x.market and x.group=='planned'))


def reference(c):
    # D13 comparison excludes dates with a Dec break strictly inside the
    # interval. A prior close already on Dec-end belongs to the January leg.
    d = c.index
    y = pd.Series(d.year,index=d)
    x = (100*(c.shift(-1)/c.shift()-1)).where(c.rolling(3).count().shift(-1).eq(3))
    return x.where(y.eq(y.shift(-1)))


def years(idx, left, right):
    if idx[left].year==idx[right].year:
        return [(left,right,'same year')]
    split = idx.searchsorted(pd.Timestamp(idx[right].year,1,1))-1
    return [(left,split,'to Dec close'),(split,right,'from Dec close')]


def move(s, i, j):
    if s.iloc[i:j+1].isna().any():
        return NAN,NAN
    x,y = s.iloc[i],s.iloc[j]
    return y-x, (y/x-1)*100 if x!=0 else NAN


def delivery(curve, i, j):
    """Hold D+end's contract from D+start. Same-endpoint decomposition."""
    idx = curve.index
    delta = (idx[j].year-idx[i].year)*12+idx[j].month-idx[i].month
    new_start = curve[f'M{delta+1}'].iat[i]
    old_start = curve.M1.iat[i]
    end = curve.M1.iat[j]
    return dict(fixed_start=new_start,roll=new_start-old_start,
                fixed_change=end-new_start,fixed_pct=100*(end/new_start-1),
                roll_pp=100*(end/old_start-end/new_start),
                delivery=str(idx[j].to_period('M')+1))


def roll_info(k, curve, frame, i, j):
    if k=='TTF':
        return dict(roll_basis='endpoint month less initial front at start', **delivery(curve,i,j))
    idx = frame.index
    if k=='Brent':
        return dict(roll=0,roll_pp=0,roll_basis='spot')
    if k=='NICK.L':
        return dict(roll_basis='ETC embeds index roll')
    if k=='NG=F':
        # Gas ceases three business days before delivery. The dated
        # Freeport windows are away from that expiry.
        safe = all(x.day<=20 for x in idx[i:j+1]) and idx[i].month==idx[j].month
    else:
        safe = idx[i].to_period('M')==idx[j].to_period('M')
    return dict(roll=0,roll_pp=0,roll_basis='same month assumed') if safe else dict(
        roll_basis='possible roll, no verified pair')


def excursions(frame, i, j):
    """Both close-only bounds and genuine H/L where every bar has a range."""
    c = frame.close
    x = c.iloc[i:j+1]
    base = x.iat[0]
    if x.isna().any() or i<20:
        return {}
    before = c.iloc[i-20:i+1].diff().iloc[1:]
    close_scale = before.abs().mean() if before.notna().all() else NAN
    f = base-x.min()
    a = x.max()-base
    out = dict(close_MAE=a,close_MFE=f,mean_abs20=close_scale,
               close_MAE_abs20=a/close_scale if close_scale>0 else NAN,
               close_MFE_abs20=f/close_scale if close_scale>0 else NAN)
    if 'high' not in frame or j==i:
        return out
    bars = frame.iloc[i-19:j+1]
    ranges = bars.high-bars.low
    ok = (ranges>0)&bars.high.ge(bars.close)&bars.low.le(bars.close)
    usable = int(ok.iloc[:20].sum())
    out['range_days']=usable
    bounded = ranges.ge(0) & bars.high.ge(bars.close) & bars.low.le(bars.close)
    if bounded.all() and ranges.iloc[:20].mean()>0:
        scale = ranges.iloc[:20].mean()
        a = max(0.,bars.high.iloc[20:].max()-base)
        f = max(0.,base-bars.low.iloc[20:].min())
        out.update(recorded_MAE=a,recorded_MFE=f,recorded_range20=scale,
                   recorded_MAE_range20=a/scale,recorded_MFE_range20=f/scale)
    if ok.iloc[20:].all():
        a = max(0., bars.high.iloc[20:].max()-base)
        f = max(0., base-bars.low.iloc[20:].min())
        out.update(MAE=a, MFE=f)
        if usable==20:
            scale = ranges.iloc[:20].mean()
            out.update(range20=scale,MAE_range20=a/scale,MFE_range20=f/scale)
    return out


def ledgers(curve, events, frames):
    rows, windows, paths = [], [], []
    bases = {k:reference(frame.close).dropna() for k,frame in frames.items()}
    for ev in schedule(events):
        k = ev['asset']
        q = frames[k]
        d, c = q.index,q.close
        t = d.searchsorted(ev['effective'])
        base = bases[k]
        row = dict(**ev,unit=UNITS[k],base_n=len(base),base_hits=int((base<0).sum()),
                   base_rate=(base<0).mean())
        if t<21 or t+10>=len(q):
            rows.append(dict(**row,status='outside history'))
            continue
        row.update(d0=d[t],pre=d[t-1],end=d[t+1])
        for h in range(3):
            start,end=t-1,t+h
            gross,pct = move(c,start,end)
            suffix = str(h)
            parts = years(d,start,end)
            # Do not publish a compounded return across two distinct years.
            crossing = len(parts)>1 and parts[0][0]!=parts[0][1]
            row['D'+suffix+'_pct']=pct if not crossing else NAN
            row['D'+suffix+'_units']=gross if not crossing else NAN
            if h==1:
                row.update(hit=float(gross<0) if pd.notna(gross) else NAN,
                           status='two legs' if crossing else 'ok' if pd.notna(gross) else 'missing price',
                           **excursions(q,start,end), **roll_info(k,curve,q,start,end))
            if crossing and h==1:
                for name in ('MAE','MFE','MAE_range20','MFE_range20','roll','roll_pp',
                        'fixed_change','fixed_pct','close_MAE','close_MFE','close_MAE_abs20',
                        'close_MFE_abs20','recorded_MAE','recorded_MFE','recorded_MAE_range20',
                        'recorded_MFE_range20'):
                    row.pop(name,None)
                row['roll_basis']='see two legs in windows.csv'
            for i,j,leg in parts:
                delta,r = move(c,i,j)
                windows.append(dict(asset=k,effective=ev['effective'],event=ev['event'],
                    endpoint=h,leg=leg,start=d[i],end=d[j],unit=UNITS[k],change=delta,pct=r,
                    **excursions(q,i,j), **roll_info(k,curve,q,i,j)))
        rows.append(row)
        # Print 21 marks, rolling and fixed endpoint changes, and separate
        # December and January legs. Missing sessions remain visibly missing.
        for off in range(-10,11):
            j = t+off
            start = t-10
            if d[j].year != d[start].year:
                start = d.searchsorted(pd.Timestamp(d[j].year,1,1))-1
            delta,r = move(c,start,j)
            one,p = move(c,j-1,j)
            path = dict(asset=k,effective=ev['effective'],event=ev['event'],group=ev['group'],
                        offset=off,day=d[j],unit=UNITS[k],leg_start=d[start],close=c.iat[j],
                        change=delta,pct=r,day_change=one,day_pct=p,
                        scope='reaction' if 0<=off<=2 else 'background',
                        **roll_info(k,curve,q,start,j))
            if k=='TTF':
                path['daily_roll']=delivery(curve,j-1,j)['roll']
            if off==-10:
                path['day_change']=path['day_pct']=NAN
                if k=='TTF':
                    path['daily_roll']=NAN
            paths.append(path)
    cases = pd.DataFrame(rows)
    assert not cases.duplicated(['asset','effective','event']).any()
    unique = cases.pivot(index=['effective','event','group','report','source'],columns='asset',values='D1_pct')
    save(unique.reset_index(),'by_cutoff')
    save(cases,'ledger')
    save(windows,'windows')
    save(paths,'paths')
    return cases,pd.DataFrame(paths)


def gassco():
    """European delivery disruptions. First ACER notice only, no ex-post sizing.
    Scheduled notices must still be active on the same date and at threshold
    using only messages published by the originally scheduled start.
    """
    raw = pd.read_csv(common.CACHE/'gassco.csv')
    for a,b in [('published','published_at_utc'),('start','event_start_utc'),('end','event_stop_utc')]:
        raw[a] = pd.to_datetime(raw[b],utc=True,format='ISO8601').dt.tz_convert('Europe/Amsterdam')
    df = raw[raw.interval_index.eq(0)].sort_values(['published','version'])
    initial = df.drop_duplicates('thread_id',keep='first')
    initial = initial[(initial.version==1)&(initial.event_status=='Active')&
        (initial.unit=='mcm/d')&(initial.unavailable_capacity>=30)&
        (initial.start>='2022-01-01')&(initial.start<'2026-10-24')]
    log = []
    for row in initial.itertuples():
        day = row.start.date()
        if row.unavailability_type=='Planned':
            if row.published.date()>=day:
                continue
            last = df[(df.thread_id==row.thread_id)&(df.published<=row.start)].iloc[-1]
            if last.event_status!='Active' or last.start.date()!=day or not last.unavailable_capacity>=30:
                continue
            group = 'NO planned'
        else:
            if row.published.date()!=day:
                continue
            group = 'NO unplanned'
        log.append(dict(group=group,effective=pd.Timestamp(day),event='NO '+row.asset_name,
                        published=row.published.isoformat(),start=row.start.isoformat(),
                        first_mcmd=row.unavailable_capacity,message_id=row.message_id))
    rows = pd.DataFrame(log).sort_values(['effective','published','message_id']).reset_index(drop=True)
    # Keep the first notice on a date and the first date of a run whose
    # successive gaps are <=4 calendar days. Do not stratify by outcome.
    rows['keep'] = rows.effective.diff().dt.days.fillna(100)>4
    save(rows,'norway_notices')
    for x in rows[rows.keep].itertuples():
        for k in ['TTF','UKG=F']:
            yield dict(effective=x.effective,report=x.published[:10],event=x.event,
                       group=x.group,asset=k,source=EXTRA['gassco.csv'][0],
                       evidence=x.message_id,counted=False,fresh=False)
