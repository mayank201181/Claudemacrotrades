"""What is due in the coming days in the twenty or so countries of the desk, for Watch > Next 2 days.

One release can stand in several calendars, on different days. The order of trust for its day: a date read by hand from
the publisher (dates.csv), the public economic calendar when it already carries a consensus, the official dates (the
event library in supabase/migrations, the Countries tab, the IMF's release calendars), the public calendar without a
consensus, ForexFactory's week, and last our own estimate from past releases, which the page marks as estimated. A
calendar that names another day is kept in `also`. Standard library only.
"""
from __future__ import annotations

import csv
import json
import re
import time
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

HERE = Path(__file__).parent
RAW = "https://raw.githubusercontent.com/"
DESK = RAW + "mayank201181/Claudemacrotrades/"
TV = RAW + "worrawoot-git/economic-calendar/main/data.json"
FF = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"
IMF = ("https://dsbb.imf.org/api/report/getARCMetadataReportBase?clientLocPath=https%3A%2F%2Fdsbb.imf.org%2F{plan}"
       "%2Fcountry%2F{code}%2Fadvance-release-calendar-base&countryType={kind}&CountryCode={code}&CategoryCode=ARC"
       "&ContainerID=SDDS_ARCWeekaheadlink")
COUNTRY = dict(US="US", EU="Euro area", DE="Germany", FR="France", GB="United Kingdom", JP="Japan", CN="China",
               AU="Australia", CA="Canada", IN="India", KR="South Korea", TH="Thailand")
CCY = dict(USD="US", EUR="Euro area", GBP="United Kingdom", JPY="Japan", CNY="China", AUD="Australia", NZD="New Zealand",
           CAD="Canada", CHF="Switzerland")
# Read from the IMF at every run: the countries the public calendar leaves out, and three Asian ones as a second source.
IMF_PLAN = dict(IDN=("Indonesia", "sdds"), PHL=("Philippines", "sdds"), MYS=("Malaysia", "sdds"), SGP=("Singapore", "sdds"),
                KOR=("South Korea", "sdds"), THA=("Thailand", "sdds"), IND=("India", "sdds"),
                CHE=("Switzerland", "sdds-plus"), SWE=("Sweden", "sdds-plus"))
IMF_TYPE = {("Indonesia", "cpi"): "ID_CPI", ("Philippines", "cpi"): "PH_CPI", ("South Korea", "cpi"): "KR_CPI",
            ("Thailand", "cpi"): "TH_CPI", ("India", "cpi"): "IN_CPI", ("Switzerland", "cpi"): "CH_CPI"}
IMF_NAME = dict(cpi="consumer prices", ppi="producer prices", gdp="GDP", trade="goods trade", output="industrial output",
                jobs="unemployment")
ZONE = {"Indonesia": "Asia/Jakarta", "Philippines": "Asia/Manila", "Malaysia": "Asia/Kuala_Lumpur",
        "Singapore": "Asia/Singapore", "South Korea": "Asia/Seoul", "Thailand": "Asia/Bangkok", "India": "Asia/Kolkata",
        "Switzerland": "Europe/Zurich", "Sweden": "Europe/Stockholm", "Taiwan": "Asia/Taipei",
        "New Zealand": "Pacific/Auckland", "Norway": "Europe/Oslo"}
# The Countries tab's own names, for the releases the study covers.
DESK_TYPE = [("New Zealand", r"^Consumers price index", "NZ_CPI"), ("New Zealand", r"^Labour market statistics", "NZ_JOBS"),
             ("Taiwan", r"^Consumer Price Indices", "TW_CPI"), ("India", r"Consumer Price Index", "IN_CPI"),
             ("Switzerland", r"Consumer Prices", "CH_CPI"), ("Thailand", r"consumer prices", "TH_CPI"),
             ("South Korea", r"consumer prices", "KR_CPI")]
DESK_CB = {"Indonesia": "ID_BI", "Philippines": "PH_BSP", "Malaysia": "MY_BNM", "South Korea": "KR_BOK", "India": "IN_RBI",
           "Thailand": "TH_BOT", "Taiwan": "TW_CBC", "Switzerland": "CH_SNB", "Sweden": "SE_RIKS", "Norway": "NO_NORGES",
           "New Zealand": "NZ_RBNZ"}
