"""Compare displayed trade rankings against WITS' separate public narrative editions."""
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal as D
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from assemble import read_rows, write_rows, ROOT
from snapshot import CACHE, get

MANIFEST = []
PARTNER = re.compile(r"^([1-5])\. .+? (exports to|imports from) (.+?) worth US\$ ([\d,]+) million, with a partner share of ([\d.]+) percent\.",re.M)
PRODUCT = re.compile(r"^([1-5])\. .+? (exported|imported) (.+?) , worth ([\d,.]+) \(US\$ Thousands\)\.",re.M)


def read(iso, yr):
    f = CACHE/"wits-text"/f"{iso}-{yr}.md"
    text = f.read_text()
    url = f"https://wits.worldbank.org/CountryProfile/en/Country/{iso}/Year/{yr}/Summarytext"
    assert "URL: "+url in text
    years = set(re.findall(r"(?:Trade Summary |top 5 Export and Import partners |Top 5 Products exports imports at HS 6 digit level )(\d{4})",text))
    assert len(years) == 1
    year = years.pop()
    assert yr in {year, "LTST"}
    out = {}
    for regex,name in [(PARTNER,"partners"),(PRODUCT,"products")]:
        for n,direction,label,*nums in regex.findall(text):
            key = ("exports" if direction.startswith("ex") else "imports") + "_top5_" + name
            rows = out.setdefault(key,[])
            assert len(rows) + 1 == int(n), (f.name,n,key)
            rows.append((norm(label),*[D(v.replace(",","")) for v in nums]))
    if out:
        assert len(out) == 4 and all(len(x)==5 for x in out.values()), f
    else:
        assert "value of exports (FoB) was not available" in text and "value of imports (CIF) was not available" in text
    MANIFEST.append(dict(iso=iso,url=url,year=year,items=sum(map(len,out.values())),
                         cached_utc=datetime.fromtimestamp(f.stat().st_mtime, timezone.utc).isoformat(timespec="seconds"),
                         sha256=hashlib.sha256(f.read_bytes()).hexdigest()))
    return year, out


def norm(s):
    return " ".join(s.split())


def item(obj):
    if "product" in obj:
        return norm(obj["product"]), D(str(obj["usd_thousands"]))
    return norm(obj["partner"]), D(str(obj["usd_millions"])), D(str(obj["share_pct"]))


def main():
    countries = {r["country"]:r["url"].split("/Country/")[1].split("/")[0]
                 for r in read_rows(ROOT/"countries/source_map.csv")
                 if r["indicator"]=="exports_top5_partners" and "wits.worldbank" in r["url"]}
    rows = {(r["c"],r["i"]):r for r in get("countries","countries.json")["rows"]}
    ledger = {(r["country"],r["indicator"]):r for r in read_rows(HERE.parents[1]/"g4"/"ledger.csv")
              if r["shown"]=="1" and r["endpoint"]=="wits.worldbank.org"}
    checks = []
    for c, iso in sorted(countries.items()):
        date = rows[c,"exports_top5_partners"]["d"]
        year, print_rows = read(iso,date[:4])
        latest, summary = read(iso,"LTST")
        assert print_rows and summary
        assert year == latest and print_rows == summary, iso
        if iso == "AUS":
            # A newer year in the page title alone must not qualify.
            for y in range(int(year)+1,int(get("countries","countries.json")["as_of"][:4])):
                assert not read(iso,str(y))[1]
        for country,i in sorted(ledger):
            if country != c:
                continue
            r = rows[c,i]
            assert r["d"] == date and ledger[c,i]["source_status"] == "source_blocked"
            v = json.loads(r["v"])
            rank = ""
            if i == "main_commodity_export":
                top = print_rows["exports_top5_products"]
                assert top.count(item(v)) == 1
                rank = top.index(item(v))+1
                observed = [item(v)]
                official = [top[rank-1]]
            else:
                observed = [item(x) for x in v]
                official = print_rows[i]
                assert len(observed)==len(official)==5
            labels = sum(a[0]==b[0] for a,b in zip(observed,official))
            values = sum(a[1:]==b[1:] for a,b in zip(observed,official))
            verdict = "agrees" if observed == official else "inspect"
            if verdict != "agrees":
                print(c,i,[(a[0],b[0]) for a,b in zip(observed,official) if a!=b])
            checks.append(dict(country=c,iso=iso,indicator=i,date=date,year_latest_text=latest,
                               items=len(observed),labels=labels,values_and_shares=values,
                               export_rank=rank,check=verdict))
    assert len(checks)==len(ledger)
    print(Counter(v["check"] for v in checks),sum(v["items"] for v in checks),
          Counter(v["export_rank"] for v in checks))
    write_rows(HERE/"checks.csv",checks)
    write_rows(HERE/"sources.csv",MANIFEST)


if __name__=="__main__":
    main()
