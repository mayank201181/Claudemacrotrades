"""Independent Phase 3 replay from the dated input tapes and raw H.15 XML.

Usage: python code/check_macro_states.py WORK [--phase PHASE3]
Writes only WORK/macro_state_checks.csv. No production imports or output-derived
feature lists, candidate samples, estimated scales or chart values. Historical
release ledgers can be checked as of each month. Retrospective monthly estimates
can be checked for reference age only, including revised or interpolated data.
"""
from __future__ import annotations

import argparse
import base64
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
import gzip
from hashlib import sha256
import json
from math import fsum, isfinite, isnan, sqrt
from pathlib import Path
import re
from statistics import mean, median, pstdev, stdev
from typing import NamedTuple
from zipfile import ZipFile
from zoneinfo import ZoneInfo

import pandas as pd


PHASE = Path(__file__).resolve().parents[1] / "phase3"
PRE, POST, SPACING, COUNT = 12, 6, 12, 5
HORIZONS = (1, 3, 6)
CORE = ("SPX NDX N225 HSI KOSPI TAIEX DAX SX5E ASX200 WTI BRENT GOLD_FUT COPPER DXY "
        "US10Y US2Y US2Y10Y JP10Y UK10Y VIX USDJPY GBPUSD EURUSD AUDUSD USDCNH").split()
WIDE = ("SOX BKX XLE EEM SPXEW RUT HSCEI SHCOMP FTSE BOVESPA SMH DJT DJU DJI XOP LQD "
        "HYG EFA EWT RSP XLI XLK XLF").split()
BASIS_POINTS = set("US10Y US2Y US2Y10Y JP10Y UK10Y LONG CP_BILL GZ_SPREAD EBP CP_GOV".split())
# Each pair is a block and its members, in tie-breaking order.
BASE = dict(activity="ip us_cli g7_cli", prices="cpi delta_cpi", labour="jobless",
            policy="fed delta_fed", rates="tips slope", credit="paper", fiscal="fiscal",
            valuation="cape eps", external="usd oil")
LONG = dict(prices="cpi delta_cpi", rates="real", valuation="cape eps")
INDUSTRY = dict(activity="ip", prices="cpi delta_cpi", rates="real", credit="cp_rank",
                valuation="cape eps")
PANEL = dict(
    FULL=BASE, RANK=BASE, EX_VAL={k: v for k, v in BASE.items() if k != "valuation"},
    CORPORATE=dict(BASE, credit="paper gz ebp"),
    RELEASE=dict(activity="vintage_ip us_cli g7_cli", prices="vintage_cpi vintage_delta",
                 labour="vintage_unemp", policy="fed delta_fed", rates="tips slope",
                 credit="paper", external="usd oil"),
    CYCLE=dict(activity="ip", prices="cpi delta_cpi", labour="jobless", policy="effr delta_effr",
               rates="real front", credit="cp_rank"),
    INDUSTRY=INDUSTRY, LONG=LONG, YIELDS=dict(rates="long", valuation="ey"), EARLY=LONG,
    PRE_FEDFUNDS=INDUSTRY,
)
UNIT = {k: u for u, names in {
    "%": "ip cpi jobless fed tips fiscal eps usd oil vintage_ip vintage_cpi effr long ey",
    "pp": "delta_cpi delta_fed vintage_delta vintage_unemp delta_effr real front",
    "bp": "slope paper gz ebp", "x": "cape", "pts": "us_cli g7_cli", "pctile": "cp_rank",
}.items() for k in names.split()}
UTC = timezone.utc
NAN = float("nan")


class Audit:
    def __init__(self):
        self.total = Counter()
        self.damage = Counter()
        self.examples = defaultdict(list)
        self.detail = {}
        self.worst = Counter()

    def test(self, name, ok, location):
        self.total[name] += 1
        if not ok:
            self.damage[name] += 1
            if len(self.examples[name]) < 3:
                self.examples[name].append(str(location))

    def eq(self, name, actual, expected, where, tol=1e-9, absolute=False):
        if isinstance(expected, (float, int)) and not isinstance(expected, bool):
            a = float(actual) if actual != "" else NAN
            err = abs(a - expected) / (1 if absolute else 1 + abs(expected))
            same = (isnan(a) and isnan(expected)) or err <= tol
            if isfinite(err):
                self.worst[name] = max(self.worst[name], err)
        else:
            same = actual == expected
        self.test(name, same, where if same else f"{where} got {actual}, need {expected}")

    def save(self, work):
        records = []
        for key, n in self.total.items():
            detail = self.detail.get(key, f"{n:,} comparisons.")
            if self.damage[key]:
                detail += f" {self.damage[key]:,} failed. " + " | ".join(self.examples[key])
            records.append({"check": "Macro state / " + key,
                            "status": "FAIL" if self.damage[key] else "PASS", "detail": detail})
        result = pd.DataFrame(records)
        result.to_csv(work / "macro_state_checks.csv", index=False, lineterminator="\n")
        print(result.to_string(index=False))
        return not any(self.damage.values())


def month(s):
    return pd.Period(str(s)[:7], freq="M").ordinal


@lru_cache(maxsize=None)
def label(i):
    return str(pd.Period(ordinal=i, freq="M"))


@lru_cache(maxsize=None)
def end(i):
    return date.fromisoformat(label(i+1) + "-01") - timedelta(days=1)


def instant(s):
    return datetime.fromisoformat(str(s).replace("Z", "+00:00")).astimezone(UTC)


def rows(path):
    return pd.read_csv(path, dtype=str, keep_default_na=False).to_dict("records")


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def number_table(path):
    f = pd.read_csv(path, float_precision="round_trip", usecols=["date", "close"])
    assert f.date.is_unique and f.date.is_monotonic_increasing
    return {k: float(v) for k, v in zip(f.date, f.close) if isfinite(v)}


def monthly_table(path):
    data = number_table(path)
    out = {month(k): v for k, v in data.items()}
    assert len(out) == len(data)
    return out


class Point(NamedTuple):
    v: float = NAN
    ref: str = ""
    clock: str = ""


MISSING = Point()


