"""Publish A42 terminal co-movement estimates and small pair-level histograms."""
from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
import json
from multiprocessing import get_context
from pathlib import Path
import numpy as np
import pandas as pd

from .a42 import engine as a42
from .scanner import _load_input, failed_input
from .reference_a37.hps.fixed import hac_se


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,separators=(",",":"),allow_nan=False)+"\n")


def load(path, default=None):
    if not path or not path.is_file():
        return default
    return json.loads(path.read_text())


def effective(events, horizon):
    """A37 Bartlett effective N for an unconditional joint hit rate."""
    p=float(np.mean(events))
    if not 0<p<1 or len(events)<2*horizon:
        return None
    var=hac_se(events,horizon-1)**2
    return round(min(len(events),p*(1-p)/var),2) if var>0 else None


def states(z):
    return np.where(z < -a42.FLAT_Z,0,np.where(z > a42.FLAT_Z,2,1))


@dataclass
class Context:
    series: dict
    meta: dict
    first: int
    as_of: int
    recent: int
    targets: dict
    out: Path
    prev: Path | None


_ctx=None


def init(ctx):
    global _ctx
    _ctx=ctx


def prior_pair(a,b):
    return load(_ctx.prev/"pairs"/f"{a}__{b}.json",{}) if _ctx.prev else {}


def score(a,b):
    ctx=_ctx
    left,right=ctx.series[a],ctx.series[b]
    stale=any(ctx.meta[k].get("stale",False) for k in (a,b))
    carried=prior_pair(a,b) if stale or left is None or right is None else {}
    refused=any(failed_input(ctx.meta[k]) for k in (a,b))

    def keep_previous():
        carried.pop("build_id",None)
        carried["status"]="carried"
        for w in carried["windows"].values():
            w["stale"]=True
            w["age_days"]=int(ctx.as_of - np.datetime64(w["end"],"D").astype(int))
        for row in carried.get("candidates",[]):
            row["stale"]=True
            row["age_days"]=int(ctx.as_of - np.datetime64(row["pair_end"],"D").astype(int))
        dump(ctx.out/"pairs"/f"{a}__{b}.json",carried)
        return carried.get("candidates",[]),None

    if carried.get("windows") and (left is None or right is None or refused):
        return keep_previous()

    windows, candidates={},[]
    if left is not None and right is not None:
        shared,li,ri=np.intersect1d(left.dates,right.dates,assume_unique=True,return_indices=True)
        for months in (1,3):
            if not len(shared):
                break
            target=ctx.targets[months][shared-ctx.first]
            idx=np.maximum(0,shared.searchsorted(target,side="right")-1)
            start=shared[idx]
            ma,za,ok_a=a42.get_window(left,li[idx],li,months)
            mb,zb,ok_b=a42.get_window(right,ri[idx],ri,months)
            valid=ok_a & ok_b & (start<=target) & (target-start<=a42.MAX_DATE_LAG) & (start>=a42.STUDY_START)
            if int(valid.sum())<=a42.MIN_HIST:
                continue
            za,zb,dates=za[valid],zb[valid],shared[valid]
            history=dates[:-1]; pair_age=int(ctx.as_of-dates[-1])
            codes=states(za[:-1])*3+states(zb[:-1])
            nr=int(history.searchsorted(ctx.recent))
            w=dict(start=a42.iso(start[valid][-1]),end=a42.iso(dates[-1]),age_days=pair_age,
                   stale=bool(stale or pair_age>a42.MAX_DATE_LAG),n=len(history),n_3y=len(history)-nr,
                   counts=np.bincount(codes,minlength=9).tolist(),
                   counts_3y=np.bincount(codes[nr:],minlength=9).tolist(),
                   rarity_pct=a42.dense_rarity(za,zb),move_a=a42.rounded(ma[valid][-1]),
                   move_b=a42.rounded(mb[valid][-1]),z_a=a42.rounded(za[-1]),z_b=a42.rounded(zb[-1]))
            windows[str(months)]=w
            if months==3:
                for anchor,direction in a42.ANCHORS:
                    if anchor not in (a,b):
                        continue
                    partner,ax,bx=(b,za[:-1],zb[:-1]) if anchor==a else (a,zb[:-1],za[:-1])
                    choice=a42.anchor_candidate(anchor,partner,direction,ax,bx,history,ctx.recent,w)
                    hits=((ax if direction=="up" else -ax)>=1) & ((bx if choice['partner_direction']=="up" else -bx)>=1)
                    choice.update(n_eff=effective(hits,63),stale=w["stale"])
                    candidates.append(choice)
    prior=carried.get("windows",{})
    if prior and any(ctx.meta[k].get("error") or ctx.meta[k].get("history_sufficient") is False for k in (a,b)):
        regressed=any(t not in windows or windows[t]["n"]<w["n"] or windows[t]["end"]<w["end"]
                      for t,w in prior.items())
        improved=any(t not in prior or w["n"]>prior[t]["n"] or w["end"]>prior[t]["end"]
                     for t,w in windows.items())
        if regressed or not improved:
            return keep_previous()
    obj=dict(a=a,b=b,windows=windows,candidates=candidates,status="available" if windows else "insufficient_history")
    dump(ctx.out/"pairs"/f"{a}__{b}.json",obj)
    alerts=[(w["rarity_pct"],-int(m),w) for m,w in windows.items() if not w["stale"]]
    alert=None
    if alerts:
        rarity,neg_m,w=max(alerts,key=lambda t:t[:2])
        if rarity>=95:
            m=-neg_m
            reading=(f"Over {m}M, {a42.describe(a,w['move_a'],left.unit,w['z_a'])} while "
                     f"{a42.describe(b,w['move_b'],right.unit,w['z_b'])}.")
            alert={k:w[k] for k in ("end","age_days","n","rarity_pct","move_a","move_b","z_a","z_b")}
            alert.update(a=a,b=b,months=m,reading=reading)
    return candidates,alert


