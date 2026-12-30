"""Contemporaneous calendar captures plus an isolated realized-date audit."""
from __future__ import annotations

import csv
import io
import re
import sys
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from schedule_core import BANK, DAY, ROOT, ZONES, cb_event, cpi_event, iso, local_date

sys.path.insert(0, str(ROOT.parents[1]))
from research.c14.calendar_markets import CCY, COUNTRY  # noqa: E402
from research.c14.calendar_snapshots import _extras, _workbook  # noqa: E402

NAMES = {**COUNTRY, "Euro area": "EU", "Hong Kong": "HK", "Germany": "DE"}
CODES = {**CCY, "EUR": "EU", "EA": "EU"}
UTC8 = timezone(timedelta(hours=8))
CLOCKS = {"NEW_YORK": ZoneInfo(ZONES["US"]), "UTC8": UTC8, "at_utc": datetime.fromisoformat}
OPEC = {"OPEC Meetings", "OPEC-JMMC Meetings"}


def classify(asset, title):
    cc = CODES.get(asset, asset)
    t = re.sub(r"\s*(?:\([A-Za-z]{3}\)|\([Qq]\d\)|JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|"
               r"SEP|OCT|NOV|DEC|Q\d)$", "", title.strip()).strip().lower()
    if title in OPEC:
        return "XX", "opec"
    if cc == "EU" and t in {"german cpi (yoy)", "german prelim cpi m/m"}:
        cc, t = "DE", "german cpi (yoy)"
    if cc not in ZONES or cc == "XX":
        return None
    if cc == "US" and t in ("non farm payrolls", "nonfarm payrolls", "non-farm employment change"):
        return cc, "payrolls"
    if cc == "US" and (t in ("natural gas storage", "natural gas storage change") or
                       t.startswith("eia natural gas stocks change")):
        return cc, "eia_gas"
    if cc == "CN" and t in ("1-y loan prime rate", "loan prime rate 1y"):
        return cc, "lpr"
    if cc in BANK and cc != "CN" and (
            re.fullmatch(r"(?:[a-z]+ )?interest rate decision", t) or
            (cc in ("MY", "TW") and t == "interest rate") or
            (cc == "SG" and t == "monetary policy statement")):
        return cc, cb_event(cc)
    if (t in ("cpi (yoy)", "inflation rate yoy", "national cpi (yoy)") or
            (cc == "DE" and t in ("inflation rate yoy prel", "german cpi (yoy)")) or
            (cc == "EU" and t == "inflation rate yoy flash") or
            (cc == "AU" and t == "quarterly inflation rate yoy") or
            (cc in ("AU", "CN", "US", "GB") and t == "cpi y/y") or
            (cc in ("CH", "CA", "US") and t == "cpi m/m")):
        return cc, cpi_event(cc)
    return None


def calendar_events(src, key, pin):
    family = pin["kind"]
    when = src.commit(key)
    body = src.body(key)
    if family == "te_xlsx":
        yield from _workbook(body, pin, when)
    elif family in ("ff_ics", "wscn"):
        for line in re.sub(r"\r?\n ", "", body.decode()).split("BEGIN:VEVENT")[1:]:
            title = re.search(r"SUMMARY:([^\r\n]*)", line)
            dt = re.search(r"DTSTART(?:;VALUE=DATE)?:(\d{8})", line)
            if not title or not dt:
                continue
            day = datetime.strptime(dt[1], "%Y%m%d").replace(tzinfo=CLOCKS["NEW_YORK"])
            if family == "wscn":
                if re.search("OPEC|欧佩克", title[1]) and "会议" in title[1] and "报告" not in title[1]:
                    yield "XX", "OPEC Meetings", day
            elif title[1] in OPEC or title[1] in ("German Prelim CPI m/m", "Natural Gas Storage"):
                asset = "EUR" if "German" in title[1] else "USD"
                yield asset, title[1], day
    elif family == "ff_monthly":
        for x in ET.fromstring(body).findall(".//event"):
            if not x.findtext("actual") and re.fullmatch(r"[0-9]{2}-[0-9]{2}-[0-9]{4}", x.findtext("date", "")):
                stamp = datetime.strptime(x.findtext("date"), "%d-%m-%Y")
                yield x.findtext("currency"), x.findtext("title"), stamp.replace(
                    tzinfo=CLOCKS["NEW_YORK"])
    else:
        yield from _extras(body, family, CLOCKS)


