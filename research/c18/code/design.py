"""C18 clocks, entry-only predictors, fixed-weight paths and residual accounting."""
from dataclasses import dataclass
from functools import cached_property

import numpy as np
import pandas as pd

from acquire import END, ASIA, G10, INV, NY_FX, TABLES, saved
from feeds import DAY, build, calendar, clock, table

ASSETS = ["D"] + G10 + ["DXY"] + ASIA
SHOW = ["D", "USDNOK", "USDSGD", "USDSEK"]
FLAGS = ["SPXabove","DXYabove","US10above","flat","flatter","lowVIX","lowBond","lowFX"]
PARTNERS = ["SPX","front","US10","Brent","Gold"]
LINKS = [k+str(h) for h in [5,21] for k in PARTNERS]
RULES = ["W1","W1b","W2"]
DAYINDEX = calendar()
SIGN = pd.Series({p:-1. if p in INV else 1. for p in ASSETS})
SEED = 261226
NBOOT = 2000
NDRAW = 2000


def dates(y, w, idx=DAYINDEX):
    e = clock(pd.Timestamp(y,12,31))
    if w == "W1":
        return clock(pd.Timestamp(y,12,24)), e
    if w == "W1b":
        return idx[idx.searchsorted(pd.Timestamp(y,12,26))], e
    if w == "W2":
        return e, clock(pd.Timestamp(y+1,1,8))
    side, n = w.split(":")
    pos = idx.get_loc(e)
    assert side in ("pre","post") and 1 <= int(n) <= 15
    return (idx[pos-int(n)],e) if side == "pre" else (e,idx[pos+int(n)])


def length(y, w, idx=DAYINDEX):
    a,b = dates(y,w,idx)
    return idx.get_loc(b) - idx.get_loc(a)


