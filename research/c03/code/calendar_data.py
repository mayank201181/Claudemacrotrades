"""C03 forward calendar. Standard library only. No prices or scoring on this path."""
from __future__ import annotations

import csv
import hashlib
import http.client
import json
import math
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

from prerelease import valid_period

HERE = Path(__file__).resolve().parent
UTC = timezone.utc
FEEDS = ("ff", "myfx", "qff", "tv", "cnv")
LIVE_STATUS = {}
ISSUERS = {
    "uk_labour": ("GB_PAY GB_UNEMP", "www.ons.gov.uk"),
    "uk_cpi": ("GB_CPI GB_SERVICES", "www.ons.gov.uk"),
    "us_nfp": ("US_NFP", "fred.stlouisfed.org"),
    "us_cpi": ("US_CPI US_CORE_CPI", "fred.stlouisfed.org"),
    "us_pce": ("US_CORE_PCE", "www.bea.gov"),
    "us_retail": ("US_RETAIL", "www.census.gov"),
}
ZONES = dict(US="America/New_York", CA="America/Toronto", GB="Europe/London", JP="Asia/Tokyo",
             CN="Asia/Shanghai", EA="Europe/Berlin", AU="Australia/Sydney", NZ="Pacific/Auckland",
             CH="Europe/Zurich", ID="Asia/Jakarta", PH="Asia/Manila", TH="Asia/Bangkok",
             IN="Asia/Kolkata", SE="Europe/Stockholm", NO="Europe/Oslo", KR="Asia/Seoul", TW="Asia/Taipei")
CONFERENCES = {
    ("USD", "fomc press conference"): "US_FED", ("EUR", "ecb press conference"): "EA_ECB",
    ("GBP", "boe press conference"): "GB_BOE", ("JPY", "boj press conference"): "JP_BOJ",
    ("AUD", "rba press conference"): "AU_RBA", ("NZD", "rbnz press conference"): "NZ_RBNZ",
    ("CAD", "boc press conference"): "CA_BOC", ("CHF", "snb press conference"): "CH_SNB",
}
PROVIDERS = {"ff": "forex_factory", "qff": "forex_factory", "myfx": "myfxbook",
             "tv": "tradingview", "cnv": "tradingview", "nordic": "reported_majority"}
# Currency alone cannot identify an aggregate-EA release in Myfxbook.
TV = {("US", "Inflation Rate MoM"): "US_CPI", ("US", "Core Inflation Rate MoM"): "US_CORE_CPI",
      ("US", "Retail Sales MoM"): "US_RETAIL", ("US", "Core PCE Price Index MoM"): "US_CORE_PCE",
      ("US", "ISM Manufacturing PMI"): "US_ISM", ("US", "Non Farm Payrolls"): "US_NFP",
      ("US", "Fed Interest Rate Decision"): "US_FED", ("EU", "ECB Interest Rate Decision"): "EA_ECB",
      ("EU", "Inflation Rate YoY Flash"): "EA_HICP"}


def stamp(x):
    if isinstance(x, str):
        x = datetime.fromisoformat(x.replace("Z", "+00:00"))
    if x.tzinfo is None:
        raise ValueError("Timezone required")
    return x.astimezone(UTC)


def iso(x):
    return stamp(x).isoformat().replace("+00:00", "Z")


