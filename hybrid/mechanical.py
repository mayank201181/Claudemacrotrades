"""Pair-level relatedness rules. Correlations use matched native one-session intervals."""
from __future__ import annotations

from itertools import combinations
from pathlib import Path
import json
import re

import numpy as np
import pandas as pd

from . import monitor, scanner


REASONS = {
    "FX_SHARED_SIDE": "Same currency on the same side of both FX quotes",
    "CNY_CNH_EQUIVALENT": "Same underlying currency pair, onshore versus offshore renminbi",
    "ETF_FUTURE_UNDERLYING": "ETF or future paired with its own index or spot underlying",
    "DXY_MAJORITY_COMPONENT": "EUR/USD is the 57.6% component of the ICE US Dollar Index",
    "SAME_CURVE_2_STEPS": "Two benchmark tenors apart on the same curve with daily correlation above +0.90",
    "ABS_DAILY_CORR_GT_080": "Absolute full-history daily return correlation above 0.80",
}
ICE_METHODOLOGY = "https://www.ice.com/publicdocs/data/ICE_FX_Indexes_Methodology.pdf"
CURRENCIES = set("AUD BRL CAD CHF CNH CNY DKK EUR GBP HKD HUF IDR INR JPY KRW MXN MYR NOK NZD PHP PLN SEK SGD THB TRY TWD USD ZAR".split())
# Explicit economic identities. EWZ tracks MSCI Brazil 25/50, not Ibovespa.
# TLT holds a long-duration Treasury portfolio, not a single constant-maturity yield.
UNDERLYINGS = {"GLD": "XAUUSD", "USO": "WTI"}
YIELD_ID = re.compile(r"^([A-Z]{2})([1-9][0-9]*)Y$")


def key(a,b):
    return "__".join(sorted((a,b)))


def shared_components(symbols):
    """Separate from existing exclusions. Compare actual spread legs, never name prefixes."""
    from .market_sources import SLOPES

    shared = {}
    for a, b in combinations(sorted(symbols), 2):
        common = set(SLOPES.get(a, (a,))).intersection(SLOPES.get(b, (b,)))
        if common:
            shared[key(a, b)] = sorted(common)
    return shared


def _fx(symbol):
    return (symbol[:3],symbol[3:]) if len(symbol)==6 and {symbol[:3],symbol[3:]}<=CURRENCIES else ()


def _renminbi_twin(left,right):
    legs=set(left+right)
    normalize=lambda pair: frozenset("RMB" if c in ("CNY","CNH") else c for c in pair)
    return {"CNY","CNH"}<=legs and normalize(left)==normalize(right)


def _curve_grid(symbols):
    curves={}
    for symbol in symbols:
        match=YIELD_ID.fullmatch(symbol)
        if match:
            curves.setdefault(match[1],set()).add(int(match[2]))
    return {f"{curve}{years}Y":(curve,pos) for curve,tenors in curves.items()
            for pos,years in enumerate(sorted(tenors))}


def _underlyings(metadata):
    result=dict(UNDERLYINGS)
    if "WTI_FUT" in metadata:
        result["USO"]="WTI_FUT"
    for symbol,row in metadata.items():
        # New futures/ETF legs can declare their canonical reference instrument.
        kind=str(row.get("instrument_type","")).lower()
        underlying=row.get("underlying_symbol")
        if kind in ("etf","future","futures") and underlying in metadata:
            result[symbol]=underlying
    return result


def reasons(a,b,rho=None,curve_grid=None,underlyings=None):
    left,right=_fx(a),_fx(b)
    result=[]
    if left and right:
        if left[0]==right[0] or left[1]==right[1]:
            result.append("FX_SHARED_SIDE")
        if _renminbi_twin(left,right):
            result.append("CNY_CNH_EQUIVALENT")
    linked=UNDERLYINGS if underlyings is None else underlyings
    if linked.get(a)==b or linked.get(b)==a:
        result.append("ETF_FUTURE_UNDERLYING")
    if {a,b} in ({"DXY","EURUSD"},{"DXY","USDEUR"}):
        result.append("DXY_MAJORITY_COMPONENT")
    if rho is not None and np.isfinite(rho):
        grid=curve_grid or {}
        if a in grid and b in grid and grid[a][0]==grid[b][0] and abs(grid[a][1]-grid[b][1])==2 and rho>0.90:
            result.append("SAME_CURVE_2_STEPS")
        if abs(rho)>0.80:
            result.append("ABS_DAILY_CORR_GT_080")
    return result