def final_quotes(tape, cutoff, minimum=10, stale=7):
    """Take last valid quote per calendar month and check age/count separately."""
    latest = cutoff.date().isoformat()
    counts = Counter()
    observations = {}
    for stamp, value in tape.items():
        if stamp <= latest:
            key = stamp[:7]
            counts[key] += 1
            if key not in observations or observations[key].ref < stamp:
                observations[key] = Point(value, stamp)
    out = {}
    for key, val in observations.items():
        i = month(key)
        age = (min(cutoff.date(), end(i)) - date.fromisoformat(val.ref)).days
        if age <= stale and (counts[key] >= minimum or end(i) >= cutoff.date()):
            out[i] = val
    return out


def current_quotes(monthly, cutoff, stale=7):
    """Condition on a recent closing quote without adding any chart point."""
    eligible = dict(monthly)
    now = month(cutoff)
    if eligible and now not in eligible:
        point = max(eligible.values(), key=lambda q: q.ref)
        age = (cutoff.date()-date.fromisoformat(point.ref)).days
        if 0 <= age <= stale:
            eligible[now] = point
    return eligible


def daily_h15(work, audit):
    path = work / "raw/macro/additional/raw/H15.zip"
    log = rows(work / "core/sources_macro.csv")
    audit.test("Receipt integrity", digest(path) in {r["sha256"] for r in log
                                                    if r["path"] == "raw/H15.zip"}, path.name)
    with ZipFile(path) as archive:
        xml = archive.read("H15_data.xml")
    def one(code):
        slab = xml.split(b'SERIES_NAME="'+code+b'"', 1)
        assert len(slab) == 2
        part = slab[1].split(b"</kf:Series>", 1)[0]
        u = b"Percent" if code == b"RIFSPPFAAD90_N.B" else b"Percent:_Per_Year"
        assert b'UNIT="'+u+b'" UNIT_MULT="1"' in part[:150]
        observations = re.findall(rb'<frb:Obs OBS_STATUS="A" OBS_VALUE="([^"]+)" TIME_PERIOD="([^"]+)"', part)
        tape = {d.decode(): float(v) for v, d in observations}
        assert len(tape) == len(observations) > 0
        return tape

    paper, bill = one(b"RIFSPPFAAD90_N.B"), one(b"RIFSGFSM03_N.B")
    spread = {d: round(100*(v-bill[d]), 8) for d, v in paper.items() if d in bill}
    return one(b"RIFLGFCY10_XII_N.B"), spread


def sources(work, cutoff, audit):
    history, extra = work / "history", work / "history/macro_extra"
    sh = work / "raw/long/data.csv"
    receipt = json.loads(sh.with_name("receipt.json").read_text())
    audit.test("Receipt integrity", receipt["sha256"] == digest(sh), sh.name)
    diag = json.loads((history / "valuation_diagnostics.json").read_text())
    audit.test("Receipt integrity", instant(diag["published_utc"]) <= cutoff, "valuation revision")
    current = month(cutoff)
    completed = pd.read_csv(sh, float_precision="round_trip").dropna(subset=["SP500"])
    priced = completed[completed.SP500 > 0]
    # Each edition's final price can still be a single provisional close.
    last_complete = min(current, month(diag["excluded"]), month(priced.Date.max())) - 1
    shiller = {month(r["Date"]): r for r in priced.to_dict("records")
               if month(r["Date"]) <= last_complete}
    raw = {key: monthly_table(history / "monthly" / (key+".csv"))
           for key in ("INDPRO", "UNRATE", "SHILLER_EYOY_M", "SHILLER_E_M", "SHILLER_CAPE_M")}
    for key in ("CPI", "CP_GOV", "GZ_SPREAD", "EBP"):
        raw[key] = monthly_table(extra / (key+".csv"))
    raw.update(SHILLER={m: r["SP500"] for m, r in shiller.items()},
               rate={m: r["Long Interest Rate"] for m, r in shiller.items()},
               old_cpi={m: r["Consumer Price Index"] for m, r in shiller.items()},
               ey={m: 100*r["Earnings"]/r["SP500"] for m, r in shiller.items() if isfinite(r["Earnings"])})
    for m, y in raw["SHILLER_EYOY_M"].items():
        a = raw["SHILLER_E_M"]
        audit.eq("Earnings reconstruction", y, 100 * (a[m]/a[m-12]-1), label(m))
    for k, history_values in raw.items():
        audit.test("Reference bounds", max(history_values) < current, k)
    book = {}
    for key, v in (("SHILLER", raw["SHILLER"]), ("LONG", {i: 100*t for i, t in raw["rate"].items()}),
                   ("EARN", raw["SHILLER_E_M"]), ("CAPE", raw["SHILLER_CAPE_M"]),
                   ("CP_GOV", raw["CP_GOV"]), ("EBP", raw["EBP"]), ("GZ_SPREAD", raw["GZ_SPREAD"])):
        book[key] = {i: Point(x, end(i).isoformat()) for i, x in v.items()}
    tips, spread = daily_h15(work, audit)
    ny = ZoneInfo("America/New_York")
    first_tip = month(min(tips))
    unstamped = Counter()
    daily = {}
    for prefix, names in (("core", CORE), ("wide", WIDE)):
        for name in names:
            file = work / prefix / "bars" / (name+".csv")
            if not file.is_file():
                continue
            tape = number_table(file)
            book[name] = final_quotes(tape, cutoff)
            quote_times = pd.read_csv(file, usecols=lambda k: k in ("date", "cut_utc", "available_utc"))
            fx = name in ("GBPUSD", "USDJPY", "EURUSD", "AUDUSD", "USDCNH")
            if fx:
                for d, z in zip(quote_times.date, quote_times.cut_utc):
                    stamp = instant(z).astimezone(ny)
                    audit.test("FX clocks", d == stamp.date().isoformat() and
                               stamp.strftime("%H:%M:%S") == "17:00:00", (name, d))
            col = "cut_utc" if fx else "available_utc"
            publication = quote_times[col]
            if publication.isna().any():
                unstamped[name] = int(publication.isna().sum())
                publication = publication.fillna(quote_times.cut_utc)
            releases = dict(zip(quote_times.date, publication))
            audit.test("Market cutoff", all(instant(z) <= cutoff for z in releases.values()), name)
            if name in ("WTI", "DXY", "US2Y10Y", "US10Y", "US2Y"):
                daily[name] = tape
            if name in ("WTI", "DXY", "US2Y10Y"):
                for i, p in book[name].items():
                    if name != "US2Y10Y" or i >= first_tip:
                        audit.test("Market input clocks", instant(releases[p.ref]) <= clock(i, cutoff),
                                   (name, p.ref))
    book["DOW"] = final_quotes(number_table(history / "daily/USH_DOW_D.csv"), cutoff)
    cash = number_table(work / "funding/daily/AA_CP_BILL_3M.csv")
    local_day = cutoff.astimezone(ny).date().isoformat()
    observed = {d: v for d, v in spread.items() if d < local_day}
    audit.test("Commercial paper arithmetic", cash.keys() == observed.keys(), "common trading dates")
    for day, value in cash.items():
        audit.eq("Commercial paper arithmetic", value, observed[day], day)
    book["CP_BILL"] = final_quotes(observed, cutoff, 5, 10)
    reconstructed = {}
    for m, point in book["US2Y10Y"].items():
        slope = round(daily["US10Y"][point.ref]-daily["US2Y"][point.ref], 9)
        audit.eq("Treasury slope ties", point.v, slope, point.ref)
        reconstructed[m] = Point(slope, point.ref)
    inputs = dict(tips=current_quotes(final_quotes(tips, cutoff), cutoff),
                  paper=current_quotes(book["CP_BILL"], cutoff, 10),
                  slope=current_quotes(reconstructed, cutoff))
    audit.detail["Treasury slope ties"] = (f"{len(reconstructed)} month-end slopes from contemporaneous "
                                           "10Y and 2Y quotes, rounded to nine decimals in bp before ranks.")
    audit.detail["FX clocks"] = f"{audit.total['FX clocks']:,} dated FX bars close at 17:00 New York."
    audit.detail["Commercial paper arithmetic"] = (f"{len(observed):,} common CP and bill observations "
                                                   "recomputed in basis points from H.15.")
    audit.detail["Market cutoff"] = (f"{audit.total['Market cutoff']} tapes within cutoff using reported "
                                     "availability or FX session closes. Additional quote-date-only bars "
                                     + ", ".join(f"{k} {n:,}" for k, n in unstamped.items()) + ".")
    audit.detail["Market input clocks"] = ("DXY, WTI and 2s10s in the TIPS era use dated bar availability. "
                                           "CP and TIPS have reference dates only. Historical publication "
                                           "by that close is unverified.")
    return raw, {k: tape for k, tape in book.items() if tape}, daily, inputs


