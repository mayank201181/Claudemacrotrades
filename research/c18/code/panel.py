"""Shared data contract for the offline replay, live ladder and arbitrary-series CLI."""
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

import engine as model
from acquire import TABLES, END, NY_FX, G10
from design import (ASSETS, FLAGS, LINKS, RULES, SEED, NBOOT, grid, length, residuals,
                    calendar, native_vol)


@lru_cache(None)
def drivers():
    return pd.read_csv(TABLES/"drivers.csv.gz",parse_dates=["date"],index_col="date")


def gridfile(rule):
    return pd.read_csv(TABLES/("grid_"+rule+".csv.gz"),parse_dates=["entry","end"])


def code(x, cut=None):
    v = np.nan_to_num(np.asarray(x,dtype=float),nan=0)
    return np.sign(v)*.5 if cut is None else np.sign(v)*(np.abs(v)>=cut)


def features(d, clock, variant="base"):
    """One current NY cohort and one strictly prior NY cohort per day."""
    rows = len(clock)
    x = np.zeros((2*rows,47))
    changes = d[FLAGS].copy()
    for flag in FLAGS:
        if variant+"_"+flag in d:
            changes[flag] = d[variant+"_"+flag]
    for g in [0,1]:
        a = x[g::2]
        a[:,0] = 1.
        a[:,1:4] = clock[["M","Q","Y"]]
        a[:,4:14] = code(d[LINKS].shift(g).reindex(clock.entry))
        a[:,14] = code(d.gap_D.shift(g).reindex(clock.entry),1.5)
        flags = changes.shift(g).reindex(clock.entry).values
        # Strictly positive turns the flag on. Equality is off. Only a
        # genuinely missing print is neutral in the fit.
        a[:,15:23] = np.where(np.isfinite(flags),(flags>0).astype(float)-.5,0.)
        for j in range(3):
            a[:,23+8*j:31+8*j] = a[:,1+j,None]*a[:,15:23]
    return x


def boundaries(dates):
    _,a = np.unique(dates.dt.year,return_index=True)
    return a.astype(np.int64),np.r_[a[1:],len(dates)].astype(np.int64)


@dataclass
class Panel:
    rule: str
    names: list
    clock: pd.DataFrame
    frame: pd.DataFrame
    d: pd.DataFrame
    x: np.ndarray
    own: np.ndarray
    group: np.ndarray
    y: np.ndarray
    folds: np.ndarray
    date: pd.Timestamp
    h: int

    @property
    def a(self):
        return self.clock.entry

    def matrix(self,k):
        v = self.frame.pivot(index="entry",columns="asset",values=k)
        return np.ascontiguousarray(v.reindex(index=self.a,columns=self.names).values,dtype=float)

    def train(self, remove=()):
        last = self.date.year-1
        take = (self.a.dt.year>last-21) & (~self.a.dt.year.isin(remove))
        ids = np.flatnonzero(take)
        return replace(self,clock=self.clock.iloc[ids].reset_index(drop=True), y=self.y[ids],
                       x=self.x.reshape(-1,2,47)[ids].reshape(-1,47),own=self.own[ids],
                       group=self.group[ids],folds=np.zeros((0,4),dtype=np.int64))

    def walk(self,mask=model.FULL):
        return model.walk(self.x,self.own,self.group,self.y,model.aggregate(self.y,self.group),
                          self.folds,mask)

    def search(self):
        pred = self.walk()
        s = model.stats(self.x,self.y,pred)
        mask,kept = model.select(self.x,self.own,self.group,self.y,model.aggregate(self.y,self.group),
                                 self.folds,s)
        return pred,s,mask,kept

    def add_query(self,variant="base",family="Y"):
        entry = self.date
        query = pd.DataFrame([dict(entry=entry,M=int(family!="any"),
                                    Q=int(family in ("Q","Y")),Y=int(family=="Y"))])
        c = pd.concat([self.clock,query],ignore_index=True)
        x = features(self.d,c,variant)
        z = self.d.loc[entry,["gap_"+p for p in self.names]].values
        own = np.vstack([self.own,code(z,1.5)])
        group = np.vstack([self.group,np.zeros(len(z),dtype=np.int64)])
        return x,own,group


