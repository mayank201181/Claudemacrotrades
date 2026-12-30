"""Weekend reports, exchange-labelled daily path, independent hourly path and Asia."""
import io
import json
import numpy as np
import pandas as pd
from common import ROOT, CUT, yahoo, audit, get, gitfile
from clocks import minutes, usd_cross
from states import panel, nearest, THRESH
from event_stats import save, splits

C33 = 'b10de2c4b4a95db5ecc7ab7349a35f8b288a5fba'
BRENT = ('https://raw.githubusercontent.com/abdoulayebalde-bit/exchange-rate-forecast/'
         '63f20c4a27d983f38130eebf1e5e207479358b70/data/raw/Brent_Oil_Futures_Historical_Data.csv')
DAY = pd.Timedelta(days=1)
MON = pd.date_range('2005-01-03','2026-12-21',freq='W-MON',name='monday')
FRI = MON - 3*DAY
TUE = MON + DAY
NY = 'America/New_York'
OUT = ROOT/'detail'
DAILY = {'gap':'Fri daily close → Mon session daily open (%)',
         'mon':'Fri close → Mon settlement proxy (%)',
         'tue':'Fri close → Tue settlement proxy (+1, %)',
         'wed':'Fri close → Wed settlement proxy (+2, %)',
         'retain_mon':'100 × (Mon close − Fri close) / (Mon session open − Fri close)',
         'retain_tue':'100 × (Tue close − Fri close) / (Mon session open − Fri close)',
         'half_mon':'Mon close retains ≥ half of signed gap, nonzero gaps only (1=yes)',
         'half_tue':'Tue close retains ≥ half of signed gap, nonzero gaps only (1=yes)'}
HOURLY = {'hgap':'Fri 17 NY → first print in Sun 18–19 NY bar (%)',
          'h1':'Fri 17 NY → Sun 19 NY (%)',
          'h1_kept':'100 × (Sun 19 NY − Fri 17 NY) / (Sun 18 NY open − Fri 17 NY)',
          'asia1':'Fri 17 NY → Mon 09 Singapore (%)',
          'extend':'gap direction continued from Sun 18 to 19 NY (1=yes)',
          'wait_cost':'extension by Sun 19 NY > positive giveback by Mon 17 NY, 1=yes',
          'wait_sg':'extension by Mon 09 Singapore > positive giveback by Mon 17 NY, 1=yes',
          'h1_daily':'Fri settlement proxy → Sun 19 NY if hourly/daily open within $0.01 (%)',
          'wait_agree':'Sun 19 NY extension > giveback by Mon settlement if opens agree to $0.01'}
SYMS = {'WTI':'CL=F','Brent':'BZ=F'}
ASIA = {'USDJPY':'JPY=X','USDINR':'INR=X','USDKRW':'KRW=X','Nikkei':'^N225',
        'KOSPI':'^KS11','Gold':'GC=F','US 10y future':'ZN=F'}
CODES = {'USDJPY':'097741','Nikkei':'240743','US 10y future':'043602'}


def take(s, dates):
    return s.reindex(dates).set_axis(MON)


def pct(last, first):
    return (100*(last/first-1)).where((first>0)&(last>0))


def indicator(flag, known):
    return flag.astype(float).where(known)