@lru_cache(maxsize=None)
def clock(m, cutoff):
    return min(cutoff, datetime.combine(end(m), datetime.max.time(), UTC).replace(microsecond=0))


def midpoint(sample, x):
    if not sample or not isfinite(x):
        return NAN
    return (bisect_left(sample, x)+bisect_right(sample, x))/(2*len(sample))


def release_series(events, months, cutoff, audit, key, value="value", time="available_utc",
                   reference="reference", age_limit=5):
    out = {}
    stamps = [instant(row[time]) for row in events]
    if stamps != sorted(stamps):
        raise ValueError("Release order changed for " + key)
    pos = -1
    for i in months:
        query = clock(i, cutoff)
        while pos+1 < len(stamps) and stamps[pos+1] <= query:
            pos += 1
        if pos < 0:
            continue
        row = events[pos]
        ref = row[reference]
        age = i-month(ref)
        if 0 <= age <= age_limit:
            audit.test("Release clocks", stamps[pos] <= query and
                       (pos+1 == len(stamps) or stamps[pos+1] > query) and
                       ref[:10] <= stamps[pos].date().isoformat(), (key, label(i)))
            reported = row[value]
            out[i] = Point(float(reported) if reported != "" else NAN, ref[:10], str(stamps[pos]))
    return out


def verify_credit_and_fiscal(work, cutoff, raw, fiscal, audit):
    h = work / "raw/macro_extra" / cutoff.strftime("%Y%m%dT%H%M%SZ")
    doc = json.loads((h/"ebp_csv.json").read_text())
    source = h / "ebp_csv.csv"
    audit.test("Receipt integrity", doc["sha256"] == digest(source) and
               instant(doc["updated_utc"]) <= cutoff, "Fed GZ and EBP file")
    for col in ("gz_spread", "ebp"):
        complete_before = month(cutoff.astimezone(ZoneInfo("America/New_York")))
        converted = {month(r["date"]): float(r[col])*100 for r in rows(source)
                     if month(r["date"]) < complete_before and r[col]}
        audit.test("Corporate spread basis", raw[col.upper()].keys() == converted.keys(), col)
        for i, v in converted.items():
            audit.eq("Corporate spread basis", raw[col.upper()].get(i, NAN), v, (col, label(i)))
    balances = []
    for r in fiscal:
        audit.test("Fiscal input clocks", r["gdp_quarter_end"] <= r["gdp_eligible_date"] <=
                   r["reference_end"] < r["release_date"] <= r["proxy_available_utc"][:10] and
                   instant(r["proxy_available_utc"]) <= cutoff, r["date"])
        current = month(r["date"])
        balances.append(float(r["balance_usd_mn"]))
        if len(balances) >= 12:
            num = -fsum(balances[-12:])/1000
            audit.eq("Fiscal arithmetic", float(r["deficit_r12_usd_bn"]), num, r["date"])
            audit.eq("Fiscal arithmetic", float(r["close"]), 100*num/float(r["gdp_4q_usd_bn"]), r["date"])
            audit.test("Fiscal arithmetic", current-month(fiscal[len(balances)-12]["date"]) == 11, r["date"])


def yoy(series, m):
    if m not in series or not series.get(m-12):
        return NAN
    return 100*(series[m]-series[m-12])/abs(series[m-12])


