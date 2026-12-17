"""Reconcile fixed US spread assessments to historical exports and daily inputs.

This checks monthly averaging and rounding. No replacement clocks or market
outcomes. An archive collected later cannot establish date of publication.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
import json
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

from curve_vintages import CODES, HOST, frozen, parse, serial, sign, window
from h15_issues import BOARD, read_edition
from protocol import HERE, WORK, digest
from turn_attribution import rows

START = date(1976, 1, 1)
LAST = date(2026, 11, 30)
NAMES = {"RIFLGFCM03_N": "GS3M", "RIFLGFCY02_N": "GS2", "RIFLGFCY10_N": "GS10", "RIMLPBAAR_N": "BAA"}
EXPORT = "2004-09-03"


def history(folder):
    hashes = {r["file"]: r["sha256"] for r in rows("pmi_documents.csv")}
    for name in ("fedstl.idx", "fedstl.dat"):
        assert digest(folder / name) == hashes[EXPORT + "/" + name]
    idx = (folder / "fedstl.idx").read_text(encoding="latin1").splitlines()[1:]
    data = (folder / "fedstl.dat").read_text().splitlines()
    offset = 0
    result = {}
    for desc, row in zip(idx[::2], idx[1::2], strict=True):
        name = desc.split()[0].upper()
        n = int(row.split()[-1])
        if name in NAMES.values():
            assert name not in result and row.split()[0] == "M" and row.split()[3] == "2004.07"
            year, mo = map(int, row.split()[1].split("."))
            first = 12 * year + mo - 1
            result[name] = {
                date(i // 12, i % 12 + 1, 1): Decimal(v)
                for i, v in enumerate(data[offset : offset + n], first)
                if i >= START.year * 12
            }
            assert max(result[name]) == date(2004, 7, 1)
        offset += n
    assert offset == len(data) and set(result) == set(NAMES.values())
    return result


def board(path):
    hashes = {r["sha256"] for r in rows("yield_sources.csv") if r["series"] in NAMES.values()}
    assert hashes == {digest(path)}
    table = defaultdict(dict)
    with ZipFile(path) as z, z.open("H15_data.xml") as src:
        for _, node in ElementTree.iterparse(src):
            if not node.tag.endswith("}Series"):
                continue
            name, freq = node.get("SERIES_NAME").rsplit(".", 1)
            if name in NAMES and freq in ("M", "B"):
                values = {}
                for observation in node.findall("{*}Obs"):
                    if observation.get("OBS_STATUS") != "A":
                        continue
                    d = date.fromisoformat(observation.get("TIME_PERIOD"))
                    if not START <= d <= LAST:
                        continue
                    t = d.replace(day=1) if freq == "M" else d
                    assert t not in values
                    values[t] = Decimal(observation.get("OBS_VALUE"))
                assert NAMES[name] not in table[freq]
                table[freq][NAMES[name]] = values
            node.clear()
    assert all(set(table[k]) == set(NAMES.values()) for k in ("M", "B"))
    return table["M"], table["B"]


def treasury(root):
    data = defaultdict(dict)
    for r in rows("slope_inputs.csv.gz"):
        if r["source"] != "Treasury":
            continue
        path = root / r["name"]
        assert digest(path) == r["sha256"]
        fmt = "%m/%d/%y" if path.name == "1990-2021.csv" else "%m/%d/%Y"
        with path.open(newline="") as f:
            for line in csv.DictReader(f):
                d = datetime.strptime(line["Date"], fmt).date()
                if d > LAST:
                    continue
                for name, key in (("GS10", "10 Yr"), ("GS2", "2 Yr"), ("GS3M", "3 Mo")):
                    if line[key]:
                        assert d not in data[name]
                        data[name][d] = Decimal(line[key])
    return data


def subtract(a, b):
    return {d: a[d] - b[d] for d in sorted(a.keys() & b.keys())}


def monthly(series):
    by_month = defaultdict(list)
    for day, v in series.items():
        by_month[day.replace(day=1)].append(v)
    return {t: (sum(x) / len(x)).quantize(Decimal(".01"), rounding=ROUND_HALF_UP) for t, x in by_month.items()}


def gap(seq):
    """Distance to losing a strict turn, in bp of the three-month sum."""
    assert len(seq) == 7
    sums = [sum(seq[i : i + 3]) for i in range(5)]
    mid = sums.pop(2)
    margin = max(min(sums) - mid, mid - max(sums), 0) * 100
    assert margin == int(margin)
    return int(margin)


def check_q18(work, final):
    """A single 1996 turn spans the start of the monthly vintage archive."""
    root = work / "old-curve"
    turn = date(1996, 10, 7)
    months = window(turn)
    (case,) = [r for r in rows("release_evidence.csv") if r["id"] == "Q18" and r["turn"] == str(turn)]
    assert case["decision"] == "1997-08-29" and case["method"] == "before_archive"
    issues = {}
    for file in sorted((root / "issues").glob("*.json")):
        for url, data in json.loads(file.read_bytes()).items():
            assert url not in issues
            issues[url] = data
    inputs = []
    vintages = {}
    for stamp in ("1996-12-03", case["decision"]):
        values = {}
        for name in ("GS10", "GS3M"):
            url = f"{HOST}?id={name}&vintage_date={stamp}&cosd={months[0]}&coed={months[-1]}"
            data = issues[url]
            header, *lines = data.splitlines()
            assert header == "observation_date," + name + "_" + stamp.replace("-", "")
            assert data == "\n".join([header, *lines]) + "\n"
            values[name] = parse(lines)
            assert list(values[name]) == months
            inputs.append(dict(issue=stamp, source=name, url=url, sha256=sha256(data.encode()).hexdigest()))
        spreads = subtract(values["GS10"], values["GS3M"])
        assert all(spreads[d] == final["T10Y3MM"][d] for d in months)
        assert sign(list(spreads.values()), 1) == int(case["side"])
        vintages[stamp] = values
    pins = {r["name"]: r["sha256"] for r in rows("slope_inputs.csv.gz") if r["source"] == "Board"}
    observed = []
    for stamp in ("19960624", "19960701", "19960805", "19960903", "19961007"):
        name = f"h15-{stamp}.html"
        path = (work / "curve-state" / "board" if name in pins else root) / name
        issue, month, legs, _ = read_edition(path.read_bytes())
        assert issue.strftime("%Y%m%d") == stamp and issue <= turn
        assert all(legs[k] == v[k][month] for k in ("GS10", "GS3M") for v in vintages.values())
        observed.append(month)
        if name in pins:
            assert digest(path) == pins[name]
        else:
            inputs.append(dict(issue=issue, source=name, url=BOARD + stamp + "/", sha256=digest(path)))
    assert observed == months[2:]
    return inputs


def check(work):
    base = frozen(work / "release-audit" / "standard" / "fred")
    old = history(work / "ism-audit" / "pmi-test" / EXPORT)
    official, daily = board(work / "yields" / "h15.zip")
    additional = treasury(work / "curve-state")
    for code, data in old.items():
        assert all(v == official[code][d] for d, v in data.items())
    for code, data in additional.items():
        assert all(v == daily[code][d] for d, v in data.items())
    separate = {k: monthly(v) for k, v in daily.items()}
    for name in ("GS2", "GS10", "GS3M"):
        assert separate[name] == official[name]
    assert sum(official["BAA"][d] != separate["BAA"][d] for d in separate["BAA"] if d in official["BAA"]) == 7
    treasury_monthly = {k: monthly(v) for k, v in additional.items()}
    ledgers = {}
    for key, (_, series, a, b, _) in CODES.items():
        sources = {}
        for field, data in (
            ("export_2004", old),
            ("h15_month", official),
            ("h15_daily_legs", separate),
            ("treasury_daily_legs", treasury_monthly),
        ):
            sources[field] = subtract(data.get(a, {}), data[b])
        sources["h15_daily_spread"] = monthly(subtract(daily[a], daily[b]))
        for name, data in sources.items():
            sources[name] = {d: v for d, v in data.items() if d in official[a] and d in base[series]}
        assert all(v == base[series][d] for d, v in sources["export_2004"].items())
        errors = {d: v for d, v in subtract(sources["h15_month"], base[series]).items() if v}
        assert len(errors) == (0 if a == "BAA" else 4)
        assert all(d > date(2019, 6, 21) and abs(v) == Decimal(".01") for d, v in errors.items())
        ledgers[key] = sources
    output = []
    for r in rows("curve_vintages.csv"):
        name = r["signal"]
        _, series, _, _, side = CODES[name]
        days = window(date.fromisoformat(r["available"]))
        seq = [base[series][d] for d in days]
        assert sign(seq, side) == int(r["direction"])
        if name == "1968" and r["cut_uses"] == "1":
            assert r["available"] == "2025-10-07"
            assert sum(seq[2:5]) - sum(seq[4:]) == Decimal(".01")
        row = {
            k: r[k]
            for k in (
                "signal",
                "series",
                "available",
                "direction",
                "l2_first",
                "l2_assigned",
                "onset_uses",
                "cut_uses",
            )
        }
        row["margin_sum_bp"] = gap(seq)
        for field, data in ledgers[name].items():
            full = all(d in data for d in days)
            row[field] = sign([data[d] for d in days], side) if full else ""
            row[field + "_equal"] = sum(data[d] == base[series][d] for d in days) if full else ""
        output.append(row)
    return output, check_q18(work, base)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, default=WORK)
    p.add_argument("--out", type=Path, help="Write new comparison files in an empty scratch directory")
    args = p.parse_args()
    records, inputs = check(args.work)
    for name, data in [("spread_history.csv", records), ("spread_documents.csv", inputs)]:
        if args.out:
            with (args.out / name).open("xb") as f:
                f.write(serial(data))
        else:
            assert (HERE / name).read_bytes() == serial(data)
    for col in ("export_2004", "h15_month", "h15_daily_legs", "treasury_daily_legs", "h15_daily_spread"):
        print(
            col, dict(Counter((r["series"], int(r["direction"]) == r[col]) for r in records if r[col] != ""))
        )


if __name__ == "__main__":
    main()