def oil(asset, events):
    symbol = SYMS[asset]
    d = yahoo(symbol)[['open','close']].round(2)
    if asset=='Brent':
        # Older NYMEX BZ candles are sparse. A single dated archive for 2005–11.
        old = pd.read_csv(io.BytesIO(get(BRENT,'Brent_Oil_Futures_Historical_Data.csv')),
                          parse_dates=['Date'],date_format='%m/%d/%Y').set_index('Date').sort_index()
        old = old[['Open','Price']].set_axis(['open','close'],axis=1).loc[:'2011-12-31']
        audit('Brent early', old.close, BRENT, 'contract daily label', 'brent_old')
        d = pd.concat([old,d.loc['2012':]],verify_integrity=True)
    roll = pd.read_csv(io.BytesIO(gitfile(C33,'research/c33/roll_days.csv')),parse_dates=['date'])
    rolls = roll.loc[roll.market.eq(asset.upper()),'date']
    q = pd.DataFrame(index=MON)
    q['asset'] = asset
    q['pre'] = FRI
    q['fri'] = take(d.close,FRI)
    q['open'] = take(d.open,MON)
    q['mon_close'] = take(d.close,MON)
    q['tue_close'] = take(d.close,TUE)
    q['wed_close'] = take(d.close,TUE+DAY)
    q['roll_mon'], q['roll_tue'], q['roll_wed'] = [i.isin(rolls) for i in [MON,TUE,TUE+DAY]]
    ok = (~q.roll_mon) & (FRI.year==MON.year) & q.fri.gt(0)
    q['gap'] = pct(q.open,q.fri).where(ok)
    q['mon'] = pct(q.mon_close,q.fri).where(ok)
    q['tue'] = pct(q.tue_close,q.fri).where(q.mon.notna() & ~q.roll_tue & (TUE.year==FRI.year))
    q['wed'] = pct(q.wed_close,q.fri).where(q.tue.notna() & ~q.roll_wed & ((TUE+DAY).year==FRI.year))
    for end in ['mon','tue']:
        kept = q[end]/q.gap.replace(0,np.nan)
        q['retain_'+end] = 100*kept
        q['half_'+end] = indicator(kept>=.5-1e-10,kept.notna())
    # Keep complete paths on a single clock. An exchange daily open may differ
    # markedly from the first Yahoo hourly print (e.g. late start, different rolls).
    h = yahoo(symbol,'1h').tz_convert(NY).round(2)
    sunday = (MON-DAY+pd.Timedelta(hours=18)).tz_localize(NY)
    fri = (FRI+pd.Timedelta(hours=16)).tz_localize(NY)
    mon = (MON+pd.Timedelta(hours=16)).tz_localize(NY)
    q['h_fri'] = take(h.close,fri)
    q['h_open'] = take(h.open,sunday)
    q['h_end'] = take(h.close,sunday)
    q['h_sg'] = take(h.close,MON.tz_localize('UTC'))
    q['h_mon'] = take(h.close,mon)
    reported = pd.to_datetime(events.reported,format='mixed',utc=True,errors='coerce').reindex(MON)
    expired = reported.notna() & (reported < (FRI+pd.Timedelta(hours=17)).tz_localize(NY))
    q['pre_17_report'] = expired
    valid = (FRI.year==MON.year) & ~q.roll_mon & ~expired
    q['hgap'] = pct(q.h_open,q.h_fri).where(valid)
    q['h1'] = pct(q.h_end,q.h_fri).where(valid)
    q['asia1'] = pct(q.h_sg,q.h_fri).where(valid)
    q['h1_kept'] = 100*q.h1/q.hgap.replace(0,np.nan)
    delta = np.sign(q.hgap)*(q.h_end-q.h_open)
    sgdelta = np.sign(q.hgap)*(q.h_sg-q.h_open)
    giveback = (np.sign(q.hgap)*(q.h_open-q.h_mon)).clip(lower=0)
    valid_h = q.hgap.notna() & q.hgap.ne(0) & q.h1.notna()
    q['extend'] = indicator(delta>0, valid_h)
    q['wait_cost'] = indicator(delta>giveback+1e-8,valid_h & giveback.notna())
    q['wait_sg'] = indicator(sgdelta>giveback+1e-8,valid_h & giveback.notna() & sgdelta.notna())
    agree = (q.h_open-q.open).abs()<=.01001
    q['agrees'] = indicator(agree,q.h_open.notna() & q.open.notna())
    q['h1_daily'] = pct(q.h_end,q.fri).where(agree & ok)
    giveback_d = (np.sign(q.gap)*(q.open-q.mon_close)).clip(lower=0)
    q['wait_agree'] = indicator(np.sign(q.gap)*(q.h_end-q.open)>giveback_d+1e-8,
                                q.h1_daily.notna() & q.gap.ne(0) & giveback_d.notna())
    # 14:30 ET is earlier than the US yield and COT close on a normal Friday.
    p = panel(d.close, early=True)
    q = q.join(p.reindex(FRI).set_axis(MON))
    ovx = yahoo('^OVX').close
    ratio = ovx/ovx.shift().rolling(252).median()
    q['ovx'] = take(ratio,FRI)
    # Strict prior-session measure also covers Friday news before OVX's own close.
    q['ovx_prior'] = take(ratio.shift(1),FRI)
    q['dec'] = (MON.month==12)&(MON.day>=18)
    q = q.join(events[['confirmed','cut']])
    ev = q.loc[q.index.isin(events.index)]
    extras = {k+' '+value:ev[k].eq(value) for k in ('confirmed','cut') for value in ('yes','no','unknown')}
    extras.update({'OVX high':ev.ovx>1, 'OVX low':ev.ovx<=1,'Dec 18–31':ev.dec,'other dates':~ev.dec,
                   'up gap':ev.gap>0,'down gap':ev.gap<0,'2026 only':ev.index.year==2026,
                   'prior to 2026':ev.index.year<2026, 'gap ≥ 1%':ev.gap>=1,
                   'absolute gap ≥ 0.5%':ev.gap.abs()>=.5, 'up hourly gap':ev.hgap>0,
                   'down hourly gap':ev.hgap<0})
    extras.update({'prior OVX high':ev.ovx_prior>1,'prior OVX low':ev.ovx_prior<=1,
                   'gap ≥ 1% before 2026':(ev.gap>=1)&(ev.index.year<2026),
                   'gap ≥ 1% in 2026':(ev.gap>=1)&(ev.index.year==2026)})
    windows = {**DAILY,**HOURLY}
    stats = splits(ev,q,windows,asset,extras)
    # Additional like-for-like weekend denominators, once gap size/direction is known.
    for label,condition in [('gap ≥ 1%',q.gap>=1),('absolute gap ≥ 0.5%',q.gap.abs()>=.5),
                            ('2026 only',q.index.year==2026),('up gap',q.gap>0),('down gap',q.gap<0),
                            ('Dec 18–31',q.dec),('prior OVX high',q.ovx_prior>1),('prior OVX low',q.ovx_prior<=1),
                            ('gap ≥ 1% before 2026',(q.gap>=1)&(q.index.year<2026)),
                            ('gap ≥ 1% in 2026',(q.gap>=1)&(q.index.year==2026)),('up hourly gap',q.hgap>0),('down hourly gap',q.hgap<0)]:
        comp = q.loc[condition]
        conditional = splits(ev.loc[extras[label]],comp,windows,asset).query('split == "all"')
        conditional['split'] = label+' vs same condition'
        stats = pd.concat([stats,conditional],ignore_index=True)
    # Daily and hourly futures can reference different delivery months.
    # Restrict both selection and the waiting comparison to the hourly clock here.
    large_hourly = q[q.hgap>=1]
    local = splits(ev[ev.hgap>=1],large_hourly,HOURLY,asset).query('split == "all"')
    local['split'] = 'hourly gap ≥ 1% vs same hourly condition'
    stats = pd.concat([stats,local],ignore_index=True)
    target = p.loc['2026-12-24']
    neighbours = nearest(ev.loc[ev.mon.notna() & ev.gap.notna() & ev.tue.notna()],target)
    return ev, stats, neighbours, target, q