def grid(w, start=1990, stop=2025, idx=DAYINDEX):
    """Pack backwards from each month-end or forwards from it. No shared return."""
    post = w == "W2" or w.startswith("post:")
    endpoints = pd.Series(np.arange(len(idx)),index=idx).groupby(idx.to_period("M")).max()
    rows = []
    for j,(per,anchor) in enumerate(endpoints.items()):
        y = per.year
        if not start <= y <= stop:
            continue
        h = length(y,w,idx)
        bound = endpoints.iloc[j+1 if post else j-1]
        for k in range(abs(anchor-bound)//h):
            a = anchor+k*h if post else anchor-(k+1)*h
            if idx[a].year != y:
                # Only the Dec->Jan anchor belongs to the earlier year. January controls
                # are dated and grouped by their actual entry year below.
                if idx[a].year > stop:
                    continue
            rows.append((idx[a],idx[a+h],h,int(k==0),int(k==0 and per.month%3==0),
                         int(k==0 and per.month==12),str(per)))
    d = pd.DataFrame(rows,columns="entry end h M Q Y period".split()).sort_values("entry").reset_index(drop=True)
    d = d[d.entry.dt.year.between(start,stop)].reset_index(drop=True)
    assert d.entry.is_unique and (d.end.iloc[:-1].values <= d.entry.iloc[1:].values).all()
    for year in range(start,stop+1):
        z = d[(d.Y==1) & (d.entry.dt.year==year)]
        assert len(z)==1 and (z.entry.iat[0], z.end.iat[0]) == dates(year,w,idx)
    return d


def writezip(frame, file):
    frame.to_csv(TABLES / (file+".csv.gz"), index=False, float_format="%.12g",
                 compression={"method":"gzip","compresslevel":6,"mtime":0})


def asof(s, idx, lag=0, maxdays=6):
    """State only. Do not call for target endpoints."""
    s = s.dropna().sort_index()
    target = idx - lag*DAY
    hit = s.index.get_indexer(target,method="pad",tolerance=pd.Timedelta(days=maxdays))
    val = s.iloc[np.maximum(hit,0)].to_numpy().copy().astype(float)
    val[hit<0] = np.nan
    return pd.Series(val,index=idx)


def native_vol(s):
    a = np.log(s.dropna()).diff()*100
    return a.rolling(20).std().reindex(s.index)


def basket(prices, strict=True):
    """One unit gross exposure, equal ex ante risk weights. No EUR backcast."""
    a = prices[G10]
    if not strict:
        a = a.dropna()
    r = np.log(a).diff().mul(SIGN[G10])*100
    inv = 1/r.rolling(20).std().replace(0,np.nan)
    wt = inv.div(inv.sum(axis=1,min_count=9),axis=0)
    mat = np.lib.stride_tricks.sliding_window_view(r.values,20,axis=0)
    v = np.einsum("ijk,ij->ik",mat,wt.values[19:]).std(axis=1,ddof=1)
    rv = pd.Series(v,index=a.index[19:]).reindex(prices.index)
    ret = (r*wt.shift()).sum(axis=1,min_count=9).reindex(prices.index)
    return wt.reindex(prices.index),rv,ret


@dataclass
class Tape:
    px: pd.DataFrame
    hl: dict
    noon: pd.DataFrame
    controls: dict

    @cached_property
    def ix(self):
        return self.px.index

    @cached_property
    def weight(self):
        return basket(self.px)

    @cached_property
    def noon_weight(self):
        return basket(self.noon,False)

    @cached_property
    def vols(self):
        v = self.px.apply(native_vol)
        v["D"] = self.weight[1]
        return v

    @cached_property
    def noon_vols(self):
        v = self.noon.apply(native_vol)
        v["D"] = self.noon_weight[1]
        return v

    @cached_property
    def market(self):
        c = self.controls
        a = pd.DataFrame(index=self.ix)
        for name, series in c.items():
            a[name] = asof(series,self.ix,lag=int(name in ("UK2","JP2","DE2","EU2")))
        a["DXY"] = asof(self.px.DXY,self.ix)
        a["FX"] = self.vols.D
        # The Treasury quotes are decimal percentage points. Preserve exact
        # bp equality at both the level and change thresholds.
        a["slope"] = ((a.US10-a.US2)*100).round(8)
        a["US10rv"] = a.US10.diff().rolling(20).std()*100
        # German two-year until 2004, then the C12 AAA euro zero.
        eu = a.DE2.where(a.index.year < 2005,a.EU2)
        a["front"] = (a.US2-(a.UK2+a.JP2+eu)/3)*100
        return a

    def regimes(self, ma=50, q=.5):
        a = self.market
        u = pd.DataFrame(index=self.ix)
        for k in ["SPX","DXY","US10"]:
            native = self.px.DXY.dropna() if k=="DXY" else self.controls[k].dropna()
            avg = asof(native.rolling(ma).mean(),self.ix)
            u[k+"above"] = (a[k]-avg)*100 if k=="US10" else 100*(a[k]/avg-1)
        u["flat"] = 50-a.slope
        u["flatter"] = -a.slope.diff(63)

        def relative(s):
            return np.log(s.shift().rolling(252).quantile(q)/s)
        u["lowVIX"] = asof(relative(self.controls["VIX"].dropna()),self.ix)
        u["lowBond"] = asof(relative(self.controls["MOVE"].dropna()),self.ix)
        cutoff = u.lowBond.first_valid_index()
        u.loc[u.index<cutoff,"lowBond"] = relative(a.US10rv)
        u["lowFX"] = relative(a.FX)
        assert list(u)==FLAGS
        return u.mask(u.abs()<1e-12,0.)

    @cached_property
    def moves(self):
        v = self.market[PARTNERS].copy()
        for k in PARTNERS:
            v[k] = v[k].diff() if k in ["US10","front"] else np.log(v[k]).diff()*100
        # No change across a change of proxy.
        v.loc[v.index[v.index.year==2005][0],"front"] = np.nan
        return v

    @cached_property
    def drivers(self):
        u = self.regimes()
        for h in [5,21]:
            for k in PARTNERS:
                if k=="front":
                    u[k+str(h)] = self.moves[k].rolling(h).sum()
                else:
                    native = self.controls[k].dropna()
                    value = native.diff(h) if k=="US10" else np.log(native).diff(h)
                    u[k+str(h)] = asof(100*value,self.ix)
        u["dlog"] = self.weight[2]
        u["spxlog"] = self.moves.SPX
        u["SPX"] = self.market.SPX
        for p in ASSETS:
            u["rv_"+p] = self.vols[p]
        return u

    def prices(self,p,noon=False):
        x = self.noon if noon else self.px
        return x[G10].copy() if p=="D" else x[[p]].copy()

    def path(self,p,entries,h,noon=False):
        """All requested horizons use the fixed entry weights and volatility."""
        prices = self.prices(p,noon)
        i = self.ix.get_indexer(entries)
        assert (i>=0).all() and (i+h<len(self.ix)).all()
        v = (self.noon_vols if noon else self.vols)[p].values[i]
        w = (self.noon_weight if noon else self.weight)[0].values[i] if p=="D" else np.ones((len(i),1))
        w = w*SIGN[prices.columns].values
        window = prices.values[i[:,None]+np.arange(h+1)]
        paths = 100*np.einsum("ijk,ik->ij",window[:,1:]/window[:,:1]-1,w)
        scale = v*np.sqrt(h)
        observed = np.isfinite(paths).sum(axis=1)
        valid = (scale>0) & np.isfinite(paths[:,-1])
        strict = not noon and (p=="D" or p in NY_FX)
        if strict:
            valid &= observed==h
        step = np.arange(1,h+1)
        out = pd.DataFrame(index=entries)
        out["pct"] = paths[:,-1]
        out["em"] = paths[:,-1]/np.where(scale>0,scale,np.nan)
        out["scale"] = scale
        out["observed"] = observed
        out["noon"] = int(noon)

        def extrema(low,high,prefix):
            l = np.where(low <= -scale[:,None]+1e-10,step,h+1).min(axis=1)
            r = np.where(high >= scale[:,None]-1e-10,step,h+1).min(axis=1)
            out[prefix+"lo"] = (l<r).astype(int)
            out[prefix+"hi"] = (r<l).astype(int)
            out[prefix+"tie"] = ((l==r)&(l<=h)).astype(int)
            out[prefix+"hit_lo"] = (l<=h).astype(int)
            out[prefix+"hit_hi"] = (r<=h).astype(int)
            out[prefix+"against_short"] = np.maximum(0,np.fmax.reduce(high,axis=1))
            out[prefix+"against_long"] = np.maximum(0,-np.fmin.reduce(low,axis=1))

        extrema(paths,paths,"c_")
        has = np.zeros(len(i),bool)
        low,high = paths.copy(),paths.copy()
        if p in self.hl and not noon:
            ranges = self.hl[p].values[i[:,None]+step]
            has = np.isfinite(ranges).all(axis=(1,2)) & (ranges[:,:,0]>ranges[:,:,1]).all(axis=1)
            t = (ranges/window[:,:1,:]-1)*100*SIGN[p]
            low[has] = t.min(axis=2)[has]
            high[has] = t.max(axis=2)[has]
        extrema(low,high,"")
        out["range"] = has.astype(int)
        return out.where(valid[:,None].repeat(out.shape[1],axis=1))

    def outcomes(self, dateset, targets=ASSETS):
        # Do not graft a fix onto a NY path. Before 2005 use a separate full
        # H.10 path if the NY series or its volatility is not available.
        blocks = []
        for h,sub in dateset.groupby("h"):
            t = pd.DatetimeIndex(sub.entry)
            for p in targets:
                a = self.path(p,t,h)
                old = (t.year<2005) & a.pct.isna().values
                if old.any() and (p in G10+["D","USDSGD","USDTHB"]):
                    b = self.path(p,t[old],h,True)
                    a.loc[t[old]] = b
                a["asset"] = p
                a["entry"] = t
                blocks.append(a)
        out = pd.concat(blocks,ignore_index=True)
        return out.merge(dateset,on="entry",validate="m:1").sort_values(["entry","asset"])

    def early_check(self,w):
        g = grid(w,stop=2004)
        g = g[g.Y==1]
        frames = []
        for h,d in g.groupby("h"):
            t = pd.DatetimeIndex(d.entry)
            for p in G10+["D","USDSGD","USDTHB"]:
                for noon in [False,True]:
                    a = self.path(p,t,h,noon)
                    frames.append(a.assign(asset=p, source="H10" if noon else "NY",
                                           entry=t, window=w))
        return pd.concat(frames).reset_index(drop=True).merge(g,on="entry")

    def reference(self,p):
        if p=="D":
            return self.weight[2], self.moves, self.vols.D
        close = self.px[p].dropna()
        lag = int(p not in NY_FX)
        # The hedge at an early fixing is the last completed NY basket.
        d = self.weight[2].shift(lag)
        xd = d.fillna(0).cumsum().reindex(close.index).diff()
        missed = d.isna().cumsum().reindex(close.index).diff()
        xd = xd.where(missed==0)
        return (np.log(close).diff()*100*SIGN[p], xd.to_frame("D"),
                self.vols[p].reindex(close.index))

    def gaps(self,p):
        y,x,vol = self.reference(p)
        return residuals(y,x,vol,asset=p,
                         ix=self.ix,fix_weights=self.weight[0] if p=="D" else None,
                         spot=self.px[G10] if p=="D" else None)


def residuals(y,x,vol,asset,ix,fix_weights=None,spot=None):
    """Trailing OLS from 250 complete daily changes, closed before the run-up.
    Orthogonal projection of 21-session changes, scaled with entry risk.
    """
    n,k = len(y), x.shape[1]
    y = y.reindex(x.index)
    vol = vol.reindex(x.index)
    std = x.rolling(20).std()
    xs = x/std.replace(0,np.nan)
    ys = y/vol.replace(0,np.nan)
    valid = (np.isfinite(xs).all(axis=1)&np.isfinite(ys)).values
    ids = np.where(valid)[0]
    X,Y = xs.values[ids],ys.values[ids]
    beta = np.full((n,k),np.nan)
    if len(ids)>=250:
        def win(v):
            return np.diff(np.concatenate([np.zeros_like(v[:1]),v.cumsum(axis=0)])[np.arange(
                len(v)+1-250)[:,None]+[0,250]],axis=1).squeeze(axis=1)
        xx,xy = win(X[:,:,None]*X[:,None,:]),win(X*Y[:,None])
        s = win(X)
        xx -= s[:,:,None]*s[:,None,:]/250
        xy -= s*win(Y)[:,None]/250
        coef = np.linalg.solve(xx+1e-10*np.eye(k),xy[...,None])[...,0]
        j = np.searchsorted(ids,np.arange(n)-21,side="right")-250
        ok = (j>=0)
        ok &= (np.arange(n)-ids[j.clip(min=0)])<=300
        beta[ok] = coef[j[ok]]
    a = y.rolling(21).sum()/vol
    if spot is not None:
        a = (100*np.log(spot/spot.shift(21))*SIGN[G10]*fix_weights).sum(axis=1,min_count=9)/vol
    b = (x.rolling(21).sum()/std).values
    e = (a - np.sum(beta*b,axis=1))/np.sqrt(21)
    hist = e.shift().rolling(504,min_periods=420)
    sig = hist.std().replace(0,np.nan)
    z = (e-hist.mean())/sig
    signals = pd.DataFrame({"z":z,"residual":e,"sigma":sig,
                            "center":hist.mean(),"n_z":hist.count(),"raw_target":a/np.sqrt(21),
                            "raw_hedge":np.sum(beta*b,axis=1)/np.sqrt(21)})
    for j,c in enumerate(x.columns):
        signals["beta_"+c] = beta[:,j]
    events = []
    # Evaluate every signal, including censored tails. The absolute gap is
    # measured from the pre-entry rolling mean, and never re-estimated in flight.
    for i in np.flatnonzero(z.abs().values>=1.5):
        if x.index[i].year<1990:
            continue
        r = dict(asset=asset,entry=x.index[i],z=z.iat[i],sign="rich" if z.iat[i]>0 else "cheap",
                 gap=abs(z.iat[i])*sig.iat[i],sigma=sig.iat[i])
        if i+21>=n or (x.index[i+21]-x.index[i]).days>42:
            events.append(r)
            continue
        sl = slice(i+1,i+22)
        dy = y.values[sl].cumsum()/vol.iat[i]
        if spot is not None:
            dy = (np.log(spot.values[sl]/spot.values[i])@(SIGN[G10]*fix_weights.iloc[i]).values)*100/vol.iat[i]
        dx = (np.cumsum(x.values[sl],axis=0)/std.values[i])@beta[i]
        if not (np.isfinite(dy).all() and np.isfinite(dx).all()):
            events.append(r)
            continue
        side = np.sign(z.iat[i])
        target = -side*dy/np.sqrt(21)
        hedge = side*dx/np.sqrt(21)
        net = target+hedge
        r.update(end21=x.index[i+21],target_21=target[-1],hedge_21=hedge[-1],
                 net_21=net[-1],never21=int(net.max()<r["gap"]))
        for h in [1,2,3,4,5,6,21]:
            r[f"catch_{h}"] = net[h-1]*np.sqrt(21/h)
            r[f"positive_{h}"] = int(net[h-1]>0)
            r[f"target_{h}_em"] = target[h-1]*np.sqrt(21/h)
            r[f"hedge_{h}_em"] = hedge[h-1]*np.sqrt(21/h)
        for frac,tag in [(.5,"half"),(1,"full")]:
            touch = np.flatnonzero(net>=frac*r["gap"])
            if len(touch):
                j = touch[0]
                share = target[j]/net[j]
                weak = share if side<0 else 1-share
                r.update({tag+"_days":j+1,tag+"_date":x.index[i+j+1],
                          tag+"_target":target[j],tag+"_hedge":hedge[j],
                          tag+"_target_share":share,tag+"_hedge_share":1-share,
                          tag+"_weak_share":weak,tag+"_strong_share":1-weak})
        events.append(r)
    return signals.reindex(ix),pd.DataFrame(events)


def reconcile(tape, panels):
    """Validate reused source levels and matching D10b subwindow closes."""
    old = saved("d10b","events")
    out = []
    for w, prior in [("W1","Dec24"),("W2","Jan")]:
        a = panels[w].query("Y == 1 and entry.dt.year >= 2005",engine="python").copy()
        a["entry"] = a.entry.dt.strftime("%Y-%m-%d")
        b = old[(old.window==prior)&(old.start_year>=2005)][["asset","entry","level","exit","ret"]]
        d = a.merge(b,on=["asset","entry"])
        for p,g in d.groupby("asset"):
            out.append(dict(test="D10b "+prior,asset=p,n=g.pct.notna().sum(),
                            max_error_pct=(g.pct-g.ret).abs().max()))
    for topic, file, field in [("d10","t06_events","pre"),("d10b","targets","pre")]:
        a = saved(topic,file)
        for p,g in a[a.asset.isin(NY_FX+["DXY"])].groupby("asset"):
            price = tape.px[p].reindex(pd.to_datetime(g[field])).values
            out.append(dict(test=topic+" "+file,asset=p,n=np.isfinite(price).sum(),
                            max_error_pct=np.nanmax(abs(100*(price/g.level.values-1)))))
    table("reconciliation",out)


def construct():
    inherited = saved("d10b","ranking")
    assert list(inherited[(inherited.n==21)&inherited.asset.isin(NY_FX)].asset.head(3))==SHOW[1:]
    tape = Tape(*build())
    drivers = tape.drivers.copy()
    for ma,q,tag in [(40,.5,"ma40"),(100,.5,"ma100"),(50,.4,"q40"),(50,.6,"q60")]:
        u = tape.regimes(ma,q)
        for flag in (FLAGS[:3] if ma!=50 else FLAGS[-3:]):
            drivers[tag+"_"+flag] = u[flag]
    gaps,logs = [], []
    for p in ASSETS:
        sig,events = tape.gaps(p)
        drivers["gap_"+p] = sig.z
        gaps.append(events)
        logs.append(sig.loc[END].to_dict() | dict(asset=p,as_of=END))
        if p=="D":
            logret = tape.weight[2]
        else:
            logret = np.log(tape.px[p]).diff()*SIGN[p]*100
        drivers["rho_"+p] = logret.rolling(63,min_periods=42).corr(drivers.spxlog)
    writezip(drivers.rename_axis("date").reset_index(),"drivers")
    table("current_gaps",logs)
    ledger = pd.concat(gaps,ignore_index=True)
    ledger = ledger.join(drivers[FLAGS],on="entry")
    lagged = ~ledger.asset.isin(NY_FX+["D"])
    ledger.loc[lagged,FLAGS] = drivers[FLAGS].shift().reindex(ledger.loc[lagged,"entry"]).values
    writezip(ledger,"gap_events")
    panels = {w:tape.outcomes(grid(w)) for w in RULES}
    reconcile(tape,panels)
    table("early_clocks",pd.concat([tape.early_check(w) for w in RULES]))
    for w,d in panels.items():
        writezip(d,"grid_"+w)
    prices = tape.market.loc[END].to_dict()
    table("snapshot",[dict(as_of=END) | prices | drivers.loc[END].to_dict()])
    table("basket", [dict(asset=p,day=END,weight=tape.weight[0].at[END,p],
                          daily_vol_pct=tape.vols.at[END,p],usd_sign=SIGN[p]) for p in G10])
    t = tape.ix[(tape.ix.year>=1990)&(tape.ix.year<=2025)]
    paths = []
    for h in sorted(set(length(y,w) for y in range(2005,2027) for w in RULES)):
        paths.append(tape.path("D",t,h)[["em"]].assign(entry=t,h=h,end=tape.ix[tape.ix.get_indexer(t)+h]))
    writezip(pd.concat(paths),"daily_D")
    for w in RULES:
        h = length(2026,w)
        t = tape.ix[(tape.ix.year>=1990)&(tape.ix.year<=2025)]
        t = t[tape.ix[tape.ix.get_indexer(t)+h]<=END]
        d = pd.DataFrame({"entry":t,"end":tape.ix[tape.ix.get_indexer(t)+h],"h":h})
        day = tape.outcomes(d)
        # Keep the full daily scan in the cache. Publish the exact inputs to
        # the spaced matches, plus all D paths needed to replay the walk.
        from analog import neighbours
        chosen = neighbours(drivers,t,END,200)
        take = day.entry.isin(chosen.entry) | day.asset.eq("D")
        writezip(day[take],"daily_"+w)


if __name__ == "__main__":
    construct()