def task_job(args):
    return score(*args)


def group_best(candidates):
    chosen=[]
    for a,d in a42.ANCHORS:
        group=[r for r in candidates if r["anchor"]==a and r["anchor_direction"]==d]
        group.sort(key=lambda r:(-r["hits_full"]/r["n_full"],r["partner"]))
        for i,r in enumerate(group[:15],1):
            r["rank"]=i
            r["reading"]=(f"{a} {d} and {r['partner']} {r['partner_direction']} both hit in "
                          f"{r['joint_full_pct']:.1f}% of 3M windows versus {r['independent_full_pct']:.1f}% under independence.")
            chosen.append(r)
    return chosen


def preset_patterns(out):
    result=[]
    for a,d in a42.ANCHORS:
        b="USDCNH" if a!="USDCNH" else "AUDUSD"
        x,y=sorted((a,b))
        w=load(out/"pairs"/f"{x}__{y}.json",{}).get("windows",{}).get("1")
        record=dict(anchor=a,anchor_direction=d,partner=b,partner_state="flat",months=1)
        if w:
            counts=np.array(w["counts"]).reshape(3,3)
            za,zb=w["z_a"],w["z_b"]
            if x!=a:
                counts=counts.T
                za,zb=zb,za
            state=0 if d=="down" else 2
            pattern=int(counts[state,1])
            conditional=a42.rate(pattern,int(counts[state].sum()))
            frequency=a42.rate(pattern,w["n"])
            record.update(end=w["end"],stale=w["stale"],n=w["n"],frequency_pct=frequency,
                          conditional_pct=conditional,rarity_pct=w["rarity_pct"],
                          matches=bool(states(np.array([za]))[0]==state and abs(zb)<=a42.FLAT_Z),
                          reading=f"{a} {d} with {b} flat occurred in {frequency:.1f}% of monthly windows through {w['end']}.")
        else:
            record.update(end=None,stale=True,n=0,frequency_pct=None,conditional_pct=None,
                          rarity_pct=None,matches=None,reading=f"Insufficient matched observations for {a} and {b}.")
        result.append(record)
    return result


def build(raw,metadata,as_of,out,previous=None,workers=2):
    raw,out=Path(raw),Path(out)
    old=load(previous/"hybrid.json",{}).get("universe",[]) if previous else []
    old_meta=old if isinstance(old,dict) else {r["symbol"]:r for r in old}
    meta,observed=_load_input(raw,metadata,as_of,old_meta)
    series={k:a42.load_series(raw,r,as_of,observed[k]) if k in observed else None for k,r in meta.items()}
    cutoff=int(np.datetime64(as_of,"D").astype(int))
    first=min((s.dates[0] for s in series.values() if s),default=cutoff)
    recent=int((pd.Timestamp(as_of)-pd.DateOffset(years=3)).to_datetime64().astype("datetime64[D]").astype(int))
    ctx=Context(series,meta,first,cutoff,recent,a42.calendar_targets(first,cutoff),out,previous)
    (out/"pairs").mkdir(exist_ok=True,parents=True)
    pairs=combinations(sorted(meta),2)
    cands,alerts=[],[]
    def gather(results):
        for choices,alert in results:
            cands.extend(choices)
            if alert:
                alerts.append(alert)
    if workers>1:
        with get_context("fork").Pool(workers,initializer=init,initargs=(ctx,)) as pool:
            gather(pool.imap_unordered(task_job,pairs,chunksize=8))
    else:
        init(ctx)
        gather(map(task_job,pairs))
    alerts.sort(key=lambda r:(-r["rarity_pct"],r["age_days"],r["a"],r["b"]))
    return group_best(cands),alerts[:30],preset_patterns(out)
