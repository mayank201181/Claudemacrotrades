"""Item 1. Run vix_sources.py first. All prices are date-aligned, never carried."""
from io import StringIO
import json
import re
import numpy as np
import pandas as pd
import exchange_calendars as xc
from vix_chart import chart
from vix_sources import CACHE, OUT, CUTOFF, contracts, d15, scan_table, sources

COST = 0.10
BOOKS = ('Jan', 'Feb')
MEASURES = ('VIX', *BOOKS)
CALENDAR = xc.get_calendar('XNYS', start='1985', end='2028').sessions
DAYS = CALENDAR[(CALENDAR.year >= 1990) & (CALENDAR <= CUTOFF)]


def save(data, file, folder=OUT):
    data.to_csv(folder / (file+'.csv'), index=False, date_format='%Y-%m-%d', float_format='%.9g')


def relative_range(x):
    lo, hi = x.rolling(63).min(), x.rolling(63).max()
    return (x-lo)/(hi-lo)


def public_yahoo(name, adjusted=False):
    row = json.loads((CACHE/name).read_bytes())['chart']['result'][0]
    idx = pd.to_datetime(row['timestamp'], unit='s', utc=True)
    idx = idx.tz_convert(row['meta']['exchangeTimezoneName']).tz_localize(None).normalize()
    assert idx.is_unique
    key = 'adjclose' if adjusted else 'quote'
    value = row['indicators'][key][0]['adjclose' if adjusted else 'close']
    return pd.Series(value, index=idx, dtype=float).loc[:CUTOFF]


def market():
    scan = d15()
    p = pd.DataFrame({k:scan.yahoo(k).close for k in ('SPX','VIX','MOVE')}, index=DAYS)
    assert p[['SPX','VIX']].notna().all().all()
    p['VIX'] = p.VIX.round(2)
    m = scan.named('MOVE')
    p.loc[:m.last_valid_index(),'MOVE'] = m
    p['MOVE'] = p.MOVE.round(4)
    p['eligible'] = scan.screen(p)[0]
    p['range63'] = relative_range(p.VIX)
    p['ret5'] = p.VIX.pct_change(5, fill_method=None)
    p['spxlog2'] = (100*np.log(p.SPX).diff())**2
    # Trading-session mass in the next 30 calendar days, assuming constant variance per session.
    p['mass'] = CALENDAR.searchsorted(DAYS+pd.Timedelta(days=30),side='right') - CALENDAR.searchsorted(DAYS,side='right')
    for name in ('VIXY','VXX','VXN','PUT'):
        p[name] = public_yahoo(name, adjusted=name in ('VIXY','VXX'))
        if name=='VXN':
            p[name] = p[name].round(2)
    old = pd.read_csv(CACHE/'v2tx_old',index_col=0,parse_dates=[0]).V2TX
    new = pd.read_csv(CACHE/'v2tx',sep=';',index_col=0).V2TX
    new.index = pd.to_datetime(new.index,format='%d/%m/%Y')
    p['VSTOXX'] = new.combine_first(old)
    jp = pd.read_csv(CACHE/'NikkeiVI',encoding_errors='replace',index_col=0).Close.dropna()
    jp.index = pd.to_datetime(jp.index,format='%Y/%m/%d')
    p['NikkeiVI'] = jp
    p['FRED'] = pd.read_csv(CACHE/'VIXCLS',index_col=0,parse_dates=[0]).VIXCLS
    p['Cboe'] = pd.read_csv(CACHE/'CboeSpot',index_col=0,parse_dates=[0]).VIX
    meta = json.loads((CACHE/'RVX_meta').read_bytes())
    assert meta['symbol']=='RVX' and meta['source_url']==sources()['cboe_RVX']
    rvx = pd.read_csv(CACHE/'RVX_history',compression='gzip',index_col=0)
    rvx.index = pd.to_datetime(rvx.index,format='%m/%d/%Y')
    p['RVX'] = rvx.CLOSE
    p['VDAX'] = pd.read_csv(CACHE/'VDAX_history',index_col=0,parse_dates=[0]).Price
    p.index.name = None
    return p


