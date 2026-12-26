"""Check the pinned compact file against the October IMF statistical tables.

The tables do not tell us the SDMX last-actual boundary. Match the stated WEO
target year separately from the publication date. Do not treat calendar and fiscal
series from different IMF publications as an automatically valid comparison.
"""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from assemble import read_rows, write_rows
from snapshot import CACHE, get

ISSUES = json.loads((HERE/"fetch.mjs").read_text().split("export const issues = ")[1].split(";")[0])
ALIAS = {"Euro Area":"Euro area","Taiwan Province of China":"Taiwan","Korea":"South Korea"}
NAMES = {"Net Lending/Borrowing":"budget_balance", "Gross Debt":"government_debt"}
DIRECT = {"government_revenue_gdp":"revenue", "government_spending_gdp":"spending",
          "government_debt_gdp":"government_debt", "budget_balance_gdp":"budget_balance"}
MANIFEST = []


def read_issue(key):
    pieces, offset = [], 0
    while True:
        path = CACHE/"imf-paper"/f"{key}-{offset}.md"
        text = path.read_text()
        header, part = text.split("\n\n",1)
        assert "URL: "+ISSUES[key] in header
        MANIFEST.append(dict(issue=key,offset=offset,url=ISSUES[key],
            sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            cached_utc=datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(timespec="seconds")))
        pieces.append(part.split("\n\n[Showing characters")[0].rstrip())
        m = re.search(r"offset=(\d+) to read more",part)
        if not m:
            break
        assert int(m[1]) > offset
        offset = int(m[1])
    return header, " ".join(pieces).replace("−","-").replace("–","-").replace("*","")


def parse_rows(table):
    for row in table.splitlines():
        if not row.startswith("|"):
            continue
        parts = [s.strip() for s in row.strip("|").split("|")]
        country = re.sub(r"\s*\d+$", "", parts[0])
        yield ALIAS.get(country, country), parts[1:]


def values(items, start, end):
    return {start+i:Decimal(v) for i,v in enumerate(items[:end-start+1])
            if re.fullmatch(r"-?\d+\.\d",v)}


def tables(universe):
    head, weo = read_issue("weo")
    vintage = datetime.strptime(head.split("\n")[0].split("; ")[-1], "%B %d, %Y").date()
    assert "Online Table A2. Advanced Economies: Real GDP" in weo
    out = defaultdict(dict)
    for num, key in [(2,"growth"),(4,"growth"),(6,"inflation"),(7,"inflation"),(8,None)]:
        part = weo.split(f"## Online Table A{num}. ",1)[1].split(f"## Online Table A{num+1}. ",1)[0]
        if num == 2:
            part = part.split("Real Total Domestic Demand Advanced Economies")[0]
        years = [int(x) for x in re.findall(r"\b20\d{2}\b", part[:540])]
        assert set(range(2018,2028)) <= set(years), (num,years)
        country = None
        for name,row in parse_rows(part):
            if num == 8 and name and not any(row):
                # A8 also has subheads (e.g. Germany, France, Italy) outside the
                # dashboard's aggregate universe. Never reuse a previous heading.
                country = name if name in universe else None
            if key and name in universe:
                # A2 and A4 put 2025, 2026, 2027 in columns 9-11. A6 and A7
                # present period averages before any end-of-year columns.
                out[name,key][f"WEO A{num}"] = values(row[1:],2018,2027)
            if num == 8 and country and name in NAMES:
                assert "WEO A8" not in out[country,NAMES[name]]
                out[country,NAMES[name]]["WEO A8"] = values(row[1:],2018,2027)

    header, fm = read_issue("fm")
    assert "October 2026" in header and "based on the October 2026 World Economic Outlook database" in fm
    for n, metric, label in ((1,"budget_balance","Overall Balance"),(5,"revenue","Revenue"),
                             (6,"spending","Expenditure"),(7,"government_debt","Gross Debt")):
        for i in (n,n+8):
            part = fm.split(f"Table A{i}. ",1)[1].split(f"Table A{i+1}. ",1)[0]
            assert "General Government "+label in part[:161] and "Percent of GDP" in part[:201]
            assert re.search(r"2017 \| 2018.+?2025 \| 2026 \| 2027.+?2031",part[:560]), i
            for name,row in parse_rows(part):
                if name in universe:
                    assert len(row) == 15, (name,i,len(row))
                    out[name,metric][f"FM A{i}"] = values(row,2017,2031)
    _, asia = read_issue("asia")
    assert "real GDP growth" in asia and "2025 | 2026 | 2027" in asia
    for name,row in parse_rows(asia):
        if name in universe:
            out[name,"growth"]["Asia REO"] = values(row, 2025,2027)
    return vintage, out


def main():
    records = get("countries","countries.json")["rows"]
    universe = {r["c"] for r in records if r["i"] == "imf_growth_this_year"}
    blocked = {(r["country"],r["indicator"]) for r in read_rows(HERE.parents[1]/"g4/ledger.csv")
               if r["source_status"] == "source_blocked" and r["endpoint"] == "api.imf.org"}
    vintage, data = tables(universe)
    matches = []
    for r in records:
        c, i = r["c"], r["i"]
        if (c,i) not in blocked:
            continue
        m = re.fullmatch(r"imf_(growth|inflation|government_debt|budget_balance)_(this|next)_year",i)
        if m:
            field = m[1]
            target = vintage.year + int(m[2]=="next")
            assert r["d"] == vintage.isoformat()
            assert f"reference year {target}" in r["note"]
            assert r["u"] == ("% y/y" if field in ("growth","inflation") else "% GDP")
        elif i in DIRECT:
            field = DIRECT[i]
            target = int(r["d"][:4]) - int(r["d"][5:] in ("03-31","09-30"))
            assert r["u"] == "% GDP"
        else:
            continue
        actual = Decimal(str(r["v"]))
        for label,raw in data[c,field].items() or [("unavailable",{})]:
            benchmark = raw.get(target)
            if benchmark is None:
                state = "no_print_table"
            elif label.startswith("FM") and c in ("Singapore","New Zealand"):
                state = "fiscal_vs_calendar"
            elif abs(benchmark-actual) <= Decimal("0.05"):
                state = "agrees"
            else:
                state = "review"
            matches.append(dict(country=c, indicator=i, published_date=r["d"], year=target, source=label, check=state,
                difference_at_one_decimal="" if benchmark is None else round(actual,1)-benchmark))
    print("Comparison results", Counter(r["check"] for r in matches))
    keys = defaultdict(set)
    for row in matches:
        keys[row["country"],row["indicator"]].add(row["check"])
        if row["check"] == "review":
            print("Review", *row.values())
    print("Distinct rows",len(keys),Counter(tuple(sorted(t)) for t in keys.values()))
    print("Sources", Counter(r["source"] for r in matches))
    write_rows(HERE/"checks.csv", matches)
    write_rows(HERE/"sources.csv",MANIFEST)


if __name__=="__main__":
    main()
