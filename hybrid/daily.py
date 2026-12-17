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
from .fx_sources import FX_HISTORY


def completed_date(now=None):
    now=(now or datetime.now(ZoneInfo("America/New_York"))).astimezone(ZoneInfo("America/New_York"))
    day=now.date() if now.hour>=17 else now.date()-timedelta(days=1)
    while day.weekday()>4:
        day-=timedelta(days=1)
    return str(day)


def public_metadata(raw):
    from .audit_output import public_bridge_sources, public_error
    rows=[]
    for r in raw:
        sym=r["symbol"]
        unit="bp" if r.get("unit") in ("bp","bps") else "%"
        fx = {}
        if r.get("fx_history") == FX_HISTORY and "fx_coverage" in r:
            fx = {"fx_history": FX_HISTORY, "fx_coverage": r["fx_coverage"], "source": r["fx_coverage"]["latest_source"]}
        rows.append({**public_bridge_sources(r), **fx,
                     **({"bridge_status":r["bridge_status"]} if r.get("bridge_status") else {}),
                     "symbol":sym,"name":r.get("name") or sym,"unit":unit,
                     "asset_class":r.get("asset_class","unknown"),"provider":r.get("provider") or "unavailable",
                     "fixing":r.get("fixing") or "unverified","first_date":r.get("first_date") or None,
                     "last_date":r.get("last_date") or None,"stale":bool(r.get("stale",True)),
                     "status":r.get("status") or "missing","error":public_error(r.get("error","")),
                     "aliases":r.get("aliases") or []})
    return sorted(rows,key=lambda r:r["symbol"])


def build_summary(out,raw_meta,as_of,best,unusual,patterns,extension=None):
    public=public_metadata(raw_meta)
    stale=[dict(symbol=r["symbol"],last_date=r["last_date"],status=r["status"]) for r in public if r["stale"]]
    available=sum(bool(r["last_date"]) for r in public)
    coverage=f"{available} of {len(public)} instruments have observations. {len(stale)} marked stale or unavailable."
    headline=(unusual[0]["reading"] if unusual else "No eligible pair reached the unusual-move threshold.")
    if extension:
        evolution, option_summary, relation, original = extension
        if evolution['strengthening']:
            headline=evolution['strengthening'][0]['reading']
    h=hashlib.sha256()
    # Include all published scanner and pattern values when identifying a generation.
    artifacts=sorted(out.rglob("*.json"))
    for p in artifacts:
        h.update(str(p.relative_to(out)).encode());h.update(p.read_bytes())
    if extension:
        h.update(json.dumps(relation,sort_keys=True).encode())
    h.update(json.dumps([public,as_of],sort_keys=True).encode())
    build_id=h.hexdigest()[:20]
    for path in artifacts:
        doc=monitor.load(path); doc["build_id"]=build_id
        monitor.dump(path,doc)
    top=dict(schema=1,as_of=as_of,build_id=build_id,universe=public,
             monitor_universe=[r["symbol"] for r in public],today=dict(headline=headline,
             reading=(f"Joint rarity {unusual[0]['rarity_pct']:.1f} percentile through {unusual[0]['end']}."
                      if unusual else "Check individual coverage dates."),coverage=coverage),
             settings=dict(fx_history=FX_HISTORY,flat_z=0.25,pattern_months=[1,3],state_order=["down","flat","up"]),
             best_partners=best,unusual_now=unusual,patterns=patterns)
    if extension:
        top.update(schema=2,related=relation,best_partners_related=original['best_partners_related'],
                   unusual_now_related=original['unusual_now_related'],
                   evolving={k:evolution[k] for k in ('coverage','defaults','strengthening','breaking_down')},
                   implied={'path':'implied.json','coverage':option_summary['coverage']})
        top['evolving']['path']='evolving.json'
        top['today']['reading']='Full-history contracts, with changes measured on matured entry windows.'
    monitor.dump(out/"hybrid.json",top)
    brief_anchors=[]
    for a,d in monitor.a42.ANCHORS:
        keys=("partner","partner_direction","joint_full_pct","joint_3y_pct","gain_full_pp",
              "gain_3y_pp","independent_full_pct","independent_3y_pct","n_full","n_eff","pair_end","stale")
        partners=[{k:r[k] for k in keys} for r in best if r['anchor']==a and r['anchor_direction']==d][:5]
        brief_anchors.append(dict(anchor=a,direction=d,partners=partners))
    compact_alerts=[{k:r[k] for k in ("a","b","months","end","rarity_pct","reading")} for r in unusual[:15]]
    brief=dict(as_of=as_of,build_id=build_id,stale_series=stale,anchors=brief_anchors,unusual_now=compact_alerts,patterns=patterns)
    if extension:
        ev_keys=('a','adir','b','bdir','tenor','cohort','metric','delta','sig','reading','end')
        for name in ('strengthening','breaking_down'):
            brief[name]=[{k:r[k] for k in ev_keys} for r in evolution[name][:10]]
        if evolution.get('attention') is not None:
            from .attention import balanced
            # Same default as the tab: vol indices against their own underlying are left out.
            shortlist=[r for r in monitor.load(out/"evolving"/"attention"/"1Y.json",{}).get('rows',[])
                       if 'vol' not in (r.get('ac'),r.get('bc'))]
            brief['attention']=[{k:r[k] for k in ('a','adir','b','bdir','tenor','cohort','signal','score','why','end')}
                                for r in balanced(shortlist,10)]
        ranked=option_summary.get('top_abs',sorted((r for r in option_summary.get('eligible',option_summary['top'])
                    if not r.get('related') and r.get('gap_full') is not None),key=lambda r:-abs(r['gap_full'])))[:10]
        gap_keys=('a','adir','b','bdir','tenor','status','quote_date','expiry','realised_end','rho','implied_joint',
                  'realised_full','realised_2y','realised_1y','gap_full','gap_2y','gap_1y')
        brief['implied_gaps']=[{k:r.get(k) for k in gap_keys} for r in ranked]
    monitor.dump(out/"brief.json",brief)
    monitor.dump(out/"site"/"vercel.json",{"git":{"deploymentEnabled":False}})
    return dict(available=available,universe=len(public),stale=len(stale),status_counts=dict(Counter(r['status'] for r in public)))


