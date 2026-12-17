"""Check the 2s10s state on its original observation date, with dated evidence kept separate.

This compares signed *inputs*. It never scores an outcome or changes a state,
its availability date, a previous decision, or the start of a run.
"""
from __future__ import annotations

from argparse import ArgumentParser
from collections import Counter
import csv
from datetime import date, datetime, timedelta
from decimal import Decimal
import gzip
from hashlib import sha256
import html
import json
from pathlib import Path
import re

from h15_issues import BOARD, clean, numeric
from run_history import encode
from turn_attribution import HERE, CUT, rows

DAY = timedelta(days=1)
COMPONENTS = date(2005, 6, 28)
DIRECT = date(2014, 1, 27)
HOST = "https://alfred.stlouisfed.org/graph/alfredgraph.csv"
TREASURY = "https://home.treasury.gov"
META = {
    "method.html": TREASURY+"/policy-issues/financing-the-government/interest-rate-statistics/treasury-yield-curve-methodology",
    "change.html": "https://www.federalreserve.gov/feeds/h15.html",
}
PAIR = ("DGS10", "DGS2")


def fixed_week(core):
    """Align each quote to its column heading even when a holiday was left blank."""
    text = [x for x in html.unescape(re.sub("<[^>]+>", "", core)).splitlines() if x.strip()]
    i = next(j for j, line in enumerate(text) if "week ending" in line.lower())
    years = list(re.finditer(r"\d{4}", text[i]))[:5]
    months = re.findall(r"\b[A-Z][a-z]{2}\b", text[i+1], re.I)[:5]
    days = re.findall(r"\d+", text[i+2])[:5]
    stamps = [datetime.strptime(f"{y[0]} {m} {d}", "%Y %b %d").date()
              for y, m, d in zip(years, months, days, strict=True)]
    start = next(j for j, line in enumerate(text) if "treasury constant maturities" in line.lower())
    fields = []
    for maturity in ("10-year", "2-year"):
        line = next(x for x in text[start:] if re.match(r"\s*"+maturity+r"\s+", x, re.I))
        tokens = {m.end(): m[0] for m in re.finditer(r"\S+", line)}
        # Some documents centre the printed number one character to the right.
        fields.append([numeric(tokens.get(y.end(), tokens.get(y.end()+1, ""))) for y in years])
    return stamps, fields


def tabular_week(core):
    stamps = []
    for j in range(1, 6):
        label = re.search(r'<th[^>]*id="col'+str(j)+r'"[^>]*>(.*?)</th>', core, re.I|re.S)
        stamps.append(datetime.strptime(clean(label[1]).rstrip("*"), "%Y %b %d").date())
    nominal = core[core.lower().index("treasury constant maturities"):]
    table = [re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.I|re.S)
             for row in re.findall(r"<tr[^>]*>(.*?)</tr>", nominal, re.I|re.S)]
    fields = []
    for maturity in ("10-year", "2-year"):
        row = next(x for x in table if x and clean(x[0]).lower() == maturity)
        assert len(row) == 9
        fields.append([numeric(clean(value)) for value in row[1:6]])
    return stamps, fields


def read_week(data):
    page = data.decode("latin-1")
    title = re.search(r"<title>.*?Selected Interest Rates.*?([A-Z][a-z]+ +\d+, *\d{4})\s*</title>", page, re.I)
    issue = datetime.strptime(title[1], "%B %d, %Y").date()
    pre = re.search("<pre[^>]*>(.*?)</pre>", page, re.I|re.S)
    if pre:
        core = pre[1]
        days, legs = fixed_week(core)
    else:
        core = re.search('<table[^>]*class="statistics".*?</table>', page, re.I|re.S)[0]
        days, legs = tabular_week(core)
    assert len(days) == 5 and days[0].weekday() == 0
    assert all(day == days[0]+j*DAY for j, day in enumerate(days))
    # The Board's replacement dated 1 May 2014 sits in the Monday folder.
    assert 3 <= (issue-days[-1]).days <= 6
    values = {d: (a, b) for d, a, b in zip(days, *legs, strict=True) if a is not None and b is not None}
    fragment = (core.replace("\r", "").strip()+"\n").encode("latin-1")
    return issue, days[0], values, sha256(fragment).hexdigest()


def input_row(name, source, data, url, values=(), issue="", section=""):
    return dict(name=name, source=source, issue=issue, first=min(values, default=""), last=max(values, default=""),
                observations=len(values), sha256=sha256(data).hexdigest(), table_sha256=section, url=url)


