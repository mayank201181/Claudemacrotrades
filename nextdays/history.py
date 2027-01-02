"""Watch > Next 2 days. Release dates, surprises and moves. Never publish market levels."""
from __future__ import annotations

import argparse
import base64
import csv
import gzip
import io
import json
import math
import re
import subprocess
import time
import zipfile
import zlib
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from statistics import median
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from research.c47_inputs.types_ import CAND, T
from . import calendar, markets

# Release calendar
# Freeze the backfill at the study weekend. Only the daily job consults changing files.
_ARCHIVE = Path(__file__).resolve().parents[1] / "research/c47_inputs/events.csv"
_FF_HISTORY = calendar.RAW + ("amedrycki/ForexFactoryScraper/708acbcf48840e70d9c904a1a1d547463a79133a/"
                              "forex_factory_history.csv")
_TV_HISTORY = calendar.TV.replace("/main/", "/1be75b1c5fb354bdfeadf44e4acd69b4c22a5f32/")
_PINS = {
    3: "9d8052a742960f610468e3fbab950ae261984177",
    14: "9aedca0b07e1fb37041e1c35e96edfbd033e9969",
    21: "7c2d526b037382f7bd6031206dfe3449eb6b4f6c",
    22: "b32e0f9553681425e390b85c2cd81a9651061b64",
    33: "b10de2c4b4a95db5ecc7ab7349a35f8b288a5fba",
    45: "c5eb9eb991690498ea564976d4d2f9cb5cb62b54",
}
_SCALE = {"K": 10**3, "M": 10**6, "B": 10**9, "T": 10**12}


def parse_number(value):
    """Return the published number and its scale. Never guess at unknown units or mixed fields."""
    text = str(value).strip().replace("−", "-").replace("–", "-").upper()
    match = re.fullmatch(r"([+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|[+-]?\.\d+)\s*([KMBT%]?)", text)
    if match:
        x = float(match[1].replace(",", ""))
        if math.isfinite(x):
            return x, match[2]
    return None, ""


def _convert(value, unit):
    x, scale = parse_number(value)
    if x is None or not scale or scale == unit:
        return x
    if scale in _SCALE and unit in _SCALE:
        return round(x * _SCALE[scale] / _SCALE[unit], 9)
    return None


def release_row(t, unit, actual=None, cons=None, prev=None, note=""):
    a, c, p = (_convert(v, unit) for v in (actual, cons, prev))
    # Decimal equality at the stated precision. Previous is a separate, possibly revised number.
    delta = None if a is None or c is None else float(Decimal(str(a)) - Decimal(str(c)))
    return dict(t=t, actual=a, cons=c, prev=p, surprise=delta, unit=unit, **({"note": note} if note else {}))


def _release_csv(n, name):
    """Read the exact public branch version in a full or shallow checkout. Backfill only."""
    ref, path = _PINS[n], f"research/c{n:02}/{name}.csv"
    try:
        data = subprocess.check_output(["git", "show", f"{ref}:{path}"], cwd=_ARCHIVE.parent, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.CalledProcessError):
        data = calendar.get(calendar.DESK + ref + "/" + path)
    return csv.DictReader(io.StringIO(data.decode("utf-8-sig")))


_POLICY = set(("US_FOMC EZ_ECB UK_BOE JP_BOJ AU_RBA NZ_RBNZ CA_BOC CH_SNB SE_RIKS NO_NORGES "
               "KR_BOK IN_RBI ID_BI PH_BSP TH_BOT TW_CBC MY_BNM CN_LPR").split())
_AUCTIONS = {"US_10Y", "US_30Y"}
_UNITS = {k: unit for unit, codes in {
    "K": "US_NFP US_ADP US_CLAIMS AU_JOBS CA_JOBS",
    "M": "US_EIA US_JOLTS",
    "B": "CN_TRADE CN_CREDIT US_GOODS",
    "pt": ("US_ISM_M US_ISM_S US_CONF US_UMICH US_CHICAGO US_EMPIRE US_PHILLY US_PMI "
           "DE_IFO DE_ZEW EZ_PMI UK_PMI JP_TANKAN CN_PMI CN_CAIXIN"),
    "x": "US_10Y US_30Y",
    "": "US_MINUTES AU_MINUTES US_CHAIR JP_UEDA US_REFUND SG_MAS OPEC",
}.items() for k in codes.split()}
_MEASURE = {
    "US_FOMC": "Fed funds target, upper bound", "US_GDP": "Advance GDP q/q annualised",
    "US_CHAIR": "Fed Chair speech", "JP_UEDA": "BoJ Governor speech", "OPEC": "OPEC or JMMC meeting",
    "US_EIA": "Crude stocks change, barrels", "US_GOODS": "Advance goods balance, USD",
    "US_RETAIL": "Retail sales ex autos m/m", "US_DURABLES": "Durable goods ex transport m/m",
    "US_30Y": "Bid-to-cover ratio", "US_10Y": "Bid-to-cover ratio",
    "EZ_ECB": "Main refinancing rate", "UK_JOBS": "Earnings incl. bonuses, 3m y/y",
    "JP_BOJ": "Short rate, upper bound for ranges", "JP_TANKAN": "Large manufacturers",
    "CN_TRADE": "Trade balance, USD", "CN_CREDIT": "New loans, CNY",
    "CN_CAIXIN": "Private manufacturing PMI", "CH_SNB": "Policy rate, formerly LIBOR or sight deposits",
    "KR_GDP": "Advance GDP q/q", "KR_EXPORTS": "Exports y/y", "TW_EXPORTS": "Exports y/y",
    **dict.fromkeys("IN_CPI KR_CPI ID_CPI PH_CPI TH_CPI TW_CPI".split(), "CPI y/y"),
}
# Same release can have many measures. Only pair a survey with its own print.
_TV_MEASURES = {
    "US_10Y": ("US", "10-Year Note Auction Bid-to-Cover"),
    "US_30Y": ("US", "30-Year Bond Auction Bid-to-Cover"),
    "US_PPI": ("US", "Core PPI MoM"), "US_RETAIL": ("US", "Retail Sales Ex Autos MoM"),
    "US_DURABLES": ("US", "Durable Goods Orders Ex Transp MoM"),
    "DE_CPI": ("DE", "Inflation Rate MoM Prel"), "FR_CPI": ("FR", "Inflation Rate MoM Prel"),
    "CA_CPI": ("CA", "Inflation Rate MoM"),
}
_C03 = {k: k for k in ("AU_RBA CA_BOC CA_CPI CH_SNB CN_CPI CN_PMI CN_TRADE ID_BI ID_CPI IN_CPI IN_RBI "
                       "JP_BOJ JP_CPI KR_BOK KR_CPI KR_EXPORTS NO_NORGES NZ_CPI NZ_RBNZ PH_BSP PH_CPI "
                       "SE_RIKS TH_BOT TH_CPI TW_EXPORTS").split()}
_C03.update(US_FED="US_FOMC", US_ISM="US_ISM_M",
            EA_ECB="EZ_ECB", EA_HICP="EZ_CPI", GB_CPI="UK_CPI", GB_BOE="UK_BOE",
            JP_TOKYO_CPI="JP_TOKYO", AU_CPI_M="AU_CPI", AU_EMP="AU_JOBS", CA_EMP="CA_JOBS")
_C22 = dict(core_m="US_CPI", pce_m="US_PCE", gdp="US_GDP", ppi="US_PPI", ny="US_EMPIRE",
            phl="US_PHILLY", ism_s_clock="US_ISM_S")
_C45 = dict(kr="KR_CPI", au="AU_CPI", jp="JP_WAGES", ea="EZ_CPI", es="ES_CPI", ch="CH_CPI", ca="CA_JOBS",
            cn="CN_CAIXIN", ph="PH_CPI", id="ID_CPI", th="TH_CPI", de="DE_CPI", fr="FR_CPI")
_FXS = {
    ("ID", "Bank Indonesia Rate"): "ID_BI", ("PH", "BSP Interest rate decision"): "PH_BSP",
    ("SE", "Riksbank Interest Rate Decision"): "SE_RIKS", ("NO", "Norges Bank Interest Rate Decision"): "NO_NORGES",
    ("TH", "BoT Interest Rate Decision"): "TH_BOT", ("MY", "BNM Interest Rate Decision"): "MY_BNM",
    ("NZ", "RBNZ Interest Rate Decision"): "NZ_RBNZ", ("CH", "SNB Interest Rate Decision"): "CH_SNB",
    ("CH", "Consumer Price Index (MoM)"): "CH_CPI", ("NZ", "Consumer Price Index (QoQ)"): "NZ_CPI",
    ("NZ", "Employment Change (QoQ)"): "NZ_JOBS", ("ID", "Inflation (YoY)"): "ID_CPI",
    ("TH", "Consumer Price Index (YoY)"): "TH_CPI",
    ("JP", "Labor Cash Earnings (YoY)"): "JP_WAGES",
    ("TW", "CBC (Taiwan) Interest Rate Decision"): "TW_CBC",
}
# Investing.com second calendar, archived in Singapore time (also used in C03/C45).
_INV = calendar.RAW + ("yiyousiow000814/XAUUSD-Calendar-Agent/ae0ec72cdc79430b0e806a719496c33c7fded4a3/"
                      "data/Economic_Calendar/{0}/{0}_calendar.csv")
_INV_NAMES = {
    ("EUR", "German CPI (MoM)"): "DE_CPI",
    ("GBP", "GDP (MoM)"): "UK_GDP",
    ("JPY", "Tokyo Core CPI (YoY)"): "JP_TOKYO", ("JPY", "National Core CPI (YoY)"): "JP_CPI",
    ("JPY", "Average Cash Earnings (YoY)"): "JP_WAGES",
    ("JPY", "Tankan Large Manufacturers Index"): "JP_TANKAN", ("JPY", "Industrial Production (MoM)"): "JP_IP",
    ("NZD", "Employment Change (QoQ)"): "NZ_JOBS", ("USD", "Crude Oil Inventories"): "US_EIA",
    ("USD", "Goods Trade Balance"): "US_GOODS", ("KRW", "GDP (QoQ)"): "KR_GDP",
    ("TWD", "Interest Rate"): "TW_CBC", ("MYR", "Interest Rate"): "MY_BNM",
    ("TWD", "CPI (YoY)"): "TW_CPI", ("TWD", "Exports (YoY)"): "TW_EXPORTS",
    ("KRW", "CPI (YoY)"): "KR_CPI", ("KRW", "Exports (YoY)"): "KR_EXPORTS",
    ("IDR", "Inflation (YoY)"): "ID_CPI", ("INR", "CPI (YoY)"): "IN_CPI",
    ("THB", "CPI (YoY)"): "TH_CPI", ("PHP", "CPI (YoY)"): "PH_CPI",
    **{(ccy, "Interest Rate Decision"): kind for ccy, kind in dict(SEK="SE_RIKS", NOK="NO_NORGES", KRW="KR_BOK",
        INR="IN_RBI", IDR="ID_BI", PHP="PH_BSP", THB="TH_BOT").items()},
}


def _release_inputs(recent, wanted):
    ff_key = "main" if recent else "b465688a0e3763f8d195edf8a917c8875a2c4cc8"
    fx_key = "main" if recent else "54a4ff8859715cb430f5b53503320c34e7ddfcea"
    urls = {
        "TradingView": calendar.TV if recent else _TV_HISTORY,
        "FF": calendar.RAW + f"QuarkFX/forex-economic-calendar/{ff_key}/output/forexfactory_21days.json",
        "FXStreet": calendar.RAW + f"catchymangos/-trmnl-fxstreet-calendar/{fx_key}/docs/calendar.json",
    }
    if recent:
        urls["Week"] = calendar.FF
        urls["Countries"] = calendar.DESK + "countries-data/countries.json"
    else:
        urls["Forex Factory"] = _FF_HISTORY
        if wanted.intersection(_INV_NAMES.values()):
            urls.update({year: _INV.format(year) for year in range(2010, 2027)})
    docs = {}
    with ThreadPoolExecutor(6) as pool:
        jobs = {name: pool.submit(calendar.get, url, 8 if recent else 40, 1 if recent else 3)
                for name, url in urls.items()}
        for name, job in jobs.items():
            try:
                data = job.result().decode("utf-8-sig")
                if isinstance(name, int) or name == "Forex Factory":
                    docs[name] = data
                    continue
                doc = json.loads(data)
                if name in {"Week", "FXStreet"}:
                    records = doc
                else:
                    records = doc.get("cal" if name == "Countries" else "events") if isinstance(doc, dict) else None
                if not isinstance(records, list) or not all(isinstance(r, dict) for r in records):
                    raise ValueError("Unexpected calendar format")
                docs[name] = doc
            except (OSError, ValueError) as exc:
                if not recent:
                    raise
                print("Release calendar unavailable:", name, type(exc).__name__)
    if recent and not docs:
        raise OSError("No calendar available for release history")
    return docs


