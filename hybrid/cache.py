"""Private, date-keyed source cache. Preserve existing observations on feed failure."""
from __future__ import annotations
import csv
import json
import math
import os
import tempfile
from datetime import date, timedelta
from pathlib import Path


def trailing_date(end, sessions=15):
    day = end
    seen = 0
    while True:
        if day.weekday()<5:
            seen += 1
        if seen == sessions:
            return day
        day -= timedelta(days=1)


def atomic_text(path, write):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix="."+path.name,dir=path.parent)
    try:
        with os.fdopen(fd, "w", newline="",encoding="utf8") as f:
            write(f)
        os.replace(temp,path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def read_prices(raw_dir, symbol):
    path = Path(raw_dir)/"series"/(symbol+".csv")
    if not path.exists(): return {}
    with path.open(newline="") as f:
        return {r["date"]: float(r["close"]) for r in csv.DictReader(f)}


def read_meta(raw_dir,symbol):
    path = Path(raw_dir)/"metadata"/(symbol+".json")
    if not path.exists(): return {}
    return json.loads(path.read_text())


def save_meta(raw_dir, symbol, result):
    atomic_text(Path(raw_dir)/"metadata"/(symbol+".json"),lambda f:json.dump(result,f,sort_keys=True))
    return result


def store_series(raw_dir,symbol,observations):
    def emit(f):
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(("date","close"))
        writer.writerows(sorted(observations.items()))
    atomic_text(Path(raw_dir)/"series"/(symbol+".csv"),emit)


def refresh_one(raw_dir,symbol,as_of,fetch,metadata,start="2005-01-01", *, complete_snapshot=False, replace_snapshot=False):
    as_of = date.fromisoformat(str(as_of))
    old_meta = read_meta(raw_dir,symbol)
    prices = read_prices(raw_dir,symbol)
    first = date.fromisoformat(start) if isinstance(start,str) else start
    prior = sorted(date.fromisoformat(d) for d in prices if d<=as_of.isoformat())
    if complete_snapshot or not prior or old_meta.get("incomplete_history"):
        begin=first
    else:
        # Count 15 actual cached sessions when possible, reserving slots for new weekdays.
        upcoming=sum((prior[-1]+timedelta(days=i)).weekday()<5 for i in range(1,(as_of-prior[-1]).days+1))
        slots=max(0,15-upcoming)
        begin=max(first,prior[-min(slots,len(prior))] if slots else trailing_date(as_of))
    old_last=prior[-1] if prior else None
    meta = {**metadata,"symbol":symbol}
    error = ""
    failed = False
    try:
        fetched = fetch(begin, as_of)
        overrides = {}
        if isinstance(fetched, tuple):
            fetched, overrides = fetched
        values = {}
        for d,p in fetched.items():
            day = date.fromisoformat(str(d)[:10])
            if begin <= day <= as_of:
                v = float(p)
                if not math.isfinite(v):
                    raise ValueError(f"nonfinite close on {day}")
                values[day.isoformat()] = v
        if not values:
            raise ValueError("no valid dates returned for request")
        if replace_snapshot:
            if not complete_snapshot:
                raise ValueError("Replacing a source requires a complete snapshot")
            prices = {d:p for d,p in prices.items() if d > as_of.isoformat()}
        prices.update(values)
        store_series(raw_dir,symbol,prices)
        meta.update(overrides)
    except Exception as exc:
        failed = True
        error = f"{type(exc).__name__}: {str(exc)[:220]}"
        meta = {**meta, **old_meta}
    if not complete_snapshot and old_last and old_last<begin-timedelta(days=4):
        meta["backfill_gap"]=[str(old_last+timedelta(days=1)),str(begin-timedelta(days=1))]
        meta["incomplete_history"]=True
        meta["upstream_error"]="History needs cold recovery between previous cutoff and trailing refresh."
    dates = sorted(d for d in prices if d <= as_of.isoformat())
    last = dates[-1] if dates else None
    age = (as_of-date.fromisoformat(last)).days if last else None
    stale = failed or age is None or age>int(metadata.get("expected_lag_days",5)) or bool(meta.get("upstream_stale",False))
    meta.update(symbol=symbol, first_date=dates[0] if dates else None,last_date=last,
                data_through=last,rows=len(dates),stale=stale,
                status="missing" if not dates else "carried" if failed else "stale" if stale else "ok",
                error=error or meta.get("upstream_error",""),history_sufficient=len(dates)>=252,
                refresh_start=begin.isoformat(),as_of=as_of.isoformat())
    return save_meta(raw_dir,symbol,meta)
