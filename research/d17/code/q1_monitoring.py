"""Supplementary expiry and monitoring attribution. No new signals or fitted tests.

Use the already-frozen projected race, now at the 30 Dec distances on identical
starts. A separate, deliberately flat-volatility model uses market inputs for
scale. The model supplies neither executable quotes nor forecasts.
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import exchange_calendars as xc
from scipy.special import ndtr, roots_legendre

from common import D, END, AUDIT, CACHE, daily, yahoo, NY

C = D/'cases'
TURN = pd.Timestamp('2026-12-31')
EXP = pd.Timestamp('2027-03-31')
CAL = xc.get_calendar('XNYS',start='2026-12-20',end='2027-06-30')
SESSIONS = CAL.sessions_in_range(TURN,EXP)
assert len(SESSIONS)==61 and SESSIONS[-1]==EXP


def actual(d,lo,hi):
    saved = pd.read_csv(C/'q1_barrier_paths.csv',parse_dates=['start','end','turn'])
    begins = d.index.get_indexer(saved.start)
    assert (begins>=0).all() and (d.index[begins+61]==saved.end).all()
    def panel(col):
        return np.lib.stride_tricks.sliding_window_view(d[col].to_numpy(),62)[begins,1:]
    close,high,low = map(panel,['close','high','low'])
    clean = ((high>low)&(low>0)&(high>=close)&(close>=low)).all(axis=1)
    start = d.close.to_numpy()[begins,None]
    def time(test):
        return np.where(test.any(axis=1),test.argmax(axis=1)+1,62)
    up = time(high>start*hi)
    dn = time(low<start*lo)
    c_up = time(close>start*hi)
    c_dn = time(close<start*lo)
    def side(u,v):
        return np.where(u<v,'upper',np.where(v<u,'lower',np.where(v==62,'neither','ambiguous')))
    assert (saved['first']==side(c_up,c_dn)).all()
    assert (np.minimum(up,dn)[clean]<=np.minimum(c_up,c_dn)[clean]).all()
    tab = saved[['start','end','trend','turn']].copy()
    tab['valid_range_path'] = clean
    for name,first,last in [('close',c_up,c_dn),('range',up,dn)]:
        step = np.minimum(first,last)
        pos = np.where(step<=61,step,0)
        tab[name+'_side'] = side(first,last)
        tab[name+'_date'] = pd.Series(d.index[begins+pos]).where(pos>0)
        tab[name+'_day1'] = np.where(pos==1,tab[name+'_side'],'neither')
        tab[name+'_remaining60'] = np.where(pos==1,'already resolved',tab[name+'_side'])
        tab[name+'_to_dec'] = tab[name+'_side'].where(tab[name+'_date']<=tab.turn,'neither').where(tab.turn.notna())
        tab[name+'_from_dec'] = tab[name+'_side'].where(tab[name+'_to_dec']=='neither','already resolved').where(tab.turn.notna())
        if name=='range':
            tab.loc[~clean,[k for k in tab if k.startswith('range_')]]=None
    tab.to_csv(C/'q1_monitoring_paths.csv',index=False)
    out = []
    for bucket,g in [('all',tab),*tab.groupby('trend')]:
        z = g[g.valid_range_path]
        for how in ['close','range']:
            chosen = z[how+'_side']
            out.append(dict(trend=bucket,clock=how,first_start=z.start.min(),last_start=z.start.max(),
                            formed=len(g),missing_ranges=len(g)-len(z),n=len(z),
                            **{k:int((chosen==k).sum()) for k in ['upper','lower','neither','ambiguous']},
                            flipped=int(((z.close_side=='upper')&(z.range_side=='lower')|
                                         (z.close_side=='lower')&(z.range_side=='upper')).sum()),
                            first_step_upper=(z[how+'_day1']=='upper').sum(),
                            first_step_lower=(z[how+'_day1']=='lower').sum(),
                            next60_upper=(z[how+'_remaining60']=='upper').sum(),
                            next60_lower=(z[how+'_remaining60']=='lower').sum()))
    t = pd.DataFrame(out)
    assert (t[['upper','lower','neither','ambiguous']].sum(axis=1)==t.n).all()
    t.to_csv(C/'q1_monitoring_counts.csv',index=False)
    print(t[t.trend.isin(['all','BB'])].to_string(index=False))


def inputs(spot):
    audit,src,forwards = [],[],[]
    for sym,month in [('ESH27.CME',3),('ESM27.CME',6)]:
        raw = yahoo(sym,True).tz_convert(NY)
        # Third Friday adjusted to prior cash session if closed. Approximate
        # delivery times for carry interpolation, without intraday settlement.
        fri = pd.date_range(f'2027-{month:02}-01',periods=3,freq='W-FRI')[-1]
        mat = CAL.date_to_session(fri,direction='previous')
        p = CACHE/f'Y_{sym}_1h.json'
        meta = json.loads(p.read_bytes())['chart']['result'][0]['meta']
        assert meta['symbol']==sym and meta['shortName'].endswith(mat.strftime('%b %y'))
        src.append(json.loads(Path(str(p)+'.meta').read_text()))
        for t in AUDIT:
            row = dict(symbol=sym,day=t,expiry_proxy=mat,status='cash market closed')
            if t in CAL.sessions:
                cut = CAL.session_close(t).tz_convert(NY)
                start = raw.index[raw.index<cut].max()
                assert pd.Timedelta(minutes=25)<=cut-start<=pd.Timedelta(hours=1)
                q = raw.loc[start]
                assert q.volume>0 and q.low<=q.close<=q.high
                row.update(status='observed',cash_close_ET=cut.isoformat(),
                           bar_start_ET=start.isoformat(),last=q.close,volume=q.volume)
                if t==END:
                    forwards.append(((mat-END).days,q.close))
            audit.append(row)
    for sym in ['^GSPC','^VIX','^VIX3M']:
        src.append(json.loads((CACHE/f'Y_{sym}_1d.json.meta').read_text()))
    pd.DataFrame(audit).to_csv(C/'q1_forward_marks.csv',index=False)
    pd.DataFrame(src).to_csv(C/'q1_monitoring_sources.csv',index=False)
    days,prices = map(np.array,zip(*forwards))
    assert days[0]<(EXP-END).days<days[1]
    f = np.exp(np.interp((EXP-END).days,days,np.log(prices)))
    return f, np.log(f/spot)*365/(EXP-END).days


def grid(a,b,n):
    x,w = roots_legendre(n)
    return (a+b)/2+(b-a)*x/2,w*(b-a)/2


def scheduled(a,b,sigma,mu,n):
    """Normal transitions truncated at the two log barriers on each cash close."""
    x,w = grid(a,b,n)
    prior,u,mass = END,np.array([0.]),np.array([1.])
    top=bottom=0.
    out = []
    for day in SESSIONS:
        dt = (day-prior).days/365
        mean = u+mu*dt
        sd = sigma*np.sqrt(dt)
        top += mass @ ndtr((mean-b)/sd)
        bottom += mass @ ndtr((a-mean)/sd)
        z = (x[None,:]-mean[:,None])/sd
        mass = (mass @ np.exp(-.5*z**2))*w/(sd*np.sqrt(2*np.pi))
        assert abs(mass.sum()+top+bottom-1)<1e-10
        if day in (TURN,EXP):
            out.append([top,bottom,mass.sum()])
        u,prior = x,day
    return np.array(out)


def continuous(a,b,sigma,mu,n):
    """Absorbing heat kernel. Ultimate hitting odds minus those still inside."""
    x,w = grid(a,b,n)
    v = sigma**2
    gamma = 2*mu/v
    y,q = x-a,-a
    length = b-a
    def p(z):
        if abs(gamma)<1e-10:
            return z/length
        return np.expm1(-gamma*z)/np.expm1(-gamma*length)
    k = np.arange(1,n+1)*np.pi/length
    out = []
    for day in (TURN,EXP):
        t = (day-END).days/365
        den = (2/length)*np.exp(mu*x/v-.5*mu**2*t/v)*(
            (np.sin(k*q)*np.exp(-.5*k*k*v*t)) @ np.sin(k[:,None]*y[None,:]))
        assert den.min()>-1e-9
        top = p(q)-np.dot(w,den*p(y))
        bottom = 1-p(q)-np.dot(w,den*(1-p(y)))
        out.append([top,bottom,np.dot(w,den)])
    return np.array(out)


def model(spot,lo,hi):
    f,carry = inputs(spot)
    a,b = np.log(lo),np.log(hi)
    rows = []
    for idx in ['^VIX3M','^VIX']:
        vol = daily(idx).at[END,'close']/100
        mu = carry-.5*vol**2
        for name,fn in [('scheduled closes',scheduled),('continuous',continuous)]:
            p = fn(a,b,vol,mu,160)
            np.testing.assert_allclose(p,fn(a,b,vol,mu,80),atol=2e-10,rtol=1e-9)
            assert p.min()>-1e-10 and np.allclose(p.sum(axis=1),1)
            clock = '1+60 cash closes' if fn==scheduled else '1+90 calendar days'
            if fn==scheduled:
                terminal = p[-1].copy()
            else:
                assert p[-1,2]<terminal[2]
            for leg,start,end,u,d,inside in [
                ('to_turn',END,TURN,*p[0]),('after_turn',TURN,EXP,p[1,0]-p[0,0],p[1,1]-p[0,1],p[1,2]),
                ('whole',END,EXP,*p[1])]:
                rows.append(dict(input=idx,monitoring=name,leg=leg,start=start,end=end,grid=clock,
                                 spot=spot,upper_px=spot*hi,lower_px=spot*lo,forward_proxy=f,
                                 carry_log_annual=carry,sigma=vol,upper_first=u,lower_first=d,
                                 no_hit_at_end=inside,
                                 already_resolved_at_start=1-p[0,2] if leg=='after_turn' else 0.))
    df = pd.DataFrame(rows)
    df.to_csv(C/'q1_model.csv',index=False,float_format='%.12g')
    print(df[df.leg=='whole'].to_string(index=False))


if __name__=='__main__':
    data = daily('^GSPC')
    px = data.at[END,'close']
    t = pd.read_csv(C/'t01_today.csv').query("mode=='C'").iloc[0]
    low = data.at[pd.Timestamp(t.low_date),'close']/px
    high = data.at[pd.Timestamp(t.H_date),'close']/px
    assert 0<low<1<high and np.isclose(px,t.close)
    actual(data,low,high)
    model(px,low,high)
