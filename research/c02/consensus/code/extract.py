"""Read only the survey archives and the UK release calendar. No model or scoring logic."""
from __future__ import annotations

import argparse
import calendar
import csv
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from email.utils import parsedate_to_datetime
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import zipfile

from common import (FF, LONDON, MODEL, ROOT, csv_data, expect, iso, periods, read_csv, ref,
                    sha, unit, utc)
from downloads import snapshots

H, C, S, A, U, Q = MODEL
AWE_DATE = "Average Earnings Index 3m/y"  # event date only. Its total-pay forecast is never used.
INVESTING = {"CPI (YoY)": H, "Core CPI (YoY)": C, "Average Earnings ex Bonus": A,
             "Unemployment Rate": U, "Claimant Count Change": Q}
TE = {"inflation rate yoy": H, "core inflation rate yoy": C, "services inflation yoy": S,
      "unemployment rate": U, "average earnings excl. bonus (3mo/yr)": A, "claimant count change": Q}
WALL = {"CPI同比": H, "核心CPI同比": C, "三个月不包括红利的平均工资同比": A, "三个月ILO失业率": U}
TV = {"CPI YY": H, "Core CPI YY": C, "CPI Services YY": S, "Avg Earnings (Ex-Bonus)": A,
      "ILO Unemployment Rate": U}
WIRE = {"CPI YoY": H, "Core CPI YoY": C, "Services CPI YoY": S,
        "Average Earnings (Ex-Bonus)": A, "Unemployment Rate": U}
PROVIDER = {"rv": "rvbugs0 economic-calendar", "te_xlsx": "Trading Economics", "rellis": "MacroFXModel", "ff_ny": "Forex Factory",
            "ff_history": "Forex Factory", "ff_early": "Forex Factory", "ff_ics": "Forex Factory",
            "ff_json": "Forex Factory", "ff_xml": "Forex Factory", "inv_history": "Investing.com",
            "inv_pre": "Investing.com", "tradingview": "TradingView", "te": "Trading Economics",
            "wire": "FinancialJuice", "myfxbook": "Myfxbook", "wscn": "WallstreetCN",
            "gelonghui": "Gelonghui", "ft": "FT / Reuters"}
# The archive comparison has a constant vendor for four series. Other two use named gap fills.
ARCHIVE = {H: ("ff_history",), C: ("ff_history",), S: ("tradingview", "wire", "gelonghui", "ft"),
           A: ("inv_history", "tradingview", "wire", "rellis"), U: ("ff_history",), Q: ("ff_history",)}
PRE = {"rv", "ff_ics", "ff_ny", "te_xlsx", "ff_xml", "ff_json", "inv_pre", "te", "myfxbook", "wscn"}


def ff_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        for n, row in enumerate(csv.reader(f), 1):
            if row[1] == "GBP" and row[3] in {*FF, AWE_DATE}:
                yield n, row


def calendar_spine(folder):
    """Keep original event clocks. Cap delayed 07:02 vendor timestamps at 07:00 London."""
    times = {}
    for _, row in ff_rows(folder/"gb_events.csv"):
        event = utc(row[0])
        local = event.astimezone(LONDON)
        if (local.hour, local.minute) == (7, 2):
            event = event.replace(minute=0)
        k = A if row[3] == AWE_DATE else FF[row[3]]
        for target in ([H, S] if k == H else [k]):
            key = ref(target, event), target
            expect(key not in times, f"Duplicate event {key}")
            times[key] = event
    return {key: times[key] for key in periods()}


def parse_number(field, target, suffix=True):
    raw = str(field).strip().replace("−", "-")
    suffix_str = unit(target).upper() if suffix else ""
    m = re.fullmatch(r"([+\-]?(?:\d+(?:\.\d*)?|\.\d+))" + suffix_str, raw)
    expect(m is not None, f"Unexpected {target} quote {field!r}")
    return format(Decimal(m[1]), "f")


