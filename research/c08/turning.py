"""Part 1. Calendar-aligned activity turns and exact month-by-phase controls."""
from __future__ import annotations

from functools import lru_cache
import numpy as np
import pandas as pd

from panel import (CALENDAR, COMMITTEES, DAY, KEY, activities, activity_sign, complete,
                   fx_support, macro, macro_windows, phase, policy, read_all, rng, support, wide)
from regimes import CURRENCIES
from snapshots import CACHE, DRAWS, END, ROOT

PERIODS = {"all":(CALENDAR[0],END), "2000-17":(pd.Timestamp("2000-01-01"),pd.Timestamp("2017-12-31")),
           "2018+":(pd.Timestamp("2018-01-01"),END), "strict":(CALENDAR[0],END)}
LOW,HIGH,MIN_REPORTS = 30,270,7


def groups():
    """Also enumerate directions with no confirmed event."""
    actual = read_all()
    m = {tuple(k):v for k,v in actual.groupby(KEY,sort=True)}
    codes = {k[:3] for k in m}
    codes.update((country,"fx",sym) for sym,country in CURRENCIES.items())
    codes.update((iso,"macro",sym) for sym,iso in macro()[["series","economy"]].drop_duplicates().values)
    codes.update((iso,"policy",sym) for iso,sym in policy()[["economy","instrument"]].drop_duplicates().values)
    events = {fam:sorted(g.event.unique()) for fam,g in actual.groupby("family")}
    for short in sorted(codes):
        for kind in events[short[1]]:
            key = short+(kind,)
            yield key,m.get(key,actual.iloc[0:0])


def day(dates):
    return pd.DatetimeIndex(dates).to_numpy(dtype="datetime64[D]").astype("int64")


@lru_cache(16)
def candidates(key,strict):
    """Possible event dates before season, activity phase or release-count filters."""
    eco,fam,sym,event = key
    ok = support(*key,known=False)
    if fam=="fx":
        ix = fx_support(sym)[0]
    elif fam.startswith("equity"):
        ix = wide("markets")[sym].dropna().index
    elif fam=="policy":
        ix = ok.index[ok & (ok.index.weekday<5)]
        if strict:
            ix = ix.intersection(support(*key,known=True).loc[lambda x:x].index)
    elif sym in COMMITTEES:
        ix = ok.index[ok & (ok.index.is_month_end if sym=="NBER" else ok.index.is_quarter_end)]
    else:
        m = macro_windows()
        q = m[m.series==sym]
        ix = pd.DatetimeIndex(q.loc[q.eligible.eq(1),"date"] if strict else q.date)
    actual = read_all()
    sel = np.logical_and.reduce([actual[k].eq(v) for k,v in zip(KEY,key)])
    ix = ix.union(pd.DatetimeIndex(actual.loc[sel & ((not strict) | actual.eligible.eq(1)),"date"])).unique().sort_values()
    return ix,phase(eco,ix)


def closed_extremes(key,mask):
    """Right censor an unresolved running high or low at each segment end."""
    iso,fam,sym,kind = key
    price = wide("markets")[sym].dropna()
    rows = read_all()
    rows = rows[(rows.family==fam)&(rows.instrument==sym)]
    for _,g in price.groupby(price.index.to_series().diff().dt.days.gt(30).cumsum()):
        a,b = g.index[0],g.index[-1]
        state = rows[rows.date.between(a,b)&rows.event.isin(["peak","stabilisation"])]
        last = state.sort_values("known").iloc[-1] if len(state) else None
        breached = last is not None and last.event=="peak"
        if breached and kind=="trough":
            z = g.loc[last.known:]
            start = z.index[z==z.min()][-1]
        elif not breached and kind=="peak":
            z = g.loc[a if last is None else last.known:]
            start = z.index[z==z.max()][-1]
        else:
            continue
        mask = mask & ((mask.index < start)|(mask.index>b))
    return mask


@lru_cache(24)
def support_alarm(key,strict):
    ok = support(*key,known=False)
    if key[1]=="fx":
        last = wide("fx")[key[2]].last_valid_index()
        ok = ok & (ok.index <= last-pd.offsets.BDay(21))
    if key[1].startswith("equity") and key[3] in ("peak","trough"):
        ok = closed_extremes(key,ok)
    if not strict:
        return ok
    if key[1]=="macro" and key[2] not in COMMITTEES:
        from panel import connected
        m = macro_windows()
        q = m[(m.series==key[2]) & m.eligible.eq(1)]
        z = macro()
        f = z.freq.loc[z.series==key[2]]
        days = 150 if len(f) and f.iloc[0]=="Q" else (125 if key[2]=="IP_CHN" else 75)
        return ok & connected(q.date,days)
    if key[1]=="policy":
        return ok & support(*key,known=True)
    return ok


def reports(x,sign,strict):
    e = x[x.eligible if strict else x.usable].sort_values("available")
    assert not e.available.duplicated().any()
    return day(e.available), day(e.loc[e.direction==sign,"available"])


def sample_index(generator,n,k):
    """Rows are independent ordered uniform subsets, without replacement."""
    if k==n:
        return np.broadcast_to(np.arange(n),(DRAWS,n))
    a = np.empty((DRAWS,k),dtype=int)
    slots = np.empty_like(a)
    for j in range(k):
        r = generator.integers(0,n-j,size=DRAWS)
        slots[:,j] = r
        for i in range(j-1,-1,-1):
            r = np.where(r==slots[:,i],n-i-1,r)
        a[:,j] = r
    return a


