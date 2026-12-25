"""Extract Asian release calendars and quote provenance, without market data.

Examples from research/c03, after the C02 pins have been checked:
    python code/asia_events.py --cache /tmp/c03 --out /tmp/c03/asia_events.csv
    python code/asia_events.py --cache /tmp/c03 --out /tmp/c03/asia_events.csv --offline
"""
from __future__ import annotations

import argparse
import calendar
import csv
import gzip
import hashlib
import html
import json
import re
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from urllib.request import HTTPRedirectHandler, Request, build_opener

HERE = Path(__file__).resolve().parent
UTC = timezone.utc
ASIA8 = timezone(timedelta(hours=8))
IST = timezone(timedelta(hours=5, minutes=30))
START = "2009-01-01"
STOP = "2026-12-14T23:51:24Z"
ENGLISH = list(calendar.month_name)
MONTH = "(" + "|".join(ENGLISH[1:]) + ")"
BANKS = {"IN_RBI", "KR_BOK", "TH_BOT", "ID_BI", "PH_BSP"}
FOREX_FACTORY = {"CPI y/y": "CN_CPI", "PPI y/y": "CN_PPI",
                 "Manufacturing PMI": "CN_PMI", "USD-Denominated Trade Balance": "CN_TRADE"}
INVESTING = {
    "KRW": {"CPI (YoY)": "KR_CPI", "Exports (YoY)": "KR_EXPORTS",
            "Interest Rate Decision": "KR_BOK"},
    "INR": {"CPI (YoY)": "IN_CPI", "Interest Rate Decision": "IN_RBI"},
    "IDR": {"Inflation (YoY)": "ID_CPI", "Interest Rate Decision": "ID_BI"},
    "PHP": {"CPI (YoY)": "PH_CPI", "Interest Rate Decision": "PH_BSP"},
    "THB": {"CPI (YoY)": "TH_CPI", "Interest Rate Decision": "TH_BOT"},
    "TWD": {"Exports (YoY)": "TW_EXPORTS"},
}
# One issue of the bank's monthly minutes per meeting. These additional flat
# calendar entries have no matching meeting in complete years of minutes.
GHOSTS = {"TH_BOT": {"2017-11-06", "2017-12-18", "2017-12-21"},
          "PH_BSP": {"2014-01-24", "2017-11-22", "2018-01-08", "2021-07-12"}}
# Emergency or intermeeting dates. Retain the actual, and do not turn a
# potentially stale scheduled-meeting forecast into an emergency poll.
SPECIAL = {
    "KR_BOK": {"2020-03-16"},
    "IN_RBI": {"2015-01-15", "2015-03-04", "2020-03-27", "2020-05-22", "2022-05-04"},
    "ID_BI": {"2014-11-18", "2018-05-30", "2026-06-09"},
    "TH_BOT": {"2020-03-20"},
    "PH_BSP": {"2020-04-16", "2022-07-14", "2023-10-26", "2026-03-26"},
}
BREAKS = {("ID_BI", "2016-08-19"), ("PH_BSP", "2016-06-23")}


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as src:
        return list(csv.DictReader(src))


