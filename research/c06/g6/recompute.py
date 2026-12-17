"""Independent checks of public G6 receipts. Run from repo root after snapshot.py.
No quote history or instrument readings are exported.
"""
import csv
import math
import sys
from bisect import bisect_left, bisect_right
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import fmean, stdev

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent),str(Path.cwd())]
from snapshot import get
from drivers_live import laggard


def summary():
    d = get("drivers","drivers.json")
    l = get("drivers","laggards.json")
    f = get("flows","flows.json")
    fresh = get("drivers","freshness.json")
    targets = {t["key"]:t for t in d["targets"]}
    rows = [(t["key"],r) for t in targets.values() for r in t["drivers"]]
    models = [t["model"] for t in targets.values() if t.get("model")]
    print("Drivers built", d["built_at"], "latest target",d["as_of"],"DXY",targets["DXY"]["last_date"])
    print("Inputs by date",dict(Counter(d["input_dates"].values())))
    print("Freshness ledger",dict(Counter(r["status"] for r in fresh["series"])))
    print("Pairs ending before driver",sum(r["last_common"]<d["input_dates"][r["key"]] for _,r in rows),
          "of",len(rows),"models ending before target",
          sum(t["model"]["to"]<t["last_date"] for t in targets.values() if t.get("model")))
    print("NKY",targets["NKY"]["last_date"],"paired dates",
          dict(Counter(r["last_common"] for r in targets["NKY"]["drivers"])))
    print("DXY candidates",sorted(r["key"] for r in targets["DXY"]["drivers"]),
          "multivariate",targets["DXY"]["model"]["drivers"])
    print("Quote signs use the target. Dollar panel uses USD direction.")
    assert all(q["last_common"]<=min(targets[t]["last_date"],d["input_dates"][q["key"]]) for t,q in rows)
    assert all(abs(sum(p["contrib"] for p in m["parts"])-m["fit_1m"])<.00001 and
               abs(m["act_1m"]-m["fit_1m"]-m["resid_1m"])<.00101 for m in models)
    assert all(abs(m["r2_60"]-m["r2_spark"][-1])<.00001 for m in models)
    assert all(abs(q["corr60"]-q["spark"][-1])<.00001 for _,q in rows)
    print("Linked attribution and R² endpoint identities",len(models),"correlation endpoints",len(rows))
    c = get("cftc","hist.json")
    # This is the available position-date sample, not the unobservable
    # complete FX-converted weekly count inside the Drivers job.
    stamps = set.intersection(*(set(c[k]["d"]) for k in ["EUR","JPY","GBP","AUD","NZD","CAD","CHF"]))
    start = datetime.fromisoformat(d["built_at"]).date()-timedelta(days=3*365+60)
    available = {date.fromisoformat(t).isocalendar()[:2] for t in stamps if t>str(start)}
    print("CFTC report", d["dollar"]["cftc"]["lev"]["as_of"], "available common weeks in query",
          len(available), "pack weekly cap",157)
    lagrows = [r for rows in l["rates"].values() for r in rows] + l["fx"]
    universe = set(laggard.FX) | {f"{k} {h}Y" for k in laggard.RATES for h in laggard.TENORS}
    print("Scan built",l["built_at"],"published",len(lagrows),"of",len(universe),"failures",len(l["failures"]))
    print("Absent",sorted(universe-{r["key"] for r in lagrows}))
    print("No date",[r["key"] for r in lagrows if not r.get("obs_date")])
    print("Missing windows", {r["key"]:sorted(set(l["horizons"])-set(r["h"])) for r in lagrows
                              if len(r["h"])<len(l["horizons"])})
    print("Classifications",dict(Counter(r["flag"] or "unflagged" for r in lagrows)))
    print("Carried comparisons",sum(v["carried_sessions"]>0 for r in lagrows for v in r["h"].values()))
    assert all(not v["flag"] for r in lagrows for v in r["h"].values() if v["carried_sessions"])
    moves, compared, delta, flags, differing = 0,0,0,0,[]
    for r in lagrows:
        for h,v in r["h"].items():
            assert abs(v["move"]-v["expected"]-v["resid"]) <= .01501
            moves+=1
            if r["key"] in laggard.FX and r["key"] in targets:
                target = targets[r["key"]]
                if target["last_date"]==v["date"] and not v["carried_sessions"]:
                    # Drivers reports simple returns on observed dates. Laggards
                    # takes log returns on a weekday panel with limited carry.
                    sign = -1 if r["key"].endswith("USD") else 1
                    raw = target["moves"][h]
                    dlog = sign * math.log1p(raw/100)*100
                    compared+=1
                    if abs(dlog-v["move"])>.0056:
                        delta+=1
                        differing.append((r["key"],h))
        if r["flag"]!="laggard":
            continue
        flags+=1
        h = r["horizon"]
        v,t = r["h"][h], r["trigger"]
        assert abs(v["z"])>=l["thresholds"]["z"]-.005 and abs(v["peer_z"])>=l["thresholds"]["peer_z"]-.005
        assert v["resid"]*v["expected"]<=0 and t["date"]==v["date"]
        pay = v["expected"]>0
        fx = r["key"] in laggard.FX
        assert r["direction"] == (("USD up" if pay else "USD down") if fx else ("pay" if pay else "receive"))
        rise = pay != (fx and r["key"].endswith("USD"))
        assert t["rule"].startswith("close above" if rise else "close below")
        if (t["last"]>t["prior5_high"] if rise else t["last"]<t["prior5_low"]):
            assert t["status"]=="TRIGGERED"
    print("Residual identities",moves,"flag directions, dates, thresholds and range implications",flags)
    print("Matched signed FX log moves within rounded precision",compared-delta,"of",compared,
          "different sample candidates",differing)
    print("Flow snapshot",f["generated_utc"],"daily",f["as_of"],"weekly",f["week_end"])
    print("Reported origins",[(k,o["as_of"],o["due"]) for k,o in f["origins"].items() if o["as_of"]])
    print("Unavailable",[k for k,o in f["origins"].items() if not o["as_of"]])
    print("Classes",f["coverage"]["classes"],"prospective pilots",len(f["coverage"]["prospective"]),
          "MUFG",f["coverage"]["mufg"],"HTTP",f["issuer_http"]["mufg"])
    check_flow(f)


