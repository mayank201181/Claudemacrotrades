"""D14 topic 5. Verify dates and freeze the entire signal panel before measuring outcomes."""
from common import ROOT, CACHE, DATES, CUT, INPUTS, get, gitfile
from markets import price
import numpy as np
import pandas as pd
import hashlib
import io

OUT = ROOT/'tables'
URLS = pd.read_csv(OUT/'05_sources.csv').set_index('key')
CLOSURES = pd.read_csv(OUT/'05_closures.csv',parse_dates=['date']).date
GRID = pd.bdate_range('2007-01-01','2027-01-31').difference(CLOSURES)
START = pd.Timestamp('2008-01-01')
LABELS = 'A B C AB AC BC ABC two_plus cluster relaxed'.split()
EXTRAS = 'A_only B_only C_only C_enter ABC_enter ABC_expanding'.split()


def read(name):
    meta=URLS.loc[name]
    candidates=[ROOT/'.work'/'05'/name,CACHE/name]
    raw=next((f.read_bytes() for f in candidates if f.exists()),None)
    if raw is None:
        raw=get(meta.url,'t05_'+name)
    assert hashlib.sha256(raw).hexdigest()==meta.sha256
    return io.BytesIO(raw)


def write(x,name):
    x.to_csv(OUT/f'05_{name}.csv',index=False,date_format='%Y-%m-%d',float_format='%.10g')


def schedule():
    ff=pd.read_csv(read('08_ff.csv'),names=['utc','ccy','impact','event','actual','cons','prior'],low_memory=False)
    ff=ff[ff.ccy.eq('USD')].copy()
    ff['date']=pd.to_datetime(ff.utc,utc=True).dt.tz_convert('America/New_York').dt.tz_localize(None).dt.normalize()
    rows=[]
    def add(dates,what,src):
        rows.extend(dict(date=d,release=what,source=src) for d in dates)
    add(ff.loc[ff.event.isin(['CPI m/m','CPI y/y']),'date'].drop_duplicates(),'CPI','FF headline monthly or annual')
    add(ff.loc[ff.event.eq('Non-Farm Employment Change'),'date'],'payrolls','FF')
    fed=pd.read_csv(OUT/'08_calendar.csv',parse_dates=['date','meeting'])
    # Omit emergency decisions. Scheduled minutes are a separate item.
    decisions=fed.loc[(fed.meeting>='2007-01-01')&fed.meeting.ne('2020-03-15'),'meeting']
    early=ff.loc[ff.event.eq('FOMC Statement'),'date']
    assert set(early)-set(decisions)==set(pd.to_datetime(['2008-01-22','2008-10-08','2020-03-03','2020-03-15']))
    assert set(decisions)-set(early)=={pd.Timestamp('2026-12-09')}
    add(decisions,'FOMC','Fed, 08_calendar')
    add(fed.loc[fed.date.ge('2007-01-01'),'date'],'minutes','Fed, 08_calendar')
    add([pd.Timestamp('2027-01-27')],'FOMC','Fed fomccalendars.htm, 2027 January, 08_receipts')
    tv=pd.read_csv(io.BytesIO(gitfile(INPUTS,'us_surveys/us_calendar_tradingview_20261226.csv')))
    tv['date']=pd.to_datetime(tv.date,utc=True).dt.tz_convert('America/New_York').dt.tz_localize(None).dt.normalize()
    end=tv[(tv.date>'2026-12-04')&(tv.date<'2027-02-01')]
    for k,name in [('Inflation Rate YoY','CPI'),('Non Farm Payrolls','payrolls')]:
        add(end.loc[end.title.eq(k),'date'],name,'TradingView, codex-inputs Dec 26')
    t=pd.DataFrame(rows).sort_values(['date','release'])
    for name,m in [('CPI','2025-11'),('payrolls','2025-10')]:
        months=t.loc[t.release.eq(name),'date'].dt.to_period('M')
        missing=pd.period_range('2007-01','2027-01',freq='M').difference(months)
        assert list(missing.astype(str))==[m]
    assert not t.duplicated(['date','release']).any()
    write(t,'scheduled')
    return t


def market():
    index=GRID[GRID<=CUT]
    assert price('^GSPC').loc['2007':].index.equals(index)
    y=pd.DataFrame({k:price('^'+k).reindex(index).round(2) for k in ['GSPC','VIX','VVIX','SKEW']})
    assert y[['GSPC','VIX']].notna().all().all()
    skew=pd.read_csv(read('raylia529_skew.csv'),index_col=0,parse_dates=[0]).value
    vvix=pd.read_csv(read('justine-ma_cboe_VVIX_2026-11-23.csv'),index_col=0,parse_dates=[0]).VVIX
    other_s=pd.read_csv(read('justine-ma_cboe_SKEW_2026-10-29.csv'),index_col=0,parse_dates=[0]).SKEW
    other_v=pd.read_csv(read('aakash-ramesh_VVIX_History.csv'),index_col=0,parse_dates=[0]).VVIX
    v9=pd.read_csv(read('lonb3k_idx_VIX9D.csv'),index_col=0,parse_dates=[0]).Close.round(2)
    assert (other_s==skew.reindex(other_s.index)).all()
    assert (other_v==vvix.reindex(other_v.index)).all()
    selected=y.copy()
    selected["VVIX"]=vvix.reindex(index).fillna(y.VVIX)
    selected["SKEW"]=skew.reindex(index).fillna(y.SKEW)
    selected['VIX9D']=v9.reindex(index)
    assert list(selected.index[selected.SKEW.isna()])==[pd.Timestamp('2017-09-14')]
    assert list(selected.index[selected.VVIX.isna()])==[pd.Timestamp('2010-11-11')]
    return selected,y,other_s,other_v,vvix


