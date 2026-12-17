"""Part 2. FX, other FX and market changes on identical-date pairs."""
from __future__ import annotations

from functools import lru_cache
import argparse
import numpy as np
import pandas as pd

from association import conditional,corr
from panel import LOCAL,wide
from positioning import FX
from regimes import CURRENCIES,axis,crowded
from snapshots import CACHE


@lru_cache(2)
def changes(freq):
    dates = axis() if freq=="D" else axis()[axis().weekday==4]
    m = wide("markets").reindex(dates)
    fx = wide("fx").reindex(dates)
    strict = np.log(wide("fx_strict").reindex(dates)).diff().notna()
    moves = np.log(fx).diff()
    for asset in m.columns:
        if asset=="VIX" or asset.endswith(("2Y","3M","10Y")):
            moves[asset] = m[asset].diff() * (1 if asset=="VIX" else 100)
        else:
            moves[asset] = np.log(m[asset].where(m[asset]>0)).diff()
    return moves,strict


def drivers(pair,moves):
    country = CURRENCIES[pair]
    _,index,rate = LOCAL[country]
    yield "US2Y","US2Y",moves.US2Y
    if country!="USA":
        if rate:
            yield "spread",rate+"-US2Y",moves[rate]-moves.US2Y
        else:
            yield "spread","unavailable",pd.Series(np.nan,index=moves.index)
    yield "SPX","SPX",moves.SPX
    if index!="SPX":
        yield "local_equity",index,moves[index]
    for other in ["VIX","BRENT","GOLD",*FX]:
        if pair!=other:
            yield other,other,moves[other]


def sample(pair,freq):
    masks = pd.read_csv(CACHE/"states"/f"{pair}_{freq}.csv",index_col="date",parse_dates=["date"])
    moves, strict = changes(freq)
    assert masks.index.equals(moves[pair].dropna().index)
    for slot,sym,delta in drivers(pair,moves):
        fields = dict(pair=pair,freq=freq,driver=slot,instrument=sym)
        joint = (strict[pair] & strict[sym]) if sym in FX else strict[pair]
        ok = moves[pair].notna() & delta.notna()
        x,y = moves[pair][ok].to_numpy(),delta[ok].to_numpy()
        joint = joint[ok].to_numpy()
        a = masks.reindex(moves.index[ok])
        yield fields,x,y,a,joint


def cell_rows(pair,freq):
    basis = {k:crowded(pair,k).basis.iloc[0] for k in ("lev","am","nc")}
    for fields,x,y,a,strict in sample(pair,freq):
        r_all = corr(x,y)
        for name,flag in a.items():
            take = flag.notna().to_numpy()
            on = flag[take].eq(1).to_numpy()
            d = conditional(x[take],y[take],on,20 if freq=="D" else 4)
            d.update(n_all=len(x),r_all=r_all,n_strict=int(strict[take][on].sum()))
            # Full-history sensitivity, using that history's variance as denominator.
            if np.isfinite(d["r"]) and np.isfinite(r_all):
                from association import adjust
                adj = adjust(d["r"],x[take][on].var(ddof=1),x.var(ddof=1))
                d.update(diff_all=d["r"]-r_all,fr_diff_all=adj-r_all)
            if fields["instrument"]=="unavailable":
                d["reason"]="no_curve"
            yield dict(**fields,regime=name,basis=basis.get(name.split("_")[0],""),**d)


def run(start,step):
    from freeze import verify
    verify()
    for pair in FX[start::step]:
        z = pd.DataFrame(r for f in ("D","W") for r in cell_rows(pair,f))
        z.to_csv(CACHE/f"fx_results_{pair}.csv",index=False)
        print(pair,len(z),"cells",flush=True)
    if step==1:
        combine()


def combine():
    from freeze import verify
    verify()
    z = pd.concat([pd.read_csv(CACHE/f"fx_results_{a}.csv",low_memory=False) for a in FX],ignore_index=True)
    assert not z.duplicated(["pair","freq","driver","regime"]).any()
    z.to_csv(CACHE/"fx_regime_corr.csv",index=False)
    print("FX rows",len(z))


if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--start",type=int,default=0)
    p.add_argument("--step",type=int,default=1)
    p.add_argument("--combine",action="store_true")
    arg=p.parse_args()
    if arg.combine:
        combine()
    else:
        run(arg.start,arg.step)