def make(rule, date=END, variant="base", data=None, frame=None, names=None, horizon=None):
    date = pd.Timestamp(date)
    d = drivers() if data is None else data
    names = ASSETS if names is None else names
    f = gridfile(rule) if frame is None else frame
    f = f[(f.entry.dt.year<date.year)&(f.end<date)&f.asset.isin(names)].copy()
    cols = ["entry","end","h","M","Q","Y","period"]
    c = f[cols].drop_duplicates().sort_values("entry").reset_index(drop=True)
    assert c.entry.is_unique and c.end.is_monotonic_increasing
    assert date in d.index, f"Supply drivers covering {date.date()}"
    if date.year<=2005:
        raise ValueError("A walk needs at least one completed test year from 2005")
    x = features(d,c,variant)
    own = code(d[["gap_"+p for p in names]].reindex(c.entry),1.5)
    group = np.array([[int(p in ASSETS and p not in NY_FX+["D"]) for p in names]]*len(c),dtype=np.int64)
    group[c.entry.dt.year<2005,:] = 1
    folds = []
    for year in range(2005,date.year):
        dt = pd.Timestamp(year,1,1)
        a,b = c.entry.searchsorted([dt,pd.Timestamp(year+1,1,1)])
        if a<b:
            folds.append((c.entry.searchsorted(pd.Timestamp(year-21,1,1)),c.end.searchsorted(dt),a,b))
    h = horizon if horizon is not None else length(date.year,rule,calendar(end=f"{date.year+1}-02-28"))
    panel = Panel(rule,names,c,f,d,x,np.ascontiguousarray(own),group,None,
                  np.asarray(folds,dtype=np.int64),date,h)
    em = panel.matrix("em")
    panel.y = np.stack([np.where(np.isfinite(em),(em<0).astype(float),np.nan),em],axis=2)
    return panel


def supplied_grid(file, dates, date):
    """An external calendar is a realized, non-overlapping schedule, one row per entry date."""
    schedule = pd.read_csv(file,parse_dates=["entry","end"]).sort_values("entry")
    g = schedule[(schedule.end<date)&(schedule.entry.dt.year<date.year)].copy()
    if (g.empty or not g.entry.is_unique or (g.end<=g.entry).any()
            or (g.end.values[:-1]>g.entry.values[1:]).any()):
        raise ValueError("Require completed, ordered windows without shared returns")
    if not g.family.isin(["any","M","Q","Y"]).all():
        raise ValueError("Family must be any, M, Q or Y")
    for name,levels in [("Y",["Y"]),("Q",["Q","Y"]),("M",["M","Q","Y"])]:
        g[name] = g.family.isin(levels).astype(int)
    if g[g.Y==1].entry.dt.year.duplicated().any():
        raise ValueError("At most one Y anchor per year")
    a,b = dates.get_indexer(g.entry),dates.get_indexer(g.end)
    if min(a.min(),b.min())<0:
        raise ValueError("Supply a driver history covering the requested schedule")
    g["h"] = b-a
    g["period"] = g.entry.dt.strftime("%Y-%m")
    return g.drop(columns="family")


def custom_panel(file,rule,date,drivers_file=None,invert=False,units="percent",horizon=None):
    """Standalone NY series. Use signed level changes for rates or nonpositive series."""
    date = pd.Timestamp(date)
    d = drivers() if not drivers_file else pd.read_csv(drivers_file,index_col="date",parse_dates=["date"])
    if not d.index.is_unique or not d.index.is_monotonic_increasing or date not in d.index:
        raise ValueError("Provide ordered, unique daily drivers through the query date")
    d = d.loc[:date].copy()
    s = pd.read_csv(file,parse_dates=["date"],index_col="date").close.sort_index().loc[:date]
    if not s.index.is_unique or not np.isfinite(s.dropna()).all():
        raise ValueError("Target dates must be unique and observed closes finite")
    if units=="percent" and not s.dropna().gt(0).all():
        raise ValueError("Use --units change for rates, spreads or nonpositive series")
    if units=="change" and invert:
        raise ValueError("Inversion is only for positive percentage quotes")
    s = (1/s if invert else s).reindex(d.index)
    if pd.isna(s.at[date]):
        raise ValueError("No actual target observation on the requested state date")
    if units=="percent":
        changes = np.log(s).diff()*100
        d["rv_custom"] = native_vol(s)
    else:
        changes = s.diff()
        d["rv_custom"] = s.dropna().diff().rolling(20).std().reindex(s.index)
    if not d.at[date,"rv_custom"]>0:
        raise ValueError("Need 20 changes with positive risk at the query close")
    sig,_ = residuals(changes,d[["dlog"]].rename(columns={"dlog":"D"}),
                      d.rv_custom,"custom",d.index)
    d["gap_custom"] = sig.z
    # The standalone series occupies the primary slot in the design matrix.
    # Its gap is against the supplied broad dollar history.
    d["gap_D"] = sig.z
    if Path(rule).is_file():
        if not horizon or horizon<1:
            raise ValueError("Pass --sessions for the horizon of an external window rule")
        g = supplied_grid(rule,d.index,date)
        rule = "custom"
    else:
        if horizon is not None:
            raise ValueError("Only an external calendar needs --sessions")
        full = calendar(end=f"{date.year+1}-02-28")
        g = grid(rule,start=max(1990,d.index[0].year+1),stop=date.year-1,idx=full)
        g = g[g.end<date]
    f = []
    for h,z in g.groupby("h"):
        a = d.index.get_indexer(z.entry)
        end = d.index.get_indexer(z.end)
        assert (a>=0).all() and np.all(end-a==h), "driver file lacks required sessions"
        future = s.values[a[:,None]+np.arange(1,h+1)]
        path = (future/s.values[a,None]-1)*100 if units=="percent" else future-s.values[a,None]
        scale = d.rv_custom.values[a]*np.sqrt(h)
        valid = np.isfinite(path).all(axis=1)&(scale>0)
        down = np.where(path<=-scale[:,None],np.arange(h),h).min(axis=1)
        up = np.where(path>=scale[:,None],np.arange(h),h).min(axis=1)
        normalized = np.divide(path[:,-1],scale,out=np.full(len(z),np.nan),where=valid)
        f.append(z.assign(asset="custom",em=normalized,
                          c_lo=np.where(valid,down<up,np.nan),c_hi=np.where(valid,up<down,np.nan)))
    f = pd.concat(f)
    if f.loc[(f.Y==1)&(f.entry.dt.year>=2005),"em"].count()<2:
        raise ValueError("Need two completed annual anchors for walk-forward selection")
    return make(rule,date,data=d,frame=f,names=["custom"],horizon=horizon)


