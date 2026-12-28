"""C02-style public calendar snapshots. Extract surveys only, before joining to the release clock.

Run with --cache DIRECTORY --out pre.csv [--offline]. Raw bytes are verified against
pre_pins.csv. Neither actual releases nor prices are used to select this archive.
"""
from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path
import re
from urllib.request import HTTPRedirectHandler, Request, build_opener
import xml.etree.ElementTree as ET
from zipfile import ZipFile
from zoneinfo import ZoneInfo

BASE = Path(__file__).resolve().parent
UTC = timezone.utc
UTC8 = timezone(timedelta(hours=8))
NEW_YORK = ZoneInfo("America/New_York")
MONTHS = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()
SUFFIX = re.compile(r"(JAN-FEB|JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC|Q[1-4])$", re.I)
JOBS = {"US_NFP", "CA_EMP", "AU_EMP"}
INDEXES = {"CN_PMI", "US_ISM"}
CUTOFF = datetime(2026, 12, 14, 23, 51, 24, tzinfo=UTC)
BANKS = set("US_FED EA_ECB GB_BOE JP_BOJ AU_RBA NZ_RBNZ CA_BOC CH_SNB NO_NORGES "
            "SE_RIKS KR_BOK IN_RBI ID_BI PH_BSP TH_BOT".split())
MARKET_CLOCKS = {market: ZoneInfo(zone) for market, zone in {
    "US": "America/New_York", "CA": "America/Toronto", "EA": "Europe/Paris",
    "GB": "Europe/London", "JP": "Asia/Tokyo", "AU": "Australia/Sydney",
    "NZ": "Pacific/Auckland", "KR": "Asia/Seoul", "CN": "Asia/Shanghai",
    "IN": "Asia/Kolkata", "ID": "Asia/Jakarta", "PH": "Asia/Manila",
    "TH": "Asia/Bangkok", "TW": "Asia/Taipei", "CH": "Europe/Zurich",
    "NO": "Europe/Oslo", "SE": "Europe/Stockholm"}.items()}
OUT = ("event release_utc consensus capture_utc commit_utc repo_created_utc source locator "
       "clock_basis kind title raw_consensus actual_field period sha256").split()


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def build_keys():
    mappings = defaultdict(dict)
    for row in read(BASE / "pre_titles.csv"):
        for family in ("ff", "investing", "tradingeconomics", "wallstreetcn", "fx678"):
            code = {"ff": row["ccy"], "investing": row["ccy"],
                    "tradingeconomics": row["event"][:2]}.get(family, "")
            for name in filter(None, row[family].split("|")):
                key = (code, name)
                if key in mappings[family]:
                    raise ValueError(f"Ambiguous {family} key {key}")
                mappings[family][key] = row["event"]
    return mappings


KEYS = build_keys()
CCY = {r["ccy"]: r["event"][:2] for r in read(BASE / "pre_titles.csv")}


def at_utc(value):
    t = datetime.fromisoformat(value)
    if t.tzinfo is None:
        raise ValueError("Missing offset")
    return t.astimezone(UTC)


def iso(t):
    return t.astimezone(UTC).isoformat().replace("+00:00", "Z")


def parse(raw, event, kind):
    """Reject unknown units, comparisons, intervals and nonnumeric forecasts."""
    x = str(raw).strip().replace("−", "-")
    matched = re.fullmatch(r"(\$?)([+\-]?(?:\d+(?:\.\d*)?|\.\d+))(%|K|B|万人|亿美元)?", x)
    if not matched:
        return
    currency, value, unit = matched.groups()
    value = Decimal(value)
    if currency and event != "CN_TRADE":
        return
    if event in JOBS:
        if unit == "万人" or (kind == "fx678" and unit is None):
            value *= 10
        elif unit != "K":
            return
    elif event == "CN_TRADE":
        if unit == "亿美元":
            value /= 10
        elif unit != "B":
            return
    elif event in INDEXES:
        if unit is not None:
            return
    elif unit != "%":
        # Myfxbook sometimes omits the percent symbol on regular-pay snapshots (C02).
        if unit is not None or not (kind == "fx678" or (kind == "myfxbook" and event == "GB_PAY")):
            return
    return format(value, "f")


