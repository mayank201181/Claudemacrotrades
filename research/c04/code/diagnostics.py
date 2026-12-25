"""Descriptive cross-checks and first-week signposts for the single current scan.

All historical dates are imported from scenarios.py. No ranking, fitting to
future moves, signal backtest or recalibration. Public outputs have derived
readings and chart keys. Source tapes, including credit series, stay private.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import json
import shutil
import numpy as np
import pandas as pd

from atlas import table
from paths import day
from scenarios import CASES, TITLES, collections
import chartbook


def date_index(a):
    return pd.DatetimeIndex(pd.to_datetime(a,format='mixed',utc=True)).tz_convert(None).normalize()


def known_daily(y):
    known='available_utc' if 'available_utc' in y else 'cut_utc'
    return date_index(y[known])


def next_federal_date(index):
    from pandas.tseries.holiday import USFederalHolidayCalendar
    holidays=USFederalHolidayCalendar().holidays(start=index.min()-pd.Timedelta(days=15),
                                                  end=index.max()+pd.Timedelta(days=15))
    result=np.busday_offset(index.to_numpy('datetime64[D]'),1,roll='backward',
                            holidays=holidays.to_numpy('datetime64[D]'))
    return pd.DatetimeIndex(result)


def get_source(w,asset):
    for which in ('core','wide'):
        p=w/which/'bars'/(asset+'.csv')
        if p.exists():
            a=pd.read_csv(p,parse_dates=['date'],float_precision='round_trip')
            a=a.dropna(subset=['date','close']).set_index('date').sort_index()
            a['known']=known_daily(a)
            assert a.index.is_unique
            return a
    return pd.DataFrame(columns=['close','known'],index=pd.DatetimeIndex([]))


def pct(x,h=1):
    return (x/x.shift(h)-1)*100


def usable(a,n):
    """A change or covariance cannot precede any input to the window."""
    if n==0 or a.is_monotonic_increasing:
        return a
    days=(a-pd.Timestamp(0)).dt.days
    return pd.to_datetime(days.rolling(n+1,min_periods=n+1).max(),unit='D')


def continuous(x,n,days=7):
    return x.index.to_series().diff().dt.days.rolling(n).max().le(days)


def dated(p):
    return pd.read_csv(p,parse_dates=['date']).set_index('date').close.dropna().sort_index()


def sign(x,y):
    dif=x-y
    tol=1.e-12*np.maximum(1,np.maximum(np.abs(x),np.abs(y)))
    return np.sign(dif).mask(abs(dif)<=tol,0)


def common(f,g):
    y=pd.concat([f.close.rename('f'),g.close.rename('g')],axis=1,join='inner')
    y['known']=pd.concat([f.known,g.known],axis=1,join='inner').max(axis=1,skipna=False)
    return y.dropna()


def spex(y):
    """C01's raw T(5,35,SMA) state. No trading orientation."""
    s=y.close
    fast,slow=s.rolling(5).mean(),s.rolling(35).mean()
    trend=sign(fast,slow).where(continuous(s,34,7))
    top=y.high.shift(1).rolling(5).max()
    bottom=y.low.shift(1).rolling(5).min()
    intact=sign(s,fast)*trend>=0
    flip=((trend>0)&(s<bottom))|((trend<0)&(s>top))
    state=np.select([intact,flip],[0,2],default=1)
    state=pd.Series(state,index=s.index).where(trend.abs().eq(1)&top.notna()&bottom.notna())
    return trend,state