def weekly(root, sources):
    by_day, by_issue = {}, {}
    for path in sorted(root.glob("h15-*.html")):
        data = path.read_bytes()
        stamp = path.stem[4:]
        issue, monday, values, check = read_week(data)
        # The issue dated 29 Aug 2016 is filed under 30 Aug. Use the printed issue.
        assert monday+7*DAY <= date.fromisoformat(stamp) <= monday+9*DAY
        assert issue not in by_issue and not by_day.keys() & values.keys()
        by_issue[issue] = values
        by_day.update({d: (issue, pair) for d, pair in values.items()})
        sources.append(input_row(path.name, "Board", data, BOARD+stamp+"/", values, issue, check))
    return by_day, by_issue


def treasury(root, sources):
    history = {}
    for name, url in META.items():
        data = (root/name).read_bytes()
        text = clean(data.decode("utf8", errors="ignore"))
        if name == "method.html":
            assert "by 6:00 PM Eastern Time" in text and "may be delayed" in text
        else:
            assert "at 4:15pm every business day" in text and "October 30, 2012" in text
        sources.append(input_row(name, "timing", data, url))
    for year in [1990, *range(2022, CUT.year+1)]:
        name, form = ("1990-2021.csv", "%m/%d/%y") if year == 1990 else (str(year)+".csv", "%m/%d/%Y")
        url = (TREASURY+"/system/files/276/yield-curve-rates-1990-2021.csv" if year == 1990 else
               TREASURY+f"/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{year}/all"
               f"?type=daily_treasury_yield_curve&field_tdr_date_value={year}&page&_format=csv")
        path = root/name
        values = {}
        with path.open(newline="") as source:
            for r in csv.DictReader(source):
                d = datetime.strptime(r["Date"], form).date()
                assert d.year == year or (year == 1990 and 1990 <= d.year <= 2021)
                if d > CUT or not (r["10 Yr"] and r["2 Yr"]):
                    continue
                assert d not in values
                values[d] = Decimal(r["10 Yr"]), Decimal(r["2 Yr"])
        assert not values.keys() & history.keys()
        history.update(values)
        sources.append(input_row(name, "Treasury", path.read_bytes(), url, values))
    return history


def captures(root, sources):
    tables = {}
    for sub in ("raw", "late"):
        for path in sorted((root/sub).glob("*.json")):
            for url, text in json.loads(path.read_text()).items():
                header, *lines = text.splitlines()
                code, stamp = header.removeprefix("observation_date,").split("_")
                d = date.fromisoformat(stamp)
                first = date.fromisoformat(url.split("&cosd=")[-1])
                assert code in (*PAIR, "T10Y2Y")
                assert url == f"{HOST}?id={code}&vintage_date={d}&cosd={first}"
                assert header == "observation_date,"+code+"_"+d.strftime("%Y%m%d")
                assert (code, d) not in tables and text == "\n".join([header, *lines])+"\n"
                values = {}
                for day, v in csv.reader(lines):
                    ref = date.fromisoformat(day)
                    assert first <= ref <= d and ref not in values
                    if v not in ("", "."):
                        values[ref] = Decimal(v)
                        assert values[ref].is_finite()
                assert values
                tables[code, d] = first, values
                sources.append(input_row(f"{code}-{d}.csv", "ALFRED "+code, text.encode(), url, values, d))
    return tables


def check_final(work, treasury_pairs):
    raw = work/"inputs"/"cash.csv"
    assert sha256(raw.read_bytes()).hexdigest() == json.loads((HERE/"grid.json").read_text())["input_hashes"][raw.name]
    with raw.open() as f:
        pairs = {date.fromisoformat(r["date"]): (Decimal(r["US10Y"]), Decimal(r["US2Y"]))
                 for r in csv.DictReader(f) if r["US10Y"] and r["US2Y"] and "1976" <= r["date"] <= str(CUT)}
    assert {k: v for k, v in pairs.items() if k.year >= 1990} == treasury_pairs
    return pairs


def asof(tables, used, day, obs, original):
    """Locate the first date both original components appear. Do not carry a later value back."""
    def get(code, d):
        first, tab = tables[code, d]
        assert first == obs-10*DAY
        used.add((code, d))
        return tab

    ten, two = [get(code, day) for code in PAIR]
    latest = max(ten.keys() & two.keys())
    assert latest <= obs
    closes = []
    available = []
    for code in PAIR:
        for delay in range(8):
            issue = day+delay*DAY
            values = get(code, issue)
            if obs in values:
                closes.append(values[obs])
                available.append(issue)
                break
        else:
            raise ValueError(f"No matching observation for {code} on {obs}")
    ready = max(available)
    assert available[0] == available[1]
    direct = get("T10Y2Y", day).get(obs) if day >= DIRECT else None
    return dict(pair_last=latest, pair_last_positive=int(ten[latest] > two[latest]),
                pair_close_seen=ready, pair_wait_days=(ready-day).days,
                pair_at_decision=int(ready == day), pair_equal_when_seen=int(tuple(closes) == original),
                spread_at_decision=int(direct is not None) if day >= DIRECT else None,
                spread_equal=None if direct is None else int(direct == original[0]-original[1]),
                spread_positive=None if direct is None else int(direct > 0))