def state_series(work, cutoff, raw, daily, inputs, audit):
    """Build each economic reference and release timestamp before reading results."""
    today = month(cutoff)
    calendar = range(min(raw["SHILLER"]), today+1)
    core = work / "core"
    fiscal = rows(work / "history/fiscal_vintages.csv")
    verify_credit_and_fiscal(work, cutoff, raw, fiscal, audit)
    inputs["fiscal"] = release_series(fiscal, calendar, cutoff, audit, "fiscal", value="close",
                                      time="proxy_available_utc", reference="reference_end", age_limit=4)
    for key, name in (("us_cli", "growth_us"), ("g7_cli", "growth_global"), ("vintage_ip", "ip"),
                      ("vintage_unemp", "unemp_gap"), ("vintage_cpi", "cpi_yoy"),
                      ("vintage_delta", "cpi_yoy"), ("effr", "funds"), ("front", "curve")):
        # Match decimal parsing of the published CSV, including exact ties in ranks.
        src = pd.read_csv(core / "macro" / (name+".csv")).to_dict("records")
        inputs[key] = release_series(src, calendar, cutoff, audit, key,
                                     "delta_6m" if key == "vintage_delta" else "value")
    # Only the BLS release sequence dates BLS inflation. The OECD first
    # editions above are checked on their own, independently of this source.
    cpi_events = [e for e in pd.read_csv(core / "macro/inflation.csv").to_dict("records")
                  if e["source"].startswith("BLS NSA CPI-U")]
    c01 = release_series(cpi_events, calendar, cutoff, audit, "C01 CPI", age_limit=3)
    last_dated = max(month(event["reference"]) for event in cpi_events)
    last_official = max(raw["CPI"])
    # Recover pre-correction *index levels* at the original BLS one-decimal precision.
    # Then calculate both 12-month changes from four input levels on the same basis.
    original = raw["CPI"].copy()
    original_at = set()
    for event in cpi_events:
        if event["status"] == "BLS_archive_first_print":
            j = month(event["reference"])
            base = original[j-6]/original[j-18]
            estimate = original[j-12]*(base+event["value"]/100)
            original[j] = round(estimate, 1)
            original_at.add(str(instant(event["available_utc"])))
            audit.eq("CPI reconstruction", original[j], estimate, event["reference"])
            audit.test("CPI reconstruction", original[j] != raw["CPI"][j], event["reference"])
    first_months = []
    policy = {r["date"]: float(r["rate"]) for r in rows(core / "policy.csv") if r["bank"] == "Fed"}
    effective = sorted(policy)

    def fed(asof):
        k = bisect_right(effective, asof.isoformat())
        return Point(policy[effective[k-1]], effective[k-1]) if k else MISSING

    boundary = min(raw["CPI"])
    yearly = {i: yoy(raw["CPI"] if i >= boundary else raw["old_cpi"], i) for i in calendar}
    inputs.update({k: {} for k in ("cpi", "delta_cpi", "delta_fed", "fed", "delta_effr", "usd", "oil")})
    for m in calendar:
        proxy = min(m-2, last_official)
        if proxy > last_dated and 2 <= m-proxy <= 3:
            # Require one whole intervening month. An unknown release
            # instant must remain unreported. No jump over an internal hole.
            inflation = yearly.get(proxy, NAN)
            ref = end(proxy).isoformat()
            inputs["cpi"][m] = Point(inflation, ref)
            inputs["delta_cpi"][m] = Point(inflation-yearly.get(proxy-6, NAN), ref)
            audit.test("CPI identity", end(proxy+1) < clock(m, cutoff).date(), label(m))
        elif m < min(c01):
            j = m-1
            inflation = yearly.get(j, NAN)
            scaled = inflation-yearly.get(j-6, NAN)
            ref = end(j).isoformat()
            inputs["cpi"][m] = Point(inflation, ref)
            inputs["delta_cpi"][m] = Point(scaled if j < boundary or j >= boundary+18 else NAN, ref)
        elif m in c01:
            published = c01[m]
            j = month(published.ref)
            ref = end(j).isoformat()
            chosen = original if published.clock in original_at else raw["CPI"]
            if chosen is original:
                first_months.append(label(m))
            inflation = yoy(chosen, j)
            if isfinite(inflation):
                inputs["cpi"][m] = Point(inflation, ref, published.clock)
                inputs["delta_cpi"][m] = Point(published.v, ref, published.clock)
                if isfinite(published.v):
                    audit.eq("CPI identity", published.v, inflation-yoy(chosen, j-6), label(m), 1e-8)
        query = clock(m, cutoff).date()
        base = (pd.Timestamp(query) - pd.DateOffset(months=6)).date() if m == today else end(m-6)
        current = fed(query)
        inputs["fed"][m] = current
        inputs["delta_fed"][m] = Point(current.v-fed(base).v, current.ref)
        eff = inputs["effr"]
        if m in eff:
            # A missing or late release can leave the same observation in
            # two states. Re-find an eligible base by economic month.
            bases = [j for j in range(m-12, m) if j in eff and month(eff[j].ref) == month(eff[m].ref)-6]
            if bases:
                old = eff[max(bases)]
                audit.test("Effective funds interval", month(eff[m].ref)-month(old.ref) == 6
                           and instant(old.clock) <= clock(m, cutoff), label(m))
                inputs["delta_effr"][m] = Point(eff[m].v-old.v, eff[m].ref)
    audit.detail["CPI reconstruction"] = (f"Recovered {len(original_at)} BLS first-print levels from the "
                                         f"C01 ledger. {len(first_months)} calendar endpoints use them "
                                         "before the correction. Both legs use the same vintage.")
    for feature, sym in (("usd", "DXY"), ("oil", "WTI")):
        tape = daily[sym]
        monthly = current_quotes(final_quotes(tape, cutoff), cutoff)
        for m, point in monthly.items():
            if m not in calendar:
                continue
            if m == today:
                anchor = (pd.Timestamp(point.ref)-pd.DateOffset(months=6)).date()
                candidates = [v for d, v in tape.items()
                              if (anchor-timedelta(days=7)).isoformat() <= d <= anchor.isoformat()]
                past = candidates[-1] if candidates else NAN
            else:
                past = monthly.get(m-6, MISSING).v
            if past != 0 and isfinite(past):
                inputs[feature][m] = Point(100*(point.v-past)/abs(past), point.ref)
    risk = raw["CP_GOV"]
    ranked = {}
    for m, quote in risk.items():
        previous = sorted(risk[j] for j in range(m-60, m) if j in risk)
        if len(previous) >= 59:
            ranked[m] = 100*midpoint(previous, quote)
    delayed = {
        "cp_rank": (ranked, 1), "ip": ({m: yoy(raw["INDPRO"], m) for m in raw["INDPRO"]}, 2),
        "jobless": ({m: p/100 for m, p in raw["UNRATE"].items()}, 1),
        "long": (raw["rate"], 1), "cape": (raw["SHILLER_CAPE_M"], 1),
        "eps": (raw["SHILLER_EYOY_M"], 3), "ey": (raw["ey"], 3),
        "gz": (raw["GZ_SPREAD"], 1), "ebp": (raw["EBP"], 1),
    }
    fallback = []
    for key, (series, lag) in delayed.items():
        inputs[key] = {}
        observations = {"ip": raw["INDPRO"], "cp_rank": raw["CP_GOV"]}.get(key,series)
        last = max(q for q, v in observations.items() if isfinite(v))
        for m in calendar:
            q = m-lag
            if m == today and 0 < q-last <= 2:
                q = last
                fallback.append(key)
            if q in series and isfinite(series[q]):
                inputs[key][m] = Point(series[q], end(q).isoformat())
                audit.test("Reference ages", q == m-lag or (m == today and q == last and 0 < m-lag-q <= 2),
                           (key, label(m)))
    audit.detail["Reference ages"] = ("Exact monthly lags for IP (2), labour, rates, CAPE and credit (1), "
                                      "earnings and yield (3). Current fallback used by " +
                                      (", ".join(fallback) or "no series") +
                                      ". Revised data remain retrospective.")
    inputs["real"] = {m: Point(q.v-inputs["cpi"].get(m, MISSING).v, q.ref)
                      for m, q in inputs["long"].items()}
    audit.test("Feature list", inputs.keys() == UNIT.keys(), inputs.keys() ^ UNIT.keys())
    return calendar, {key: {m: p for m, p in values.items() if isfinite(p.v)}
                      for key, values in inputs.items()}