class Panel:
    """Take the last published observation on or before the end of the US date."""
    def __init__(self,w,cutoff):
        self.w=w
        self.cutoff=cutoff
        self.sources={}
        self.index=self.tape('SPX').index
        self.values={}
        self.reference={}
        self.admission={}
        self.records=[]

    def tape(self,symbol):
        if symbol not in self.sources:
            self.sources[symbol]=get_source(self.w,symbol)
        return self.sources[symbol]

    def add(self,code,category,label,unit,v,known=None,days=3,source='',how='',ref=None):
        if code in self.values:
            raise ValueError(code)
        ix=self.index
        y=pd.DataFrame({'v':v.to_numpy(),'ref':v.index if ref is None else date_index(ref),
                        'known':v.index if known is None else date_index(known)})
        # Bounds operate by observation age. A late revision cannot roll the
        # effective reference date backwards.
        y=y.dropna(subset=['known','ref']).sort_values(['known','ref'],kind='stable')
        y=y.loc[(y.ref==y.ref.cummax())&(y.known>=y.ref)].drop_duplicates('known',keep='last')
        z=y.set_index('known',drop=False).reindex(ix,method='ffill')
        valid=(ix.to_series()-z.ref).dt.days.between(0,days)&z.v.notna()
        self.values[code]=z.v.where(valid)
        self.reference[code]=z.ref.where(valid)
        self.admission[code]=z.known.where(valid)
        self.records.append(dict(metric=code,block=category,title=label,unit=unit,source=source,
                 method=how,max_age_days=days,first_known=day(z.known[valid].min()) if valid.any() else '',
                 first_usable_spx=day(ix[valid][0]) if valid.any() else '',
                 reference=day(z.ref.iloc[-1]) if valid.iat[-1] else '',
                 available=day(z.known.iloc[-1]) if valid.iat[-1] else '',
                 value=self.values[code].iat[-1]))

    def markets(self):
        x=self.tape('SPX')
        s=x.close
        tr,mo=spex(x)
        f=s.rolling(5).mean()
        l=s.rolling(35).mean()
        for k,label,unit,v in [
            ('trend','SPX SMA5 vs SMA35','%',100*(f/l-1)),
            ('ma5','SPX vs SMA5','%',100*(s/f-1)),
            ('ma200','SPX vs SMA200','%',100*(s/s.rolling(200).mean()-1)),
            ('high252','SPX below one-year high','%',100*(s/s.rolling(252).max()-1)),
            ('m0down','Downtrend with M0','0/1',((tr<0)&(mo==0)).astype(float).where(mo.notna())),
            ('downbreak','Above prior five highs in a downtrend','0/1',((tr<0)&(mo==2)).astype(float).where(mo.notna())),
            ('mom5','SPX · five sessions','%',pct(s,5)),
            ('mom20','SPX · 20 sessions','%',pct(s,20)),
            ('mom5turn','SPX · five vs previous five','pp',pct(s,5).diff(5)),
            ('fivehigh','SPX vs prior five closing highs','%',100*(s/s.shift().rolling(5).max()-1)),
            ('fivelow','SPX vs prior five closing lows','%',100*(s/s.shift().rolling(5).min()-1))]:
            self.add(k,'Technicals',label,unit,v,x.known,source='SPX',how='Own closes. M states use reported highs and lows.')
        self.trend,self.momentum=tr,mo
        daily=np.log(s).diff()
        rv={k:daily.rolling(k).std()*np.sqrt(252)*100 for k in (21,63)}
        self.add('rv','Volatility','Realised · 21 sessions','vol',rv[21],x.known,source='SPX',how='Annualised sample SD of log changes')
        self.add('rvslope','Volatility','Realised · 21 less 63','vol',rv[21]-rv[63],x.known,source='SPX')
        self.add('rvpct','Volatility','Realised · five-year rank','pctile',rv[21].rolling(1260).rank(pct=True)*100,
                 x.known,source='SPX',how='Current included. The desk has its own observation clock and rank convention.')
        for symbol,h,code,cat,name,kind in [
            ('VIX',0,'vix','Volatility','VIX','vol'),('VIX',5,'vix5','Volatility','VIX · five-day change','vol'),
            ('DXY',5,'usd','Dollar','DXY · five-day change','%'),('DXY',21,'usd21','Dollar','DXY · 21 days','%'),
            ('AUDJPY',5,'aj','Dollar','AUDJPY · five days','%'),('EURUSD',5,'eur','Dollar','EURUSD · five days','%'),
            ('USDJPY',5,'uj','Dollar','USDJPY · five days','%'),('GBPUSD',5,'gbp','Dollar','GBPUSD · five days','%'),
            ('COPPER',20,'copper','Cycle','Copper · 20 days','%'),('BRENT',20,'brent','Cycle','Brent · 20 days','%'),
            ('US2Y',5,'two','Rates','US 2Y · five-day change','bp'),
            ('US10Y',5,'ten','Rates','US 10Y · five-day change','bp'),
            ('US2Y10Y',0,'curve','Rates','US 2s10s','bp'),
            ('US2Y10Y',20,'curve20','Rates','US 2s10s · 20-day change','bp')]:
            a=self.tape(symbol)
            v=a.close
            if h:
                v=(pct(v,h) if kind=='%' else v.diff(h)).where(continuous(v,h))
            self.add(code,cat,name,kind,v,usable(a.known,h),4,source=symbol,
                     how='Available close. Positive bp means a higher yield or steeper slope.')
        a=common(self.tape('VIX'),self.tape('VIX3M'))
        self.add('term','Volatility','VIX less VIX3M','vol',a.f-a.g,a.known,source='VIX / VIX3M',
                 how='Common reference date. Positive is inversion.')
        a=common(self.tape('VIX'),x)
        self.add('ivrv','Volatility','VIX less trailing RV21','vol',a.f-rv[21].reindex(a.index),a.known,
                 source='VIX / SPX',how='Same close date. Different measurement periods.')
        for sym,denom,k,cat,label in [
          ('NDX','SPX','ndx','Leadership','Nasdaq 100'),('SOX','SPX','sox','Leadership','Semiconductors'),
          ('BKX','SPX','banks','Leadership','Banks'),('RUT','SPX','rut','Leadership','Russell 2000'),
          ('SPXEW','SPX','ew','Leadership','Equal weight'),('XLU','SPX','xlu','Leadership','Utilities ETF'),
          ('EEM','SPX','em','Leadership','EM ETF'),('HYG','LQD','credit','Credit','HYG / LQD'),
          ('XLK','XLU','tech','Leadership','Technology / utilities')]:
            y=common(self.tape(sym),self.tape(denom))
            z=y.f/y.g
            for win in (5,20):
                self.add(k+str(win),cat,label+(' vs SPX' if denom=='SPX' else '')+f' · {win} days','%',
                         pct(z,win).where(continuous(z,win)),y.known,3,source=sym+' / '+denom,
                         how='Price ratio on common closes. ETF distributions, duration and mix can affect it.')
        self.correlation()
        self.breadth()

    def correlation(self):
        for sym,tag in [('NDX','ndx'),('DXY','usd'),('US10Y','ten'),('COPPER','cu')]:
            y=common(self.tape('SPX'),self.tape(sym))
            u=pct(y.f)
            z=y.g.diff() if tag=='ten' else pct(y.g)
            for n in (20,60,252):
                c=u.rolling(n).corr(z).where(continuous(y.f,n))
                self.add('rho'+tag+str(n),'Correlations',f'SPX vs {sym} · {n} days','ρ',c,usable(y.known,n),4,source='SPX / '+sym,
                    how='Pearson on changes between shared closes. Rates in bp. Calendar differences can affect the desk comparison.')
        y=common(self.tape('DXY'),self.tape('US2Y'))
        u=pct(y.f)
        z=y.g.diff()
        beta=(u.rolling(120).cov(z)/z.rolling(120).var()).shift(21)
        residual=(pct(y.f,21)-beta*y.g.diff(21)).where(continuous(y.f,141))
        self.add('usdres','Dollar','DXY beyond move in US 2Y · 21 days','pp',residual,usable(y.known,141),4,source='DXY / US2Y',
                 how='Subtract US 2Y change times prior 120-session covariance slope ending before these 21 sessions. No intercept.')
        y=common(self.tape('USDJPY'),self.tape('US2Y'))
        jp=self.tape('JP2Y')
        y=y.join(jp[['close','known']].rename(columns=dict(known='jp')),how='inner').dropna()
        y['known']=y[['known','jp']].max(axis=1)
        diff=y.g-y.close
        beta=(pct(y.f).rolling(120).cov(diff.diff())/diff.diff().rolling(120).var()).shift(21)
        residual=(pct(y.f,21)-beta*diff.diff(21)).where(continuous(y.f,141,14))
        self.add('ujres','Dollar','USDJPY beyond US–Japan 2Y · 21 days','pp',residual,usable(y.known,141),6,source='USDJPY / US2Y / JP2Y',
                 how='Prior 120 shared changes ending before these 21. A separate diagnostic from the published fit.')

    def breadth(self):
        names=['SPX','NDX','SX5E','DAX','N225','HSI','TAIEX','KOSPI','ASX200']
        series={}
        for sym in names:
            y=self.tape(sym)
            s=y.close
            ma=s.rolling(5).mean()
            slow=s.rolling(35).mean()
            d=pd.DataFrame({'short':s>ma,'trend':ma>slow,'d':s.index},index=y.index)
            d=d.loc[slow.notna()&continuous(s,34)].reindex(self.index,method='ffill')
            mask=(self.index.to_series()-d.d).dt.days.between(0,3)
            series[sym]=d[['short','trend']].astype(float).where(mask)
        for k,label in [('short','above SMA5'),('trend','SMA5 above SMA35')]:
            b=pd.concat([series[name][k] for name in names],axis=1).sum(axis=1,min_count=len(names))
            self.add('breadth'+k,'Technicals','Nine markets · '+label,'of 9',b,source=', '.join(names),
                     how='Nine native histories, at most three calendar days old. Missing any market suppresses the reading.')

    def slower(self):
        w=self.w
        a=pd.read_csv(w/'history_cftc/tff.csv',parse_dates=['report_date'])
        for symbol in ['SPX','NDX','DXY','EUR','JPY']:
            g=a.loc[(a.asset==symbol)&a.full_3y].sort_values('report_date').set_index('report_date')
            self.add('tff'+symbol,'Positioning',symbol+' · leveraged funds','pctile',g.pct_3y,g.known_utc,14,
                     source='CFTC TFF',how='Futures only. Net position in the last 156 weekly reports. Full spans only.')
        a=pd.read_csv(w/'desk_history/ledger.csv',parse_dates=['observed','date'])
        for k,name in [('VIX','VIX'),('SPX','SPX'),('NDX','NDX'),('UST2','US 2Y'),('UST10','US 10Y'),('WTI','WTI'),
                       ('COPPER','Copper'),('GOLD','Gold')]:
            code='COT_'+k+'_PCT'
            g=a[a.code==code].set_index('observed').sort_index()
            kind='managed money' if k in ['WTI','COPPER','GOLD'] else 'non-commercial'
            self.add('cot'+k,'Positioning',name+' · '+kind,'pctile',g.close,g.date,14,source=code,
                     how='Contract net long. Bond futures point opposite to yields. See flow_sources.csv.')
        for k,sym,how in [('BROKER_CREDIT','Broker receivables','q'),('ETF_US_EQ','US equity ETF assets','q'),
                          ('MF_US_EQ','US equity mutual fund assets','q'),('MMF_FLOW','Money market fund assets','q'),
                          ('ROW_US_EQ','Foreign US equity buying','q'),('ROW_US_TSY','Foreign Treasury buying','q'),
                          ('JP_EQ_FLOW','Foreign purchases of Japan shares','w'),('JP_BOND_FLOW','Japan bond flows','w'),
                          ('IN_PORTF_OUT','India portfolio outflow','q'),('KR_PORTF_OUT','Korea portfolio outflow','q')]:
            g=a.loc[a.code.eq(k)].sort_values('date').set_index('observed')
            # Scaling against the series' own recent levels limits changes
            # in flow sizes from portfolio growth and nominal GDP drift.
            n=20 if how=='q' else 156
            v=g.close.rolling(n).rank(pct=True)*100
            self.add(k,'Flows',sym,'pctile',v,g.date,235 if how=='q' else 21,
                     source=k,how=f'Latest reported flow among {n} observations. Rolling average-tie percentile, current included.')
        for k,label,units in [('US_REAL_POLICY','US real policy proxy','pp'),('US_DEBT_SERVICE','US debt service','% income')]:
            g=a[a.code==k].sort_values('date').set_index('observed')
            self.add(k,'Countries',label,units,g.close,g.date,110 if k=='US_REAL_POLICY' else 310,source=k,how='Revised. See flow_sources.csv.')
        for code,title,unit in [('growth_us','US CLI change · 3m','pts'),('growth_global','G7 CLI change · 3m','pts'),
                               ('unemp_gap','US jobless gap','pp'),('ip','US industrial output YoY','%'),('cpi_yoy','US CPI YoY','%')]:
            t=pd.read_csv(w/'core/macro'/(code+'.csv'),parse_dates=['reference'])
            t=t.set_index('reference').sort_index()
            self.add(code,'Countries',title,unit,t.value,t.available_utc,125,source='C01 / '+code,
                     how='OECD first edition, subject to C01 publication clock.')
        for k,title in [('GZ_SPREAD','GZ corporate spread'),('EBP','Excess bond premium')]:
            v=dated(w/'history/macro_extra'/(k+'.csv'))
            v.index=v.index+pd.offsets.MonthEnd(0)
            # Avoid assigning a revised month to the observation month.
            known=v.index+pd.Timedelta(days=15)
            # The source explicitly timestamps its last release.
            z=pd.read_csv(w/'history/macro_extra/metadata.csv').set_index('asset')
            if len(v) and k in z.index and pd.notna(z.at[k,'source_updated_utc']):
                upd=date_index([z.at[k,'source_updated_utc']])[0]
                if v.index[-1]<=upd<=self.cutoff.tz_convert(None):
                    known=known[:-1].append(pd.DatetimeIndex([upd]))
            self.add(k,'Credit',title,'bp',v,known,75,source=k,how='Revised monthly. Fifteen-day lag, latest observed release where present.')
            self.add(k+'3','Credit',title+' · change in 3m','bp',v.diff(3),known,75,source=k,
                     how='Revised monthly. Fifteen-day lag, latest observed release where present.')
        for code,name in [('AA_CP_BILL_3M','AA financial paper less bill'),('EFFR_IORB','EFFR less IORB'),
                          ('SOFR_IORB','SOFR less IORB')]:
            v=dated(w/'funding/daily'/(code+'.csv'))
            # Public daily figures. Reference-day comparisons use an
            # next-federal-business-day lag, not a real-time receipt.
            for change in (0,5):
                self.add(code+('5' if change else ''),'Funding',name+(' · five prints' if change else ''),'bp',
                         v.diff(change) if change else v,next_federal_date(v.index),7,source=code,
                         how='Revised history. Next US federal business day. Five available prints can span more than one week.')

    def data(self):
        self.markets()
        self.slower()
        self.frame=pd.DataFrame(self.values,index=self.index).replace([np.inf,-np.inf],np.nan)
        self.meta=pd.DataFrame(self.records).set_index('metric')
        self.ref=pd.DataFrame(self.reference,index=self.index)
        self.known=pd.DataFrame(self.admission,index=self.index)
        assert self.index.is_unique
        for j in self.frame:
            v=self.frame[j].notna()
            assert self.ref[j].loc[v].le(self.known[j].loc[v]).all()
            assert self.known[j].loc[v].le(self.index[v]).all()
        return self


