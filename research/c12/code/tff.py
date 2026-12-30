"""C12. CFTC weekly publication dates and previously available leveraged futures nets.

Run from research/c12 with python code/tff.py. See tff_sources.md for the
position-date versus publication-date distinction and archive receipts.
"""
from __future__ import annotations

import argparse
import csv
from bisect import bisect_right
from collections import defaultdict
from datetime import date, datetime, timedelta
from hashlib import sha256
from io import TextIOWrapper
from pathlib import Path
import re
import time
from zipfile import ZipFile

import requests

CODE = Path(__file__).resolve().parent
WORK = CODE.parent / "work"
CACHE = WORK / "tff"
FIRST = date(2010, 7, 20)
BACKFILL = date(2010, 12, 3)
LAST = date(2026, 12, 14)
CUT = date(2026, 12, 16)
MARKETS = {"BoE": "096742", "BoJ": "097741", "ECB": "099741", "Fed": "098662",
           "RBA": "232741", "BoC": "090741", "RBNZ": "112741"}
FIELDS = ("id", "tff_net", "tff_pctile", "tff_change", "tff_date", "tff_release",
          "tff_change_from", "tff_n", "tff_code", "tff_age_days", "tff_note")
ROOT = "https://www.cftc.gov/"
HISTORY = ROOT + "files/dea/history/"
REPORT = ROOT + "sites/default/files/files/dea/cotarchives/{}/futures/financial_lf{}.htm"
# Non-standard paths listed by CFTC Historical Viewable for these position dates.
ALIASES = {
    date(2013, 12, 31): (2014, "123113"),
    date(2014, 11, 25): (2014, "112914"),
    date(2014, 12, 2): (2014, "120614"),
    date(2018, 9, 25): (2018, "092918"),
    date(2019, 12, 24): (2019, "123019"),
}


def report_url(d):
    return REPORT.format(*ALIASES.get(d, (d.year, d.strftime("%m%d%y"))))


def load(name, url, offline, weekly=False):
    path = CACHE / name
    if path.exists():
        return path
    if offline:
        raise FileNotFoundError(path)
    CACHE.mkdir(parents=True, exist_ok=True)
    if weekly:
        time.sleep(0.8)
    response = requests.get(url, timeout=60, allow_redirects=False,
                            headers={"User-Agent": "C12-FX-Research/1.0"})
    if response.status_code != 200:
        raise ValueError(f"{url} returned {response.status_code}")
    path.write_bytes(response.content)
    return path


def integer(value):
    number = float(value)
    if number < 0 or not number.is_integer():
        raise ValueError(f"Bad CFTC contract count {value!r}")
    return int(number)


def annual(path):
    """Filter on market code and position date. Old files have padded codes and date aliases."""
    panel = {}
    with ZipFile(path) as z:
        member, = z.namelist()
        with TextIOWrapper(z.open(member), encoding="latin-1") as stream:
            for row in csv.DictReader(stream):
                code = row["CFTC_Contract_Market_Code"].strip()
                if code not in MARKETS.values():
                    continue
                d = datetime.strptime(row["As_of_Date_In_Form_YYMMDD"].strip(), "%y%m%d").date()
                if d > LAST:
                    continue
                values = tuple(integer(row[field]) for field in (
                    "Lev_Money_Positions_Long_All", "Lev_Money_Positions_Short_All", "Open_Interest_All"))
                if ((d, code) in panel or row["FutOnly_or_Combined"].strip() != "FutOnly"
                        or values[2] <= 0 or max(values[:2]) > values[2]):
                    raise ValueError(f"Duplicate or invalid futures-only observation {d} {code}")
                panel[d, code] = values
    return panel


def digest(panel):
    """A rolling ZIP can acquire later weeks. Pin the exact selected rows."""
    normalized = "".join(f"{d},{c},{a},{b},{oi}\n" for (d, c), (a, b, oi) in sorted(panel.items()))
    return sha256(normalized.encode()).hexdigest()