def _investing(docs, types, wanted, rows, put):
    names = {key: k for key, k in _INV_NAMES.items() if k in wanted}
    for year in range(2010, 2027):
        if year not in docs:
            continue
        for r in csv.DictReader(io.StringIO(docs[year])):
            if not r["Actual"]:
                continue
            title = re.sub(r"\s+\((?:[A-Z][a-z][a-z]|Q[1-4])\)$", "", r["Event"].strip())
            k = names.get((r["Cur."], title))
            if not k or not re.fullmatch(r"\d\d:\d\d", r["Time"]):
                continue
            sgt = date.fromisoformat(r["Date"])
            if sgt.day == 1 and r["Time"] == "17:00" and not r["Forecast"]:
                continue  # month placeholders
            t = calendar.at(sgt, r["Time"], "Asia/Singapore")
            day = t.astimezone(ZoneInfo(types[k]["tz"])).date()
            if (k == "KR_GDP" and day.month not in (1, 4, 7, 10)) or (k == "JP_IP" and r["Time"] != "07:50"):
                continue  # later estimates
            if k == "DE_CPI":
                if day in rows[k] and day < date(2012, 5, 1):
                    put(k, t, "Investing.com", clock=True)
                continue
            if k == "US_EIA" and day == date(2022, 6, 29) and r["Time"] == "22:25":
                continue  # delayed week. The 22:30 print is the latest week with its own poll.
            if k == "UK_GDP" and day == date(2018, 7, 10):
                put(k, t, "Investing.com", r["Actual"], r["Forecast"], r["Previous"])
                continue
            if day not in rows[k] and k not in {"JP_TANKAN", "JP_IP", "JP_TOKYO", "JP_CPI", "JP_WAGES",
                                                "KR_GDP", "TW_CPI", "TW_CBC", "MY_BNM", "NZ_JOBS",
                                                "US_EIA", "US_GOODS"}:
                continue
            put(k, t, "Investing.com", r["Actual"], r["Forecast"], r["Previous"], fallback=True)


def _supplements(types, wanted, rows, put):
    # DGBAS monthly release workbooks, table 1, total row, same month a year earlier.
    # AsiaDecoded/Asia-vitals@60389a45 raw/tw/cpi_dgbas/releases/2026-{07..11}_t1.xlsx.
    # The database now revises four of these five. No pre-release poll in this archive.
    for day, actual in (("20260806", 2.54), ("20260908", 2.04), ("20261007", 2.73),
                        ("20261105", 2.33), ("20261208", 2.53)):
        put("TW_CPI", calendar.usual(types, "TW_CPI", date.fromisoformat(day)), "DGBAS", actual)
    # FXStreet snapshots in C45, 16 September, 24 September and 16 November.
    for day in ("20260903", "20261105"):
        put("MY_BNM", calendar.usual(types, "MY_BNM", date.fromisoformat(day)), "FXStreet", 2.75, 2.75, 2.75)
    put("TW_CBC", datetime.fromisoformat("2026-09-17T09:00Z"), "FXStreet", 2, 2, 2)
    # cbc.gov.tw/en/cp-448-197377-c4caa-2.html. FXStreet rounds the print to 2.1.
    put("TW_CBC", datetime.fromisoformat("2026-12-17T08:45Z"), "CBC", 2.125, 2.125, 2)
    # BLS USDL-12-0447 and USDL-13-0422 both explicitly say 10:00 EDT, not EST.
    for day in (date(2012, 3, 13), date(2013, 3, 12)):
        put("US_JOLTS", calendar.at(day, "10:00", "America/New_York"), "BLS", clock=True)
    # The first one-year LPR is a change of instrument. Do not subtract the legacy benchmark.
    put("CN_LPR", calendar.at(date(2019, 8, 20), "09:30", "Asia/Shanghai"), "BIS policy rates", 4.25)
    # Dates from Treasury's Official Remarks on Quarterly Refunding by Calendar Year archive.
    for day in ("20100203 20100505 20100804 20101103 20110202 20110504 20110803 20111102 20120201 "
                "20120502 20120801 20121031 20130206 20130501 20130731 20131106 20140205 20140430").split():
        put("US_REFUND", calendar.usual(types, "US_REFUND", date.fromisoformat(day)), "US Treasury")
    if wanted.intersection(_POLICY | {"SG_MAS"}):
        for r in _release_csv(14, "results/meetings"):
            k = {"US_FOMC_DECISION": "US_FOMC", "SE_RIKSBANK": "SE_RIKS"}.get(r["event"], r["event"])
            day = date.fromisoformat(r["date"])
            if k not in wanted or day in rows[k]:
                continue
            t = datetime.fromisoformat(r["release_utc"]) if r["release_utc"] else calendar.usual(types, k, day)
            put(k, t, "C14 meeting dates", note="" if r["release_utc"] else "Day only. Usual time.")

    # BIS WS_CBPOL daily policy rates as of 22 Dec 2026. Only use levels for independently
    # dated decisions. Map effective dates back to the announcements (e.g. 21 -> 20 Dec in Sweden).
    # First tuple is the target in force on entry. Include the two off-cycle RBI decisions.
    targets = {
        "IN_RBI": [(0, 4.75), (20100319, 5), (20100420, 5.25), (20100702, 5.5), (20100727, 5.75),
                   (20100916, 6), (20101102, 6.25), (20110125, 6.5), (20110317, 6.75), (20110503, 7.25),
                   (20110616, 7.5), (20110726, 8), (20110916, 8.25), (20111025, 8.5)],
        "TH_BOT": [(0, 1.25), (20100714, 1.5), (20100825, 1.75), (20101201, 2)],
        "PH_BSP": [(0, 4), (20110324, 4.25), (20110505, 4.5)],
        "KR_BOK": [(0, 2), (20100709, 2.25), (20101116, 2.5)],
        "MY_BNM": [(0, 2), (20100304, 2.25), (20100513, 2.5), (20100708, 2.75), (20110505, 3)],
        "NO_NORGES": [(0, 1.75), (20100505, 2), (20110512, 2.25), (20111214, 1.75)],
        "SE_RIKS": [(0, 2), (20111220, 1.75)],
    }
    # RBI press releases 22208 and 22766 came out after the Indian close. Evening reports give
    # an upper bound on the clock, not a publication minute. Suppress hourly windows for both.
    for d, bound in (("20100319", "20:09"), ("20100702", "19:27")):
        put("IN_RBI", calendar.at(date.fromisoformat(d), bound, "Asia/Kolkata"),
            "RBI", note="Day only. Off-cycle evening decision.")
    if first_bi := rows.get("ID_BI", {}).get(date(2012, 1, 12)):
        first_bi["prev"] = 6  # BIS WS_CBPOL, effective since 10 November 2011
    for k in targets.keys() & wanted:
        for day, row in rows[k].items():
            if row["actual"] is not None or day >= date(2014, 5, 8):
                continue
            n = int(day.strftime("%Y%m%d"))
            actual = max(x for x in targets[k] if x[0] <= n)[1]
            previous = max(x for x in targets[k] if x[0] < n)[1]
            put(k, row["t"], "BIS policy rates", actual, None, previous, note=row.get("note", ""))


def _historic(types, wanted, rows, put):
    # C45 uses y/y German and French inflation. Take their release clocks alone.
    for r in _release_csv(45, "inputs/events"):
        k = _C45.get(r["release"])
        if k not in wanted or not r["actual"]:
            continue
        t = datetime.fromisoformat(r["time_utc"])
        if k in {"DE_CPI", "FR_CPI"}:
            put(k, t, "C45", clock=True)
        elif not (k == "TH_CPI" and str(t.date()) == "2021-04-05"):
            put(k, t, "C45", r["actual"], r["consensus"])
    for r in _release_csv(22, "tables/calendar_selected"):
        t = datetime.fromisoformat(r["time_utc"])
        if r["release"] == "headline_y" and str(t.date()) == "2025-12-18":
            put("US_CPI", t, "C22", note="Annual figures only. No monthly core CPI after the shutdown.")
        elif r["release"] in _C22:
            put(_C22[r["release"]], t, "C22", r["actual"], r["consensus"])
    # C03 restores publisher times, pre-release polls where known and unscheduled decisions.
    # Keep blanks explicit, especially BoJ monetary-base targeting in 2013–15.
    for r in _release_csv(3, "events"):
        t = datetime.fromisoformat(r["release_utc"])
        if r["event"] == "GB_PAY" and r["release_local_date"] == "2019-03-19":
            put("UK_JOBS", t, "C03", clock=True)
        elif r["event"] in {"US_CORE_CPI", "US_CORE_PCE"}:
            # C22 uses a consistent survey series. C03 additionally checks the publisher's clock.
            put("US_CPI" if r["event"] == "US_CORE_CPI" else "US_PCE", t, "C03", clock=True)
        elif r["event"] in _C03:
            put(_C03[r["event"]], t, "C03", r["actual"], r["consensus"],
                note="Unscheduled decision." if r["unscheduled"] == "1" else "")
    for r in _release_csv(21, "data/events"):
        if r["release"] in {"ADP", "JOLTS", "NFP"}:
            put("US_" + r["release"], datetime.fromisoformat(r["time_utc"]), "C21",
                r["actual"], r["consensus"], r["previous"])
    # Rate decisions only. In C33 both target and consensus are in basis points, not percentages.
    for r in _release_csv(33, "events"):
        k = {"Fed": "US_FOMC", "BoJ": "JP_BOJ", "ECB": "EZ_ECB", "BoE": "UK_BOE"}.get(r["entity"])
        if k in wanted and r["unit"] == "bp" and r["kind"] in {"5", "6"}:
            day = date.fromisoformat(r["date"])
            if day in rows[k]:
                put(k, rows[k][day]["t"], "C33", float(r["actual"]) / 100, float(r["consensus"]) / 100)
    _supplements(types, wanted, rows, put)


def _factory(docs, types, put):
    names = {tuple(x): k for k, v in types.items() for x in v["ff"]}

    def add(stamp, ccy, title, a, c, p):
        k = names.get((ccy, title))
        if title == "Prelim GDP q/q" and ccy == "USD" and stamp.startswith("2025-12-23"):
            k = "US_GDP"  # first report after the shutdown
        if not k:
            k = next((v for (currency, pattern), v in calendar.SPEECH.items()
                      if ccy == currency and re.fullmatch(pattern, title) and title.endswith("Speaks")), None)
        if not k or title in {"Trimmed Mean CPI q/q", "Trade Balance"}:
            return  # quarterly trimmed CPI and CNY balances are distinct series
        t = datetime.fromisoformat(stamp)
        if k == "US_EMPIRE" and t.date() == date(2019, 10, 14):
            t = calendar.at(date(2019, 10, 15), "08:30", "America/New_York")
        if k == "DE_CPI" and t.minute == 59:
            t = calendar.at(t.date(), "14:00", "Europe/Berlin")
        if k in _AUCTIONS:
            # Forex Factory reports yield | bid-to-cover. Discard the yield entirely.
            a, c, p = str(a).partition("|")[2], "", str(p).partition("|")[2]
        if k in {"US_FOMC", "JP_BOJ"}:
            a, c, p = (str(v).lstrip("<") if v is not None else None for v in (a, c, p))
        put(k, t, "Forex Factory", a, c, p, fallback=a in (None, ""))

    for t, ccy, _, title, a, c, p in csv.reader(io.StringIO(docs.get("Forex Factory", ""))):
        add(t, ccy, title.strip(), a, c, p)
    for r in docs.get("FF", {}).get("events", []) + docs.get("Week", []):
        add(r.get("datetime") or r["date"], r["country"], r["title"], r.get("actual"),
            r.get("forecast"), r.get("previous"))


