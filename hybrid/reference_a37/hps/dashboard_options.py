"""Optional statistics for the public dashboard, independent of research panel/anchor IDs.

The caller retains the raw replica row and merged option_* fields. All asset
prices/factors use local date labels, with exact, pairwise-matched trading dates.
The rate panel must contain already available annual percent rates, by currency.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Mapping

import numpy as np
import pandas as pd

from .fixed import (
    Blocks, bh as adjust_bh, block_inference, calibrated, centered_p,
    divergence_inference, legacy_calibration, placebo_pass, ratio, rng_for,
    shift_statistics, terminal_moves, wilson,
)
from .legacy import Leg, pair_windows, regime_matches


@dataclass(frozen=True)
class DashboardOptions:
    calibration: Literal["legacy","walk_forward"] = "legacy"
    strike: Literal["spot","forward"] = "spot"
    clocks: Literal["date","matched"] = "date"
    inference: Literal["wilson","block","nonoverlap"] = "wilson"
    bh: bool = False
    placebo: bool = False
    seed: int = 20261202
    draws: int = 500

    def __post_init__(self) -> None:
        allowed = {"calibration": ("legacy","walk_forward"), "strike": ("spot","forward"),
                   "clocks": ("date","matched"), "inference": ("wilson","block","nonoverlap")}
        for k, values in allowed.items():
            if getattr(self,k) not in values:
                raise ValueError(f"{k} must be one of {values}")
        if self.draws < 20:
            raise ValueError("draws must be >=20")


def _currency_pair(asset: str, metadata: pd.DataFrame | None) -> tuple[str,str] | None:
    """Explicit currency metadata takes precedence; infer conventional pairs only."""
    if metadata is not None and asset in metadata.index:
        row = metadata.loc[asset]
        cls = str(row.get("asset_class","")).lower()
        base, quote = row.get("base"), row.get("quote")
        if isinstance(base,str) and isinstance(quote,str) and base and quote:
            return base.upper(), quote.upper()
        if cls and cls not in {"fx","forex","currency","nan"}:
            return None
    from .basis import is_fx_pair
    if is_fx_pair(asset):
        code=asset.replace("/","").upper()
        return code[:3],code[3:]
    if metadata is not None and asset in metadata.index and str(metadata.loc[asset].get("asset_class","")).lower() in {"fx","forex","currency"}:
        # Missing FX identifiers must propagate as missing funding for this row.
        return "",""
    return None


def _factor(pair: tuple[str,str] | None, starts: pd.DatetimeIndex, ends: pd.DatetimeIndex,
            rates: pd.DataFrame | None) -> np.ndarray:
    if pair is None:
        return np.ones(len(starts))
    if rates is None or not set(pair) <= set(rates.columns):
        return np.full(len(starts),np.nan)
    tau = np.asarray((ends-starts).days,dtype=float)/365
    base = rates[pair[0]].reindex(starts).to_numpy(dtype=float)/100
    quote = rates[pair[1]].reindex(starts).to_numpy(dtype=float)/100
    return np.divide(1+quote*tau,1+base*tau,
                     out=np.full(len(starts),np.nan),where=(1+base*tau>0)&(1+quote*tau>0))


def _aligned(a: str, c: str, panel: pd.DataFrame, source: pd.DataFrame | None,
             metadata: pd.DataFrame | None, clocks: Mapping[str,str] | None,
             options: DashboardOptions) -> tuple[pd.DataFrame | None,str]:
    if options.clocks=="date":
        return panel,"exchange-local dates"
    if source is not None and a in source and c in source and _currency_pair(a,metadata) and _currency_pair(c,metadata):
        return source,"supplied common fixing"
    tags={}
    if metadata is not None and "fixing" in metadata:
        tags.update(metadata.fixing.dropna().to_dict())
    tags.update(clocks or {})
    tag=str(tags.get(a,"")).strip()
    disallowed = {"", "unknown","none","date","local","exchange-local", "nan", "unverified",
                  "exchange-local session close, yahoo ohlc close; split-adjusted, no distributions",
                  "same observation date; see both components"}
    if tag.lower() not in disallowed and tag==str(tags.get(c,"")).strip():
        return panel,tag
    return None,"no verified common fixing"


def _stream(pair: pd.DataFrame, anchor: Leg, candidate: str, table: str, t: int, years: int,
            start: pd.Timestamp, recent: pd.Timestamp, row: pd.Series, is_rate: bool,
            metadata: pd.DataFrame | None, rates: pd.DataFrame | None, options: DashboardOptions,
            target: float | None) -> pd.DataFrame:
    a,c = anchor.asset,candidate
    raw = pair[[a,c]].dropna().sort_index()
    if options.calibration=="legacy" and options.strike=="spot" and options.clocks=="date":
        cut = raw.loc[start:]
        w=pair_windows(cut[a],cut[c],t,anchor,Leg(c,row.direction,row.move,is_rate))
        w["move"],w["direction"]=row.move,row.direction
        w["ordinal"]=cut.index.get_indexer(w.index)
        return w
    if len(raw)<=t:
        return pd.DataFrame()
    dt, ex = raw.index[:-t],raw.index[t:]
    a_ret=terminal_moves(raw[a],t,anchor.rates)
    c_ret=terminal_moves(raw[c],t,is_rate)
    if options.strike=="forward":
        for ret,key in [(a_ret,a),(c_ret,c)]:
            fx=_currency_pair(key,metadata)
            if fx is not None:
                ret[:]=100*((1+ret/100)/_factor(fx,dt,ex,rates)-1)
    valid=np.isfinite(a_ret)&np.isfinite(c_ret)
    hit=a_ret*(1 if anchor.direction=="above" else -1)>=anchor.move
    ch=np.full(len(dt),np.nan)
    mov=np.full(len(dt),np.nan)
    direction=np.zeros(len(dt),dtype=int)
    eval_start = int(dt.searchsorted(start))
    if options.calibration=="legacy":
        calmask=valid & (dt >= (recent if table=="table2" else start))
        if not calmask.any():
            return pd.DataFrame()
        goal=hit[calmask].mean() if target is None else target
        sg,strike=legacy_calibration(c_ret[calmask],goal,is_rate)
        keep=valid & (dt>=start)
        mov[keep],direction[keep],ch[keep]=strike,sg,sg*c_ret[keep]>=strike
    else:
        for i in range(eval_start,len(dt),t):
            trainstart=dt[i]-pd.DateOffset(years=1 if table=="table2" else years)
            left, right=dt.searchsorted(trainstart), ex.searchsorted(dt[i],side="right")
            hist=np.flatnonzero(valid[left:right])+left
            if len(hist)<max(126,2*t):
                continue
            goal=hit[hist].mean() if target is None else target
            if not 0<goal<1:
                continue
            sg,strike=calibrated(c_ret[hist],float(goal))
            ix=np.arange(i,min(len(dt),i+t))
            ix=ix[valid[ix]]
            mov[ix],direction[ix],ch[ix]=strike,sg,sg*c_ret[ix]>=strike
    out=pd.DataFrame({"a":hit,"c":ch,"move":mov,"candidate_move":c_ret,"direction":np.where(direction>0,"above","below"),
                      "ordinal":np.arange(len(dt))},index=dt)
    return out.dropna(subset=["c"])


def _estimate(w: pd.DataFrame, anchor: str, candidate: str, t: int, table: str,
              start: pd.Timestamp, recent: pd.Timestamp, end: pd.Timestamp,
              states: pd.DataFrame | None, options: DashboardOptions,
              regime_date: pd.Timestamp | str | None) -> dict:
    if options.inference=="nonoverlap" and not w.empty:
        # Phase is defined on common trading dates, before missing funding/zero-date filters.
        w=w.loc[(w.ordinal-int(w.ordinal.iloc[0]))%t==0]
    step=1 if options.inference=="nonoverlap" else t
    full=w
    if table=="table2":
        w=w.loc[recent:]
    n=len(w)
    if not n:
        return {"option_status":"no valid matured windows","option_n":0,
                "option_n_eff":0.,"option_n_eff_method":"no trials"}
    ah=w.a.to_numpy(dtype=float)
    ch=w.c.to_numpy(dtype=float)
    joint=ah*ch
    k=int(ah.sum())
    j=int(joint.sum())
    joint_hr=float(joint.mean())
    ind=float(ch.mean())
    cond=float(j/k) if k else np.nan
    is_co=table=="comovers"
    raw=n if is_co else k
    estimate=joint_hr if is_co else cond
    rng=rng_for(options.seed,anchor,candidate,table,str(start.date()),t)
    blocks=Blocks.draw(n,step,options.draws,rng)
    s=block_inference(ah,ch,step,blocks)
    boot=blocks.sums(joint)/n
    feasible=0<j<n and n>=2*step and np.std(boot)>0
    if is_co:
        neff=min(n,joint_hr*(1-joint_hr)/boot.var(ddof=1)) if feasible else np.nan
        ci=np.quantile(boot,[.025,.975]) if feasible else (np.nan,np.nan)
    else:
        neff=s["n_eff"]
        ci=s["block_lo"],s["block_hi"]
    if options.inference=="wilson":
        ci=wilson(j,raw)
    elif options.inference=="nonoverlap":
        ci=wilson(j,raw)
    method="paired circular-block variance" if np.isfinite(neff) else "unidentified: sparse hits or degenerate block variance"
    if raw==0:
        neff, method=0.,"no trials"
    signed=w.loc[w.a.astype(bool),"candidate_move"].dropna().to_numpy()
    q25,median,q75=np.quantile(signed,[.25,.5,.75]) if len(signed) else (np.nan,np.nan,np.nan)
    p=s["block_p"] if options.bh else np.nan
    mask=w.index>=recent
    if options.placebo:
        uniforms=rng_for(options.seed,anchor,table,str(start.date()),"offsets").random(options.draws)
        pcond,pdiv,_,_=shift_statistics(ah,ch,mask,step,uniforms)
        pl=placebo_pass(cond-ind,pcond)[1]
    else:
        pl=np.nan
    # Report both periods using the same frozen or explicitly walk-forward decision stream.
    def hr(v):
        hits=v.a.sum()
        return float((v.a*v.c).sum()/hits) if hits else np.nan
    full_hr, recent_hr=hr(full),hr(full.loc[recent:])
    div=recent_hr-full_hr
    dp,dflag=np.nan,np.nan
    if options.bh:
        _,dp=divergence_inference(full.a.to_numpy(float),full.c.to_numpy(float),
                                  full.index>=recent,step,options.draws,rng)
    if options.placebo:
        _,pdiv,_,_=shift_statistics(full.a,full.c,full.index>=recent,step,uniforms)
        dflag=placebo_pass(div,pdiv)[1]
    reg, lift, rn = np.nan,np.nan,0
    if is_co:
        p,pl=np.nan,np.nan
        if states is not None and not states.empty:
            st=states.loc[:end]
            obs=st.dropna(thresh=3)
            if len(obs) or regime_date is not None:
                current=(st.reindex([pd.Timestamp(regime_date)]).iloc[0] if regime_date is not None else obs.iloc[-1])
                hist=st.shift(1) if options.calibration=="walk_forward" else st
                match=regime_matches(hist,current).reindex(w.index,fill_value=False).to_numpy(bool)
                rn=int(match.sum())
                reg=float(joint[match].mean()) if rn>10 else joint_hr
                lift=reg/joint_hr if joint_hr else 1.
                if rn>10 and rn<n:
                    contrast=reg-joint_hr
                    if options.bh and 0<joint[match].sum()<rn:
                        p=centered_p(ratio(blocks.sums(joint*match),blocks.sums(match))-boot,contrast)
                    if options.placebo:
                        _,_,pstate,_=shift_statistics(ah,ch,mask,step,uniforms,match/match.mean()-1)
                        pl=placebo_pass(contrast,pstate)[1]
    return {"option_status":"ok" if is_co or k else "no anchor hits",
            "option_hr":estimate, "option_cond_hr":cond,"option_individual_hr":ind,
            "option_lift":cond/ind if ind else np.nan,"option_joint_hr":joint_hr,
            "option_regime_hr":reg,"option_regime_lift":lift,"option_regime_n":rn,
            "option_n":raw,"option_windows":n,"option_n_eff":float(neff),
            "option_n_eff_method":method,"option_lo":ci[0],"option_hi":ci[1],
            "option_p25":q25,"option_median":median,"option_p75":q75,
            "option_full_hr":full_hr,"option_recent_hr":recent_hr,
            "option_divergence_pp":100*div,"option_p":p,"option_placebo":pl,
            "option_div_p":dp,"option_div_placebo":dflag,
            "option_last_direction":w.direction.iloc[-1],"option_last_move":w.move.iloc[-1]}


def augment(frame: pd.DataFrame, *, table: str, prices: pd.DataFrame, anchor: Leg,
            tenor: int, years: int, asof: pd.Timestamp, rate_assets: set[str],
            options: DashboardOptions, rate_panel: pd.DataFrame | None=None,
            fixing_panel: pd.DataFrame | None=None, regimes: pd.DataFrame | None=None,
            clocks: Mapping[str,str] | None=None, metadata: pd.DataFrame | None=None,
            named_prices: pd.DataFrame | None=None, target: float | None=None,
            full_from: pd.Timestamp | None=None, regime_date: pd.Timestamp | str | None=None) -> pd.DataFrame:
    """Add, independently rank, and flag option results without discarding base rows.

    asof is the last included close. full_from is the baseline's first inclusive
    date. prices must use the same quote convention as the base output. An explicit
    named_prices can supply correctly oriented quotes when a quote fix is selected.
    Shared fixings and private clock tags are supplied as sources; no online calls.
    """
    if table not in {"table1","table2","comovers"} or tenor<=0 or years<=0:
        raise ValueError("invalid table, tenor or years")
    if target is not None and not 0<=target<=1:
        raise ValueError("target must be in [0,1]")
    if frame.empty:
        return frame.copy()
    end=pd.Timestamp(asof)
    start=pd.Timestamp(full_from) if full_from is not None else end-pd.DateOffset(years=years)
    recent=end-pd.DateOffset(years=1)
    if named_prices is not None and (options.strike=="forward" or options.clocks=="matched"):
        selected_prices=named_prices
    else:
        selected_prices=prices
    out=[]
    for _,row in frame.iterrows():
        c=row.candidate
        panel,label=_aligned(anchor.asset,c,selected_prices,fixing_panel,metadata,clocks,options)
        res={"candidate":c,"option_clock":label}
        if panel is None or c not in panel or anchor.asset not in panel:
            res.update(option_status=label if panel is None else "price unavailable",
                       option_n=0,option_n_eff=0.,option_n_eff_method="no trials")
        else:
            w=_stream(panel.loc[:end],anchor,c,table,tenor,years,start,recent,row,c in rate_assets,
                      metadata,rate_panel,options,target)
            if w.empty:
                res.update(option_status="no valid funding or matured calibration windows",option_n=0,
                           option_n_eff=0.,option_n_eff_method="no trials")
            else:
                res.update(_estimate(w,anchor.asset,c,tenor,table,start,recent,end,regimes,options,regime_date))
        out.append(res)
    add=pd.DataFrame(out)
    default_cols=("option_hr option_joint_hr option_regime_hr option_regime_lift option_lo option_hi "
                  "option_p option_placebo option_divergence_pp option_div_p option_div_placebo "
                  "option_full_hr option_recent_hr option_individual_hr option_cond_hr option_lift option_p25 option_median option_p75").split()
    for name in default_cols:
        if name not in add:
            add[name]=np.nan
    score=add.option_regime_lift if table=="comovers" else add.option_hr
    add["option_rank"]=score.rank(ascending=False,method="first")
    add["option_q"]=adjust_bh(add.option_p) if options.bh else np.nan
    add["option_div_q"]=adjust_bh(add.option_div_p) if options.bh else np.nan
    return frame.merge(add,on="candidate",how="left",validate="one_to_one")
