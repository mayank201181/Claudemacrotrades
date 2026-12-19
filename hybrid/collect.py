"""Collect native and calculated prices into the uncommitted private cache."""
from __future__ import annotations
import csv, json
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from . import fx_sources,market_sources,transport
from .cache import read_meta

ALIASES={"NASDAQ":"NDX","NIKKEI":"N225","NIFTY50":"NIFTY","FTSE100":"FTSE","GOLD":"XAUUSD","SILVER":"XAGUSD"}


# Owner's ask 19 Dec 2026: the TRY pairs are of no use to the desk (managed, one-way), so they leave every
# analysis built from this inventory or Vol's FX list (Hybrid, Vol, Technicals, Analogs and the Attention views
# that read them). The Historical data archive keeps their bars. To bring one back, take it out of this set.
DROPPED={"USDTRY","EURTRY","GBPTRY"}


def inventory():
    with fx_sources.CATALOG.open() as file:
        rows=[r for r in csv.DictReader(file) if r["asset_class"] and r["id"] not in DROPPED]
    assets={ALIASES.get(r["id"],r["id"]):{"name":r["display"],"asset_class":r["asset_class"]} for r in rows if r["id"] not in market_sources.ENERGY}
    for symbol,(name,_) in market_sources.ENERGY_FUTURES.items():
        assets[symbol]={"name":name,"asset_class":"commodities"}
    for code in ["USDCNY","TAIEX","ASX200","DE2Y","DE10Y","VXN","OVX","MOVE"]:
        group="fx" if code=="USDCNY" else "rates" if code.startswith("DE") else "equities" if code in {"ASX200","TAIEX"} else "vol"
        assets.setdefault(code,{"name":code,"asset_class":group})
    return assets


def previous_map(index):
    if isinstance(index,(Path,str)):
        file=Path(index)
        if file.is_dir():file=file/"hybrid.json"
        index=json.loads(file.read_text()) if file.is_file() else {}
    assets=(index or {}).get("universe",[])
    return assets if isinstance(assets,dict) else {a["symbol"]:a for a in assets}


def merge_previous(meta,prev):
    """Retain published cutoff when the raw cache was lost and refresh failed."""
    if meta.get("symbol") in market_sources.SLOPES and meta.get("provider") == "Same-date subtraction":
        # A freshly computed empty intersection is authoritative for the spread.
        return meta
    if not meta.get("rows") and prev and prev.get("last_date"):
        meta={**prev,**meta,"first_date":prev.get("first_date"),"last_date":prev.get("last_date"),
              "data_through":prev.get("last_date"),"stale":True,"status":"previous_stats",
              "provider":prev.get("provider"),"fixing":prev.get("fixing"),
              "history_sufficient":False}
    return meta


def load_catalog(cache_dir,as_of,previous_index=None,issues=None):
    cache_dir=Path(cache_dir)
    previous=previous_map(previous_index)
    assets=inventory()
    result=[]
    for sym,info in sorted(assets.items()):
        meta=read_meta(cache_dir,sym)
        if not meta:
            meta={**info,"symbol":sym,"rows":0,"first_date":None,"last_date":None,
                  "status":"missing","stale":True,"provider":None,"fixing":None,"data_through":None,
                  "history_sufficient":False,"error":(issues or {}).get(sym,"No source received")}
        elif meta.get("as_of")!=str(as_of):
            meta.update(stale=True,status="carried",error=(issues or {}).get(sym,"Refresh incomplete; prior observation retained"))
        prior = previous.get(sym)
        meta=merge_previous(meta,prior)
        if info["asset_class"] == "fx" and sym != "DXY" and not meta.get("rows"):
            from .ny_fx import coverage
            retained = prior.get("fx_coverage") if prior and prior.get("fx_history") == fx_sources.FX_HISTORY else None
            fx_coverage = retained or coverage({})
            meta.update(fx_history=fx_sources.FX_HISTORY, fx_coverage=fx_coverage,
                        first_date=fx_coverage["first_date"], last_date=fx_coverage["last_date"],
                        source=fx_coverage["latest_source"])
        meta["aliases"]=[x for x,y in ALIASES.items() if y==sym]
        if meta["asset_class"]=="rates": meta["unit"]="bp"
        else:meta["unit"]="%"
        result.append(meta)
    return result


def collect(cache_dir,as_of,previous_index=None,deadline=None):
    cache_dir=Path(cache_dir)
    as_of=date.fromisoformat(str(as_of))
    prior_deadline=transport.SHARED.deadline
    transport.SHARED.deadline=deadline
    issues={}
    try:
        with ThreadPoolExecutor(2) as pool:
            jobs={pool.submit(fn,cache_dir,as_of):group for fn,group in
                  [(fx_sources.fetch_fx,"fx"),(market_sources.fetch_markets,"markets")]}
            for job,group in jobs.items():
                try:job.result()
                except fx_sources.FXHistoryError:
                    raise
                except Exception as e:
                    for sym,info in inventory().items():
                        if (info["asset_class"]=="fx" and sym!="DXY")==(group=="fx"):
                            issues[sym]=f"{type(e).__name__}: {str(e)[:150]}"
    finally:
        transport.SHARED.deadline=prior_deadline
    return cache_dir/"series",load_catalog(cache_dir,as_of,previous_index,issues)