DESK_KEEP = re.compile(r"price|GDP|trade|production|unemploy|labou?r|retail|national accounts|export", re.I)
# Consensus-calendar rows that are parts or repeats of another row, or auctions of bills.
SKIP = re.compile(r"Bill Auction|MBA |USDA|Overall Comprehensive|Bid-to-Cover|Total Accepted|EIA (Eth|Gas|Crude)|Core Inflation|"
                  r"Hesse|Saxony|Bavaria|Baden|Westphalia|Brandenburg|HICP|Final$|\(CNY\)|\bNSA\b|Rig Count|at Current Prices|"
                  r"Consumer Price Index$|Quarterly |Weightd|Participation Rate|(Full|Part) Time|Points$|ISM .* Employment|"
                  r"Unemployed Persons|Selling Price|Exchange Reserves|Factory Orders Consumer|Construction PMI|All-Sector|"
                  r"Car (Sales|Registrations)|Truck Sales|\*$", re.I)
# Lines of a release the study covers, printed with it: (type ends with, name).
PART = [("CPI", r"inflation|\bCPI\b"), ("PMI|CAIXIN", r"\bPMI\b"), ("TRADE|GOODS|EXPORTS", r"exports|imports|trade balance|balance of trade"),
        ("IP", r"industrial production|retail"), ("JOBS|NFP", r"unemployment|employment|earnings|payroll")]
SPEECH = {("USD", r"^Fed Chair(man|woman)? \w+ (Speaks|Testifies)$"): "US_CHAIR",
          ("JPY", r"^BOJ Gov \w+ Speaks$"): "JP_UEDA"}
NEAR = timedelta(days=3)        # two dates this close are one release, not two
TRUST = dict(hand=0, consensus=1, official=2, calendar=3, week=4, estimate=5)


def get(url, timeout=40, tries=3):
    for n in range(tries):
        try:
            with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=timeout) as f:
                return f.read(40_000_000)
        except OSError:
            if n == tries - 1:
                raise
            time.sleep(3 * (n + 1))


def study():
    return json.loads((HERE / "study.json").read_text())["types"]


def at(day, clock, tz):
    """A local day and clock time as UTC."""
    return datetime.combine(day, datetime.strptime(clock, "%H:%M").time(), ZoneInfo(tz)).astimezone(UTC)


def usual(types, key, day):
    return at(day, types[key]["time"], types[key]["tz"])


def number(value, row):
    """A figure with its unit, as the calendar prints it."""
    if value in (None, ""):
        return None
    if isinstance(value, str):
        return value.strip() or None
    unit = (row.get("unit") or "").strip()
    return f"{value:g}" + ("%" if unit == "%" else (row.get("scale") or "").strip())


# ---- the calendars ------------------------------------------------------------------------------------------------
def hand(types):
    with open(HERE / "dates.csv", newline="") as f:
        return [dict(type=r["type"], t=usual(types, r["type"], date.fromisoformat(r["date"])), trust="hand") for r in csv.DictReader(f)]


def tradingview(types, start, end, doc):
    names = {tuple(x): (key, i) for key, v in types.items() for i, x in enumerate(v["tv"])}
    out, other = [], []
    for r in doc["events"]:
        t = datetime.fromisoformat(r["date"].replace("Z", "+00:00"))
        if not start <= t <= end:
            continue
        hit = names.get((r["country"], r["title"]))
        if hit:
            cons = number(r.get("forecast"), r)
            out.append(dict(type=hit[0], t=t, cons=cons, prev=number(r.get("previous"), r), rank=hit[1],
                            trust="consensus" if cons else "calendar"))
        elif r["importance"] >= 0 and r["country"] in COUNTRY and not SKIP.search(r["title"]):
            other.append(dict(t=t, country=COUNTRY[r["country"]], name=r["title"].removesuffix(" Allotted at High"),
                              cons=number(r.get("forecast"), r)))
    return out, other


def forexfactory(types, start, end, doc):
    names = {tuple(x): key for key, v in types.items() for x in v["ff"]}
    out, other = [], []
    for r in doc:
        t = datetime.fromisoformat(r["date"]).astimezone(UTC)
        if not start <= t <= end:
            continue
        key = names.get((r["country"], r["title"])) or next(
            (v for (c, p), v in SPEECH.items() if c == r["country"] and re.match(p, r["title"])), None)
        if key:
            out.append(dict(type=key, t=t, cons=r.get("forecast") or None, prev=r.get("previous") or None, trust="week"))
        elif r["impact"] in ("Medium", "High") and r["country"] in CCY:
            other.append(dict(t=t, country=CCY[r["country"]], name=r["title"], cons=r.get("forecast") or None))
    return out, other