def get_rows(phase, file, fields):
    raw = rows(phase / file)
    by = {tuple(r[k] for k in fields.split()): r for r in raw}
    if len(by) != len(raw):
        raise ValueError("Duplicate keys in " + file)
    return by


def percentile(sorted_values, p):
    j, f = divmod((len(sorted_values)-1)*p, 1)
    lo = int(j)
    if f == 0:
        return sorted_values[lo]
    return (1-f)*sorted_values[lo]+f*sorted_values[lo+1]


def check_fields(audit, test, row, key, **values):
    for name, expected in values.items():
        audit.eq(test, row[name], expected, f"{key} {name}")


class Match(NamedTuple):
    period: int
    distance: float
    backdrop: str


def replay_search(calendar, x, phase, audit, book, cutoff):
    meta = get_rows(phase, "panels.csv", "panel")
    ledger = get_rows(phase, "search.csv.gz", "panel month")
    current = get_rows(phase, "state_now.csv", "panel feature")
    details = get_rows(phase, "differences.csv", "panel rank feature")
    selected = get_rows(phase, "months.csv", "panel rank")
    target = calendar[-1]
    history = calendar[:-1]
    # A stale reference file can end before the last calendar month.
    last_comparison = min([target-1] + [max(book[k]) for k in ("SPX","SHILLER") if k in book])
    era_end = {"EARLY": min(x["ip"]), "PRE_FEDFUNDS": min(x["effr"])}
    selections = {}
    eligible = Counter()
    current_count = len(current)
    later = 0
    audit.test("Search inventory", set(meta) == {(k,) for k in PANEL}, list(meta))
    audit.test("Search inventory", len(ledger) == len(history)*len(PANEL), "calendar grid")
    for code, blocks in PANEL.items():
        groups = {k: g for g, keys in blocks.items() for k in keys.split()}
        keys = list(groups)
        weights = {k: 1/(len(blocks)*len(blocks[g].split())) for k, g in groups.items()}
        audit.eq("Feature weights", fsum(weights.values()), 1.0, code)
        missing = {m: [k for k in keys if m not in x[k]] for m in calendar}
        allowed = {m for m in history if m+POST < last_comparison-PRE}
        era = {m for m in history if m < era_end.get(code, target)}
        candidates = [m for m in history if not missing[m] and m in allowed]
        subset = [m for m in candidates if m in era]
        eligible[code] = len(subset)
        row = meta[code,]
        check_fields(audit, "Eligible pools", row, code,
                     fields=len(keys), blocks=len(blocks), first_complete=label(subset[0]),
                     last_eligible=label(subset[-1]), calendar_months=len(history), comparable=len(subset),
                     missing_months=sum(bool(missing[m]) for m in history),
                     overlap=sum(not missing[m] and m not in allowed for m in history),
                     other_era=len(candidates)-len(subset), missing_today=" ".join(missing[target]),
                     features=" ".join(keys))
        query = {k: x[k].get(target, MISSING) for k in keys}
        scales, samples = {}, {}
        for k in keys:
            # Era-restricted searches retain the parent panel's complete-history width.
            levels = sorted(x[k][i].v for i in candidates)
            sample = sorted(x[k][i].v for i in subset)
            width = (percentile(levels, .75)-percentile(levels, .25))/1.349
            if width <= 1e-12:
                width = pstdev(levels)
            scales[k], samples[k] = width, sample
            pt = query[k]
            rec = current.pop((code, k))
            if isfinite(pt.v):
                check_fields(audit, "Current state", rec, (code, k), observation=pt.v, reference=pt.ref,
                             available_utc=pt.clock, block=groups[k], unit=UNIT[k])
            else:
                # Missing observations can have a reference and a release
                # (e.g. an absent comparison base), but cannot be ranked.
                check_fields(audit, "Current state", rec, (code, k), observation=NAN,
                             block=groups[k], unit=UNIT[k])
                audit.test("Current state", not rec["reference"] or rec["reference"][:10] <= cutoff.date().isoformat(),
                           (code, k))
                audit.test("Current state", not rec["available_utc"] or instant(rec["available_utc"]) <= cutoff,
                           (code,k))
            check_fields(audit, "Feature weights", rec, (code, k), weight=weights[k],
                         median=median(sample), percentile=100*midpoint(sample, pt.v) if isfinite(pt.v) else NAN,
                         width=NAN if code == "RANK" else width)

        def components(m):
            out = {}
            for field in keys:
                a, b = x[field][m].v, query[field].v
                q = samples[field]
                z = midpoint(q, a)-midpoint(q, b) if code == "RANK" else (a-b)/scales[field]
                out[field] = z, weights[field]*z*z
            return out

        score = {}
        for m in history:
            r = ledger[code, label(m)]
            check_fields(audit, "All calendar flags", r, (code, label(m)),
                         complete=str(not missing[m]), in_era=str(m in era),
                         prior_to_chart=str(m in allowed), missing=" ".join(missing[m]))
            if not missing[m] and not missing[target]:
                score[m] = sqrt(fsum(v for _, v in components(m).values()))
            audit.eq("All distances", r["distance"], score.get(m, NAN), (code, label(m)))
        # Repeatedly remove the covered neighborhood. Stable tie comes from oldest month.
        free = set(subset) if not missing[target] else set()
        selected_here = {}
        while free and len(selected_here) < COUNT:
            chosen = min(free, key=lambda i: (score[i], i))
            rank = len(selected_here)+1
            selected_here[chosen] = rank
            free.difference_update(range(chosen-SPACING+1, chosen+SPACING))
            rec = selected.pop((code, str(rank)))
            components_here = components(chosen)
            order = sorted(keys, key=lambda k: -components_here[k][1])
            check_fields(audit, "Greedy ranking", rec, (code, rank),
                         month=label(chosen), month_end=end(chosen).isoformat(),
                         distance=score[chosen], worst=order[0], second=order[1], best=order[-1])
            if rec["landmark_date"]:
                gap = (date.fromisoformat(rec["landmark_date"])-end(chosen)).days
                later += gap > 0
                visible = gap <= 0 or (gap <= 21 and rec["landmark"].startswith(f"{gap}d later"))
                audit.test("Landmark timing", visible, (code, rank))
            selections[code, rank] = Match(chosen, score[chosen], rec["backdrop"])
            for key in keys:
                comparison = details.pop((code, str(rank), key))
                past = x[key][chosen]
                z, v = components_here[key]
                check_fields(audit, "Historical feature rows", comparison, (code, rank, key),
                             month=label(chosen), unit=UNIT[key], block=groups[key], query=query[key].v,
                             historical=past.v, historical_reference=past.ref,
                             historical_availability_utc=past.clock, difference=past.v-query[key].v,
                             scaled_difference=z, weight=weights[key], squared_contribution=v,
                             share_pct=100*v/score[chosen]**2 if score[chosen] else NAN)
                audit.test("Matched input dates", past.ref <= end(chosen).isoformat() and
                           (not past.clock or instant(past.clock).date() <= end(chosen)), (code, rank, key))
        audit.eq("Greedy ranking", row["selected"], len(selected_here), code)
        for m in history:
            audit.eq("Greedy ranking", ledger[code, label(m)]["selected_rank"],
                     str(selected_here.get(m, "")), (code, label(m)))
    audit.test("Search inventory", not details and not current and not selected, "excess reporting rows")
    audit.detail.update({
        "Current state": (f"{len(x)} distinct features and {current_count} panel readings. "
                          "Reference dates and published clocks checked against source tapes."),
        "Eligible pools": ", ".join(f"{k} {n}" for k, n in eligible.items()) + ".",
        "All calendar flags": f"{len(ledger):,} months by panel, including incomplete rows, era and chart cutoffs.",
        "All distances": (f"Full ledger replay. Largest absolute error divided by 1 + absolute value "
                          f"{audit.worst['All distances']:.2g}. Tolerance 1e-9."),
        "Greedy ranking": (f"{len(selections)} independent selections. Each pick removes months fewer "
                           f"than {SPACING} apart. Earlier months win exact ties."),
        "Landmark timing": (f"{later} later events are explicitly labelled with their day offsets. "
                            "The independent selection uses no landmarks."),
        "Feature weights": ("Equal-weight blocks. Full-history interquartile scales for older era panels, "
                            "within-pool midranks and medians."),
    })
    return selections