def tags(month, label):
    expect(calendar.month_abbr[int(month[-2:])].lower() == label.lower(), f"Month tag {month} {label}")


def ics(raw):
    txt = re.sub(r"\r?\n[ \t]", "", raw.decode("utf-8-sig")).replace("\r", "")
    for block in txt.split("BEGIN:VEVENT\n")[1:]:
        body = block.split("END:VEVENT", 1)[0].split("BEGIN:VALARM", 1)[0]
        yield dict(x.split(":", 1) for x in body.splitlines() if ":" in x)


def ff_weekly(raw, kind):
    if kind == "ff_xml":
        tree = ET.fromstring(raw)
        expect(tree.tag == "weeklyevents", "Unknown XML source")
        for e in tree.findall("event"):
            title = e.findtext("title")
            if e.findtext("country") != "GBP" or title not in FF:
                continue
            dt = datetime.strptime(e.findtext("date")+" "+e.findtext("time"), "%m-%d-%Y %I:%M%p")
            yield title, dt.replace(tzinfo=timezone.utc), e.findtext("forecast"), e.findtext("actual")
    elif kind == "rv":
        for e in json.loads(raw):
            if e["currency"] == "GBP" and e["country"] == "UK" and e["name"] in FF:
                dt = datetime.fromtimestamp(int(e["dateline"]), tz=timezone.utc)
                expect(e["leaked"] is False, "Leak flag on calendar row")
                yield e["name"], dt, e["forecast"].strip(), e["actual"]
    elif kind == "ff_ny":
        for x in json.loads(raw)["events"]:
            if x["country"] == "GBP" and x["name"] in FF:
                dt = datetime.fromisoformat(x["timestamp"])
                expect(dt.tzinfo is None and (dt.year, dt.month) == (2026, 1), "Unexpected NY wall time")
                yield x["name"], dt.replace(tzinfo=timezone(timedelta(hours=-5))).astimezone(timezone.utc), \
                    x["forecast"].strip(), x.get("actual")
    elif kind == "ff_json":
        for e in json.loads(raw):
            if e["country"] == "GBP" and e["title"] in FF:
                yield e["title"], utc(e["date"]), e["forecast"], e.get("actual")
    else:
        for e in ics(raw):
            title = e.get("SUMMARY")
            parts = e.get("DESCRIPTION", "").split("\\n")
            if title not in FF or not re.fullmatch(r"GBP\s+.*?" + re.escape(title), parts[0]):
                continue
            d = dict(x.split(":", 1) for x in parts[1:] if ":" in x)
            dt = datetime.strptime(e["DTSTART"], "%Y%m%dT%H%M%SZ")
            yield title, dt.replace(tzinfo=timezone.utc), d["Forecast"].strip(), d["Actual"].strip()


