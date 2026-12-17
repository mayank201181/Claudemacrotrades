"""Render the as-of state from committed, non-price ledgers. No network or cache required."""
from __future__ import annotations

import calendar
import csv
from datetime import date,timedelta
import gzip
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent
EURO={"DEU","ESP","FRA","IRL","ITA","NLD"}


def read(name):
    op=gzip.open if name.endswith(".gz") else open
    with op(ROOT/name,"rt",encoding="utf-8",newline="") as f:
        return list(csv.DictReader(f))


def anniversary(d):
    y,m=divmod(d.month-1+6,12)
    return date(d.year+y,m+1,min(d.day,calendar.monthrange(d.year+y,m+1)[1]))


def policy_end(cut):
    moves=read("policy_moves.csv")
    result={}
    for row in read("policy_coverage.csv"):
        code=row["economy"]
        end=date.fromisoformat(row["end"])
        assert end<=cut
        latest=max(date.fromisoformat(r["published"]) for r in moves
                   if r["economy"]==code and r["eligible"]=="1" and int(r["move"])!=0
                   and r["published"]<=row["end"])
        phase="pause" if anniversary(latest)<=end else ("hiking" if int(row["move"])>0 else "cutting")
        assert latest.isoformat()==row["last_move"] and phase==row["phase"],code
        result[code]=dict(authority=row["instrument"],policy_asof=end.isoformat(),
                          policy_age_days=(cut-end).days,policy_phase=phase,last_move=latest.isoformat())
    return result


def build():
    m=json.loads((ROOT/"manifest.json").read_text())
    cut=date.fromisoformat(m["asof"])
    for name,digest in m["public_inputs"].items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest:
            raise ValueError(f"Changed input: {name}")
    policies=policy_end(cut)
    groups={r["economy"]:set() for r in read("market_map.csv")}
    for r in read("best_by_economy.csv"):
        groups[r["economy"]].update(r.get(f"series_{i}","") for i in (1,2,3) if r.get(f"series_{i}"))
    follow={(r["economy"],r["series"]) for r in read("shortlist.csv")}
    for code,key in follow:
        groups[code].add(key)
    tape={}
    for r in read("lead_calendar.csv.gz"):
        stamp=date.fromisoformat(r["available"])
        if stamp<=cut:
            tape.setdefault(r["series"],[]).append((stamp,r["month"][:7],int(r["direction"]),int(r["eligible"])))
    start=cut-timedelta(days=89)
    out=[]
    md=[f"# Policy phases and recent published turns · {cut.isoformat()}","",
        f"**DESCRIPTIVE** · {start.isoformat()} through {cut.isoformat()}, inclusive. "
        "The list combines each economy’s ranked series with the research shortlist. "
        "A turn is dated when published. Up and down refer to the activity orientation of the series.",
        "",
        "Dates in the policy column are the last dates covered by the archive. An asterisk marks a "
        "policy archive over 30 days old or a latest lead assessment over 90 days old. "
        "A dagger marks a turn that uses lagged or revised history. A dash means no entry in the observed data.",
        "",
        "| Economy | Policy at archive end | Up turns | Down turns | Last assessments |",
        "|---|---|---|---|---|"]
    for eco,keys in sorted(groups.items()):
        pol=policies.get("EMU" if eco in EURO else eco,{})
        policy="—"
        if pol:
            flag="*" if pol["policy_age_days"]>30 else ""
            policy=f"{pol['authority']} {pol['policy_phase']} · {pol['policy_asof']}{flag}"
        moves={1:[],-1:[]}
        ends=[]
        for key in sorted(keys) or [""]:
            history=sorted(tape.get(key,[]))
            recent=[v for v in history if v[0]>=start and v[2]]
            series=dict(series=key,pm_list=int((eco,key) in follow),last_assessment="",reference_month="",
                        assessment_age_days="",eligible_latest="",recent_n=len(recent),
                        recent_up="",recent_down="",recent_eligible_n=sum(item[3] for item in recent))
            if history:
                stamp,ref,_,eligible=history[-1]
                age=(cut-stamp).days
                series.update(last_assessment=stamp.isoformat(),reference_month=ref,
                              assessment_age_days=age,eligible_latest=eligible)
                ends.append(f"{key} {stamp}"+("*" if age>90 else ""))
            for side,label in ((1,"recent_up"),(-1,"recent_down")):
                times=[(s,k) for s,_,d,k in recent if d==side]
                series[label]="|".join(str(s) for s,_ in times)
                for stamp,eligible in times:
                    moves[side].append(f"{key} {stamp}"+("" if eligible else "†"))
            out.append(dict(status="DESCRIPTIVE",cut=cut,economy=eco,**pol,**series))
        columns=[eco,policy,*["<br>".join(v) or "—" for v in (moves[1],moves[-1],ends)]]
        md.append("| "+" | ".join(s.replace("*","\\*") for s in columns)+" |")
    md.extend(["","The [CSV](current_state.csv) separates publication and reference dates and reports eligible counts. "
               "The [selection table](best_by_economy.csv) gives event types, sample sizes and matched comparisons. "
               "Run `python research/c08/run_current.py` to rebuild this frozen snapshot offline.",""])
    fields=list(dict.fromkeys(k for r in out for k in r))
    with (ROOT/"current_state.csv").open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields,lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    (ROOT/"current_state.md").write_text("\n".join(md),encoding="utf-8")
    print("DESCRIPTIVE",len(groups),"economies",len(out),"rows")


if __name__=="__main__":
    build()