def asset_unit(key):
    if key in BASIS_POINTS:
        return "bp"
    return {"CAPE": "turns", "VIX": "vol pts"}.get(key, "%")


def basis(key):
    if key in ("SHILLER", "LONG", "EARN", "CAPE"):
        return "Shiller reference month"
    if key in ("CP_GOV", "EBP", "GZ_SPREAD"):
        return "Reference month, revised history"
    return {"DOW": "Last Dow close, includes early railway basket",
            "CP_BILL": "H.15 last common observation, gaps possible"}.get(key, "Last close")


def move(a, b, unit):
    return 100*(b-a)/abs(a) if unit == "%" else b-a


def enough(history, m, unit, horizon):
    window = range(m-PRE, m+horizon+1)
    if any(i not in history for i in window):
        return False
    return unit != "%" or all(history[i].v != 0 for i in range(m-PRE, m+1))


def moves(tape, match, unit):
    """Ordered pairs give excursions without a running-minimum implementation."""
    prev = range(match-PRE, match)
    changes = [move(tape[i].v, tape[i+1].v, unit) for i in prev]
    sigma = stdev(changes)
    if sigma <= 1e-10:
        sigma = NAN
    row = {"monthly_sd": sigma}
    for h in HORIZONS:
        points = [tape[t].v for t in range(match, match+h+1)]
        relative = [move(points[0], v, unit) for v in points]
        pairs = [move(p, q, unit) for j, p in enumerate(points) for q in points[j:] if p or unit != "%"]
        values = {"next": relative[-1], "sd": relative[-1]/sigma, "min": min(relative),
                  "max": max(relative), "drawdown": min(pairs), "runup": max(pairs)}
        row.update({f"{name}_{h}m": value for name, value in values.items()})
    return row


def decode(phase, name):
    body = (phase / name).read_text(encoding="utf-8")
    encoded = re.search(r'<script[^>]*id="book">([^<]+)</script>', body)[1]
    if encoded.startswith("gzip:"):
        encoded = gzip.decompress(base64.b64decode(encoded[5:]))
    pages = json.loads(encoded)["pages"]
    book = {p["key"]: p for p in pages}
    assert len(book) == len(pages)
    return book


