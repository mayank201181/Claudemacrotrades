"""Cross-check the prior Fiscal Monitor edition using the full book, separate from the October test."""
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
import json
import re

from check import CACHE, HERE, get, write_rows, read_rows

COLUMNS = {"gross_financing_need_gdp": "Gross Financing Need, 2026",
           "government_debt_average_maturity": "Average Term to Maturity, 2026 (years)",
           "nonresident_government_debt_share": "Nonresident Holding of General Government Debt, 2025 (percent of total)"}


def load(key, folder, offset, manifest):
    path = CACHE / folder / f"{offset}.md"
    data = path.read_bytes()
    text = data.decode()
    link = re.search(r"^URL: (\S+)", text, re.M)[1]
    assert link in (HERE / "april.mjs").read_text()
    assert "April 2026" in text.splitlines()[0]
    manifest.append(dict(document=key, url=link, offset=offset, sha256=sha256(data).hexdigest(),
                         cached_utc=datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(timespec="seconds")))
    return text


def cells(line):
    return [x.strip() for x in line.split("|")[1:-1]]


def parse(text):
    rows = {}
    for num in [23, 24]:
        block = text.split(f"## Table A{num}. ")[1].split("## Table A")[0]
        assert "Structural Fiscal Indicators" in block and "Percent of GDP" in block
        assert "last quarter of 2024 or latest available" in block
        lines = [cells(line) for line in block.splitlines() if line.startswith("|")]
        header = lines[0]
        assert len(header) == 13
        positions = {}
        for k, title in COLUMNS.items():
            col, = [i for i, heading in enumerate(header) if heading.startswith(title)]
            positions[k] = col
        # The reader has ordered the two middle column headings differently in A23 and A24.
        assert list(positions.values()) == ([6, 5, 11] if num == 23 else [5, 6, 11])
        for fields in lines[2:]:
            name = re.sub(r"\d+$", "", fields[0])
            if name == "Korea":
                name = "South Korea"
            if name in ("Average", "G7", "G20 Advanced", "G20 Emerging"):
                continue
            for k, col in positions.items():
                value = fields[col]
                assert (name, k) not in rows
                v = None if value in ("...", "…") else Decimal(value.replace("−", "-"))
                rows[name, k] = (f"A{num}", col, v)
    return rows


def main():
    manifest = []
    meta = load("metadata", "apr-paper", 0, manifest)
    printed = set(re.findall(r"Print Publication Date:\s*:\s*(\d+ \w+ \d+)", meta))
    label, = printed
    stamp = datetime.strptime(label, "%d %b %Y").date()
    assert stamp.month == 4
    rows = parse(load("tables", "full-april", 432417, manifest))
    doc = {(x["c"], x["i"]): x for x in get("countries", "countries.json")["rows"] if x["i"] in COLUMNS}
    edition = {(r["country"], r["indicator"]):r for r in read_rows(HERE/"structural.csv")}
    assert set(doc) == set(edition)
    out = []
    for (name,k), r in sorted(doc.items()):
        table, col, value = rows[name,k]
        assert r["d"] == stamp.isoformat() and r["st"] == "retained"
        assert table == edition[name,k]["table"] and "/april/" in r["src"]
        check = "unresolved_blank" if value is None else "agrees" if Decimal(str(r["v"])) == value else "different"
        out.append(dict(country=name, indicator=k, observation=r["d"], table=table,
                        book_text_column=col, check=check, october=edition[name,k]["comparison"]))
    missing = [(x["country"], x["indicator"]) for x in out if x["check"] != "agrees"]
    assert missing == [("Australia", "gross_financing_need_gdp")], missing
    assert rows[missing[0]][2] is None
    assert rows["Austria", missing[0][1]][2] == Decimal(str(doc[missing[0]]["v"]))
    write_rows(HERE/"april_sources.csv",manifest)
    write_rows(HERE/"april.csv",out)
    print(len(out), stamp, Counter((x["check"],x["october"]) for x in out))


if __name__ == "__main__":
    main()
