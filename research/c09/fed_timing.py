"""Reconcile the publication calendar with Federal Reserve notices and implementation dates.

No outcomes are read. The signed decisions on today's publication clock are
distinct from the trailing day used by the US matching strata.
"""
from __future__ import annotations

import argparse
from bisect import bisect_right
from calendar import monthrange
from collections import Counter, defaultdict
import csv
from datetime import date, datetime
from hashlib import sha256
from html import unescape
import json
from pathlib import Path
import re
import subprocess

from run_history import encode
from turn_attribution import CUT, DAY, HERE, rows

URL = "https://www.federalreserve.gov/"
START = date(1994, 2, 4)
TABLES = {"board.html": URL+"monetarypolicy/openmarket.htm",
          "older.html": URL+"monetarypolicy/openmarket_archive.htm"}
EXTERNAL = {
    "feds200466.pdf": (URL+"pubs/feds/2004/200466/200466pap.pdf",
                       "4b643f650f39cba24957d05dba10627d3eae53024c496345789e7c3ddc14ce9a"),
    "jk_fomc_surprises_jk.csv": (
        "https://raw.githubusercontent.com/marekjarocinski/jkshocks_update_fed/"
        "f788aef7d573f87f28b70ffc3763e73c4886a53f/source_data/fomc_surprises_jk.csv",
        "785cb0ac6e50df1779820dffdaf399c312510e44d2b547fabb3925ed9a443300"),
}


def clean(html):
    return " ".join(unescape(re.sub("<[^>]+>", " ", html)).split())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def effective_changes(source):
    """Read the increase and decrease columns. Never import the policy-rate series."""
    result = {}
    for filename, url in TABLES.items():
        data = source/filename
        checksum = digest(data)
        for year, body in re.findall(r"<h4>\s*(\d{4})\s*</h4>.*?<tbody>(.*?)</tbody>",
                                     data.read_text(encoding="utf-8-sig"), re.S):
            for tr in re.findall("<tr.*?>(.*?)</tr>", body, re.S):
                t, higher, lower, _ = map(clean, re.findall("<td.*?>(.*?)</td>", tr, re.S))
                day = datetime.strptime(year+" "+re.match(r"\w+ \d+", t)[0], "%Y %B %d").date()
                if START <= day <= CUT:
                    side = int(bool(re.search("[1-9]", higher)))-int(bool(re.search("[1-9]", lower)))
                    assert side and day not in result
                    result[day] = side, url, checksum
    return result


def announcement(text, day, sign):
    assert re.search(day.strftime("%B 0?%-d, %Y"), text, re.I)
    label = re.search(r"for (?:immediate release|release at (\d+:\d\d) ([ap]).m. (?:EST|EDT))", text, re.I)
    assert label
    clock = ""
    if label[1]:
        clock = datetime.strptime(label[1]+label[2]+"m", "%I:%M%p").strftime("%H:%M")
    body = text[label.end():label.end()+3200].lower()
    found = re.search(r"\b(?:decided|agreed|voted|act(?:ed)?|today)\b[^.]{0,180}?\b"
                      r"(raise|lower|increase|tighten|decrease|ease|establish)\b", body)
    if found:
        verb = found[1]
    elif "reduction in the federal funds rate" in body or "federal funds rate is expected to fall" in body:
        verb = "reduction"
    else:
        raise ValueError(f"Unrecognized decision on {day}")
    if verb == "establish":
        assert day == date(2008, 12, 16) and "establish a target range" in body
        # That statement introduced a range. Only the Board table supplies the direction here.
    else:
        assert (1 if verb in ("increase", "raise", "tighten") else -1) == sign
    return verb, clock


def times(source):
    """Read only announcement times, never the authors' surprise estimates."""
    for file, (_, check) in EXTERNAL.items():
        assert check == digest(source/file)
    pdf = subprocess.check_output(["pdftotext", "-layout", source/"feds200466.pdf", "-"]).decode()
    appendix, updated = {}, {}
    for day, hhmm in re.findall(r"(\d{1,2}-[A-Za-z]{3}-\d\d)\s+(\d{1,2}:\d\d[ap]m)\s+"
                                 r"(?:Post-Meeting|Intermeeting) Press Release", pdf):
        d = datetime.strptime(day, "%d-%b-%y").date()
        assert d not in appendix
        appendix[d] = datetime.strptime(hhmm, "%I:%M%p").strftime("%H:%M")
    with (source/"jk_fomc_surprises_jk.csv").open(newline="") as f:
        for r in csv.DictReader(f):
            if not r["Event"].startswith("FOMC Rate Decision ("):
                continue
            issued = datetime.fromisoformat(r["start"])
            if START <= issued.date() <= CUT:
                assert issued.date() not in updated
                updated[issued.date()] = issued.strftime("%H:%M")
    return appendix, updated


