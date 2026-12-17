"""Replay all cross-tab checks at the second freeze. A new build can revise an unchanged date."""
from collections import Counter
from datetime import date
import hashlib
import json
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import consistency as cc
from snapshot import CACHE, get, REFS
from challenge.g1g6 import fx_window as fw
from assemble import read_rows, write_rows

LATER = CACHE/"audit-follow"
CHECKS = {(r["branch"],r["path"]):r["sha256"] for r in read_rows(HERE/"files.csv")}


def late(branch, name):
    if (branch,name) not in CHECKS:
        return get(branch,name)
    raw=(LATER/branch/name).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==CHECKS[branch,name]
    return json.loads(raw)


def peer_change(summary):
    old=get("drivers","laggards.json")
    current=late("drivers","laggards.json")
    assert old["built_at"]<late("trend","ta_summary.json")["as_of"]<current["built_at"]
    earlier, newer = (cc.rows(x,"fx","key") for x in (old,current))
    out=[]
    for k,row in sorted(summary.items()):
        peer=row.get("laggard")
        if not peer:
            continue
        assert peer["as_of"]==old["built_at"]
        h=peer["horizon"]
        a,b=earlier[k]["h"][h],newer[k]["h"][h]
        sign=-1 if k.endswith("USD") else 1
        assert a["date"]==b["date"]==peer["last_bar_date"]
        assert sign*a["z"]==peer["quote_z"]
        assert peer["flag"]==(earlier[k]["flag"] or None)==(newer[k]["flag"] or None)
        out.append(dict(asset=k,window=h,day=a["date"],aligned_to_trend=peer["matched"],
                        used=peer["as_of"],latest=current["built_at"],
                        later_minus_summary_quote_z=round(sign*(b["z"]-a["z"]),6),
                        matches_embedded_edition=True,flag_unchanged=True))
    write_rows(HERE/"peers.csv",out)
    return {x["asset"]:x for x in out}


def check():
    editions=read_rows(HERE/"editions.csv")
    assert {r["branch"]:r["prior"] for r in editions}==REFS
    assert {r["branch"] for r in editions if r["revision"]!=r["prior"]}=={b for b,p in CHECKS}
    before={(r["c"],r["i"]):r for r in get("countries","countries.json")["rows"]}
    cc.OUT.clear()
    with patch.object(cc,"get",late), patch.object(fw,"CACHE",LATER), patch.dict(fw.EXPECTED,CHECKS):
        summary=cc.trend()
        cc.cot(summary)
        rows=cc.policy_and_rates()
        cc.flows(rows)
        cc.clocks(summary,rows)
        cc.receipts()
    peers=peer_change(summary)
    for i,x in enumerate(cc.OUT):
        kind,label,left,right,a,b,result,delta,unit,why = x
        if kind=="Policy decision":
            # The primary file stores differences to the original decision,
            # not an absolute rate. Update only the observation being tested.
            key=label,"policy_rate"
            delta=round(float(delta)+100*(before[key]["v"]-rows[key]["v"]),5)
            result="newer_decision" if delta else "value_match"
            why="Official decision against later compact edition. The announcement can precede effectiveness."
        elif kind.startswith("Residual z "):
            p=peers[label]
            assert abs(float(delta)+p["later_minus_summary_quote_z"])<1e-8
            assert a==b and (result=="match")==(delta==0)
            if result=="unresolved":
                result="different_build"
                why="Trend agrees with the exact earlier scan used. Same observation, revised z. Flags unchanged."
        elif kind=="Two-year input" and result=="unresolved":
            assert label=="EUR/Euro area" and a==b
            d=next(d for d in late("drivers","drivers.json")["dollar"]["rates"] if d["ccy"]=="EUR")
            bank=rows["Euro area","yield_2y"]
            assert "SR_2Y" in bank["src"] and bank["ag"]=="ECB"
            assert d["other_2y"]==round(bank["v"],3) and abs(delta)<=.055
            result="same_at_precision"
            why="Same ECB AAA zero-coupon observation. Drivers prints three decimal places, Countries four."
        elif kind=="FX reference" and label.startswith("India/"):
            assert rows["India","fx_usd"]["ag"]=="Reserve Bank of India"
            why="The RBI reference has replaced the ECB cross. Its fixing time differs from the New York roll."
        elif kind=="Watchdog" and label=="Flows":
            why="Watchdog and report dates compared separately from the study's collection cadence."
        cc.OUT[i]=(kind,label,left,right,a,b,result,delta,unit,why)
    assert not [x[:4] for x in cc.OUT if x[6]=="unresolved"]
    prior=read_rows(HERE.parent/"consistency.csv")
    cols=list(prior[0])
    index={tuple(x[k] for k in cols[:4]):x for x in prior}
    assert len(index)==len(cc.OUT) and set(index)=={x[:4] for x in cc.OUT}
    revised=[]
    for row in cc.OUT:
        prev=index[row[:4]]
        cur=dict(zip(cols,row))
        change=any(str(cur[k])!=prev[k] for k in ("result","difference","left_date","right_date"))
        if change or row[0]=="Watchdog":
            revised.append({**cur,"prior_result":prev["result"]})
    write_rows(HERE/"differences.csv",revised)
    # The sparse contract is passed to Trend with the same 156-report window.
    history=get("cftc","hist.json")
    spans={}
    for row in summary.values():
        c=row.get("cftc")
        if not c:
            continue
        series=history[c["contract"]]
        days=[date.fromisoformat(d) for d,v in zip(series["d"],series[c["group"]],strict=True) if v is not None][-156:]
        assert len(days)==156 and len({d.isocalendar()[:2] for d in days})==156
        spans[c["contract"]]=(days[-1]-days[0]).days//7+1
    health=late("health","health.json")
    checked={"utc":editions[0]["utc"],"branches":len(editions),"updated":len({b for b,_ in CHECKS}),
        "checks":len(cc.OUT),"verdicts":dict(Counter(x[6] for x in cc.OUT)),
        "confluence":dict(Counter(x[6] for x in cc.OUT if x[0]=="Daily confluence")),
        "cot_mappings":sum(x[0]=="Quote z" and x[6]=="match" for x in cc.OUT),
        "cot_distinct_contracts":len(spans),"cot_156_report_spans_weeks":dict(Counter(spans.values())),
        "over_three_calendar_years":sorted(k for k,n in spans.items() if n>157),
        "peer_rows":len(peers),"changed_peer_z":sum(x["later_minus_summary_quote_z"]!=0 for x in peers.values()),
        "max_abs_peer_difference":max(abs(x["later_minus_summary_quote_z"]) for x in peers.values()),
        "health_utc":health["checked_utc"],"tab_states":{x["branch"]:x["status"] for x in health["tabs"]},
        "job_failures":[str(x).split(":")[0] for x in health["failing_jobs"]]}
    (HERE/"summary.json").write_text(json.dumps(checked,indent=2,sort_keys=True)+"\n")
    print(json.dumps(checked))


if __name__=="__main__":
    check()
