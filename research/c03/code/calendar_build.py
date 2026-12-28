"""Reconstruct the compact upcoming schedule, quotes and poll history from public pins."""
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import io
import json
import re
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from calendar_data import FEEDS, HERE, get_bytes, iso, issuer_updates, parse_feed, pins, stamp
from design import BANKS, COUNTRY, CUTOFF, EVENTS

COUNTRY_MAP = {
    ("US", "cpi_mom"): "US_CPI US_CORE_CPI", ("US", "employment"): "US_NFP",
    ("US", "household_consumption"): "US_CORE_PCE", ("US", "retail_sales"): "US_RETAIL",
    ("GB", "cpi_yoy"): "GB_CPI GB_SERVICES", ("GB", "unemployment"): "GB_PAY GB_UNEMP",
    ("AU", "employment"): "AU_EMP AU_UNEMP", ("AU", "cpi_yoy"): "AU_CPI_M",
    ("CA", "employment"): "CA_EMP", ("CA", "cpi_mom"): "CA_CPI",
    ("NZ", "unemployment"): "NZ_UNEMP", ("NZ", "cpi_yoy"): "NZ_CPI",
    ("JP", "cpi_yoy"): "JP_CPI", ("CN", "pmi"): "CN_PMI",
    ("CN", "cpi_yoy"): "CN_CPI", ("CN", "ppi"): "CN_PPI",
    ("IN", "cpi_yoy"): "IN_CPI", ("ID", "cpi_yoy"): "ID_CPI",
    ("PH", "cpi_yoy"): "PH_CPI", ("TH", "cpi_yoy"): "TH_CPI",
    **{(k[:2], "policy_rate"): k for k in BANKS},
}
A_MAP = {
    "AU_CPI": "AU_CPI_M", "AU_EMPLOYMENT": "AU_EMP AU_UNEMP", "CA_LFS": "CA_EMP",
    "EZ_ECB": "EA_ECB", "EZ_HICP_FLASH": "EA_HICP", "SE_RIKSBANK": "SE_RIKS",
    "UK_CPI": "GB_CPI GB_SERVICES", "UK_BOE": "GB_BOE", "US_CPI": "US_CPI US_CORE_CPI",
    "US_FOMC_DECISION": "US_FED", "US_ISM_MFG": "US_ISM", "US_PCE": "US_CORE_PCE",
    "US_RETAIL_SALES": "US_RETAIL", "CN_PMI_NBS": "CN_PMI",
}
# Match only static calendar record literals. No database client or query execution.
RECORD = re.compile(r"\s*\('[A-Z0-9_]+', '([A-Z_]+)', '([0-9-]+)', (?:'([^']+)'|null), '([a-z_]+)', (true|false), '(.*)'\)")
PROOF = {
    "bi": "15-16 December 2026", "bot": "23 Dec. 2026", "boj": "Dec. 17 (Thurs.), 18 (Fri.)",
    "bea": "December 23 8:30 AM N ews Personal Income and Outlays, November 2026",
    "census": "November 2026 December 16, 2026",
    "ecb": "17/12/2026 Governing Council of the ECB: monetary policy meeting in Frankfurt (Day 2)",
}


def cache_inputs(cache, offline):
    cache.mkdir(parents=True, exist_ok=True)
    result = {}
    for k, pin in pins().items():
        path = cache / k
        if not path.is_file() and not offline:
            raw = get_bytes(pin["url"], timeout=30)
            if hashlib.sha256(raw).hexdigest() != pin["sha256"]:
                raise ValueError("Remote pin changed " + k)
            path.write_bytes(raw)
            log = cache.parent / "sources.csv"
            with log.open("a", encoding="utf-8", newline="") as f:
                writer = csv.writer(f, lineterminator="\n")
                if not f.tell():
                    writer.writerow(["key", "url", "sha256", "retrieved_utc"])
                writer.writerow([k, pin["url"], pin["sha256"], iso(datetime.now(timezone.utc))])
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != pin["sha256"]:
            raise ValueError("Damaged calendar cache " + k)
        result[k] = data.decode("utf-8-sig")
    for k, phrase in PROOF.items():
        body = html.unescape(re.sub(r"<[^>]+>", " ", result[k]))
        if phrase not in " ".join(body.split()):
            raise ValueError("Agency cross-check failed " + k)
    return result