def time_and_place(asset, title, stamp, family):
    pair = classify(asset, title)
    if not pair:
        return None
    cc, event = pair
    if family == "myfxbook" and cc == "EU" and event == "local_cpi":
        return None  # currency alone does not identify the underlying member state
    local = stamp.astimezone(ZoneInfo(ZONES[cc]))
    day = local.date()
    if event == "local_cpi" and cc in ("DE", "EU") and 7 < day.day < 25:
        return None  # final reading of an earlier flash/preliminary estimate
    clock = local.strftime("%H:%M")
    if event == "opec" or family in ("ff_ics", "ff_monthly", "wscn") or (
            cc == "DE" and title == "German Prelim CPI m/m"):
        clock = None
    return cc, event, day, clock


def forward(src, book):
    snapshots = {i: pin for i, pin in enumerate(src.csv("c03_pins"), 2)}
    # C14 already defines the policy/release version history for the major
    # countries. Extend the local panel and add OPEC, Germany and storage.
    for key in sorted(src.keys("pin_"), key=src.commit):
        pin = snapshots[int(key[4:])]
        assert src.rows[key]["sha256"] == pin["sha256"] and pin["commit_utc"] == src.rows[key]["commit_utc"]
        assert not pin["repo_created_utc"] or datetime.fromisoformat(pin["repo_created_utc"]) <= src.commit(key)
        for asset, title, stamp in calendar_events(src, key, pin):
            if not src.commit(key) < stamp <= src.commit(key) + 45 * DAY:
                continue
            details = time_and_place(asset, title, stamp, pin["kind"])
            if details is None:
                continue
            cc, event, d, clock = details
            if event not in ("local_cpi", "local_cb", "opec", "eia_gas"):
                continue
            known = local_date(cc, src.commit(key))
            retired = None
            if event in ("local_cpi", "local_cb"):
                if event == "local_cb" and cc in ("CA", "IN"):
                    continue
                # Give an already-visible issuer or C14 listing priority. A
                # future conflict may only close an old publication spell
                # once the new date is public. Never backdate that correction.
                peers = [x for i in range(-7, 8)
                         if (x := book.forward.get((event, cc, d + i * DAY))) is not None]
                if any(x.known <= known and (not x.retired or x.retired > known + DAY) for x in peers):
                    continue
                retired = min((x.known + DAY for x in peers
                               if x.date != d and known < x.known < d), default=None)
            if event == "eia_gas":
                if d >= date(2026, 10, 1):
                    continue
                if d.weekday() != 3 and not clock:
                    continue  # an explicit exception must carry the alternate hour
                if d.weekday() == 3:
                    clock = "10:30"
            book.add(event, cc, d, key, known, retired, clock, span=7 if event == "eia_gas" else 14)

    for key in ("mfb_dec", "tv_7fa8831e", "tv_dec"):
        family = "myfxbook" if key == "mfb_dec" else "tv"
        for i, row in enumerate(src.json(key)["events"], 1):
            if row.get("actual") not in ("", None):
                continue
            if key == "mfb_dec" and not row["title"].startswith("EIA Natural Gas Stocks Change"):
                continue
            when = datetime.fromisoformat(row.get("datetime", row.get("date")))
            details = time_and_place(row["country"], row["title"], when, family)
            if details is None:
                continue
            cc, event, day, clock = details
            if day < date(2026, 12, 25):
                continue
            book.add(event, cc, day, f"{key}:{i}", local_date(cc, src.commit(key)), clock=clock, span=28)
    if ("local_cpi", "TH", date(2027, 1, 5)) in book.forward:
        book.retire("local_cpi", "TH", "2027-01-07", "2026-12-23")


