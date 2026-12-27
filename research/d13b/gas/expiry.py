"""Supplementary roll estimates on the existing LSEG windows. No grade change.

Apply a calendar rule fixed independently of returns. Rank 1 remains the
expiring contract through its final session. After that, a roll to rank 2
is priced at the window's start. Continuous quotes lack a delivery tag,
so all results here remain estimates. Sources and conventions in README.
"""
from io import BytesIO
import hashlib
import json
import numpy as np
import pandas as pd
import holidays
import direct_gas
from inputs import BASE, common
from cases import save

MARKETS={'NGLNMc1':'NBP1','TFMBMc1':'TFM','NGc1':'HH1','LCOc1':'Brent'}
SAME={'NGLNMc1':'UKG=F','TFMBMc1':'TTF=F','NGc1':'NG=F','LCOc1':'BZ=F'}
RULES=('https://raw.githubusercontent.com/olivercdavies-su/energy-tail-risk/'
       '80ac13f771e4d8c8fdcbb1e4d7cb85454d9ade7d/etr/expiry.py')


def brent_curve():
    """Use the same two dated ICE CO1/CO2 archives and checks as item 1."""
    src=pd.read_csv(BASE.parent/'oil'/'price_check_sources.csv').set_index('label')
    def read(label):
        row=src.loc[label]
        raw=common.get(row.url,'bridge_'+label)
        assert hashlib.sha256(raw).hexdigest()==row.sha256
        return raw
    old={}
    for rank in (1,2):
        q=pd.read_csv(BytesIO(read(f'co{rank}.csv')),skiprows=6)
        q.index=pd.to_datetime(q.Date,format='%m/%d/%Y')
        old[f'CO{rank}']=q.PX_LAST.where(q.PX_VOLUME>0)
    old=pd.DataFrame(old).sort_index()
    recent=pd.DataFrame(json.loads(read('brent_curve')))
    recent.index=pd.to_datetime(recent.Date)
    recent=recent[['CO1','CO2']].sort_index()
    for name in ('CO1','CO2'):
        gap=(old[name]-recent[name]).abs().dropna()
        assert len(gap)>=300 and gap.le(.0051).mean()>=.95
    return pd.concat([old,recent.loc[recent.index>old.index[-1]]],verify_integrity=True)


def activity(label):
    """Open interest and volume are diagnostic only, never used to infer the date."""
    name=direct_gas.FILES[label][1]
    x=pd.read_excel(common.CACHE/name,header=None)
    start=x.index[x[0]=='Exchange Date'].item()
    x.columns=x.iloc[start]
    x=x.iloc[start+1:].copy()
    x.index=pd.to_datetime(x['Exchange Date'])
    return x[['OI','Volume']].astype(float).sort_index()


def schedule(ric, tape):
    """Observed calendar plus weekday padding, less England holidays for ICE."""
    closed=holidays.country_holidays('GB',subdiv='ENG',years=range(2005,2028))
    sessions=tape.close.dropna().index
    extension=pd.bdate_range(sessions[-1]+pd.Timedelta(days=1),'2027-03-31')
    days=sessions.append(extension)
    if ric!='NGc1':
        days=days[~days.isin(pd.to_datetime(list(closed)))]
    months=pd.period_range(max('2006-01',str((days[0].to_period('M')+3))),
                           '2027-02',freq='M')
    if ric=='LCOc1':
        months=months[months>=pd.Period('2016-03',freq='M')]
    exp=[]
    for month in months:
        if ric in ['NGLNMc1','TFMBMc1','NGc1']:
            n=3 if ric=='NGc1' else 2
            expiry=days[days.searchsorted(month.start_time)-n]
        else:
            # ICE Brent after the Mar-16 rule change. December last
            # business day is immediately before New Year, roll back one.
            i=days.searchsorted((month-1).start_time)-1
            expiry=days[i-int(days[i].month==12)]
        exp.append(expiry)
    return pd.Series(months,index=pd.DatetimeIndex(exp))


def month_at(calendar, day):
    i=calendar.index.searchsorted(day)
    return calendar.iat[i],calendar.index[i]