class Charts:
    def __init__(self, phase, audit, market=True):
        self.kind = "Market" if market else "State"
        self.audit = audit
        self.name = "macro_paths.html" if market else "macro_signatures.html"
        index = "chart_map.csv" if market else "signature_map.csv"
        self.book = decode(phase, self.name)
        self.index = get_rows(phase, index, "chart rank")
        self.pages = len(self.book)
        self.curves = 0
        self.values = self.gaps = 0

    def page(self, key, unit, expected):
        coverage = self.kind + " overlay inventory"
        self.audit.test(coverage, key in self.book, key)
        if key not in self.book:
            return
        page = self.book.pop(key)
        self.audit.test(coverage, len(expected) == len(page["lines"]) and page["unit"] == unit,
                        (key, page["unit"], unit, len(expected)))
        for slot, (line, inputs) in enumerate(zip(page["lines"], expected)):
            match_rank, dates, values, zero = inputs
            name = "Current" if slot == 0 else "#"+str(match_rank)
            mark = (key, name)
            role = "historical" if slot else "current"
            self.curves += 1
            timing = self.kind + " overlay dates"
            check_fields(self.audit, timing, line, mark, label=name, start=dates[0],
                         end=dates[zero], through=dates[-1], zero=zero)
            self.audit.test(timing, len(values) == len(line["y"]) and line["x"] ==
                            list(range(-zero, len(values)-zero)) and line["y"][zero] == 0, mark)
            self.audit.test(timing, (slot > 0) == (len(dates) > zero+1), mark)
            idx = self.index.pop((key, str(slot)))
            check_fields(self.audit, timing, idx, mark, label=name, start=dates[0],
                         match=dates[zero], through=dates[-1], figure=self.name+"#"+key, role=role)
            if "state_rank" in idx and slot:
                self.audit.eq(timing, idx["state_rank"], match_rank, mark)
            for j, (p, value) in enumerate(zip(line["y"], values)):
                value_test = self.kind + " overlay values"
                if value is None or p is None:
                    self.gaps += 1
                    self.audit.test(value_test, p is value, (mark, j, p, value))
                else:
                    self.values += 1
                    self.audit.eq(value_test, p, value, (mark, j), 5.0001e-6, absolute=True)

    def done(self):
        tag = self.kind
        self.audit.test(tag+" overlay inventory", not self.book and not self.index, "extra curves or pages")
        self.audit.detail.update({
            tag+" overlay inventory": f"{self.pages:,} HTML pages and {self.curves:,} curves checked against input coverage.",
            tag+" overlay dates": ("Start, alignment, continuation date, x offsets, display slots and "
                                   "original match labels. Current curves end at alignment."),
            tag+" overlay values": (f"{self.values:,} plotted ordinates and {self.gaps:,} missing points. "
                                   f"Largest error {self.audit.worst[tag+' overlay values']:.4g} "
                                   "at five displayed decimals."),
        })


def check_distributions(table, key, items, unit, audit):
    panel, symbol = key
    for h in HORIZONS:
        name = f"{h}m"
        ordered = sorted(q["next_"+name] for q in items)
        record = table.pop((panel, symbol, str(h)))
        check_fields(audit, "Forward distributions", record, (key, h), unit=unit, n=len(items),
                     up=sum(z > 0 for z in ordered), down=sum(z < 0 for z in ordered),
                     flat=ordered.count(0.), median=median(ordered), low=ordered[0], high=ordered[-1],
                     lower_quartile=percentile(ordered, .25), upper_quartile=percentile(ordered, .75),
                     median_trough=median(q["min_"+name] for q in items),
                     median_peak=median(q["max_"+name] for q in items),
                     figure=f"macro_paths.html#{panel}-{symbol}")


def market_curve(tape, unit, rank, endpoint):
    indices = range(endpoint-PRE, endpoint+(POST if rank else 0)+1)
    return (rank, [tape[i].ref for i in indices],
            [move(tape[endpoint].v, tape[i].v, unit) for i in indices], PRE)