def check_flow(f):
    c = f["coverage"]
    funds = list(csv.DictReader(Path("flows/funds.csv").read_text().splitlines()))
    assert c["classes"]==len({r["id"] for r in funds if r["bucket"]=="us"})
    assert abs(c["total"]-c["unhedged"]-c["hedged"])<2e-9
    assert abs(c["total"]-c["Japan"]-c["Europe"])<2e-9
    assert abs(c["total"]/16-c["pct"])<1e-9
    daily = {date.fromisoformat(x["date"]):x["series"] for x in f["daily"]}
    weekly = {date.fromisoformat(x["date"]):x["series"] for x in f["weekly"]}
    groups = tuple(f["weekly"][0]["series"])
    print("Days",len(daily),"weeks",len(weekly),"buckets",len(groups))
    for label,table in [("daily",daily),("weekly",weekly)]:
        joined = 0
        for s in table.values():
            if s["total"]["value"] is not None:
                assert abs(s["total"]["value"]-s["Japan"]["value"]-s["Europe"]["value"])<2e-9
                joined+=1
        print(label,"two-origin reconciliations",joined,"absent total",len(table)-joined)
    n, full, means, missing = 0,0,0,0
    for end,s in weekly.items():
        for k in groups:
            observations = [daily[end-timedelta(days=i)][k]["value"] for i in range(5)]
            if None not in observations:
                if s[k]["value"] is not None:
                    full+=1
                    n += abs(sum(observations)-s[k]["value"])<3.1e-9
            prev = [weekly.get(end-timedelta(weeks=i),{}).get(k,{}).get("value") for i in range(4)]
            if None in prev:
                assert s[k]["avg4"] is None
                missing+=1
            else:
                assert abs(s[k]["avg4"]-fmean(prev))<1.01e-9
                means+=1
    print("Five-day sums",n,"of",full,"4w means",means,"incomplete means withheld",missing)
    assert n==full
    # Independent average tie rank and sample sd. Compare an interval
    # where nine-decimal publication compression could merge ties.
    for label,table in [("daily",daily),("weekly",weekly)]:
        tests = [("value","pct","z")]
        if label=="weekly":
            tests += [("avg4","pct4","z4"), ("fx_pct","fx_rank",None)]
        ranks, zs, tied = 0,0,0
        for k in groups:
            for field, rank, z in tests:
                obs = [s[k] for s in table.values() if s[k].get(field) is not None]
                if not obs:
                    continue
                values = sorted(r[field] for r in obs)
                mu, sd, total = fmean(values), stdev(values), len(values)
                for row in obs:
                    x = row[field]
                    left,right=bisect_left(values,x)+1,bisect_right(values,x)
                    p = row[rank]*total/100
                    assert left-1e-6<=p<=right+1e-6
                    if abs((left+right)/2-p)>1e-6:
                        tied+=1
                    ranks+=1
                    if z:
                        assert abs(row[z]-(x-mu)/sd)<1e-5
                        zs+=1
        print(label,"compatible ranks",ranks,"rounded-tie ambiguity",tied,"sample z matches",zs)
    print("DXY Friday gaps",[str(end) for end,row in zip(weekly,f["weekly"]) if row["dxy"] is None])
    print("Origin table later report dates than week",
          sum(o["as_of"]>f["week_end"] for o in f["origins"].values() if o["as_of"]))


if __name__=="__main__":
    summary()
