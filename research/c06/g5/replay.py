"""Run against a specified checkout. No report file, raw prices or private cache needed."""
import json
import sys
from datetime import datetime, timedelta, timezone
from math import erf, sqrt
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pandas as pd

from check import HERE, get, TENORS
from market import ASOF, LOWER, rank, treasury

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
from hybrid import attention
from vol import dtcc, engine, sources


def rates():
    total = wrong_hits = wrong_rv = wrong_move = 0
    for symbol, values in treasury().items():
        if symbol not in {"US2Y","US10Y"}:
            continue
        days=sorted(values)
        series=[round(values[d][0]*100) for d in days]
        frame=pd.DataFrame([values[d] for d in days],index=pd.DatetimeIndex(days),columns=["close","high","low"])
        for t in TENORS:
            o=engine.outcomes(frame,{"unit":"bp"},t)
            fixed=get("vol",f"assets/{symbol}.json")["tenors"][str(t)]["fixed"]
            exact=[abs(series[j]-series[j-t]) for j in range(t,len(days)) if days[j]>=LOWER]
            var=[sum((series[k]-series[k-1])**2 for k in range(j-t+1,j+1))
                 for j in range(t,len(days)) if days[j]>=LOWER]
            hits=sum(abs(series[j]-series[j-t])>fixed for j in range(t,len(days)) if days[j-t]>=LOWER)
            cut=engine.day(ASOF)
            def wrong(field, numbers):
                p=engine._percentiles(o[field][-1],o["end"],o[field],cut)["1Y"]
                return abs(rank(numbers[:-1],numbers[-1])-p["p"])>1e-6
            wrong_move+=wrong("terminal_abs",exact)
            wrong_rv+=wrong("classic_rv",var)
            wrong_hits+=engine._hits(o,None,t,fixed,cut)["cohorts"]["1Y"]["terminal"]["hits"]!=hits
            total+=1
    return dict(cells=total,bad_terminal_counts=wrong_hits,bad_rv_ranks=wrong_rv,bad_move_ranks=wrong_move)


def scanner():
    # Only the two focal instruments compete for the shared orientation slot.
    with TemporaryDirectory() as name:
        stage=Path(name)
        paths=[f"{a}_{direction}" for a in ("KOSPI","STI") for direction in ("up","down")]
        (stage/"evolving"/"charts").mkdir(parents=True)
        for item in paths+["charts/KOSPI__STI"]:
            rel=f"evolving/{item}.json"
            (stage/rel).write_text(json.dumps(get("hybrid",rel)))
        attention.build(stage,{},{},ASOF)
        kept=json.loads((stage/"evolving"/"attention"/"1Y.json").read_text())["rows"]
        selected=[r["score"] for r in kept if {r["a"],r["b"]}=={"KOSPI","STI"} and
                  r["tenor"]==63 and r["signals"]==["extreme"]]
        cutoff=get("hybrid","evolving/attention/1Y.json")["rows"][-1]["score"]
        return dict(four_shards_standalone=selected,published_unrelated_cutoff=cutoff)


def tape():
    # A synthetic zero-carry ATMF call with three independent IDs per cross.
    # Quote currency premium for unit base notional. Spot from synchronous USD legs.
    seed=20261216
    t=datetime.strptime(str(seed),"%Y%m%d").replace(hour=8,tzinfo=timezone.utc)
    when=t.date().isoformat()
    rng=Random(seed)
    vol=rng.uniform(.08,.14)
    routes=dtcc.configure()
    usd={k:rng.uniform(.5,2.) for k in sorted({k for x in routes for k in (x[:3],x[3:])})}
    usd["USD"]=1.
    lookup=dtcc.spot_lookup({s:{int(t.timestamp()):usd[s[:3]]/usd[s[3:]]} for s in routes})
    universe=sources.fx_universe()
    published={s["symbol"]:s for s in get("vol","vol.json")["universe"]}
    routes_missing=[]; misrouted={}; accepted=0
    for s in sorted(universe):
        a,b=s[:3],s[3:]
        origin=dtcc.tape.INDEX_PAIR.get(frozenset((a,b)))
        if origin is None or not lookup(s,t):
            routes_missing.append(s)
            continue
        spot=usd[a]/usd[b]
        days=30
        cost=spot*erf(vol*sqrt(days/365)/sqrt(8))
        row=dict.fromkeys(dtcc.tape.FIELDS,"")
        row.update(action="NEWT",event="TRAD",exec=t.isoformat(),product="FX Option Vanilla",
                   expiry=(t+timedelta(days=days)).date().isoformat(),style="EURO",
                   call_currency=a,put_currency=b,ccy1=a,ccy2=b,n1="1",n2=str(spot),
                   strike_pair=s,strike=str(spot),premium_ccy=b,premium=str(cost))
        with patch.object(dtcc.tape,"report_rows",return_value=[dict(row,id=str(j)) for j in range(3)]):
            parsed=dtcc.extract_day(None,when,lookup)["atm"]
        marks=list(dtcc.quote_rows(when,{when:{(k,21):v for k,v in parsed.items()}}))
        assert len(marks)==1 and marks[0]["n"]==3 and abs(marks[0]["iv"]-vol*100)<1e-5
        key=marks[0]["symbol"]
        if key!=s:
            assert key not in universe
            misrouted[s]=key
        else:
            accepted+=1
    return dict(catalog=len(universe),accepted_under_catalog_key=accepted,
                no_spot_route=routes_missing,synthetic_marks_outside_catalog=misrouted,
                misrouted_symbols_with_public_prints=sorted(k for k in misrouted if published[k].get("dtcc_last_print")))


if __name__=="__main__":
    result=dict(scanner=scanner(),dtcc=tape(),rates=rates())
    print(json.dumps(result,indent=2,sort_keys=True))