def archives(offline):
    with (CODE / "tff_inputs.csv").open(newline="") as f:
        pins = {row["file"]: row["selected_sha256"] for row in csv.DictReader(f)}
    panel = {}
    for year in range(FIRST.year, LAST.year + 1):
        name = f"tff{year}.zip"
        rows = annual(load(name, HISTORY + f"fut_fin_txt_{year}.zip", offline))
        if any(d.year != year for d, _ in rows) or digest(rows) != pins[name]:
            raise ValueError(f"Changed annual report {year}")
        panel.update(rows)
    back = annual(load("back.zip", HISTORY + "fin_fut_txt_2006_2016.zip", offline))
    if digest(back) != pins["back.zip"] or any(back[k] != panel[k] for k in back if k[0] >= FIRST):
        raise ValueError("Changed historical TFF backfill or overlap")
    panel.update({key: v for key, v in back.items() if key[0] < FIRST})
    return panel


def report_date(label):
    try:
        return datetime.strptime(label, "%B %d, %Y").date()
    except ValueError:
        return datetime.strptime(label, "%b %d, %Y").date()


def weekly(path, d, panel):
    """Verify a separate dated futures-only HTML report against all seven ZIP rows."""
    doc = path.read_text(encoding="latin-1")
    if "Word.Document" in doc:
        doc = re.sub(r"<[^>]*>", "", doc.replace("</pre>", "\n"))
    pattern = r"([A-Za-z]+ \d{1,2}, \d{4})"
    flat = " ".join(doc.split())
    days = set(re.findall("Traders in Financial Futures *- Futures Only Positions as of " + pattern,
                          flat, re.I))
    updated, = set(re.findall("Updated " + pattern, flat, re.I))
    if {report_date(v) for v in days} != {d}:
        raise ValueError(f"Position date missing or wrong in {path.name}")
    parsed = {}
    for c, oi, line in re.findall(
            r"CFTC Code #(\w{6})\s+Open Interest is\s+([\d,]+)\s+Positions\s+([^\n\r]+)", doc, re.I):
        if c in MARKETS.values():
            fields = line.replace(",", "").split()
            if len(fields) != 14 or c in parsed:
                raise ValueError(f"Bad CFTC table for {c} on {d}")
            parsed[c] = (int(fields[6]), int(fields[7]), int(oi.replace(",", "")))
    if parsed != {c: panel[d, c] for c in MARKETS.values()}:
        raise ValueError(f"Weekly positions disagree with {d} archive")
    return report_date(updated)


def publication_dates(panel, offline, audit_weekly):
    clocks = {}
    changed = []
    with (CODE / "tff_calendar.csv").open(newline="") as f:
        for row in csv.DictReader(f):
            d, updated = (date.fromisoformat(row[field]) for field in ("position_date", "updated"))
            if d in clocks or not FIRST <= d <= CUT or updated > CUT:
                raise ValueError(f"Bad CFTC calendar entry {row}")
            if audit_weekly:
                path = load(f"report{d:%m%d%y}.html", report_url(d), offline, weekly=True)
                if sha256(path.read_bytes()).hexdigest() != row["sha256"]:
                    changed.append(str(d))
                if weekly(path, d, panel) != updated:
                    raise ValueError(f"Publication date changed on {d}")
            clocks[d] = updated
            for col, bank in (("usable_ny", "BoE"), ("usable_dxy_ny", "Fed")):
                gate = public_by(d, MARKETS[bank], clocks)
                if date.fromisoformat(row[col]) != gate or not d < gate <= CUT or gate.weekday() >= 5:
                    raise ValueError(f"Invalid {bank} release date on {d}")
    if set(clocks) != {d for d, _ in panel if d >= FIRST}:
        raise ValueError("Incomplete weekly release calendar")
    if changed:
        print(f"{len(changed)} weekly files have changed bytes but matching dates and positions")
    return clocks