def require_current(metadata, as_of, branch):
    """Reject a complete outage, allowing closed venues and verified reruns."""
    from datetime import date
    from scripts.freshness import is_session, symbol_calendar

    if not metadata:
        raise ValueError(f"{branch}: empty observation catalog")
    day = date.fromisoformat(as_of)
    due = 0
    for row in metadata:
        fixing = "" if row.get("fx_history") == FX_HISTORY else row.get("fixing") or ""
        if not is_session(symbol_calendar(row["symbol"], branch, fixing), day):
            continue
        due += 1
        if row.get("last_date") == as_of and row.get("status") == "ok" and not row.get("stale"):
            return
    if due:
        raise ValueError(f"{branch}: no current observations among {due} due on {as_of}")


def run(cache, previous, out, as_of, workers, fetch_budget, timing=None, *, publishing=False):
    from .collect import collect
    from .scanner import scan_all
    t0=time.monotonic()
    before=monitor.load(previous/"hybrid.json",{}) if previous else {}
    if before.get("as_of", "") > as_of:
        raise ValueError("Previous publication is later than the requested as-of date")
    # A noon-era anchor, quantile or pair table has different inputs even when
    # its date and sample length match today's. Recompute every such dependency.
    if before.get("settings", {}).get("fx_history") != FX_HISTORY:
        previous, before = None, {}
    raw,meta=collect(cache,as_of,before,deadline=t0+fetch_budget)
    # The recovery API can inspect a lost cache using previous statistics only.
    # Scheduled publication must pass the guard even on a completely cold start.
    if publishing or any(row.get("rows") for row in meta):
        require_current(meta, as_of, "hybrid")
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
        from . import mechanical, evolving
        related=mechanical.build(raw,meta,as_of,previous=before.get('related',{}).get('pairs'))
        relation={'pairs':related,'reasons':mechanical.REASONS,
                  'shared':mechanical.shared_components(r['symbol'] for r in meta)}
        ranked=mechanical.rerank_monitor(stage,meta,related)
        evolution=evolving.build(raw,meta,as_of,stage,related,workers=workers,previous=previous)
        from . import corr_shift
        shift=corr_shift.build(related)
        from . import attention
        try:
            attention_summary=attention.build(stage,evolving.CTX["meta"],related,as_of)
        except Exception as exc:  # optional view: publish the rest without it
            print(f"Attention scanner skipped: {type(exc).__name__}: {exc}",flush=True)
            import shutil;shutil.rmtree(stage/"evolving"/"attention",ignore_errors=True)
            attention_summary=None
        evolution["attention"]=attention_summary
        # Email built after the Attention Scanner so its section 5 can read attention/1Y.json (17 Dec 2026).
        shift["email"]=corr_shift.email(stage,shift)
        monitor.dump(stage/"evolving"/"corr_shift.json",shift)
        t4=time.monotonic()
        print(f"Built related filter and Evolving in {t4-t3:.1f}s.",flush=True)
        from . import implied
        option_summary=implied.build(as_of,stage,cache,previous=previous,mechanical=related)
        t5=time.monotonic()
        status=build_summary(stage,meta,as_of,ranked['best_partners'],ranked['unusual_now'],patterns,
                             (evolution,option_summary,relation,ranked))
        from .audit_output import audit_output
        audit_output(stage)
        if out.exists():
            out.rmdir()
        os.replace(stage,out)
    elapsed=time.monotonic()
    stats=dict(as_of=as_of,workers=workers,fetch_s=round(t1-t0,3),scanner_s=round(t2-t1,3),
               monitor_s=round(t3-t2,3),evolving_s=round(t4-t3,3),implied_s=round(t5-t4,3),audit_publish_s=round(elapsed-t5,3),total_s=round(elapsed-t0,3),**status)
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
    run(args.cache,args.previous,args.out,args.as_of,args.workers,args.fetch_budget,args.timing,publishing=True)
