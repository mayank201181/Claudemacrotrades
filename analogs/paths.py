"""C04 daily path matcher. All dates are eligible irrespective of calendar month.

Rank on the past only. Preserve the 60-session selections when changing the
visible continuation. A separate complete-history option can require more
subsequent observations, using dates alone to determine eligibility.
"""
from __future__ import annotations

from base64 import b64encode
from dataclasses import dataclass

import numpy as np
import pandas as pd
from numba import njit

WINDOWS = (20, 60, 120, 250)
HORIZONS = (20, 60, 120, 250)
METHODS = ("vol", "shape", "dtw")
BASKET = ("SPX", "DXY", "US10Y", "BRENT", "GOLD", "VIX")
LOOK = RISK = SPACING = 60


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

    @classmethod
    def make(cls, frame, units):
        frame = frame.dropna().astype(float)
        dates = pd.DatetimeIndex(frame.index)
        if (not len(dates) or dates.tz or not dates.is_monotonic_increasing
                or not dates.is_unique or not dates.equals(dates.normalize())):
            raise ValueError("Empty or disordered session dates")
        q = np.ascontiguousarray(frame.to_numpy())
        if not np.isfinite(q).all() or not set(units.values()).issubset({"%", "bp"}):
            raise ValueError("Invalid observations or units")
        rates = tuple(units[s] == "bp" for s in frame)
        days = dates.to_numpy(dtype="datetime64[D]").astype(np.int64)
        seg = np.r_[0, np.cumsum(np.diff(days) > 14)]
        vol = np.stack([volatility(q[:,i], rate, RISK, seg)
                        for i, rate in enumerate(rates)], axis=1)
        factor = np.ones_like(q)
        for i, rate in enumerate(rates):
            if not rate:
                factor[:,i] = 100 / np.where(q[:,i] != 0, abs(q[:,i]), np.nan)
        return cls(dates, tuple(frame), rates, q, vol, np.ascontiguousarray(factor/vol), seg)

    @property
    def t(self):
        return len(self.dates)-1

    @property
    def room(self):
        return self.t - np.searchsorted(self.segment, self.segment[-1])

    def turn(self, leg=0):
        """Latest 21-close extreme with 3 daily sigma on BOTH sides.

        The 60-return vol at the extreme sets the threshold. All ten
        confirmation closes must already exist today.
        """
        x=self.values[:,leg]
        for age in range(10,min(505,self.room-RISK+1)):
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


    def headroom(self, width):
        """Last allowed history step before the current path and risk overlap."""
        end = np.searchsorted(self.segment, self.segment, side="right")
        return np.minimum(self.t-max(RISK, width), end) - 1 - np.arange(self.t+1)

    def distances(self, widths):
        ws = np.array(sorted(set(widths)), dtype=np.int64)
        out = np.full((len(ws), self.t+1, 3), np.inf)
        if not len(ws) or not np.isfinite(self.multiplier[-1]).all():
            return {}
        j = np.arange(self.t+1)
        start = np.searchsorted(self.segment, self.segment)
        limits = np.minimum.reduce((j-start, np.full(len(j), self.room), self.t-j-LOOK-1))
        limits[(self.headroom(RISK) < LOOK) | ~np.isfinite(self.multiplier).all(axis=1)] = -1
        bands = np.clip(ws//10, 1, 5)
        for b in np.unique(bands):
            take = np.flatnonzero(bands == b)
            _search(self.values, self.multiplier, limits, ws[take], take, int(b), out)
        return dict(zip(ws.tolist(), out))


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


def _dates(index):
    """One gap per nibble. Store the rare breaks of >=15 days separately."""
    gaps = np.diff(index.to_numpy(dtype="datetime64[D]").astype(np.int64))
    breaks = gaps[gaps >= 15].tolist()
    v = np.minimum(gaps, 15).astype(np.uint8)
    if len(v) % 2:
        v = np.append(v, np.uint8(0))
    return dict(start=index[0].date().isoformat(), count=len(index), breaks=breaks,
                gaps=b64encode((v[::2]*16 + v[1::2]).tobytes()).decode("ascii"))


def _leg(tape, j, past, tail, k, keep_extrema=False):
    """Int16 strip for drawing only. Preserve native moves separately."""
    q = tape.values[j-past:j+tail+1, k]
    y = (q - q[past]) * tape.multiplier[j, k]
    sigma = float(tape.sigma[j, k])
    step = float(np.max(abs(y))) / 32767 or 1.
    # Preserve the true worst and best closes for int16 display strips.
    # Unrestricted singles reconstruct the full path from the packed book.
    extrema = {}
    if keep_extrema:
        for h in HORIZONS:
            if h <= tail:
                path = y[past:past+h+1] * sigma
                extrema[str(h)] = [[int(i), round(float(path[i]), 6)]
                                   for i in (np.argmin(path), np.argmax(path))]
    leg = dict(step=step, sigma=sigma,
               moves={str(h): round(float(y[h+past]*sigma), 6) for h in HORIZONS if h <= tail},
               data=b64encode(np.rint(y/step).astype("<i2").tobytes()).decode("ascii"))
    if keep_extrema:
        leg["extrema"] = extrema
    return leg


def daily(frame, units, *, spx=None):
    """Return a display book, or None if no match is legal.

    With spx supplied, select on restricted credit inputs but draw only SPX.
    Use the last US close on or before each selected date. Keep distances,
    risk estimates and paths of the credit series out of the publication.
    """
    if frame.empty or not len(frame.dropna()):
        return None
    tape = Tape.make(frame, units)
    draw = tape
    display_at = np.arange(tape.t+1)
    if spx is not None:
        prices = spx.loc[:tape.dates[-1]].dropna().rename("SPX")
        if len(prices) <= RISK or tape.dates[-1] - prices.index[-1] > pd.Timedelta(days=5):
            return None
        draw = Tape.make(prices.to_frame(), {"SPX": "%"})
        if not np.isfinite(draw.multiplier[-1]).all():
            return None
        display_at = draw.dates.get_indexer(tape.dates, method="pad", tolerance=pd.Timedelta(days=5))
        units = {"SPX": "%"}
    turn, kind = tape.turn()
    raw = tape.distances([w for w in (*WINDOWS, turn) if w and w <= tape.room])
    groups, spans = {}, {}

    def reserve(end, width, tail):
        a, b = spans.get(end, (0, 0))
        spans[end] = max(a, width), max(b, tail)

    for w, distances in raw.items():
        room = tape.headroom(w)
        if spx is not None:
            if draw.room < w:
                continue
            region = draw.segment[display_at]
            ok = ((display_at - np.searchsorted(draw.segment, region) >= w)
                  & np.isfinite(draw.multiplier[display_at, 0]))
            room = np.minimum(room, np.where(ok, draw.headroom(w)[display_at], -1))
        page = {}
        for c, method in enumerate(METHODS):
            metric = distances[:, c]
            selections = {}
            for minimum in HORIZONS[1:]:
                eligible = np.where(room >= minimum, metric, np.inf)
                refs, selected = [], []
                for j in best(eligible, SPACING, 5).tolist():
                    tail = min(HORIZONS[-1], int(room[j]))
                    i = int(display_at[j])
                    refs.append([i, round(float(metric[j]), 10) if spx is None else None, tail])
                    if spx is not None:
                        # A projected SPX close can precede the date actually
                        # selected. Publish only endpoint and continuation dates
                        # on the source clock, one row per existing rank.
                        selected.append([tape.dates[j+min(h, tail)].date().isoformat()
                                         for h in (0, *HORIZONS)])
                    reserve(i, w, tail)
                if not refs and minimum == LOOK:
                    break
                selections[str(minimum)] = dict(n=int(np.isfinite(eligible).sum()), refs=refs)
                if spx is not None:
                    selections[str(minimum)]["selected_dates"] = selected
            if selections:
                page[method] = selections
        if page:
            reserve(draw.t, w, 0)
            groups[str(w)] = page
    if not groups:
        return None

    keep_extrema = spx is not None or len(draw.names) > 1
    traces = {str(j): dict(past=past, legs=[_leg(draw, j, past, tail, k, keep_extrema)
                                             for k in range(len(draw.names))])
              for j, (past, tail) in sorted(spans.items())}
    return dict(dates=_dates(draw.dates), legs=list(draw.names),
                units=[units[k] for k in draw.names], turn=turn, kind=kind if spx is None else None,
                groups=groups, traces=traces)
