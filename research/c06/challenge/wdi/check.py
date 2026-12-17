"""Distinguish same-year WDI print corroboration from a within-dashboard identity."""
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal as D
import hashlib
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from assemble import write_rows, read_rows
from snapshot import CACHE, get

ALIASES = {"Korea, Rep.": "South Korea"}
SOURCES = []
SPECS = {
    "6.8": ("net_fdi_inflows_gdp", "Global Private Financial Flows", "Foreign direct investment, net inflows", "% of GDP", [1]),
    "4.8": ("trade_openness_gdp", "Structure of demand", "Exports of goods and services | | Imports of goods and services", "% of GDP", [9,11]),
    "4.4": ("commodity_export_share", "Structure of merchandise exports", "Food | | Agricultural raw materials | | Fuels | | Ores and metals", "% of total", [3,5,7,9]),
}


def load_table(key):
    name, title, desc, unit, idx = SPECS[key]
    f = CACHE / "wdi-paper" / f"{key}-0.md"
    text = f.read_text()
    url = "https://wdi.worldbank.org/table/" + key
    assert "URL: "+url in text and title in text and desc in text and "to read more" not in text
    rows = [[v.strip() for v in line.strip("|").split("|")] for line in text.splitlines() if line.startswith("|")]
    i = next(i for i, r in enumerate(rows) if all(re.fullmatch(r"20\d\d", v) for v in r))
    years = rows[i]
    assert all((rows[i-1][j] or rows[i-1][j-1]) == unit for j in idx)
    assert len({years[j] for j in idx}) == 1
    year = years[idx[0]]
    assert year == max(years)
    table = {}
    for r in rows[i+1:]:
        if len(r) != len(years)+1:
            continue
        if all(re.fullmatch(r"-?\d+\.\d", r[j+1]) for j in idx):
            c = ALIASES.get(r[0],r[0])
            assert c not in table
            table[c] = sum(D(r[j+1]) for j in idx)
    SOURCES.append(dict(table=key,indicator=name,year=year,url=url,
                        sha256=hashlib.sha256(f.read_bytes()).hexdigest(),
                        cached_utc=datetime.fromtimestamp(f.stat().st_mtime, timezone.utc).isoformat(timespec="seconds")))
    return name, year, table, len(idx)*D(".05")


def quotient(a, b):
    return D(100) * (a-b) / (100+b)


def in_rounding_interval(growth, population, per_capita):
    # The numerator is increasing and the denominator decreasing in the
    # implied growth rate. All three printed annual changes have four decimals.
    e = D(".00005")
    assert min(growth, population) > -100+e
    return (quotient(growth-e, population+e) <= per_capita+e and
            quotient(growth+e, population-e) >= per_capita-e)


def main():
    doc = get("countries", "countries.json")
    compact = {(r["c"],r["i"]):r for r in doc["rows"]}
    ledger = {(r["country"],r["indicator"]):r for r in read_rows(HERE.parents[1]/"g4"/"ledger.csv")}
    checks, identities = [], []
    series = {}
    for c in sorted({k[0] for k in compact}):
        slug = re.sub("[^a-z]+", "_", c.lower()).strip("_")
        hist = get("countries",f"hist/{slug}.json")
        for i, t in hist.items():
            series[c,i] = {d:D(str(v)) for d,v in t.get("p",[]) if isinstance(v,(int,float))}
        if (c,"gdp_usd") not in compact:
            continue
        ids = ("gdp_usd","population","gdp_per_capita_usd")
        assert all(compact[c,i]["u"].startswith("% y/y") for i in ids)
        a,b,k = (series[c,i] for i in ids)
        dates = a.keys() & b.keys() & k.keys()
        assert all(max(dates) == compact[c,i]["d"] for i in ids)
        triplets = [(a[d],b[d],k[d]) for d in dates]
        ok = sum(in_rounding_interval(*v) for v in triplets)
        perturbed = sum(in_rounding_interval(x,y,z+D(".01")) for x,y,z in triplets)
        err = max(abs(quotient(x,y)-z) for x,y,z in triplets)
        identities.append(dict(country=c,first=min(dates),last=max(dates),comparisons=len(dates),
                               within_rounding=ok,overstated_by_one_bp_pass=perturbed,max_abs_pp=f"{err:.8f}"))
        assert ok == len(dates) and not perturbed
    for key in SPECS:
        indicator, year, table, tol = load_table(key)
        for (c,i), row in sorted(compact.items()):
            if i != indicator:
                continue
            assert ledger[c,i]["source_status"] == "source_blocked" and ledger[c,i]["shown"] == "1"
            assert ledger[c,i]["unit"].startswith("%")
            same = year == row["d"][:4]
            value = D(str(row["v"])) if same else series.get((c,i),{}).get(year+"-12-31")
            diff = None if c not in table or value is None else abs(value-table[c])
            verdict = ("no_table_counterpart" if c not in table else "no_history" if value is None
                       else "agrees" if diff <= tol+D(".00005") else "outside_rounding")
            checks.append(dict(country=c,indicator=i,table=key,edition_year=year,last_year=row["d"][:4],
                               scope="current" if same else "historical",check=verdict,
                               abs_pp="" if diff is None else diff,rounded_inputs_halfwidth_pp=tol))
    print(Counter((r["table"],r["scope"],r["check"]) for r in checks))
    print(len(identities),sum(r["comparisons"] for r in identities),max(r["max_abs_pp"] for r in identities))
    write_rows(HERE/"sources.csv",SOURCES)
    write_rows(HERE/"checks.csv",checks)
    write_rows(HERE/"identities.csv",identities)


if __name__ == "__main__":
    main()