def select(y):
    groups={key:y.loc[mask] for key,_,mask in collections(y)}
    groups.update({k:y[y.lens.eq(k)] for k in ('DROP','SHOCK','BOTH') if y.lens.eq(k).any()})
    return {k:g.sort_values('match') for k,g in groups.items() if len(g)}


def basic(g,v):
    c=g.scenario
    all_data=[v[c.eq(key)].dropna() for key in CASES]
    all_data.append(v[c.ne('Rebound')].dropna())
    rec={}
    for name,z in zip(('r','c','w','fall'),all_data):
        rec['n_'+name]=len(z)
        vals=np.percentile(z,[25,50,75]) if len(z) else [np.nan]*3
        for stat,val in zip(['lo','med','hi'],vals):
            rec[stat+'_'+name]=val
    return rec


def describe(v,r):
    if pd.isna(v):
        return 'Missing',''
    if min(r['n_r'],r['n_fall'])<3:
        return 'Thin',''
    a,b=r['med_r'],r['med_fall']
    def side(k):
        return r['lo_'+k]<=v<=r['hi_'+k]
    overlap=('Both' if side('r') and side('fall') else
             ('Rebound' if side('r') else ('Falling' if side('fall') else 'Neither')))
    if abs(abs(v-a)-abs(v-b))<1.e-9:
        return 'Tied',overlap
    return ('Rebound' if abs(v-a)<abs(v-b) else 'Falling'),overlap