def public_by(d, code, clocks):
    """First eligible NY close for the archived values. See source notes for exceptions."""
    if d < FIRST:
        return BACKFILL
    if d == LAST:  # Monday 14 December, first release under the new schedule
        return max(clocks[d], CUT)
    friday = d + timedelta(days=4 - d.weekday())
    # Unaffected contracts on correction dates, or conflicting date in a weekly footer.
    if d in {date(2011, 11, 1), date(2012, 5, 15), date(2012, 5, 29), date(2014, 3, 11),
             date(2015, 6, 23), date(2019, 3, 26), date(2019, 10, 15)}:
        return friday
    if d == date(2017, 3, 28):
        return date(2017, 4, 4) if code == MARKETS["Fed"] else friday
    # Use normal Friday as a floor when an archive has a Thursday preparation date.
    gate = max(clocks[d], friday)
    if d == date(2012, 11, 27):
        gate = max(gate, date(2012, 12, 5))  # revised after trader classification corrections
    if d == date(2015, 6, 16):
        return date(2015, 6, 23)  # CFTC reformatted report
    if d in {date(2012, 7, 3), date(2014, 11, 25), date(2014, 12, 30),
             date(2015, 11, 10), date(2015, 12, 22), date(2015, 12, 29),
             date(2016, 11, 8), date(2016, 11, 22), date(2017, 11, 7), date(2017, 11, 21),
             date(2018, 7, 3), date(2018, 11, 20), date(2025, 6, 17)}:
        gate = max(gate, friday + timedelta(days=3))  # federal holiday
    if d == date(2025, 9, 9):
        gate = max(gate, date(2025, 9, 15))  # archive timestamp after Friday close
    if gate.weekday() > 4:
        gate += timedelta(days=7 - gate.weekday())
    return gate


def history(panel, clocks):
    dates = defaultdict(list)
    net, gate = {}, {}
    for (d, code), (long, short, _) in sorted(panel.items()):
        dates[code].append(d)
        net[code, d] = long - short
        gate[code, d] = public_by(d, code, clocks)
    return dates, net, gate


def percentile(values):
    if len(values) < 52:
        return None
    value = values[-1]
    return round(100 * (sum(v < value for v in values) + 0.5 * values.count(value)) / len(values), 6)


def state(bank, pre, hist):
    dates, net, gate = hist
    code = MARKETS.get(bank)
    if not code:
        return {"tff_note": "outside seven contracts"}
    if not pre:
        return {"tff_code": code, "tff_note": "missing pre close"}
    if pre > CUT:
        raise ValueError(f"Uncapped pre date {pre}")
    days = dates[code]
    idx = bisect_right(days, pre) - 1
    # Go back by position date until a published observation is found, including in shutdowns.
    while idx >= 0 and days[idx] >= FIRST and gate[code, days[idx]] > pre:
        idx -= 1
    if idx < 0 or days[idx] < FIRST:
        return {"tff_code": code, "tff_note": "TFF not yet public"}
    latest = days[idx]
    try:
        start = latest.replace(year=latest.year - 3)
    except ValueError:  # 29 February
        start = date(latest.year - 3, 2, 28)
    available = [d for d in days[bisect_right(days, start):idx + 1] if gate[code, d] <= pre]
    values = [net[code, d] for d in available]
    previous = available[-2] if len(available) >= 2 else None
    if previous and not 4 <= (latest - previous).days <= 10:
        previous = None
    age = (pre - latest).days
    note = "last public report >10 days old" if age > 10 else ""
    return dict(tff_net=values[-1], tff_pctile=percentile(values),
                tff_change=values[-1] - values[-2] if previous else None,
                tff_date=latest, tff_release=gate[code, latest], tff_change_from=previous,
                tff_n=len(values), tff_code=code, tff_age_days=age, tff_note=note)


def build(requests_path, out, hist):
    seen = set()
    with requests_path.open(newline="") as f, out.open("w", newline="") as g:
        writer = csv.DictWriter(g, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        for row in csv.DictReader(f):
            if not row["id"] or row["id"] in seen:
                raise ValueError(f"Empty or duplicate ID {row['id']}")
            seen.add(row["id"])
            pre = date.fromisoformat(row["pre_date"]) if row["pre_date"] else None
            writer.writerow(dict(id=row["id"], **state(row["bank"], pre, hist)))
    print(f"CFTC positions for {len(seen)} requests written to {out.name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--audit-weekly", action="store_true", help="Recheck each weekly HTML report")
    parser.add_argument("--requests", type=Path, default=WORK / "requests.csv")
    parser.add_argument("--out", type=Path, default=WORK / "positioning.csv")
    args = parser.parse_args()
    data = archives(args.offline)
    dates = publication_dates(data, args.offline, args.audit_weekly)
    build(args.requests, args.out, history(data, dates))
