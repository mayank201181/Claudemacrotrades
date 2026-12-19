"""Derived DTCC smile and event windows. Only the aggregate snapshot leaves Vol."""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
from datetime import date, datetime, time, timedelta, timezone
from functools import lru_cache
from math import isfinite, sqrt
from pathlib import Path
from statistics import median
from zoneinfo import ZoneInfo

from scripts.events48h.build import ROW
from . import dtcc
from .engine import num
from .print_mix import weekdays_back

DAY = timedelta(days=1)
WEEK = 7 * DAY
MIN_N = 3
MIN_HISTORY = 20
ROOT = Path(__file__).resolve().parents[1]
TYPES = {"US_FOMC_DECISION": "FOMC", "US_CPI": "US CPI", "JP_BOJ": "BoJ", "EZ_ECB": "ECB"}
CURRENCY = {"FOMC": "USD", "US CPI": "USD", "BoJ": "JPY", "ECB": "EUR"}
ZONES = {"USD": "America/New_York", "JPY": "Asia/Tokyo", "EUR": "Europe/Berlin"}


def _event(name, day, stamp=None, timing="date_only"):
    zone = ZoneInfo(ZONES[CURRENCY[name]])
    # A date-only announcement ceases to be safely prospective at local midnight.
    cutoff = stamp or datetime.combine(day, time(), zone)
    if (cutoff.tzinfo is None or cutoff.astimezone(zone).date() != day
            or timing not in ("exact", "standard_time", "date_only")
            or (stamp is None) != (timing == "date_only")):
        raise ValueError("Inconsistent event clock")
    return dict(name=name, date=str(day), cutoff_utc=cutoff.astimezone(timezone.utc).isoformat(), timing=timing)


@lru_cache(maxsize=1)
def calendar():
    """Read verified public schedule rows as text. No database or release outcomes."""
    # Event Library 032 includes the publisher URL and verification result
    # beside each date. Exclude proxies, the FOMC strategy meeting and minutes.
    rows = []
    source = ROOT / "supabase/migrations/032_event_cal_2027.sql"
    for line in source.read_text(encoding="utf8").splitlines():
        m = ROW.match(line)
        if not m or m[2] not in TYPES or m[6] != "false" or "'verified " not in line:
            continue
        stamp = None if m[4].lower() == "null" else datetime.fromisoformat(m[4].strip("'"))
        rows.append(_event(TYPES[m[2]], date.fromisoformat(m[3]), stamp, m[5].strip("'")))
    if Counter(r["name"] for r in rows) != {"FOMC": 7, "US CPI": 12, "BoJ": 8, "ECB": 8}:
        raise ValueError("Incomplete issuer calendar")
    # Countries has December and independently sourced early-2027 dates.
    # Its fields carry source URLs and issuer time zones, including BLS clocks.
    banks = {"United States": "FOMC", "Japan": "BoJ", "Euro area": "ECB"}
    with (ROOT / "countries/cb_meetings.csv").open(encoding="utf8", newline="") as f:
        country = [_event(banks[r["country"]], date.fromisoformat(r["decision_date"]))
                   for r in csv.DictReader(f) if r["country"] in banks and r["event_type"] == "policy decision"
                   and r["source_url"] and r["decision_date"]]
    with (ROOT / "countries/calendar.csv").open(encoding="utf8", newline="") as f:
        for r in csv.DictReader(f):
            if r["country"] == "United States" and r["indicator"] == "cpi_yoy" and r["source_url"]:
                day = date.fromisoformat(r["release_date"])
                stamp = datetime.combine(day, time.fromisoformat(r["release_time_local"]), ZoneInfo(r["tz"]))
                country.append(_event("US CPI", day, stamp, "exact"))
    dates = {(r["name"], r["date"]): r for r in rows}
    for r in country:
        if r["date"].startswith("2026-12-"):
            rows.append(r)
        elif r["date"].startswith("2027-"):
            official = dates[r["name"], r["date"]]
            if r["timing"] == "exact" and official["cutoff_utc"] != r["cutoff_utc"]:
                raise ValueError("Conflicting release times")
    if (len({(r["name"], r["date"]) for r in rows}) != len(rows)
            or Counter(r["name"] for r in rows if r["date"].startswith("2026-12-")) !=
            dict.fromkeys(CURRENCY, 1)):
        raise ValueError("Missing or duplicate event")
    return sorted(rows, key=lambda r: (r["date"], r["name"]))


def schedule(day):
    # Include the 1W bucket's tail to detect a second event after day seven.
    if day < date(2026, 12, 1) or day + dtcc.BUCKETS[5][1] * DAY > date(2027, 12, 31):
        return "unsupported", [], []
    try:
        rows = calendar()
    except (ValueError, TypeError, KeyError, OSError, csv.Error):
        return "unverified", [], []
    end = str(day + WEEK)
    return ("verified", [r for r in rows if str(day) < r["date"] <= end],
            [r for r in rows if end < r["date"] <= str(day + dtcc.BUCKETS[5][1] * DAY)])


