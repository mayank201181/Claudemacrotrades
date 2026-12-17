"""Exhaustive end-anchored paths. No forecasts, test splits or fitted parameters.

The reversed prefix recursion evaluates every requested length using the
same trailing risk estimate at an endpoint. Calendar month is unrestricted.
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence
import numpy as np
import pandas as pd
from numba import njit

DAILY_WINDOWS = (20, 60, 120, 250)
HORIZONS = (5, 10, 20, 60)
METHODS = ('vol','shape','dtw')
BASKET = ('SPX','DXY','US10Y','BRENT','GOLD_FUT','VIX')
CORE = {
    'Equities': ('SPX','NDX','SX5E','DAX','N225','HSI','KOSPI','TAIEX','ASX200'),
    'FX': ('EURUSD','GBPUSD','USDJPY','AUDUSD','USDCAD','USDCNH','USDKRW','DXY','EURGBP','AUDJPY'),
    'Rates': ('US2Y','US10Y','US2Y10Y','JP10Y','UK10Y'),
    'Commodities': ('BRENT','WTI','GOLD_FUT','COPPER'),
}
ALIASES = {'N225':'NKY', 'GOLD_FUT':'GOLD'}
NAMES = dict(SPX='S&P 500', NDX='Nasdaq 100', SX5E='Euro Stoxx 50', DAX='DAX',
             N225='Nikkei 225', HSI='Hang Seng', KOSPI='KOSPI', TAIEX='TAIEX',
             ASX200='S&P/ASX 200', DXY='US Dollar Index', US2Y='US 2Y yield',
             US10Y='US 10Y yield', US2Y10Y='US 2s10s', JP10Y='Japan 10Y yield',
             UK10Y='UK 10Y yield', BRENT='Brent', WTI='WTI', GOLD_FUT='Gold',
             COPPER='Copper', VIX='VIX')
MAIN = {a:g for g,aa in CORE.items() for a in aa}
NAMES.update({x:x[:3]+'/'+x[3:] for x in CORE['FX'] if x!='DXY'})


def alias(a):
    return ALIASES.get(a,a)


def day(dt):
    return pd.Timestamp(dt).date().isoformat()


def bars(root, name):
    f = pd.read_csv(Path(root)/'bars'/f'{name}.csv',usecols=['date','close'],
                    parse_dates=['date'],float_precision='round_trip')
    f = f.dropna().set_index('date').close.rename(name)
    assert f.index.is_monotonic_increasing and f.index.is_unique
    return f


def native(base, other, rate):
    """Signed bp or percent of absolute initial quote, including negative oil."""
    delta = other-base
    if rate:
        return delta
    return delta * (100.0/abs(base)) if base else np.full_like(delta, np.nan)


def runs(dates, monthly=False, gap=14):
    d = dates.to_period('M').asi8 if monthly else dates.to_numpy(dtype='datetime64[D]').astype(np.int64)
    return np.r_[0, np.cumsum(np.diff(d) > (1 if monthly else gap))].astype(np.int64)


def volatility(a, rate, length, segment):
    r = np.diff(a)
    if not rate:
        r = np.divide(100*r, np.abs(a[:-1]), where=a[:-1]!=0, out=np.full_like(r,np.nan))
    x = np.full(len(a),np.nan)
    if len(a)>length:
        x[length:] = np.std(np.lib.stride_tricks.sliding_window_view(r,length),axis=1,ddof=1)
        x[length:][segment[length:]!=segment[:-length]] = np.nan
    x[x<=1e-12]=np.nan
    return x


@dataclass
class Tape:
    dates: pd.DatetimeIndex
    names: tuple
    rates: tuple
    values: np.ndarray
    sigma: np.ndarray
    multiplier: np.ndarray
    segment: np.ndarray
    rv: int
    look: int
    spacing: int
    monthly: bool
    @classmethod
    def make(cls, frame, rates=None, *, monthly=False, rv=None, look=None, spacing=None, gap=14):
        if isinstance(frame,pd.Series):
            frame=frame.to_frame()
        frame=frame.dropna().astype(float)
        ix=pd.DatetimeIndex(frame.index)
        if not len(ix) or not ix.is_monotonic_increasing or not ix.is_unique:
            raise ValueError('Empty or disordered tape')
        seg=runs(ix,monthly,gap)
        rv=rv or (12 if monthly else 60)
        look=look or (6 if monthly else 60)
        spacing=spacing or (12 if monthly else 60)
        x=np.ascontiguousarray(frame.to_numpy())
        if rates is None:
            rates=tuple(a in CORE['Rates'] for a in frame)
        assert len(rates)==x.shape[1]
        v=np.stack([volatility(x[:,i],rate,rv,seg) for i,rate in enumerate(rates)],axis=1)
        factor=np.ones_like(x)
        for k,rate in enumerate(rates):
            if not rate:
                np.divide(100,np.abs(x[:,k]),out=factor[:,k],where=x[:,k]!=0)
                factor[x[:,k]==0,k]=np.nan
        return cls(ix,tuple(frame),tuple(rates),x,v,np.ascontiguousarray(factor/v),seg,rv,look,spacing,monthly)

    @property
    def t(self):
        return len(self.dates)-1

    def region_length(self, i=None):
        i=self.t if i is None else i
        return int(i-np.searchsorted(self.segment,self.segment[i]))

    def normalized(self, i, w, forward=0, leg=0):
        return (self.values[i-w:i+forward+1,leg]-self.values[i,leg])*self.multiplier[i,leg]

    def native_moves(self, i, length, leg=0):
        return native(self.values[i,leg],self.values[i:i+length+1,leg],self.rates[leg])

    def usable(self, w):
        return self.region_length()>=max(self.rv,w) and np.all(np.isfinite(self.multiplier[-1]))

    def turn(self, leg=0):
        """Latest 21-close extreme with 3 daily sigma on BOTH sides.

        The 60-return vol at the extreme sets the threshold. All ten
        confirmation closes must already exist today.
        """
        x=self.values[:,leg]
        for age in range(10,min(505,self.region_length()-self.rv+1)):
            i=self.t-age
            v=self.multiplier[i,leg]
            if not np.isfinite(v):
                continue
            p=(x[i-10:i+11]-x[i])*v
            if p.min()==0 and p[:10].max()>=3 and p[11:].max()>=3:
                return age, 'low'
            if p.max()==0 and p[:10].min()<=-3 and p[11:].min()<=-3:
                return age, 'high'
        return None, None

    def end_limits(self, maximum):
        # Bound all windows using only dates, segment IDs and the historical
        # scale. No forward price statistic can enter candidate selection.
        t=self.t
        out=np.full(len(self.dates),-1,dtype=np.int64)
        if not np.all(np.isfinite(self.multiplier[t])):
            return out
        idx=np.arange(max(0,t-self.rv-self.look))
        if not len(idx):
            return out
        ok=(self.segment[idx]==self.segment[idx+self.look]) & np.isfinite(self.multiplier[idx]).all(axis=1)
        j=idx[ok]
        out[j]=np.minimum.reduce([np.minimum(j-np.searchsorted(self.segment,self.segment[j]),maximum),
                                  np.full(len(j),self.region_length()),t-j-self.look-1])
        return out

    def lookup(self, widths):
        """Return width × endpoint × method distances. Infinity means unusable."""
        ws=np.array(sorted(set(int(w) for w in widths if w)),dtype=np.int64)
        limits=self.end_limits(int(ws[-1]))
        out=np.full((len(ws),len(self.dates),3),np.inf)
        # A daily band never exceeds a week. The monthly clock permits one month.
        bands=np.ones_like(ws) if self.monthly else np.clip(ws//10,1,5)
        for b in np.unique(bands):
            take=np.flatnonzero(bands==b)
            _search(self.values,self.multiplier,limits,ws[take],take,int(b),out)
        return dict(zip(ws.tolist(),out))

    def forward(self,i,leg=0,horizons=HORIZONS):
        """All distributions are conditional descriptions at historical endpoints."""
        gross=self.native_moves(i,horizons[-1],leg)
        v=self.sigma[i,leg]
        x=self.values[i:i+horizons[-1]+1,leg]
        peak,trough=np.maximum.accumulate(x),np.minimum.accumulate(x)
        down=x-peak
        up=x-trough
        if not self.rates[leg]:
            # A non-positive base makes conventional percentage excursions
            # singular. Mark the fixed-origin denominator on those windows.
            if x.min()<=0:
                down=100*down/abs(x[0])
                up=100*up/abs(x[0])
            else:
                down=100*down/peak
                up=100*up/trough
        o=dict(daily_vol=float(v),drawdown_basis='fixed origin' if not self.rates[leg] and x.min()<=0 else
               ('bp' if self.rates[leg] else 'rolling extreme'))
        for h in horizons:
            a=slice(0,h+1)
            o.update({f'next_{h}':float(gross[h]), f'next_{h}_vol':float(gross[h]/(v*np.sqrt(h))),
                      f'min_{h}':float(gross[a].min()),f'max_{h}':float(gross[a].max()),
                      f'drawdown_{h}':float(down[a].min()),f'runup_{h}':float(up[a].max()),
                      f'drawdown_{h}_vol':float(down[a].min()/(v*np.sqrt(h))),
                      f'runup_{h}_vol':float(up[a].max()/(v*np.sqrt(h)))})
        return o


@njit(cache=True)
def _search(q, scale, limits, ws, dest, band, ans):
    """Reversing time turns the last w sessions into a prefix.

    Keep sums for exact correlation and volatility-normalised RMS.
    Evaluate constrained DTW on all legal endpoints. No candidate pruning
    by correlation, hashing, subsampling or a pre-selected year.
    """
    n,k=q.shape
    t=n-1
    maximum=ws[-1]
    today=np.zeros((maximum+1,k))
    for a in range(1,min(n,maximum+1)):
        for z in range(k):
            today[a,z]=(q[t-a,z]-q[t,z])*scale[t,z]
    x=np.zeros(k)
    sums=np.zeros((k,5))
    prev=np.empty(maximum+2)
    cur=np.empty(maximum+2)
    for j in range(n):
        end=min(limits[j],maximum)
        if end<ws[0]:
            continue
        sums[:,:]=0.
        p=0
        ss=0.
        prev[0]=0.
        # First row may align the zero endpoint with a short horizontal run.
        for b in range(1,min(band,end)+1):
            cost=0.
            for z in range(k):
                cost+=today[b,z]*today[b,z]
            prev[b]=prev[b-1]+cost
        prev[min(band,end)+1]=np.inf
        for a in range(1,end+1):
            for z in range(k):
                xx=(q[j-a,z]-q[j,z])*scale[j,z]
                yy=today[a,z]
                x[z]=xx
                sums[z,0]+=xx
                sums[z,1]+=yy
                sums[z,2]+=xx*xx
                sums[z,3]+=yy*yy
                sums[z,4]+=xx*yy
                ss+=(xx-yy)*(xx-yy)
            start=max(0,a-band)
            if start>0:
                cur[start-1]=np.inf
            hi=min(end,a+band)
            cur[hi+1]=np.inf
            for b in range(start,hi+1):
                cost=0.
                for z in range(k):
                    dx=x[z]-today[b,z]
                    cost+=dx*dx
                if b==0:
                    cur[b]=prev[b]+cost
                else:
                    cur[b]=min(prev[b-1],prev[b],cur[b-1])+cost
            if a==ws[p]:
                m=a+1
                total=0.
                ok=True
                for z in range(k):
                    sx,sy=sums[z,0],sums[z,1]
                    vx=sums[z,2]-sx*sx/m
                    vy=sums[z,3]-sy*sy/m
                    if vx<=1e-14 or vy<=1e-14:
                        ok=False
                        break
                    total+=max(-1.,min(1.,(sums[z,4]-sx*sy/m)/np.sqrt(vx*vy)))
                row=dest[p]
                ans[row,j,0]=np.sqrt(ss/(m*k))
                if ok:
                    ans[row,j,1]=1.-total/k
                ans[row,j,2]=np.sqrt(cur[a]/(m*k))
                p+=1
                if p==len(ws):
                    break
            cur,prev=prev,cur


@njit(cache=True)
def best(dist, spacing=60, k=5):
    """Lexicographic minimum (distance, time) subject to endpoint spacing."""
    ids=np.empty(k,dtype=np.int64)
    n=0
    for r in range(k):
        cost=np.inf
        idx=-1
        for j in range(dist.shape[0]):
            if dist[j]>=cost or not np.isfinite(dist[j]):
                continue
            ok=True
            for z in range(n):
                if abs(j-ids[z])<spacing:
                    ok=False
                    break
            if ok:
                idx=j
                cost=dist[j]
        if idx==-1:
            break
        ids[n]=idx
        n+=1
    return ids[:n]
