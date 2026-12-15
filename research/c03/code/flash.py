"""Verify euro area HICP flash actuals. Uses no forecast, asset or outcome data."""
from __future__ import annotations

import argparse
import csv
from datetime import date, timedelta
from decimal import Decimal
import gzip
from pathlib import Path
import re

from c03io import CODE, pull_pin, read, require, when
from design import CUTOFF, digest

EVENT = "EA_HICP"
NOTICES = "flash_notices.csv"
ECB = "flash_ecb.csv"
TABLES = {
    "eurostat_prc_hicp_fp.tsv.gz": ("M,RCH_A,CP00,FLS,EA", "2017-08", "2025-12", 101),
    "eurostat_prc_hicp_fpd.tsv.gz": ("M,RCH_A,TOTAL,FLS,EA", "2026-01", "2026-09", 9),
}


def period(day):
    # Each flash in this calendar falls within a week of month end. The
    # mid-month final release cannot match, even when it has the same value.
    day = date.fromisoformat(day)
    first = day.replace(day=1)
    if day.day <= 7:
        return (first - timedelta(days=1)).isoformat()[:7]
    require(day.day >= 25, "HICP release outside flash interval")
    return day.isoformat()[:7]


def pins(cache, offline):
    root = Path(cache) / "official" / "flash"
    rows = read(CODE / "flash_pins.csv")
    require({r["file"] for r in rows} == {*TABLES, NOTICES, ECB}, "Flash manifest changed")
    for p in rows:
        if p["file"] in (NOTICES, ECB):
            require(digest(CODE / p["file"]) == p["sha256"], "Changed flash notice index")
        else:
            pull_pin(p, root, offline)
    return rows


def releases():
    """Dated flash announcements or explicit references in later Eurostat releases."""
    data = {}
    for line, r in enumerate(read(CODE / NOTICES), 2):
        d, ref, url = r["release_date"], r["reference"], r["url"]
        require(url.startswith("https://ec.europa.eu/eurostat/") and
                re.search("/2-" + date.fromisoformat(r["notice_date"]).strftime("%d%m%Y") +
                          r"-[abc]p", url, re.I), "Check Eurostat document date")
        require(ref == period(d) and d <= CUTOFF[:10] and ref not in data, "Notice period mismatch")
        require(when(r["capture_utc"]).date().isoformat() >= r["notice_date"], "Premature capture")
        if r["published_utc"]:
            require(when(r["published_utc"]).date().isoformat() == r["notice_date"], "Notice clock")
        ordering = {"published_schedule": r["notice_date"] < d,
                    "flash_notice": r["notice_date"] == d,
                    "flash_footnote": r["notice_date"] > d}
        require(ordering[r["basis"]], "Check Eurostat publication sequence")
        require(bool(r["actual"]) == (r["basis"] != "published_schedule"), "Schedule has no actual")
        data[ref] = r | {"line": line}
    return data


def citations():
    """Explicit flash figures in ECB statements and the Monthly Bulletin, by month only."""
    data = {}
    for line, row in enumerate(read(CODE / ECB), 2):
        ref, pub = row["reference"], row["publication_month"]
        require(not row["release_date"] and not row["published_utc"], "No ECB clock for Eurostat")
        require(ref == period(pub + "-01") and ref not in data, "ECB flash reference mismatch")
        require(when(row["capture_utc"]).date().isoformat()[:7] >= pub, "ECB capture")
        if row["basis"] == "ECB_cites_flash":
            notice = date.fromisoformat(row["notice_date"])
            require(notice.isoformat()[:7] == pub, "ECB publication month")
            path = notice.strftime("press/press_conference/monetary-policy-statement/%Y/html/is%y%m%d.en.html")
        else:
            require(row["basis"] == "ECB_bulletin_cites_flash" and not row["notice_date"],
                    "Unknown ECB source")
            path = "pub/pdf/mobu/mb" + pub.replace("-", "") + "en.pdf"
        require(row["url"] == "https://www.ecb.europa.eu/" + path, "Check ECB statement")
        data[ref] = row | {"line": line}
    return data


def dates():
    """Compatible with agency.calendars. A later footnote dates the original release only."""
    result = {}
    for ref, r in releases().items():
        d = r["release_date"]
        t = r["published_utc"] if r["basis"] == "flash_notice" else ""
        result[EVENT, d] = dict(event=EVENT, date=d, utc=t, quality="Eurostat_" + r["basis"],
                                file=NOTICES, evidence_url=r["url"], reference=ref)
    return result


def table(path):
    key, start, end, expected = TABLES[path.name]
    with gzip.open(path, "rt", encoding="utf-8-sig", newline="") as f:
        rows = csv.reader(f, delimiter="\t")
        header = next(rows)
        series, = (r for r in rows if r[0] == key)
    out = {}
    for m, cell in zip(header[1:], series[1:], strict=True):
        month, value = m.strip(), cell.strip()
        if value == ":":
            continue
        match = re.fullmatch(r"(-?\d+\.\d) +e", value)
        require(match and start <= month <= end and month not in out, "Unexpected flash flag or date")
        out[month] = Decimal(match[1])
    require(len(out) == expected, "Eurostat FLS period count")
    return out


def first_prints(cache):
    """Read only verified local files, matching by reference month or exact release date."""
    output = {}
    notices = releases()
    rows = pins(cache, offline=True)
    local = {}
    for r in read(Path(cache) / "g10_events.csv"):
        if r["event"] == EVENT:
            d = r["release_local_date"]
            ref = period(d)
            require(ref not in local, "Multiple euro-area flash observations")
            local[ref] = (d, Decimal(r["actual"]))

    def add(ref, value, basis, file, locator, url, d):
        require((d, value) == local[ref], "HICP calendar conflict " + ref)
        require((EVENT, d) not in output, "Duplicate HICP first release")
        output[EVENT, d] = dict(event=EVENT, release_date=d, actual=value, actual_basis=basis,
                                actual_source=file, actual_locator=locator, reference=ref,
                                evidence_url=url, vintage_file=file)

    for p in rows:
        file = p["file"]
        if file not in TABLES:
            continue
        for ref, val in table(Path(cache) / "official" / "flash" / file).items():
            # The later extract contains September 2019's final value in the FLS cell.
            # Eurostat release 146/2019 and the footnote in 156/2019 both report 0.9%.
            if ref == "2019-09":
                require(val == Decimal("0.8") and notices[ref]["actual"] == "0.9",
                        "Review the September 2019 vintage")
                continue
            locator = TABLES[file][0] + " " + ref
            add(ref, val, "archived_Eurostat_FLS", file, locator, p["url"], local[ref][0])
    for ref, r in notices.items():
        require(local[ref][0] == r["release_date"], "Flash notice date conflict " + ref)
        if r["actual"]:
            add(ref, Decimal(r["actual"]), "Eurostat_" + r["basis"], NOTICES,
                f"row {r['line']} {r['basis']}", r["url"], r["release_date"])
    for ref, r in citations().items():
        day = local[ref][0]
        if r["notice_date"]:
            require(r["notice_date"] >= day, "ECB statement predates the Eurostat flash")
        add(ref, Decimal(r["actual"]), r["basis"], ECB, f"row {r['line']} {ref}",
            r["url"], day)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    pins(args.cache, args.offline)
    for file in TABLES:
        table(args.cache / "official" / "flash" / file)
    print("Verified 110 monthly FLS values,", len(releases()), "dated Eurostat records and",
          len(citations()), "ECB citations")