def extract_file(r, folder, times):
    name, kind, focus = r["file"], r["kind"], r["focus"]
    if kind == "te_xlsx" and "|" in focus:
        return [q for day in focus.split("|")
                for q in extract_file(dict(r, focus=day), folder, times)]
    path = folder/name
    dt_capture = utc(r["snapshot_utc"])
    dt_commit = utc(r["commit_utc"])
    seen = set()
    out = []

    def add(k, when, value, title, field, status, locator, suffix=True, capture=None, published="",
            timing=None, exact_clock=True):
        m = ref(k, when)
        key = (m, k)
        if key not in times or value is None or str(value).strip() in {"", "--"}:
            return
        expect(key not in seen, f"Duplicate target in source {key} {name}")
        seen.add(key)
        scheduled = times[key]
        expect(when.date() == scheduled.date(), f"Wrong day {key}, {when}, {scheduled}, {name}")
        stamp = capture or dt_capture
        if kind in PRE:
            expect(status in {"blank", "absent"}, "Pre-release quote contained a print")
            earliest = min(when, scheduled)
            expect(utc(r["repo_created_utc"]) <= stamp and stamp.replace(microsecond=0) <= dt_commit
                   and max(dt_commit, stamp) < earliest and min(dt_commit, stamp) >= scheduled-timedelta(days=7),
                   f"Invalid snapshot timing {key} {name}")
            expect(when == scheduled or (kind == "ff_ics" and abs(when-scheduled) <= timedelta(hours=3)),
                   f"Unresolved weekly time difference {key} {name}")
            timing = "pre_release"
            if when != scheduled:
                timing = "clock_mismatch"
        else:
            timing = timing or "retrospective"
        number = parse_number(value, k, suffix)
        out.append(dict(month=m, target=k, consensus=number, unit=unit(k), provider=PROVIDER[kind],
                        kind=kind, timing=timing, release_utc=iso(scheduled), snapshot_utc=iso(stamp),
                        clock_basis="fetched_at" if capture else r["clock_basis"],
                        commit_utc=iso(dt_commit), source_event_utc=iso(when) if exact_clock else "",
                        offset_minutes=int((when-scheduled).total_seconds()/60) if exact_clock else "",
                        published_utc=published, actual_field=status, event=title, field=field,
                        raw_consensus=value, file=name, locator=locator))

    def on_day(k, date):
        day = datetime.fromisoformat(date[:10]).replace(tzinfo=timezone.utc)
        event = times[ref(k, day), k]
        expect(event.date() == day.date(), f"Event date disagreement {k} {date}")
        return event

    if kind == "ff_history":
        for n, row in ff_rows(path):
            if row[3] in FF:
                add(FF[row[3]], utc(row[0]), row[5], row[3], "forecast [6]", "present", f"record {n}")
    elif kind == "ff_early":
        for i, x in enumerate(read_csv(path), 2):
            if x["Currency"] == "GBP" and x["Event"] in FF and x["Date"] >= "2012-02":
                k = FF[x["Event"]]
                if k == U and x["Date"][:7] == "2012-02":
                    continue
                add(k, on_day(k, x["Date"]), x["Forecast"], x["Event"], "Forecast", "present",
                    f"record {i}", exact_clock=False)
    elif kind in {"rv", "ff_xml", "ff_ics", "ff_json", "ff_ny"}:
        rows = list(ff_weekly(path.read_bytes(), kind))
        if r["clock_basis"] == "checked_at":
            meta = json.loads((folder/("meta-"+name)).read_bytes())
            expect(meta["sha256"] == r["sha256"] and utc(meta["checkedAt"]) == dt_capture, "Sidecar mismatch")
        for key in focus.split("|"):
            m, k = key.split(":")
            t = times[m, k]
            matches = [x for x in rows if FF[x[0]] == k and x[1].date() == t.date()]
            expect(len(matches) == 1, f"Missing or ambiguous weekly row {key} {name}")
            title, event, value, actual = matches[0]
            expect(not actual, "Nonempty FF print")
            add(k, event, value, title, "Forecast" if kind == "ff_ics" else "forecast",
                "absent" if actual is None else "blank", f"GBP {event.date()} {title}")
    elif kind == "ff_metadata":
        return []
    elif kind in {"inv_history", "inv_pre"}:
        for n, x in enumerate(read_csv(path), 2):
            if x.get("Cur.", x.get("Currency")) != "GBP":
                continue
            day = (x.get("Date") or x["DateTime"])[:10].replace("/", "-")
            label = x["Event"].strip()
            match = re.fullmatch(r"(.*?)(?:\s+\(([A-Za-z]{3})\))?", label)
            k = INVESTING.get(match[1])
            if not k or not x["Forecast"]:
                continue
            if kind == "inv_history":
                first, last = focus.split("/")
                if k != A or not first <= day[:7] <= last or day == "2020-08-11":
                    continue
                at = on_day(k, day)
            else:
                if day not in focus.split("|"):
                    continue
                at = datetime.fromisoformat(day+"T"+x["Time"]+":00+08:00").astimezone(timezone.utc)
                expect(not x["Actual"], f"Not a pre-release snapshot {name}")
            if match[2]:
                tags(ref(k, at), match[2])
            add(k, at, x["Forecast"], label, "Forecast", "present" if x["Actual"] else "blank",
                f"record {n}", exact_clock=kind == "inv_pre")
    elif kind == "tradingview":
        doc = json.loads(path.read_bytes())
        expect(parsedate_to_datetime(doc["headers"]["Date"]) == dt_capture, "TradingView archive clock")
        for n, x in enumerate(doc["body"]["result"]):
            if x["country"] != "GB" or x["currency"] != "GBP" or x["title"].rstrip("* ") not in TV:
                continue
            k, when = TV[x["title"].rstrip("* ")], utc(x["date"])
            m = ref(k, when)
            expect(x["period"] == f"{calendar.month_abbr[int(m[-2:])]}. {m[:4]}" and
                   x["unit"] == "%" and x["scale"] == "" and x["indicator"] == x["title"],
                   f"Unexpected TradingView event {x['title']} {m}")
            status = "blank" if x["actual"] is None else "present"
            timing = "capture_pre_commit_late" if dt_capture < when <= dt_commit else "retrospective"
            add(k, when, x["forecast"], x["title"], "forecast", status, f"body.result[{n}]",
                False, timing=timing)
    elif kind in {"te", "myfxbook"}:
        raw = json.loads(path.read_bytes())
        if kind == "te":
            data = raw
            basename = r["url"].rsplit("/", 1)[-1][:15]
            stamp = datetime.strptime(basename, "%Y-%m-%d_%H%M").replace(tzinfo=timezone(timedelta(hours=8)))
            expect(stamp == dt_capture, "PHT capture mismatch")
        else:
            data = raw["events"]
            expect(raw["source_file"] == "myfxbook_thisweek.json" and utc(raw["updated_at"]) == dt_capture,
                   "Myfxbook clock mismatch")
        for n, x in enumerate(data):
            if not x.get("consensus"):
                continue
            if kind == "te":
                if x["iso"] != "GB" or x["date"] not in focus.split("|"):
                    continue
                title = x["event"]
                event, label = title.rsplit(" ", 1)
                when = datetime.strptime(x["date"]+" "+x["time"], "%Y-%m-%d %I:%M %p").replace(tzinfo=timezone.utc)
            else:
                if x["country"] != "GBP" or x["datetime"][:10] not in focus.split("|"):
                    continue
                expect(x["timezone"] == "UTC", "Currency calendar timezone")
                title = x["title"]
                if " (" not in title:
                    continue
                event, label = title.lower().rsplit(" (", 1)
                label, when = label.rstrip(")"), utc(x["datetime"])
            if event not in TE:
                continue
            k = TE[event]
            tags(ref(k, when), label)
            expect(x["actual"] == "", f"Actual present {name}")
            # Some archive versions omit % on both three-month earnings events.
            numeric_pay = (kind == "myfxbook" and k == A and not x["consensus"].endswith("%"))
            add(k, when, x["consensus"], title, "consensus", "blank", x.get("id", f"[{n}]"),
                suffix=not numeric_pay)
    elif kind == "wscn":
        for x in ics(path.read_bytes()):
            props = x["DESCRIPTION"].split("\\n")
            label = props[0].split("事件: ", 1)[-1]
            found = re.fullmatch(r"英国([0-9]+)月(.+)", label)
            if not found or found[2] not in WALL:
                continue
            when = datetime.strptime(x["DTSTART"], "%Y%m%dT%H%M%S").replace(
                tzinfo=timezone(timedelta(hours=8))).astimezone(timezone.utc)
            if when.date().isoformat() not in focus.split("|"):
                continue
            k = WALL[found[2]]
            expect(int(found[1]) == int(ref(k, when)[5:]) and x["LOCATION"] in {"英国", "财经日历"},
                   f"WallstreetCN date {label}")
            expect(datetime.strptime(x["DTSTAMP"], "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc) ==
                   dt_capture and props[2].endswith("今值: --") and "预期: " in props[3], "ICS metadata")
            add(k, when, props[3].split("预期: ")[-1], label, "预期", "blank", x["UID"])
    elif kind == "te_xlsx":
        # Only read sheet XML. The source's EST series uses UTC minus five even in summer.
        zone = timezone(timedelta(minutes=-300 if "/EST_" in r["url"] else 330))
        with zipfile.ZipFile(path) as archive:
            info = ET.fromstring(archive.read("docProps/core.xml"))
            expect(utc(info.findtext("{*}modified")) == dt_capture and
                   utc(info.findtext("{*}created")) <= dt_capture, "Workbook timestamps")
            xml = archive.read("xl/worksheets/sheet1.xml")
        active = False
        date_focus = datetime.fromisoformat(focus)
        date_header = date_focus.strftime("%A %B %d %Y").replace(" 0", " ")
        for n, record in enumerate(re.finditer(rb"<row [^>]*>.*?</row>", xml, flags=re.DOTALL)):
            if n and not active and date_header.encode() not in record.group():
                continue
            x = ET.fromstring(record.group())
            row = {c.get("r")[0]: "".join(c.itertext()) for c in x}
            if not n:
                expect([row[col] for col in "DFG"] == ["ACTUAL", "CONSENSUS", "FORECAST"], "Headers")
                continue
            if not row.get("B") and row.get("A") == date_header:
                active = True
                continue
            if not row.get("B") and re.fullmatch(r"[A-Za-z]+ [A-Za-z]+ [0-9]+ 2025", row.get("A", "")):
                break
            if not active or row.get("B") != "GB" or not row.get("F"):
                continue
            k = TE.get(row["C"][:-3].lower())
            if not k:
                continue
            when = datetime.strptime(focus+" "+row["A"], "%Y-%m-%d %I:%M %p").replace(
                tzinfo=zone).astimezone(timezone.utc)
            tags(ref(k, when), row["C"][-3:])
            expect(not row.get("D"), "Printed workbook row")
            add(k, when, row["F"], row["C"], "CONSENSUS", "blank", "Sheet1!F"+x.get("r"))
    elif kind == "rellis":
        with path.open(encoding="latin1", newline="") as f:
            for n, row in enumerate(csv.DictReader(f), 2):
                if row["country"] != "United Kingdom" or row["ccy"] != "GBP":
                    continue
                if row["event"].lower() not in ("average earnings excl. bonus",
                                                "average earnings excl. bonus (3mo/yr)"):
                    continue
                at = on_day(A, row["date"])
                add(A, at, row["consensus"], row["event"], "consensus", "present",
                    f"record {n}", suffix=False, exact_clock=False)
    elif kind == "wire":
        for n, x in enumerate(json.loads(path.read_bytes())):
            match = re.fullmatch(r"UK (.+?) Actual [-+0-9.]+% \(Forecast ([-+0-9.]+%), Previous .+\)",
                                 x.get("headline") or "")
            if not match or match[1] not in WIRE:
                continue
            k = WIRE[match[1]]
            when = on_day(k, focus)
            pub, fetched = utc(x["published_at"]), utc(x["fetched_at"])
            expect(when <= pub < when+timedelta(minutes=2) and pub <= fetched and fetched.replace(microsecond=0) <= dt_commit,
                   f"Wire clock anomaly {name}")
            add(k, when, match[2], "UK "+match[1], "Forecast", "present", f"[{n}] {x['guid']}",
                capture=fetched, published=iso(pub), timing="post_release_wire", exact_clock=False)
    elif kind == "gelonghui":
        # The market expectation is named explicitly, separately from the Bank forecast.
        pattern, firm = {"2024-02": (r"共识：(\d+\.\d+%)", "布朗兄弟哈里曼银行"),
                         "2024-04": (r"而市场预期为(\d+\.\d+%)", "Monex Europe")}[focus]
        for n, x in enumerate(read_csv(path), 2):
            m = re.search(pattern, x["content"])
            if not m or firm not in x["title"] or "服务业CPI" not in x["content"]:
                continue
            when = times[focus, S]
            published = utc(x["updateTimestamp"]+"+08:00")
            expect(published == utc(x["date"]+"+00:00"), "Dispatch timestamp")
            add(S, when, m[1], "UK services CPI y/y", "reported consensus",
                "text", f"record {n} {firm}", published=iso(published),
                timing="preview_archived_late" if published < when else "retrospective", exact_clock=False)
    elif kind == "ft":
        line = path.read_text().splitlines()[263]
        q = re.search(r"Annual services inflation .*August, .*?(\d\.\d) per cent forecast by economists polled by Reuters", line)
        expect(q and focus == "2024-08", "Missing Reuters attribution")
        add(S, times[focus, S], q[1]+"%", "UK services CPI y/y", "Reuters poll", "text", "line 264",
            exact_clock=False)
    else:
        raise ValueError(f"Unknown source {kind}")
    expect(out, f"No usable rows in {name}")
    return out


def decision_time(k, release):
    """Same calendar lead and UTC cutoff as the original 14 December forecasts."""
    days = 2 if k in {H, C, S} else 1
    return (release - timedelta(days=days)).replace(hour=16, minute=6, second=0, microsecond=0)


def calendar_table(times):
    return [dict(month=m, target=k, release_utc=iso(event), cutoff_utc=iso(decision_time(k, event)))
            for (m, k), event in times.items()]


def select(candidates, times):
    """Pick a dated pre-release observation if possible and a separate backfile benchmark."""
    by_key = defaultdict(list)
    for r in candidates:
        by_key[r["month"], r["target"]].append(r)
    result = []
    for (m, k), release in times.items():
        group = by_key[m, k]
        archived = None
        for kind in ARCHIVE[k]:
            choices = [r for r in group if r["kind"] == kind]
            expect(len(choices) <= 1, f"Multiple backfiles {m} {k} {kind}")
            if choices:
                archived = choices[0]
                break
        eligible = [r for r in group if r["timing"] == "pre_release"]

        def latest(rows):
            if rows:
                return min(rows, key=lambda r: (-utc(r["snapshot_utc"]).timestamp(), r["file"]))

        primary = latest(eligible) or archived
        lead = latest([r for r in eligible if max(utc(r["snapshot_utc"]), utc(r["commit_utc"]))
                       <= decision_time(k, release)])
        if group:
            expect(primary is not None, f"No selection {m} {k}")
        for row in sorted(group, key=lambda r: (r["kind"], r["file"])):
            result.append(dict(**row, primary=int(row is primary), archive=int(row is archived),
                               same_lead=int(row is lead), single=int(row["kind"] == ARCHIVE[k][0])))
    return result


def panel(cache, offline):
    sources = snapshots(cache, offline)
    times = calendar_spine(cache)
    rows = [q for source in sources for q in extract_file(source, cache, times)]
    quotes = select(rows, times)
    return sources, times, quotes


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cache", type=Path)
    p.add_argument("--offline", action="store_true")
    p.add_argument("--output", type=Path, help="Optional export of source observations before scoring")
    p.add_argument("--events", type=Path, help="Optional release and comparison clocks")
    args = p.parse_args()
    sources, times, quotes = panel(args.cache, args.offline)
    if args.events:
        args.events.write_bytes(csv_data(calendar_table(times)))
    if args.output:
        args.output.write_bytes(csv_data(quotes))
    print(len(sources), "pins", len(quotes), "observations", sha(csv_data(quotes)))
    print("Coverage by source", dict(Counter(x["kind"] for x in quotes)))
    for k in MODEL:
        primary = [x for x in quotes if x["target"] == k and x["primary"]]
        print(k, len(primary), dict(Counter(x["timing"] for x in primary)))
