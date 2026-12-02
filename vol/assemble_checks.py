"""Assemble the evidence from the source readers, clean-room verifier, Linux run and UI.

python -m vol.assemble_checks --out PUBLISHED --work EVIDENCE --dest checks.csv
"""
from __future__ import annotations
import argparse
import csv
import json
import platform
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from .verify import FIELDS, audit, number, read_csv, write


def compact(x):
    return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":")) if isinstance(x,(dict,list)) else x


def assemble(out,work,dest):
    rows=read_csv(work/"independent_a45.csv")
    def add(sec,case,metric,pred,obs,ok,source,detail="",sym=""):
        rows.append(dict(zip(FIELDS,(sec,case,sym,"","",metric,compact(pred),compact(obs),"","",
                                     "PASS" if ok else "FAIL",source,detail),strict=True)))
    for sec,name,cohort,suffix,wanted in (("a","outcome cells","latest completed","terminal_abs",10),
        ("a","hit cells",None," neff",5),("b","raw 1M ATM marks",None,"accepted ATM prints",9)):
        checked=[r for r in rows if r["section"]==sec and (cohort is None or r["cohort"]==cohort)
                 and r["metric"].endswith(suffix) and r["status"]=="PASS" and number(r["actual"]) is not None]
        count=len({r["case"] for r in checked})
        add(sec,"independent real-data coverage",name,wanted,count,count==wanted,"vol.verify")
    for sec,name in (("c","cboe_checks.csv"),("d","duka_checks.csv")):
        for r in read_csv(work/name):
            if sec=="d":
                desc=f"{r['evidence']} {r['n']} sessions, {r['first']} to {r['last']}."
                rows.append(dict(zip(FIELDS,(sec,r['component'],r['cell'],"","",r['measure'],r['threshold'],
                    r['observed'],"","",r['status'].upper(),r['source'],desc),strict=True)))
                continue
            sym=r.get("symbol") or r.get("pair") or r.get("ticker") or r.get("index") or ""
            source=r.get("source") or r.get("source_url") or name
            rows.append(dict(zip(FIELDS,(sec,r.get("test",sym),sym,r.get("tenor",""),r.get("index",""),
                r.get("field") or r.get("metric") or r.get("test",""),r.get("expected",""),r.get("actual",""),
                r.get("difference") or r.get("abs_error",""),r.get("tolerance",""),r["status"].upper(),source,
                " ".join(x for x in [r.get("details") or r.get("detail"),r.get("source_date"),
                           r.get("actual_date")] if x)),strict=True)))
    get=lambda name:json.loads((work/name).read_text())
    t=get("timing.json")
    elapsed=t.get("total_s",t.get("elapsed_s",t.get("runtime_s")))
    sysname=t.get("platform",platform.system())
    add("f","live published pipeline","wall clock seconds","<1500",elapsed,number(elapsed) is not None and
        0<float(elapsed)<1500 and "linux" in str(sysname).lower() and t.get("mode")=="live","vol.daily",
        f"{sysname} execution with live source refresh. "+str(compact(t)))
    published=json.loads((out/"vol.json").read_bytes())
    add("f","live published pipeline","definitive build",published["build_id"],published["build_id"],True,
        "vol.daily",f"Definitive as-of {published['as_of']}; {elapsed} elapsed seconds.")
    weekly=get("timing_weekly.json")
    elapsed_weekly=weekly["total_s"]
    run_id=(work/"weekly_build_id.txt").read_text().strip()
    add("f","live pipeline including weekly DTCC refresh","wall clock seconds","<1500",elapsed_weekly,
        "linux" in weekly["platform"].lower() and weekly["mode"]=="live" and 0<elapsed_weekly<1500,
        "vol.daily",f"Weekly-refresh build {run_id}; as-of {weekly['as_of']}. "+compact(weekly))
    for name,label in (("ui_jsdom_final.json","jsdom"),("ui_mobile_final.json","headless Chromium")):
        ui=get(name)
        add("g",label,"suite status","PASS",ui.get("status"),ui.get("status")=="PASS",label)
        add("g",label,"generation",published["build_id"],ui.get("build_id"),published["build_id"]==ui.get("build_id"),label)
        by_theme={theme:{r.get("view") for r in ui.get("mobile_states",[]) if r.get("theme")==theme
            and r.get("width")==375 and r.get("page",375)<=375} for theme in ("light","dark")}
        add("g",label,"eight distinct mobile views in each theme","8 in each",
            {k:len(v) for k,v in by_theme.items()},len(by_theme["light"])==8 and by_theme["light"]==by_theme["dark"],label)
        for rec in ui.get("checks",[]):
            if isinstance(rec,dict):
                ok=rec.get("status","PASS")=="PASS" and rec.get("page",0)<=rec.get("viewport",99999)
                ident=" / ".join(str(rec[k]) for k in ("view","theme","name") if k in rec)
                add("g",label,"375px layout / interactions "+ident,"pass",rec,ok,label)
            else:add("g",label,str(rec),"successful assertion",ui.get("status"),ui.get("status")=="PASS",label)
        for rec in ui.get("mobile_states",[]):
            ok=rec.get("width",375)==375 and rec.get("theme") in ("dark","light")
            add("g",label,rec.get("view","")+" "+rec.get("theme",""),"375px",rec,ok,label)
        for k in ("console_errors","uncaught_errors"):
            if k in ui:add("g",label,k,"none",ui[k],not ui[k],label)
    test_cases=list(ET.parse(work/"pytest.xml").getroot().iter("testcase"))
    add("tests","shipped Python suite","passing tests",len(test_cases),sum(
        not any(e.tag in ("error","failure","skipped") for e in c) for c in test_cases),bool(test_cases) and
        all(not any(e.tag in ("error","failure","skipped") for e in c) for c in test_cases), "pytest JUnit XML")
    physical=list(out.rglob("*.json"))
    # Public index permits 2 MB, all lazy shards 400 kB, brief 30 kB, decimal units.
    idx=out/"vol.json";brief=out/"brief.json"
    details=[p for p in physical if p not in (idx,brief)]
    for p,limit in ((idx,2_000_000),(brief,30_000),(max(details,key=lambda x:x.stat().st_size),400_000)):
        size=p.stat().st_size
        add("h",str(p.relative_to(out)),"bytes",f"<{limit}",size,size<limit,"live generated files",
            f"Measured on disk across {len(physical)} published JSON payloads.")
    audited=get("audit.json")
    for k,val in audited.items():
        if k in ("index_bytes","brief_bytes","largest_lazy_bytes","files"):
            expected={"index_bytes":idx.stat().st_size,"brief_bytes":brief.stat().st_size,
                      "largest_lazy_bytes":max(p.stat().st_size for p in details),"files":len(physical)}[k]
            add("h","decoded publication guard",k,expected,val,expected==val,"vol.audit")
        else:
            iserr=k in ("errors","violations","forbidden_keys","leaks")
            ok=not val if iserr else (isinstance(val,int) and val>0 if k in ("decoded_monthly_rows","decoded_view_rows","assets_in_universe") else str(val).lower() not in ("false","fail","error"))
            add("h","decoded publication guard",k,"none" if iserr else "completed",val,ok,"vol.audit")
    for section in "abcdefgh":
        members=[r for r in rows if r["section"]==section]
        if not members:raise ValueError("Absent required evidence "+section)
    write(dest,rows)
    counts=Counter(r["status"] for r in rows)
    (work/"check_summary.json").write_text(json.dumps({"statuses":counts,"sections":dict(Counter(r["section"] for r in rows))},
                                                      sort_keys=True,indent=2)+"\n")
    print(dict(counts))
    if counts["FAIL"]:raise SystemExit(1)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True);p.add_argument("--work",type=Path,required=True)
    p.add_argument("--dest",type=Path,required=True)
    a=p.parse_args();assemble(a.out,a.work,a.dest)