def local(day, hm, tz):
    return iso(datetime.fromisoformat(day + "T" + hm).replace(tzinfo=ZoneInfo(tz)))


def timetable(raw, quotes):
    schedule = {}
    meta = pins()

    def add(event, day, ts, status, basis, url, key, clock_key=None, indicative=""):
        if event not in EVENTS or day < CUTOFF[:10]:
            return
        when = iso(ts) if ts else ""
        row = dict(event=event, release_date=when[:10] if when else day, release_utc=when,
                   local_date=day, status=status, clock_basis=basis, source=url,
                   pin=key, clock_pin=clock_key or key, press_conference_utc="", indicative_utc=indicative)
        existing = schedule.get((event, day))
        if existing and existing["release_utc"]:
            if when and existing["release_utc"] != when:
                raise ValueError(f"Conflicting clocks for {event} {day}")
            return
        schedule[event, day] = row

    # Use A1 and A60 issuer clocks first. Estimated dates retain the source's designation.
    ism = next(e for e in json.loads(raw["ism"])["events"] if e["event_type"] == "ism_manufacturing_pmi"
               and e["date_et"].startswith("2027-01"))
    add("US_ISM", ism["date_et"], ism["start_utc"], "provisional", "rule", ism["source_url"], "ism")
    for key in ("a1", "a60"):
        rows = [m.groups() for line in raw[key].splitlines() if (m := RECORD.match(line))]
        if len(rows) != {"a1": 315, "a60": 54}[key]:
            raise ValueError("Calendar row count changed " + key)
        for kind, day, ts, quality, proxy, notes in rows:
            for event in A_MAP.get(kind, kind).split():
                if event not in EVENTS:
                    continue
                url = re.search(r"https?://[^\s;]+", notes)
                source = url[0] if url else meta[key]["url"]
                status = "provisional" if proxy == "true" or notes.startswith("unverified") else "scheduled"
                basis = {"exact": "issuer_snapshot", "standard_time": "issuer_date_standard_time",
                         "date_only": "date_only"}[quality]
                if event == "US_ISM":
                    source = ism["source_url"]
                    ts = local(day, ism["time_et"], "America/New_York")
                if event == "JP_BOJ":
                    status = "time_unfixed"
                if proxy == "true":
                    basis = "rule"
                if notes.startswith("unverified"):
                    basis = "calendar_only"
                if not ts and status == "scheduled":
                    status = "time_unfixed"
                add(event, day, ts, status, basis, source, key)
                if event == "AU_CPI_M" and int(day[5:7]) in (1, 4, 7, 10) and int(day[-2:]) >= 20:
                    add("AU_CPI_Q", day, ts, status, basis, source, key)

    # For issuer dates without a time, carry only the indicated time convention.
    # The June policy clocks and Korean export pattern are historical observations.
    inv = list(csv.DictReader(io.StringIO(raw["inv"])))
    clocks = {}
    for event, ccy in (("ID_BI", "IDR"), ("PH_BSP", "PHP"), ("TH_BOT", "THB")):
        hm = [x["Time"] for x in inv if x["Cur."] == ccy and x["Event"] == "Interest Rate Decision"
              and x["Actual"] and x["Date"].startswith("2026-06")][-1]
        clocks[event] = hm, "Asia/Singapore", "inv"
    for event, tz in (("JP_CPI", "Asia/Tokyo"), ("JP_TOKYO_CPI", "Asia/Tokyo"),
                      ("EA_ECB", "Europe/Berlin"), ("GB_BOE", "Europe/London")):
        same = {stamp(q["quote_event_utc"]).astimezone(ZoneInfo(tz)).strftime("%H:%M")
                for q in quotes if q["event"] == event}
        if len(same) != 1:
            raise ValueError("No unique clock " + event)
        clocks[event] = same.pop(), tz, "myfx"
    origin = {name: country for country, name in COUNTRY.items()}
    for r in csv.DictReader(io.StringIO(raw["countries"])):
        key = (origin.get(r["country"]), r["indicator"])
        for event in COUNTRY_MAP.get(key, "").split():
            day, url = r["release_date"], r["source_url"]
            if day < CUTOFF[:10]:
                continue
            hm, tz, clock = r["release_time_local"], r["tz"], "countries"
            status, basis = "scheduled", "issuer_snapshot"
            if not hm and event in clocks:
                hm, tz, clock = clocks[event]
                basis = "issuer_date_calendar_time"
                if clock == "inv":
                    status, basis = "provisional", "issuer_date_prior_clock"
            if not hm and event in ("CA_CPI", "CA_EMP"):
                hm, basis = "08:30", "issuer_date_standard_time"
            if not hm:
                status, basis = "time_unfixed", "date_only"
            when, indicative = local(day, hm, tz) if hm else None, ""
            if clock == "inv" and day.startswith("2026-12"):
                bank = event.split("_")[1]
                section = raw["meetings"].split("  - code: " + bank + "\n")[1].split("  - code: ")[0]
                if day not in section or "timezone: " + r["tz"] not in section:
                    raise ValueError("Regional date mismatch " + bank)
                expected_time = re.search(r'time: "([0-9:]+)"', section)[1]
                alternate = local(day, expected_time, r["tz"])
                clock = "meetings"
                if when != alternate:
                    status, basis = "time_unfixed", "issuer_date_conflicting_estimates"
                    when, indicative = None, "|".join(sorted([when, alternate]))
                else:
                    basis = "issuer_date_calendar_time"
            add(event, day, when, status, basis, url, "countries", clock, indicative)
            if event == "JP_CPI":
                # The archived fourth field records the separate Tokyo flash release.
                label = r["evidence"].split("|")[3].strip().split(",")[0]
                tokyo = datetime.strptime(day[:4] + " " + label, "%Y %B %d").date().isoformat()
                hm, tz, clock = clocks["JP_TOKYO_CPI"]
                ts = local(tokyo, hm, tz)
                add("JP_TOKYO_CPI", tokyo, ts, "scheduled", "issuer_date_calendar_time", url, "countries", clock)

    for q in issuer_updates(raw["gov"], meta["gov"]):
        add(q["event"], q["release_utc"][:10], q["release_utc"], "scheduled",
            "issuer_snapshot", q["source"], "gov")

    # Stats NZ has a separate monthly CPI from April 2027. Keep only quarterly targets.
    for r in json.loads(raw["nz"])["events"]:
        if r["concept"] not in ("jobs", "cpi") or "quarter" not in r["name"] or r["time"] != "10:45am NZ time":
            continue
        if not r["source"].startswith("stats.govt.nz release calendar"):
            continue
        event = "NZ_CPI" if r["concept"] == "cpi" else "NZ_UNEMP"
        add(event, r["date"], local(r["date"], "10:45", "Pacific/Auckland"), "scheduled",
            "issuer_snapshot", "https://www.stats.govt.nz/release-calendar/calendar-export", "nz")

    for key, label in (("EA_ECB", "ECB Press Conference"), ("JP_BOJ", "BoJ Press Conference")):
        press = next(r for r in json.loads(raw["myfx"])["events"] if r["title"] == label)
        schedule[key, press["date"]]["press_conference_utc"] = press["datetime"]
    for r in csv.DictReader(io.StringIO(raw["nordic"])):
        event = {"SE": "SE_RIKS", "NO": "NO_NORGES"}.get(r["region"])
        if not event or "rate decision" not in r["event"] or not r["date"].startswith("2026-12"):
            continue
        bank = "Sveriges Riksbank" if event == "SE_RIKS" else "Norges Bank"
        excerpt = raw["scandi"].split("name: " + bank)[1].split("dates: ")[1].split("]")[0]
        if r["date"] not in excerpt:
            raise ValueError("Nordic sources disagree")
        url = raw["scandi"].split("name: " + bank)[1].split("source_url: ")[1].splitlines()[0]
        ts = local(r["date"], r["time_oslo"], "Europe/Oslo")
        # The Riksbank announcement precedes the effective-rate date. Norges
        # Bank announces the day after the committee's meeting.
        if event == "SE_RIKS":
            section = raw["meetings"].split("  - code: RIKSBANK\n")[1].split("  - code: ")[0]
            if r["date"] not in section or f'time: "{r["time_oslo"]}"' not in section:
                raise ValueError("Riksbank announcement mismatch")
            url = section.split("source_url: ")[1].splitlines()[0]
            key = "meetings"
        else:
            if not any(item["date"] == r["date"] and item["concept"] == "rate_decision"
                       and item["time"].startswith(r["time_oslo"]) for item in json.loads(raw["norge"])["events"]):
                raise ValueError("Norges Bank announcement mismatch")
            key = "norge"
        add(event, r["date"], ts, "scheduled", "secondary_agreement", url, key, "nordic")
        if event == "NO_NORGES":
            match = re.search(r"Most economists expect an unchanged rate at ([0-9.]+) per cent", r["note_en"])
            quotes.append(dict(event=event, quote_event_utc=ts, key="nordic", locator=r["date"] + "/NO",
                               capture_utc=meta["nordic"]["commit_utc"], capture_basis="git_commit",
                               raw=match[1] + "%", consensus=float(match[1]), period="", quote_clock="calendar"))

    first = [r for r in inv if r["Cur."] == "KRW" and r["Event"].startswith("Exports (YoY)")
             and r["Date"].endswith("-01") and r["Actual"]]
    if len(first) < 6 or len({r["Time"] for r in first}) != 1:
        raise ValueError("Monthly export date convention changed")
    for m in range(1, 13):
        day = date(2027, m, 1).isoformat()
        add("KR_EXPORTS", day, local(day, first[-1]["Time"], "Asia/Singapore"),
            "provisional", "prior_monthly_pattern", meta["inv"]["url"], "inv")
    return sorted(schedule.values(), key=lambda x: (x["release_date"], x["event"]))


