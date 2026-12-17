"""Read the published ledgers again, independently of the two-date renderer."""
from collections import Counter
import csv
from datetime import date
import gzip
from itertools import combinations
import json
from pathlib import Path
import re
from statistics import median


def records(path):
    with (gzip.open(path,'rt') if path.suffix=='.gz' else path.open()) as f:
        yield from csv.DictReader(f)


def audit(root: Path, paired_book=None):
    """Return rows for inclusion in the release audit. No source or clock changes."""
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    from check_overlay_coverage import model
    folder=root/"phase5"
    tests=[]
    def test(name,count):
        if count<1:
            raise AssertionError(name)
        tests.append(dict(check=name,status="PASS",detail=f"{count:,} comparisons.",source="code/check_pairs.py"))
    book=paired_book or folder/"companions.html"
    pages={q["key"]:q for q in model(book)["pages"]}
    raw=re.search(r'<script type="application/json" id="pair">(.*?)</script>',book.read_text(),re.S)
    pair=json.loads(raw[1])
    idx=pair["dates"]
    clock=json.loads((folder/"clock.json").read_text())
    assert (pair["now"],pair["sessions"],pair["end"])==(clock["spx_close"],clock["sessions"],clock["through"])
    assert (book.parent/"two_dates.png").stat().st_size>10_000
    chosen=[r for r in records(folder/"case_dates.csv") if r["match"] in idx][:5]
    contrast=next((sorted([p["match"],q["match"]]) for p,q in combinations(chosen,2)
        if p["match"][:4]==q["match"][:4] and {p["scenario"],q["scenario"]}=={"Rebound","Worse"}),None)
    assert pair["contrast"]==(contrast is not None)
    expected=contrast or ([r["match"] for r in chosen[:2]] if len(chosen)>=2 else list(idx)[:2])
    assert pair["active"]==expected
    cases=list(records(folder/"companions_dates.csv"))
    assert set(idx)=={r["match"] for r in cases}==set(pair["lines"])
    keylist=("1","3","5","10","20","final")
    for row in cases:
        entry=idx[row["match"]]
        assert entry["outcome"]==row["scenario"] and entry["sources"]==row["sources"].split()
        assert set(entry["groups"])=={"all"}|{key for key in ("both","core","wider","drop") if row[key]=="True"}
        assert entry["targets"]==[row["spx_"+k] for k in keylist]
    test("Two-date menu and default dates",len(idx))
    lines=set()
    n=0
    markets=Counter()
    current={}
    for row in records(folder/"companions.csv"):
        key,market=row["match"],row["asset"]
        entry=pair["lines"][key]
        if not row["figure"]:
            assert market not in entry
            continue
        page,rank,moves=entry[market]
        assert row["figure"]=="companions.html#"+page and rank==int(float(row["slot"]))
        assert pair["units"][market]==row["unit"]
        group=pages[page]["lines"]
        today,history=group[0],group[rank]
        # A control change cannot modify the live series for a given market.
        assert current.setdefault(market,today)==today
        assert today["end"]==row["current"]
        assert [history[k] for k in ("start","end","through")]==[row[k] for k in ("start","local_match","through")]
        assert (page,rank) not in lines
        lines.add((page,rank))
        markets[market]+=1
        assert len(moves)==len(keylist)
        for j,period in enumerate(keylist):
            value=row["final" if period=="final" else "next_"+period]
            obs=row["date_"+period]
            if value=="":
                assert moves[j] is None
            else:
                assert moves[j]==[float(value),obs]
                lag=(date.fromisoformat(idx[key]["targets"][j])-date.fromisoformat(obs)).days
                assert 0<=lag<=3
                elapsed=(date.fromisoformat(obs)-date.fromisoformat(history["end"])).days/(365.2425/12)
                k=history["x"].index(round(elapsed,5))
                assert abs(float(value)-history["y"][k])<=0.0000051
            n+=1
    assert set(markets)==set(pair["units"])
    assert len(lines)==sum(map(len,pair["lines"].values()))
    assert lines=={(q["key"],i) for q in pages.values() for i in range(1,len(q["lines"]))}
    test("Paired market labels, membership, shared current path",len(lines))
    test("Paired changes, missing quotes and local close dates",n)
    availability=0
    for a,b in combinations(idx,2):
        shared=pair["lines"][a].keys()&pair["lines"][b].keys()
        assert "SPX" in shared
        availability+=len(shared)
    test("Markets shared by two distinct dated histories",availability)
    labels=list(pair["fields"])
    now={r["metric"]:r for r in records(folder/"diagnostic_now.csv")}
    old={(r["match"],r["metric"]):r for r in records(folder/"diagnostic_matches.csv.gz")}
    def compare(row,val):
        if not row or not row["value"]:
            assert val is None
        else:
            assert val==[float(row["value"]),row["reference"],row["available"]]
    for j,m in enumerate(labels):
        assert pair["fields"][m]==[now[m][k] for k in ("title","unit","method")]
        compare(now[m],pair["present"][j])
        for d,entry in idx.items():
            compare(old.get((d,m)),entry["indicators"][j])
    test("Selected initial indicators and actual reference and availability dates",len(labels)*(len(idx)+1))
    # Validate the actual median line for every tenored selection in the cited books.
    source=model(folder/"tenor_context.html")
    n=0
    for file in sorted({m["file"] for m in source["markets"].values()}):
        markets=model(folder/file)["markets"]
        for ticker,m in source["markets"].items():
            if m["file"]!=file:
                continue
            item=markets[ticker]
            leg=item["legs"][0]
            for k,method in enumerate(("vol","shape","dtw")):
                comp=m["methods"][method]
                for i,ids in enumerate(item["menu"][k]):
                    for j,mid in enumerate(comp["mediandates"][i]):
                        if mid is None or mid<0:
                            continue
                        values={leg["d"][leg["j"][t]]:leg["moves"][t][j] for t in ids if t>=0}
                        selected=values[comp["dates"][mid]]
                        assert selected==median(values.values())
                        assert abs(selected-comp["moves"][i][j])<0.0000051
                        n+=1
    test("Every highlighted date supplies the median in the corresponding broad overlay",n)
    return tests


if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path,nargs="?",default=Path(__file__).resolve().parents[1])
    p.add_argument("--paired-book",type=Path)
    a=p.parse_args()
    for row in audit(a.root,a.paired_book):
        print(row["status"],row["check"],row["detail"])