def asia(asset, events):
    symbol = ASIA[asset]
    a = yahoo(symbol,'1h')
    d = yahoo(symbol).close
    q = pd.DataFrame(index=MON)
    q['asset'] = asset
    q['pre'] = FRI
    if asset in ('Nikkei','KOSPI'):
        q['start'] = take(d,FRI)
        q['end'] = take(d,MON)
        rule = 'Fri local close → Mon local close (%)'
        state_px = d
    else:
        # Mon 07 UTC for all, except INR where liquidity is intermittent.
        # Exactly the same observation hour on Friday, no daily FX label shift.
        z = a.loc[(a.index.hour==6) & (a.index.minute==0),'close']
        z.index = z.index.tz_localize(None).normalize()
        z = z.loc[(z.index.weekday<5)&(z.index<=pd.Timestamp('2026-12-24'))]
        if asset=='USDJPY':
            path = ROOT/'.cache/jpy_times.csv'
            if not path.exists():
                m = minutes('USDJPY')
                m = m.loc[(m.index.hour.isin([0,1,7])) & (m.index.minute==0),'close']
                m.to_csv(path)
            m = pd.read_csv(path,index_col=0,parse_dates=[0]).close
            jpy = m[m.index.hour==7].copy()
            jpy.index = jpy.index.tz_localize(None).normalize()
            jpy = jpy.reindex(pd.bdate_range('2005-01-03','2026-09-30'))
            z = pd.concat([jpy,z.loc['2026-10-01':]])
        q['start'] = take(z,FRI)
        q['end'] = take(z,MON)
        rule = 'Fri 15 Singapore → Mon 15 Singapore (%)'
        state_px = usd_cross(asset[3:]) if symbol.endswith('=X') else d
        audit(asset+' Asia',z,('OANDA minute to Sep 30 2026 then ' if asset=='USDJPY' else '')+a.attrs['url'],'07 UTC end of hourly bar','as_'+symbol,'Christmas FX excluded')
    q['asia'] = pct(q.end,q.start).where(FRI.year==MON.year)
    first = MON.tz_localize('UTC')+pd.Timedelta(hours=4 if asset=='USDINR' else 0)
    q['first_hour'] = pct(take(a.close,first),take(a.open,first))
    if asset=='USDJPY':
        early = MON < '2026-10-01'
        q.loc[early,'first_hour'] = pct(take(m,first+pd.Timedelta(hours=1)),take(m,first)).loc[early]
    hour = 'Mon 12–13 Singapore (%)' if asset=='USDINR' else 'Mon 08–09 Singapore (%)'
    q = q.join(panel(state_px, CODES.get(asset), early=True).reindex(FRI).set_axis(MON))
    ev = q.loc[q.index.isin(events.index)]
    target = panel(state_px, CODES.get(asset), early=True).loc[:'2026-12-25'].iloc[-1]
    return ev, splits(ev,q,{'asia':rule,'first_hour':hour},asset), nearest(ev.loc[ev.asia.notna()],target),target