def anniversary(day):
    k = day.year*12+day.month-1+6
    year, month = divmod(k, 12)
    return date(year, month+1, min(day.day, monthrange(year, month+1)[1]))


def phase(schedule, day):
    p = bisect_right(schedule, (day, 2))
    if not p:
        return None, "unknown"
    latest, sign = schedule[p-1]
    if day >= anniversary(latest):
        return latest, "pause"
    return latest, "hiking" if sign == 1 else "cutting"


def fed_tape():
    states = defaultdict(dict)
    for r in rows("state_clocks.csv.gz"):
        if r["state"] in ("hiking", "cutting", "pause"):
            assert r["symbol"] == "USA"
            states[r["start"], date.fromisoformat(r["date"])][r["state"]] = int(r["value"])
    return states


def verify(work, source):
    ledger = work/"research"/"c08"/"policy_moves.csv"
    assert digest(ledger) == json.loads((HERE/"manifest.json").read_text())["c08_sha256"][ledger.name]
    with ledger.open() as f:
        series = [r for r in csv.DictReader(f) if r["economy"] == "USA"]
    excluded = [r for r in series if r["clock"] == "retrospective"]
    assert len(excluded) == 208 and all(r["eligible"] == "0" for r in excluded)
    dates = fed_tape()
    assert len(dates) == 1294
    months = {d for start, d in dates if start == "1970"}
    uses = Counter(date.fromisoformat(r["decision"]) for r in rows("turn_attribution.csv")
                   if r["sample"] == "discovery")
    changes = effective_changes(source)
    appendix, updated = times(source)
    reports, schedule = [], []
    for r in series:
        if r["clock"] != "announcement":
            continue
        day, when = map(date.fromisoformat, (r["published"], r["effective"]))
        assert r["published"] == r["date"] and day <= when <= day+DAY and r["eligible"] == "1"
        sign, url, check = changes.pop(when)
        assert r["basis"] == url and int(r["move"]) == sign
        path = source/(str(day)+".html")
        action, clock = announcement(clean(path.read_text(encoding="utf-8", errors="replace")), day, sign)
        sources = sorted(t for t in (clock, appendix.get(day), updated.get(day)) if t)
        assert sources and (not clock or day not in updated or clock == updated[day])
        if day in months:
            assert sources[-1] < "16:00" and sources[0] == sources[-1]
        src = r["source"].replace("/press/monetary/", "/pressreleases/monetary")
        assert src.startswith(URL) and day.strftime("%Y%m%d") in src
        before = phase(schedule, day-DAY)[1]
        schedule.append((day, sign))
        reports.append(dict(published=day, effective=when, direction=sign, notice_action=action,
                            explicit_time_et=clock, feds_table_et=appendix.get(day), jk_et=updated.get(day),
                            month_end=int(day in months), us_onsets=uses[day],
                            prior_day=before, phase=phase(schedule, day)[1], statement=src,
                            statement_sha256=digest(path), board_table=url, board_sha256=check))
    assert not changes and len(schedule) == 93 and schedule == sorted(set(schedule))
    for (_, d), fields in dates.items():
        assert len(fields) == 3
        label = phase(schedule, d)[1]
        for k, v in fields.items():
            assert v == (-1 if label == "unknown" else int(k == label))
    assert phase(schedule, CUT)[1] == "hiking"
    return reports


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    reports = verify(args.work, args.source)
    raw = [dict(file=f, url=url, sha256=check) for f, (url, check) in EXTERNAL.items()]
    for name, records in (("fed_statements.csv", reports), ("fed_inputs.csv", raw)):
        dest = HERE/name
        if args.check:
            assert dest.read_bytes() == encode(records)
        else:
            dest.write_bytes(encode(records))
    print("Confirmed statements", len(reports), Counter(r["explicit_time_et"] for r in reports))
    print("Same-day decisions", [(r["published"].isoformat(), r["us_onsets"],
          r["prior_day"] != r["phase"]) for r in reports if r["month_end"]])


if __name__ == "__main__":
    main()