def year_weights(years,n,seed=SEED):
    """A single draw count applies to every date and asset in that year."""
    keys,inv = np.unique(years,return_inverse=True)
    count = np.random.default_rng(seed).multinomial(len(keys),np.ones(len(keys))/len(keys),size=n)
    return count[:,inv].astype(float)


def distribution_shift(obs,weights):
    """Location-family median. Preserve the empirical median at the first rung."""
    ok = np.isfinite(obs)
    if not ok.any():
        return np.full(len(weights),np.nan)
    ix = np.argsort(obs[ok])
    data = obs[ok][ix]
    w = weights[:,ok][:,ix]
    c = w.cumsum(axis=1)
    half = c[:,-1,None]/2
    l = np.argmax(c>=half,axis=1)
    r = np.argmax(c>half,axis=1)
    return np.where(half[:,0]>0,(data[l]+data[r])/2,np.nan)


def ladder(panel,mask,reps=NBOOT,variant="base",family="Y",remove=(),focus=None):
    """Block estimates and paired year draws. Intervals conditional on selected terms."""
    f = panel.train(remove)
    x,own,g = f.add_query(variant,family)
    yrs = f.a.dt.year.to_numpy()
    w = np.vstack([np.ones(len(yrs)),year_weights(yrs,reps)])
    weights = np.column_stack([w,np.zeros(len(w))])
    full = np.arange(len(f.names)) if focus is None else np.array([f.names.index(p) for p in focus])
    def predict(y):
        yq = np.concatenate([y,np.full((1,len(f.names),2),np.nan)],axis=0)
        all_ = model.refits(x,own,g,yq,weights,model.FULL)
        if mask in (1,3,7,15,31):
            selected = all_[:,:,int(mask).bit_length()-1:int(mask).bit_length()]
        else:
            selected = model.refits(x,own,g,yq,weights,mask)[:,:,-1:]
        return np.concatenate([all_,selected],axis=2)
    est = predict(f.y)
    touch = []
    for side in ["lo","hi"]:
        binary = f.matrix("c_"+side)
        prob = predict(np.stack([binary,np.zeros_like(binary)],axis=2))[...,0]
        if len(f.names)>1:
            ranges = np.where(f.matrix("range")==1,f.matrix(side),np.nan)
            intra = predict(np.stack([ranges,np.zeros_like(ranges)],axis=2))[...,0]
            for j,p in enumerate(f.names):
                if p in NY_FX or p=="DXY":
                    prob[:,j] = intra[:,j]
        touch.append(prob)
    total = np.maximum(1.,touch[0]+touch[1])
    out = []
    for j in full:
        p = f.names[j]
        vol = f.d.at[f.date,"rv_"+p]
        scale = vol*np.sqrt(f.h)
        med = distribution_shift(f.y[:,j,1],w)
        base = est[:,j,0,1]
        ok = np.isfinite(f.y[:,j,0])
        year = (f.clock.Y==1).values
        eligible = np.where(year & ok)[0]
        for k,stage in enumerate(model.NAMES+["selected"]):
            previous = k-1 if 0<k<5 else 0
            stats = dict(p=est[:,j,k,0],lo_first=touch[0][:,j,k]/total[:,j,k],
                         hi_first=touch[1][:,j,k]/total[:,j,k],
                         median_pct=(med+est[:,j,k,1]-base)*scale,
                         mean_em=est[:,j,k,1],delta=est[:,j,k,0]-est[:,j,previous,0])
            row = dict(asset=p,window=f.rule,stage=stage,as_of=f.date.date(),family=family,
                       h=f.h,scale_pct=scale,dates=int(ok.sum()),turns=len(eligible),
                       years=len(np.unique(yrs[ok])),mask=mask,draws=reps,
                       touch_clock="range" if p in NY_FX+["DXY"] else "close")
            for col,a in stats.items():
                row[col] = a[0]
                if reps:
                    row[col+"_l"],row[col+"_u"] = np.nanquantile(a[1:],[.025,.975])
            row["vs_fair"] = row["p"]-.5
            row["neither_or_tie"] = 1-row["lo_first"]-row["hi_first"]
            out.append(row)
    return pd.DataFrame(out)