def _receipt(mix, stamp):
    name = stamp + ".json.gz"
    p = mix.root / "days" / name
    if stamp in mix.partial or not p.is_file():
        return
    doc = dtcc.read_json(p)
    if "wings" not in doc:
        extra = mix.root / "wing_replay" / name
        if not extra.is_file():
            return
        updated = dtcc.read_json(extra)
        if doc.get("source_sha256") and updated.get("source_sha256") != doc["source_sha256"]:
            return
        doc = updated
    if (doc.get("version") == dtcc.VERSION and doc.get("date") == stamp and doc.get("raw", 0) > 0
            and isinstance(doc.get("spot_gaps"), list) and isinstance(doc.get("wings"), dict)
            and isinstance(doc.get("atm"), dict)):
        return doc


def _groups(doc, symbols):
    gaps = set(doc["spot_gaps"])
    groups = defaultdict(lambda: ([], [], [], []))
    for field in ("wings", "atm"):
        for symbol in symbols.intersection(doc[field]):
            for iv, days, ndo, forward, delta in doc[field][symbol]:
                if (type(days) is not int or days not in dtcc.BY_DTE or ndo not in (0, 1) or forward not in (0, 1)
                        or not isfinite(iv) or not .5 <= iv <= 150 or not isfinite(delta)):
                    raise ValueError("Invalid private sample")
                tenor = dtcc.BY_DTE[days]
                if f"{symbol}/{tenor}" in gaps:
                    continue
                calls, puts, centre, atm = groups[symbol, tenor, bool(ndo), bool(forward), days]
                if field == "wings" and dtcc.tape.wing_25(delta):
                    (calls if delta > 0 else puts).append(iv)
                elif field == "atm" and .35 <= abs(delta) <= .65:
                    atm.append(iv)
                    if .40 <= round(abs(delta), 6) <= .60:
                        centre.append(iv)
    return groups


def _weighted(pairs):
    """Median with integer frequency weights, without expanding the sample."""
    ranks = sum(n for _, n in pairs)
    left, right = (ranks - 1) // 2, ranks // 2
    a = None
    for value, n in sorted(pairs):
        left -= n
        right -= n
        if left < 0 and a is None:
            a = value
        if right < 0:
            return (a + value) / 2


def _week(daily, day):
    """Match expiry *before* pooling. No call, put or centre crosses report dates."""
    strata = defaultdict(list)
    for stamp in weekdays_back(day, 5):
        for (symbol, tenor, ndo, forward, _), (calls, puts, centre, _) in daily.get(stamp, {}).items():
            if not (calls and puts):
                continue
            c, p = median(calls), median(puts)
            key = symbol, tenor, ndo, forward
            strata[key + ("rr",)].append((stamp, c - p, len(calls), len(puts)))
            if centre:
                strata[key + ("bf",)].append((stamp, (c+p)/2 - median(centre), len(calls), len(puts), len(centre)))
    for key, rows in strata.items():
        if rows[0][0] != str(day):
            continue  # require a matched group today, including for each historical endpoint
        weights = [(r[1], min(r[2:])) for r in rows]
        counts = [sum(col) for col in zip(*(r[2:] for r in rows))]
        yield key, dict(start=rows[-1][0], n=sum(n for _, n in weights),
                        n_call=counts[0], n_put=counts[1], n_atm=counts[2] if len(counts) == 3 else None,
                        estimate=num(_weighted(weights)))


def _compare(value, prior, day, *, move=False):
    """Rank against strictly earlier samples, retaining negative excess in the null."""
    n = len(prior)
    missing = dict(value=None, p=None, prior_n=n, change=None)
    if value is None:
        return dict(missing, state="thin")
    if move and value < 0:
        return dict(missing, state="negative")
    # A negative last-week variance has no real-valued move to subtract.
    ref = prior.get(day - WEEK)
    level = sqrt(value) if move else value
    delta = None if ref is None or (move and ref < 0) else num(level - (sqrt(ref) if move else ref))
    if n < MIN_HISTORY and delta is None:
        return dict(missing, state="history")
    p = None
    if n >= MIN_HISTORY:
        p = num(100 * sum((x < value) + .5 * (x == value) for x in prior.values()) / n)
    return dict(state="ok", value=num(level), p=p, prior_n=n, change=delta)


def _smiles(daily, day):
    current = dict(_week(daily, day))
    prior = defaultdict(dict)
    # Compare like windows ending on this weekday. No observations overlap.
    for i in range(1, 105):
        previous = day - i * WEEK
        if str(previous) not in daily:
            continue
        for key, sample in _week(daily, previous):
            if key in current and sample["n"] >= MIN_N:
                prior[key][previous] = sample["estimate"]
    rows = []
    for key, r in current.items():
        symbol, tenor, ndo, forward, metric = key
        v = r.pop("estimate")
        rows.append(dict(symbol=symbol, tenor=tenor, ndo=ndo, basis="forward" if forward else "spot",
                         date=str(day), metric=metric, **r, **_compare(v if r["n"] >= MIN_N else None, prior[key], day)))
    return sorted(rows, key=lambda r: (r["symbol"], r["tenor"], r["ndo"], r["basis"], r["metric"]))