def _current(docs, types, put, start, now, recent):
    if recent:
        dated = calendar.hand(types) + calendar.countries(types, docs.get("Countries", {"cal": []}), start, now)[0]
        # Use the desk's dated notices for publications without a regular numeric feed.
        for item in calendar.library(types, _ARCHIVE.parents[2] / "supabase/migrations"):
            if item["type"] in {"SG_MAS", "US_REFUND", "US_MINUTES", "TW_CPI"}:
                dated.append(item)
        for r in dated:
            put(r["type"], r["t"], "Published dates", fallback=True)
    for r in docs.get("FXStreet", []):
        k = _FXS.get((r["country"], r["name"]))
        if k and r.get("actual") not in (None, ""):
            a = r["actual"]
            if k == "TW_CBC":
                x, _ = parse_number(a)
                if x is None or x * 8 % 1:
                    a = None  # feed rounds some 12.5 bp moves to one decimal place
            put(k, datetime.fromisoformat(r["date_utc"]), "FXStreet", a, r.get("consensus"), r.get("previous"))
    tv = {_TV_MEASURES.get(k, tuple(v["tv"][0])): k for k, v in types.items() if v["tv"]}
    for r in docs.get("TradingView", {}).get("events", []):
        k = tv.get((r["country"], r["title"]))
        if not k or k == "CN_CREDIT":
            # TV backfills the observed loan amount on a provisional date. FF has the actual time.
            continue
        t = datetime.fromisoformat(r["date"])
        if r.get("actual") is not None or r.get("forecast") is not None or not _UNITS.get(k, "%"):
            put(k, t, "TradingView", *(calendar.number(r.get(x), r) for x in ("actual", "forecast", "previous")),
                fallback=r.get("actual") is None or k == "JP_WAGES")
    _factory(docs, types, put)


_DROP = {
    # Duplicate or wrong calendar dates. Keep Empire on the Tuesday after Columbus Day.
    ("US_EMPIRE", "2019-10-14"), ("US_CLAIMS", "2026-12-24"), ("ID_BI", "2015-07-08"),
    ("TH_BOT", "2023-05-30"), ("TW_CBC", "2022-12-12"),
    ("CN_CREDIT", "2026-12-10"),  # provisional. Confirmed on the 14th.
}
_REGIME = {
    ("ID_BI", "2016-08-19"), ("PH_BSP", "2016-06-23"), ("CH_SNB", "2014-12-18"),
    ("CH_SNB", "2019-06-13"), ("JP_BOJ", "2016-01-29"),
}
# MAS Past Monetary Policy Decisions, through October 2026. Unlisted meetings held all settings.
# mas.gov.sg/monetary-policy/past-monetary-policy-decisions
_MAS = {
    "2010-04-14": "Slope raised and band re-centred higher.",
    "2010-10-14": "Slope raised and band widened slightly.",
    "2011-04-14": "Band re-centred higher.",
    "2011-10-14": "Slope lowered.",
    "2012-04-13": "Slope raised slightly and band narrowed.",
    "2015-01-28": "Slope lowered.",
    "2015-10-14": "Slope lowered slightly.",
    "2016-04-14": "Slope set to zero.",
    "2018-04-13": "Slope raised slightly.",
    "2018-10-12": "Slope raised slightly.",
    "2019-10-14": "Slope lowered slightly.",
    "2020-03-30": "Slope set to zero and band re-centred lower.",
    "2021-10-14": "Slope raised slightly.",
    "2022-01-25": "Slope raised slightly.",
    "2022-04-14": "Slope raised slightly and band re-centred higher.",
    "2022-07-14": "Band re-centred higher.",
    "2022-10-14": "Band re-centred higher.",
    "2025-01-24": "Slope lowered slightly.",
    "2025-04-14": "Slope lowered slightly.",
    "2026-04-14": "Slope raised slightly.",
    "2026-07-27": "Slope raised very slightly.",
}


_GAPS = {
    "US_CPI": "2025 shutdown. No November release. December had annual data only.",
    "US_NFP": "2025 shutdown. The October and November payroll figures came out together in December.",
    "US_PCE": "The 2018–19 and 2025 shutdowns delayed releases. Combined releases count once.",
    "US_GOODS": "The 2018–19 and 2025 shutdowns interrupted advance reports.",
    "US_GDP": "The 2018–19 and 2025 shutdowns delayed the first estimate.",
    "US_RETAIL": "The 2018–19 and 2025 shutdowns delayed releases.",
    "US_DURABLES": "The 2018–19 and 2025 shutdowns delayed releases.",
    "US_ECI": "The September 2025 quarter came out in December after the shutdown.",
    "US_PPI": "The 2025 shutdown delayed releases. Combined releases count once.",
    "US_JOLTS": "The 2025 shutdown delayed releases. Combined releases count once.",
    "US_CLAIMS": "No regular releases during the autumn 2025 shutdown.",
    "US_EIA": "Combined releases after the June 2022 outage and November 2023 upgrade count once.",
    "US_ADP": "ADP paused publication in summer 2022 and changed methodology on resumption.",
    "US_REFUND": "08:30 New York is the usual release time on older Treasury dates.",
    "OPEC": "Most meetings have a date only. Daily moves use the calendar’s end-of-day time.",
    "DE_CPI": "14:00 Frankfurt is a proxy on 29 March and 26 November 2010.",
    "UK_RETAIL": "The July 2025 report was delayed from 22 August to 5 September.",
    "JP_BOJ": "No comparable short-rate target from April 2013 to December 2015.",
    "DE_IFO": "April 2018 rebase. Each print uses the poll on its own scale.",
    "CN_TRADE": "January and February are reported together from 2020.",
    "CN_ACT": "January and February are reported together.",
    "IN_CPI": "No comparable monthly release during the spring 2020 lockdown.",
    "NZ_RBNZ": "Two additional 2020 announcements concerned asset purchases, with no cash-rate decision.",
    "SE_RIKS": "Additional policy announcements include measures other than rate decisions.",
    "AU_CPI": "Monthly indicator from October 2022, then full monthly CPI from November 2025.",
    "SG_MAS": "Exchange-rate policy statements. No comparable policy rate.",
}
for _key in ("ID_BI ID_CPI IN_CPI KR_CPI KR_EXPORTS KR_GDP PH_CPI TH_CPI TW_CBC TW_CPI TW_EXPORTS").split():
    _GAPS[_key] = (_GAPS.get(_key, "") + " Earlier release dates could not be confirmed.").strip()


def _release_sheet(k, kind, by_day, sources, recent):
    events = []
    for day, row in sorted(by_day.items()):
        if (k, str(day)) in _DROP:
            continue
        if recent and row["actual"] is None and _UNITS.get(k, "%") and k not in _POLICY:
            # A tentative calendar day may survive alongside a rescheduled release.
            if any(v["actual"] is not None and abs(d - day) <= calendar.NEAR for d, v in by_day.items()):
                continue
        if k == "OPEC" and row["t"].minute == 59:
            row.update(note="Day only. Announcement time unavailable.")
        if k == "SG_MAS" and day <= date(2026, 10, 14):
            sources.add("MAS")
            action = _MAS.get(str(day), "Band settings unchanged.")
            row["note"] = (row.get("note", "") + " " + action).strip()
        if k == "DE_IFO" and str(day) in {"2020-03-19", "2020-03-25"}:
            row["note"] = "Early March estimate." if day.day == 19 else "Scheduled March release after early estimate."
        if k == "US_10Y" and day == date(2019, 6, 21):
            row["note"] = "Additional reopening of the 12 June issue."
        if k == "JP_BOJ" and date(2013, 4, 4) <= day < date(2016, 1, 29):
            row.update(prev=None)
        if k == "JP_BOJ" and day == date(2024, 3, 19):
            row["note"] = "New corridor. Change measured to the upper bound."
        if k == "NZ_RBNZ" and day in {date(2020, 3, 23), date(2020, 4, 7)}:
            row["note"] = "Asset purchases announced." if day.month == 3 else "Asset purchases extended."
        if k in _POLICY and row["actual"] is not None:
            if (k, str(day)) in _REGIME:
                row.update(prev=None, note="New target. No comparable prior rate.")
            # Some archives put the new rate in the previous column on
            # unscheduled decisions, or miss an intervening emergency cut.
            # Use the last comparable decision, never a previous value as a poll.
            elif events and events[-1]["actual"] is not None and (row["t"] - events[-1]["t"]).days < 140:
                row["prev"] = events[-1]["actual"]
        events.append(row)
    measure = _MEASURE.get(k, kind["ff"][0][1] if kind["ff"] else kind["name"])
    gaps = [_GAPS[k]] if k in _GAPS else []
    if not recent:
        missing = [str(d) for d, v in sorted(by_day.items()) if v["actual"] is None and (k, str(d)) not in _DROP]
        if missing and _UNITS.get(k, "%") and k not in {"JP_BOJ", "NZ_RBNZ", "SE_RIKS", "US_CPI"}:
            gaps.append("Missing prints on " + (", ".join(missing) if len(missing) <= 4 else
                        f"{len(missing)} dates, {missing[0]} to {missing[-1]}") + ".")
    return dict(measure=measure, policy=k in _POLICY, sources=sorted(sources), gaps=gaps, events=events)


def releases(now, kinds, *, recent=False):
    """Past announcements by issuer day. Keep even the dates with no usable survey or print."""
    types, wanted = calendar.study(), set(kinds)
    docs = _release_inputs(recent, wanted)
    start = now - timedelta(days=21) if recent else datetime(2010, 1, 1, tzinfo=UTC)
    rows, sources = defaultdict(dict), defaultdict(set)

    def put(k, t, source, actual=None, cons=None, prev=None, *, note="", fallback=False, clock=False):
        if k not in wanted or not start <= t <= now:
            return
        day = t.astimezone(ZoneInfo(types[k]["tz"])).date()
        old = rows[k].get(day)
        unit = _UNITS.get(k, "%")
        if clock and old:
            old["t"] = t.astimezone(UTC)
        elif fallback and old and (old["actual"] is not None or actual in (None, "")):
            if not unit or old["actual"] != _convert(actual, unit):
                return
            previous = _convert(prev, unit) if old["prev"] is None else None
            survey = _convert(cons, unit) if old["cons"] is None and old["actual"] is None else None
            if previous is None and survey is None:
                return
            if previous is not None:
                old["prev"] = previous
            if survey is not None:
                old["cons"] = survey
        else:
            if old and prev in (None, ""):
                prev = old["prev"]
            if not unit:
                actual = cons = prev = None
            stamp = old["t"] if old and fallback else t.astimezone(UTC)
            rows[k][day] = release_row(stamp, unit, actual, cons, prev, note)
        sources[k].add(source)

    if not recent:
        with _ARCHIVE.open(newline="") as f:
            for r in csv.DictReader(f):
                put(r["type"], datetime.fromisoformat(r["utc"]), "Study")
    _current(docs, types, put, start, now, recent)
    if not recent:
        _investing(docs, types, wanted, rows, put)
        _historic(types, wanted, rows, put)
    return {k: _release_sheet(k, types[k], rows[k], sources[k], recent) for k in sorted(wanted)}


def release_audit(records):
    """Print date and clock changes from the supplied study calendar before any weekly cut."""
    types, before = calendar.study(), defaultdict(dict)
    with _ARCHIVE.open(newline="") as f:
        for r in csv.DictReader(f):
            k, t = r["type"], datetime.fromisoformat(r["utc"])
            before[k][t.astimezone(ZoneInfo(types[k]["tz"])).date()] = t
    for k, sheet in records.items():
        tz = ZoneInfo(types[k]["tz"])
        after = {r["t"].astimezone(tz).date(): r["t"] for r in sheet["events"]}
        assert len(after) == len(sheet["events"]), k
        added, removed = after.keys() - before[k].keys(), before[k].keys() - after.keys()
        changed = {d for d in after.keys() & before[k].keys() if before[k][d] != after[d]}
        print(k, len(after), "added", len(added), "removed", len(removed), "clocks", len(changed),
              "surveys", sum(r["surprise"] is not None for r in sheet["events"]), *sheet["gaps"])


