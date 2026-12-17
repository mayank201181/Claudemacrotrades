"""Shared event-month clocks for the macro and capital-spending comparisons.

For traded series store the actual observation date separately from the month
integer. For published monthly series a date means reference period end.
These are local-currency price moves, not total returns or trade P&L.
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import numpy as np
import pandas as pd

from archives import serial, stamp, local, numbered, shiller
from paths import bars
import chartbook


def file_series(path):
    t=pd.read_csv(path,parse_dates=['date'],float_precision='round_trip')
    return t.dropna(subset=['close']).set_index('date').close.astype(float).sort_index()


@dataclass
class Monthly:
    code: str
    label: str
    unit: str
    values: pd.Series
    dates: dict
    convention: str

    def __post_init__(self):
        self.values=self.values.replace([np.inf,-np.inf],np.nan).dropna().sort_index().astype(float)
        assert self.values.index.is_unique and set(self.values.index)<=set(self.dates)
        assert all(serial(d)==i for i,d in self.dates.items())

    @classmethod
    def reference(cls,code,label,unit,x,note='Reference month-end'):
        x=x.dropna()
        return cls(code,label,unit,x,{i:stamp(i) for i in x.index},note)

    @classmethod
    def market(cls,code,label,unit,x,cutoff,min_n=10,max_days=7,note='Last close'):
        """Completed historical months only. The final bar may be intra-month."""
        t=pd.Timestamp(cutoff).tz_localize(None).normalize()
        x=x.dropna().sort_index()
        x=x.loc[x.index<=t]
        if x.empty:
            return cls(code,label,unit,pd.Series(dtype=float),{},note)
        assert x.index.is_unique
        g=x.groupby(x.index.to_period('M'))
        n=g.size()
        v=g.last()
        last=x.index.to_series().groupby(x.index.to_period('M')).last()
        end=last.index.to_timestamp('M')
        at=end.where(end<t,t)
        usable=((n>=min_n)|(end>=t))&((at-last).dt.days<=max_days)
        dates={serial(k):v.date().isoformat() for k,v in last[usable].items()}
        return cls(code,label,unit,numbered(v[usable]),dates,note)

    @property
    def last(self):
        return int(self.values.index.max()) if not self.values.empty else None

    def path(self,at=None,pre=12,post=0,*,min_pre=None,label='Current',note='',allow_gaps=False):
        """Return native path, dated curve and outcomes. Never fill a missing month."""
        j=self.last if at is None else at
        if j is None or j not in self.values:
            return None
        minimum=pre if min_pre is None else min_pre
        assert pre>=minimum and minimum>=1
        k=j-pre
        while k<j-minimum and k not in self.values:
            k+=1
        a=np.arange(k,j+post+1,dtype=int)
        x=self.values.reindex(a).to_numpy()
        if not np.isfinite(x[[0,-1]]).all() or (not allow_gaps and not np.isfinite(x).all()):
            return None
        m=j-k
        if self.unit=='%' and (x[m]==0 or np.any(x[:m]==0)):
            return None
        z=x-x[m]
        steps=np.diff(x[:m+1])
        if self.unit=='%':
            z=100*z/abs(x[m])
            steps=100*steps/abs(x[:m])
        sigma=np.std(steps,ddof=1) if m>1 else np.nan
        if not np.isfinite(sigma) or sigma<=1e-10:
            sigma=np.nan
        dates=[self.dates.get(i,stamp(i)) for i in a]
        l=chartbook.curve(label,dates,z,m,note=note or self.convention)
        return Segment(self,dates,l,x,z,m,sigma)


@dataclass
class Segment:
    data: Monthly
    dates: list
    line: dict
    x: np.ndarray
    z: np.ndarray
    m: int
    sigma: float

    def summary(self,horizons):
        """Excursions use both the anchor and the available subsequent closes."""
        y=self.x[self.m:]
        v=self.z[self.m:]
        result=dict(asset=self.data.code,series=self.data.label,unit=self.data.unit,frequency='monthly',
            basis=self.data.convention,start=self.dates[0],match=self.dates[self.m],through=self.dates[-1],
            pre_months=self.m,monthly_sd=self.sigma)
        for h in horizons:
            if h>=len(v):
                continue
            a=y[:h+1]
            down=a-np.maximum.accumulate(a)
            up=a-np.minimum.accumulate(a)
            if self.data.unit=='%':
                den1=np.abs(np.maximum.accumulate(a))
                den2=np.abs(np.minimum.accumulate(a))
                down=np.divide(100*down,den1,where=den1>0,out=np.full_like(down,np.nan))
                up=np.divide(100*up,den2,where=den2>0,out=np.full_like(up,np.nan))
            result.update({f'next_{h}m':v[h],f'sd_{h}m':v[h]/self.sigma,
                f'end_{h}m':self.dates[self.m+h],f'min_{h}m':np.nanmin(v[:h+1]),f'max_{h}m':np.nanmax(v[:h+1]),
                f'drawdown_{h}m':np.min(down),f'runup_{h}m':np.max(up)})
        return result


def markets(work,cutoff):
    core=work/'core'
    hist=work/'history'
    wide=work/'wide'
    result={}
    def add(v):
        if v.last is not None:
            result[v.code]=v
    for root,items in (
        (core,{'SPX':'S&P 500','NDX':'Nasdaq 100','N225':'Nikkei 225','HSI':'Hang Seng','KOSPI':'KOSPI',
               'TAIEX':'Taiwan weighted','DAX':'DAX performance','SX5E':'Euro Stoxx 50','ASX200':'ASX 200',
               'WTI':'WTI adjusted','BRENT':'Brent front','GOLD_FUT':'Gold front','COPPER':'Copper front',
               'DXY':'US Dollar Index','US10Y':'US 10Y','US2Y':'US 2Y','US2Y10Y':'US 2s10s','JP10Y':'Japan 10Y',
               'UK10Y':'UK 10Y','VIX':'VIX','USDJPY':'USD/JPY','GBPUSD':'GBP/USD','EURUSD':'EUR/USD',
               'AUDUSD':'AUD/USD','USDCNH':'USD/CNH'}),
        (wide,{'SOX':'Philadelphia semis','BKX':'US banks','XLE':'US energy','EEM':'EM shares',
               'SPXEW':'S&P 500 equal weight','RUT':'Russell 2000','HSCEI':'China enterprises',
               'SHCOMP':'Shanghai Composite','FTSE':'FTSE 100','BOVESPA':'Brazil','SMH':'Semis ETF',
               'DJT':'US transports','DJU':'Dow utilities','DJI':'Dow industrials','XOP':'US oil producers',
               'LQD':'US IG fund price','HYG':'US HY fund price','EFA':'Developed ex US','EWT':'Taiwan ETF',
               'RSP':'Equal-weight ETF','XLI':'US industrials','XLK':'US technology','XLF':'US financials'})):
        for name,title in items.items():
            if not (root/'bars'/(name+'.csv')).is_file():
                continue
            unit='bp' if name in ('US10Y','US2Y','US2Y10Y','UK10Y','JP10Y') else '%'
            if name=='VIX':
                unit='vol pts'
            value=bars(root,name)
            add(Monthly.market(name,title,unit,value,cutoff))
    s=shiller(work,cutoff)
    for key,title,unit,x in [
        ('SHILLER','US equity composite','%',s.SP500),
        ('LONG','US long yield','bp',100*s['Long Interest Rate']),
        ('CAPE','Shiller CAPE','turns',local(hist,'SHILLER_CAPE_M')),
        ('EARN','US index earnings','%',local(hist,'SHILLER_E_M'))]:
        add(Monthly.reference(key,title,unit,x,'Shiller reference month'))
    d=local(hist,'USH_DOW_D','D')
    d.index=pd.to_datetime([stamp(k,'D') for k in d.index])
    add(Monthly.market('DOW','Dow incl. predecessor','%',d,cutoff,note='Last Dow close, includes early railway basket'))
    p=work/'funding/daily/AA_CP_BILL_3M.csv'
    if p.is_file():
        add(Monthly.market('CP_BILL','AA CP less 3M bill','bp',file_series(p),cutoff,
            min_n=5,max_days=10,note='H.15 last common observation, gaps possible'))
    for code,label in [('GZ_SPREAD','GZ corporate spread'),('EBP','Excess bond premium'),('CP_GOV','Paper less short US government')]:
        e=hist/'macro_extra'/(code+'.csv')
        if e.is_file():
            x=numbered(file_series(e))
            add(Monthly.reference(code,label,'bp',x,'Reference month, revised history'))
    return result


def fmt(v,unit='%',signed=True,digits=None):
    if pd.isna(v):
        return '—'
    if digits is None:
        digits=1 if unit=='bp' else 2
    s=(f'{v:+.{digits}f}' if signed else f'{v:.{digits}f}').replace('-','−')
    return s+('' if unit in ('%','') else ' ')+unit