def context(p,groups):
    rows=[]
    for key,g in groups.items():
        g=g.set_index('session')
        t=p.frame.iloc[g.index].set_axis(g.index)
        for metric,m in p.meta.iterrows():
            z=basic(g,t[metric])
            near,iqr=describe(m.value,z)
            rows.append(dict(sample=key,metric=metric,block=m.block,name=m.title,unit=m.unit,
                             current=m.value,reference=m.reference,nearer=near,inside_iqr=iqr,**z))
    return pd.DataFrame(rows)


def state_rows(p,groups):
    records=[]
    for label,g in groups.items():
        d=g.set_index('session')
        tr=p.trend.iloc[d.index].set_axis(d.index)
        mo=p.momentum.iloc[d.index].set_axis(d.index)
        for trend in (-1,1):
            for state in (0,1,2):
                use=(tr==trend)&(mo==state)
                v=d[use]
                records.append(dict(sample=label,trend='Up' if trend==1 else 'Down',state='M'+str(state),
                       current=p.trend.iat[-1]==trend and p.momentum.iat[-1]==state,n=len(v),
                       rebound=v.scenario.eq('Rebound').sum(),continued=v.scenario.eq('Continue').sum(),
                       worse=v.scenario.eq('Worse').sum(),median5=v.next_5.median(),median=v.final.median(),
                       examples=' '.join(v.figure)))
    return pd.DataFrame(records)


# Fixed, intelligible directions. Missing underlying observations never count as "no".
OBS=(1,3,5,10)
PAIRS={
    'sox':'SOX beats SPX','banks':'Banks beat SPX','ndx':'Nasdaq beats SPX','ew':'Equal weight beats SPX',
    'rut':'Russell beats SPX','em':'EM ETF beats SPX','credit':'HYG beats LQD',
    'tech':'Tech beats utilities','usd':'DXY lower','aj':'AUDJPY higher','vix':'VIX lower',
    'term':'VIX spread narrows','breadthshort':'More indexes above SMA5',
    'two':'US 2Y yield higher','ten':'US 10Y yield higher','cp':'AA paper gap narrows',
    'copper':'Copper higher','vixcurve':'VIX below VIX3M','curve':'US 2s10s steeper'}
PAIRED=['sox','banks','ndx','ew','rut','em','credit','tech']
STATE_LABELS={
    'up':'SPX higher','reclaim':'Above SMA5','breakout':'Above highest of five closes ending at match',
    'low':'Holds lowest of five closes ending at match','ma5rise':'SMA5 rising on last day',
    'both':'SPX higher and VIX lower','leaders':'Banks and semis beat SPX',
    'div':'Equal weight and banks beat SPX','fin':'VIX lower and HYG beats LQD',
    'heal':'Above SMA5 and VIX lower','flat':'Above SMA5 and VIX below VIX3M',
    'carry':'DXY lower and AUDJPY higher','ratesusd':'DXY higher and 10Y yield lower',
    'higherlow':'Above first follow-up close'}
CONCEPTS={'spx':('S&P 500','%'),'sox':('Semis relative to SPX','%'),
    'banks':('Banks relative to SPX','%'),'ndx':('Nasdaq relative to SPX','%'),
    'ew':('Equal weight relative to SPX','%'),'rut':('Russell relative to SPX','%'),
    'em':('EM ETF relative to SPX','%'),'credit':('HYG relative to LQD','%'),
    'tech':('Tech relative to utilities','%'),'usd':('DXY','%'),'aj':('AUDJPY','%'),
    'vix':('VIX','vol points'),'term':('VIX less VIX3M','vol points'),
    'breadthshort':('Index count above SMA5','of 9'),'two':('US 2Y','bp'),
    'ten':('US 10Y','bp'),'cp':('AA paper less bill','bp'),'copper':('Copper','%'),
    'curve':('US 2s10s','bp')}