def library(types, folder):
    """The desk's event library: published dates carry a clock time, rule-derived ones only a day."""
    kinds = {c: key for key, v in types.items() for c in v["cal"]}
    row = re.compile(r"\('(\w+)',\s*'(\w+)',\s*'(\d{4}-\d\d-\d\d)',\s*(null|'[^']*'),\s*'[^']*',\s*(true|false)")
    dropped, out = set(), {}
    for path in sorted(Path(folder).glob("*event_cal*.sql")):
        text = path.read_text()
        for eid, kind, day, stamp, _ in row.findall(text):
            if kind in kinds:
                t = (usual(types, kinds[kind], date.fromisoformat(day)) if stamp == "null" else
                     datetime.fromisoformat(re.sub(r"([+-]\d\d)$", r"\1:00", stamp.strip("'"))).astimezone(UTC))
                out[eid] = dict(type=kinds[kind], t=t, trust="official")
        dropped |= set(re.findall(r"delete from dash\.event_cal where event_id = '(\w+)'", text))
    return [r for eid, r in out.items() if eid not in dropped]


def countries(types, doc, start, end):
    out, other = [], []
    for r in doc["cal"]:
        day, country = date.fromisoformat(r["d"]), r["c"]
        if country not in ZONE or not start.date() - timedelta(days=1) <= day <= end.date() + timedelta(days=1):
            continue
        key = (DESK_CB.get(country) if r["k"] == "cb" else
               next((k for c, p, k in DESK_TYPE if c == country and re.search(p, r["ev"], re.I)), None))
        clock = r.get("t")          # Singapore time; a row without one gets the release's usual time
        if key:
            out.append(dict(type=key, t=at(day, clock, "Asia/Singapore") if clock else usual(types, key, day), trust="official"))
        elif r["k"] == "data" and DESK_KEEP.search(r["ev"]) and len(r["ev"]) < 60:
            other.append(dict(t=at(day, clock or "12:00", "Asia/Singapore" if clock else ZONE[country]), country=country,
                              name=re.sub(r"^Price index: (\w+) prices$|: \w{3} \d{4}$", r"\1 prices" if r["ev"].startswith("Price") else "", r["ev"], flags=re.I),
                              **({} if clock else dict(allday=str(day)))))
    return out, other


def imf_kind(text):
    low = text.lower()
    return ("cpi" if re.search(r"consumer price", low) else "ppi" if re.search(r"producer price", low) else
            "gdp" if "national acc" in low else "trade" if "merchandise trade" in low else
            "output" if "production index" in low else "jobs" if low.endswith("unemployment") else None)


def imf(types, start, end, read=get, pause=1.5):
    """The IMF keeps each member's own release calendar: a day of the month under each of the twelve months. It turns
    away calls that come together, so they go one at a time, and a country it refused is asked again at the end."""
    out, other, failed, seen = [], [], [], set()
    todo = [(code, True) for code in IMF_PLAN]
    for code, again in todo:
        country, plan = IMF_PLAN[code]
        try:
            doc = json.loads(read(IMF.format(code=code, plan=plan, kind="SDDSPlus" if "plus" in plan else "SDDS")))
            for r in doc:
                kind = imf_kind(r["CategoryDesc"])
                for month, cell in enumerate(r["MonthValues"]):
                    if not (kind and cell and month):
                        continue
                    for text in re.findall(r"\d+", cell["Day"] or ""):
                        for year in {start.year, end.year}:
                            try:
                                day = date(year, month, int(text))
                            except ValueError:
                                continue
                            key = IMF_TYPE.get((country, kind))
                            t = usual(types, key, day) if key else at(day, "12:00", ZONE[country])
                            if not start - timedelta(hours=12) <= t <= end or (country, kind, day) in seen:
                                continue
                            seen.add((country, kind, day))
                            if key:
                                out.append(dict(type=key, t=t, trust="official"))
                            else:
                                other.append(dict(t=t, country=country, name=IMF_NAME[kind], allday=str(day)))
        except (OSError, ValueError, KeyError, TypeError):
            if again:
                todo.append((code, False))
            else:
                failed.append(country)
        time.sleep(pause)
    return out, other, failed


def workday(day):
    return day.weekday() < 5 and (day.month, day.day) not in ((1, 1), (12, 25))