def main():
    events = pd.read_csv(ROOT/'data/oil_events.csv',parse_dates=['monday']).set_index('monday').sort_index()
    assert events.index.is_unique and (events.index.weekday==0).all() and events.index.isin(MON).all()
    out, stats, close, targets, universe = [],[],[],{},[]
    for asset in SYMS:
        ev, ss, matches, tgt, all_rows = oil(asset,events)
        out.append(ev)
        stats.append(ss)
        close.append(matches)
        targets[asset]=tgt
        universe.append(all_rows)
    save(pd.concat(out),OUT/'t01_oil.csv',True)
    out = []
    for asset in ASIA:
        ev,ss,matches,tgt = asia(asset,events)
        out.append(ev)
        stats.append(ss)
        close.append(matches)
        targets[asset]=tgt
    save(pd.concat(out),OUT/'t01_asia.csv',True)
    ss=pd.concat(stats)
    save(ss,OUT/'t01_splits.csv')
    save(pd.concat(close),OUT/'t01_nearest.csv',True)
    tgt = pd.DataFrame({name:dict(row,as_of=row.name) for name,row in targets.items()}).T
    save(tgt.rename_axis('asset'),OUT/'t01_state.csv',True)
    allrows = pd.concat(universe)
    save(allrows[['asset','roll_mon','roll_tue','roll_wed',*DAILY,*HOURLY]],ROOT/'.cache/t01_all.csv',True)
    print(ss[ss.split=='all'][['asset','metric','n','above','median','base_n','base_above','base_median']].round(3).to_string(index=False))


if __name__=='__main__':
    main()