WATCH=tuple(CONCEPTS)


def watch_series(p):
    """End-of-date observations aligned to SPX, including release delays."""
    pairs={'sox':('SOX','SPX'),'banks':('BKX','SPX'),'ndx':('NDX','SPX'),
           'ew':('SPXEW','SPX'),'rut':('RUT','SPX'),'em':('EEM','SPX'),
           'credit':('HYG','LQD'),'tech':('XLK','XLU')}
    plain={'spx':'SPX','usd':'DXY','aj':'AUDJPY','copper':'COPPER','two':'US2Y','ten':'US10Y'}
    raw={}
    refs={}
    for key in WATCH:
        if key in pairs:
            y=common(*[p.tape(a) for a in pairs[key]])
            a=pd.DataFrame({'v':y.f/y.g,'known':y.known},index=y.index)
        elif key in plain:
            y=p.tape(plain[key])
            a=pd.DataFrame({'v':y.close,'known':y.known},index=y.index)
        else:
            col='AA_CP_BILL_3M' if key=='cp' else key
            raw[key]=p.frame[col]
            refs[key]=p.ref[col]
            continue
        a['date']=a.index
        a=a.dropna().reset_index(drop=True).sort_values(['known','date'])
        a=a[a.date.eq(a.date.cummax())].drop_duplicates('known',keep='last')
        a=a.set_index('known').reindex(p.index,method='ffill')
        valid=(p.index.to_series()-a.date).dt.days.between(0,4 if key in ('two','ten') else 3)
        raw[key]=a.v.where(valid)
        refs[key]=a.date.where(valid)
    return pd.DataFrame(raw),pd.DataFrame(refs)


def again(test,mask):
    return np.where(mask,np.asarray(test,dtype=float),np.nan)


def joint(a,b):
    return a*b  # Unknown if either constituent is missing.


def early(p,y,raw,refs,h):
    # One copy per SPX date. A group membership is attached after calculation.
    y=y.sort_values('match').drop_duplicates('match').set_index('session')
    i=y.index.to_numpy()
    s=raw.spx.to_numpy()
    q=raw.to_numpy()
    dates=refs.to_numpy()
    unit_pct=np.array([CONCEPTS[col][1]=='%' for col in raw.columns])
    l,p0,h0=[z.to_numpy()[i] for z in [raw.spx.rolling(5).min(),raw.spx,raw.spx.rolling(5).max()]]
    rows=[]
    for k in OBS:
        j=i+k
        s1=s[j]
        v0,v1=q[i],q[j]
        ok=(dates[j]>dates[i]) & np.isfinite(v0)&np.isfinite(v1)
        with np.errstate(invalid='ignore',divide='ignore'):
            delta=np.where(unit_pct,(v1/v0-1)*100,v1-v0)
        z=pd.DataFrame(np.where(ok,delta,np.nan),columns=raw.columns,index=i)
        view={c:again(z[c].lt(0) if c in ('vix','term','usd','cp') else z[c].gt(0),z[c].notna())
              for c in PAIRS if c!='vixcurve'}
        view['vixcurve']=again(raw.term.to_numpy()[j]<0,z.term.notna())
        view['up']=(s1>p0).astype(float)
        view['reclaim']=(p.frame.ma5.to_numpy()[j]>0).astype(float)
        view['breakout']=(s1>h0).astype(float)
        view['low']=(raw.spx.rolling(k).min().to_numpy()[j]>=l).astype(float)
        view['ma5rise']=(s1>s[j-5]).astype(float)
        view['higherlow']=((s1>s[i+1]).astype(float) if k>1 else np.full(len(i),np.nan))
        for name,a,b in [('both','up','vix'),('leaders','banks','sox'),('div','ew','banks'),
                         ('fin','vix','credit'),('heal','reclaim','vix'),('flat','reclaim','vixcurve'),('carry','usd','aj')]:
            view[name]=joint(view[a],view[b])
        view['ratesusd']=again(z.usd.gt(0)&z.ten.lt(0),z.usd.notna()&z.ten.notna())
        d=pd.DataFrame(view,index=i)
        d['through']=p.index[j].strftime('%Y-%m-%d')
        d['spx_first']=100*(s1/p0-1)
        d['after']=100*(s[i+h]/s1-1)
        d['day']=k
        for c in z:
            d['move_'+c]=z[c]
        for c in ['match','scenario','figure']:
            d[c]=y[c]
        rows.append(d)
    return pd.concat(rows)


def classify(a):
    """Reduce finite binary flags without refitting the sample at each sign."""
    v=a[['after','spx_first']].to_numpy()
    out=[]
    for metric,label in (PAIRS|STATE_LABELS).items():
        b=a[metric].to_numpy()
        m=~np.isnan(b)
        rec=dict(flag=metric,condition=label,n=int(m.sum()),missing=int((~m).sum()))
        for name,mask in [('yes',b==1),('no',b==0)]:
            u=v[mask]
            rec[name]=len(u)
            rec['median_'+name]=float(np.median(u[:,0])) if len(u) else np.nan
            rec['up_'+name]=int((u[:,0]>0).sum())
            rec['first_'+name]=float(np.median(u[:,1])) if len(u) else np.nan
        for name,outcome in zip(['r','c','w','fall'],[*CASES,None]):
            flag=a.scenario.ne('Rebound') if outcome is None else a.scenario.eq(outcome)
            rec['yes_'+name]=int((flag&(b==1)).sum())
            rec['n_'+name]=int((flag&m).sum())
        out.append(rec)
    return out


