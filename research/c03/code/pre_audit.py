"""Offline audit of the survey ledger. No pricing inputs or network calls.

Read the cache built by the three event readers and compare the published ledger
to explicit fields in the raw survey files. Recompute selection, surprise units,
scales and standardized values independently of the production ledger.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timedelta, UTC
from decimal import Decimal
from hashlib import sha256
from io import BytesIO, StringIO
import json
from math import isclose
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile
from zoneinfo import ZoneInfo

from design import BANKS, CUTOFF, EVENTS

HERE = Path(__file__).parent
LIMIT = datetime.fromisoformat(CUTOFF)
CITIES = dict(US="America/New_York", CA="America/Toronto", EA="Europe/Brussels",
              GB="Europe/London", JP="Asia/Tokyo", AU="Australia/Sydney", NZ="Pacific/Auckland",
              CN="Asia/Shanghai", KR="Asia/Seoul", IN="Asia/Kolkata", ID="Asia/Jakarta",
              PH="Asia/Manila", TH="Asia/Bangkok", TW="Asia/Taipei", NO="Europe/Oslo",
              SE="Europe/Stockholm", CH="Europe/Zurich")
RESET = {("JP_BOJ", "2016-01-29"), ("JP_BOJ", "2024-03-19"), ("CH_SNB", "2019-06-13")}
PERIOD = re.compile(r"\s+\((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|Q[1-4])\)$")


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def require(condition, where):
    if not condition:
        raise ValueError(f"Survey audit failed at {where}")


def clock(s):
    t = datetime.fromisoformat(s)
    require(t.tzinfo is not None, s)
    return t.astimezone(UTC)


def equal(text, target, key):
    if target is None:
        require(text == "", key)
    else:
        require(text != "" and isclose(float(text), float(target), rel_tol=1e-10, abs_tol=0), key)


def native(event):
    if event in BANKS:
        return "bp", 10, "%"
    if event in {"AU_EMP", "CA_EMP", "US_NFP"}:
        return "k_jobs", 100 if event == "US_NFP" else 10, "K"
    if event in {"US_ISM", "CN_PMI"}:
        return "index_pt", 1, ""
    if event == "CN_TRADE":
        return "USD_bn", 10, "B"
    return "pp", 0.1, "%"


def news_quote(event, text):
    # Require the reported poll or explicit majority, including the result
    # implied by the poll. Other house views in the same story cannot qualify.
    patterns = {
        "ID_BI": r"Reuters poll of 29 economists .{1,90}15 expecting .{1,90}stay at ([\d.]+) percent",
        "PH_BSP": r"all 27 economists in the Reuters poll expected 25 basis points.{1,320}hike to ([\d.]+) percent",
        "IN_CPI": r"Reuters poll median of ([\d.]+)%",
        "PH_CPI": r"([\d.]+) percent median forecast in a Reuters poll",
        "TW_EXPORTS": r"台灣 11 月出口 44\.8% 年增低於 Reuters 調查 ([\d.]+)%",
    }
    match = re.search(patterns[event], text, re.I | re.S)
    require(match, f"Poll evidence for {event}")
    return match[1] + "%"


def raw_field(r, file, titles):
    """Index the raw source, independent of the original extraction code."""
    event, name, loc = r["event"], r["source"], r["locator"]
    at = clock(r["release_utc"])
    if name.endswith(".md"):
        return news_quote(event, file.splitlines()[int(loc.split("=")[1])-1])
    if name.endswith(".csv"):
        row = file[int(re.search(r"\d+", loc)[0])]
        if name == "gb_events.csv":
            title = row[3]
            if (event, title) in {("JP_BOJ", "Overnight Call Rate"), ("CH_SNB", "Libor Rate")}:
                title = titles[event]["ff"]
            if event == "AU_CPI_Q" and title == "CPI m/m" and r["release_local_date"] < "2025-11":
                title = "CPI q/q"
            require((row[1], title) == (titles[event]["ccy"], titles[event]["ff"]), (name, loc))
            require(clock(row[0]) == clock(r["source_event_utc"]), (name, loc, "FF clock"))
            return row[5]
        if name == "regular.csv":
            require(row["Currency"] == "GBP" and "Average Earnings ex Bonus" in row["Event"]
                    and row["DateTime"][:10].replace("/", "-") == r["release_local_date"], loc)
        elif name == "rellis.csv":
            require(row["event"] == "Average Earnings excl. Bonus" and row["date"] == "2020-08-11", loc)
            return row["consensus"] + "%"
        elif name == "GBP_20240321.csv":
            m = re.search(r"服务业CPI通胀年率.*?共识：([.\d]+%)", row["content"])
            require(m and event == "GB_SERVICES", loc)
            return m[1]
        else:
            title = PERIOD.sub("", row["Event"].strip())
            require(row["Cur."] == titles[event]["ccy"] and title in titles[event]["investing"].split("|"),
                    (name, loc, "Investing label"))
            t = clock(row["Date"] + "T" + row["Time"] + "+08:00")
            # A retrospective poll can have a rounded time when the actual
            # comes from a different file. Do not grant this to strict quotes.
            cross_feed = event in {"JP_BOJ", "CN_TRADE"} and r["actual_source"] != name
            require((t == at or cross_feed and abs(t-at) <= timedelta(minutes=5)) and
                    (not r.get("survey_source_utc") or t == clock(r["survey_source_utc"])),
                    (name, loc, "Investing clock"))
        return row["Forecast"]
    if name.startswith("quark-"):
        q, = [x for x in file["events"] if x["id"] == loc]
        require(clock(q["datetime"]) == at and q["country"] == titles[event]["ccy"]
                and q["title"] == titles[event]["ff"], loc)
        return q["consensus"]
    i = int(re.search(r"\d+", loc)[0])
    if name.startswith("calendar-"):
        q = file["body"]["result"][i]
        require(q["country"] == "GB" and q["unit"] == "%" and clock(q["date"]) == at, loc)
        return str(q["forecast"]) + "%"
    if name.startswith(("te-", "indiate-")):
        q = (file["events"] if isinstance(file, dict) else file)[i]
        t = datetime.strptime(q["date"]+" "+q["time"], "%Y-%m-%d %I:%M %p").replace(tzinfo=UTC)
        require(q.get("iso", "IN") == event[:2] and t == at, loc)
        return q["consensus"]
    if name.startswith("fmp-"):
        q = file[i]
        require(q["country"] == event[:2] and clock(q["date"]+"+00:00") == at, loc)
        return str(q["estimate"]) + q["unit"]
    require(name.startswith(("wire-", "fj-")), name)
    q = file[i]
    published = clock(q["published_at"])
    require(timedelta(0) <= published - at < timedelta(minutes=2) and
            published <= clock(q["fetched_at"]) == clock(r["capture_utc"]), (name, loc, "dispatch"))
    m = re.search(r"\(Forecast ([-+.\d%]+), Previous", q["headline"])
    if not m and event == "KR_BOK":
        m = re.search(r"base rate .+? poll ([.\d]+%)", q["headline"])
    require(m, (name, loc, "forecast"))
    return m[1]


def audit_backfiles(cache, rows):
    """Check exact release archive fields, units, revision clocks and file hashes."""
    manifests = [
        (cache/"research/c02/consensus/sources.csv", cache/"raw"),
        (HERE/"asia_xau.csv", cache/"raw"), (HERE/"g10_pins.csv", cache/"g10"),
        (HERE/"asia_extra.csv", cache/"asia/extra")]
    sources = {p["file"]: (p, root) for manifest, root in manifests for p in read(manifest)}
    titles = {x["event"]: x for x in read(HERE/"pre_titles.csv")}
    groups = defaultdict(list)
    for r in rows:
        if r["consensus"]:
            groups[r["source"]].append(r)
    for name, group in groups.items():
        pin, root = sources[name]
        raw = (root/name).read_bytes()
        require(sha256(raw).hexdigest() == pin["sha256"], name)
        if name == "gb_events.csv":
            file = [None] + list(csv.reader(StringIO(raw.decode("utf-8-sig"))))
        elif name.endswith(".csv"):
            encoding = "latin1" if name == "rellis.csv" else "utf-8-sig"
            file = [None, None] + list(csv.DictReader(StringIO(raw.decode(encoding))))
        else:
            file = json.loads(raw) if name.endswith(".json") else raw.decode("utf-8-sig")
        for r in group:
            key = name, r["locator"], r["event"]
            captured, commit = clock(r["capture_utc"]), clock(r["commit_utc"])
            require(captured.replace(microsecond=0) <= commit == clock(pin["commit_utc"]) <= LIMIT, key)
            if pin["kind"] not in {"wire", "fj"}:
                require(captured == clock(pin["snapshot_utc"]), (key, "capture"))
            field = raw_field(r, file, titles)
            m = re.fullmatch(r"<?([+\-\d,.]+)([%KB]?)", field)
            require(m and m[2] == native(r["event"])[2]
                    and Decimal(m[1].replace(",", "")) == Decimal(r["consensus"]), (key, "survey"))
    return sum(map(len, groups.values())), {k: sources[k][0]["sha256"] for k in groups}


def audit_capture(cache, pin, rows):
    """Recover snapshot clocks from verified bytes. Git clocks come from the frozen revision index."""
    def data(digest, name):
        path = cache/"raw"/name if name else cache/"pre/raw"/digest
        if not path.is_file():
            path = cache/"pre/raw"/digest
        raw = path.read_bytes()
        require(sha256(raw).hexdigest() == digest, (pin["url"], "digest"))
        return raw

    name, kind = pin["c02_file"], pin["kind"]
    raw = data(pin["sha256"], name)
    committed = clock(pin["commit_utc"])
    captured, basis, per_event = committed, "git_commit", {}
    if pin["sidecar_sha256"]:
        meta = json.loads(data(pin["sidecar_sha256"], "meta-"+name if name else ""))
        require(meta["sha256"] == pin["sha256"], "FF sidecar")
        captured, basis = clock(meta["checkedAt"]), "checked_at"
    elif kind == "te_xlsx":
        with ZipFile(BytesIO(raw)) as z:
            doc = ET.fromstring(z.read("docProps/core.xml"))
        captured, basis = clock(doc.findtext("{*}modified")), "workbook_modified"
        require(clock(doc.findtext("{*}created")) <= captured, pin["url"])
    elif kind == "wscn":
        basis = "DTSTAMP"
        for block in raw.decode("utf-8-sig").replace("\r", "").split("BEGIN:VEVENT")[1:]:
            uid = re.search(r"\nUID:([^\n]+)", block)
            stamp = re.search(r"\nDTSTAMP:([^\n]+)", block)
            if uid and stamp:
                per_event[uid[1]] = clock(stamp[1])
    elif kind == "te":
        local = datetime.strptime(pin["url"].split("/")[-1][:15], "%Y-%m-%d_%H%M")
        captured, basis = local.replace(tzinfo=ZoneInfo("Asia/Manila")).astimezone(UTC), "PHT_filename"
    elif kind == "te_india":
        doc = json.loads(raw)
        captured, basis = clock(doc["captured_at"]), "row_updated_at"
        per_event = {str(x["id"]): clock(x["updated_at"]) for x in doc["events"] if x.get("updated_at")}
        require(captured.replace(microsecond=0) <= committed, pin["url"])
    elif kind in {"myfxbook", "qff"}:
        captured, basis = clock(json.loads(raw)["updated_at"]), "updated_at"
    else:
        require(kind in {"ff_json", "ff_ny", "ff_monthly", "ff_tv", "ff_xml", "ff_ics",
                         "fx678", "inv_pre", "rv", "tv_json"}, kind)
    for r in rows:
        if kind in {"wscn", "te_india"}:
            expected = per_event[r["locator"]]
            if kind == "te_india":
                require(expected <= captured, r["locator"])
        else:
            expected = captured
        require(r["clock_basis"] == basis and clock(r["capture_utc"]) == expected, (name, r["locator"]))


def pre_index(cache):
    pins = {p["url"]: p for p in read(HERE/"pre_pins.csv")}
    by_time, by_source = defaultdict(list), defaultdict(list)
    seen = set()
    for q in read(cache/"prerelease.csv"):
        e, t, src = q["event"], clock(q["release_utc"]), q["source"]
        key = e, t, src
        require(key not in seen and q["actual_field"] in {"absent", "blank"}, key)
        seen.add(key)
        require(all(q[k] == pins[src][k] for k in ("kind", "commit_utc", "repo_created_utc", "sha256")), key)
        c, g, created = (clock(q[k]) for k in ("capture_utc", "commit_utc", "repo_created_utc"))
        require(created <= c and c.replace(microsecond=0) <= g and t <= LIMIT, key)
        require(all(timedelta(0) < t-x <= timedelta(days=7) for x in (c, g)), key)
        by_time[e, t].append(q)
        by_source[src].append(q)
    require(by_source.keys() == pins.keys(), "Missing snapshot files")
    for src, group in by_source.items():
        audit_capture(cache, pins[src], group)
    return by_time


def scale_check(r, prefix, t, current, history):
    try:
        start = t.replace(year=t.year-3)
    except ValueError:
        start = t.replace(year=t.year-3, day=28)
    values = [x for date, x in history if start <= date < t]
    n = len(values)
    key = (r["event"], t, prefix)
    require(int(r[prefix+"scale_n"]) == n, (key, "scale count"))
    sd = None
    if n >= 8:
        avg = sum(values) / n
        sd = (sum((x-avg)**2 for x in values)/(n-1)).sqrt()
    equal(r[prefix+"sd_3y"], sd, (key, "dispersion"))
    equal(r[prefix+"z"], current/sd if sd and current is not None else None, (key, "z"))
    if current is not None:
        history.append((t, current))


def audit(cache, path):
    quotes = pre_index(cache)
    archives = read(cache/"g10_events.csv") + read(cache/"asia_events.csv")
    from published import supplement, POLL_FILE
    originals = {(r["event"],r["release_local_date"]): r for r in archives}
    news = {(r["event"],r["local_date"]): r for r in read(HERE/POLL_FILE)}
    records = read(path)
    overrides = {(x["event"],x["release_date"]): x for x in read(HERE/"clock_exceptions.csv")}
    timed = []
    for item in supplement(archives):
        key = item["event"],item["release_local_date"]
        override = overrides.get(key)
        if override:
            require(override["archive_utc"] == item["release_utc"], (key, "original clock"))
            if not override["release_utc"]:
                require(override["basis"].startswith("unresolved") and not item["consensus"],(key,"exclusion"))
                overrides.pop(key)
                continue
        if item["release_utc"] or override:
            timed.append(item)
    vintages = {(r["event"], r["release_local_date"]): r for r in timed}
    require(len(vintages) == len(timed) == len(records), "Release count or duplicate day")
    require({r["event"] for r in records} == set(EVENTS), "Event universe")
    n, hashes = audit_backfiles(cache, [r for r in timed if r["source"] != POLL_FILE])
    hashes[POLL_FILE] = sha256((HERE/POLL_FILE).read_bytes()).hexdigest()
    counts, histories = Counter(), defaultdict(list)
    for r in sorted(records, key=lambda x: x["release_utc"]):
        e, day, t = r["event"], r["release_local_date"], clock(r["release_utc"])
        key = e, day
        require(key in vintages, (key, "unexpected or duplicate release"))
        a = vintages.pop(key)
        if a["source"] == POLL_FILE:
            doc = news.pop(key)
            previous = originals.get(key)
            require(previous is None or not previous["consensus"],"Superseded archive survey")
            require(r["archive_consensus"]==doc["consensus"] and r["archive_utc"]==doc["release_utc"] and
                    r["article_url"]==doc["url"] and r["archive_capture_utc"]==doc["reviewed_utc"] and
                    r["article_published_utc"]==doc["published_utc"] and
                    r["article_published_day"]==doc["published_day"] and r["reported_survey"]==doc["provider"]
                    and r["archive_commit_utc"]=="" and r["archive_status"]=="published_poll", (key,"article"))
            require((clock(doc["published_utc"]) <= LIMIT if doc["published_utc"] else
                     (doc["published_day"] < LIMIT.date().isoformat() if doc["published_day"] else
                      (doc["provider"] in {"FXBus","TradingCharts"} and
                       r["capture_basis"]=="retrospective_calendar_review"))) and
                    clock(doc["reviewed_utc"])>LIMIT, (key,"publication time"))
            require(r["quote_source"] != POLL_FILE or r["timing"]=="retrospective", (key,"historical quote"))
            n += 1
        if key==("ID_BI","2016-08-19"):
            require(r["archive_raw_quote_before_poll"]=="" and Decimal(r["consensus"])==Decimal("5.25")
                    and r["archive_source"]==POLL_FILE and r["timing"]=="retrospective", "Comparable BI quote")
        if key==("PH_BSP","2016-06-23") and a["source"]==POLL_FILE:
            require(r["archive_raw_quote_before_poll"]=="4.00%" and Decimal(r["consensus"])==3
                    and r["article_published_day"]>"2016-06-03", "Obsolete RRP quote")
        require(t <= LIMIT and t.astimezone(ZoneInfo(CITIES[e[:2]])).date().isoformat() == day, key)
        require(r["archive_utc"] == a["release_utc"] and r["archive_status"] == a["archive_status"], key)
        equal(r["actual"], Decimal(a["actual"]) if a["actual"] else None, (key, "print"))
        require(r["raw_archive_consensus"] == a["raw_consensus"] and
                r["raw_archive_actual"] == a["raw_actual"], (key, "verbatim fields"))
        require(r["unscheduled"] == a["unscheduled"], (key, "meeting status"))
        sample = "warmup" if t.year < 2012 else "development" if t.year < 2022 else "holdout"
        require(r["sample"] == sample, (key, "split"))
        if key in overrides:
            exception = overrides.pop(key)
            require(r["calendar_file"] == "clock_exceptions.csv" and r["calendar_locator"] == exception["url"]
                    and r["clock_basis"] == exception["basis"] and t == clock(exception["release_utc"])
                    and clock(exception["captured_utc"]) > t, (key,"override"))
        elif t != clock(a["release_utc"]):
            official = {"BLS_schedule", "BEA_schedule", "Census_schedule", "ONS_schedule",
                        "ALFRED_date_C01_clock"}
            require(r["clock_basis"] in official and r["calendar_file"] and r["calendar_locator"]
                    and abs(t-clock(a["release_utc"])) < timedelta(hours=5), (key,"clock"))
        for k in ("consensus", "source", "locator", "capture_utc", "commit_utc"):
            require(r["archive_"+k] == a[k], (key, k))
        blocked = (key in RESET or a["unscheduled"] == "1" or a["archive_status"] in
                   {"target_switch", "instrument_reset_no_comparable_poll", "no_rate_target",
                    "emergency_no_verified_poll"})
        if blocked:
            require(not a["consensus"], (key, "incomparable quote"))
        pool = [] if blocked else quotes.get((e, t), [])
        if pool:
            latest = max(clock(q["capture_utc"]) for q in pool)
            winner = min((q for q in pool if clock(q["capture_utc"]) == latest),
                         key=lambda q: (q["source"], q["locator"]))
        else:
            winner = a
        expected = winner["consensus"]
        timing = "pre_release" if pool else "retrospective" if expected else "missing"
        require(r["consensus"] == expected and r["timing"] == timing, (key, "quote choice"))
        require(int(r["qualifying_quotes"]) == len(pool) and int(r["distinct_pre_values"]) ==
                len({Decimal(q["consensus"]) for q in pool}), (key, "alternative count"))
        for k in ("source", "locator", "capture_utc", "commit_utc"):
            label = "quote_"+k if k in {"source", "locator"} else k
            require(r[label] == (winner[k] if expected else ""), (key, label))
        basis = winner["clock_basis"] if pool else winner["capture_basis"] if expected else ""
        require(r["capture_basis"] == basis, (key, "capture basis"))
        if not pool:
            require(r["quote_sha256"] == (hashes[a["source"]] if expected else ""), (key, "pin"))
        for k in ("actual_field", "period", "title"):
            require(r["quote_"+k] == (winner[k] if pool else ""), (key, k))
        if pool:
            require(r["quote_sha256"] == winner["sha256"] and
                    r["repo_created_utc"] == winner["repo_created_utc"], (key, "strict pin"))
        unit, step, _ = native(e)
        require(r["surprise_unit"] == unit and float(r["step"]) == step, (key, "units"))
        factor = 100 if e in BANKS else 1
        x = (Decimal(a["actual"])-Decimal(expected))*factor if expected and a["actual"] else None
        gap = (Decimal(expected)-Decimal(a["consensus"]))*factor if pool and a["consensus"] else None
        equal(r["surprise"], x, (key, "surprise"))
        equal(r["pre_minus_archive"], gap, (key, "vintage gap"))
        scale_check(r, "", t, x, histories[e, "all"])
        scale_check(r, "pre_", t, x if pool else None, histories[e, "strict"])
        counts[timing] += 1
        if e in BANKS and expected and Decimal(expected) == 0:
            counts["zero_rate_quotes"] += 1
    require(not vintages and not news and not overrides, "Omitted releases")
    print(f"Verified {n} archive quotes in {len(hashes)} files, {len(records)} timed releases, "
          f"{counts['pre_release']} exact pre-release matches and {counts['zero_rate_quotes']} "
          "zero-rate forecasts. Both rolling histories reconcile.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--input", type=Path, required=True)
    args = p.parse_args()
    audit(args.cache, args.input)