def ics(raw):
    """Unfold iCalendar rows, excluding any nested reminder's description."""
    txt = re.sub(r"\r?\n[ \t]", "", raw.decode("utf-8-sig")).replace("\r", "")
    for block in txt.split("BEGIN:VEVENT\n")[1:]:
        body = block.split("END:VEVENT", 1)[0].split("BEGIN:VALARM", 1)[0]
        yield dict(x.split(":", 1) for x in body.splitlines() if ":" in x)


def xml_rows(raw, kind):
    is_monthly = kind == "ff_monthly"
    tree = ET.fromstring(raw)
    for n, x in enumerate(tree.findall(".//event"), 1):
        title = x.findtext("title", "")
        key = (x.findtext("currency" if is_monthly else "country"), title)
        event = KEYS["ff"].get(key)
        if not event or x.findtext("actual"):
            continue
        date = x.findtext("date", "")
        time = x.findtext("time", "").replace(" ", "")
        if not re.fullmatch(r"\d{2}-\d{2}-\d{4} \d{1,2}:\d{2}[aApP][Mm]", date+" "+time):
            continue
        pattern = "%d-%m-%Y" if is_monthly else "%m-%d-%Y"
        when = datetime.strptime(date+" "+time, pattern+" %I:%M%p")
        zone = NEW_YORK if is_monthly else UTC
        yield (event, when.replace(tzinfo=zone), x.findtext("forecast"), title, f"event {n}",
               "blank" if "actual" in [v.tag for v in x] else "absent", "")