def analyse_early(steps,groups):
    q=[]
    r=[]
    for group,g in groups.items():
        for k in OBS:
            a=steps.loc[steps.day.eq(k)].loc[g.session]
            assert len(a)==len(g)
            splits={'All':a}
            if k==5:
                splits.update(dict(Positive=a.loc[a.spx_first>0],Nonpositive=a.loc[a.spx_first<=0]))
            for name,b in splits.items():
                for d in classify(b):
                    q.append(dict(sample=group,day=k,initial_spx=name,**d))
            for metric,(label,unit) in CONCEPTS.items():
                z=basic(a,a['move_'+metric])
                r.append(dict(sample=group,day=k,metric=metric,name=label,unit=unit,**z))
    return pd.DataFrame(q),pd.DataFrame(r)


def line_of(raw,ix,i,code,h,tag,comment):
    # The x axis is elapsed time from the US session carrying the reading.
    # Release lags are retained. Gaps in a diagnostic do not create fictitious prints.
    current=i==len(raw)-1
    start=max(i-60,0)
    vals=raw[start:min(i+h+1,len(raw))]
    valid=np.flatnonzero(np.isfinite(vals))
    if not len(valid) or not np.isfinite(raw[i]) or (not current and start+valid[-1]<=i):
        return
    start+=valid[0]
    end=min(i+h+1,len(raw))
    while end>i and not np.isfinite(raw[end-1]):
        end-=1
    if start>i-5:
        return
    y=raw[start:end]-raw[i]
    if CONCEPTS[code][1]=='%':
        if raw[i]<=0:
            return
        y=y*100/raw[i]
    x=(ix[start:end]-ix[i]).days.to_numpy()/(365.2425/12)
    return chartbook.curve(tag,ix[start:end],y,i-start,x=x,note=comment)


def draw(watch,rows,h,out):
    pages=[]
    links={}
    snapshots=[]
    page_of={}
    report=out/'diagnostic_paths.html'
    for code in WATCH:
        name,unit=CONCEPTS[code]
        raw=watch[code].to_numpy()
        ix=watch.index
        now=line_of(raw,ix,len(raw)-1,code,h,'Current','End of the US comparison date')
        if not now:
            continue
        for case in CASES:
            z=rows[rows.scenario.eq(case)].sort_values('match',ascending=False)
            items=[]
            for t in z.itertuples():
                line=line_of(raw,ix,t.session,code,h,t.lens,t.name+' · '+TITLES[case])
                if line:
                    items.append((t.match,line))
            for j in range(0,len(items),5):
                batch=items[j:j+5]
                key=f'{code}-{case}-{1+j//5}'
                for date,_line in batch:
                    links[code,date]=report.name+'#'+key
                page_of.setdefault(code,report.name+'#'+key)
                page=chartbook.page(key,name,TITLES[case]+f' in SPX at +{h} sessions. Shown by date of availability.',
                    'Change from match ('+unit+')',now,[l for _,l in batch],category='Cross-check · '+code.upper(),
                    clock='Months from comparison',
                    foot='End of US date. Each line uses the last eligible reading. A flat stretch can reflect a lag or a holiday.')
                pages.append(page)
                if j==0 and code in ('term','credit','cp','usd','breadthshort') and case in ('Rebound','Worse'):
                    png='diagnostic_charts/'+key+'.png'
                    chartbook.png(page,out/png)
                    snapshots.append((code,case,png))
    chartbook.save_book(report,'Cross-market diagnostics · paths by SPX outcome',pages=pages)
    chartbook.write_index(out/'diagnostic_charts.csv',pages,report.name)
    return links,page_of,snapshots


def ratio(a,b):
    return f'{int(a)}/{int(b)}' if b else '—'


def num(v,dp=2):
    return '—' if pd.isna(v) else f'{v:+.{dp}f}'.replace('-','−')


def disp(v,dp=2):
    return '—' if pd.isna(v) else f'{v:.{dp}f}'.replace('-','−')


def times(d):
    return int(d) if np.isfinite(d) else '—'


def md_table(v):
    return f'{disp(v.med_r)} ({v.n_r}) | {disp(v.med_fall)} ({v.n_fall})'


def dd(v):
    return f'{v.nearer} | {v.inside_iqr or "—"}'


def keyset(groups):
    # No loss comparison on a rising tape. Keep the same group as the
    # companion markets, with a distinct set for the wider sensitivity.
    return 'BOTH' if 'BOTH' in groups else 'CORE'


def short_state(p):
    tr=p.trend.iat[-1]
    mo=p.momentum.iat[-1]
    if not np.isfinite(tr) or not np.isfinite(mo) or tr==0:
        return 'unassigned'
    return ('Up' if tr==1 else 'Down')+' M'+str(int(mo))