def write_csv(path, records):
    with path.open("w", encoding="utf-8", newline="") as dest:
        writer = csv.DictWriter(dest, fieldnames=list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


class Direct(HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Unexpected redirect from a pinned URL")


def fetch(directory, pins, offline):
    """Read only immutable public files. Hash-check cached bytes on each run."""
    directory.mkdir(parents=True, exist_ok=True)
    check(len({r["file"] for r in pins}) == len(pins), "Duplicate pin")

    def load(row):
        name, url = row["file"], row["url"]
        check(Path(name).name == name and re.fullmatch(
            r"https://raw\.githubusercontent\.com/[^/]+/[^/]+/[a-f0-9]{40}/.+", url),
            f"Unpinned input {name}")
        path = directory / name
        if path.is_file():
            data = path.read_bytes()
        else:
            if offline:
                raise FileNotFoundError(path)
            req = Request(url, headers={"User-Agent": "C03-calendar-validation/1"})
            with build_opener(Direct).open(req, timeout=90) as response:
                data = response.read()
        check(hashlib.sha256(data).hexdigest() == row["sha256"], f"Hash mismatch {name}")
        if not path.exists():
            # Another extract may need the same file in the shared raw cache.
            with tempfile.NamedTemporaryFile(dir=directory, delete=False) as tmp:
                tmp.write(data)
            Path(tmp.name).replace(path)

    with ThreadPoolExecutor(max_workers=4) as executor:
        list(executor.map(load, pins))
    return pins


def xau(cache, offline=False):
    """Return only the fourteen additional annual pins, shared with G10."""
    return fetch(Path(cache) / "raw", read_csv(HERE / "asia_xau.csv"), offline)


def iso(d):
    check(d.tzinfo is not None, "A release clock needs an offset")
    return d.astimezone(UTC).isoformat().replace("+00:00", "Z")


def offset_time(day, hm, zone=ASIA8):
    return iso(datetime.fromisoformat(day + "T" + hm).replace(tzinfo=zone))


def number(value, suffix="%"):
    if not value:
        return ""
    m = re.fullmatch(r"([-+]?\d+(?:\.\d+)?)" + re.escape(suffix), value.strip())
    check(m, f"Expected units {suffix!r} in {value!r}")
    return format(Decimal(m.group(1)), "f")


def from_html(path):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", path.read_text())))


def decision_documents(cache, pins):
    """Read dated meeting minutes. No use of file names as meeting dates."""
    dates = {
        "TH_BOT": r"(\d{1,2})(?:st|nd|rd|th)?\s*" + MONTH + r"\s*,?\s*(\d{4})",
        "PH_BSP": r"held\s*on\s*(\d{1,2})\s*" + MONTH + r"\s*(\d{4})",
        "KR_BOK": r"date\s*of\s*meeting\s*:?\s*(?:\w+day,?\s+)?" + MONTH + r"\s*(\d{1,2}),\s*(\d{4})",
        "IN_RBI": (r"(?:meeting[,:\s]+|held\s+(?:from|on|during)\s+)" + MONTH +
                   r"\s+(?:\d{1,2}\s*(?:and|to|-|\s)\s*)?(\d{1,2}),\s*(\d{4})"),
    }
    levels = {
        "TH_BOT": (r"(?:Committee|MPC)(?! member)[^.]{0,155}?(?:voted|decided|judged)"
                   r".{0,85}?policy (?:interest )?rate.{0,70}?(?:at|to) "),
        "PH_BSP": r"(?:RRP|borrowing|policy interest rate|reverse repurchase|policy rates).{0,120}?(?:at|to)\s*",
        "KR_BOK": r"decided(?: today)? to.{0,60}?base rate.{0,65}?(?:at|to|of)\s*",
        "IN_RBI": r"policy repo rate.{0,120}?(?:at|to)\s*",
    }
    docs = {}
    for pin in pins:
        ev = pin["event"]
        txt = re.sub(r"[\s*_#–—]+", " ", (cache / pin["file"]).read_text(encoding="utf-8"))
        m = re.search(dates[ev], txt[:1460], re.I)
        check(m, f"Unparsed meeting date {pin['file']}")
        day, month = (m[1], m[2]) if ev in {"TH_BOT", "PH_BSP"} else (m[2], m[1])
        d = date(int(m[3]), ENGLISH.index(month.title()), int(day)).isoformat()
        # Only take an explicit decision clause. A date-only match can still
        # verify the calendar day when a rate figure cannot be extracted.
        txt = re.sub(r"(\d\.) (\d)", r"\1\2", txt)
        rate = re.search(levels[ev] + r"(\d(?:\.\d+)?)\s*(?:per ?cent|%)", txt, re.I)
        check((ev, d) not in docs, f"Duplicate meeting {ev} {d}")
        docs[ev, d] = (pin["file"], rate[1] if rate else "")
    return docs


def archive_row(event, stamp, raw_actual, raw_consensus, pin, loc, *, day=None,
                clock="archive", basis="calendar_first_proxy", status="retrospective",
                capture=None, source_time=None):
    """One event, with archive, survey and first-print evidence kept distinct."""
    if day is None:
        local = {"KR": 9, "IN": 5.5, "TH": 7, "ID": 7}.get(event[:2], 8)
        day = datetime.fromisoformat(stamp).astimezone(timezone(timedelta(hours=local))).date().isoformat()
    unit = {"CN_TRADE": "B", "CN_PMI": ""}.get(event, "%")
    actual, quote = number(raw_actual, unit), number(raw_consensus, unit)
    emergency = int(day in SPECIAL.get(event, set()))
    if emergency:
        status, quote = "emergency_no_verified_poll", ""
    elif (event, day) in BREAKS:
        status, quote = "instrument_reset_no_comparable_poll", ""
    elif not quote and status == "retrospective":
        status = "no_forecast"
    return dict(
        event=event, release_utc=stamp, actual=actual, consensus=quote,
        capture_utc=(capture or pin["snapshot_utc"]) if quote else "",
        source=pin["file"], locator=loc, clock_basis=clock, actual_basis=basis,
        unscheduled=emergency, commit_utc=pin["commit_utc"],
        capture_basis=pin["clock_basis"] if quote else "", archive_status=status,
        release_local_date=day, release_date=day, source_event_utc=source_time or stamp,
        actual_source=pin["file"], actual_locator=loc, calendar_evidence="",
        calendar_file="", calendar_locator="", raw_actual=raw_actual,
        raw_consensus=raw_consensus, sha256=pin["sha256"],
    )


def insert(rows, r):
    key = r["event"], r["release_local_date"]
    check(key not in rows, f"Multiple releases {key}")
    rows[key] = r


def ff(rows, root, pin):
    with (root / pin["file"]).open(encoding="utf-8-sig", newline="") as f:
        for line, fields in enumerate(csv.reader(f), 1):
            if fields[1] != "CNY" or fields[3] not in FOREX_FACTORY or fields[0] < START:
                continue
            t = iso(datetime.fromisoformat(fields[0]))
            insert(rows, archive_row(FOREX_FACTORY[fields[3]], t, fields[4], fields[5], pin, str(line)))


def ff_recent(rows, path, pin):
    data = json.loads(path.read_bytes())
    check(data["updated_at"] == pin["snapshot_utc"], "FF snapshot")
    for entry in data["events"]:
        if entry["country"] == "CNY" and entry["title"] in FOREX_FACTORY and entry["actual"]:
            event = FOREX_FACTORY[entry["title"]]
            check(entry["timezone"] == "UTC", "FF zone")
            insert(rows, archive_row(event, entry["datetime"], entry["actual"],
                                     entry["consensus"], pin, entry["id"]))


# Do not convert a calendar's 17:00 first-of-month synthetic backfill into an
# announcement. Exclude the older Indian CPI series and Korean final trade.
BAD_DATES = {("KR_BOK", "2014-10-16"), ("ID_BI", "2017-07-21")}
BAD_PERIOD = {("IN_CPI", "2014-10-13"), ("TH_CPI", "2022-11-07")}
SUFFIX = re.compile(r"\s+\((" + "|".join(list(calendar.month_abbr)[1:]) + r")\)$")


def investing(rows, root, pin, skipped):
    with (root / pin["file"]).open(encoding="utf-8-sig", newline="") as f:
        for line, entry in enumerate(csv.DictReader(f), 2):
            if not entry["Actual"]:
                continue
            day, tm, currency = entry["Date"], entry["Time"], entry["Cur."]
            title = entry["Event"].strip()
            key = SUFFIX.sub("", title)
            if (currency, key, day) == ("CNY", "Trade Balance (USD)", "2020-03-07"):
                # This single combined January-February release has an explicit
                # USD survey in Investing. Keep FF's timestamp and print.
                prior = rows["CN_TRADE", day]
                check(not prior["consensus"] and title.endswith("(Feb)"), "Trade gap")
                q = archive_row("CN_TRADE", offset_time(day, tm), entry["Actual"],
                                entry["Forecast"], pin, str(line))
                check(abs(Decimal(q["actual"]) - Decimal(prior["actual"])) < Decimal("0.05"),
                      "Trade print mismatch")
                for k in ("source", "locator", "consensus", "raw_consensus", "capture_utc",
                          "capture_basis", "commit_utc", "sha256"):
                    prior[k] = q[k]
                prior.update(calendar_file=prior["actual_source"], calendar_locator=prior["actual_locator"],
                             calendar_evidence="FF_USD_balance", archive_status="combined_Jan_Feb_USD_poll")
            ev = INVESTING.get(currency, {}).get(key)
            if not ev:
                continue
            reason = ""
            if day.endswith("-01") and tm == "17:00" and not entry["Forecast"]:
                reason = "synthetic_month_start"
            elif ev == "KR_EXPORTS" and not day.endswith("-01"):
                reason = "not_preliminary"
            elif (ev, day) == ("IN_CPI", "2020-05-12"):
                # MoSPI's 12 May and 12 June releases explicitly withhold the
                # combined April and May CPI. The prior month was revised.
                check(entry["Actual"] == "5.84%" and entry["Forecast"] == "5.68%",
                      "Review the India COVID exclusion")
                reason = "prior_revision_no_new_all_india_cpi"
            elif ev == "IN_CPI" and day < "2013":
                reason = "old_or_uncertain_index"
            elif day in GHOSTS.get(ev, ()):
                reason = "no_meeting_in_bank_minutes"
            elif (ev, day) in BAD_DATES:
                reason = "wrong_date_use_untimed_bank_record"
            elif (ev, day) in BAD_PERIOD:
                reason = "conflicting_reference_month"
            elif (ev, day, tm) == ("PH_BSP", "2021-11-18", "16:00"):
                reason = "duplicate_without_survey"
            if reason:
                skipped.append(dict(event=ev, release_date=day, source=pin["file"],
                                    locator=line, reason=reason))
                continue
            period = SUFFIX.search(title)
            if period and ev not in BANKS:
                dt = date.fromisoformat(day)
                expected = 12 if ev == "KR_CPI" and dt.month == 12 and dt.day > 28 else dt.month-1 or 12
                check(calendar.month_abbr[expected] == period[1], f"Reference period {day} {ev} {title}")
            insert(rows, archive_row(ev, offset_time(day, tm), entry["Actual"], entry["Forecast"],
                                     pin, str(line), clock="archive_UTC+8"))


def te(rows, path, pin):
    """Use Trading Economics consensus, never the house forecast."""
    data = json.loads(path.read_bytes())
    if pin["kind"] == "teindia":
        check(iso(datetime.fromisoformat(data["captured_at"])) == pin["snapshot_utc"], path)
        data = data["events"]
    for i, r in enumerate(data):
        if not r.get("actual"):
            continue
        iso2 = r.get("iso", "IN")
        title = r["event"].lower()
        ev = {
            ("IN", "inflation rate yoy"): "IN_CPI",
            ("IN", "rbi interest rate decision"): "IN_RBI",
            ("KR", "interest rate decision"): "KR_BOK",
            ("KR", "inflation rate yoy aug"): "KR_CPI",
            ("KR", "inflation rate yoy oct"): "KR_CPI",
            ("KR", "exports yoy aug"): "KR_EXPORTS",
            ("KR", "exports yoy oct"): "KR_EXPORTS",
            ("ID", "inflation rate yoy aug"): "ID_CPI",
            ("ID", "inflation rate yoy oct"): "ID_CPI",
        }.get((iso2, title))
        if not ev:
            continue
        stamp = datetime.strptime(r["date"] + " " + r["time"], "%Y-%m-%d %I:%M %p").replace(tzinfo=UTC)
        rec = archive_row(ev, iso(stamp), r["actual"], r["consensus"], pin, f"index={i}",
                          clock="TE_calendar_UTC")
        day = rec["release_local_date"]
        if ev not in BANKS and iso2 != "IN":
            check(title.endswith(calendar.month_abbr[int(day[5:7])-1].lower()), "TE period")
        if (ev, day) in rows:  # next day's calendar may repeat the rows
            old = rows[ev, day]
            check(all(rec[k] == old[k] for k in ("actual", "consensus", "release_utc")), "TE overlap")
        else:
            insert(rows, rec)


def fj(rows, path, pin):
    for i, wire in enumerate(json.loads(path.read_bytes())):
        m = re.fullmatch(r"S\. Korean (Exports Prelim|CPI YoY) Actual ([-.\d]+%) "
                         r"\(Forecast ([-.\d]+%), Previous [^)]+\)", wire["headline"])
        bok = re.fullmatch(r"Bank of Korea Base Rate Actual ([.\d]+%) "
                           r"\(Forecast ([.\d]+%), Previous [^)]+\)", wire["headline"])
        if not (m or bok):
            continue
        pub = datetime.fromisoformat(wire["published_at"]).astimezone(UTC)
        if m:
            ev = "KR_EXPORTS" if m[1] == "Exports Prelim" else "KR_CPI"
            actual, forecast = m[2], m[3]
            # Require the wire within two minutes of the archived
            # series-specific release hour. Never treat publication as official.
            anchor = pub.replace(minute=0, second=0)
            check(anchor.hour == (0 if ev == "KR_EXPORTS" else 23), "Korean wire hour")
        else:
            ev, actual, forecast = "KR_BOK", bok[1], bok[2]
            anchor = pub.replace(second=0)
            check((anchor.hour, anchor.minute) == (0, 50), "Unexpected BoK wire time")
        check(timedelta(0) <= pub - anchor < timedelta(minutes=2), "Wire too late")
        captured = datetime.fromisoformat(wire["fetched_at"])
        check(captured >= pub and wire["source"] == "FinancialJuice", "Wire provenance")
        rec = archive_row(ev, iso(anchor), actual, forecast, pin, f"index={i}",
                          basis="wire_print", clock="wire_hour_proxy" if m else "wire_minute_proxy",
                          status="post_release_wire", capture=iso(captured), source_time=iso(pub))
        key = ev, rec["release_local_date"]
        if key not in rows:
            insert(rows, rec)
            continue
        # TE's labelled consensus is selected before seeing the wire. Use
        # the contemporaneous wire for first-print confirmation.
        old = rows[key]
        if ev == "KR_BOK":
            # The time-stamped actual predates TE's generic 01:00 slot.
            delay = datetime.fromisoformat(old["release_utc"]) - anchor
            check(delay == timedelta(minutes=10) and Decimal(old["actual"]) == Decimal(actual[:-1])
                  and Decimal(old["consensus"]) == Decimal(forecast[:-1]), "BoK wire")
            rec.update(archive_status="wire_precedes_TE_slot", calendar_file=pin["file"],
                       calendar_locator=rec["locator"], calendar_evidence="wire_decision")
            rows[key] = rec
            continue
        check(old["release_utc"] == iso(anchor) and Decimal(old["actual"]) == Decimal(rec["actual"]),
              "Wire/TE disagreement on date, time or print")
        old.update(actual_basis="wire_print", actual_source=pin["file"], actual_locator=rec["locator"])
        if Decimal(old["consensus"]) != Decimal(rec["consensus"]):
            old["archive_status"] = "TE_consensus_differs_FJ"


def attach(rows, event, day, pin, locator, evidence, *, level="", basis="", utc=""):
    """A dated bank document verifies a day, never by itself the time."""
    key = event, day
    if key in rows:
        old = rows[key]
        if level:
            check(Decimal(level) == Decimal(old["actual"]),
                  f"Agency/archived print mismatch {key} {level} {old['actual']}")
            old.update(actual=level, actual_source=pin["file"], actual_locator=locator,
                       actual_basis=basis)
        if utc:
            check(utc == old["release_utc"], f"Agency/archived clock mismatch {key}")
            old["clock_basis"] = "agency_schedule" if event.startswith("CN_") else "official_embargo"
        elif old["release_utc"]:
            old["clock_basis"] = "agency_date_archive_time"
    else:
        check(level and basis, f"Missing actual for {key}")
        old = archive_row(event, utc, level + "%", "", pin, locator, day=day,
                          clock="date_only" if not utc else "official_embargo", basis=basis)
        insert(rows, old)
    old.update(calendar_file=pin["file"], calendar_locator=locator, calendar_evidence=evidence)


def banks(rows, docs, pins, path, pin):
    import pyarrow.parquet as pq

    for (ev, day), (name, rate) in docs.items():
        if (ev, day) == ("PH_BSP", "2024-02-14"):
            # Board met on the 14th, calendar announcement on the 15th.
            # Verify the rate, do not shift the announcement to the meeting.
            r = rows[ev, "2024-02-15"]
            check(Decimal(rate) == Decimal(r["actual"]), "BSP meeting date")
            r.update(actual_basis="archived_bank_minutes", actual_source=name,
                     actual_locator="2024-02-14 RRP", archive_status="meeting_day_before_announcement")
            continue
        attach(rows, ev, day, pins[name], f"{day} decision", "archived_bank_minutes",
               level=rate, basis="archived_bank_minutes")

    # The cbtone release hour for Thailand is a schedule assumption. Take
    # datelines only. For Indonesia parse the English statement *title*, not
    # any inferred target or effective-date series.
    tbl = pq.read_table(path, columns=["bank", "doc_id", "title", "date", "url", "fetched_at"],
                        filters=[("bank", "in", ["bi", "bot"]), ("language", "=", "en"),
                                 ("doc_type", "=", "statement")])
    for doc in tbl.to_pylist():
        ev = "ID_BI" if doc["bank"] == "bi" else "TH_BOT"
        day = doc["date"].isoformat()
        check(day <= iso(doc["fetched_at"]) <= pin["commit_utc"], "Statement provenance")
        if (ev, day) in docs:
            continue
        level = ""
        if ev == "ID_BI":
            # First listed BI Rate until the switch to the 7-day reverse
            # repo. On 20 Oct 2016, take the new level after "from ... to".
            title = doc["title"]
            rate = re.search(r"(\d[.,]\d+)\s*%", title.split(" to ")[-1] if " from " in title else title)
            if rate:
                level = rate[1].replace(",", ".")
        attach(rows, ev, day, pin, doc["doc_id"], "archived_statement_index",
               level=level, basis="archived_statement_title")


def rbi(rows, path, pin):
    s = from_html(path)
    date_text = re.search(r"Date\s*:\s*([A-Z][a-z]{2} \d{2}, 20\d\d)", s)
    rate = re.search(r"policy repo rate (?:under the liquidity adjustment facility \(LAF\) )?"
                     r"(?:unchanged at|by \d+ (?:bps|basis points(?: \(bps\))?) to) "
                     r"(\d+\.\d+) per cent", s, re.I)
    check(date_text and rate, f"RBI statement {path}")
    day = datetime.strptime(date_text[1], "%b %d, %Y").date().isoformat()
    attach(rows, "IN_RBI", day, pin, f"{day} policy repo rate", "RBI_statement",
           level=rate[1], basis="archived_RBI_statement")


def mospi(rows, path, pin):
    from pypdf import PdfReader

    first = re.sub(r"\s+", " ", PdfReader(path).pages[0].extract_text())
    d = re.search(r"Dated (\d{1,2})th " + MONTH + r", (20\d\d)", first)
    clock = re.search(r"embargoed .{0,100}till (\d+:\d+ [AP]M) of ([\d ]+)th " + MONTH + r", (20\d\d)", first)
    value = re.search(r"Year-on-year inflation rate based on All India Consumer Price Index "
                      r"\(CPI\).{0,85} is (\d+\.\d+)%\(Provisional\)", first)
    check(d and clock and value and clock[2].replace(" ", "") == d[1]
          and clock[3] == d[2] and clock[4] == d[3], "MoSPI embargo day")
    day = date(int(d[3]), ENGLISH.index(d[2]), int(d[1])).isoformat()
    hm = datetime.strptime(clock[1], "%I:%M %p").strftime("%H:%M")
    attach(rows, "IN_CPI", day, pin, "p1 All India provisional CPI", "MoSPI_embargo",
           level=value[1], basis="archived_MoSPI_provisional", utc=offset_time(day, hm, IST))


def bps(rows, path, pin):
    months = "- Januari Februari Maret April Mei Juni Juli Agustus September Oktober November Desember".split()
    body = re.sub(r"\s+", " ", gzip.decompress(path.read_bytes()).decode("utf-8"))
    d = re.search(r"(\d+) (\w+) (20\d{2})", body[:90])
    y = re.search(r"(inflasi|deflasi) year[- ]on[- ]year \(y-on-y\) sebesar (\d,\d+) persen", body[:500], re.I)
    check(d and y, f"BPS front page {path}")
    dt = date(int(d[3]), months.index(d[2]), int(d[1]))
    prior = dt.replace(day=1) - timedelta(days=1)
    check(prior.strftime("%Y-%m") in path.name, "BPS reference period")
    level = ("-" if y[1].lower() == "deflasi" else "") + y[2].replace(",", ".")
    attach(rows, "ID_CPI", dt.isoformat(), pin, "p1 national y-on-y", "BPS_bulletin",
           level=level, basis="archived_BPS_bulletin")


def china(rows, base, pins):
    cal = pins["nbs-calendar.html"]
    page = from_html(base / cal["file"])
    for ev, title in [("CN_PMI", "Purchasing Managers’ Index (PMI)"),
                      ("CN_CPI", "Consumer Price Index (CPI)"),
                      ("CN_PPI", "Industrial Producer Price Index")]:
        block = page.split("Monthly Report on " + title)[1].split("Monthly Report")[0]
        dates = re.findall(r"(\d{1,2})/([A-Za-z]{3})", block)
        hours = re.findall(r"\d+:\d\d", block)
        if ev == "CN_PMI":
            # One March cell contains two releases sharing the same clock.
            check(len(hours) == 11 and "4/Wed Note5 31/Tue" in block, "March NBS schedule")
            hours.insert(1, hours[1])
        check(len(dates) == len(hours) == 12, "NBS annual schedule")
        for ref, ((num, wd), hour) in enumerate(zip(dates, hours), 1):
            # NBS explicitly delayed the February PMI to 4 March, Note 5.
            month = 3 if ref == 2 and ev == "CN_PMI" else ref
            dt = date(2026, month, int(num))
            check(dt.strftime("%a") == wd, "NBS schedule weekday")
            day = dt.isoformat()
            when = offset_time(day, hour.zfill(5))
            if when <= STOP:
                attach(rows, ev, day, cal, f"{title} {day}", "NBS_2026_calendar", utc=when)
    # English-language pages may follow the original release a day or more
    # later. Use those to verify the initial value, never for clock setting.
    for name, pin in pins.items():
        if pin["kind"] != "NBS" or name == cal["file"]:
            continue
        page = from_html(base / name)
        if "-pmi-" in name:
            ev = "CN_PMI"
            m = re.search(r"In " + MONTH + r", the purchasing managers’ index \(PMI\) "
                          r"of China’s manufacturing industry was (\d+\.\d+)%", page)
        else:
            ev = "CN_CPI" if "-cpi-" in name else "CN_PPI"
            m = re.search(r"In " + MONTH + r" 2026, China’s .{0,64}\(" + ev[3:] +
                          r"\) increased by (\d+\.\d+)% year on year", page)
        check(m and m[1].lower() in name, f"NBS reference {name}")
        mo = ENGLISH.index(m[1]) + int(ev != "CN_PMI")
        linked = [r for (e, d), r in rows.items() if e == ev and d.startswith(f"2026-{mo:02}-")]
        check(len(linked) == 1 and Decimal(linked[0]["actual"]) == Decimal(m[2]), "NBS release value")
        linked[0].update(actual=m[2], actual_source=name, actual_locator="Opening paragraph",
                         actual_basis="archived_NBS_release")


def scheduled(row, pin, loc, stamp, evidence, clock):
    if row["release_utc"]:
        check(row["release_utc"] == stamp, f"Supplement timing {loc}")
    row.update(release_utc=stamp, calendar_file=pin["file"], calendar_locator=loc,
               calendar_evidence=evidence, clock_basis=clock)
    if not row["source_event_utc"]:
        row["source_event_utc"] = stamp


def reported_quote(row, pin, text, expression, status):
    """Only an explicitly named analyst survey qualifies. Never a house view."""
    found = re.search(expression, text)
    check(found and not row["consensus"] and row["release_utc"], f"Survey {pin['file']}")
    line = 1 + text.count("\n", 0, found.start())
    row.update(consensus=number(found[1], ""), raw_consensus=found[1] + "%",
               source=pin["file"], locator=f"line={line}", capture_utc=pin["snapshot_utc"],
               sha256=pin["sha256"], capture_basis=pin["clock_basis"],
               commit_utc=pin["commit_utc"], archive_status=status)


def initial_print(extra, event, ref):
    """Read only the current release in that month's first public file.

    Never use the previous-month field or a subsequent revision. An API
    update stamped by the provider is not evidence of an embargo clock.
    """
    if event == "IN_CPI":
        name = f"initial-in-M{ref}.json.gz"
    else:
        name = f"initial-{event[:2].lower()}-{ref}.json.gz"
    body = json.loads(gzip.decompress((extra / name).read_bytes()))
    yr, month = ref.split("-")
    if event == "IN_CPI":
        records = [r for r in body["current"] if r["division"] == "CPI (General)"
                   and r["sector"] == "Combined" and r["state"] == "All India"
                   and r["series"] == "Current" and r["year"] == yr
                   and r["month"] == ENGLISH[int(month)]]
        check(len(records) == 1, "MoSPI current month")
        return name, records[0]["inflation"], "current, All India, Combined, CPI (General)"
    if event == "PH_CPI":
        records = [r for r in body["rows"] if r["Geolocation"] == "PHILIPPINES"
                   and r["Commodity Description"] == "0 - ALL ITEMS" and r["Year"] == yr
                   and r["Period"] == calendar.month_abbr[int(month)]]
        check(len(records) == 1 and "Year-on-Year" in body["title"], "PSA current month")
        return name, str(records[0]["value"]), "PHILIPPINES, 0 - ALL ITEMS"
    records = [r for r in body[ref] if r["type"] == "TG" and r["commodityCode"] == "00000"
               and r["year"] == int(yr) + 543 and r["month"] == int(month)]
    check(len(records) == 1 and records[0]["level"] == 1, "TPSO current month")
    return name, str(records[0]["changeYear"]), records[0]["createdAt"]


def india_late(rows, extra, pins):
    name = "india-macro-events.json"
    data = json.loads((extra / name).read_bytes())
    check(data["generated_at"] == pins[name]["snapshot_utc"], name)
    for entry in data["events"]:
        ev = {"rbi_policy": "IN_RBI", "india_cpi": "IN_CPI"}.get(entry["kind"])
        if not ev or entry["status"] != "released":
            continue
        check(entry["scheduled_tz"] == "Asia/Kolkata", "India zone")
        day, stamp = entry["scheduled_at"][:10], iso(datetime.fromisoformat(entry["scheduled_at"]))
        stat = entry["metrics"][0]
        check(stat["unit"] == "percent" and stat["key"] == ("repo_rate" if ev == "IN_RBI" else "cpi_yoy"),
              "Indian calendar units")
        actual = str(stat["actual"])
        if (ev, day) in rows:
            old = rows[ev, day]
            check(old["release_utc"] == stamp and Decimal(old["actual"]) == Decimal(actual), name)
            continue
        r = archive_row(ev, stamp, actual + "%", "", pins[name], entry["id"],
                        clock="XAUrum_schedule")
        scheduled(r, pins[name], entry["id"], stamp, "XAUrum_agency_schedule", "XAUrum_schedule")
        if ev == "IN_CPI":
            ref = (date.fromisoformat(day).replace(day=1)-timedelta(days=1)).strftime("%Y-%m")
            doc, printed, loc = initial_print(extra, ev, ref)
            check(Decimal(printed) == Decimal(actual), f"MoSPI mismatch {day}")
            r.update(actual_basis="MoSPI_first_snapshot_proxy", actual=printed,
                     actual_source=doc, actual_locator=f"{ref}, {loc}")
            if day == "2026-11-12":
                poll = pins["kilambi-2026-11-12.md"]
                txt = (extra / poll["file"]).read_text()
                reported_quote(r, poll, txt, r"Reuters poll median of (\d+\.\d+)%",
                               "reported_Reuters_median")
        insert(rows, r)


def sea_prices(rows, extra, pins):
    cal = pins["asia-release-calendar.json"]
    meta = json.loads((extra / cal["file"]).read_bytes())
    for entry, event in [("kr_cpi", "KR_CPI"), ("in_cpi", "IN_CPI"), ("ph_cpi", "PH_CPI"),
                         ("th_cpi", "TH_CPI"), ("id_cpi", "ID_CPI")]:
        group = meta["groups"][entry]
        for d in group["dates"]:
            ref, day = d["ref"], d["date"]
            if day > STOP[:10]:
                continue
            key = event, day
            t = offset_time(day, group["time_sgt"])
            if event in {"IN_CPI", "KR_CPI"}:
                check(d["status"] == "official", "Agency calendar flag")
                scheduled(rows[key], cal, f"{entry} {ref}", t, "agency_calendar_index",
                          "agency_schedule_secondary")
            elif event == "ID_CPI":
                # BPS independently confirms the date, TE the September and
                # November clock. Keep the generic hour labelled as a proxy.
                if not rows[key]["release_utc"]:
                    scheduled(rows[key], cal, f"{entry} {ref}", t, "BPS_date_expected_calendar",
                              "agency_date_calendar_proxy")
            else:
                doc, actual, loc = initial_print(extra, event, ref)
                if event == "TH_CPI":
                    if loc[:10] != day:
                        # A revised API stamp or delayed data update cannot
                        # recover a missing release time, so skip this cell.
                        continue
                    # The official API upload precedes the generic calendar
                    # hour. Use neither as the announcement time.
                    r = archive_row(event, "", actual+"%", "", pins[doc], f"{ref}, TG 00000",
                                    day=day, clock="date_only", basis="TPSO_first_snapshot_proxy")
                    r.update(archive_status="API_update_date_only", calendar_file=cal["file"],
                             calendar_evidence="expected_date_matches_API", calendar_locator=ref)
                else:
                    article = pins[{"2026-10": "kilambi-2026-11-06.md",
                                    "2026-11": "kilambi-2026-12-03.md"}[ref]]
                    text = (extra / article["file"]).read_text()
                    reported = datetime.strptime(day, "%Y-%m-%d").strftime("%B %-d, %Y")
                    check(reported in text and actual+" percent" in text, "PSA reported date")
                    r = archive_row(event, t, actual + "%", "", pins[doc], f"{ref}, {loc}",
                                    basis="PSA_first_snapshot_proxy")
                    scheduled(r, cal, f"{entry} {ref}", t, "PSA_release_expected_calendar",
                              "archive_calendar_proxy")
                    if ref == "2026-11":
                        reported_quote(r, article, text,
                                       r"(\d+\.\d+) percent median forecast in a Reuters poll",
                                       "reported_Reuters_median")
                insert(rows, r)
    # The calendar note names an actual release and its ordinary time.
    note = meta["_sources_of_dates"]["ph_cpi"]
    check("Sep 2026 CPI released 6 Oct 2026" in note and "09:00 Manila" in note, "PSA calendar note")
    doc, actual, loc = initial_print(extra, "PH_CPI", "2026-09")
    t = offset_time("2026-10-06", meta["groups"]["ph_cpi"]["time_sgt"])
    r = archive_row("PH_CPI", t, actual+"%", "", pins[doc], f"2026-09, {loc}",
                    basis="PSA_first_snapshot_proxy")
    scheduled(r, cal, "_sources_of_dates.ph_cpi", t, "PSA_reported_date", "archive_calendar_proxy")
    insert(rows, r)


def sea_banks(rows, extra, pins):
    # Explicitly scheduled events only. The public calendar has a generic
    # local hour for each bank. It cannot validate an exact embargo time.
    cal = pins["macrodrive-2026.yaml"]
    schedule = (extra / cal["file"]).read_text()
    for code, ev, zone, tz, items in [
        ("BI", "ID_BI", 7, "Asia/Jakarta", {
            "2026-07-22": "", "2026-08-19": "", "2026-09-23": "",
            "2026-10-21": "kilambi-2026-10-20.md", "2026-11-18": "bi-news-20261118.json"}),
        ("BSP", "PH_BSP", 8, "Asia/Manila", {
            "2026-08-27": "kilambi-2026-10-08.md", "2026-10-22": "kilambi-2026-10-22.md"}),
    ]:
        bank = schedule.split(f"  - code: {code}\n")[1].split("  - code:")[0]
        check("timezone: " + tz in bank, "Calendar country")
        slot = re.search(r'time: "(\d\d:\d\d)"', bank)[1]
        for day, doc in items.items():
            check(f'date: "{day}"' in bank, f"{day} bank calendar")
            t = offset_time(day, slot, timezone(timedelta(hours=zone)))
            if not doc:
                r = rows[ev, day]
            else:
                pin = pins[doc]
                article = (extra / doc).read_text()
                expression = {
                    "2026-08-27": r"BSP raised its target reverse repurchase rate to ([.\d]+) percent on August 27",
                    "2026-10-21": r"Bank Indonesia held its benchmark rate at ([.\d]+) percent on Wednesday",
                    "2026-10-22": r"Monetary Board raised the target reverse repurchase rate by 50 basis points to ([.\d]+) percent",
                    "2026-11-18": r"18 Nov 2026 [^\]]+\] [^\n]{1,150}Usai BI Rate Naik ke ([.\d]+)% - MerahPutih",
                }[day]
                printed = re.search(expression, article)
                check(printed, f"Bank decision {day}")
                locator = "MerahPutih 18 Nov headline" if doc.endswith(".json") else (
                    "line=" + str(1 + article.count("\n", 0, printed.start())))
                r = archive_row(ev, t, printed[1]+"%", "", pin, locator, basis="reported_decision_proxy")
                if day == "2026-10-21":
                    reported_quote(r, pin, article, r"Reuters poll of 29 economists .{0,75}only 15 expecting "
                                   r"the seven day reverse repurchase rate to stay at ([.\d]+) percent",
                                   "reported_Reuters_15_of_29_hold")
                if day == "2026-10-22":
                    reported_quote(r, pin, article, r"all 27 economists in the Reuters poll expected "
                                   r"25 basis points.{0,240}fourth straight hike to ([.\d]+) percent",
                                   "reported_Reuters_27_of_27_hike")
                insert(rows, r)
            scheduled(r, cal, f"{code} {day}", t, "Macrodrive_schedule", "archive_calendar_proxy")


def taiwan(rows, extra, pins):
    """Secondary report of the Ministry of Finance release and Reuters poll."""
    print_pin, qpin = pins["tw-20261209-release.md"], pins["tw-20261210-poll.md"]
    raw = (extra / print_pin["file"]).read_text()
    poll = (extra / qpin["file"]).read_text()
    m = re.search(r"出口年增由 [.\d]+% 降至 ([.\d]+)%", raw)
    check(m and "16:00 發布" in raw and "generated_at_taipei: 2026-12-09T17:00" in raw
          and "財政部 11 月統計" in raw, "Taiwan export report")
    link = "718d8f98a9444e04a7bdf995b5f44169"
    check(link in poll and link in raw and f"台灣 11 月出口 {m[1]}% 年增低於 Reuters 調查" in poll,
          "Taiwan source identity")
    t = offset_time("2026-12-09", "16:00")
    loc = "line=" + str(1 + raw.count("\n", 0, m.start()))
    rec = archive_row("TW_EXPORTS", t, m[1] + "%", "", print_pin, loc,
                      clock="reported_release_time", basis="reported_MOF_print_proxy")
    rec.update(calendar_file=print_pin["file"], calendar_locator="16:00 發布",
               calendar_evidence="reported_MOF_release")
    reported_quote(rec, qpin, poll, r"台灣 11 月出口 [.\d]+% 年增低於 Reuters 調查 ([.\d]+)%",
                   "reported_Reuters_poll")
    insert(rows, rec)


def bank_schedules(rows, extra, pins):
    """Validate each archived scheduled Korean date and RBI's FY27 calendar."""
    pin = pins["schedule-bok_meeting_dates.html"]
    text = (extra / pin["file"]).read_text()
    tables = re.findall(r"<h3>(20\d\d)</h3>(.*?)(?=<h3>|</section>|$)", text, re.S)
    known = set()
    for year, body in tables:
        content = html.unescape(re.sub(r"<[^>]*>", " ", body))
        for mo, d, wd in re.findall(r"([A-Za-z]{3})\.\s?(\d{1,2})\s*\(([A-Za-z]{3})\)", content):
            day = date(int(year), list(calendar.month_abbr).index(mo), int(d))
            check(day.strftime("%a") == wd, "Korean calendar weekday")
            key = "KR_BOK", day.isoformat()
            check(key not in known and key in rows, "Korean schedule mismatch")
            known.add(key)
            if not rows[key]["calendar_file"]:
                attach(rows, *key, pin, f"{year} schedule {mo} {d}", "BoK_MPB_schedule")
    check(known == {key for key in rows if key[0] == "KR_BOK" and "2011" <= key[1] < "2026"
                    and not rows[key]["unscheduled"]}, "MPB regular meeting coverage")
    pin = pins["schedule-rbi_annualpolicy.html"]
    text = from_html(extra / pin["file"]).split("Meeting Schedule of the Monetary Policy Committee for 2026-2027")[1]
    dates = re.findall(MONTH + r" \d+, \d+ and (\d+), 2026", text[:240])
    check(len(dates) == 5, "RBI FY27 schedule")
    for mo, d in dates:
        day = date(2026, ENGLISH.index(mo), int(d)).isoformat()
        key = "IN_RBI", day
        check(key in rows, f"RBI schedule {day}")
        if day == "2026-12-04":
            attach(rows, *key, pin, f"FY 2026-27 {mo} {d}", "RBI_MPC_schedule")

    # Independent policy references reproduce the Thai decision and
    # corroborate two additional BI/BSP decisions. The Philippines data
    # field records the *effective* date one day after announcement.
    for cc, ev, day, delay in [("TH", "TH_BOT", "2026-10-28", 0),
                               ("ID", "ID_BI", "2026-10-21", 0),
                               ("PH", "PH_BSP", "2026-10-22", 1)]:
        name = f"mpc-{cc}.json"
        p = json.loads((extra / name).read_text())["fields"]["policy_rate"]
        effective = date.fromisoformat(day) + timedelta(days=delay)
        level = Decimal(str(p["value"])) * 100
        check(p["status"] == "sourced" and p["asOf"] == effective.isoformat()
              and f"{level:.2f}%" in p["note"], f"{cc} policy evidence")
        if cc == "TH":
            check("Bank of Thailand, MPC decisions" in p["sourceName"]
                  and "held the 1-day bilateral repurchase rate" in p["note"], "BoT reference")
            cal = pins["macrodrive-2026.yaml"]
            table = (extra / cal["file"]).read_text().split("  - code: BOT\n")[1].split("  - code:")[0]
            check("timezone: Asia/Bangkok" in table and f'date: "{day}"' in table, "BoT calendar")
            hour = re.search(r'time: "(\d\d:\d\d)"', table)[1]
            t = offset_time(day, hour, timezone(timedelta(hours=7)))
            rec = archive_row(ev, t, f"{level:.2f}%", "", pins[name], "fields.policy_rate",
                              basis="reported_decision_proxy")
            scheduled(rec, cal, f"BOT {day}", t, "Macrodrive_schedule", "archive_calendar_proxy")
            insert(rows, rec)
        else:
            check(level == Decimal(rows[ev, day]["actual"]), f"{cc} decision corroboration")



def supplements(rows, extra, pins, skipped):
    # A second, UTC calendar is consistent with the bank's October 2014
    # meeting date. Do not recycle a survey attached to a different date.
    pin = pins["ko_ecocalendar_20141015.csv"]
    with (extra / pin["file"]).open(newline="") as f:
        lines = list(csv.reader(f, delimiter=";"))
    same_day = [r for r in lines if r[3] == "Retail Sales ex Autos (MoM)" and r[5] == "USD"]
    check(same_day and same_day[0][2] == "12:30", "UTC calendar anchor")
    i, event = next((i, e) for i, e in enumerate(lines, 1) if e[3] == "BoK Interest Rate Decision")
    check(event[1] == "20141015" and event[5] == "KRW", "BoK alternate clock")
    r = rows["KR_BOK", "2014-10-15"]
    scheduled(r, pin, str(i), offset_time("2014-10-15", event[2], UTC),
              "BoK_minutes_UTC_archive", "agency_date_archive_time")
    r["archive_status"] = "wrong_day_survey_excluded"
    india_late(rows, extra, pins)
    sea_prices(rows, extra, pins)
    sea_banks(rows, extra, pins)
    taiwan(rows, extra, pins)
    bank_schedules(rows, extra, pins)
    # The Thai March 2021 release and survey are corroborated for 5 April.
    # Keep the raw vendor UTC here for the field check. The final ledger
    # enforces the dated time in clock_exceptions.csv before any join.
    r = rows.pop(("TH_CPI","2021-04-06"))
    check(r["source_event_utc"] == "2021-04-05T17:05:00Z" and
          (r["raw_actual"],r["raw_consensus"]) == ("-0.08%","0.10%"), "Thai March 2021 record")
    r.update(release_local_date="2021-04-05", release_date="2021-04-05", clock_basis="overnight_record")
    insert(rows, r)
    # Retain other late records without timing pending additional evidence.
    for key in [("PH_BSP", "2022-07-14"), ("ID_BI", "2017-09-22")]:
        r = rows[key]
        skipped.append(dict(event=key[0], release_date=key[1], source=r["source"],
                            locator=r["locator"], reason="unconfirmed_late_clock"))
        r.update(release_utc="", consensus="", capture_utc="", capture_basis="",
                 clock_basis="date_only", archive_status="unconfirmed_late_clock")


def prepare(cache, offline):
    base = cache / "asia"
    c02 = read_csv(cache / "research/c02/consensus/sources.csv")
    old = [r for r in c02 if r["file"] == "gb_events.csv" or re.fullmatch(r"calendar-20[0-9]{2}.csv", r["file"])]
    check(len(old) == 5, "C02 inputs")
    annual = fetch(cache / "raw", old, offline) + xau(cache, offline)
    minutes = fetch(base / "minutes", read_csv(HERE / "asia_minutes.csv"), offline)
    for pin in minutes:
        pin["commit_utc"] = "2025-10-19T02:38:05Z"
    extra = fetch(base / "extra", read_csv(HERE / "asia_extra.csv"), offline)
    log = []
    for directory, records in [(cache / "raw", annual), (base / "minutes", minutes), (base / "extra", extra)]:
        for r in records:
            f = directory / r["file"]
            log.append(dict(file=r["file"], url=r["url"], sha256=r["sha256"],
                            retrieved_utc=iso(datetime.fromtimestamp(f.stat().st_mtime, UTC)),
                            commit_utc=r["commit_utc"]))
    write_csv(base / "sources.csv", log)
    return annual, minutes, extra


def build(cache, offline=False):
    cache = Path(cache)
    root, base = cache / "raw", cache / "asia"
    extra = base / "extra"
    history, minutes, additional = prepare(cache, offline)
    rows, skipped = {}, []
    archive = {r["file"]: r for r in history}
    ff(rows, root, archive["gb_events.csv"])
    for year in range(2009, 2027):
        investing(rows, root, archive[f"calendar-{year}.csv"], skipped)
    for pin in additional:
        kind, path = pin["kind"], extra / pin["file"]
        if kind == "ff_quark":
            ff_recent(rows, path, pin)
        if kind in {"te", "teindia"}:
            te(rows, path, pin)
        if kind == "fmp":
            for i, r in enumerate(json.loads(path.read_bytes())):
                if (r["country"], r["event"]) == ("TH", "Interest Rate Decision"):
                    check(r["currency"] == "THB" and r["unit"] == "%", "Thai rate unit")
                    t = iso(datetime.fromisoformat(r["date"]).replace(tzinfo=UTC))
                    insert(rows, archive_row("TH_BOT", t, f'{r["actual"]}%', f'{r["estimate"]}%',
                                             pin, f"index={i}", clock="FMP_UTC"))
    for pin in additional:
        if pin["kind"] == "fj":
            fj(rows, extra / pin["file"], pin)
    docs = decision_documents(base / "minutes", minutes)
    pins = {r["file"]: r for r in additional}
    name = "cbtone-documents.parquet"
    banks(rows, docs, {r["file"]: r for r in minutes}, extra / name, pins[name])
    for pin in additional:
        fn = {"MOSPI": mospi, "RBI": rbi, "BPS": bps}.get(pin["kind"])
        if fn:
            fn(rows, extra / pin["file"], pin)
    china(rows, extra, pins)
    supplements(rows, extra, pins, skipped)
    validate(rows)
    write_csv(base / "exclusions.csv", skipped)
    return sorted(rows.values(), key=lambda r: (r["release_local_date"], r["event"]))


def validate(rows):
    have = {e for e, _ in rows}
    check(have == set(FOREX_FACTORY.values()) | {e for m in INVESTING.values() for e in m.values()},
          "Missing event family")
    for key, r in rows.items():
        event, day = key
        check(r["actual"] and Decimal(r["actual"]).is_finite(), f"Invalid actual {key}")
        check(r["commit_utc"] <= STOP, f"Late revision {key}")
        if event in BANKS:
            check(0 <= Decimal(r["actual"]) <= 10, f"Rate units {key}")
        t, q = r["release_utc"], r["consensus"]
        if t:
            check(START <= t <= STOP, f"Release date {key}")
        if q:
            check(t and t <= r["capture_utc"] <= r["commit_utc"], f"Archive timing {key}")
            check(not r["unscheduled"] and key not in BREAKS, f"Unusable consensus {key}")
    for e, days in SPECIAL.items():
        for day in days:
            check(rows[e, day]["unscheduled"], f"Unmarked emergency meeting {e} {day}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    records = build(args.cache, args.offline)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    write_csv(args.out, records)
    print(f'{len(records)} Asia releases, {sum(bool(r["consensus"]) for r in records)} archive quotes')
    print(Counter(r["clock_basis"] for r in records))