def estimate(row, ric, prices, schedule, tapes, curve, brent, front, second, original):
    first,expiry=month_at(schedule,row.start)
    last,_=month_at(schedule,row.end)
    n=last.ordinal-first.ordinal
    assert n>=0
    a,b=prices.loc[row.start],prices.loc[row.end]
    assert np.isclose(b-a,row.change,atol=1e-6)
    matched=all(np.isclose(original.get(d,np.nan),p,rtol=0.,atol=.0001)
                for d,p in [(row.start,a),(row.end,b)])
    details=dict(start_delivery=str(first),end_delivery=str(last),expiry=expiry,
                 modeled_switches=n,check_asset=SAME[ric],both_endpoints_match=matched)
    if n==0:
        return dict(**details,model_roll=0.,fixed_change=row.change,fixed_pct=row.pct,
                    basis='calendar estimate, same delivery')
    paired=np.nan
    basis='unavailable pair'
    if ric=='NGLNMc1' and n==1:
        paired=tapes['NBP2'].close.get(row.start,np.nan)
        basis='NBP second rank at start'
        # An apparent OI change exceeding volume may signal a rank switch
        # or a reporting lag. Record fields without imposing an OI filter.
        d=prices.index[prices.index.searchsorted(expiry,side='right')]
        details.update(post_expiry=d,oi_front_prior=front.OI.get(expiry,np.nan),
                       oi_second_prior=second.OI.get(expiry,np.nan),
                       oi_front_after=front.OI.get(d,np.nan),volume_after=front.Volume.get(d,np.nan))
    elif ric=='NGc1' and n==1:
        paired=tapes['HH2'].close.get(row.start,np.nan)
        basis='HH second rank at start'
    elif ric=='LCOc1' and n==1:
        if all(abs(brent.CO1.get(d,np.nan)-p)<=.0051 for d,p in [(row.start,a),(row.end,b)]):
            paired=brent.CO2.get(row.start,np.nan)
            basis='CO1 agrees at both ends, use CO2'
        else:
            basis='CO1 failed one or both endpoint checks'
    elif ric=='TFMBMc1':
        def archived(day,month):
            k=month.ordinal-day.to_period('M').ordinal
            return curve[f'M{k}'].get(day,np.nan) if k in (1,2,3) else np.nan
        if abs(archived(row.start,first)-a)<=.0011 and abs(archived(row.end,last)-b)<=.0011:
            paired=archived(row.start,last)
            basis='archived curve agrees at both ends'
        else:
            basis='curve failed one or both endpoint checks'
    if pd.isna(paired):
        return dict(**details,basis=basis+', no bridge')
    return dict(**details,basis=basis,model_roll=paired-a,
                fixed_change=b-paired,fixed_pct=(b/paired-1)*100)


def main():
    tapes=direct_gas.load()
    curve=pd.read_csv(common.CACHE/'curve.csv',index_col='trade_date',parse_dates=True)
    brent=brent_curve()
    front,second=activity('NBP1'),activity('NBP2')
    windows=pd.read_csv(BASE/'direct_windows.csv',parse_dates=['start','end','effective'])
    rows=[]
    for ric,name in MARKETS.items():
        prices=tapes[name].close
        calendar=schedule(ric,tapes[name])
        original=common.yahoo(SAME[ric]).close
        for event in windows[(windows.ric==ric)&windows.change.notna()].itertuples():
            basics={k:getattr(event,k) for k in ['ric','effective','event','group','grouped','unit',
                                      'start','end','endpoint','leg','change','pct']}
            supplement=estimate(event,ric,prices,calendar,tapes,curve,brent,front,second,original)
            rows.append({**basics,**supplement})
    table=pd.DataFrame(rows)
    valid=table.dropna(subset=['model_roll','fixed_change'])
    assert np.allclose(valid.change,valid.model_roll+valid.fixed_change,atol=1e-6)
    save(table,'estimated_roll')
    core=table[(table.endpoint==1)&(table.start!=table.end)&table.grouped].copy()
    report={}
    for ric,subset in core.groupby('ric'):
        report[ric]=dict(n=len(subset),complete=int(subset.fixed_change.count()),
                         falls=int((subset.change<0).sum()),
                         fixed_falls=int((subset.fixed_change<0).sum()),
                         positive_roll=int((subset.model_roll>0).sum()),
                         negative_roll=int((subset.model_roll<0).sum()))
    (BASE/'estimated_roll.json').write_text(json.dumps(dict(assumptions=RULES,
        supplementary_only=True,grouped_D1=report),indent=2)+'\n')
    print(report)


if __name__=='__main__':
    main()