def overview(out,p,groups,cx,states,clock):
    key=keyset(groups)
    focus={'BOTH':'both loss cutoffs','CORE':'the five reference comparisons'}[key]
    a=cx[cx['sample']==key].set_index('metric')
    b=cx[cx['sample']=='EXTENDED'].set_index('metric')
    st=short_state(p)
    h=clock['sessions']
    lines=['# Which past episodes shared the current readings?', '',
       f'**SPX at {clock["spx_close"]} · {st}.** Index vs its five-session mean was '
       f'{num(a.loc["ma5","current"])}%. The fast mean sat {num(a.loc["trend","current"])}% from the 35-session mean. '
       f'{disp(a.loc["breadthshort","current"],0)} of nine equity markets were above their own five-session mean. '
       'The [desk branch](desk_state.md) uses a separate trend calculation.', '',
       f'**Two ways to compare.** The first set uses {focus} ({len(groups[key])} dates). '
       f'The wider selection starts afresh from {len(groups["EXTENDED"])} chart, macro and event dates. '
       f'In each set, compare the readings on days when SPX subsequently ended flat or higher after {h} sessions '
       'with readings before all negative endings. The rows use only available values. '
       'Read the counts before drawing any parallel.', '',
       '[Initial readings](diagnostic_now.csv) · [Every split including severe declines](diagnostic_summary.csv) · '
       '[Dated inputs by match](diagnostic_matches.csv.gz) · [First week](early.md) · [Overlay index](diagnostic_charts.csv)', '',
       '## A58 trend and momentum', '',
       'The historical comparison uses [C01’s definition](https://github.com/mayank201181/Claudemacrotrades/blob/'
       'c6cfd84df28b3c2a50497035727c343dff599985/research/c01/definitions.md). '
       'T is the direction of SMA5 minus SMA35. M0 means the close stayed on the trend side of SMA5. M2 means an opposing '
       'close broke the previous five-session high or low. M1 is the remaining countertrend case. Missing extremes leave the state blank. '
       'The current TL1 count and this reconstruction use different universes. [State counts](technical_states.csv).','',
       '|Same state today|Matches|Flat/up|Down|Much worse|Median +5|Median end|',
       '|---|---:|---:|---:|---:|---:|---:|']
    for t in states.loc[states.current].itertuples():
        lines.append(f'|{t.sample}|{t.n}|{t.rebound}|{t.continued}|{t.worse}|{num(t.median5)}%|{num(t.median)}%|'.replace('—%','—'))
    lines+=['','## Comparing the readings','',
            'Each row shows today, the two historical medians with sample counts, and the closer median. “Inside” records which '
            'middle 50% ranges contain today. **Both** means the ranges overlap here. **Neither** means today is unusual or between '
            'them. **Thin** means fewer than three histories on either side. The final column repeats the distance comparison '
            'for the wider sample. A near tie can still label a row. These readings share markets and dates. Do not tally them as votes.','']
    for block,f in a.groupby('block',sort=False):
        lines+=['### '+block,'',
         '|Measure|Now|Reference|Flat/up (n)|Falling (n)|Nearer|Inside|Wider nearer|',
         '|---|---:|---|---:|---:|---|---|---|']
        for k,v in f.iterrows():
            lines.append(f'|{v["name"]} ({v.unit})|{disp(v.current)}|{v.reference or "—"}|{md_table(v)}|{dd(v)}|{b.at[k,"nearer"]}|')
        lines.append('')
    lines+=['## What can be compared','',
       '- **Information clock.** This section uses end-of-day information across markets. It permits the New York FX close and later US rate prints. '
       'It cannot explain an intraday move. Market returns use paired closes, without substituting missing FX hours. The [change histories](companions.md) '
       'use transaction dates to track subsequent price changes. These diagnostics use publication dates where available.',
       '- **Positioning.** [Leveraged funds](cftc.md) and legacy non-commercial positions are different investor groups. Weekly TFF ranks require 156 reports. '
       'The TFF futures-only series stops before the new release cadence. A historical weekly comparison expires after 14 days. '
       'The [public desk screen](desk_state.md) can be newer.',
       '- **Flows.** [Metadata, lags and sources](flow_sources.csv). The Financial Accounts figures are quarterly transactions, measured relative to the latest '
       '20 quarters. The weekly Japan figures use 156 observations. Older quarterly releases, country balances and Japanese flows can reflect later revisions. '
       'The Korea and India portfolio balances include debt. The Taiwan and India daily snapshots do not have a comparable history here.',
       '- **Rates and credit.** A rise in Treasury yields has a positive sign. USDJPY beyond US–Japan 2Y is a separate comparison against pre-period sensitivity. '
       'HYG/LQD includes duration, ETF distributions and credit. GZ and EBP are revised measures. CP versus bills [includes bill effects](funding.md). '
       'OAS source restrictions are described in the [credit notes](../credit_notes.md).',
       '- **Macro and correlation.** The C01 edition clocks can lag the current month. The [macro state](../phase3/macro_state.md) displays an alternative allowing '
       'revisions. Here, correlation uses changes between shared observation dates. The desk tests adjacency separately. The two calculations need not match.',
       '- **Coverage.** Current observation and eligibility dates, usable history and expiry conventions appear in [the dated input ledger](diagnostic_now.csv). '
       'The [branch inventory](desk_coverage.csv) records how much older evidence survives in each public branch.','']
    (out/'diagnostics.md').write_text('\n'.join(lines))


def after_text(v):
    return '—' if pd.isna(v) else num(v)+'%'


def highlights(q,sample,day=5,first='All'):
    return q[q['sample'].eq(sample)&q.day.eq(day)&q.initial_spx.eq(first)].set_index('flag')


def seq(r):
    return (f'{ratio(r.yes_r,r.n_r)}|{ratio(r.yes_c,r.n_c)}|{ratio(r.yes_w,r.n_w)}|'
            f'{after_text(r.median_yes)} · {ratio(r.up_yes,r.yes)}|{after_text(r.median_no)} · {ratio(r.up_no,r.no)}')