def cfe():
    result = {}
    for date, month in contracts().items():
        path = CACHE / ('vx_'+str(date.date()))
        if not path.is_file():
            continue
        raw = path.read_text(encoding='utf-8-sig',errors='replace')
        # Some legacy CFE rows have an extra empty field at the far right.
        rows = raw[raw.index('Trade Date,'):].splitlines()
        rows = [r[:-1] if r.count(',')==11 and r.endswith(',') else r for r in rows]
        frame = pd.read_csv(StringIO('\n'.join(rows)),skipinitialspace=True)
        frame.columns = frame.columns.str.strip()
        frame.index = pd.to_datetime(frame['Trade Date'],format='mixed',errors='coerce')
        frame = frame.loc[frame.index.notna() & (frame.index<=CUTOFF)]
        assert frame.index.is_unique, date
        assert frame.Futures.dropna().str.strip().str.startswith('FGHJKMNQUVXZ'[month.month-1]).all(), date
        columns = ['Settle','High','Low','Total Volume']
        row = frame[columns].apply(pd.to_numeric,errors='coerce').astype(float).sort_index()
        # CFE reduced displayed VX quotes by 10 on 26 March 2007.
        row.loc[row.index<'2007-03-26',columns[:3]] /= 10.
        row[columns[:3]] = row[columns[:3]].where(row[columns[:3]]>0)
        result[date] = row
    return result


def windows(p, strips, h=3):
    """Measure fixed front/second contracts. No rolling through expiration."""
    d = DAYS.to_series()
    y = d.dt.year
    a = pd.DataFrame(dict(year=y,start=d,end=d.shift(-h),VIX=p.VIX.shift(-h)-p.VIX,
                          level=p.VIX,range63=p.range63,ret5=p.ret5,eligible=p.eligible))
    a.index.name = None
    a['case'] = (y.ne(y.shift(-h-1)) & y.eq(y.shift(-h)) & y.lt(2026)).astype(int)
    a = a.loc[y.eq(y.shift(-h))].copy()
    schedule = pd.DatetimeIndex(contracts())
    first = schedule.searchsorted(a.index,side='right')
    for i,name in enumerate(BOOKS):
        which = schedule.take(np.minimum(first+i,len(schedule)-1))
        a[name+'_expiry'] = which.where(a.index>=pd.Timestamp('2004-03-26'))
        a[name] = a[name+'_px'] = np.nan
        for expiry, dates in a.groupby(name+'_expiry').groups.items():
            if expiry not in strips:
                continue
            live = dates[(a.loc[dates,'end']<expiry) & (dates>=pd.Timestamp('2004-03-26'))]
            if live.empty:
                continue
            x = strips[expiry].Settle.reindex(DAYS)
            eligible = x.rolling(h+1).count().shift(-h).eq(h+1)
            a.loc[live,name+'_px'] = x.loc[live]
            a.loc[live,name] = (x.shift(-h)-x-COST).where(eligible).loc[live].round(6)
        a[name+'_premium'] = a[name+'_px']-a.level
        a[name+'_dte'] = (a[name+'_expiry']-a.start).dt.days
    a['VIX'] = a.VIX.round(2)
    return a


def validate_scan(a):
    # D15 included incomplete 2026 as ordinary history and allowed cases inside its denominator.
    origin = scan_table('season')
    row = origin.loc[(origin.asset=='VIX') & (origin.leg=='leg1') & (origin.era=='1990-2026')].iloc[0]
    legs = scan_table('annual_legs')
    legs = legs.loc[(legs.asset=='VIX') & (legs.h==5)]
    events = a.loc[a.case==1]
    assert list(events.index) == list(pd.to_datetime(legs.start))
    assert np.allclose(events.VIX,legs.leg1)
    assert events.VIX.gt(0).sum()==row.hits and np.isclose(events.VIX.median(),row['median'])
    original = a.loc[a.eligible,'VIX']
    print('D15 scan / current eligible recount',row.all_hits,row.all_n,original.gt(0).sum(),len(original))
    assert len(original)==row.all_n and original.gt(0).sum()==row.all_hits


