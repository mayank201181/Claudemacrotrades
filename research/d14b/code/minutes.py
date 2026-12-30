"""D14b item 3. Run from research/d14b with OPENBLAS_NUM_THREADS=1.
Use --fetch for public inputs only. No performance filter picks release dates.
"""
from pathlib import Path
import hashlib
import json
import sys
import urllib.request

import numpy as np
import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar

D = Path('.cache/d14/tables')
C = Path('.cache/min')
C.mkdir(exist_ok=True, parents=True)
OUT = Path('tables')
NY = 'America/New_York'
CUT = pd.Timestamp('2026-12-25')
SYMBOL = {'TU':'ZT=F', 'TY':'ZN=F'}
COST = {'TU':1/128, 'TY':1/64, 'DE':.02, 'UK':.02}  # round trip, futures price points
HISTORY = ('https://raw.githubusercontent.com/robcarver17/pysystemtrade/'
           'bbf5cf823e16be1cca27493a94099eb8cf33f6e7/data/futures/multiple_prices_csv/')
EURO = {'ECB':'ECB Monetary Policy Meeting Accounts', 'BoE':'MPC Official Bank Rate Votes'}
NAN = np.nan


def save(x, name):
    x.to_csv(OUT / f'3_{name}.csv', index=False, float_format='%.10g',
             date_format='%Y-%m-%d', lineterminator='\n')


def fetch():
    from minbrokers import URLS
    receipts = pd.read_csv(D / 'source_receipts.csv').set_index('key')
    extra={**URLS,'refunding.csv':'https://raw.githubusercontent.com/ReinCheng/ust-alpha/'
                     'cf22e493ded51c9f315c4082270bfbe776bbbcfb/configs/calendars/treasury_refunding.csv'}
    rows = []
    for n in ['TU-5minHLV.csv','TY-5minHLV.csv','08_ff.csv','y_ZT=F_5m','y_ZN=F_5m',
              'y_ZT=F_1d','y_ZN=F_1d','US2.csv','US10.csv',*extra]:
        p = C / n
        url = extra[n] if n in extra else HISTORY + n if n.startswith('US') else receipts.loc[n,'url']
        if not p.exists():
            req = urllib.request.Request(url, headers={'User-Agent':'Mozilla/5.0 MacroScan/1.0'})
            p.write_bytes(urllib.request.urlopen(req, timeout=140).read())
        h = hashlib.sha256(p.read_bytes()).hexdigest()
        if n.startswith(('TU-', 'TY-', '08_')):
            assert h == receipts.loc[n,'sha256'], n
        rows.append(dict(file=n, url=url, sha256=h, bytes=p.stat().st_size))
    return pd.DataFrame(rows)


def tape(asset):
    # As in D14 intraday.five, with high and low retained. M5 stamps are interval ends.
    q = pd.read_csv(C / f'{asset}-5minHLV.csv')
    ix = pd.DatetimeIndex(pd.to_datetime(q.Date+' '+q.Time, format='%m/%d/%Y %H:%M'))
    ix = ix.tz_localize('America/Chicago',ambiguous='NaT',nonexistent='NaT')
    ok = (q.Volume.gt(0) | q.High.gt(q.Low)) & q.Close.between(q.Low,q.High)
    x = q[['Close','High','Low']].where(ok, axis=0)
    x.columns = ['close','high','low']
    x.index = ix.tz_convert(NY).tz_localize(None)
    x = x.loc[x.index.notna() & (x.index.minute%5 == 0)].sort_index().loc['2003':]
    dupe = x.loc[x.index.duplicated(keep=False)].groupby(level=0).nunique(dropna=False)
    x = x.loc[~x.index.duplicated()].copy()
    x.loc[x.index.isin(dupe[dupe.max(axis=1)>1].index)] = NAN
    tail = json.loads((C / f'y_{SYMBOL[asset]}_5m').read_text())['chart']['result'][0]
    t = pd.to_datetime(tail['timestamp'],unit='s',utc=True).tz_convert(NY).tz_localize(None)
    y = pd.DataFrame(tail['indicators']['quote'][0],index=t+pd.Timedelta(minutes=5))
    y = y.loc[~y.index.duplicated(), ['close','high','low']]
    y = y.loc[(y.index > x.index.max()) & (y.index.normalize() <= CUT)]
    y = y.where(y.close.between(y.low, y.high), axis=0)
    both = pd.concat([x,y]).sort_index()
    # Use complete daily high-low ranges for the prior 20 sessions. RTH-only
    # intraday bars otherwise bias average ranges down. Keep unexplained nulls.
    day = json.loads((C / f'y_{SYMBOL[asset]}_1d').read_text())['chart']['result'][0]
    idx = pd.to_datetime(day['timestamp'],unit='s',utc=True)
    ix = idx.tz_convert(day['meta']['exchangeTimezoneName']).tz_localize(None).normalize()
    daily = pd.DataFrame(day['indicators']['quote'][0],index=ix).loc[:CUT]
    closed = pd.read_csv(D/'12_closures.csv',parse_dates=['date'])
    skip = closed.loc[closed.ticker.eq(SYMBOL[asset]),'date']
    # Equity-proxy closures omit past bond-market days off. A federal
    # holiday is excluded only when both futures feeds have no print.
    no_trade = USFederalHolidayCalendar().holidays(daily.index.min(),CUT)
    m5dates = both.dropna(subset=['close']).index.normalize().unique()
    holidays = no_trade.difference(m5dates)
    is_closed = daily.index.isin(skip)|daily.index.isin(holidays)
    daily = daily.loc[~(is_closed&daily.close.isna())]
    assert daily.index.is_unique
    ranges = (daily.high-daily.low).where((daily.low>0)&(daily.high>=daily.low))
    adr = ranges.shift().rolling(20).mean()
    # The daily denominator stays missing when the tape proves the market
    # traded. Provide a separate, flagged regular-hours proxy for those dates.
    daytime = both.between_time('08:35','15:00')
    byday = daytime.groupby(daytime.index.normalize())
    observed = (byday.high.max()-byday.low.min()).where(byday.close.count()>=30)
    supplemental = ranges.fillna(observed).shift().rolling(20).mean()
    adr.attrs['proxy'] = supplemental.loc[adr.isna()&supplemental.notna()].to_dict()
    return both, adr, x.index.max().normalize()