def random_indices(ix,states,actual,seed):
    """Match on calendar month and on the exact prior-day source and direction."""
    random = rng("turn",*seed)
    draw,free,years,controls = [],0,0,0
    months = ix.month.to_numpy()
    for state,month in sorted(set(zip(states[actual],months[actual]))):
        pool = np.flatnonzero((states==state)&(months==month))
        k = int(actual[pool].sum())
        draw.append(pool[sample_index(random,len(pool),k)])
        free += k if len(pool)>k else 0
        years += k if len(set(ix[pool].year))>1 else 0
        controls += len(pool)-k
    return np.concatenate(draw,axis=1),free,years,controls


def lead_days(dates, turns):
    if len(turns)==0:
        return np.zeros(len(dates),int)
    loc = np.searchsorted(turns,dates-LOW,side="right")-1
    diff = dates-turns[loc]
    return np.where((loc>=0)&(diff<=HIGH),diff,0)


def failed(turns,events):
    """One failure per alarm, even with overlapping windows or multiple events."""
    if not len(turns):
        return np.nan
    j = np.searchsorted(events,turns+LOW)
    return int(np.count_nonzero(np.r_[events,10**8][j]>turns+HIGH))


def null_failures(a,observed,draws):
    """Fixed out-of-support event dates remain in the calendar of each draw."""
    if not len(a):
        return np.nan
    j = np.searchsorted(observed,a+LOW)
    a = a[np.r_[observed,10**8][j]>a+HIGH]
    if not len(a):
        return 0.
    z = np.sort(draws,axis=1)
    offset = np.arange(len(z),dtype=np.int64)[:,None]*1000000
    t = (z+offset).ravel()
    i = np.searchsorted(t,a+LOW+offset)
    return float(np.count_nonzero(np.r_[t,10**14][i] > a+HIGH+offset)/len(z))


def measure(key,frame,series,x,period):
    start,end = PERIODS[period]
    strict = period=="strict"
    sign = activity_sign(key[2],key[3])
    e = frame[frame.date.between(start,end)]
    permitted = e[e.eligible==1] if strict else e
    dates = day(permitted.date)
    grid,states = candidates(key,strict)
    pub,turns = reports(x,sign,strict)
    g = day(grid)
    counts = np.searchsorted(pub,g-LOW,side="right")-np.searchsorted(pub,g-HIGH)
    enough = (counts>=MIN_REPORTS)&(grid>=start)&(grid<=end)
    use = enough & (states!="")
    in_grid = grid.isin(permitted.date)
    ix = grid[use]
    actual = in_grid[use]
    n = int(actual.sum())
    alarm_dates = pd.to_datetime(turns,unit="D")
    keep = ((alarm_dates>=start)&(alarm_dates+HIGH*DAY<=end)
            & complete(support_alarm(key,strict),alarm_dates+LOW*DAY,alarm_dates+HIGH*DAY))
    alarms = turns[keep]
    miss = failed(alarms,dates)
    d = dict(series=series,**dict(zip(KEY,key)),period=period,direction=sign,
             n_calendar=len(e),n_released=int((in_grid&enough).sum()),n_events=n,n_hit=0,
             n_turns=len(alarms),n_false=miss,false_alarm=miss/len(alarms) if len(alarms) else np.nan,
             n_free=0,n_years=0,n_controls=0,n_null=0,p=np.nan,reason="")
    if not n:
        reason = "no_event" if e.empty else "no_overlap" if not d["n_released"] else "no_phase"
        return dict(d,reason=reason,null_false=d["false_alarm"] if len(alarms) else np.nan,
                    n_null=DRAWS if len(alarms) else 0)
    t = g[use]
    lead = lead_days(t,turns)
    hits = lead[actual]
    obs = hits[hits>0]
    h = len(obs)
    draw,free,years,controls = random_indices(ix,states[use],actual,(*key,series,period))
    ns = lead[draw]
    simulated = (ns>0).sum(axis=1)
    fixed = np.setdiff1d(dates,t[actual])
    null_false = null_failures(alarms,fixed,t[draw])/len(alarms) if len(alarms) else np.nan
    d.update(n_hit=h,hit_rate=h/n,n_controls=controls,n_free=free,n_years=years,
             null_false=null_false,n_null=DRAWS,null_hit=float(simulated.mean()/n),
             null_pct=float(((simulated<h).sum()+.5*(simulated==h).sum())/DRAWS),
             p=(1+int((simulated>=h).sum()))/(DRAWS+1))
    if h:
        d.update(lead_median=np.median(obs),lead_min=int(obs.min()),lead_max=int(obs.max()))
    if (simulated>0).any():
        r = np.where(ns>0,ns,np.nan)[simulated>0]
        d.update(null_lead_median=np.nanmedian(r,axis=1).mean(),
                 null_lead_min=np.nanmin(r,axis=1).mean(),null_lead_max=np.nanmax(r,axis=1).mean(),
                 n_null_hits=len(r))
    if free==0:
        d["reason"]="fixed"
    elif n<5 or years<5:
        d["reason"]="thin"
    return d


def run():
    from freeze import verify
    verify()
    out = []
    for key,frame in groups():
        for name,x in activities(key[0]):
            if name!=key[2]:
                for period in PERIODS:
                    out.append(measure(key,frame,name,x,period))
    result = pd.DataFrame(out)
    assert not result.duplicated(["series",*KEY,"period"]).any()
    result.to_csv(CACHE/"turning_point_table.csv",index=False)
    print("Turning rows", len(result))


if __name__=="__main__":
    run()