def get_events():
    """Fed meeting/minute dates and US coupon auctions, excluding bills."""
    old = pd.read_csv(CACHE/'auction_old')
    auction = pd.read_csv(CACHE/'auction',compression='gzip')
    before = pd.to_datetime(old.loc[old['Security Type'].isin(['Note','Bond']),'Auction Date'])
    after = pd.to_datetime(auction.loc[auction.security_type.isin(['Note','Bond']),'auction_date'])
    cal = {d:{'Treasury'} for d in set(before) | set(after)}
    for key in sources():
        if not key.startswith('Fed') or not (CACHE/key).exists():
            continue
        html = (CACHE/key).read_text(errors='replace')
        for stamp in set(re.findall(r'(?:fomcminutes|monetary|fomc/minutes/|FOMC)(\d{8})',html,re.I)):
            dt = pd.to_datetime(stamp,format='%Y%m%d',errors='coerce')
            cal.setdefault(dt,set()).add('FOMC')
        # In old pages a release is in the same paragraph as the minutes. Current
        # pages give the release immediately after the two versions of the minutes.
        for stamp in re.findall(r'Minutes(?:</a>|</strong>|:|\s).{0,380}?\(Released\s+([A-Z][a-z]+ \d{1,2}, \d{4})',html,re.S):
            cal.setdefault(pd.Timestamp(stamp),set()).add('Fed minutes')
    return cal


def describe(x):
    z = x.dropna()
    return dict(n=len(z),hits=z.gt(0).sum(),rate=z.gt(0).mean(),median=z.median(),mean=z.mean())


def cross_assets(cases, p):
    rows=[]
    for r in cases.itertuples():
        x,y = p.loc[r.start],p.loc[r.end]
        interval = p.loc[r.start:r.end].iloc[1:]
        ss = interval.spxlog2.sum()
        days = (r.end-r.start).days
        # Reprice weekday composition first, then attribute the remainder to weekday closures.
        def weekday(date):
            return len(pd.bdate_range(date+pd.Timedelta(days=1),date+pd.Timedelta(days=30)))
        weekday_shift = weekday(r.end)-weekday(r.start)
        weekend = x.VIX*(np.sqrt((x.mass+weekday_shift)/x.mass)-1)
        measured = x.VIX*(np.sqrt(y.mass/x.mass)-1)
        obs = dict(start=r.start,end=r.end,year=r.year,VIX=r.VIX,SPX_pct=100*(y.SPX/x.SPX-1),
                   Cboe=round(y.Cboe-x.Cboe,2),dec_open_start=3,jan_open_start=x.mass-3,
                   dec_open_end=0,jan_open_end=y.mass,
                   SPX_RV_ann_pct=np.sqrt(252*ss/3),open_30d_start=x.mass,open_30d_end=y.mass,
                   calendar_pts=measured,weekend_pts=weekend,holiday_pts=measured-weekend,
                   variance_MTM_pts=(365*ss+(30-days)*y.VIX**2)/30-x.VIX**2,
                   VIXY_pct=100*(y.VIXY/x.VIXY-1),VXX_pct=100*(y.VXX/x.VXX-1),
                   PUT_pct=100*(y.PUT/x.PUT-1),FRED=round(y.FRED-x.FRED,2))
        for key in ('VXN','RVX','VSTOXX','VDAX','NikkeiVI','MOVE'):
            obs[key] = round(y[key]-x[key],5)
        rows.append(obs)
    table = pd.DataFrame(rows)
    table['residual_pts'] = table.VIX-table.calendar_pts
    save(table,'aligned')
    # Four pre-scan years, old OEX methodology only. Never splice to VIX.
    vxo = pd.read_csv(CACHE/'VXOCLS',index_col=0,parse_dates=[0]).VXOCLS
    extras=[]
    for year in range(1986,1990):
        dates = CALENDAR[CALENDAR.year==year][-4:]
        values = vxo.reindex(dates)
        extras.append(dict(year=year,start=dates[0],end=dates[-1],
                           VXO=values.iloc[-1]-values.iloc[0] if values.notna().all() else np.nan))
    extra = pd.DataFrame(extras)
    save(extra,'vxo')
    stats = []
    for name in list(table.columns[3:])+['VXO']:
        data = table[name] if name!='VXO' else extra.VXO
        stats.append(dict(measure=name,**describe(data)))
    stats = pd.DataFrame(stats)
    # Counts of open sessions are clock inputs, not outcomes.
    stats=stats.loc[~stats.measure.str.contains('open')]
    save(stats,'cross_asset_summary')
    fresh = stats.loc[stats.measure.isin(['VXO','VSTOXX','VDAX','NikkeiVI','RVX','VXN']) & (stats.n>0)]
    print('Fresh series with positive medians',fresh['median'].gt(0).sum(),'of',len(fresh))
    print(stats.to_string(index=False))


