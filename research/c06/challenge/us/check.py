"""Compare US dashboard observations with indexed primary agency releases.

Use the press tables, never the failed FRED downloads. No full levels in the output.
"""
from collections import Counter
from datetime import date, datetime, timezone
import hashlib
import json
import re
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from assemble import read_rows, write_rows
from snapshot import CACHE, get
from g4.rollforward import read


def capture(pattern, text):
    m = re.search(pattern, text, re.I)
    if not m:
        raise ValueError(pattern)
    return m.groups()


def data_row(key, label):
    line = next(v for v in docs[key].splitlines() if v.startswith("| " + label + " |"))
    return [float(s.strip().replace(",", "").lstrip("$")) for s in line.split("|")[2:-1]]


def period(key, pattern):
    month, year = capture(pattern, clean[key])
    return datetime.strptime(month.title()+" "+year, "%B %Y").strftime("%Y-%m")


def bls(*keys):
    periods = set()
    for key in keys:
        year, month = capture(r"(\d{4}) M(\d{2}) Results", clean[key])
        periods.add(f"{year}-{month}")
    assert len(periods) == 1
    return periods.pop()


def growth(latest, last_year):
    return 100 * (latest / last_year - 1)


def record(agency, indicator, ref, expected, digits, basis, flag=None, new=False):
    row = (later if new else base)[indicator]
    assert indicator in blocked and row["d"].startswith(ref), (indicator, ref, row["d"])
    actual = row["v"] if indicator != "real_gdp_qoq" else 100 * ((1 + row["v"] / 100) ** 4 - 1)
    test = round(expected, digits) == round(actual, digits) if expected is not None else None
    if flag is None:
        assert test, (agency, indicator, row["v"], expected)
        flag = "same_at_precision"
    result.append(dict(indicator=indicator, pinned=base[indicator]["d"], check_date=row["d"],
                       period=ref, check=flag, decimals=digits if expected is not None else "",
                       agrees=test, basis=basis, source=agency))


def monthly():
    m = bls("payrolls", "b1", "pays", "cpi", "ppi")
    assert "Not seasonally adjusted | | | | Seasonally adjusted" in clean["b1"]
    nf = data_row("b1", "Total nonfarm")
    assert len(nf) == 9 and nf[7] - nf[6] == nf[8] == data_row("payrolls", "Total nonfarm")[-1]
    record("b1", "employment", m, growth(nf[7], nf[4]), 4, "B-1 seasonally adjusted payrolls y/y")
    record("b1", "employment_change", m, nf[8], 0, "B-1 monthly change confirmed by summary B")
    for key, label in (("participation_rate", "Participation rate"), ("unemployment", "Unemployment rate")):
        record("payrolls", key, m, data_row("payrolls", label)[3], 1, "Household summary A seasonally adjusted")
    record("payrolls", "hours_worked", m, data_row("payrolls", "Average weekly hours")[3], 1,
           "Summary B private payrolls, all employees")
    for src, keys, label, method in [
        ("payrolls", ("wages", "hourly_earnings_all"), "Average hourly earnings", "Summary B private payrolls"),
        ("pays", ("hourly_earnings",), "Total private", "B-8 production and nonsupervisory")]:
        numbers = data_row(src, label)
        for key in keys:
            record(src, key, m, growth(numbers[3], numbers[0]), 4, method+" earnings y/y")
    assert "Seasonally adjusted changes from preceding month" in clean["cpi"]
    for label, prefix in [("All items", ""), ("All items less food and energy", "core_")]:
        values = data_row("cpi", label)
        assert len(values) == 8
        record("cpi", prefix+"cpi_mom", m, values[-2], 1, "Table A seasonally adjusted m/m")
        record("cpi", prefix+"cpi_yoy", m, values[-1], 1, "Table A unadjusted 12 months")
    a, = capture(r"On an unadjusted basis, the index for final demand increased ([\d.]+) percent for the 12 months", clean["ppi"])
    record("ppi", "ppi", m, float(a), 1, "Unadjusted headline vs adjusted PPIFIS", "different_adjustment")
    rent = data_row("cpi", "Rent of primary residence")
    record("cpi", "rent_cpi", m, rent[4], 1, "Unadjusted Table 1 vs adjusted CUSR0000SEHA", "different_adjustment")
    mm = bls("jobs1", "jobs5")
    openings = data_row("jobs1", "Total")
    assert len(openings) == 12
    record("jobs1", "vacancies", mm, growth(openings[4], openings[0]), 4, "JOLTS table 1 seasonally adjusted y/y")
    record("jobs1", "vacancy_rate", mm, openings[10], 1, "JOLTS table 1 seasonally adjusted rate")
    record("jobs5", "layoffs", mm, data_row("jobs5", "Total")[4], 0, "JOLTS table 5 adjusted thousands")

    m = period("personal", r"Personal Income and Outlays, (\w+) (\d{4})")
    pct, = capture(r"personal saving rate.{1,90}was ([\d.]+) percent", clean["personal"])
    record("personal", "household_saving_rate", m, float(pct), 1, "Personal saving as a share of disposable income")
    year, qoq = capture(r"3rd Quarter (\d{4}).*?increased at an annual rate of ([\d.]+) percent in the third quarter", clean["gdp"])
    record("gdp", "real_gdp_qoq", year+"-07", float(qoq), 1, "Q3 start. Reannualise dashboard q/q to one decimal", "matches_reannualised")
    assert result[-1]["agrees"]
    m = period("trade", r"Trade in Goods and Services, (\w+) (\d{4})")
    deficit, = capture(r"goods and services deficit was \$([\d.]+) billion", clean["trade"])
    record("trade", "trade_balance", m, -1000*float(deficit), -2, "Deficit sign, USD millions at 0.1bn precision")
    m = period("retail", r"retail and food services sales for (\w+) (\d{4})")
    year_on_year, = capture(r"but up ([\d.]+) percent .{0,24}from November \d{4}", clean["retail"])
    for key in ("nominal_retail_sales", "retail_sales"):
        record("retail", key, m, float(year_on_year), 1, "Census advance nominal retail plus food services y/y")
    m = period("invent", r"Manufacturing and Trade Inventories and Sales: (\w+) (\d{4})")
    change, = capture(r"end-of-month level.{1,117}were up ([\d.]+) percent", clean["invent"])
    assert base["inventories"]["d"][:7] < m
    record("invent", "inventories", m, float(change), 1, "October on 16 Dec. Later public refresh includes it",
           "caught_up", new=True)
    for src, key, name in [("house","building_permits","housing units authorized by building permits"),
                           ("house","housing_starts","housing starts"), ("home","house_sales","Sales of new single-family houses")]:
        m = period(src, r"MONTHLY NEW RESIDENTIAL (?:SALES|CONSTRUCTION), (\w+) (\d{4})")
        curr, prev = capture(name + r" in October.{0,42}seasonally.adjusted annual rate of ([\d,]+).{0,410}?October 2025 rate of ([\d,]+)", clean[src])
        value = growth(*[int(x.replace(",","")) for x in (curr, prev)])
        if key == "building_permits":
            first, revision = capture(r"\| October 2026 \| (November \d+, 2026) \| (November \d+, 2026) \|", clean["permit_date"])
            assert first.upper() in clean[src] and "Last Revised: " + revision in clean["permit_file"]
            assert "Revised Building Permits" in clean["permit_date"]
            assert datetime.strptime(first, "%B %d, %Y") < datetime.strptime(revision, "%B %d, %Y")
            diff = round(base[key]["v"] - value, 4)
            assert abs(diff) > 0.1 and "preliminary seasonally adjusted estimates of total building permits" in clean[src]
            record(src, key, m, value, 4, f"Dashboard minus first release {diff:+.4f} pp. First {first}, revised file {revision}. Revised value unverified", "vintage_unresolved")
        else:
            record(src, key, m, value, 4, "Same-month SAAR ratio from two published levels")
    m = period("orders", r"INVENTORIES AND ORDERS (\w+) (\d{4})")
    assert "Seasonally Adjusted Not Seasonally Adjusted" in clean["orders"].split("Table 2. Value of Manufacturers' New Orders")[1]
    for key in ("factory_orders", "machinery_orders"):
        record("orders", key, m, None, None, "Table 2 prior October is unadjusted, cannot backfill adjusted base", "period_only")