def assess(tables, by_day, by_issue, pairs, treasury_pairs):
    used, uses, before = set(), {}, {}
    for a in rows("turn_attribution.csv"):
        if a["state"] != "slope_pos":
            continue
        for info, k in ((uses, "decision"), (before, "prior")):
            info.setdefault(a[k], []).append(a["id"])
    previous_supported = None
    for r in rows("state_review.csv"):
        if not r["slope_pos"]:
            continue
        ds = r["date"]
        day, obs, pub = [date.fromisoformat(r[k]) for k in ("date", "slope_close", "slope_available")]
        pair = pairs[obs]
        assert obs < pub <= day <= CUT and int(r["slope_pos"]) == int(pair[0] > pair[1])
        issue, weekly_pair = by_day.get(obs, (None, None))
        week = day-day.weekday()*DAY
        latest = max((d for d in by_issue if week <= d <= day), default=None)
        prior = max(by_issue[latest]) if latest else None
        paired = asof(tables, used, day, obs, pair) if day >= COMPONENTS else {}
        names = sorted(uses.pop(ds, []))
        previous = sorted(before.pop(ds, []))
        support = []
        if issue and issue <= day and weekly_pair == pair:
            support.append("weekly")
        if paired.get("pair_at_decision") and paired["pair_equal_when_seen"]:
            support.append("components")
        if paired.get("spread_equal"):
            support.append("spread")
        both = int(bool(support) and previous_supported) if names else None
        yield dict(date=ds, partial=r["partial"], close=obs, scheduled=pub, positive=r["slope_pos"],
                   uses="|".join(names), prior_for="|".join(previous),
                   exact_sources="|".join(support), exact_this_and_prior=both,
                   treasury_equal=int(treasury_pairs[obs] == pair) if obs in treasury_pairs else None,
                   weekly_issue=issue, weekly_equal=int(weekly_pair == pair) if issue else None,
                   weekly_at_decision=int(issue <= day) if issue else None,
                   prior_week_issue=latest, prior_week_last=prior,
                   prior_week_positive=int(by_issue[latest][prior][0] > by_issue[latest][prior][1]) if latest else None,
                   **{k: paired.get(k) for k in ("pair_last", "pair_last_positive", "pair_close_seen", "pair_wait_days",
                                                 "pair_at_decision", "pair_equal_when_seen", "spread_at_decision",
                                                 "spread_equal", "spread_positive")})
        previous_supported = bool(support)
    assert not uses and not before and used == tables.keys()


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    sources = []
    treas = treasury(args.source, sources)
    pairs = check_final(args.work, treas)
    by_day, by_issue = weekly(args.source/"board", sources)
    tables = captures(args.source, sources)
    records = list(assess(tables, by_day, by_issue, pairs, treas))
    print("Board weeks, pairs", len(by_issue), len(by_day))
    print("Board differences", sorted(d for d, (_, pair) in by_day.items() if treas[d] != pair))
    print("ALFRED captures", len(tables), "Treasury days", len(treas), "state dates", len(records))
    print("Wait for both legs", Counter(r["pair_wait_days"] for r in records))
    print("First full pair exact", Counter(r["pair_equal_when_seen"] for r in records))
    print("Spread exact", Counter(r["spread_equal"] for r in records))
    print("Board issue by date", Counter(r["weekly_at_decision"] for r in records))
    print("Latest pair sign differs",
          [(r["date"], r["prior_for"]) for r in records
           if r["pair_last"] and r["pair_last_positive"] != int(r["positive"])])
    files = {"slope_review.csv": records, "slope_inputs.csv.gz": sorted(sources, key=lambda r: r["name"])}
    for name, table in files.items():
        path = HERE/name
        if args.check:
            stored = gzip.decompress(path.read_bytes()) if name.endswith(".gz") else path.read_bytes()
            assert encode(table) == stored, name
        else:
            data = encode(table)
            path.write_bytes(gzip.compress(data, mtime=0) if name.endswith(".gz") else data)


if __name__ == "__main__":
    main()