def polling(raw, schedule):
    # Separate votes from the release calendar. A deposit-facility poll cannot replace an MRO quote.
    selected = {
        "9886634": ("EA_ECB", "deposit_facility", "economists"),
        "9887532": ("JP_BOJ", "policy_rate", "economists"),
        "9888772": ("GB_BOE", "bank_rate", "gilt_market_makers"),
        "9888774": ("GB_BOE", "bank_rate", "economists"),
        "9890313": ("GB_BOE", "bank_rate", "economists"),
    }
    for key in ("fj9", "fj10", "fj11"):
        for wire in json.loads(raw[key]):
            if wire["guid"] not in selected:
                continue
            event, measure, panel = selected[wire["guid"]]
            day = next(r["release_date"] for r in schedule if r["event"] == event and r["local_date"].startswith("2026-12"))
            headline = wire["headline"]
            number = re.search(r"(\d+\.\d+)%", headline)[1]
            count = re.search(r"(all|\d+) (?:of )?(\d+)", headline)
            yield dict(event=event, release_date=day, measure=measure, rate_pct=number, panel=panel,
                       agree=count[2] if count[1] == "all" else count[1], sample=count[2], pin=key,
                       locator=wire["guid"], published_utc=iso(wire["published_at"]), capture_utc=iso(wire["fetched_at"]))


