"""Extract scheduled dates, never realized dates, from C03's contemporaneous calendars."""
from datetime import UTC, datetime, timedelta
import csv
from hashlib import sha256
from io import StringIO, BytesIO
import json
from pathlib import Path
import re
import runpy
import xml.etree.ElementTree as ET
from zipfile import ZipFile

PINS = {
    "prerelease.py": "99f74386d8a73a69b11c91cd93ce0d2cfd17ccae67fb0f586993fb717a458ce2",
    "pre_pins.csv": "4cb33eb6d4db5fb314712fd72597f35b2e206becb7aa52517e4c37b3159154ab",
    "pre_titles.csv": "31cb96999ad7bd521cb0566aff316df0ca472940156e0e88199f4c74cc96ab45",
    "calendar_schedule.csv": "0fdaf92b0c268485cd5dfa60d8d27eb619ee3c5e11ace09381444171dcff8672",
    "flash_notices.csv": "4affd7448c8fb4fffbef43c87e39be1f51104a2680e64e587177c01035ebffd8",
    "published_polls.csv": "9c61d32b7d072959fa9567be437132a9d06be427d17ff7da0bc428758baaf2e2",
}
DATA = dict(CPI="CPI", CORE_CPI="CPI", CPI_M="CPI", CPI_Q="CPI", TOKYO_CPI="Tokyo CPI",
            SERVICES="CPI", HICP="HICP", CORE_PCE="PCE", PAY="wages", NFP="payrolls",
            EMP="jobs", UNEMP="jobs")
# Only explicit head-of-bank roles, not ordinary governors or designated successors.
SPEECH = re.compile(r"^(?:Fed Chair(?:man)?|ECB President|SNB Chair(?:man)?|"
                    r"(?:BoE|BoJ|RBA|BoC|RBNZ)(?:'s)? Gov(?:ernor)?) \w+ (?:Speaks|Speech|Testifies)$", re.I)
FF = {
    ("CN", "1-y Loan Prime Rate"): "LPR", ("CN", "Loan Prime Rate 1Y"): "LPR",
    ("US", "Advance GDP q/q"): "GDP", ("US", "JOLTS Job Openings"): "JOLTS",
    ("GB", "Average Earnings Index 3m/y"): "wages", ("GB", "Prelim GDP q/q"): "GDP",
    ("AU", "Wage Price Index q/q"): "wages", ("AU", "GDP q/q"): "GDP",
    ("CA", "GDP m/m"): "GDP", ("NZ", "GDP q/q"): "GDP",
    ("JP", "Prelim GDP q/q"): "GDP", ("CN", "GDP q/y"): "GDP", ("EA", "Flash GDP q/q"): "GDP",
    ("JP", "Average Cash Earnings y/y"): "wages", ("JP", "Unemployment Rate"): "jobs",
    ("NZ", "Labor Cost Index q/q"): "wages", ("CN", "Unemployment Rate"): "jobs",
    ("CH", "CPI m/m"): "CPI", ("CH", "Unemployment Rate"): "jobs", ("CH", "GDP q/q"): "GDP",
    ("GB", "GDP m/m"): "GDP", ("CA", "Unemployment Rate"): "jobs",
}
INVESTING = {
    ("TW", "Interest Rate"): "",
    ("TW", "CPI (YoY)"): "CPI", ("NO", "CPI (YoY)"): "CPI", ("CH", "CPI (YoY)"): "CPI",
    ("SE", "CPIF (CPI at constant interest rates) (YoY)"): "CPIF",
    ("CH", "Unemployment Rate s.a."): "jobs", ("NO", "Unemployment Rate"): "jobs",
    ("SE", "Unemployment Rate"): "jobs", ("TW", "Unemployment Rate"): "jobs",
    ("CN", "Chinese Unemployment Rate"): "jobs", ("JP", "Unemployment Rate"): "jobs",
    ("GB", "GDP (MoM)"): "GDP", ("CA", "GDP (MoM)"): "GDP",
    ("AU", "Wage Price Index (QoQ)"): "wages", ("NZ", "Labor Cost Index (QoQ)"): "wages",
    ("US", "JOLTS Job Openings"): "JOLTS",
}
TRADING_ECONOMICS = {
    ("CN", "loan prime rate 1y"): "LPR",
    ("CH", "inflation rate yoy"): "CPI", ("CH", "unemployment rate"): "jobs",
    ("CH", "gdp growth rate qoq flash"): "GDP", ("CN", "unemployment rate"): "jobs",
    ("JP", "unemployment rate"): "jobs", ("JP", "average cash earnings yoy"): "wages",
    ("KR", "unemployment rate"): "jobs", ("KR", "gdp growth rate qoq adv"): "GDP",
    ("US", "jolts job openings"): "JOLTS", ("US", "gdp growth rate qoq adv"): "GDP",
    ("NZ", "labour costs index qoq"): "wages", ("GB", "gdp mom"): "GDP",
    ("CA", "gdp mom"): "GDP", ("AU", "wage price index qoq"): "wages",
}
EXTRAS = {"ff": FF, "investing": INVESTING, "tradingeconomics": TRADING_ECONOMICS}
SOURCE = {
    "te_xlsx": "tradingeconomics", "te": "tradingeconomics", "te_india": "tradingeconomics",
    "myfxbook": "tradingeconomics", "inv_pre": "investing", "wscn": "wallstreetcn",
    "fx678": "fx678", "tv_json": "tradingeconomics",
}