def string_rows(raw, kind):
    if kind == "ff_ics":
        for e in ics(raw):
            title = e.get("SUMMARY")
            parts = e.get("DESCRIPTION", "").split("\\n")
            if not title or not re.fullmatch(r"\w{3}\s+.*?" + re.escape(title), parts[0]):
                continue
            fields = dict(x.split(":", 1) for x in parts[1:] if ":" in x)
            event = KEYS["ff"].get((parts[0][:3], title))
            if not event or "DTSTART" not in e or fields.get("Actual", "").strip():
                continue
            when = datetime.strptime(e["DTSTART"], "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
            yield event, when, fields.get("Forecast"), title, e["UID"], "blank" if "Actual" in fields else "absent", ""
    elif kind == "inv_pre":
        for n, r in enumerate(csv.DictReader(StringIO(raw.decode("utf-8-sig"))), 2):
            if r.get("Actual") != "" or not r.get("Forecast"):
                continue
            title = r["Event"].strip()
            tag = re.search(r"\s+\(([A-Za-z]{3}|Q[1-4])\)$", title)
            key = r.get("Cur.", r.get("Currency")), title[:tag.start()] if tag else title
            event = KEYS["investing"].get(key)
            if not event or not re.fullmatch(r"\d{1,2}:\d{2}", r["Time"]):
                continue
            local = datetime.strptime(r["Date"]+" "+r["Time"], "%Y-%m-%d %H:%M")
            when = local.replace(tzinfo=UTC8)
            # The Investing title is also used for the final euro-area release.
            if event == "EA_HICP" and 7 < local.day < 24:
                continue
            yield event, when, r["Forecast"], title, f"record {n}", "blank", tag[1] if tag else ""
    else:
        raise ValueError(kind)


def table_rows(raw, kind):
    """JSON calendars. A consensus column takes priority over vendor house estimates."""
    data = json.loads(raw)
    rows = data["data"] if kind == "tv_json" else data.get("events", []) if isinstance(data, dict) else data
    for i, r in enumerate(rows):
        if r.get("actual") not in ("", None):
            continue
        value = r.get("consensus") if kind in {"te", "myfxbook", "qff"} else r.get("forecast")
        if value in ("", None):
            continue
        locator = r.get("id", f"[{i}]")
        title = r.get("title") or r.get("name") or r.get("event")
        period = ""
        if kind == "tv_json":
            if (r.get("country"), r.get("currency"), r.get("ticker"), r.get("unit")) != (
                    "US", "USD", "ECONOMICS:USINTR", "%"):
                continue
            if r.get("actualRaw") is not None or r.get("forecastRaw") != value:
                continue
            event = KEYS["tradingeconomics"].get(("US", title.lower()))
            if event != "US_FED":
                continue
            value = str(value) + "%"
            t = at_utc(r["date"])
        elif kind == "te":
            match = SUFFIX.search(title)
            label = title[:match.start()].strip() if match else title
            period = match[1] if match else ""
            event = KEYS["tradingeconomics"].get((r["iso"], label.lower()))
            if not event or not re.fullmatch(r"\d{1,2}:\d{2} [AP]M", r["time"]):
                continue
            t = datetime.strptime(r["date"]+" "+r["time"], "%Y-%m-%d %I:%M %p").replace(tzinfo=UTC)
        elif kind in {"myfxbook", "qff"}:
            if r.get("timezone") != "UTC" or not r.get("datetime"):
                continue
            t = at_utc(r["datetime"])
            if kind == "myfxbook":
                match = re.search(r"\s+\(([A-Za-z]{3}|Q[1-4])\)$", title)
                label = title[:match.start()] if match else title
                period = match[1] if match else ""
                event = KEYS["tradingeconomics"].get((CCY.get(r["country"]), label.lower()))
                # EUR also covers national series. Only the named ECB rate is unambiguous.
                if r["country"] == "EUR" and event != "EA_ECB":
                    continue
            else:
                event = KEYS["ff"].get((r["country"], title))
        elif kind == "ff_tv":
            # FF rows omit src. TV rows have explicit UTC and a forecast field.
            if r.get("src") == "tv":
                label = title.lower()
                if r["country"] == "GBP" and label == "average earnings excluding bonus":
                    label = "average earnings excl. bonus (3mo/yr)"
                event = KEYS["tradingeconomics"].get((CCY.get(r["country"]), label))
                if r["country"] == "EUR" and event not in {"EA_ECB", "EA_HICP"}:
                    continue
            elif not r.get("src"):
                event = KEYS["ff"].get((r["country"], title))
            else:
                continue
            t = at_utc(r["date"])
        elif kind == "rv":
            if r.get("leaked") is not False:
                continue
            event = KEYS["ff"].get((r["currency"], title))
            t = datetime.fromtimestamp(int(r["dateline"]), tz=UTC)
        elif kind == "ff_ny":
            event = KEYS["ff"].get((r["country"], title))
            wall = datetime.fromisoformat(r["timestamp"])
            if (wall.year, wall.month) != (2026, 1) or wall.tzinfo:
                continue
            t = wall.replace(tzinfo=NEW_YORK)
        elif kind == "ff_json":
            event = KEYS["ff"].get((r["country"], title))
            t = at_utc(r["date"])
        else:
            raise ValueError(kind)
        if event:
            yield event, t, value, title, locator, "absent" if r.get("actual") is None else "blank", period


def te_book(raw, url, stamp):
    zone = timezone(timedelta(minutes=-300 if "/EST_" in url else 330))
    with ZipFile(BytesIO(raw)) as archive:
        xml = archive.read("xl/worksheets/sheet1.xml")
    # Skip the workbook's long backfile before parsing the forecast cells.
    header = ET.fromstring(re.search(rb"<row [^>]*>.*?</row>", xml, re.DOTALL).group())
    names = {c.get("r")[0]: "".join(c.itertext()) for c in header}
    if [names.get(k) for k in "DFG"] != ["ACTUAL", "CONSENSUS", "FORECAST"]:
        raise ValueError("Unexpected Trading Economics headers")
    dates = list(re.finditer(rb"<t>([A-Za-z]+ [A-Za-z]+ [0-9]+ 2025)</t>", xml))
    for i, match in enumerate(dates):
        day = datetime.strptime(match[1].decode(), "%A %B %d %Y").date()
        if abs((day-stamp.date()).days) > 8:
            continue
        end = dates[i+1].start() if i+1 < len(dates) else len(xml)
        for record in re.finditer(rb"<row [^>]*>.*?</row>", xml[match.end():end], re.DOTALL):
            if not re.search(rb'<c r="F\d+"[^>]*><is>', record.group()):
                continue
            rec = ET.fromstring(record.group())
            row = {c.get("r")[0]: "".join(c.itertext()) for c in rec}
            if not row.get("B") or not row.get("F") or row.get("D"):
                continue
            title = row["C"]
            match = SUFFIX.search(title)
            label = title[:match.start()].strip() if match else title
            period = match[1] if match else ""
            event = KEYS["tradingeconomics"].get((row["B"], label.lower()))
            if not event or not re.fullmatch(r"\d{1,2}:\d{2} [AP]M", row["A"]):
                continue
            t = datetime.combine(day, datetime.strptime(row["A"], "%I:%M %p").time(), tzinfo=zone)
            yield event, t, row["F"], title, "Sheet1!F"+rec.get("r"), "blank", period


def chinese_rows(raw, kind, commit):
    for x in ics(raw):
        parts = x.get("DESCRIPTION", "").split("\\n")
        if kind == "wscn":
            if len(parts) < 4 or not parts[2].endswith("今值: --") or "预期: " not in parts[3]:
                continue
            title = parts[0].split("事件: ", 1)[-1]
            value = parts[3].split("预期: ")[-1]
            label = re.sub(r"[一二三四]季度", "季度", re.sub(r"\d+月", "", title))
            event = KEYS["wallstreetcn"].get(("", label))
            if event and "DTSTART" in x and "DTSTAMP" in x:
                when = datetime.strptime(x["DTSTART"], "%Y%m%dT%H%M%S").replace(tzinfo=UTC8)
                stamp = datetime.strptime(x["DTSTAMP"], "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
                period = re.search(r"(\d+)月", title)
                yield ((event, when, value, title, x["UID"], "blank", period[1] if period else ""),
                       stamp, "DTSTAMP")
        else:
            start = x.get("DTSTART;TZID=Asia/Shanghai")
            if not start:
                continue
            for n, line in enumerate(parts):
                m = re.fullmatch(r"(?:(?:--\s*)(.+?): )?前值: .*? \| 预测: ([^ |]+) \| 公布: -", line)
                if not m or m[2] == "-":
                    continue
                title = m[1] or x.get("SUMMARY", "")
                label = re.sub(r"(?:[📊★\s]|\d+月)", "", title)
                event = KEYS["fx678"].get(("", label))
                if event:
                    when = datetime.strptime(start, "%Y%m%dT%H%M%S").replace(tzinfo=UTC8)
                    period = re.search(r"(\d+)月", title)
                    yield ((event, when, m[2], title, f'{x["UID"]}/{n}', "blank", period[1] if period else ""),
                           commit, "git_commit")


def observations(pin, raw, sidecar=None):
    """Yield row, capture time and capture basis. Extraction never reads price data."""
    kind, url = pin["kind"], pin["url"]
    commit = at_utc(pin["commit_utc"])
    stamp, basis = commit, "git_commit"
    if kind in {"wscn", "fx678"}:
        yield from chinese_rows(raw, kind, commit)
        return
    if kind == "te_india":
        data = json.loads(raw)
        if data.get("source") != "Trading Economics":
            raise ValueError("Unexpected India calendar")
        captured = at_utc(data["captured_at"])
        for r in data["events"]:
            title = r.get("event", "")
            event = KEYS["tradingeconomics"].get(("IN", title.lower()))
            if not event or not r.get("consensus") or r.get("actual") != "":
                continue
            if not r.get("updated_at") or not re.fullmatch(r"\d{1,2}:\d{2} [AP]M", r["time"]):
                continue
            when = datetime.strptime(r["date"]+" "+r["time"], "%Y-%m-%d %I:%M %p").replace(tzinfo=UTC)
            updated = at_utc(r["updated_at"])
            # This feed carries old rows forward, so use each row's clock.
            if updated <= captured < when and captured.replace(microsecond=0) <= commit:
                yield ((event, when, r["consensus"], title, r["id"], "blank", ""),
                       updated, "row_updated_at")
        return
    if kind == "te_xlsx":
        with ZipFile(BytesIO(raw)) as archive:
            info = ET.fromstring(archive.read("docProps/core.xml"))
        stamp, basis = at_utc(info.findtext("{*}modified")), "workbook_modified"
        if at_utc(info.findtext("{*}created")) > stamp:
            raise ValueError("Workbook creation postdates modification")
        rows = te_book(raw, url, stamp)
    elif kind in {"ff_xml", "ff_monthly"}:
        rows = xml_rows(raw, kind)
    elif kind in {"ff_ics", "inv_pre"}:
        rows = string_rows(raw, kind)
    else:
        if kind in {"myfxbook", "qff"}:
            data = json.loads(raw)
            if data.get("source_file") != url.rsplit("/", 1)[-1]:
                return
            stamp, basis = at_utc(data["updated_at"]), "updated_at"
        elif kind == "te":
            name = url.rsplit("/", 1)[-1]
            stamp = datetime.strptime(name[:15], "%Y-%m-%d_%H%M").replace(tzinfo=UTC8)
            basis = "PHT_filename"
        elif kind == "ff_json" and sidecar is not None:
            meta = json.loads(sidecar)
            if meta["sha256"] != sha256(raw).hexdigest():
                raise ValueError("Calendar sidecar mismatch")
            stamp, basis = at_utc(meta["checkedAt"]), "checked_at"
        rows = table_rows(raw, kind)
    for record in rows:
        yield record, stamp.astimezone(UTC), basis


def eligible(release, capture, commit, created):
    """C02 test. Commits have only one-second resolution."""
    return (created <= capture and capture.replace(microsecond=0) <= commit
            and release-timedelta(days=7) <= min(capture, commit)
            and max(capture, commit) < release)


def valid_period(event, t, tag):
    """Catch wrong-period and final releases. Keep the U.S. catch-up months."""
    local = t.astimezone(MARKET_CLOCKS[event[:2]])
    if event == "KR_EXPORTS" and local.day > 5:
        return False
    if not tag:
        return True
    code = tag.upper()
    if code == "JAN-FEB":
        return event == "CN_TRADE" and local.month == 3
    if code.startswith("Q"):
        quarter_lag = ((local.month - 1) // 3 + 1 - int(code[1])) % 4
        return ((event in {"AU_CPI_Q", "NZ_CPI", "NZ_UNEMP"} and quarter_lag == 1)
                or (event == "CH_SNB" and quarter_lag == 0))
    month = int(code) if code.isdigit() else MONTHS.index(code)+1 if code in MONTHS else 0
    if not 1 <= month <= 12:
        return False
    lag = (local.month - month) % 12
    if event in BANKS:
        return lag == 0
    if event in {"EA_HICP", "CN_PMI", "JP_TOKYO_CPI"}:
        return lag in {0, 1}
    if event in {"GB_PAY", "GB_UNEMP"}:
        return lag == 2
    if event in {"US_NFP", "US_RETAIL", "US_CORE_PCE"}:
        return lag in {1, 2, 3}
    if event == "AU_CPI_M":
        return lag in {1, 2}
    return lag == 1


def extract(pin, raw, sidecar=None):
    created, commit = at_utc(pin["repo_created_utc"]), at_utc(pin["commit_utc"])
    pool = defaultdict(list)
    if commit < created:
        return []
    for record, stamp, basis in observations(pin, raw, sidecar):
        event, when, value, title, locator, status, tag = record
        t = when.astimezone(UTC)
        if t > CUTOFF or not eligible(t, stamp, commit, created) or not valid_period(event, t, tag):
            continue
        number = parse(value, event, pin["kind"])
        if number is None:
            continue
        pool[event, t].append(dict(
            event=event, release_utc=iso(t), consensus=number, capture_utc=iso(stamp),
            commit_utc=iso(commit), repo_created_utc=iso(created), source=pin["url"],
            locator=str(locator), clock_basis=basis, kind=pin["kind"], title=title,
            raw_consensus=str(value).strip(), actual_field=status, period=tag, sha256=pin["sha256"]))
    # Conflicting or multi-period rows at the same timestamp are unsafe to join.
    return [rows[0] for rows in pool.values()
            if len({(Decimal(r["consensus"]), r["period"]) for r in rows}) == 1]


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Unexpected redirect from a pinned archive")


def load(cache, pin, offline):
    target = cache/"pre"/"raw"
    receipt = []

    def file(url, digest, existing=None):
        if not re.fullmatch(r"https://raw\.githubusercontent\.com/[^/]+/[^/]+/[0-9a-f]{40}/.+", url):
            raise ValueError(f"Unpinned source {url}")
        if not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError(f"Invalid digest {digest}")
        path = target / digest
        if existing and existing.is_file():
            raw = existing.read_bytes()
            how = "C02"
        elif path.is_file():
            raw = path.read_bytes()
            how = "cached"
        else:
            if offline:
                raise FileNotFoundError(path)
            req = Request(url, headers={"User-Agent": "C03-consensus-replay/1"})
            with build_opener(NoRedirect).open(req, timeout=60) as response:
                raw = response.read()
            how = "download"
        if sha256(raw).hexdigest() != digest:
            raise ValueError(f"Archive mismatch {url}")
        if how == "download":
            path.write_bytes(raw)
            path.with_suffix(".utc").write_text(iso(datetime.now(UTC)), encoding="ascii")
        receipt.append(dict(
            url=url, sha256=digest, mode=how,
            retrieved_utc=(path.with_suffix(".utc").read_text(encoding="ascii")
                           if path.with_suffix(".utc").is_file() else "")))
        return raw

    c02_name = pin["c02_file"]
    if c02_name and Path(c02_name).name != c02_name:
        raise ValueError("Invalid C02 filename")
    raw = file(pin["url"], pin["sha256"], cache/"raw"/c02_name if c02_name else None)
    side = None
    if pin["sidecar_sha256"]:
        url = pin["url"].rsplit("/", 1)[0]+"/meta/econ-calendar.json"
        side = file(url, pin["sidecar_sha256"], cache/"raw"/("meta-"+c02_name) if c02_name else None)
    return receipt, extract(pin, raw, side)


def run(cache, out, offline):
    pins = read(BASE/"pre_pins.csv")
    (cache/"pre"/"raw").mkdir(parents=True, exist_ok=True)
    quotes, sources = [], []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for receipt, observations_ in pool.map(lambda pin: load(cache, pin, offline), pins):
            quotes.extend(observations_)
            sources.extend(receipt)
    quotes.sort(key=lambda x: (x["event"], x["release_utc"], -at_utc(x["capture_utc"]).timestamp(), x["source"]))
    write(cache/"pre"/"sources.csv", sources, ["url", "sha256", "retrieved_utc", "mode"])
    write(out, quotes, OUT)
    print(f"Verified {len(pins)} pre-release files, {len(quotes)} dated surveys, "
          f"{len({(q['event'], q['release_utc']) for q in quotes})} distinct calendar clocks before matching.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    run(args.cache, args.out, args.offline)