def interval_returns(series,meta):
    """Retain both end dates: a one-session return cannot bridge another leg's holiday."""
    is_rate=meta.get("asset_class")=="rates" or meta.get("unit") in ("bp","bps")
    prices=series.to_numpy(dtype=float)
    observed=np.asarray(series.index,dtype="datetime64[D]")
    with np.errstate(invalid="ignore",divide="ignore"):
        moves=(100*(prices[1:]-prices[:-1]) if is_rate else (prices[1:]/prices[:-1]-1))
    valid=np.isfinite(moves)
    if not is_rate:
        valid &= (prices[1:]>0) & (prices[:-1]>0)
    if meta.get("coverage_breaks"):
        valid &= ~np.isin(observed[1:].astype(int),meta["coverage_breaks"])
    dates=pd.MultiIndex.from_arrays((observed[:-1][valid],observed[1:][valid]),names=["start","end"])
    return pd.Series(moves[valid],index=dates)


def correlation_report(prices,meta):
    observations={s:interval_returns(p,meta[s]) for s,p in prices.items() if len(p)>1}
    if not observations:
        return {},{}
    daily=pd.concat(observations,axis=1)
    corr=daily.corr(min_periods=2)
    valid=daily.notna().to_numpy(dtype=np.int32)
    overlaps=valid.T @ valid
    values,counts={},{}
    for i,j in combinations(range(len(daily.columns)),2):
        k=key(daily.columns[i],daily.columns[j])
        counts[k]=int(overlaps[i,j])
        r=corr.iat[i,j]
        if np.isfinite(r):values[k]=float(r)
    return values,counts


def measure(raw,metadata,as_of,previous=None):
    """Return excluded codes, signed Pearson correlations, and interval counts by pair key."""
    if isinstance(metadata,dict):
        metadata=[dict(r,symbol=s) for s,r in metadata.items()]
    meta,prices=scanner._load_input(raw,metadata,str(as_of))
    rho,counts=correlation_report(prices,meta)
    grid=_curve_grid(meta)
    underlying=_underlyings(meta)
    previous=previous or {}
    excluded={}
    for a,b in combinations(sorted(meta),2):
        k=key(a,b)
        tags=reasons(a,b,rho.get(k),grid,underlying)
        # A transient source failure cannot release an already identified correlation exclusion.
        if k not in rho and k in previous:
            tags += [c for c in previous[k] if c in ("SAME_CURVE_2_STEPS","ABS_DAILY_CORR_GT_080") and c not in tags]
        if tags:
            excluded[k]=tags
    return excluded,rho,counts


def build(raw,metadata,as_of,previous=None):
    return measure(raw,metadata,as_of,previous)[0]


def _unusual(pair,units):
    if pair.get("status")=="carried":
        return None
    eligible=[(w["rarity_pct"],-int(m),w) for m,w in pair.get("windows",{}).items()
              if int(m) in (1,3) and not w.get("stale") and w.get("rarity_pct") is not None and w["rarity_pct"]>=95]
    if not eligible:
        return None
    rarity,negative_months,w=max(eligible,key=lambda item:item[:2])
    a,b=pair["a"],pair["b"]
    ma=monitor.a42.describe(a,w["move_a"],units[a],w["z_a"])
    mb=monitor.a42.describe(b,w["move_b"],units[b],w["z_b"])
    result={k:w[k] for k in ("end","age_days","n","rarity_pct","move_a","move_b","z_a","z_b")}
    result.update(a=a,b=b,months=-negative_months,reading=f"Over {-negative_months}M, {ma} while {mb}.")
    return result


def rerank_monitor(out,metadata,related):
    """Rebuild A43 top-15 and top-30 from every pair. Safe for a partially available history."""
    rows=metadata.values() if isinstance(metadata,dict) else metadata
    units={r["symbol"]:("bp" if r.get("asset_class")=="rates" or r.get("unit") in ("bp","bps") else "%") for r in rows}
    candidates,alerts=[],[]
    for path in sorted((Path(out)/"pairs").glob("*.json")):
        pair=json.loads(path.read_bytes())
        candidates.extend(pair.get("candidates",[]))
        alert=_unusual(pair,units)
        if alert:alerts.append(alert)
    alerts.sort(key=lambda r:(-r["rarity_pct"],r["age_days"],r["a"],r["b"]))
    filtered=[r.copy() for r in candidates if key(r["anchor"],r["partner"]) not in related]
    return {
        "best_partners":monitor.group_best(filtered),
        "best_partners_related":monitor.group_best(candidates),
        "unusual_now":[r for r in alerts if key(r["a"],r["b"]) not in related][:30],
        "unusual_now_related":alerts[:30],
    }