def studies(src, book):
    """C12/C03 dated events. Deliberately use only classifications and timestamps."""
    for key in ("c12.csv", "c03.csv"):
        for i, row in enumerate(src.csv(key), 2):
            if key == "c12.csv" and row["kind"] != "decision":
                continue
            if key == "c03.csv" and row["unscheduled"] != "0":
                continue
            issuer, decision = row["event"].split("_", 1)
            cc = "EU" if issuer == "EA" else issuer
            if decision in ("CPI", "HICP", "CPI_Q", "CPI_M"):
                event = cpi_event(cc)
            elif decision == "NFP":
                event = "payrolls"
            elif decision in ("FED", "ECB", "BOE", "BOJ", "BOC", "RBA", "RBNZ", "SNB", "BI",
                              "RBI", "BOK", "NORGES", "BSP", "RIKS", "BOT"):
                event = cb_event(cc)
            else:
                continue
            when = datetime.fromisoformat(row["release_utc"]).astimezone(ZoneInfo(ZONES[cc]))
            official = row.get("release_local_date") or row["date"]
            if when.date() != iso(official):
                raise ValueError((key, i, when, official))
            book.add(event, cc, when.date(), f"{key}:{i}", clock=when.strftime("%H:%M"))


def archive(src, book):
    studies(src, book)
    book.add("lpr", "CN", "2019-08-20", "cn_pinned", clock="09:30")
    for code, suffix in (("NO", "norges"), ("SE", "riks")):
        key = f"fx1-policy-meetings-{suffix}.csv"
        for i, row in enumerate(src.csv(key), 2):
            if row["is_scheduled"] not in ("1", "True") or not row["date_announcement"]:
                continue
            t = datetime.fromisoformat(row["date_announcement"])
            if t.year < 2014:
                book.add("local_cb", code, t.date(), f"{key}:{i}", clock=t.strftime("%H:%M"))
    for code, suffix in (("IN", "rbi"), ("TH", "bot")):
        key = f"boes0-{suffix}_meeting_dates.csv"
        for i, row in enumerate(src.csv(key), 2):
            if row[f"{suffix}_meeting_date_indicator"] == "1" and row["date"] < "2011-01-01" and (
                    code == "IN" or row["bot_non_scheduled_meeting_indicator"] == "0"):
                book.add("local_cb", code, row["date"], f"{key}:{i}")
    for key in src.keys("calendar-"):
        for i, row in enumerate(src.csv(key), 2):
            if not row["Actual"] or not re.fullmatch(r"\d{1,2}:\d{2}", row["Time"]):
                continue
            if not classify(row["Cur."], row["Event"]):
                continue
            stamp = datetime.strptime(row["Date"] + " " + row["Time"], "%Y-%m-%d %H:%M")
            details = time_and_place(row["Cur."], row["Event"], stamp.replace(tzinfo=UTC8), "inv")
            if details:
                cc, event, day, clock = details
                if event == "local_cb" and (day.weekday() > 4 or day.day == 1):
                    continue  # generic monthly placeholders
                if event in ("local_cpi", "local_cb") and cc != "SE" and any(
                        (event, cc, day + n * DAY) in book.history for n in range(-4, 5)):
                    continue
                if event in ("local_cb", "local_cpi", "lpr", "payrolls", "us_cpi"):
                    book.add(event, cc, day, f"{key}:{i}", clock=clock)
    for i, row in enumerate(src.csv("opec2"), 2):
        if row["series"] in ("conference_meeting", "onomm", "jmmc", "voluntary_group") and row["event_date"]:
            book.add("opec", "XX", row["event_date"], f"opec2:{i}")
    for i, row in enumerate(csv.reader(io.StringIO(src.text("ff.csv"))), 1):
        stamp, asset, _, title = row[:4]
        if not row[4] and title not in OPEC:
            continue
        details = time_and_place(asset, title, datetime.fromisoformat(stamp), "ff")
        if details:
            cc, event, d, clock = details
            if event in ("opec", "eia_gas", "lpr", "local_cpi", "us_cpi", "payrolls"):
                if event == "eia_gas" and d.weekday() == 3:
                    clock = "10:30"
                book.add(event, cc, d, f"ff.csv:{i}", clock=clock)
    # The permitted codex-inputs branch was captured on 26 December. Its
    # realized rows can check dates, never backdate the live or historical signal.
    for key in ("input_us.csv", "input_nonus.csv"):
        for i, row in enumerate(src.csv(key), 2):
            if not row["actual"]:
                continue
            cc, title = row.get("country", "US"), row["title"]
            if title == "Interest Rate" and cc in ("CA", "GB", "JP"):
                title = "Interest Rate Decision"
            details = time_and_place(cc, title, datetime.fromisoformat(row["date"]), "tv")
            if details:
                cc, event, day, clock = details
                book.add(event, cc, day, f"{key}:{i}", clock=clock)