def read(name):
    with (HERE / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def pins():
    return {r["key"]: r for r in read("calendar_pins.csv")}


@lru_cache(maxsize=1)
def titles():
    out = {}
    for row in read("pre_titles.csv"):
        for vendor in ("ff", "tradingeconomics"):
            if vendor == "tradingeconomics" and row["event"] == "EA_HICP":
                continue
            for alias in row[vendor].split("|"):
                if alias:
                    out[vendor, row["ccy"], alias.casefold()] = row["event"]
    return out


def number(event, value, key):
    """Require the series' own unit. Preserve zero. Never read a prior or a house call."""
    if value is None:
        return None
    if key == "tv":
        if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
            return float(value)  # The numeric TV payroll field is already in thousands.
        return None
    s = str(value).strip().replace("−", "-")
    if "$" in s and event != "CN_TRADE":
        return None
    match = re.fullmatch(r"([+-]?)\$?(\d+(?:\.\d+)?)([%KMB]?)", s)
    if not match:
        return None
    val, unit = float(match[1] + match[2]), match[3]
    if not math.isfinite(val):
        return None
    if event in {"AU_EMP", "CA_EMP", "US_NFP"}:
        return val * (1000 if unit == "M" else 1) if unit in ("K", "M") else None
    if event == "CN_TRADE":
        return val if unit == "B" else None
    if event in {"CN_PMI", "US_ISM"}:
        return val if not unit else None
    return val if unit == "%" or (key == "myfx" and event == "GB_PAY" and not unit) else None


def parse_feed(key, payload, pin, include_updates=False):
    """Yield upcoming calendar observations, including blank expectations."""
    data = json.loads(payload)
    tv, ff = key in ("tv", "cnv"), key == "ff"
    capture = pin["commit_utc"] if tv else data["fetched_at" if ff else "updated_at"]
    if not stamp(pin["repo_created_utc"]) <= stamp(capture).replace(microsecond=0) <= stamp(pin["commit_utc"]):
        raise ValueError(f"Snapshot/commit mismatch for {key}")
    for i, row in enumerate(data if tv else data["events"]):
        field = "gercek" if key == "tv" else "actual"
        if not isinstance(row, dict) or field not in row:
            continue
        actual, tag, tentative = row[field], "", False
        if key == "cnv":
            if row.get("country") != "CNY" or row.get("src") != "tv":
                continue
            event = {"Inflation Rate YoY": "CN_CPI", "PPI YoY": "CN_PPI", "Balance of Trade": "CN_TRADE",
                     "NBS Manufacturing PMI": "CN_PMI"}.get(row["title"])
            if not event:
                continue
            when, raw = stamp(row["date"]), row["forecast"]
        elif tv:
            event = TV.get((row["ulke"], row["olay"]))
            if not event:
                continue
            when = datetime.fromisoformat(row["tarih"] + "T" + row["saat"]).replace(tzinfo=ZoneInfo("Europe/Istanbul"))
            raw = row["tahmin"]
        else:
            if not row.get("time_utc" if ff else "datetime"):
                continue
            label = row["title"].strip()
            suffix = re.search(r"\s+\(([A-Z][a-z]{2}|Jan-Feb|Q[1-4])\)$", label, re.I)
            if suffix:
                tag, label = suffix[1], label[:suffix.start()]
            tentative = bool(row.get("time_special")) or str(row.get("time", "")).casefold() in ("tentative", "all day")
            vendor = "tradingeconomics" if key == "myfx" else "ff"
            ccy = row["currency" if ff else "country"]
            event = titles().get((vendor, ccy, label.casefold()))
            press = CONFERENCES.get((ccy, label.casefold())) if include_updates else None
            if not event and not press:
                continue
            when = stamp(row["time_utc" if ff else "datetime"])
            if press:
                if stamp(capture) < when and actual in (None, ""):
                    yield dict(event=press, clock_utc=iso(when), update="conference", capture_utc=iso(capture))
                continue
            raw = row["consensus" if key == "myfx" else "forecast"]
        if not valid_period(event, when, tag):
            continue
        if actual not in ("", None):
            # Never turn an actual-bearing row into a survey. A released decision
            # can, however, remove a date-only placeholder from today's list.
            if (include_updates and iso(when)[:10] == iso(capture)[:10]
                    and number(event, actual, key) is not None):
                yield dict(event=event, clock_utc=iso(when), update="published", capture_utc=iso(capture))
            continue
        if when <= stamp(pin["commit_utc"]) or when <= stamp(capture):
            continue
        yield dict(event=event, quote_event_utc=iso(when), key=key, locator=str(row.get("id", i)),
                   capture_utc=iso(capture), capture_basis="git_commit" if tv else ("fetched_at" if ff else "updated_at"),
                   raw="" if raw is None else str(raw), consensus=number(event, raw, key),
                   period=tag, quote_clock="tentative" if tentative or event == "JP_BOJ" else "calendar")


def issuer_updates(payload, pin, include_elapsed=False):
    """Only same-agency, confirmed calendar entries. Never use scheduled model estimates."""
    data = json.loads(payload)
    for row in data["events"]:
        key = row.get("key")
        if key not in ISSUERS or row.get("status") != "confirmed" or row.get("verification") != "live":
            continue
        events, host = ISSUERS[key]
        if not row["source_url"].startswith("https://" + host + "/"):
            continue
        publication, release = stamp(row["verified_at"]), stamp(row["datetime"])
        commit = stamp(pin["commit_utc"])
        if not stamp(pin["repo_created_utc"]) <= publication <= commit:
            continue
        if release <= commit and (not include_elapsed or commit - release >= timedelta(days=10)):
            continue
        for event in events.split():
            yield dict(event=event, release_utc=iso(release), source=row["source_url"], verified_utc=iso(publication))


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def get_bytes(url, timeout=8):
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or parsed.netloc not in {"raw.githubusercontent.com", "api.github.com"}:
        raise ValueError("Unregistered calendar host")
    with urllib.request.build_opener(_NoRedirect).open(url, timeout=timeout) as r:
        payload = r.read(4_000_001)
    if len(payload) > 4_000_000:
        raise ValueError("Oversize calendar")
    return payload


def live_feeds(as_of, metadata):
    """At most 5 reference lookups and 6 small public files. No fallback to unpinned HEAD."""
    deadline = time.monotonic() + 65

    def get(url):
        remain = deadline - time.monotonic()
        if remain < 1:
            raise TimeoutError("Calendar budget exhausted")
        return get_bytes(url, timeout=min(6, remain))

    for keys in (("myfx", "qff"), ("ff",), ("tv",), ("cnv",), ("gov",)):
        for k in keys:
            LIVE_STATUS[k] = dict(status="unavailable", commit_utc=metadata[k]["commit_utc"])
        ref = metadata[keys[0]]
        repo = "/".join(ref["url"].split("/")[3:5])
        query = {"per_page": 1, "until": iso(as_of.replace(microsecond=0))}
        if keys[0] == "tv":
            query["path"] = "data/ekonomik-takvim"
        if keys[0] in {"gov", "cnv"}:
            query["path"] = ref["url"].split("/", 6)[6]
        try:
            repo_history = json.loads(get(f"https://api.github.com/repos/{repo}/commits?" + urllib.parse.urlencode(query)))
            if not repo_history:
                continue
            tip = repo_history[0]
            sha, commit = tip["sha"], tip["commit"]["committer"]["date"]
            if not re.fullmatch("[a-f0-9]{40}", sha) or stamp(commit) > as_of:
                continue
            if stamp(commit) <= stamp(ref["commit_utc"]):
                for k in keys:
                    LIVE_STATUS[k]["status"] = "pinned"
                continue
            for key in keys:
                if key == "ff":
                    day = as_of.date()
                    sunday = day - timedelta(days=(day.weekday() + 1) % 7)
                    path = f"data/weeks/{sunday}.json"
                elif key == "tv":
                    day = stamp(commit).astimezone(ZoneInfo("Europe/Istanbul")).date()
                    path = f"data/ekonomik-takvim/{day}.json"
                else:
                    path = metadata[key]["url"].split("/", 6)[6]
                url = f"https://raw.githubusercontent.com/{repo}/{sha}/{path}"
                raw = get(url)
                pin = dict(ref, key=key, url=url, commit_utc=commit, sha256=hashlib.sha256(raw).hexdigest())
                records = (issuer_updates(raw, pin, include_elapsed=True) if key == "gov"
                           else parse_feed(key, raw, pin, include_updates=True))
                parsed = list(records)
                LIVE_STATUS[key] = dict(status="fetched", commit_utc=commit, sha256=pin["sha256"],
                                        url=pin["url"], n=len(parsed))
                for quote in parsed:
                    yield quote, pin
        except (OSError, http.client.HTTPException, AttributeError, ValueError, KeyError,
                TypeError, IndexError, OverflowError) as exc:
            print(f"Calendar feed unavailable {repo} ({type(exc).__name__})", file=sys.stderr)


def _quote_info(row, pin, as_of, release_utc):
    commit, capture = stamp(pin["commit_utc"]), stamp(row["capture_utc"])
    if not stamp(pin["repo_created_utc"]) <= capture.replace(microsecond=0) <= commit <= as_of:
        return None
    if capture > as_of or row["consensus"] in (None, ""):
        return None
    if release_utc and row.get("quote_clock") != "tentative":
        release = stamp(release_utc)
        if stamp(row["quote_event_utc"]) != release or max(commit, capture) >= release:
            return None
        timing = "long_lead" if release - capture > timedelta(days=7) else "pre_release"
    else:
        # A vendor estimate is not an announcement clock. Never score a date-only quote as exact.
        earliest = stamp(row["quote_event_utc"]).replace(hour=0, minute=0, second=0, microsecond=0)
        if max(commit, capture) >= earliest:
            return None
        timing = "date_only"
    if row["key"] == "nordic":
        timing = "secondary_majority"
    return dict(consensus=float(row["consensus"]), capture_utc=iso(capture),
                consensus_timing=timing, capture_basis=row["capture_basis"],
                consensus_commit_utc=pin["commit_utc"], consensus_provider=PROVIDERS[row["key"]],
                consensus_source=pin["url"], consensus_locator=row["locator"],
                consensus_sha256=pin["sha256"], consensus_period=row.get("period") or None,
                consensus_event_utc=row["quote_event_utc"], consensus_repo_created_utc=pin["repo_created_utc"])


def calendar_events(as_of: datetime, days: int, offline: bool = False) -> list[dict]:
    """Return [as_of, as_of + days) in UTC. Unfixed announcements use inclusive date bounds."""
    as_of = stamp(as_of)
    if days < 1:
        raise ValueError("Need at least one day")
    end = as_of + timedelta(days=days)
    metadata = pins()
    LIVE_STATUS.clear()
    calendar = {}
    observations = [(q, metadata[q["key"]]) for q in read("calendar_quotes.csv")]
    schedule = [r for r in read("calendar_schedule.csv")
                if max(stamp(metadata[r[k]]["commit_utc"]) for k in ("pin", "clock_pin")) <= as_of]
    # A dated decision protocol can distinguish the release from its press
    # conference. Apply it *before* judging new quote timestamps.
    for evidence in read("forward_clocks.csv"):
        if (evidence["event"]=="PH_BSP" and evidence["basis"]=="issuer_standard" and
                evidence["proposed_release_utc"] and stamp(evidence["capture_utc"]) <= as_of):
            for candidate in schedule:
                if (candidate["event"],candidate["release_date"]) == ("PH_BSP",evidence["release_date"]):
                    candidate.update(release_utc=evidence["proposed_release_utc"], indicative_utc="")
    published, conferences = set(), {}
    if not offline:
        for q, pin in live_feeds(as_of, metadata):
            if stamp(pin["commit_utc"]) > as_of:
                continue
            if q.get("update"):
                if stamp(q["capture_utc"]) > as_of:
                    continue
                key = q["event"], q["clock_utc"][:10]
                if q["update"] == "published":
                    published.add(key)
                elif key not in conferences or stamp(q["capture_utc"]) > conferences[key][0]:
                    conferences[key] = (stamp(q["capture_utc"]), q["clock_utc"], pin["url"])
                continue
            if pin["key"] != "gov":
                observations.append((q, pin))
                continue
            # Inspect neighbours even outside the display window so a reschedule past
            # the horizon suppresses its old date. Never displace another month's print.
            event, when = q["event"], stamp(q["release_utc"])
            neighbours = [r for r in schedule if r["event"] == event and r["release_utc"]
                          and abs(stamp(r["release_utc"]) - when) < timedelta(days=10)]
            if len(neighbours) > 1 or any(r["release_utc"] == q["release_utc"] for r in neighbours):
                continue
            if neighbours:
                schedule.remove(neighbours[0])
            metadata["current_gov"] = pin
            schedule.append(dict(event=event, release_date=iso(when)[:10], release_utc=iso(when),
                                 local_date=when.astimezone(ZoneInfo(ZONES[event[:2]])).date().isoformat(),
                                 status="scheduled", clock_basis="issuer_calendar_update", source=q["source"],
                                 pin="current_gov", clock_pin="current_gov", press_conference_utc="",
                                 indicative_utc="", previous_release_utc=neighbours[0]["release_utc"] if neighbours else None))
    # Process the whole feed before cutting the interval. This catches a reschedule
    # just beyond the horizon and prevents the discarded date from reappearing.
    def quote_order(pair):
        q, pin = pair
        return (-stamp(q["capture_utc"]).timestamp(), pin["url"], q["locator"])

    observations = sorted([(q, pin) for q, pin in observations
                           if max(stamp(pin["commit_utc"]), stamp(q["capture_utc"])) <= as_of], key=quote_order)
    proposals, seen = {}, set()
    for q, pin in observations:
        when, event = stamp(q["quote_event_utc"]), q["event"]
        key = (event, when.date())
        if any(e == event and abs((d - when.date()).days) < 10 for e, d in seen):
            continue
        seen.add(key)
        neighbours = [r for r in schedule if r["event"] == event and
                      abs((date.fromisoformat(r["release_date"]) - when.date()).days) < 10]
        if neighbours:
            old = neighbours[0]
            if (len(neighbours) != 1 or old["clock_basis"] not in {"rule", "prior_monthly_pattern", "calendar_only"}
                    or stamp(pin["commit_utc"]) <= stamp(metadata[old["pin"]]["commit_utc"])
                    or old["release_utc"] == iso(when)):
                continue
            schedule.remove(old)
        no_time = event == "JP_BOJ" or q.get("quote_clock") == "tentative"
        proposals[key] = (when, pin, neighbours[0]["release_utc"] if neighbours else None, no_time)
    for (event, day), (when, pin, previous, no_time) in proposals.items():
        source = "calendar_" + event + day.isoformat()
        metadata[source] = pin
        schedule.append(dict(event=event, release_date=day.isoformat(), release_utc="" if no_time else iso(when),
                             status="time_unfixed" if no_time else "provisional", clock_basis="calendar_only",
                             source=pin["url"], pin=source, clock_pin=source, previous_release_utc=previous,
                             local_date=when.astimezone(ZoneInfo(ZONES[event[:2]])).date().isoformat(),
                             press_conference_utc="", indicative_utc=iso(when) if no_time else ""))

    for row in schedule:
        ts, day = row["release_utc"], date.fromisoformat(row["release_date"])
        key = row["event"], row["release_date"]
        if key in published:
            continue
        if (as_of <= stamp(ts) < end if ts else as_of.date() <= day <= end.date()):
            row["release_utc"] = ts or None
            row["press_conference_utc"] = row["press_conference_utc"] or None
            row["conference_source"] = metadata["myfx"]["url"] if row["press_conference_utc"] else None
            if key in conferences and (not ts or stamp(conferences[key][1]) > stamp(ts)):
                _, row["press_conference_utc"], row["conference_source"] = conferences[key]
            row["indicative_utc"] = row["indicative_utc"].split("|") if row["indicative_utc"] else []
            row.setdefault("previous_release_utc", None)
            date_pin, clock_pin = metadata[row.pop("pin")], metadata[row.pop("clock_pin")]
            row.update(schedule_archive=date_pin["url"], schedule_commit_utc=date_pin["commit_utc"],
                       schedule_sha256=date_pin["sha256"], clock_source=clock_pin["url"],
                       clock_commit_utc=clock_pin["commit_utc"], clock_sha256=clock_pin["sha256"])
            calendar[row["event"], row["release_date"]] = row

    by_event = {}
    for q, pin in observations:
        ts, event = stamp(q["quote_event_utc"]), q["event"]
        key = (event, iso(ts)[:10])
        if key in calendar:
            if calendar[key]["release_utc"] is None:
                row = calendar[key]
                row["indicative_utc"] = sorted(set(row["indicative_utc"] + [iso(ts)]))
            record = _quote_info(q, pin, as_of, calendar[key]["release_utc"])
            if record:
                by_event.setdefault(key, {}).setdefault(record["consensus_provider"], record)

    for key, row in calendar.items():
        quotes = list(by_event.get(key, {}).values())
        row.update(consensus=None, capture_utc=None, consensus_timing="unavailable", capture_basis=None,
                   consensus_commit_utc=None, consensus_provider=None, consensus_source=None,
                   consensus_locator=None, consensus_sha256=None, consensus_period=None,
                   consensus_event_utc=None, consensus_repo_created_utc=None)
        if quotes:
            row.update(quotes[0])
        row["consensus_alternatives"] = [q for q in quotes[1:] if q["consensus"] != row["consensus"]]
        row["poll_history"] = []
    for poll in read("calendar_polls.csv"):
        key = (poll.pop("event"), poll.pop("release_date"))
        pin = metadata[poll.pop("pin")]
        if key not in calendar or max(stamp(pin["commit_utc"]), stamp(poll["capture_utc"])) > as_of:
            continue
        poll.update(agree=int(poll["agree"]), sample=int(poll["sample"]), rate_pct=float(poll["rate_pct"]),
                    commit_utc=pin["commit_utc"], source=pin["url"])
        calendar[key]["poll_history"].append(poll)
    return sorted(calendar.values(), key=lambda r: (r["release_utc"] or next(iter(r["indicative_utc"]), r["release_date"]),
                                                     r["event"]))