def flags(x):
    i=x.index
    v,w,s=x.VIX,x.VVIX,x.SKEW
    u=w.rolling(252)
    r=s.rolling(252)
    t=pd.DataFrame(index=i)
    t['vix5_pct']=100*(v/v.shift(5)-1)
    t['vvix_low']=u.min()
    t['skew_p90']=r.quantile(.9)
    t['skew_rank_pct']=100*r.rank(pct=True)
    t['A']=v.lt(16)&(100*v<=75*v.shift(5))
    t['B']=w.eq(t.vvix_low)
    t['C']=s.ge(t.skew_p90)&s.gt(s.shift(5))
    t['B_known']=t.vvix_low.notna()
    t['C_known']=t.skew_p90.notna()
    for name in ['AB','AC','BC','ABC']:
        t[name]=t[list(name)].all(axis=1)
    t['all_known']=t.B_known&t.C_known
    n=t[['A','B','C']].sum(axis=1)
    t['two_plus']=n.ge(2)&t.all_known
    for k in 'ABC':
        t[k+'_only']=t[k]&t.all_known&n.eq(1)
    recent=t[['A','B','C']].rolling(5).max().eq(1).all(axis=1)
    t['cluster']=recent & ~recent.shift(1,fill_value=False) & t.all_known.rolling(5).sum().eq(5)
    t['relaxed']=(v.lt(18)&(100*v<=80*v.shift(5))&w.le(u.quantile(.1))&
                  s.ge(r.quantile(.8))&s.gt(s.shift(5)))
    t['C_enter']=t.C&s.shift(5).lt(t.skew_p90.shift(5))
    t['ABC_enter']=t.AB&t.C_enter
    # Expanding historical distribution uses only available prints, without bringing later data forward.
    t['ABC_expanding']=t.AB&s.ge(s.expanding(min_periods=252).quantile(.9))&s.gt(s.shift(5))
    return t


def event_panel():
    dt=schedule()
    x,y,other_s,other_v,vvix=market()
    checks=[]
    def audit(k,a):
        checks.append(dict(series=k,first=a.first_valid_index(),last=a.last_valid_index(),explicit_nulls=a.isna().sum(),
                           **{str(d.date()):(a.loc[d] if pd.notna(a.loc[d]) else 'blank')
                              if d in a.index else 'absent' for d in DATES}))
    for k in x:
        audit(k,x[k])
    for k,a in [('SKEW Yahoo',y.SKEW),('VVIX Yahoo',y.VVIX),('other SKEW',other_s),
                ('other VVIX',other_v),('VVIX archive',vvix)]:
        audit(k,a)
    quote=pd.read_csv(read('lonb3k_skew_history.csv'),parse_dates=['date'])
    spy=quote[quote.asset.eq('S&P 500') & quote.tenor_target.eq(30)].set_index('date')
    for k in ['spot','atm_iv','put10','put25','call10','call25']:
        audit('SPY 30d '+k,spy[k])
    write(pd.DataFrame(checks),'audit')
    compare=[]
    for col in ['SKEW','VVIX']:
        diff=x[col].ne(y[col])&x[col].notna()
        compare.append(pd.DataFrame(dict(asset=col,selected=x.loc[diff,col],yahoo=y.loc[diff,col])).rename_axis('date').reset_index())
    write(pd.concat(compare,ignore_index=True),'disagreements')
    t=flags(x)
    for lab,a in [('vix',x.VIX),('vvix',x.VVIX),('skew',x.SKEW)]:
        t[lab]=a
    dates=t.index
    wk=dates.to_period('W-FRI')
    t['holiday']=wk.isin(CLOSURES.dt.to_period('W-FRI'))
    t['christmas']=wk.isin(pd.to_datetime([f'{yy}-12-24' for yy in range(2007,2027)]).to_period('W-FRI'))
    # A known event on days 1 through 10 calendar days after the close.
    for label,sched in [('shock',dt),('major',dt[dt.release!='minutes'])]:
        j=sched.date.searchsorted(dates,side='right')
        nxt=sched.iloc[j].set_axis(dates)
        t['next_'+label]=nxt.date
        t['kind_'+label]=nxt.release
        t[label]=(nxt.date-dates).dt.days.le(10)
    t=t.loc[START:]
    coverage=t[['A','B','C','AB','AC','BC','ABC','two_plus','cluster','relaxed',
                'all_known','B_known','C_known','holiday','shock','major']].groupby(t.index.year).sum()
    coverage['sessions']=t.groupby(t.index.year).size()
    write(coverage.rename_axis('year').reset_index(),'coverage')
    events=[]
    for lab in LABELS:
        item=t[t[lab]]
        events.append(pd.DataFrame({'date':item.index,'group':lab,'holiday':item.holiday,
                                    'shock':item.shock,'major':item.major}))
    event=pd.concat(events,ignore_index=True).sort_values(['date','group'])
    write(event,'events')
    # Record all trigger values, variants and the two unresolved coverage stretches.
    keep=t[LABELS+EXTRAS].any(axis=1)
    write(t.loc[keep].rename_axis('date').reset_index(),'signals')
    print(t[LABELS+EXTRAS].sum())
    print(t[t.ABC|t.cluster][['ABC','cluster','A','B','C','shock','major','holiday']].to_string())
    print(coverage.to_string())


if __name__=='__main__':
    event_panel()