# Market observations
# Study clocks in UTC, including its fixed H.10/ECB cutoffs. For Yahoo use
# the *exchange date* of the bar. The epoch at the head of a bar is not its close.
_INDEX = markets.INDEX | dict(SSEC="000001.SS", NZ50="^NZ50", TSX="^GSPTSE", OMX="^OMX",
                             PSEI="PSEI.PS", SET="^SET.BK", KLCI="^KLSE")
_CLOSE = dict(SPX=21, NDX=21, RTY=21, DXY=21, SX5E=16.6, DAX=16.6, FTSE=16.6, N225=6.6,
              HSI=8.2, HSCEI=8.2, SSEC=7.1, ASX200=6.2, NZ50=5, TSX=21, SMI=16.6, OMX=16.6,
              KOSPI=6.6, KOSDAQ=6.6, NIFTY=10.1, JKSE=9.3, PSEI=7.3, SET=10, TAIEX=5.6, KLCI=9, STI=9.3)
_YCLOCK = dict(US=21, EU=11, UK=16.5, JP=6, AU=6.5, CA=21, SE=15, KR=7, SG=9)
_PUBLISHER = dict(US="US Treasury", EU="ECB AAA spot", UK="Bank of England nominal spot", JP="Japan MoF",
                  AU="RBA F2", CA="Bank of Canada", SE="Riksbank", KR="Bank of Korea", SG="MAS")
_CURRENCIES = "EUR GBP AUD NZD JPY CAD CHF SEK NOK KRW CNH SGD INR IDR PHP THB TWD MYR".split()
_LEG = {c: c+"USD" if c in {"EUR", "GBP", "AUD", "NZD"} else "USD"+c for c in _CURRENCIES}
_FUTURES = {"GOLD": "GC", "COPPER": "HG", "WTI": "CL", "BRENT": "BZ"}
_NAMES = dict(SSEC="Shanghai Composite", NZ50="NZX 50", TSX="S&P/TSX Composite", OMX="OMX Stockholm 30",
              SET="SET Index", KLCI="FTSE Bursa Malaysia KLCI")
_WEEKLY = {"US_CLAIMS", "US_EIA"}
_SGT = ZoneInfo("Asia/Singapore")
_HERE = Path(__file__).with_name("history")
_TYPES = calendar.study()
_FREEZE = datetime(2026, 12, 27, tzinfo=UTC)
_CARRY = "https://codeload.github.com/mayank201181/Claudemacrotrades/zip/refs/heads/nextdays-data"
_LOST = "Previous history unavailable. Showing the fixed archive through 24 Dec 2026. Later additions may be missing."
_TIMEOUT = "The history refresh did not finish. The previous releases are still shown."


def candidates(kind):
    named = [r["m"] for r in _TYPES[kind]["markets"]]
    return list(dict.fromkeys(named + CAND[T[kind]["grp"]]))


def market_info(key):
    if markets.is_yield(key):
        name, chart, source = markets.name(key), f"CRV_{key[:2]}_GOV_{key[2:]}", _PUBLISHER[key[:2]]
    elif key in _INDEX:
        name, chart = _NAMES.get(key, markets.name(key)), "GOLD_FUT" if key == "GOLD" else key
        source = "Yahoo Finance" + (", switch returns removed" if key in _FUTURES else "")
    else:
        name, chart = key[:3]+"/"+key[3:], key
        source = ("ECB references" if key in {"USDIDR", "USDPHP"} else
                  "Fed H.10 (CNY proxy for CNH)" if "CNH" in key else "Fed H.10")
        source += ", Yahoo hourly"
    return dict(id=key, name=name, unit="bp" if markets.is_yield(key) else "%",
                chart=None if key in {"SGDMYR", "NZ50"} else chart, source=source)


def yahoo(key, hourly, start, now):
    """Bar ends in UTC. Never call the daily currency route, including on a failed fixing."""
    if key == "RTY_FUT":   # original study diagnostic only. The public history uses the cash index.
        ticker = "RTY=F"
    elif key in _INDEX:
        ticker = _INDEX[key]
    elif hourly and key in _LEG.values():
        ticker = (key[3:] if key.startswith("USD") else key) + "=X"
    else:
        raise ValueError("No such series")
    span = "60m&range=730d" if hourly and start.year <= 2009 else (
        ("60m" if hourly else "1d") + f"&period1={int(pd.Timestamp(start, tz='UTC').timestamp())}&period2={int(now.timestamp())}")
    for host in ("query1", "query2"):
        try:
            url = f"https://{host}.finance.yahoo.com/v8/finance/chart/{ticker.replace('^', '%5E')}?interval={span}"
            q = json.loads(calendar.get(url, 15, 1))["chart"]["result"][0]
            idx = pd.to_datetime(q["timestamp"], unit="s", utc=True)
            if hourly:
                idx += pd.Timedelta(hours=1)
            else:
                idx = idx.tz_convert(q["meta"]["exchangeTimezoneName"]).tz_localize(None).normalize().tz_localize("UTC")
                idx += pd.Timedelta(hours=_CLOSE.get(key, 18.4))
            s = pd.Series(q["indicators"]["quote"][0]["close"], index=idx, dtype=float).dropna()
            s = s[(s.index <= now) & (s > 0)]
            if not hourly:
                s = s[s.index.weekday < 5]
            if s.empty:
                raise ValueError("No complete bars")
            return s[~s.index.duplicated()].sort_index()
        except (OSError, KeyError, TypeError, IndexError, ValueError):
            if host == "query2":
                raise


def clean_bars(series, fx):
    """Two passes as in study.py. Retain the times of rejected prints for the warning."""
    bad = set()
    limit = .006 if fx else .03
    for _ in range(2):
        prior, following = series.shift(), series.shift(-1)
        jump = (series / prior - 1).abs()
        rejected = (jump > limit) & ((series / following - 1).abs() > limit) & ((following / prior - 1).abs() < jump / 3)
        bad.update(series.index[rejected])
        series = series[~rejected]
    return series, bad


def quoted(values, hour, now):
    s = pd.Series(values, dtype=float).dropna().sort_index()
    s.index = pd.to_datetime(s.index, utc=True) + pd.Timedelta(hours=hour)
    return s[(s.index.weekday < 5) & (s.index <= now) & np.isfinite(s)]


def h10(key, start, now):
    from hybrid import fx_sources
    symbol = "USDCNY" if key == "USDCNH" else key
    dates = fx_sources.archive(symbol, start, now.date())
    return quoted(dates, 16.5, now)


def treasury(year):
    url = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
           f"{year}/all?type=daily_treasury_yield_curve&field_tdr_date_value={year}&page&_format=csv")
    rows = list(csv.DictReader(io.StringIO(calendar.get(url, 12, 2).decode("utf-8-sig"))))
    return {"US"+tenor+"Y": markets._table([[row["Date"], row[tenor+" Yr"]] for row in rows], 0, 1, "%m/%d/%Y")
            for tenor in ("2", "10")}


def ecb_fx(start, now):
    series = "https://data-api.ecb.europa.eu/service/data/EXR/D.PHP+IDR+USD.EUR.SP00.A"
    data = calendar.get(f"{series}?startPeriod={start}&format=csvdata", 20, 2)
    fx = pd.read_csv(io.BytesIO(data), usecols=["TIME_PERIOD", "CURRENCY", "OBS_VALUE"])
    rates = fx.pivot(index="TIME_PERIOD", columns="CURRENCY", values="OBS_VALUE")
    return {"USD"+key: quoted((rates[key] / rates.USD).dropna(), 12.7, now) for key in ("IDR", "PHP")}


def _nominal_archive(url, start):
    """The monthly BoE file alone has too few sessions for any size.
    The newest multi-year workbook sits at the end of a growing zip.
    Read its suffix first, then the complete zip if an older member is needed."""
    for headers in ({"Range": "bytes=-4000000"}, {}):
        try:
            with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0", **headers}), timeout=15) as response:
                data = response.read(80_000_000)
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                if all(info.header_offset >= 0 for info in z.infolist() if _nominal_file(info.filename, start)):
                    return data
        except (OSError, zipfile.BadZipFile):
            if not headers:
                raise
    raise ValueError("Incomplete BoE history")


def _nominal_file(path, start):
    years = [int(y) for y in re.findall(r"\d{4}", path)]
    return (path.lower().endswith(".xlsx") and "nominal" in path.lower()
            and (not years or max(years) >= start.year or "present" in path.lower()))


def uk_spot(start, recent):
    """BoE 4. spot curve, same two tenors and compounding as yields.py."""
    import openpyxl
    out = {"UK2Y": {}, "UK10Y": {}}
    for file in ("glcnominalddata", "latest-yield-curve-data"):
        url = "https://www.bankofengland.co.uk/-/media/boe/files/statistics/yield-curves/"+file+".zip"
        data = _nominal_archive(url, start) if file == "glcnominalddata" else calendar.get(url, 15 if recent else 40, 2)
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for path in archive.namelist():
                if not _nominal_file(path, start):
                    continue
                book = openpyxl.load_workbook(io.BytesIO(archive.read(path)), read_only=True, data_only=True)
                try:
                    rows = book[next(s for s in book.sheetnames if s.strip().startswith("4"))].values
                    head = next(r for r in rows if str(r[0]).strip() == "years:")
                    cols = {f"UK{y}Y": head.index(y) for y in (2, 10)}
                    for r in rows:
                        if isinstance(r[0], datetime) and r[0].date() >= start:
                            for k, i in cols.items():
                                if isinstance(r[i], (float, int)):
                                    out[k][r[0].date()] = 100*r[i]
                finally:
                    book.close()
    return out


def _rate_archives(cc):
    """C03 public archives of the named publishers for the one-off build.
    Keep these vintage reads separate from the direct daily readers."""
    raw = calendar.RAW

    def records(path):
        return csv.DictReader(io.StringIO(calendar.get(raw+path).decode("utf-8-sig")))

    out = defaultdict(dict)
    if cc == "CA":
        path = ("CanadaObservatory/canada-observatory/76459b7e9e4f6c8c4d7e4b95356dd76ce40e1ff5/"
                "data/economics/boc_bond_yields.csv")
        for r in records(path):
            for y in ("2", "10"):
                if r["y"+y]:
                    out["CA"+y+"Y"][date.fromisoformat(r["date"])] = float(r["y"+y])*100
    elif cc == "SE":
        path = "danielengerby1/Swedish-rates-monitor/09e4ce791c32504469020f5c56130f6615b03f38/data/rates.json"
        daily = json.loads(calendar.get(raw+path))["daily"]
        for y in ("2", "10"):
            out["SE"+y+"Y"] = {date.fromisoformat(d): float(v)*100
                              for d, v in zip(daily["dates"], daily["series"]["gb"+y+"y"], strict=True) if v is not None}
    elif cc == "KR":
        for y in ("3", "10"):
            path = ("hyunkyu-grit/dashboard/1ac9351262e40fbd3d42993f4cd535b720881d67/"
                    f"rateslab/backend/data/raw/bigfoot_ktb{y}y_d.csv")
            out["KR"+y+"Y"] = {date.fromisoformat(r["TIME"]): float(r["DATA_VALUE"])*100 for r in records(path)}
        for r in records("dlrjsdndlsepdy/rate-dashboard/03dfc0294fd1bebf04a2ae55dd8b3ffbc5e45e6c/data/rates.csv"):
            for y in ("3", "10"):
                if r["ktb"+y]:
                    out["KR"+y+"Y"].setdefault(date.fromisoformat(r["date"]), float(r["ktb"+y])*100)
    elif cc == "SG":
        for yr in range(2010, 2027, 4):
            path = f"guilhermecorsini/auction-cycle/ef4a2f7d714a984c6204f00ef9e4f82dce83abd7/sgs_{yr}.csv"
            year = month = ""
            for r in csv.reader(io.StringIO(calendar.get(raw+path).decode("utf-8-sig", "replace"))):
                if len(r) >= 6 and r[2].strip().isdigit():
                    year, month = r[0] or year, r[1] or month
                    d = datetime.strptime(f"{year} {month} {r[2]}", "%Y %b %d").date()
                    if r[3]:
                        out["SG2Y"][d] = 100*float(r[3])
    return out