def events():
    cal = pd.read_csv(D/'08_calendar.csv',parse_dates=['date','meeting']).set_index('date')
    cal = cal.loc[~cal.scheduled_only]
    tone = pd.read_csv(D/'08_tone.csv',parse_dates=['date']).set_index('date')
    cal = cal.join(tone[['chair_comparison']])
    marks = pd.read_csv(D/'08_marks.csv',parse_dates=['date','next_date']).set_index('date')
    ff = pd.read_csv(C/'08_ff.csv',names=['utc','ccy','impact','event','actual','cons','prior'],
                     low_memory=False)
    ff['stamp'] = pd.to_datetime(ff.utc,utc=True).dt.tz_convert(NY).dt.tz_localize(None)
    ff['date'] = ff.stamp.dt.normalize()
    return cal, marks, ff[ff.date<=CUT]


def move(a,b):
    return round(b-a,7) if pd.notna(a) and pd.notna(b) else NAN


def hit(first,second):
    if not np.isfinite(first) or first == 0 or not np.isfinite(second):
        return NAN
    return int(first*second>0)


def excursion(block, entry, first, adr, fee, prefix):
    out = {}
    if entry>0 and np.isfinite(first) and first!=0 and len(block) and block.close.notna().any():
        lo = min(entry,block.low.min())
        hi = max(entry,block.high.max())
        for tag, px in [('worst',lo if first>0 else hi),('best',hi if first>0 else lo),
                        ('end',block.close.iloc[-1])]:
            net = (px-entry)*np.sign(first)-fee
            if abs(net)<1e-6:  # source precision is below a millionth of a point
                net = 0.
            out[prefix+tag+'_price_bp'] = net*1e4/entry
            out[prefix+tag+'_adr'] = net/adr if adr>0 else NAN
    return out