def early_report(out,groups,q,r,clock,links):
    s=keyset(groups)
    base=highlights(q,s)
    wide=highlights(q,'EXTENDED')
    home=base.loc['reclaim']
    other=wide.loc['reclaim']
    h=clock['sessions']
    L=['# What changed first?', '',
       f'**At the fifth close, compare SPX with its five-day mean.** In {s}, '
       f'{ratio(home.yes_r,home.n_r)} eventual rebounds and {ratio(home.yes_fall,home.n_fall)} negative endings '
       f'were above that mean. The median **remaining** SPX change was {after_text(home.median_yes)} above it '
       f'and {after_text(home.median_no)} otherwise. In the wider comparison the pair was '
       f'{after_text(other.median_yes)} and {after_text(other.median_no)}. The first five sessions end on {clock["first_five"]}.',
       '',f'The comparison ends after {h} US sessions on {clock["through"]}. A move during the first week contributes '
       'mechanically to the total. Late releases and the FX close can follow the same day’s SPX close. '
       'The comparison is descriptive and cannot establish an executable entry. The two columns on the right start again from the close on the indicated day. '
       'They report median remaining change and the number of strictly positive remaining moves. The three preceding '
       'columns count how often the condition appeared within each final outcome. A denominator of zero is blank.','',
       '[Dated overlays](diagnostic_paths.html) · [Chart keys](diagnostic_charts.csv) · [All conditions](early_conditions.csv) · '
       '[Levels of change](early_moves.csv) · [Observations and SPX charts](early_by_date.csv.gz) · '
       '[Pre-match context](diagnostics.md)','',
       '## Days 1, 3, 5 and 10','',
       'SPX above SMA5 uses the moving mean at that close. “Holds” requires every close so far to be at least '
       'the lowest of the five closes ending at the match. Positive relative performance uses the change in the price ratio. '
       'VIX spread narrowing means a fall in VIX minus VIX3M. Each group reuses some of the same episodes.','']
    for key in dict.fromkeys([s,'EXTENDED']):
        L += ['### '+key,'',
            '|Day|Condition|Flat/up|Down|Much worse|After yes · up|After no · up|',
            '|---:|---|---:|---:|---:|---:|---:|']
        for j in OBS:
            for f,row in highlights(q,key,j).loc[['up','reclaim','low','vix','cp','credit','carry']].iterrows():
                L.append(f'|{j}|{row.condition}|{seq(row)}|')
        L.append('')
    L+=['## Does the relationship survive a rising first week?', '',
        'These rows discard episodes where SPX was flat or lower at day five. They help identify readings that simply '
        'repeat the equity move. Splitting this far can leave only a handful on one side.','',
        '|Sample|Condition|Yes|Remaining|No|Remaining|',
        '|---|---|---:|---:|---:|---:|']
    for key in dict.fromkeys([s,'EXTENDED']):
        for f,row in highlights(q,key,5,'Positive').loc[['reclaim','low','vix','cp','credit','carry','sox']].iterrows():
            L.append(f'|{key}|{row.condition}|{row.yes}|{after_text(row.median_yes)}|{row.no}|{after_text(row.median_no)}|')
    L+=['','## First five sessions by eventual outcome','',
        'For each market, the link opens the first page of its overlays. Values are median changes with the number of '
        'usable dates in parentheses. “Of 9” measures the change in the number of indexes above SMA5.','',
        '|Series|Sample|Flat/up|Down|Much worse|','|---|---|---:|---:|---:|']
    for metric,(title,unit) in CONCEPTS.items():
        label=(f'[{title}]({links[metric]})' if metric in links else title)+f' ({unit})'
        for key in dict.fromkeys([s,'EXTENDED']):
            t=r[(r['sample']==key)&(r.day==5)&(r.metric==metric)].iloc[0]
            L.append(f'|{label}|{key}|'+
                   '|'.join(num(t['med_'+k])+' ('+str(t['n_'+k])+')' if t['n_'+k] else '—' for k in ('r','c','w'))+'|')
    L+=['','## How to read the differences','',
        '- These are descriptive splits selected for interpretation. Small changes in the episode list or measurement time can reverse the comparison. '
        'Any high or low inside the forward period plays no role in the initial choice of dates.',
        '- First follow-up close means day one. “SMA5 rising” compares the average against its previous value. At day five this condition '
        'is algebraically identical to SPX ending the week higher. The two must not be counted twice.',
        '- Only a fresh reference date supports a measured change. The cross-market book uses the last eligible observation on each US day, '
        'so a flat line can reflect a holiday or release lag. The days before the match run up to 60 US sessions. '
        'The [companion book](companions.md) uses local transaction dates, including different calendars.',
        '- Joint conditions need both inputs. A “no” means at least one observed component failed. Day-five subgroups '
        'split on a strictly positive or nonpositive SPX move. The initial state should never be inferred from these later observations.','']
    (out/'early.md').write_text('\n'.join(L))


def packed(y,path):
    import gzip
    b=y.to_csv(index=False,lineterminator='\n',float_format='%.12g').encode()
    path.write_bytes(gzip.compress(b,mtime=0))


def build(work,output,cutoff):
    clock=json.loads((output/'clock.json').read_text())
    p=Panel(work,cutoff).data()
    assert clock['spx_close']==day(p.index[-1])
    h=clock['sessions']
    y=pd.read_csv(output/'scenarios.csv')
    groups=select(y)
    union=pd.concat(list(groups.values())).drop_duplicates('match').sort_values('match')
    ctx=context(p,groups)
    states=state_rows(p,groups)
    raw,refs=watch_series(p)
    steps=early(p,union,raw,refs,h)
    q,r=analyse_early(steps,groups)
    links,pages,imgs=draw(raw,union,h,output)
    rows=[]
    for t in union.itertuples():
        g=' '.join(k for k,a in groups.items() if t.match in set(a.match))
        stage='Unassigned'
        if np.isfinite(p.momentum.iat[t.session]):
            stage=('Up' if p.trend.iat[t.session]>0 else 'Down')+' M'+str(int(p.momentum.iat[t.session]))
        for code,v,ref,known in zip(p.frame,p.frame.iloc[t.session],p.ref.iloc[t.session],p.known.iloc[t.session]):
            rows.append(dict(match=t.match,samples=g,scenario=t.scenario,technical_state=stage,metric=code,value=v,
                 reference=day(ref) if pd.notna(ref) else '',available=day(known) if pd.notna(known) else '',spx=t.figure))
    for k in WATCH:
        steps['path_'+k]=steps.match.map(lambda d:links.get((k,d),''))
    table(p.meta.reset_index(),output/'diagnostic_now.csv','%.12g')
    table(states,output/'technical_states.csv','%.12g')
    table(ctx,output/'diagnostic_summary.csv','%.12g')
    table(q,output/'early_conditions.csv','%.12g')
    table(r,output/'early_moves.csv','%.12g')
    packed(pd.DataFrame(rows),output/'diagnostic_matches.csv.gz')
    packed(steps.reset_index(names='session'),output/'early_by_date.csv.gz')
    for private,public in [('metadata','flow_sources'),('branch_audit','desk_coverage')]:
        shutil.copyfile(work/'desk_history'/(private+'.csv'),output/(public+'.csv'))
    overview(output,p,groups,ctx,states,clock)
    early_report(output,groups,q,r,clock,pages)
    print('Diagnostic readings',len(p.meta),'episodes',len(union),'paths',len(links),'conditions',len(q))
    return ctx,q,r


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work',type=Path)
    parser.add_argument('--output',type=Path,default=Path(__file__).resolve().parents[1]/'phase5')
    a=parser.parse_args()
    build(a.work,a.output,pd.Timestamp((a.work/'core/as_of.txt').read_text().strip()))