def official(cc, start, recent):
    if cc == "JP":
        return markets.mof(start)
    if cc == "UK":
        return uk_spot(start, recent)
    if cc == "AU":
        rows = markets._csv("https://www.rba.gov.au/statistics/tables/csv/f2-data.csv")
        head = next(r for r in rows if r and r[0] == "Series ID")
        return {f"AU{y}Y": markets._table(rows, 0, head.index(f"FCMYGBAG{y}D"), "%d-%b-%Y", "%d/%m/%Y")
                for y in (2, 10)}
    if cc == "EU":
        out = {}
        for y in ("2Y", "10Y"):
            rows = markets._csv("https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_"
                                f"{y}?startPeriod={start}&format=csvdata")
            out["EU"+y] = markets._table(rows, rows[0].index("TIME_PERIOD"), rows[0].index("OBS_VALUE"), "%Y-%m-%d")
        return out
    if not recent:
        return _rate_archives(cc)
    if cc == "KR":
        return markets.bok(start)
    if cc == "SG":
        return markets.mas(start)
    if cc == "SE":
        out = {}
        for y in ("2Y", "10Y"):
            url = f"https://api.riksbank.se/swea/v1/Observations/SEGVB{y}C/{start}"
            out["SE"+y] = {date.fromisoformat(r["date"]): 100*r["value"] for r in json.loads(calendar.get(url))}
        return out
    if cc == "CA":
        fields = {"CA2Y": "BD.CDN.2YR.DQ.YLD", "CA10Y": "BD.CDN.10YR.DQ.YLD"}
        url = "https://www.bankofcanada.ca/valet/observations/" + ",".join(fields.values())
        rows = json.loads(calendar.get(f"{url}/json?start_date={start}"))["observations"]
        return {key: {date.fromisoformat(r["d"]): 100*float(r[item]["v"]) for r in rows if r.get(item, {}).get("v")}
                for key, item in fields.items()}
    raise ValueError("Unknown yield source")


def without_switches(key, daily, hourly):
    """Keep the exchange clock. Subtract the entire switch return, never publish it as a flat day."""
    from seasonality.moves_rolls import switches
    dates = switches(_FUTURES[key], daily.index.date)
    change = daily.diff().where(daily.index.strftime("%Y-%m-%d").isin(dates), 0)
    daily = daily - change.fillna(0).cumsum()
    # The Globex session rolls the evening before its label. Remove the
    # crossing step at the first quoted bar of that session as well.
    session = (hourly.index.tz_convert("America/New_York") + pd.Timedelta(hours=6)).strftime("%Y-%m-%d")
    crossing = ~session.duplicated() & session.isin(dates)
    hourly = hourly - hourly.diff().where(crossing, 0).fillna(0).cumsum()
    return daily, hourly, dates, hourly.index[crossing]


def dollar_cross(key, all_series, hourly):
    def leg(ccy):
        return all_series[_LEG[ccy]] * (1 if _LEG[ccy].startswith("USD") else -1)
    both = pd.concat([leg(key[3:]), leg(key[:3])], axis=1)
    if hourly:
        both = both.ffill(limit=3)
    return (both.iloc[:, 0] - both.iloc[:, 1]).dropna()


def _empty():
    return pd.Series(index=pd.DatetimeIndex([], tz="UTC"), dtype=float)


def observations(wanted, now, *, recent=False):
    """Dated observations in bp or 100 × log units. All levels live only in memory."""
    start = (now - timedelta(days=430)).date() if recent else date(2009, 1, 1)
    needed = set(wanted)
    for key in wanted:
        if key not in _INDEX and not markets.is_yield(key) and "USD" not in key:
            needed.update((_LEG[key[:3]], _LEG[key[3:]]))
    daily, hourly, rejected, rolls, crossings = {}, {}, defaultdict(set), {}, {}
    yields = defaultdict(dict)
    with ThreadPoolExecutor(10) as pool:
        jobs = {}
        for key in sorted(needed):
            if key in _INDEX or key in _LEG.values():
                jobs[pool.submit(yahoo, key, True, start, now)] = (key, hourly)
                if key in _INDEX and key not in ("PSEI", "SET"):
                    jobs[pool.submit(yahoo, key, False, start, now)] = (key, daily)
                elif key in _LEG.values() and key not in ("USDIDR", "USDPHP"):
                    jobs[pool.submit(h10, key, start, now)] = (key, daily)
        if needed & {"US2Y", "US10Y"}:
            for year in range(start.year, now.year+1):
                jobs[pool.submit(treasury, year)] = (f"Treasury {year}", yields)
        for cc in {k[:2] for k in needed if markets.is_yield(k)} - {"US"}:
            jobs[pool.submit(official, cc, start, recent)] = (cc, yields)
        if needed & {"USDPHP", "USDIDR"}:
            jobs[pool.submit(ecb_fx, start, now)] = ("ECB", daily)
        for job in as_completed(jobs):
            key, target = jobs[job]
            try:
                data = job.result()
                if target is yields:
                    for m, values in data.items():
                        yields[m].update(values)
                elif key == "ECB":
                    daily.update({k: 100*np.log(v) for k, v in data.items()})
                elif target is hourly:
                    series, rejected[key] = clean_bars(data, key in _LEG.values())
                    hourly[key] = 100 * np.log(series)
                else:
                    daily[key] = 100 * np.log(data)
            except Exception as exc:  # a missing publisher may cost only its own observations
                print("Missing observations:", key, "hourly" if target is hourly else "daily", type(exc).__name__)
    for key, values in yields.items():
        daily[key] = quoted(values, _YCLOCK[key[:2]], now).round(7)
    for key in needed & (_INDEX.keys() | set(_LEG.values())):
        hours = hourly.get(key, _empty())
        if key in _LEG.values() and key not in {"USDPHP", "USDIDR"} and not hours.empty and key in daily:
            # The study bridges the unreported H.10 week from the 17 UTC bar.
            # Keep its actual time so it can never enter 'before' at 16:30.
            base = daily[key]
            tail = hours[(hours.index.hour == 17) & (hours.index.weekday < 5)]
            tail = tail[~((tail.index.month == 12) & (tail.index.day == 25))]
            if len(base):
                tail = tail[tail.index.normalize() > base.index[-1].normalize()]
                daily[key] = pd.concat([base, tail])
        if key in ("PSEI", "SET") and not hours.empty:
            s = hours.groupby(hours.index.normalize()).last()
            s.index += pd.Timedelta(hours=_CLOSE[key])
            daily[key] = s[(s.index.weekday < 5) & (s.index <= now)]
        if key in _FUTURES and key in daily:
            daily[key], hourly[key], rolls[key], crossings[key] = without_switches(key, daily[key], hours)
    for key in wanted:
        if key not in _INDEX and not markets.is_yield(key) and "USD" not in key:
            for data in (daily, hourly):
                if {_LEG[key[:3]], _LEG[key[3:]]} <= data.keys():
                    data[key] = dollar_cross(key, data, data is hourly)
            rejected[key] = rejected[_LEG[key[:3]]] | rejected[_LEG[key[3:]]]
    return {key: (daily.get(key, _empty()), hourly.get(key, _empty()), rejected[key],
                  rolls.get(key, set()), crossings.get(key, ())) for key in wanted}


# Rows use the same window order everywhere, from the packed data to the sheet.
BEFORE, FIVE, FOUR, HOURS, DAY, TWO = range(6)
_DAY = 86400


def _seconds(index):
    return pd.DatetimeIndex(index).as_unit("s").asi8


def trading_end(times, hours):
    """study.endt skips the Friday 22:00 to Sunday 22:00 UTC break."""
    end = times + hours * 3600
    days = times // _DAY
    friday = (days + (1-days) % 7) * _DAY + 22 * 3600  # 1 Jan 1970 was Thursday
    return end + 2 * _DAY * ((times < friday) & (friday < end))


def _hour_moves(stamps, values, times, hours, switches=()):
    result = np.full(len(times), np.nan)
    if not len(stamps):
        return result
    # A bar ending exactly at the announcement includes only earlier trading.
    end = trading_end(times, hours)
    left = stamps.searchsorted(times, side="right") - 1
    right = stamps.searchsorted(end, side="right") - 1
    valid = (left >= 0) & (right > left) & (times - stamps[left] <= 4*_DAY) & (end <= stamps[-1]+7200)
    if len(switches):
        valid &= ~((right == left + 1) & np.isin(stamps[right], switches))
    result[valid] = values[right[valid]] - values[left[valid]]
    return result


def _ordinary(index, sample, excluded, move):
    """Last 42 known moves of that length and a local comparison excluding this release kind."""
    if not math.isfinite(move):
        return None, None
    prior = sample[max(0, index-42):index]
    base = float(prior.mean()) if len(prior) == 42 else 0
    ratio = abs(move) / base if base > 1e-9 else None
    # Keep the window at 250 sessions, shifting it in at the ends of the series.
    start = max(0, min(index-125, len(sample)-250))
    near = sample[start:start+250][~excluded[start:start+250]]
    share = int(round(100 * np.mean(near >= abs(move)-1e-9))) if len(near) >= 20 else None
    return ratio, share


