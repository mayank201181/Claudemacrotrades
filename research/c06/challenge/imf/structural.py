"""Audit IMF Fiscal Monitor A23/A24 using independent printed columns.
Only revision status and summary differences are written, never raw term series.
Pass the path to the G4 draft checkout as the single argument.
"""
from collections import Counter
from datetime import date
from decimal import Decimal
import json
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import sys

from check import HERE, CACHE, read_issue, read_rows, write_rows, get

ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parents[1]/"g4"))
from rollforward import read
from later import LATER

COLUMNS = {"gross_financing_need_gdp":4, "government_debt_average_maturity":5,
           "nonresident_government_debt_share":10}


def squeezed(s):
    return re.sub(r"[^A-Za-z]","",s)


def amounts(cell):
    parts = re.findall(r"[–-]?\d+\.\s?\d|\.\s*\.\s*\.",cell)
    return [None if x.startswith(".") else Decimal(x.replace(" ","").replace("–","-")) for x in parts]


def printed(names):
    heading,raw = read_issue("fm")
    assert "October 2026" in heading
    # Exa extracted some country rows as blocks running down each column.
    # Verify the boundaries and counts before taking a row from any such block.
    body = raw.split("Table A23. Advanced Economies: Structural Fiscal Indicators")[-1]
    first, second = body.split("Table A24. Emerging Market and Middle-Income Economies: Structural Fiscal Indicators")
    second = second.split("Table A25. Low-Income Developing Countries:")[0]
    book = {}
    for block, table in [(first,"A23"),(second,"A24")]:
        assert all(term in block for term in ["Gross Financing","Need, 2026","2026 (years)",
              "Nonresident Holding of General Government Debt", "2025 (percent of total)",
              "last quarter of 2024 or latest available"])
        for line in block.splitlines():
            if not line.startswith("|"):
                continue
            cells = [s.strip() for s in line.split("|")[1:-1]]
            if len(cells)<13:
                continue
            name = squeezed("".join(cells[:-12]))
            if "Andorra" in name and "Australi" in name:
                group = {"Australia":4}
                n = 5
            elif "Canad" in name and "Franc" in name and "German" in name:
                group = {"Canada":3, "France":10, "Germany":11}
                n = 12
            elif "Thailand" in name and "Venezuela" in name:
                group = {"Thailand":0}
                n = 6
            else:
                group = {name:0}
                n = 1
            for label,j in group.items():
                if label not in names:
                    continue
                assert label not in book
                vals = {col:amounts(cells[-12+col]) for col in COLUMNS.values()}
                assert all(len(v)==n for v in vals.values()), (label,vals)
                book[label] = table,{col:v[j] for col,v in vals.items()}
    return book


def dated_edition(tree, rows, doc):
    script = """
import sys,json
sys.path.insert(0, 'countries/mod')
import fd_fm_pdf as f
data=json.loads(sys.stdin.read())
print(json.dumps([f.discover(data['catalogue'].encode(),r) for r in data['rows']]))
"""
    weo = {r["d"] for r in doc["rows"] if r["i"]=="imf_growth_this_year"}
    assert len(weo)==1
    issue = weo.pop()
    assert date.fromisoformat(issue).month == 10
    stub = dict(rows=rows, catalogue="PUBLICATION_DATE\n"+issue+"\n")
    return json.loads(subprocess.check_output([sys.executable,"-c",script],input=json.dumps(stub),text=True,cwd=tree))


def main(fix):
    meta = [r for r in read_rows(ROOT/"countries/source_map.csv") if r["module"]=="fd_fm_pdf"]
    fixed = [r for r in read_rows(fix/"countries/source_map.csv") if r["module"]=="fd_fm_pdf"]
    assert len(meta)==len(fixed)==72
    for a,b in zip(meta,fixed):
        if a["country"]=="India":
            assert a==b
        else:
            assert "without these tables" not in b["notes"] and a==dict(b,notes=a["notes"])
    names=set()
    for r in meta:
        r["params"] = json.loads(r["params"])
        assert r["params"]["col"] == COLUMNS[r["indicator"]]
        names.add(squeezed(r["params"]["country_label"]))
    manifest = [x for x in read_rows(HERE/"sources.csv") if x["issue"]=="fm"]
    for r in manifest:
        path=CACHE/"imf-paper"/("fm-"+r["offset"]+".md")
        assert sha256(path.read_bytes()).hexdigest() == r["sha256"]
    book = printed(names)
    assert names - set(book) == {"Euroarea","Taiwan"}, names-set(book)
    doc = get("countries","countries.json")
    second = json.loads((HERE.parents[1]/"g4/rollforward.json").read_text())["new_build"]
    builds=[{(x["c"],x["i"]):x for x in data["rows"]} for data in (doc,read(second),read(LATER))]
    before, after = [dated_edition(tree,meta,doc) for tree in (ROOT,fix)]
    outputs, revisions, sizes = [],Counter(),[]
    for r,old,url in zip(meta,before,after):
        country, indicator = r["country"], r["indicator"]
        p = r["params"]
        table,row = book.get(squeezed(p["country_label"]),("",{}))
        printed_value = row.get(p["col"])
        assert "/april/" in old and (old==url if country=="India" else url==manifest[0]["url"])
        assert (printed_value is not None)==(r["status"]=="PASS")
        if printed_value is None:
            continue
        key = country,indicator
        pin = builds[0][key]
        assert all(b[key]["st"]=="retained" and b[key]["e"]=="HTTP 403" and
                   (b[key]["v"],b[key]["d"],b[key]["src"])==(pin["v"],pin["d"],old) for b in builds)
        assert pin["d"]==r["obs_date"] and date.fromisoformat(pin["d"]).month==4
        assert Decimal(str(pin["v"]))==Decimal(r["value"])
        delta = printed_value - Decimal(str(pin["v"]))
        revisions[country=="India",indicator,bool(delta)]+=1
        if indicator=="gross_financing_need_gdp":
            sizes.append((abs(delta),country,delta))
        outputs.append(dict(country=country,indicator=indicator,table=table,observation=pin["d"],
                selector_before=old.split("/")[-3],selector_after=url.split("/")[-3],
                comparison="differs" if delta else "same_at_print_precision",status=pin["st"]))
    write_rows(HERE/"structural.csv",outputs)
    print("Displayed",len(outputs),"remaining absent",len(meta)-len(outputs),"three builds retained")
    for key, n in sorted(revisions.items()):
        print("India" if key[0] else "other",key[1],"differs" if key[2] else "same",n)
    print("Largest financing changes, pp of GDP",[(c,str(d)) for _,c,d in sorted(sizes,reverse=True)[:3]])


if __name__=="__main__":
    main(Path(sys.argv[1]).resolve())