def market_tests(phase, book, selections, audit):
    chart_units = {"%": "Move from match (%)", "bp": "Change from match (bp)",
                   "turns": "Change in multiple", "vol pts": "Change in volatility points"}
    report = get_rows(phase, "outcomes.csv", "panel asset rank")
    gaps = get_rows(phase, "unavailable.csv", "panel asset rank")
    dist = get_rows(phase, "distributions.csv", "panel asset horizon_months")
    charts = Charts(phase, audit)
    missing = Counter()
    observed, summaries = len(report), len(dist)
    narrative = (phase/"macro_state.md").read_text()
    partial = []
    png = set()
    for panel in PANEL:
        if not any(name == panel for name, rank in selections):
            continue
        coverage = {}
        for key, tape in book.items():
            unit = asset_unit(key)
            live = max(tape)
            if not enough(tape, live, unit, 0):
                row = gaps.pop((panel, key, "all"))
                audit.eq("Unavailable paths", row["reason"], "no complete current path", (panel, key))
                missing["current"] += 1
                continue
            group = []
            link = f"{panel}-{key}"
            curves = [market_curve(tape, unit, 0, live)]
            for rank in range(1, COUNT+1):
                if (panel, rank) not in selections:
                    continue
                selected = selections[panel, rank]
                j = selected.period
                mark = (panel, key, str(rank))
                reason = ""
                if j+POST >= live-PRE:
                    reason = "touches the current chart"
                    missing["touch"] += 1
                elif not enough(tape, j, unit, POST):
                    reason = "incomplete historical path"
                    missing["history"] += 1
                if reason:
                    skipped = gaps.pop(mark)
                    check_fields(audit, "Unavailable paths", skipped, mark, month=label(j), reason=reason)
                    audit.test("Unavailable paths", mark not in report, mark)
                    continue
                row = report.pop(mark)
                audit.test("Market window separation", row["through"] < tape[live-PRE].ref, mark)
                check_fields(audit, "Outcome clocks", row, mark, month=label(j),
                             distance=selected.distance, unit=unit, frequency="monthly", basis=basis(key),
                             start=tape[j-PRE].ref, match=tape[j].ref, through=tape[j+POST].ref,
                             pre_months=PRE, chart=link, slot=len(curves),
                             figure="macro_paths.html#"+link, backdrop=selected.backdrop,
                             **{f"end_{h}m": tape[j+h].ref for h in HORIZONS})
                reconstructed = moves(tape, j, unit)
                check_fields(audit, "Outcome values", row, mark, **reconstructed)
                group.append(reconstructed)
                curves.append(market_curve(tape, unit, rank, j))
            if not group:
                continue
            charts.page(link, chart_units[unit], curves)
            check_distributions(dist, (panel, key), group, unit, audit)
            if key in ("SPX","SHILLER"):
                coverage[key] = len(group)
            if panel == "FULL" and key in "NDX SOX N225 HSI US10Y GZ_SPREAD DXY WTI EEM".split():
                png.add(link)
        if coverage:
            broad = "SPX" if coverage.get("SPX",0) >= coverage.get("SHILLER",0) else "SHILLER"
            png.add(f"{panel}-{broad}")
            audit.test("US equity coverage", f"](charts/{panel}-{broad}.png)" in narrative, panel)
            if coverage[broad] < sum(name == panel for name, rank in selections):
                partial.append(panel)
        else:
            audit.test("US equity coverage", "No US path" in narrative, panel)
            partial.append(panel)
    charts.done()
    audit.test("Outcome inventory", not report and not gaps and not dist, "extra rows")
    audit.detail.update({
        "Outcome inventory": f"{len(book)} input markets, {observed:,} complete paths and {summaries:,} distributions.",
        "Unavailable paths": (f"{missing['current']} absent current paths by panel, {missing['history']:,} "
                              f"incomplete histories, {missing['touch']} touching a current window."),
        "Outcome clocks": (f"{observed:,} starting, matched and last dates with 1, 3 and 6 month endpoints. "
                           "Observation dates and economic reference months distinguished."),
        "Outcome values": (f"{observed*len(HORIZONS):,} horizon moves, pre-match volatility, scaled moves, "
                           "extrema and all ordered pairs for reversals. Largest error divided by 1 + "
                           f"absolute value {audit.worst['Outcome values']:.2g}."),
        "Forward distributions": (f"{summaries:,} path groups by horizon. Recomputed sign counts, levels, "
                                  "quartiles and median excursions from source tapes."),
        "Market window separation": "Every six-month continuation ends before the first point of the same series’ current path.",
        "US equity coverage": ("Each panel has a complete broad US equity comparison for every selected month."
                               if not partial else "Incomplete broad US equity coverage for " + ", ".join(partial)
                               + ". Checked the most complete single index for each panel."),
    })
    return png


def feature_curve(series, cutoff, m, rank):
    """State observations are indexed at evaluation time, including internal gaps."""
    before = [i for i in range(m-PRE, m) if i in series]
    after = [i for i in range(m+1, m+POST+1) if i in series] if rank else [m]
    if not before or not after or m not in series:
        return None
    periods = range(min(before), max(after)+1)
    dates = [clock(i, cutoff).date().isoformat() for i in periods]
    values = [series[i].v-series[m].v if i in series else None for i in periods]
    return rank, dates, values, m-min(before)


def state_charts(phase, x, cutoff, selections, audit):
    charts = Charts(phase, audit, market=False)
    skipped = get_rows(phase, "signature_gaps.csv", "panel feature rank")
    png = set()
    for code, blocks in PANEL.items():
        for k in " ".join(blocks.values()).split():
            live = feature_curve(x[k], cutoff, month(cutoff), 0)
            if not live:
                continue
            lines = [live]
            for rank in range(1, COUNT+1):
                if (code, rank) not in selections:
                    continue
                j = selections[code, rank].period
                curve = feature_curve(x[k], cutoff, j, rank)
                key = (code, k, str(rank))
                if not curve:
                    audit.eq("State overlay inventory", skipped.pop(key)["month"], label(j), key)
                    continue
                audit.test("State window separation", curve[1][-1] < live[1][0], key)
                lines.append(curve)
            if len(lines) < 2:
                continue
            unit = {"%": "pp", "x": "turns", "pctile": "percentile pts"}.get(UNIT[k], UNIT[k])
            tag = code+"-"+k
            charts.page(tag, "Change from match ("+unit+")", lines)
            if ((code == "FULL" and k in "cape eps tips delta_fed cpi oil".split())
                    or (code == "CORPORATE" and k == "ebp")):
                png.add("state-"+tag)
    charts.done()
    audit.test("State overlay inventory", not skipped, "extra gaps")
    return png


def run(work: Path, phase: Path):
    work, phase = Path(work), Path(phase)
    audit = Audit()
    try:
        cutoff = instant((work / "core/as_of.txt").read_text().strip())
        for key in ("history", "raw"):
            audit.eq("Common cutoff", instant((work / key / "as_of.txt").read_text().strip()),
                     cutoff, key)
        audit.detail["Common cutoff"] = cutoff.isoformat()
        raw, book, daily, inputs = sources(work, cutoff, audit)
        calendar, x = state_series(work, cutoff, raw, daily, inputs, audit)
        chosen = replay_search(calendar, x, phase, audit, book, cutoff)
        expected = market_tests(phase, book, chosen, audit)
        expected |= state_charts(phase, x, cutoff, chosen, audit)
        images = {p.stem: p for p in (phase / "charts").glob("*.png")}
        audit.test("Static chart inventory", expected == set(images), set(images) ^ expected)
        for key, path in images.items():
            with path.open("rb") as f:
                audit.test("Static chart inventory", f.read(8) == bytes.fromhex("89504e470d0a1a0a"), key)
        audit.detail["Static chart inventory"] = (f"{len(images)} expected PNG files and signatures. "
                                                  "Numeric path checks apply to embedded HTML data.")
    except Exception as exc:
        audit.test("Audit completion", False, f"{type(exc).__name__} {exc}")
        audit.save(work)
        raise
    return audit.save(work)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("work", type=Path)
    cli.add_argument("--phase", type=Path, default=PHASE)
    args = cli.parse_args()
    raise SystemExit(0 if run(args.work, args.phase) else 1)
