"""Dashboard API. Rates are fractions, divergences pp, and signed moves percent/bp.

scan_source accepts any hps.sources provider; scan accepts an already normalized
wide date-indexed price frame. Each correction is opt-in. Legacy rows retain the
complete eligible daily sample, irrespective of the correction's coverage.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import asdict
from datetime import date, datetime
import json
from pathlib import Path
from typing import Any, Literal

import numpy as np
import pandas as pd

from .data import legacy_panel
from .dashboard_options import DashboardOptions, augment
from .sources import PriceSource, load_source
from .fixed import hac_se
from .legacy import (Leg, _rates, classify_regimes, co_mover_scan, dual_period_scan,
                     pair_windows, regime_matches)

Scanner = Literal["both","conditional","comovers"]


def _json_safe(x: Any) -> Any:
    if x is None or x is pd.NA or x is pd.NaT:
        return None
    if isinstance(x, Mapping):
        return {str(k): _json_safe(v) for k,v in x.items()}
    if isinstance(x, (tuple,list,np.ndarray)):
        return [_json_safe(v) for v in x]
    if isinstance(x, (pd.Timestamp,datetime,date)):
        return pd.Timestamp(x).date().isoformat()
    if isinstance(x, (bool,np.bool_)):
        return bool(x)
    if isinstance(x, (int,np.integer)):
        return int(x)
    if isinstance(x, (float,np.floating)):
        return float(x) if np.isfinite(x) else None
    return x


def dumps(result: Mapping[str,Any]) -> str:
    """Compact strict JSON, without NaN/Infinity or platform-specific reprs."""
    return json.dumps(_json_safe(result), allow_nan=False, ensure_ascii=False, separators=(",",":"))


def _clean_prices(frame: pd.DataFrame) -> pd.DataFrame:
    if not isinstance(frame,pd.DataFrame) or frame.empty:
        raise ValueError("prices must be a nonempty DataFrame")
    data = frame.copy()
    data.index = pd.DatetimeIndex(pd.to_datetime(data.index,errors="raise"))
    if data.index.tz is not None:
        data.index = data.index.tz_localize(None)
    if not data.index.equals(data.index.normalize()):
        raise ValueError("Expected daily observation labels, not intraday timestamps")
    if not data.index.is_unique or not data.columns.is_unique:
        raise ValueError("Duplicate date labels or asset IDs")
    return data.sort_index().apply(pd.to_numeric, errors="raise").replace([np.inf,-np.inf],np.nan)


def _effective(numerator: np.ndarray, denominator: np.ndarray, tenor: int) -> tuple[float|None,str|None]:
    n = int(denominator.sum())
    if not n:
        return None, "empty denominator"
    p = numerator.sum()/n
    if not 0 < p < 1:
        return None, "all hits or all misses"
    if len(denominator)<2*tenor:
        return None, "fewer than two tenor-length blocks"
    influence=(numerator-p*denominator)/denominator.mean()
    se=hac_se(influence,tenor-1)
    if not np.isfinite(se) or se<=0:
        return None,"HAC variance unavailable"
    return float(min(n,p*(1-p)/(se*se))),None


def _summary(w: pd.DataFrame, tenor: int, *, joint_display: bool=False) -> dict:
    stats=_rates(w)
    a,c=w.a.to_numpy(dtype=float),w.c.to_numpy(dtype=float)
    j=a*c
    ones=np.ones(len(w))
    cn,c_reason=_effective(j,a,tenor)
    jn,j_reason=_effective(j,ones,tenor)
    i_eff,_=_effective(c,ones,tenor)
    hits=stats["anchor_hits"]
    ci=stats["joint_ci"] if joint_display else stats["ci"]
    return dict(n_windows=len(w),n=len(w) if joint_display else hits,
                n_eff=jn if joint_display else cn,
                n_eff_scope="joint HR" if joint_display else "conditional HR",
                n_eff_reason=j_reason if joint_display else c_reason,
                anchor_hits=hits, both_hits=stats["both_hits"], candidate_hits=stats["candidate_hits"],
                cond_hr=stats["cond_hr"], individual_hr=stats["individual_hr"],joint_hr=stats["joint_hr"],
                lift=stats["lift"], wilson_lo=ci[0],wilson_hi=ci[1],
                cond_n_eff=cn,joint_n_eff=jn,individual_n_eff=i_eff,
                p25=stats["p25"],median=stats["median"],p75=stats["p75"],
                green=stats["green"] if not joint_display else len(w)>=30,
                cond_defined=bool(hits),observation_start=w.index[0] if len(w) else None,
                last_matured_start=w.index[-1] if len(w) else None,
                last_expiry=w.expiry.iloc[-1] if len(w) else None)


def _states(frame: pd.DataFrame) -> pd.DataFrame:
    def proxy(k: str) -> pd.Series:
        return frame[k] if k in frame else pd.Series(np.nan,index=frame.index)
    return classify_regimes(*[proxy(k) for k in ("DXY","VIX","US10Y","US2Y","SPX")])


def scan(prices: pd.DataFrame, anchor: Leg, tenor: int, years: int,
         as_of: str | pd.Timestamp | None=None, *, scanner: Scanner="both",
         rate_assets: Iterable[str]=(), candidates: Iterable[str]|None=None,
         target: float|None=None, metadata: pd.DataFrame|None=None,
         options: DashboardOptions|None=None, rate_panel: pd.DataFrame|None=None, fixing_panel: pd.DataFrame|None=None,
         regimes: pd.DataFrame|None=None, clocks: dict[str,str]|None=None,
         quote_mode: Literal["provided","snapshot"]="provided", include_years: bool=False) -> dict:
    """Return JSON-ready dashboard rows; as_of is the last INCLUDED market date.

    Use options=DashboardOptions(...) for independent alternatives. Optional
    named FX fixing_panel supplies mutually synchronous prices; rate_panel is a
    publication-lagged, freshness-filtered annual percent funding panel by currency.
    The default target is the unaligned anchor's marginal within each period.
    """
    if scanner not in {"both","conditional","comovers"}:
        raise ValueError("scanner must be both, conditional, or comovers")
    if not isinstance(tenor,int) or tenor<=0 or not isinstance(years,int) or years<=0:
        raise ValueError("tenor and years must be positive integers")
    if anchor.direction not in {"above","below"} or not np.isfinite(anchor.move) or anchor.move<0:
        raise ValueError("Invalid anchor direction or strike magnitude")
    if target is not None and (not np.isfinite(target) or not 0<=target<=1):
        raise ValueError("target must be a probability between zero and one")
    if quote_mode not in {"provided","snapshot"}:
        raise ValueError("quote_mode must be provided or snapshot")
    named=_clean_prices(prices)
    if anchor.asset not in named or named[anchor.asset].dropna().empty:
        raise ValueError(f"Missing anchor series {anchor.asset}")
    end=pd.Timestamp(as_of or named.index.max()).normalize()
    named=named.loc[:end]
    if named[anchor.asset].dropna().empty:
        raise ValueError(f"No {anchor.asset} observation available through cutoff")
    start=end-pd.DateOffset(years=years)
    after=end+pd.Timedelta(days=1)
    recstart=end-pd.DateOffset(years=1)
    px=legacy_panel(named) if quote_mode=="snapshot" else named
    default_options=DashboardOptions()
    opt=options if options is not None else default_options
    use_options=any(getattr(opt,k)!=getattr(default_options,k) for k in
                    ("calibration","strike","clocks","inference","bh","placebo"))
    rates=set(rate_assets)
    if metadata is not None and "asset_class" in metadata:
        rates.update(metadata.index[metadata.asset_class=="rates"])
    if anchor.asset in rates and not anchor.rates:
        anchor=Leg(anchor.asset,anchor.direction,anchor.move,True)
    requested=list(dict.fromkeys(candidates if candidates is not None else px.columns.tolist()))
    requested=[c for c in requested if c!=anchor.asset and
               (c not in {"DXY","VIX"} or candidates is not None)]
    selected=[n for n in requested if n in px and not px[n].dropna().empty]
    frame=px[[anchor.asset,*selected]]
    dates_interest=frame.loc[start:end]
    hist_states=regimes.loc[start:end] if regimes is not None else _states(px.loc[start:end])
    available=hist_states.dropna(thresh=3)
    state_date=available.index[-1] if len(available) else None
    res={"schema_version":"1.0",
         "meta":{"anchor":asdict(anchor),"tenor_sessions":tenor,"years":years,
                 "as_of":end,"lookback_from":start,"recent_from":recstart,
                 "actual_anchor_last_observation":named[anchor.asset].last_valid_index(),
                 "regime_as_of":state_date,"target":target,"scanner":scanner,"quote_mode":quote_mode,
                 "options":asdict(opt),"options_applied":use_options,
                 "n_eff_method":"Bartlett HAC ratio influence; lag T-1; capped at raw denominator",
                 "rate_unit":"fraction","divergence_unit":"percentage points",
                 "candidate_move_quantiles":"signed terminal change on anchor-hit windows",
                 "requested_candidates":len(requested),"unavailable_candidates":[n for n in requested if n not in selected]},
         "table1":[],"table2":[],"comovers":[],"card":[]}
    if not selected:
        res["meta"]["rows"]={k:0 for k in ("table1","table2","comovers","card")}
        return _json_safe(res)
    tables={}
    if scanner in {"both","conditional"}:
        d=dual_period_scan(frame,anchor,tenor,years,after,rates,target=target,full_from=start)
        tables.update({"table1":d["table1"],"table2":d["table2"]})
    if scanner in {"both","comovers"}:
        tables["comovers"]=co_mover_scan(frame,anchor,tenor,years,after,rates,
                        regimes=hist_states,regime_date=state_date if state_date is not None else end,
                        full_from=start,recent_from=recstart,target=target)
    for kind, rows in tables.items():
        if rows.empty:
            continue
        if use_options:
            rows=augment(rows,table=kind,prices=px,anchor=anchor,tenor=tenor,years=years,asof=end,
                         rate_assets=rates,options=opt,rate_panel=rate_panel,fixing_panel=fixing_panel,
                         regimes=hist_states,clocks=clocks,metadata=metadata,target=target,
                         full_from=start,named_prices=named,regime_date=state_date)
        for rank,(_,r) in enumerate(rows.iterrows(),start=1):
            candidate=str(r.candidate)
            is_rate=candidate in rates
            w=pair_windows(dates_interest[anchor.asset],dates_interest[candidate],tenor,anchor,
                           Leg(candidate,r.direction,r.move,is_rate))
            full=_summary(w,tenor,joint_display=kind=="comovers")
            recent=_summary(w.loc[recstart:],tenor,joint_display=kind=="comovers")
            row=dict(full if kind!="table2" else recent)
            row.update(candidate=candidate,direction=r.direction,move=r.move,
                       move_unit="bp" if is_rate else "percent",rank=rank,target_hr=r.target_hr)
            if metadata is not None and candidate in metadata.index:
                for col in ("fixing","asset_class","provider"):
                    if col in metadata:
                        row[col]=metadata.loc[candidate,col]
            if kind=="comovers":
                row.update(individual_hr=r.individual_hr,realized_individual_hr=full["individual_hr"],
                           regime_hr=r.regime_hr,regime_windows=r.regime_windows,
                           regime_lift=r.regime_lift,regime_fallback=r.regime_fallback,
                           recent_hr=r.recent_hr,recent_windows=r.recent_windows,
                           recent_lift=r.recent_lift,recent_fallback=r.recent_fallback)
                row["regime_available"]=bool(state_date is not None and not r.regime_fallback)
                if state_date is not None:
                    match=regime_matches(hist_states,hist_states.loc[state_date]).reindex(w.index,fill_value=False)
                    j=(w.a & w.c).to_numpy(dtype=float)
                    indicator=match.to_numpy(dtype=float)
                    row["regime_n_eff"],row["regime_n_eff_reason"]=_effective(j*indicator,indicator,tenor)
                else:
                    row["regime_n_eff"],row["regime_n_eff_reason"]=None,"fewer than three observed factors"
            else:
                row.update(full=full,recent=recent, divergence_pp=r.divergence_pp,flag=r.flag)
            if include_years:
                row["calendar_years"]=r.years
            if use_options:
                row["options"]={k.removeprefix("option_"):v for k,v in r.items() if k.startswith("option_")}
            res[kind].append(row)
    if res["table1"]:
        ranked=sorted(res["table1"], key=lambda r:-abs(r["divergence_pp"]))[:10]
        res["card"]=[dict(candidate=r["candidate"], direction=r["direction"], move=r["move"],
                          divergence_pp=r["divergence_pp"], rank=i, legacy_flag=r["flag"],
                          n=r["n"],n_eff=r["n_eff"], recent_anchor_hits=r["recent"]["anchor_hits"],
                          recent_cond_defined=r["recent"]["cond_defined"],
                          **({"options":r["options"]} if "options" in r else {})) for i,r in enumerate(ranked,1)]
    if use_options:
        comparable=[r for r in res["table1"] if pd.notna(r["options"].get("divergence_pp"))]
        comparable.sort(key=lambda r: -abs(r["options"]["divergence_pp"]))
        res["options_card"]=[
            dict(candidate=r["candidate"], rank=i, divergence_pp=r["options"]["divergence_pp"],
                 q=r["options"].get("div_q"), placebo=r["options"].get("div_placebo"),
                 n=r["options"].get("n"), n_eff=r["options"].get("n_eff"))
            for i,r in enumerate(comparable[:10],1)
        ]
    res["meta"]["rows"]={k:len(res[k]) for k in ("table1","table2","comovers","card","options_card") if k in res}
    return _json_safe(res)


def scan_source(source: PriceSource, anchor: Leg, tenor: int, years: int,
                as_of: str|pd.Timestamp|None=None, **kwargs) -> dict:
    """Use any PriceSource adapter implementing hps.sources' documented interface."""
    market=load_source(source)
    overrides=set(kwargs.pop("rate_assets",()))
    kwargs.setdefault("metadata",market.metadata)
    return scan(market.prices,anchor,tenor,years,as_of,rate_assets=overrides|set(market.rate_assets),**kwargs)