def weekly():
    year, day, n = capture(r"Thursday, December \d+, (\d{4}).{0,145}week ending December (\d+),.{0,82}initial claims was ([\d,]+)", clean["claims"])
    for key in ("weekly_claims","jobless_claims"):
        record("claims", key, date(int(year),12,int(day)).isoformat(), int(n.replace(",","")), 0,
               "DOL advance initial claims, seasonally adjusted")
    year, x, day = capture(r"Dec. \d+, (\d{4}): Update - The WEI is currently ([\d.]+) percent.{0,78}week ended Dec. (\d+)", clean["frb"])
    record("frb", "fed_wei", date(int(year),12,int(day)).isoformat(), float(x), 2, "Dallas Fed four-quarter GDP scale")
    y, d = capture(r"The NFCI was unchanged at (-?[\d.]+) in the week ending December (\d+)", clean["nfci"])
    assert base["financial_conditions_index"]["d"].endswith(f"-12-{int(d):02d}")
    record("nfci", "financial_conditions_index", base["financial_conditions_index"]["d"], float(y), 2,
           "Chicago Fed dated by day and month. No year on the update", "year_not_printed")


def us(doc):
    return {r["i"]: r for r in doc["rows"] if r["c"] == "United States"}


if __name__=="__main__":
    blocked = {r["indicator"] for r in read_rows(HERE.parents[1]/"g4/ledger.csv")
               if r["country"]=="United States" and r["source_status"]=="source_blocked"
               and r["shown"]=="1" and r["endpoint"]=="fred.stlouisfed.org"}
    base = us(get("countries", "countries.json"))
    later = us(read(json.loads((HERE.parents[1]/"g4/rollforward.json").read_text())["new_build"]))
    manifest = json.loads((HERE/"fetch.mjs").read_text().split("export const sources = ")[1].split(";")[0])
    result, sources, docs, clean = [], [], {}, {}
    for key, (url, length) in manifest.items():
        path = CACHE / "agency" / (key + ".md")
        docs[key] = path.read_text()
        assert "URL: " + url in docs[key]
        clean[key] = " ".join(docs[key].replace("*","").replace("–","-").split())
        sources.append(dict(source=key, url=url, characters=length,
                            cached_utc=datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(timespec="seconds"),
                            sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    monthly()
    weekly()
    assert len({r["indicator"] for r in result}) == len(result)
    assert set(manifest) == {r["source"] for r in result} | {"permit_date", "permit_file"}
    print(len(result), Counter(r["check"] for r in result))
    write_rows(HERE/"checks.csv",result)
    write_rows(HERE/"sources.csv",sources)