def paths(cases, strips):
    rows=[]
    for r in cases.to_dict('records'):
        for key in BOOKS:
            expiry = r[key+'_expiry']
            px = r[key+'_px']
            obs = dict(year=r['year'],contract=key,expiry=expiry,start=r['start'],end=r['end'],
                       entry_settle=px,round_trip=COST,roll=0,net=r[key])
            if pd.notna(r[key]):
                arr = strips[expiry].loc[r['start']:r['end']].reindex(DAYS)
                z = arr.loc[r['start']:r['end']].iloc[1:]
                assert len(z)==3 and np.isclose(z.Settle.iloc[-1]-px-COST,r[key])
                valid = z['Total Volume'].gt(0) & z.Low.gt(0) & z.High.ge(z.Low)
                intraday = pd.concat([z.High[valid],z.Low[valid]])
                for i, (_, day) in enumerate(z.iterrows(),1):
                    obs['s'+str(i)+'_net'] = day.Settle-px-COST
                signed = pd.concat([pd.Series([px]),intraday,z.Settle])-px-COST
                obs.update(gross=r[key]+COST,full_hl_days=int(valid.sum()),
                           worst_net=signed.min(),best_net=signed.max(),MAE=min(0,signed.min()),
                           MFE=max(0,signed.max()),entry_volume=arr.loc[r['start'],'Total Volume'],
                           min_daily_volume=z['Total Volume'].min())
            rows.append(obs)
    z = pd.DataFrame(rows)
    save(z,'paths')
    print(z.groupby('contract')[['gross','net','MAE','MFE','full_hl_days']].median())
    print('incomplete paths',z.loc[z.full_hl_days.ne(3),['year','contract','full_hl_days']])


def matched(a, cases):
    ledger=[]
    for name in MEASURES:
        # Avoid controls whose outcome overlaps the year-end return being tested.
        pool=a.loc[(a.end<=a.year.map(cases.set_index('year').start))&a[name].notna()].copy()
        for r in cases.loc[cases[name].notna()].to_dict('records'):
            options=pool.loc[(pool.range63<=r['range63'])&(pool.ret5<=r['ret5'])].copy()
            if name in BOOKS:
                options=options.loc[(options[name+'_dte']-r[name+'_dte']).abs()<=7]
            # Equal weight for each case, then each of its five nearest controls.
            gap=((options.range63-r['range63'])/.10)**2+((options.ret5-r['ret5'])/.05)**2
            options = options.assign(distance=gap).sort_values(['distance','start']).head(5)
            if options.empty:
                ledger.append(dict(measure=name,year=r['year'],case_move=r[name]))
            for m in options.to_dict('records'):
                ledger.append(dict(measure=name,year=r['year'],case_move=r[name],case_range=r['range63'],
                                   case_ret5=r['ret5'],ctrl_start=m['start'],ctrl_end=m['end'],
                                   ctrl_range=m['range63'],ctrl_ret5=m['ret5'],ctrl_move=m[name],
                                   ctrl_hit=int(m[name]>0)))
    z=pd.DataFrame(ledger)
    save(z,'matches')
    summary=[]
    for key,grp in z.dropna(subset=['ctrl_move']).groupby('measure'):
        one=grp.groupby('year').agg({'case_move':'first','ctrl_move':'mean','ctrl_hit':'mean'})
        summary.append(dict(asset=key,n=len(one),hits=one.case_move.gt(0).sum(),
                            case_rate=one.case_move.gt(0).mean(),ctrl_rate=one.ctrl_hit.mean(),
                            case_mean=one.case_move.mean(),ctrl_mean=one.ctrl_move.mean(),
                            distinct_controls=grp.ctrl_start.nunique(),comparisons=len(grp)))
    save(pd.DataFrame(summary),'match_summary')