def estimates(types, start, end):
    """Releases no calendar dates ahead, placed where they have fallen since 2024. The page says "date estimated".

    Taiwan's exports: the 8th, or the nearest working day (36 of 36 between the 7th and the 10th). Korea's exports: the 1st,
    holidays too. Spain's flash CPI: the second last working day of the month."""
    out, day = [], start.date() - timedelta(days=2)
    while day <= end.date() + timedelta(days=1):
        first = day.replace(day=1)
        last = (first + timedelta(days=32)).replace(day=1) - timedelta(days=1)
        work = [d for d in (last - timedelta(days=i) for i in range(9)) if workday(d)]
        eighth = min((first + timedelta(days=i) for i in range(5, 12) if workday(first + timedelta(days=i))),
                     key=lambda d: (abs(d.day - 8), d.day))
        for key, due in (("TW_EXPORTS", eighth), ("KR_EXPORTS", first), ("ES_CPI", work[1])):
            if day == due:
                out.append(dict(type=key, t=usual(types, key, day), trust="estimate"))
        day += timedelta(days=1)
    return out


# ---- one list ------------------------------------------------------------------------------------------------------
def merge(rows, start, end):
    """One row per release: the most trusted day, the consensus of whichever calendar has it."""
    by, out = defaultdict(list), []
    for r in rows:
        by[r["type"]].append(r)
    for key, found in by.items():
        found.sort(key=lambda r: (TRUST[r["trust"]], r.get("rank", 0), r["t"]))
        kept = []
        for r in found:
            twin = next((k for k in kept if abs(k["t"] - r["t"]) <= NEAR), None)
            if twin is None:
                kept.append(dict(type=key, t=r["t"], cons=r.get("cons"), prev=r.get("prev"), trust=r["trust"], also=set()))
                continue
            twin["cons"], twin["prev"] = twin["cons"] or r.get("cons"), twin["prev"] or r.get("prev")
            if r["t"].date() != twin["t"].date() and r["trust"] != "estimate" and abs(r["t"] - twin["t"]) > timedelta(hours=14):
                twin["also"].add(r["t"])
        out += [k for k in kept if start <= k["t"] <= end]
    return sorted(out, key=lambda r: (r["t"], r["type"]))


def plain(name):
    return re.sub(r"[^a-z]", "", name.lower())


def smaller(rows, start, end):
    """Every other release, once, in time order."""
    out, seen = [], set()
    kinds = {v: k for k, v in IMF_NAME.items()}
    for r in sorted(rows, key=lambda r: ("allday" in r, r["t"])):       # a row with a clock time first
        key = (r["country"], kinds.get(r["name"]) or imf_kind(r["name"]) or plain(r["name"]), r["t"].date())
        if start - timedelta(hours=12) <= r["t"] <= end and key not in seen:
            seen.add(key)
            out.append(r)
    return sorted(out, key=lambda r: (r["t"], r["country"], r["name"]))


def parts(small, rows, types):
    """Without the smaller releases that are only lines of a covered one, out at the same minute."""
    covered = {(types[r["type"]]["country"], r["t"], name) for r in rows for kind, name in PART
               if re.search(rf"_({kind})$", r["type"])}
    return [r for r in small if not any(c == r["country"] and t == r["t"] and re.search(name, r["name"], re.I)
                                        for c, t, name in covered)]


def collect(now, days, folder="supabase/migrations", read=get, pause=1.5):
    """(releases of the study, smaller releases, {source: state})."""
    types, start, end = study(), now - timedelta(hours=6), now + timedelta(days=days)
    rows, small, state = hand(types) + estimates(types, start, end) + library(types, folder), [], {}

    def tv():
        doc = json.loads(read(TV))
        age = now - datetime.fromtimestamp(doc["fetched"], UTC)
        if age > timedelta(hours=30):
            state["consensus calendar"] = f"{int(age.total_seconds() // 3600)} hours old"
        return tradingview(types, start, end, doc)
    for name, load in (("consensus calendar", tv),
                       ("ForexFactory", lambda: forexfactory(types, start, end, json.loads(read(FF)))),
                       ("Countries tab", lambda: countries(types, json.loads(read(DESK + "countries-data/countries.json")), start, end))):
        try:
            got, other = load()
            rows, small = rows + got, small + other
            state.setdefault(name, "ok")
        except (OSError, ValueError, KeyError, TypeError) as exc:
            state[name] = "missing"
            print(name, "failed:", type(exc).__name__)
    got, other, failed = imf(types, start, end, read, pause)
    # The Countries tab carries the IMF's days too, collected earlier: use its copy only where today's call failed.
    live = {c for c, _ in IMF_PLAN.values()} - set(failed)
    small = [r for r in small if "allday" not in r or r["country"] not in live] + other
    state["IMF calendars"] = "ok" if not failed else "missing for " + ", ".join(failed)
    found = merge(rows + got, start, end)
    return found, parts(smaller(small, start, end), found, types), state