def _term(groups, symbol, lo, hi):
    """Pair actual expiries in the two ATM buckets. Never fit missing tenors."""
    samples = defaultdict(lambda: ([], []))
    for (sym, tenor, ndo, fwd, dte), (_, _, _, values) in groups.items():
        if sym == symbol and values and (tenor == 21 or (tenor == 5 and lo < dte < hi)):
            samples[ndo, fwd][int(tenor == 21)].append((dte, median(values), len(values)))
    for key, (front, back) in samples.items():
        info = {}
        for label, quotes in (("week", front), ("month", back)):
            days = [q[0] for q in quotes]
            info[label+"_n"] = sum(q[2] for q in quotes)
            info[label+"_min"] = min(days, default=None)
            info[label+"_max"] = max(days, default=None)
        if min(info["week_n"], info["month_n"]) < MIN_N:
            yield key, info, None, "thin"
            continue
        # V(T)=b*T+J². Annual vol in points and T in ACT/365 give J² in
        # percent squared. Compute each expiry-pair solution, then aggregate.
        base, jump = [], []
        for s, short, n in front:
            for l, long, m in back:
                base.append(((l * long**2 - s * short**2) / (l - s), n * m))
                jump.append((s * l * (short**2 - long**2) / ((l - s) * 365), n * m))
        if _weighted(base) < 0:
            yield key, info, None, "inverted"
        else:
            yield key, info, _weighted(jump), "ok"


def _moves(daily, day, symbols, events, tail, now):
    rows = []
    for symbol in sorted(symbols):
        relevant = lambda r: CURRENCY[r["name"]] in (symbol[:3], symbol[3:])
        targets = [r for r in events if relevant(r)]
        if not targets:
            continue
        # Conservative with date-only expiries, including NY10 before FOMC.
        # Require all events in the week and none in the bucket's 8–10d tail.
        lo = max((date.fromisoformat(r["date"]) - day).days for r in targets)
        hi = min(((date.fromisoformat(r["date"]) - day).days for r in tail if relevant(r)), default=11)
        expired = any(datetime.fromisoformat(r["cutoff_utc"]) <= now for r in targets)
        terms = list(_term(daily[str(day)], symbol, lo, hi))
        if not terms:
            continue
        prior = defaultdict(dict)
        for stamp, groups in daily.items():
            if stamp < str(day):
                for key, _, v, state in _term(groups, symbol, lo, hi):
                    if state == "ok":
                        prior[key][date.fromisoformat(stamp)] = v
        for key, info, value, state in sorted(terms):
            ndo, forward = key
            result = _compare(None if expired else value, prior[key], day, move=True)
            if expired or state != "ok":
                result["state"] = "elapsed" if expired else state
            rows.append(dict(symbol=symbol, date=str(day), events=[r["name"] for r in targets],
                             ndo=ndo, basis="forward" if forward else "spot", **info, **result))
    return rows


def build(mix, universe, now=None):
    """Only verified originals through the report allowed by the Vol publication clock."""
    doc = dict(due_date=mix.due, report_date=mix.report, history_days=0, week_days=0,
               calendar="unverified", events=[], smile=[], moves=[])
    if not mix.report:
        return doc
    day = date.fromisoformat(mix.report)
    available = datetime.combine(day + DAY, time(), timezone.utc)
    clock = now or available
    if clock < available:
        raise ValueError("Unpublished DTCC report")
    doc["calendar"], doc["events"], tail = schedule(day)
    symbols = {a["symbol"] for a in universe if a.get("asset_class") == "fx" and not a["stale"]
               and dtcc.routable(a["symbol"], mix.routes)}
    daily = {}
    for stamp in dtcc.weekdays(mix.report):
        receipt = _receipt(mix, stamp)
        if receipt:
            daily[stamp] = _groups(receipt, symbols)
    doc["history_days"] = len(daily)
    doc["week_days"] = len(set(weekdays_back(day, 5)).intersection(daily))
    if mix.report == mix.due and mix.report in daily:
        doc["smile"] = _smiles(daily, day)
        doc["moves"] = _moves(daily, day, symbols, doc["events"], tail, clock)
    return doc


def digest(doc):
    """Bound the optional field in brief.json independently of the size of the UI."""
    def best(key, k, metric=None):
        return sorted((r for r in doc[key] if r["state"] == "ok" and r.get("metric") == metric), key=lambda r: (
            -abs(r["p"]-50) if r["p"] is not None else 1, r["basis"] != "forward",
            -r["prior_n"], r["symbol"]))[:k]
    return {**doc, "smile": best("smile", 1, "rr") + best("smile", 1, "bf"), "moves": best("moves", 3)}