class Tape:
    """One market for all its releases. Cache comparisons by window and UTC clock minute."""

    def __init__(self, key, daily, hourly, bad=(), rolls=(), crossings=()):
        self.key = key
        self.stamps, self.values = _seconds(daily.index), daily.to_numpy()
        self.blocks = np.zeros(len(daily), int)
        self.cuts = np.empty(0, dtype="int64")
        self.dates = daily.index.strftime("%Y-%m-%d").to_numpy()
        self.hs, self.hv = _seconds(hourly.index), hourly.to_numpy()
        self.switches = _seconds(crossings)
        self.roll = np.isin(self.dates, list(rolls))
        self.jump = np.zeros(len(self.stamps), bool)
        self.bad = np.sort(_seconds(list(bad)))
        self.samples, self.grids = {}, {}
        for length in (1, 2, 5):
            moves = daily.diff(length).abs()
            if length == 1:
                # A removed switch is not an observed zero. Flag large,
                # isolated reversals on the daily close without inventing a replacement.
                moves[self.roll] = np.nan
                step = daily.diff()
                base = moves.shift().rolling(42, min_periods=20).mean()
                self.jump = ((moves > 5 * base) & (step * step.shift(-1) < -.8 * moves**2)).to_numpy()
            sample = moves.dropna()
            self.samples[length] = _seconds(sample.index), sample.to_numpy()

    def daily_ends(self, times):
        # long.py's 20-minute embargo for the first after close. Search
        # independently for the prior: the previous array element may be
        # *after* the release. Preserve the study's five-minute yield guard.
        i = self.stamps.searchsorted(times - (300 if markets.is_yield(self.key) else 0)) - 1
        j = self.stamps.searchsorted(times + 1200)
        return i, j

    def hour_grid(self, clock, length):
        key = (clock, length)
        if key not in self.grids:
            days = np.arange(self.hs[0] // _DAY, self.hs[-1] // _DAY+1)
            weekday = (days+3) % 7
            days = days[(weekday < 5) if clock < 22*3600 else ((weekday < 4) | (weekday == 6))]
            times = days * _DAY + clock
            x = _hour_moves(self.hs, self.hv, times, length, self.switches)
            ok = np.isfinite(x)
            self.grids[key] = days[ok], np.abs(x[ok])
        return self.grids[key]

    def measure(self, events, other, history=()):
        times = np.array([int(r["t"].timestamp()) for r in events], dtype="int64")
        before, after = self.daily_ends(times)
        stamp, v, n = self.stamps, self.values, len(self.values)
        all_times = np.union1d(times, np.asarray(history, dtype="int64"))
        _, following = self.daily_ends(all_times)
        end_days = all_times // _DAY
        result = [[None]*18 + [0, None, None, None] for _ in events]
        # Same-kind sessions are excluded from the ordinary-day frequency,
        # including the earlier occurrences outside a weekly display cut.
        controls = {}
        for length in (1, 2, 5):
            ends, sample = self.samples[length]
            # A five-session control can contain the release on any one
            # of those sessions. Exclude the embargoed event close as well.
            starts = stamp[stamp.searchsorted(ends)-length]
            excluded = all_times.searchsorted(starts, "right") != all_times.searchsorted(ends, "right")
            excluded |= np.isin(ends, stamp[following[following < n]])
            controls[length] = (ends, sample, excluded)

        for k, (t, i, j) in enumerate(zip(times, before, after)):
            row = result[k]
            if i < 0 or t - stamp[i] > 5*_DAY:
                continue
            row[20] = self.dates[i]
            valid = j < n and stamp[j]-t < 4*_DAY
            if valid:
                row[21] = self.dates[j]
            row[19] = other(stamp[i], stamp[j] if valid else t+_DAY)
            for slot, a, b in ((BEFORE, i-1, i), (FIVE, i-5, i), (DAY, i, j), (TWO, i, j+1)):
                if a < 0 or b >= n or (slot >= DAY and not valid):
                    continue
                if self.blocks[a] != self.blocks[b] or (b == a+1 and self.roll[b]):
                    continue
                if slot == TWO and stamp[b]-stamp[j] > 5*_DAY:
                    continue
                row[18] |= int(self.jump[a:b+1].any())
                move = float(v[b]-v[a])
                length = 5 if slot == FIVE else 2 if slot == TWO else 1
                ends, sample, excluded = controls[length]
                idx = ends.searchsorted(stamp[a], side="right")
                row[slot] = move
                row[slot+6], row[slot+12] = _ordinary(idx, sample, excluded, move)

        if len(self.hs):
            for slot, length in ((FOUR, 4), (HOURS, 24)):
                raw = _hour_moves(self.hs, self.hv, times, length, self.switches)
                exclude = {}
                for k in np.flatnonzero(np.isfinite(raw)):
                    if events[k].get("note", "").startswith("Day only"):
                        continue
                    t, row = times[k], result[k]
                    if len(self.cuts):
                        begin = self.hs[self.hs.searchsorted(t, "right")-1]
                        if self.cuts.searchsorted(begin, "right") != self.cuts.searchsorted(trading_end(t, length), "right"):
                            continue
                    clock = int(t % _DAY) // 60 * 60
                    grid, sample = self.hour_grid(clock, length)
                    if clock not in exclude:
                        exclude[clock] = np.isin(grid, end_days)
                    # A previous 24h window must have finished before this release.
                    idx = grid.searchsorted(t // _DAY)
                    while idx and trading_end(grid[idx-1]*_DAY+clock, length) > t:
                        idx -= 1
                    row[slot] = float(raw[k])
                    row[slot+6], row[slot+12] = _ordinary(idx, sample, exclude[clock], row[slot])
                    if len(self.bad):
                        row[18] |= int(self.bad.searchsorted(trading_end(t, length), side="right") >
                                       self.bad.searchsorted(t-3600))
                    if row[19] is None and row[DAY] is None:
                        row[19] = other(t, trading_end(t, length))
        return [row if any(x is not None for x in row[:6]) else None for row in result]


def _separate(tapes, sheets):
    """A union of sparse release files can otherwise expose a continuous daily path.

    As on Movers, split long connected runs at most 120 sessions apart. Choose
    quiet gaps first and never let a 5-day, 2-day or hourly move bridge a cut.
    Put same-clock FX legs and their crosses on the same side of each break.
    """
    by_calendar = defaultdict(list)
    for key, tape in tapes.items():
        if len(tape.stamps):
            by_calendar[(markets.is_yield(key), tape.stamps.tobytes())].append(tape)
    times = {k: np.array([int(r["t"].timestamp()) for r in s["events"][-260 if k in _WEEKLY else 0:]], dtype="int64")
             for k, s in sheets.items()}
    for group in by_calendar.values():
        keys, tape = {m.key for m in group}, group[0]
        releases = [t for k, t in times.items() if keys.intersection(candidates(k))]
        if not releases:
            continue
        left, right = tape.daily_ends(np.concatenate(releases))
        size = len(tape.stamps)
        ok = (left >= 0) & (right < size)
        left, right = left[ok], right[ok]
        def counts(a, b):
            delta = np.zeros(size+1, int)
            np.add.at(delta, np.maximum(0, a+1), 1)
            np.add.at(delta, np.minimum(size, b+1), -1)
            return delta.cumsum()[:-1]
        priority = counts(left, right)
        used = counts(left-5, right+1)
        boundaries = [0]
        # A cut inside an unused gap is free. Otherwise minimise the number
        # of bridging windows, preferring to retain every day-one move.
        while size-boundaries[-1] > 120:
            a = boundaries[-1]
            stop = min(range(a+1, a+121), key=lambda i: (priority[i], used[i] != 0, i < a+85, used[i], -i))
            boundaries.append(stop)
        for item in group:
            item.cuts = tape.stamps[boundaries[1:]]
            item.blocks = item.cuts.searchsorted(item.stamps, side="right")


def release_index(sheets):
    """Time-sorted releases for same-window marks, including days absent from one calendar."""
    pairs = sorted((int(e["t"].timestamp()), k) for k, s in sheets.items() for e in s["events"])
    times = np.array([t for t, _ in pairs], dtype="int64")
    keys = [key for _, key in pairs]

    def other(kind):
        def names(start, end):
            hits = keys[times.searchsorted(start, "right"):times.searchsorted(end, "right")]
            ids = sorted(set(hits) - {kind}, key=lambda k: (k not in {"US_NFP", "US_CPI"}, not T[k]["major"], k))
            return ", ".join(_TYPES[k]["name"] for k in ids) or None
        return names
    return other


def dated(rows):
    return [[r["t"].astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), r["actual"], r["cons"], r["prev"],
             r["surprise"], r["unit"], [], r.get("note")] for r in rows]


def summary(rows, i, clean=False):
    """All-history size and signed split. Filter on the selected market's day-one window."""
    data = [(row, row[6][i]) for row in rows if row[6][i] and not (clean and row[6][i][19])]
    sized = [(row[0], x) for row, x in data if x[DAY+6] is not None]
    biggest = max(sized, default=None, key=lambda a: a[1][DAY+6])
    sizes = [x[DAY+6] for _, x in sized]
    out = [len(sizes), round(median(sizes), 4) if sizes else None, sum(v > 1 for v in sizes),
           [biggest[0], biggest[1][DAY], biggest[1][DAY+6]] if biggest else None]
    for sign in (1, 0, -1):
        group = [x for row, x in data if row[4] is not None and (1 if row[4] > 0 else -1 if row[4] < 0 else 0) == sign]
        split = []
        for j in (DAY, FOUR):
            moves = [x[j] for x in group if x[j] is not None]
            split.extend([len(moves), round(median(moves), 5) if moves else None,
                          round(100*sum(v > 0 for v in moves)/len(moves), 2) if moves else None])
        out.append(split)
    return out


def _json(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def _compress(blob):
    return base64.b64encode(gzip.compress(blob, compresslevel=9, mtime=0)).decode("ascii")


def _inflate(value, limit, *, compact=False):
    packed = base64.b85decode(value) if compact else base64.b64decode(value, validate=True)
    with gzip.GzipFile(fileobj=io.BytesIO(packed)) as f:
        data = f.read(limit+1)
    if len(data) > limit:
        raise ValueError("Oversized history")
    return data


def _scales(meta, compact):
    step = 100 if meta["unit"] == "bp" else 1000
    return [step//10 if compact and j != DAY else step for j in range(6)] + [100, 100, 100, 100, 1000, 100]


def _dense(tape, width):
    """Leave room for 260 weeks of full hourly coverage. Group high bytes,
    zigzag signed moves and encode each frequency as a lossless residual.
    The integer predictor is just compression. No estimate replaces a share."""
    count = tape.shape[1]
    packed = np.empty_like(tape)
    packed[24:] = tape[24:]
    for j in range(12):
        value = tape[2*j].astype(int) + 256*tape[2*j+1].astype(int) - 32767
        q = np.where(value < 0, -2*value-1, 2*value) if j < 6 else value
        q[value == 32768] = 65535
        packed[j], packed[12+j] = q % 256, q // 256
        if j >= 6:
            scale = 1000 if j == DAY+6 else 100
            estimate = 100*scale**2 // (scale**2 + q*q)
            share = tape[18+j].astype(int)
            packed[18+j] = np.where(share == 255, 255, 100+share-estimate)
    data = packed.reshape(34, count//width, width).transpose(0, 2, 1).tobytes()
    return base64.b85encode(gzip.compress(data, compresslevel=9, mtime=0)).decode("ascii")


def _expand(tape, width):
    packed = tape.reshape(34, width, -1).transpose(0, 2, 1).reshape(tape.shape)
    result = packed.copy()
    for j in range(12):
        q = packed[j] + 256*packed[12+j]
        value = np.where(q % 2, -(q+1)//2, q//2) if j < 6 else q
        value = np.where(q == 65535, 65535, value+32767)
        result[2*j], result[2*j+1] = value % 256, value // 256
        if j >= 6:
            scale = 1000 if j == DAY+6 else 100
            estimate = 100*scale**2 // (scale**2 + q*q)
            share = packed[18+j]
            result[18+j] = np.where(share == 255, 255, share-100+estimate)
    return result


def _encode_markets(rows, meta, compact):
    """Transpose compact, scaled integers before gzip. 255/65535 mean absent.
    Preserve signs, exact ties at 1x and out-of-range values separately."""
    scales = [_scales(m, compact) for m in meta]
    width = len(meta)
    tape = np.full((34, len(rows)*width), 255, dtype=np.uint8)
    header, extra = [], []
    for n, r in enumerate(rows):
        overlaps = []
        base = date.fromisoformat(r[0][:10])
        for m, x in enumerate(r[6]):
            if x is None:
                continue
            i = n*width + m
            for j, scale in enumerate(scales[m]):
                v = x[j]
                if v is None:
                    continue
                q = round(v*scale)
                if (abs(q) > 32767 or (q == 0 and abs(v) > 1e-8) or
                        (j >= 6 and q == scale and abs(v-1) > 1e-8)):
                    extra.append([i, j, round(v, 7)])
                    continue
                tape[2*j, i], tape[2*j+1, i] = (q+32767) % 256, (q+32767) // 256
            for j in range(12, 18):
                if x[j] is not None:
                    tape[j+12, i] = x[j]
            tape[30, i] = x[18]
            if x[19]:
                if x[19] not in overlaps:
                    overlaps.append(x[19])
                tape[31, i] = overlaps.index(x[19])
            for j in (20, 21):
                if x[j]:
                    tape[j+12, i] = 127 + (date.fromisoformat(x[j])-base).days
        header.append([*r[:6], overlaps, r[7]])
    data = _dense(tape, width) if compact else _compress(tape.tobytes())
    return dict(data=_compress(_json([header, extra])), tape=data, compact=compact)


def unpack(doc):
    rows, extra = json.loads(_inflate(doc["data"], 2_000_000))
    width = len(doc["markets"])
    scales = [_scales(m, doc["compact"]) for m in doc["markets"]]
    count = width * len(rows)
    blob = _inflate(doc["tape"], 34*count, compact=doc["compact"])
    tape = np.frombuffer(blob, dtype="u1").reshape(34, count).astype(int)
    if doc["compact"]:
        tape = _expand(tape, width)
    for n, r in enumerate(rows):
        base = date.fromisoformat(r[0][:10])
        labels, r[6] = r[6], []
        for m in range(width):
            col = tape[:, n*width + m].tolist()
            if col[30] == 255:
                r[6].append(None)
                continue
            moves = []
            for j, scale in enumerate(scales[m]):
                q = col[2*j] + 256 * col[2*j+1]
                moves.append(None if q == 65535 else (q-32767)/scale)
            moves.extend(None if v == 255 else v for v in col[24:30])
            moves.extend([col[30], None if col[31] == 255 else labels[col[31]]])
            moves.extend(None if v == 255 else str(base+timedelta(days=v-127)) for v in col[32:34])
            r[6].append(moves)
    for i, j, value in extra:
        if not (0 <= i < count and 0 <= j < 12 and math.isfinite(value)):
            raise ValueError("Bad overflow")
        rows[i//width][6][i % width][j] = value
    return rows


def pack(kind, sheet, meta, rows):
    rows = sorted(rows, key=lambda x: x[0], reverse=True)
    if kind in _WEEKLY:
        rows = rows[:260]
    compact = kind in {"US_CLAIMS", "US_CHAIR"}
    doc = dict(v=1, kind=kind, name=_TYPES[kind]["name"], measure=sheet["measure"], policy=sheet["policy"],
               sources=sheet["sources"], gaps=sheet["gaps"], markets=meta, **_encode_markets(rows, meta, compact))
    public = unpack(doc)
    def first(i, window):
        return next((str(datetime.fromisoformat(r[0]).astimezone(_SGT).date()) for r in reversed(public)
                     if r[6][i] and r[6][i][window] is not None), None)
    for i, market in enumerate(meta):
        market["first"], market["hourly"] = first(i, DAY), first(i, FOUR)
    doc["summary"] = _compress(_json([[summary(public, i), summary(public, i, True)] for i in range(len(meta))]))
    waiting = {r[0]: sheet["pending"][r[0]] for r in rows if r[0] in sheet.get("pending", {})}
    if waiting:
        doc["pending"] = waiting
    return doc


def make_sheet(kind, sheet, tapes, other):
    keys = candidates(kind)
    meta = [market_info(k) for k in keys]
    rows = dated(sheet["events"])
    waiting = defaultdict(list)
    for i, key in enumerate(keys):
        moves = tapes[key].measure(sheet["events"], other(kind))
        for row, event, values in zip(rows, sheet["events"], moves, strict=True):
            row[6].append(values)
            if event["t"] >= _FREEZE-timedelta(days=21) and not _two_ready(tapes[key], event["t"]):
                waiting[row[0]].append(i)
    return pack(kind, dict(sheet, pending=waiting), meta, rows)


def _two_ready(tape, t):
    return tape.stamps.searchsorted(int(t.timestamp())+1200)+1 < len(tape.stamps)


def save(directory, docs):
    blobs = {k: _json(doc) for k, doc in docs.items()}
    if sum(map(len, blobs.values())) > 5_000_000 or any(len(v) > 100_000 for v in blobs.values()):
        raise ValueError("History over publication limit")
    directory.mkdir(parents=True, exist_ok=True)
    for k, blob in blobs.items():
        if k not in _TYPES:
            raise ValueError("Unknown release")
        (directory / (k+".json")).write_bytes(blob)


def freeze(kinds, now):
    """One-off public backfill. Never called by the daily job."""
    sheets = releases(now, kinds)
    keys = sorted({m for k in kinds for m in candidates(k)})
    prices = observations(keys, now)
    tapes = {key: Tape(key, *prices[key]) for key in keys}
    _separate(tapes, sheets)
    other = release_index(sheets)
    docs = {k: make_sheet(k, s, tapes, other) for k, s in sheets.items()}
    save(_HERE, docs)
    return docs


def _study_inputs(prices):
    """Raw contracts from the original scripts, exclusively for the reproduction.
    The production tape uses Russell cash and removes commodity switch returns."""
    def read(key):
        source = "RTY_FUT" if key == "RTY" else key
        start = date(2009, 1, 1)
        daily = yahoo(source, False, start, _FREEZE)
        hourly, _ = clean_bars(yahoo(source, True, start, _FREEZE), False)
        return key, (100*np.log(daily), 100*np.log(hourly), set(), set(), ())
    with ThreadPoolExecutor(5) as pool:
        return {**prices, **dict(pool.map(read, ["RTY", *_FUTURES]))}


def _long_check(daily, events, switches=()):
    """long.py's historical comparison, including its clip and 30-session warm-up.
    This is a diagnostic only. The live sheet does not use the study's next-minus-one shortcut."""
    change = daily.diff().abs()
    if switches:
        change = change[~change.index.strftime("%Y-%m-%d").isin(switches)]
    x = change.clip(upper=change.quantile(.998))
    x = (x / x.shift().rolling(42, min_periods=30).mean()).replace(np.inf, np.nan).clip(upper=5).dropna()
    # Select the first post-release close even when it is a switch. That
    # return is missing, so neither a zero nor the following day enters.
    dates = daily.index if switches else x.index
    pos = dates.searchsorted(events + pd.Timedelta(minutes=20))
    valid = pos < len(dates)
    lag = dates[pos[valid]] - events[valid]
    hit = dates[np.unique(pos[valid][lag < pd.Timedelta(days=4)])]
    sample = x[(x.index >= "2010") & (x.index < "2024-12-20")]
    is_event = sample.index.isin(hit)
    return float(sample[is_event].mean()/sample[~is_event].mean()), int(is_event.sum())


def _short_check(key, daily, hourly, events, crossings=()):
    """run2y.py's original hourly bucket, winsorisation and non-event control."""
    events = events[(events >= "2024-12-20") & (events <= "2026-12-24 20:00")]
    index = pd.date_range("2024-09-10", "2026-12-24", tz="UTC")
    numerator, denominator = [], []
    for clock in sorted(set(events.hour)):
        days = index[index.weekday < 5] if clock < 22 else index[(index.weekday < 4) | (index.weekday == 6)]
        times = _seconds(days + pd.Timedelta(hours=clock))
        if markets.is_yield(key):
            s, v = _seconds(daily.index), daily.to_numpy()
            a, b = s.searchsorted(times-300)-1, s.searchsorted(times+1200)
            ok = (a >= 0) & (b < len(s))
            raw = np.full(len(days), np.nan)
            raw[ok] = np.where(s[b[ok]]-s[a[ok]] <= 5*_DAY, v[b[ok]]-v[a[ok]], np.nan)
        else:
            raw = _hour_moves(_seconds(hourly.index), hourly.to_numpy(), times, 24, _seconds(crossings))
        moves = pd.Series(np.abs(raw), index=days).dropna()
        moves = moves.clip(upper=moves.quantile(.995))
        sizes = (moves / moves.shift().rolling(42, min_periods=20).mean()).clip(upper=5).dropna()
        numerator.extend(sizes.reindex(events[events.hour == clock].normalize()).dropna())
        denominator.extend(sizes[(sizes.index >= "2024-12-20") & ~sizes.index.isin(events.normalize())])
    if len(numerator) < 4 or len(denominator) < 80:
        return None, len(numerator)
    return float(np.mean(numerator)/np.mean(denominator)), len(numerator)


def study_check(prices, sheets):
    """Re-run both witnesses on this build's inputs. Print comparisons, never observations."""
    pairs = []
    for kind, spec in _TYPES.items():
        events = pd.DatetimeIndex([r["t"] for r in sheets[kind]["events"]])
        for m in spec["markets"]:
            key = m["m"]
            daily, hourly, _, switches, crossings = prices[key]
            start = "2024-09-01" if key.startswith("KR") and markets.is_yield(key) else (
                "2015" if key == "SG2Y" else "2010")
            if key not in {"USDIDR", "USDPHP", "UK2Y", "UK10Y"}:
                daily = daily.loc[start:]
            for label in ("24", "L"):
                if m["r"+label] is None:
                    continue
                ratio, n = (_short_check(key, daily, hourly, events, crossings) if label == "24" else
                            _long_check(daily, events, switches))
                pairs.append((kind, key, label, m["r"+label], ratio, m["n"+label], n))
    return pd.DataFrame(pairs, columns=["kind", "market", "window", "study", "ratio", "n_study", "n"])


def report_check(pairs):
    for window, frame in pairs.groupby("window"):
        diff = frame.ratio-frame.study
        print(window, "pairs", len(frame), "matched", diff.count(), "correlation", frame.study.corr(frame.ratio),
              "median difference", diff.median(), "median absolute difference", diff.abs().median(),
              "exact counts", (frame.n_study == frame.n).sum(), "median count difference", (frame.n-frame.n_study).median())
        print(frame[(diff.abs() > .3) | diff.isna()].round(4).to_string(index=False))


def previous_files():
    """One snapshot, not 92 potentially mixed reads during a force-publish.
    Never extract the zip or copy a provider's response to the public directory."""
    with zipfile.ZipFile(io.BytesIO(calendar.get(_CARRY, 10, 1))) as z:
        result = {}
        for info in z.infolist():
            path = info.filename.partition("/")[2]
            if path == "nextdays.json" and info.file_size < 2_000_000:
                result["edition"] = json.loads(z.read(info))
            elif path.startswith("events_history/") and path.endswith(".json"):
                kind = path[15:-5]
                if kind in _TYPES:
                    try:
                        result[kind] = z.read(info) if info.file_size <= 100_000 else b""
                    except (OSError, zipfile.BadZipFile, zlib.error):
                        result[kind] = b""
        edition = result.get("edition", {})
        if edition.get("version") != 1 or not isinstance(edition.get("events"), list):
            raise ValueError("Unknown data branch")
        return result


def _issuer_day(kind, stamp):
    return datetime.fromisoformat(stamp).astimezone(ZoneInfo(_TYPES[kind]["tz"])).date()


def _checked(kind, fixed, raw, now=None):
    """Treat the public branch as untrusted. An older or truncated file must
    never evict a frozen event. A weekly file may age out its oldest rows."""
    if len(raw) > 100_000:
        raise ValueError("Oversized carry")
    doc = json.loads(raw)
    allowed = set(fixed) | {"pending", "warning", "awaiting"}
    if set(doc) - allowed or any(doc[k] != fixed[k] for k in ("kind", "v", "name", "measure", "policy", "compact", "gaps")):
        raise ValueError("Mismatched carry")
    if doc.get("warning") not in (None, _TIMEOUT, _LOST):
        raise ValueError("Unexpected warning")
    if not set(fixed["sources"]) <= set(doc["sources"]) <= set(fixed["sources"]) | {
            "Forex Factory", "TradingView", "Published dates", "FXStreet"}:
        raise ValueError("Unrecognised calendar")
    for m, expected in zip(doc["markets"], fixed["markets"], strict=True):
        if set(m) != set(expected) or any(m[k] != expected[k] for k in m if k not in {"first", "hourly"}):
            raise ValueError("Mismatched markets")
        for k in ("first", "hourly"):
            if m[k] is not None:
                date.fromisoformat(m[k])
    rows, base = unpack(doc), unpack(fixed)
    days = [_issuer_day(kind, r[0]) for r in rows]
    if (len(rows) < len(base) or (kind in _WEEKLY and len(rows) != 260)
            or any(a <= b for a, b in zip(days, days[1:]))):
        raise ValueError("Incomplete or duplicate carry")
    known = {r[0]: r for r in base}
    dates = {r[0] for r in rows}
    if any(t not in dates for t in known if kind not in _WEEKLY or t >= rows[-1][0]):
        raise ValueError("Missing fixed release")
    waiting = doc.get("pending", {})
    for t, indexes in waiting.items():
        possible = fixed.get("pending", {}).get(t, [] if t in known else range(len(doc["markets"])))
        if (t not in dates or not indexes or indexes != sorted(set(indexes)) or
                any(type(i) is not int or i not in possible for i in indexes)):
            raise ValueError("Unknown incomplete release")
    upper = (now or datetime.now(UTC)).astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    for stamp, numbers in doc.get("awaiting", {}).items():
        event = _waiting_event(kind, stamp, numbers)
        if _issuer_day(kind, stamp) in days or event["t"] < _FREEZE or stamp > upper:
            raise ValueError("Invalid release awaiting its first close")
    for r in rows:
        t, a, c, p, surprise, unit, cells, note = r
        if t in known and t not in fixed.get("pending", {}):
            if known[t] != r:
                raise ValueError("Changed fixed release")
            continue
        if t in known:
            if r[:6] != known[t][:6] or any(cell != known[t][6][i] for i, cell in enumerate(cells)
                                           if i not in fixed["pending"][t]):
                raise ValueError("Changed completed market")
        elif (not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", t)
              or datetime.fromisoformat(t) < _FREEZE or t > upper):
            raise ValueError("Unexpected release date")
        if unit != _UNITS.get(kind, "%") or any(v is not None and not math.isfinite(v) for v in (a, c, p, surprise)):
            raise ValueError("Bad published figure")
        if surprise != release_row(None, unit, a, c, p)["surprise"]:
            raise ValueError("Mismatched surprise")
        if not unit and any(v is not None for v in (a, c, p)):
            raise ValueError("Figures on a non-numeric release")
        if kind in _AUCTIONS and c is not None:
            raise ValueError("Unexpected auction poll")
        if note != (known[t][7] if t in known else None) and note != "Day only. Announcement time unavailable.":
            raise ValueError("Unexpected note")
        for x in cells:
            if x is None:
                continue
            if (x[18] not in (0, 1) or any(v is not None and not 0 <= v <= 100 for v in x[12:18])
                    or any(v is not None and v < 0 for v in x[6:12])):
                raise ValueError("Bad market comparison")
            if x[19] and not _valid_overlap(x[19]):
                raise ValueError("Bad overlap")
            if any(d and abs((date.fromisoformat(d)-date.fromisoformat(t[:10])).days) > 6 for d in x[20:]):
                raise ValueError("Bad close date")
    stored = json.loads(_inflate(doc["summary"], 200_000))
    if stored != [[summary(rows, i), summary(rows, i, True)] for i in range(len(doc["markets"]))]:
        raise ValueError("Mismatched summaries")
    return doc


@lru_cache(maxsize=2048)
def _valid_overlap(text):
    # Release names themselves can contain commas.
    for name in sorted((s["name"] for s in _TYPES.values()), key=len, reverse=True):
        if text == name:
            return True
        if text.startswith(name+", ") and _valid_overlap(text[len(name)+2:]):
            return True
    return False


def carry(fixed, previous, now=None):
    if set(previous) == {"edition"}:
        print("First history publication. Starting with the committed releases.")
        return dict(fixed)
    docs, missing = {}, []
    for kind, doc in fixed.items():
        try:
            blob = previous[kind]
            docs[kind] = doc if blob == _json(doc) else _checked(kind, doc, blob, now)
        except (KeyError, TypeError, ValueError, IndexError, OSError, EOFError, OverflowError,
                AttributeError, zlib.error, RecursionError):
            docs[kind] = dict(doc, warning=_LOST)
            missing.append(kind)
    if missing:
        print("::warning::"+_LOST, ", ".join(missing))
    return docs


def _waiting_event(kind, stamp, numbers):
    """Only the date and three public statistics can be held across a weekend."""
    if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", stamp):
        raise ValueError("Bad announcement time")
    a, c, p = numbers
    unit = _UNITS.get(kind, "%")
    if (any(v is not None and (type(v) not in (float, int) or not math.isfinite(v) or not unit) for v in numbers)
            or (kind in _AUCTIONS and c is not None)):
        raise ValueError("Invalid pending figure")
    when = datetime.fromisoformat(stamp)
    note = "Day only. Announcement time unavailable." if kind == "OPEC" and when.minute == 59 else ""
    return release_row(when, unit, a, c, p, note)


def _publication_dates(recent, edition, now):
    """Retain confirmed dates that fall out of a short calendar before the
    first close. The upcoming page may have polled a different measure, so
    no figure or previous value is taken from that page."""
    for entry in edition.get("events", []):
        kind = entry.get("id")
        if kind not in recent or entry.get("estimated") or entry.get("also"):
            continue
        when = datetime.fromisoformat(entry["utc"])
        if not max(_FREEZE, now-timedelta(days=21)) <= when <= now:
            continue
        s = recent[kind]
        tolerance = timedelta(hours=12) if kind in {"US_CHAIR", "JP_UEDA"} else calendar.NEAR
        if any(abs(e["t"]-when) <= tolerance for e in s["events"]):
            continue
        s["events"].append(_waiting_event(kind, entry["utc"], [None]*3))
        s["sources"] = sorted(set(s["sources"]) | {"Published dates"})


def _records(kind, doc, updates, now):
    """Only a new issuer day or unfinished day can change. A later consensus
    or revision must never replace a completed observation."""
    old = unpack(doc)
    held = {_issuer_day(kind, row[0]): row for row in old}
    work = {}
    for stamp, numbers in doc.get("awaiting", {}).items():
        work[_issuer_day(kind, stamp)] = _waiting_event(kind, stamp, numbers)
    incoming = {}
    for e in updates:
        when = e["t"]
        day = when.astimezone(ZoneInfo(_TYPES[kind]["tz"])).date()
        if _FREEZE <= when <= now:
            incoming[day] = e
            if day not in held and (day not in work or work[day]["actual"] is None):
                item = e.copy()
                if day in work:
                    for field in ("cons", "prev"):
                        if work[day][field] is not None:
                            item[field] = work[day][field]
                    item["surprise"] = release_row(when, item["unit"], item["actual"], item["cons"])["surprise"]
                work[day] = item
    for stamp in doc.get("pending", {}):
        day = _issuer_day(kind, stamp)
        row = held[day]
        when = datetime.fromisoformat(stamp)
        actual, cons, prev = row[1:4]
        if when >= _FREEZE and actual is None and day in incoming and incoming[day]["t"] == when:
            published = incoming[day]
            actual = published["actual"]
            if cons is None:
                cons = published["cons"]
            if prev is None:
                prev = published["prev"]
        work[day] = release_row(when, row[5], actual, cons, prev, row[7])
    return held, work


def _live_blocks(tape, events):
    """Protect future files together, including across different release kinds.
    From 2027 split every four months on the first quiet close, within two weeks."""
    if not len(tape.stamps):
        return
    start, end = (date.fromisoformat(tape.dates[i]) for i in (0, -1))
    cuts = []
    _, ends = tape.daily_ends(events)
    active = set(ends)
    for year in range(max(2027, start.year), end.year+1):
        for month in (1, 5, 9):
            boundary = tape.dates.searchsorted(str(date(year, month, 1)))
            k = next((i for i in range(boundary, boundary+10) if i not in active), boundary+10)
            if k < len(tape.stamps):
                cuts.append(tape.stamps[k])
    tape.cuts = np.array(cuts, dtype="int64")
    tape.blocks = tape.cuts.searchsorted(tape.stamps, side="right")


def add_rows(kind, doc, recent, held, work, tapes, other, now):
    """Append once. While a market is waiting on the second close keep its
    already measured first day, even when the publisher revises the fixing."""
    if not work:
        return doc
    keys = candidates(kind)
    history = [int(datetime.fromisoformat(r[0]).timestamp()) for r in held.values()]
    rows, pending, awaiting, changed = dated(work.values()), {}, {}, False
    for i, key in enumerate(keys):
        tape = tapes.get(key)
        values = tape.measure(list(work.values()), other(kind), history) if tape is not None else [None]*len(rows)
        for row, x in zip(rows, values, strict=True):
            row[6].append(x)
    for (day, event), row in zip(work.items(), rows, strict=True):
        existing = held.get(day)
        stamp = row[0]
        waiting = doc.get("pending", {}).get(stamp, range(len(keys)))
        if existing:
            row[7] = existing[7]
        if not existing and not any(x and (x[DAY] is not None or x[TWO] is not None) for x in row[6]):
            if now-event["t"] < timedelta(days=28):
                awaiting[stamp] = row[1:4]
            continue  # no first close on any market yet
        for i, key in enumerate(keys):
            if i not in waiting:
                row[6][i] = existing[6][i]
                continue
            tape = tapes.get(key)
            x = row[6][i]
            if x:
                # The study permits up to two hours of missing bars at
                # the end of an archive. A live window must still elapse.
                for slot, length in ((FOUR, 4), (HOURS, 24)):
                    if trading_end(int(event["t"].timestamp()), length) > now.timestamp():
                        x[slot] = x[slot+6] = x[slot+12] = None
            old = existing[6][i] if existing else None
            if old:
                if not x or old[20] != x[20] or (old[21] and old[21] != x[21]):
                    row[6][i] = old
                else:
                    for j in range(18):
                        if old[j] is not None:
                            x[j] = old[j]
                    x[18] |= old[18]
                    if old[21]:
                        x[19] = old[19]
            if (tape is None or not _two_ready(tape, event["t"])) and now-event["t"] < timedelta(days=28):
                pending.setdefault(stamp, []).append(i)
        changed |= existing != row
        held[day] = row
    if not changed and doc.get("pending", {}) == pending and doc.get("awaiting", {}) == awaiting:
        return doc
    sheet = dict(doc, sources=sorted(set(doc["sources"]) | set(recent["sources"])), pending=pending)
    result = pack(kind, sheet, [dict(m) for m in doc["markets"]], list(held.values()))
    if awaiting:
        result["awaiting"] = awaiting
    if doc.get("warning") == _LOST:
        result["warning"] = _LOST
    if len(_json(result)) > 100_000:
        raise ValueError("New history too large")
    return result


def refresh(docs, now, edition=None, *, load=releases, prices=observations):
    recent = load(now, docs, recent=True)
    _publication_dates(recent, edition or {}, now)
    docs = {k: ({key: value for key, value in d.items() if key != "warning"}
                if d.get("warning") == _TIMEOUT else d) for k, d in docs.items()}
    context, todo = defaultdict(lambda: {"events": []}), {}
    keys = set()
    for kind, doc in docs.items():
        held, work = _records(kind, doc, recent[kind]["events"], now)
        context[kind]["events"] = list(work.values()) + [
            {"t": datetime.fromisoformat(row[0])} for day, row in held.items()
            if day not in work and (now.date()-day).days <= 45]
        if work:
            todo[kind] = held, work
            for day in work:
                markets_needed = doc.get("pending", {}).get(held[day][0]) if day in held else None
                keys.update(k for i, k in enumerate(candidates(kind)) if markets_needed is None or i in markets_needed)
    if not keys:
        return docs
    observations_now = prices(sorted(keys), now, recent=True)
    tapes = {k: Tape(k, *p) for k, p in observations_now.items()}
    all_times = np.array([int(r["t"].timestamp()) for s in context.values() for r in s["events"]], dtype="int64")
    for tape in tapes.values():
        _live_blocks(tape, all_times)
    other = release_index(context)
    updated = dict(docs)
    for kind, (held, work) in todo.items():
        try:
            updated[kind] = add_rows(kind, docs[kind], recent[kind], held, work, tapes, other, now)
        except Exception as exc:
            print("::warning::History update failed", kind, type(exc).__name__)
            updated[kind] = dict(docs[kind], warning=docs[kind].get("warning", _TIMEOUT))
    return updated


def publish(out, now):
    """Limit network work with a killable child. Keep a verified whole edition
    in the parent even if a slow reader exhausts the budget."""
    import multiprocessing
    deadline = time.monotonic()+108
    fixed = {k: json.loads((_HERE/(k+".json")).read_bytes()) for k in _TYPES}
    try:
        with multiprocessing.Pool(1) as pool:
            previous = pool.apply_async(previous_files).get(16)
    except Exception as exc:
        print("::warning::Cannot read previous branch", type(exc).__name__)
        previous = {}
    docs = carry(fixed, previous, now)
    done = False
    if previous:
        try:
            with multiprocessing.Pool(1) as pool:
                fresh = pool.apply_async(refresh, (docs, now, previous["edition"])).get(max(0, deadline-time.monotonic()))
            if set(fresh) != set(fixed) or sum(len(_json(d)) for d in fresh.values()) > 5_000_000:
                raise ValueError("Incomplete or oversized publication")
            docs, done = fresh, True
        except Exception as exc:
            print("::warning::"+_TIMEOUT, type(exc).__name__)
            docs = {k: dict(d, warning=d.get("warning", _TIMEOUT)) for k, d in docs.items()}
    save(out/"events_history", docs)
    edition = out/"nextdays.json"
    if not done and edition.exists():   # named on the page, and so seen by the desk health check
        doc = json.loads(edition.read_text())
        doc["sources"]["release histories"] = "not refreshed"
        edition.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")))
    print(len(docs), "release histories,", sum(len(_json(d)) for d in docs.values()), "bytes")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("out"))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--freeze", action="store_true", help="Rebuild the fixed release files once")
    mode.add_argument("--check-study", action="store_true", help="Compare both clipped witnesses with the study")
    args = parser.parse_args()
    if args.freeze:
        freeze(_TYPES, _FREEZE)
    elif args.check_study:
        prices = observations(sorted({m for k in _TYPES for m in candidates(k)}), _FREEZE)
        original = defaultdict(lambda: {"events": []})
        with _ARCHIVE.open(newline="") as f:
            for row in csv.DictReader(f):
                original[row["type"]]["events"].append(dict(t=datetime.fromisoformat(row["utc"])))
        print("Study dates and original futures")
        report_check(study_check(_study_inputs(prices), original))
        print("Study dates, cash Russell and switch returns removed")
        report_check(study_check(prices, original))
        sheets = releases(_FREEZE, _TYPES)
        release_audit(sheets)
        print("Checked dates, cash Russell and switch returns removed")
        report_check(study_check(prices, sheets))
    else:
        publish(args.out, datetime.now(UTC))


if __name__ == "__main__":
    main()