def _supported(code):
    """A country page can supply a negative only for kinds recognized in that feed."""
    support = {}
    for family, table in code["KEYS"].items():
        kinds = set()
        for event in table.values():
            cc, key = event.split("_", 1)
            if event in code["BANKS"]:
                kinds.add((cc, "meeting"))
            elif key in DATA:
                kinds.add((cc, "data"))
        for (cc, _), label in EXTRAS.get(family, {}).items():
            kinds.add((cc, "meeting" if label in {"", "LPR"} else "data"))
        support[family] = kinds
    return support


def checked(path, expected):
    raw = Path(path).read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError(f"Different calendar input: {path}")
    return raw


def _extras(raw, family, code):
    """Major speeches and a few additional release names, without needing a forecast field."""
    if family in {"ff_xml", "ff_monthly"}:
        monthly = family == "ff_monthly"
        for x in ET.fromstring(raw).findall(".//event"):
            if x.findtext("actual"):
                continue
            when = x.findtext("date", "") + " " + x.findtext("time", "").replace(" ", "")
            if not re.fullmatch(r"\d{2}-\d{2}-\d{4} \d{1,2}:\d{2}[aApP][Mm]", when):
                continue
            day = datetime.strptime(when, ("%d-%m" if monthly else "%m-%d") + "-%Y %I:%M%p")
            yield x.findtext("currency" if monthly else "country"), x.findtext("title", ""), day.replace(
                tzinfo=code["NEW_YORK"] if monthly else UTC)
    elif family == "ff_ics":
        for ev in code["ics"](raw):
            if "DTSTART" in ev and not re.search(r"\\nActual:\s*[^\\\s]", ev.get("DESCRIPTION", "")):
                yield (ev.get("DESCRIPTION", "")[:3], ev.get("SUMMARY", ""),
                       datetime.strptime(ev["DTSTART"], "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC))
    elif family == "inv_pre":
        for ev in csv.DictReader(StringIO(raw.decode("utf-8-sig"))):
            if ev.get("Actual") != "" or not re.fullmatch(r"\d{1,2}:\d{2}", ev["Time"]):
                continue
            day = datetime.strptime(ev["Date"] + " " + ev["Time"], "%Y-%m-%d %H:%M")
            yield ev.get("Cur.", ev.get("Currency")), ev["Event"], day.replace(tzinfo=code["UTC8"])
    elif family in {"ff_json", "ff_tv", "qff", "rv", "myfxbook", "ff_ny", "te"}:
        doc = json.loads(raw)
        for ev in doc.get("events", []) if isinstance(doc, dict) else doc:
            if ev.get("actual") not in {"", None}:
                continue
            name = ev.get("title") or ev.get("name") or ev.get("event") or ""
            if family == "rv":
                if ev.get("leaked") is False:
                    yield ev["currency"], name, datetime.fromtimestamp(int(ev["dateline"]), UTC)
            elif family in {"qff", "myfxbook"}:
                if ev.get("timezone") == "UTC" and ev.get("datetime"):
                    yield ev["country"], name, code["at_utc"](ev["datetime"])
            elif family == "ff_ny":
                yield ev["country"], name, datetime.fromisoformat(ev["timestamp"]).replace(tzinfo=code["NEW_YORK"])
            elif family == "te":
                if re.fullmatch(r"\d{1,2}:\d{2} [AP]M", ev["time"]):
                    day = datetime.strptime(ev["date"] + " " + ev["time"], "%Y-%m-%d %I:%M %p")
                    yield ev["iso"], name, day.replace(tzinfo=UTC)
            elif isinstance(ev.get("date"), str):
                yield ev["country"], name, code["at_utc"](ev["date"])


def _workbook(raw, pin, commit):
    """C03 Trading Economics clocks. Resolve only new rows in the dated prefix."""
    from datetime import timezone
    zone = timezone(timedelta(minutes=-300 if "/EST_" in pin["url"] else 330))
    with ZipFile(BytesIO(raw)) as archive:
        info = ET.fromstring(archive.read("docProps/core.xml"))
        created = datetime.fromisoformat(info.findtext("{*}created"))
        updated = datetime.fromisoformat(info.findtext("{*}modified"))
        if not created <= updated <= commit:
            return
        xml = archive.read("xl/worksheets/sheet1.xml")
    dates = list(re.finditer(rb"<t>([A-Za-z]+ [A-Za-z]+ [0-9]+ 2025)</t>", xml))
    for i, match in enumerate(dates):
        day = datetime.strptime(match[1].decode(), "%A %B %d %Y").date()
        if not 0 <= (day - commit.date()).days <= 16:
            continue
        end = dates[i+1].start() if i+1 < len(dates) else len(xml)
        # A missing day header can put a second day's rows in the first
        # block. Stop there rather than attributing an undated entry to
        # the previous day or inferring a date from the eventual release.
        previous = None
        for record in re.finditer(rb"<row [^>]*>.*?</row>", xml[match.end():end], re.DOTALL):
            row = {c.get("r")[0]: "".join(c.itertext()) for c in ET.fromstring(record.group())}
            if not row.get("B") or not row.get("C") or not re.fullmatch(r"\d{1,2}:\d{2} [AP]M", row.get("A", "")):
                continue
            stamp = datetime.combine(day, datetime.strptime(row["A"], "%I:%M %p").time(), tzinfo=zone)
            if previous is not None and stamp < previous:
                break
            previous = stamp
            if not row.get("D"):
                yield row["B"], row["C"], stamp


def _classify(code, kind, cc, asset, title, when):
    family = SOURCE.get(kind, "ff")
    if SPEECH.fullmatch(title):
        return "speech"
    tag = ""
    if family == "tradingeconomics" and kind != "myfxbook":
        suffix = code["SUFFIX"].search(title)
        if suffix:
            tag, title = suffix[1], title[:suffix.start()].strip()
    elif family == "investing" or kind == "myfxbook":
        suffix = re.search(r"\s+\(([A-Za-z]{3}|Q[1-4])\)$", title.strip())
        if suffix:
            tag, title = suffix[1], title.strip()[:suffix.start()].strip()
    if family == "tradingeconomics":
        title = title.lower()
    key = (cc if family == "tradingeconomics" else asset, title)
    name = code["KEYS"][family].get(key)
    if name and not code["valid_period"](name, when, tag):
        return None
    if cc == "EA":
        # EUR can also denote national releases. Investing's CPI title
        # occurs both at flash and later on the final publication date.
        local = when.astimezone(code["MARKET_CLOCKS"][cc])
        if kind == "myfxbook" and name != "EA_ECB":
            return None
        if name == "EA_HICP" and 7 < local.day < 25:
            return None
    if name in code["BANKS"]:
        return ""
    return DATA.get(name[3:]) if name else EXTRAS[family].get((cc, title))


def _dated(code, pin, cache):
    """Use pre-committed revision time for every row, even when a file clock is earlier."""
    kind = pin["kind"]
    raw = checked(cache / pin["sha256"], pin["sha256"])
    side = pin["sidecar_sha256"]
    commit = code["at_utc"](pin["commit_utc"])
    created = code["at_utc"](pin["repo_created_utc"])
    if created > commit:
        return
    sidecar = checked(cache / side, side) if side else None
    quoted = () if kind == "te_xlsx" else code["observations"](pin, raw, sidecar)
    for record, stamp, _ in quoted:
        event, when, _, _, _, _, tag = record
        if not (created <= stamp and stamp.replace(microsecond=0) <= commit and code["valid_period"](event, when, tag)):
            continue
        cc, name = event.split("_", 1)
        label = "" if event in code["BANKS"] else DATA.get(name)
        yield cc, label, when
    rows = _workbook(raw, pin, commit) if kind == "te_xlsx" else _extras(raw, kind, code)
    for asset, title, when in rows:
        cc = code["CCY"].get(asset, asset)
        if cc not in code["MARKET_CLOCKS"]:
            continue
        # Announcement dates are sometimes published before a survey field.
        yield cc, _classify(code, kind, cc, asset, title.strip(), when), when


def c03(add, monitor, c03, cache):
    """Use dated schedules from C03 before joining any observations or outcomes."""
    for file, digest in PINS.items():
        checked(c03 / file, digest)
    code = runpy.run_path(str(c03 / "prerelease.py"))
    support = _supported(code)
    for line, pin in enumerate(code["read"](c03 / "pre_pins.csv"), 2):
        commit = code["at_utc"](pin["commit_utc"])
        first = commit.date() + timedelta(days=1)
        last = {}
        for cc, label, when in _dated(code, pin, cache):
            local = when.astimezone(code["MARKET_CLOCKS"][cc])
            day = local.date()
            if not (commit < when and first < day <= first + timedelta(days=45)):
                continue
            # Discard implausible local dates and clocks in the source
            # itself. Some workbook headers are missing and some iCalendar
            # feeds carry timezone shifts. China publishes CPI on weekends.
            if label != "speech" and (not 7 <= local.hour < 21 or
                                      (cc != "CN" and day.weekday() >= 5)):
                continue
            if cc == "US" and label != "speech" and (day.month, day.day) in {(1, 1), (7, 4), (12, 25)}:
                continue
            # A very early NZ release can fall before the prior New York
            # close. Keep it out of that day's forward set.
            ny = when.astimezone(code["NEW_YORK"])
            if (ny.hour, ny.minute) <= (17, 0) and ny.date() < day:
                day = ny.date()
            if first >= day:
                continue
            last[cc] = max(day, last.get(cc, day))
            if label is None or (label == "" and cc in {"AU", "CA", "US"}):
                continue
            kind = "meeting" if label in {"", "speech", "LPR"} else "data"
            add(cc, kind, first.isoformat(), day.isoformat(), label, f"pin:{line}", stamped=pin["commit_utc"])
        # Limit negative controls to fresh, future-bearing country pages.
        # Never infer availability from a later snapshot or a realized date.
        for cc, end in last.items():
            for kind in ("meeting", "data"):
                if kind == "meeting" and cc in {"AU", "CA", "US"}:
                    continue
                if (cc, kind) not in support[SOURCE.get(pin["kind"], "ff")]:
                    continue
                if (pin["kind"] == "myfxbook" and cc == "EA" and kind == "data") or pin["kind"] == "tv_json":
                    continue
                stop = min(end-timedelta(days=1), first+timedelta(days=6))
                monitor(cc, kind, first.isoformat(), stop.isoformat())
    # Eurostat sometimes gives several future flash dates in an earlier
    # publication. No release or retrospective footnote qualifies.
    for line, row in enumerate(code["read"](c03 / "flash_notices.csv"), 2):
        if row["basis"] == "published_schedule":
            first = datetime.fromisoformat(row["notice_date"]).date() + timedelta(days=1)
            add("EA", "data", first.isoformat(), row["release_date"], "HICP", f"flash:{line}")
    # Only explicit dated calendar notices reviewed in the C03 source locators.
    notices = {2, 4, 8, 24, 34, 37, 39, 40, 41, 43, 44, 48, 70, 72, 102, 103,
               147, 149, 150, 153, 168, 173, 174, 176, 177, 179, 184}
    for line, row in enumerate(code["read"](c03 / "published_polls.csv"), 2):
        if line in notices:
            cc, key = row["event"].split("_", 1)
            first = datetime.fromisoformat(row["published_day"]).date() + timedelta(days=1)
            kind = "meeting" if row["event"] in code["BANKS"] else "data"
            add(cc, kind, first.isoformat(), row["local_date"], DATA.get(key, ""), f"poll:{line}")
    for line, row in enumerate(code["read"](c03 / "calendar_schedule.csv"), 2):
        cc, key = row["event"].split("_", 1)
        if row["local_date"] <= "2026-12-16" or row["status"] == "provisional":
            continue
        if key in DATA or row["event"] in code["BANKS"]:
            add(cc, "data" if key in DATA else "meeting", "2026-12-16",
                row["local_date"], DATA.get(key, ""), f"forward:{line}")
