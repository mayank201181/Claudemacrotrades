"""Offline Treasury challenge. Run with CHECKOUT after g2/check.py and snapshot.py.
Cache hybrid/evolving/{US2Y,US10Y,US30Y}_{up,down}.json via snapshot.download.
Keep each published strike, eligibility convention and expiry fixed. No prices leave RAM.
"""
import base64, csv, gzip, json, os, sys
from collections import Counter
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from dateutil.relativedelta import relativedelta
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
from hybrid import scanner, verify_statistics, verify_a44

C = Path(os.environ['C06_CACHE'])
ANCHORS = ('US2Y','US10Y','US30Y')


def read(name):
    return json.loads((C/name).read_bytes())


def rates(cut, first):
    ticks = {f"US{t}Y": {} for t in (2,5,10,30)}
    for year in range(first.year, cut.year+1):
        with (C/"public_treasury"/f"{year}.csv").open(encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                d = datetime.strptime(row["Date"],"%m/%d/%Y").date()
                if first <= d <= cut:
                    for sym,v in ticks.items():
                        q = row.get(f"{sym[2:-1]} Yr","")
                        if q not in {"","N/A"}:
                            ticks_bp = Decimal(q)*100
                            assert ticks_bp == int(ticks_bp), "Treasury quote exceeds replay precision"
                            v[d] = int(ticks_bp)
    prices = {s:{d:v/100 for d,v in vals.items()} for s,vals in ticks.items()}
    for lo,hi in [(2,10),(2,30),(5,30)]:
        for book in (ticks,prices):
            a,b = book[f"US{lo}Y"],book[f"US{hi}Y"]
            book[f"US{lo}Y{hi}Y"] = {d:b[d]-a[d] for d in a.keys() & b.keys()}
    return ticks,prices


def regime(ticks,prices):
    spread = ticks["US2Y10Y"]
    days = sorted(spread)
    # Force a match in two other factors so the third (slope) is decisive.
    # Append one synthetic reference observation exactly on the threshold.
    dates = pd.DatetimeIndex(days + [days[-1]+relativedelta(days=1)])
    data = {s:pd.Series([prices[s][d] for d in days]+[x],index=dates)
            for s,x in (("US2Y",1.0),("US10Y",1.5))}
    data.update(DXY=pd.Series(1.,index=dates), VIX=pd.Series(1.,index=dates))
    scan,_ = scanner._regimes(data,{})
    check = verify_statistics.regimes(pd.DataFrame(data))
    boundary = [pd.Timestamp(d) for d in days if spread[d]==50]
    return dict(exact_50bp=len(boundary),scanner_wrong=sum(not scan[d] for d in boundary),
                verifier_wrong=sum(not check[d] for d in boundary))


def comparisons():
    meta = read("hybrid/hybrid.json")
    cut = date.fromisoformat(meta["as_of"])
    first = min(date.fromisoformat(r["first_date"]) for r in meta["universe"] if r["symbol"] in ANCHORS)
    books,prices = rates(cut,first)
    groups = {k:Counter() for k in ("recent_outright","full_outright","recent_spread","full_spread")}
    worst = {}
    for anchor in ANCHORS:
        for label,sign in [("up",1),("down",-1)]:
            doc = read(f"hybrid/evolving/{anchor}_{label}.json")
            assert doc['as_of']==meta['as_of'] and doc['build_id']==meta['build_id']
            for values in json.loads(gzip.decompress(base64.b64decode(doc["data"]))):
                row = dict(zip(doc["columns"],values,strict=True))
                partner = doc['candidates'][row['ci']]
                if partner not in books:
                    continue
                t = doc['tenors'][row['ti']]
                span = doc['cohorts'][row['si']]
                group = ("recent" if row["si"] else "full")+("_spread" if partner.count("Y")>1 else "_outright")
                result = groups[group]
                start = first if not row["si"] else cut-relativedelta(months=int(span[:-1])*(12 if span[-1]=='Y' else 1))
                days = sorted(d for d in books[anchor].keys() & books[partner].keys() if d>=start)
                def events(k,direction,barrier):
                    ticks = np.array([books[k][d] for d in days])
                    v = np.array([prices[k][d] for d in days])
                    ok = (ticks[:-t]!=0)&(ticks[t:]!=0)
                    scalar = np.array([x if x is not None else np.nan for x in verify_statistics.changes(v.tolist(),t,True)])
                    return ok, dict(exact=direction*(ticks[t:]-ticks[:-t])>=barrier,
                                    published=direction*(v[t:]-v[:-t])>=barrier/100,
                                    scanner=direction*scanner._changes(v,t,True)>=barrier/100,
                                    verifier=direction*scalar>=barrier/100,
                                    a44=direction*verify_a44.change(v[:-t],v[t:],"bp")>=barrier)
                x,a = events(anchor,sign,doc['anchor_move'])
                y,b = events(partner,row["side"],row["move"])
                ok = x&y
                counts = {k:[int(v.sum()) for v in (ok,ok&a[k],ok&b[k],ok&a[k]&b[k])] for k in a}
                assert counts["published"]==[row[k] for k in ('n','a','c','j')]
                result["cells"] += 1
                for k in counts.keys()-{"exact"}:
                    result[k+"_wrong"] += int(counts[k]!=counts["exact"])
                diff = abs(counts["published"][-1]-counts["exact"][-1])
                result["published_joint_wrong"] += int(diff>0)
                if counts['published']!=counts['exact'] and diff>worst.get(group,(-1,))[0]:
                    worst[group] = diff,dict(contract=[anchor,label,partner,t,span],
                        published_n_a_c_j=counts["published"],exact_n_a_c_j=counts["exact"])
    summary = sum(groups.values(),Counter())
    assert summary["cells"] and len(worst)==len(groups)
    return dict(through=cut.isoformat(),comparisons=groups,totals={k:summary[k] for k in next(iter(groups.values()))},
                fixed_strike_examples={k:v[1] for k,v in worst.items()},regime=regime(books,prices))


if __name__=="__main__":
    print(json.dumps(comparisons(),indent=2,sort_keys=True))