def build(cache: Path, offline=False, check=False):
    raw = cache_inputs(cache, offline)
    metadata = pins()
    quotes = [q for k in FEEDS for q in parse_feed(k, raw[k], metadata[k]) if q["quote_event_utc"] >= CUTOFF]
    schedule = timetable(raw, quotes)
    polls = sorted(polling(raw, schedule), key=lambda x: x["published_utc"])
    if len(polls) != 5:
        raise ValueError("Poll replay incomplete")
    for poll in polls:
        meta = metadata[poll["pin"]]
        if not (stamp(meta["repo_created_utc"]) <= stamp(poll["capture_utc"]).replace(microsecond=0) <= stamp(meta["commit_utc"]) and
                stamp(poll["published_utc"]) <= stamp(poll["capture_utc"]) and
                meta["commit_utc"][:10] < poll["release_date"]):
            raise ValueError("Poll chronology failed " + poll["locator"])
    for name, data in (("schedule", schedule), ("quotes", quotes), ("polls", polls)):
        out = io.StringIO(newline="")
        writer = csv.DictWriter(out, fieldnames=data[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)
        path = HERE / ("calendar_" + name + ".csv")
        if check:
            if path.read_bytes() != out.getvalue().encode():
                raise ValueError("Calendar replay failed " + name)
        else:
            path.write_bytes(out.getvalue().encode())
        print(name, len(data))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--offline", action="store_true")
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    build(args.cache / "calendar" / "pins", args.offline, args.check)