def premiums(a,cases):
    rows=[]
    for name in BOOKS:
        for r in cases.loc[cases[name].notna()].to_dict('records'):
            older=a.loc[a.year.eq(r['year'])&a.case.eq(0)&a[name].notna()]
            same=older.loc[(older[name+'_dte']-r[name+'_dte']).abs()<=3,name+'_premium']
            basis=r[name+'_premium']
            rows.append(dict(year=r['year'],contract=name,start=r['start'],premium=basis,
                             dte=r[name+'_dte'],n_comparable=len(same),ordinary=same.median(),
                             excess=basis-same.median(),percentile=same.lt(basis).mean(),
                             vix_move=r['VIX'],gross=r[name]+COST,covered=int(basis>=r['VIX']),
                             end_basis=basis+r[name]+COST-r['VIX']))
    z=pd.DataFrame(rows)
    save(z,'basis')
    print('basis',z.groupby('contract')[['premium','ordinary','excess','percentile','end_basis']].median())
    print('covered',z.groupby('contract').covered.sum())
    print('covered on VIX rises',z[z.vix_move>0].groupby('contract').covered.agg(['sum','size']))


def fragility(p, strips, cases):
    summaries = []
    groups = [('primary',cases)]
    for h in (2,4,5):
        groups.append((f'{h} sessions',windows(p,strips,h).query('case==1')))
    for yr in (2000,2010,2016):
        groups.append((f'since {yr}',cases.loc[cases.year>=yr]))
    for yr in (1997,2008,2018):
        groups.append((f'omit {yr}',cases.loc[cases.year!=yr]))
    groups += [('omit all three',cases.loc[~cases.year.isin([1997,2008,2018])]),
               ('VIX < 16',cases.loc[cases.level<16]),
               ('Fed or Treasury',cases.loc[cases.policy!='']),
               ('Fed only or both',cases.loc[cases.policy.str.contains('Fed|FOMC')]),
               ('Treasury only or both',cases.loc[cases.policy.str.contains('Treasury')]),
               ('neither identified',cases.loc[cases.policy==''])]
    for name,z in groups:
        for key in MEASURES:
            summaries.append(dict(sample=name,measure=key,**describe(z[key])))
    save(pd.DataFrame(summaries),'fragility')


def dec28(p,strips):
    rows=[]
    for yr in range(2004,2027):
        dt=pd.Timestamp(yr,12,28)
        r=dict(date=dt,US_session=dt in DAYS)
        if dt in DAYS:
            r['VIX']=p.loc[dt,'VIX']
            for i,name in enumerate(BOOKS,1):
                date=next(x for x in contracts() if x.year==yr+1 and x.month==i)
                r[name+'_expiry']=date
                r[name]=strips[date].Settle.get(dt,np.nan) if date in strips else np.nan
                r[name+'_premium']=r[name]-r['VIX']
        rows.append(r)
    save(pd.DataFrame(rows),'dec28')
    print('Dec 28',rows[-1])
    recent=p.loc[CUTOFF]
    print('VIX current state',recent.range63,recent.ret5)
    live=json.loads((CACHE/'VIX_live').read_bytes())['chart']['result'][0]['meta']
    print('latest VIX',live['regularMarketPrice'],pd.Timestamp(live['regularMarketTime'],unit='s',tz='UTC'))
    for dt in strips:
        if dt.year==2027:
            print(dt,strips[dt].Settle.dropna().tail(2))


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    p=market()
    strips=cfe()
    a=windows(p,strips)
    validate_scan(a)
    cases=a.loc[a.case.eq(1)].copy()
    events=get_events()
    cases['policy']=[' | '.join(str(d.date())+' '+','.join(sorted(events[d]))
                                for d in DAYS[(DAYS>r.start)&(DAYS<=r.end)] if d in events)
                     for r in cases.itertuples()]
    save(cases,'cases')
    cross_assets(cases,p)
    premiums(a,cases)
    # Shuffle histories are limited to complete years. D15's original denominator is audited above.
    win=a.loc[a.year.lt(2026),['year','start','end','VIX','Jan','Feb','case']]
    save(win,'windows',CACHE)
    for k in MEASURES:
        print(k,'all',describe(win[k]),'excluding cases',describe(win.loc[win.case==0,k]))
    matched(a,cases)
    fragility(p,strips,cases)
    paths(cases,strips)
    dec28(p,strips)
    chart(cases)
    data=[json.loads((CACHE/(k+'.json')).read_bytes()) for k in sources()]
    for name in ('VIX','SPX','MOVE','MOVE_named'):
        receipt=json.loads((CACHE/'.cache/t03'/(name+'.receipt')).read_bytes())
        data.append(dict(key=name,status=200,**receipt))
    save(pd.DataFrame(data),'inputs')


if __name__=='__main__':
    main()