def measure(asset, bars, stamp, adr, archive_end, ndate=pd.NaT, enabled=True):
    d = stamp.normalize()
    output = {'asset':asset,'date':d,'clock_et':stamp.strftime('%H:%M'),
              'adr20_points':adr.get(d,NAN),'cost_points':COST[asset],
              'source':'archive' if d<=archive_end else 'Yahoo' if d>=pd.Timestamp('2026-11-01') else 'gap'}
    if pd.isna(output['adr20_points']) and d in adr.attrs.get('proxy',{}):
        output.update(adr20_points=adr.attrs['proxy'][d],adr20_proxy=True)
    else:
        output['adr20_proxy']=False
    first_hour = bars.reindex(pd.date_range(stamp, periods=13, freq='5min'))
    if not enabled:
        first_hour.loc[:,:] = NAN
    # Endpoint tests need the three exact stamps. The complete-grid check
    # separately replicates D14's wider exclusion for missing interior bars.
    px = first_hour.close.to_numpy()
    p0, p30, p60 = px[0],px[6],px[-1]
    first,second = move(p0,p30),move(p30,p60)
    output.update(p0=p0,p30=p30,p60=p60,first_points=first,second_points=second,
                  hit=hit(first,second),overlap_hit=hit(first,move(p0,p60)),
                  missing_bars=int(first_hour.close.isna().sum()),intraday_roll_points=0)
    for w in (15,30,45):
        a=move(p0,px[w//5])
        output[f'first{w}']=a
        output[f'hit{w}']=hit(a,move(px[w//5],p60))
    output['second_bars']=first_hour.close.iloc[7:].count()
    if pd.notna(ndate):
        output.update(next_dec_points=NAN,next_jan_points=NAN)
    if np.isfinite(p60):
        output.update(excursion(first_hour.iloc[7:],p30,first,output['adr20_points'],COST[asset],''))
    if pd.notna(ndate):
        output['next_date']=ndate
    if pd.notna(ndate) and np.isfinite(p60):
        # The primary line is never re-selected for availability of this second outcome.
        end = ndate + pd.Timedelta(hours=15)
        close = bars.close.get(end,NAN)
        next_points = move(p60,close)
        output.update(next_date=ndate,next_price=close,next_points=next_points,
                      next_hit=hit(first,next_points))
        if ndate.year!=d.year:
            output.update(next_dec_points=0.,next_jan_points=next_points)
        path = bars.loc[ndate+pd.Timedelta(hours=8,minutes=35):end]
        output['next_regular_bars'] = path.close.count()
        if np.isfinite(close):
            output.update(excursion(path,p60,first,output['adr20_points'],COST[asset],'next_'))
    return output


def rolls(x, asset):
    prices = pd.read_csv(C/('US2.csv' if asset=='TU' else 'US10.csv'),
                         parse_dates=['DATETIME']).set_index('DATETIME')
    prices = prices.loc[prices.index==prices.index.normalize()+pd.Timedelta(hours=23)]
    prices.index = prices.index.normalize()
    p = prices.reindex(x.date).reset_index(drop=True)
    q = prices.reindex(x.next_date).reset_index(drop=True)
    x['proxy_front']=p.PRICE_CONTRACT
    x['proxy_front_price']=p.PRICE
    x['proxy_forward_price']=p.FORWARD
    x['proxy_next']=q.PRICE_CONTRACT
    switched = q.PRICE_CONTRACT.ne(p.PRICE_CONTRACT)
    x['proxy_roll_points'] = np.where(~switched & p.PRICE_CONTRACT.notna(),0.,
                                    (p.FORWARD-p.PRICE).where(q.PRICE_CONTRACT.eq(p.FORWARD_CONTRACT)))
    x['proxy_raw_points']=q.PRICE-p.PRICE
    x['proxy_ex_roll_points']=x.proxy_raw_points-x.proxy_roll_points
    x['roll_watch'] = ((x.date.dt.month.isin([2,5,8,11]) & x.date.dt.day.ge(15)) |
                       (x.date.dt.month.isin([3,6,9,12]) & x.date.dt.day.le(10)))
    return x


def fed(asset, bars, adr, last, cal, marks):
    rows = []
    m = marks[marks.asset==asset]
    st=pd.read_csv(D/'08_state_paths.csv',parse_dates=['anchor','d1_date'])
    nxt=st[st.asset.eq(SYMBOL[asset])].drop_duplicates('anchor').set_index('anchor').d1_date
    # D14 clock sheet suppressed gaps >2 CALENDAR days. Recover the actual
    # next session from its separate full daily panel, without hopping a blank.
    nxt=nxt.reindex(cal.index).combine_first(m.next_date)
    assert nxt.dropna().gt(nxt.dropna().index).all()
    for day,info in cal.iterrows():
        enabled = info.status!='clock conflict' and (pd.isna(info.fed_et) or info.fed_et=='14:00')
        r = measure(asset,bars,day+pd.Timedelta(hours=14),adr,last,nxt.at[day],enabled)
        r.update(meeting=info.meeting,action_bp=info.action_bp,status=info.status,
                 fed_et=info.fed_et,eligible_clock=enabled,clock_url=info.clock_url,
                 scan_source=m.at[day,'source'],scan_m30=m.at[day,'m30'],scan_m60=m.at[day,'m60'])
        rows.append(r)
    x=rolls(pd.DataFrame(rows),asset)
    for w in (15,30,45):
        x[f'usual{w}']=x[f'first{w}'].abs().shift().expanding(min_periods=8).median()
    return x


def controls(asset,bars,adr,last,cal,ff,primary):
    rows=[]
    usd=ff[ff.ccy.eq('USD')]
    at2=usd[usd.stamp.dt.strftime('%H:%M').eq('14:00')]
    sel=at2[at2.event.str.contains('Beige Book|Refunding',case=False,na=False)]
    for r in sel.drop_duplicates('date').itertuples():
        out=measure(asset,bars,r.stamp,adr,last)
        rows.append(dict(out,kind=r.event,anchor=r.date))
    debt=pd.read_csv(C/'refunding.csv',parse_dates=['estimates_date','statement_date'])
    for leg in ['estimates','statement']:
        for day in debt.loc[debt[leg+'_time_et'].eq('14:00'),leg+'_date']:
            out=measure(asset,bars,day+pd.Timedelta(hours=14),adr,last)
            rows.append(dict(out,kind='refunding '+leg,anchor=day))
    # Same weekday, nearest available week, earlier wins ties. No replacement.
    blocked=set(usd.loc[usd.stamp.dt.hour.isin([13,14,15]),'date'])|set(cal.index)|set(cal.meeting)
    blocked.update(debt.estimates_date)
    blocked.update(debt.statement_date)
    used=set()
    for day in primary.loc[primary.action_bp.gt(0)&primary.hit.notna(),'date']:
        for h in [11,12,13]:
            out=measure(asset,bars,day+pd.Timedelta(hours=h),adr,last)
            rows.append(dict(out,kind='same day',anchor=day))
        for delta in [step*7*sign for step in range(1,9) for sign in (-1,1)]:
            other=day+pd.Timedelta(days=delta)
            if other<pd.Timestamp('2007-01-01') or other>CUT or other in blocked or other in used:
                continue
            out=measure(asset,bars,other+pd.Timedelta(hours=14),adr,last)
            if not np.isfinite([out['p0'],out['p30'],out['p60']]).all():
                continue
            rows.append(dict(out,kind='same clock',anchor=day))
            used.add(other)
            break
    return pd.DataFrame(rows)


def foreign(asset,bars,adr,last,ff):
    # Exact local account release clock from D14's economic calendar.
    rows=[]
    for bank,label in EURO.items():
        region='EUR' if bank=='ECB' else 'GBP'
        a=ff[ff.event.eq(label)&ff.ccy.eq(region)].copy()
        if bank=='BoE':
            a=a[a.date.dt.year<2015]
        action='Main Refinancing Rate' if bank=='ECB' else 'Official Bank Rate'
        decisions=ff[ff.ccy.eq(region)&ff.event.eq(action)].copy()
        for col in ['actual','prior']:
            decisions[col]=pd.to_numeric(decisions[col].str.rstrip('%'),errors='coerce')
        decisions['bp']=((decisions.actual-decisions.prior)*100).round(3)
        paired=pd.merge_asof(a.sort_values('date'),decisions[['date','bp']].sort_values('date')
                       .rename(columns={'date':'meeting'}),left_on='date',right_on='meeting',
                       tolerance=pd.Timedelta(days=49),allow_exact_matches=False)
        for r in paired.itertuples():
            out=measure(asset,bars,r.stamp,adr,last)
            rows.append(dict(out,kind=bank,meeting=r.meeting,action_bp=r.bp,utc=r.utc))
    return pd.DataFrame(rows)


def stats(label,x,field='hit'):
    u=x[field].dropna()
    return dict(sample=label,n=len(u),hits=u.sum(),fraction=u.mean())


def fragility(x):
    rows=[]
    for asset,g in x.loc[x.action_bp.gt(0)].groupby('asset'):
        for w in (15,30,45):
            for t in [0,.25,.5,1]:
                for start in [2005,2012]:
                    a=g[g.date.dt.year.ge(start)]
                    if t:
                        a=a[a[f'first{w}'].abs()>t*a[f'usual{w}']]
                    rows.append(dict(stats(asset,a,f'hit{w}'),first_min=w,cutoff=t,since=start))
    return pd.DataFrame(rows)


def run():
    from minchance import shuffle
    from minsummary import summarize
    save(fetch(),'sources')
    cal,marks,ff=events()
    f,c,e=[],[],[]
    for asset in SYMBOL:
        bars,adr,last=tape(asset)
        panel=fed(asset,bars,adr,last,cal,marks)
        f.append(panel)
        c.append(controls(asset,bars,adr,last,cal,ff,panel))
        e.append(foreign(asset,bars,adr,last,ff))
    x=pd.concat(f,ignore_index=True)
    controls_df=pd.concat(c,ignore_index=True)
    save(x,'minutes')
    save(controls_df,'controls')
    debt=pd.read_csv(C/'refunding.csv')
    save(debt.drop(columns='note'),'refunding_clocks')
    from minbrokers import proxies
    e.append(proxies(ff,x))
    foreign_df=pd.concat(e,ignore_index=True)
    save(foreign_df,'foreign')
    summarize(x,controls_df,foreign_df)
    save(fragility(x),'fragility')
    shuffle(x,cal,marks)


if __name__=='__main__':
    if '--fetch' in sys.argv:
        print(fetch())
    else:
        run()
