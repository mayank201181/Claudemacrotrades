"""Keyless Macro Desk refresh. Publish only derived statistics to the output directory."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import time
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo

from . import monitor


def completed_date(now=None):
    now=(now or datetime.now(ZoneInfo("America/New_York"))).astimezone(ZoneInfo("America/New_York"))
    day=now.date() if now.hour>=17 else now.date()-timedelta(days=1)
    while day.weekday()>4:
        day-=timedelta(days=1)
    return str(day)


def public_metadata(raw):
    from .audit_output import public_error
    rows=[]
    for r in raw:
        sym=r["symbol"]
        unit="bp" if r.get("unit") in ("bp","bps") else "%"
        rows.append({"symbol":sym,"name":r.get("name") or sym,"unit":unit,
                     "asset_class":r.get("asset_class","unknown"),"provider":r.get("provider") or "unavailable",
                     "fixing":r.get("fixing") or "unverified","first_date":r.get("first_date") or None,
                     "last_date":r.get("last_date") or None,"stale":bool(r.get("stale",True)),
                     "status":r.get("status") or "missing","error":public_error(r.get("error","")),
                     "aliases":r.get("aliases") or []})
    return sorted(rows,key=lambda r:r["symbol"])


def build_summary(out,raw_meta,as_of,best,unusual,patterns):
    public=public_metadata(raw_meta)
    stale=[dict(symbol=r["symbol"],last_date=r["last_date"],status=r["status"]) for r in public if r["stale"]]
    available=sum(bool(r["last_date"]) for r in public)
    coverage=f"{available} of {len(public)} instruments have observations. {len(stale)} marked stale or unavailable."
    headline=(unusual[0]["reading"] if unusual else "No eligible pair reached the unusual-move threshold.")
    h=hashlib.sha256()
    # Include all published scanner and pattern values when identifying a generation.
    for p in sorted([*out.glob("anchors/*.json"),*out.glob("pairs/*.json")]):
        h.update(p.name.encode());h.update(p.read_bytes())
    h.update(json.dumps([public,as_of],sort_keys=True).encode())
    build_id=h.hexdigest()[:20]
    for sub in ("anchors","pairs"):
        for path in (out/sub).glob("*.json"):
            doc=monitor.load(path); doc["build_id"]=build_id
            monitor.dump(path,doc)
    top=dict(schema=1,as_of=as_of,build_id=build_id,universe=public,
             monitor_universe=[r["symbol"] for r in public],today=dict(headline=headline,
             reading=(f"Joint rarity {unusual[0]['rarity_pct']:.1f} percentile through {unusual[0]['end']}."
                      if unusual else "Check individual coverage dates."),coverage=coverage),
             settings=dict(flat_z=0.25,pattern_months=[1,3],state_order=["down","flat","up"]),
             best_partners=best,unusual_now=unusual,patterns=patterns)
    monitor.dump(out/"hybrid.json",top)
    brief_anchors=[]
    for a,d in monitor.a42.ANCHORS:
        keys=("partner","partner_direction","joint_full_pct","joint_3y_pct","gain_full_pp",
              "gain_3y_pp","independent_full_pct","independent_3y_pct","n_full","n_eff","pair_end","stale")
        partners=[{k:r[k] for k in keys} for r in best if r['anchor']==a and r['anchor_direction']==d][:5]
        brief_anchors.append(dict(anchor=a,direction=d,partners=partners))
    compact_alerts=[{k:r[k] for k in ("a","b","months","end","rarity_pct","reading")} for r in unusual[:15]]
    brief=dict(as_of=as_of,build_id=build_id,stale_series=stale,anchors=brief_anchors,unusual_now=compact_alerts,patterns=patterns)
    monitor.dump(out/"brief.json",brief)
    monitor.dump(out/"site"/"vercel.json",{"git":{"deploymentEnabled":False}})
    return dict(available=available,universe=len(public),stale=len(stale),status_counts=dict(Counter(r['status'] for r in public)))


def run(cache, previous, out, as_of, workers, fetch_budget, timing=None):
    from .audit_output import audit_output
    from .collect import collect
    from .scanner import scan_all
    t0=time.monotonic()
    before=monitor.load(previous/"hybrid.json",{}) if previous else {}
    if before.get("as_of", "") > as_of:
        raise ValueError("Previous publication is later than the requested as-of date")
    raw,meta=collect(cache,as_of,before,deadline=t0+fetch_budget)
    t1=time.monotonic()
    print(f"Fetched {len(meta)} catalog records in {t1-t0:.1f}s.",flush=True)
    out=out.resolve();out.parent.mkdir(parents=True,exist_ok=True)
    if out.exists() and any(out.iterdir()):
        raise ValueError("Choose an empty output directory; use --previous for the last publication.")
    with tempfile.TemporaryDirectory(dir=out.parent) as root:
        stage=Path(root)/"stage";stage.mkdir()
        scan_all(raw,meta,as_of,stage,previous_dir=previous,workers=workers)
        t2=time.monotonic()
        print(f"Built scanner shards in {t2-t1:.1f}s.",flush=True)
        best,unusual,patterns=monitor.build(raw,meta,as_of,stage,previous,workers)
        t3=time.monotonic()
        status=build_summary(stage,meta,as_of,best,unusual,patterns)
        audit_output(stage)
        if out.exists():
            out.rmdir()
        os.replace(stage,out)
    elapsed=time.monotonic()
    stats=dict(as_of=as_of,workers=workers,fetch_s=round(t1-t0,3),scanner_s=round(t2-t1,3),
               monitor_s=round(t3-t2,3),total_s=round(elapsed-t0,3),**status)
    if timing:
        monitor.dump(timing,stats)
    print(json.dumps(stats),flush=True)
    return stats


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache",type=Path,required=True)
    p.add_argument("--previous",type=Path)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--as-of",default=completed_date())
    p.add_argument("--workers",type=int,default=3)
    p.add_argument("--fetch-budget",type=int,default=420,help="Seconds reserved for market requests")
    p.add_argument("--timing",type=Path,help="Private run diagnostics; specify a path outside --out")
    args=p.parse_args()
    if args.workers<1 or args.fetch_budget<1:
        p.error("workers and fetch budget must be positive")
    if args.cache.resolve().is_relative_to(args.out.resolve()) or args.out.resolve().is_relative_to(args.cache.resolve()):
        p.error("private cache and public output must be in different directory trees")
    if args.timing and args.timing.resolve().is_relative_to(args.out.resolve()):
        p.error("timing must be outside public output")
    run(args.cache,args.previous,args.out,args.as_of,args.workers,args.fetch_budget,args.timing)
