"""Daily official files that History does not carry, for Attention > Moves (seasonality/moves.py).

Each reader yields (id, group, name, meta, dates, values, calendar) in the publisher's unit. The values stay inside
the job: what is published are moves and dates only.

Italy and Switzerland have no free daily yield (their central banks release the month's days in one batch), so their
rows come from Eurex bond futures: each settlement is turned into the yield of the contract's own notional 6% bond.
Eurex serves one product and one day per call and asks for 30 seconds between calls, so a run asks only for the days
it has not seen. What it keeps between runs (eurex_seed.json at first, then moves_kept.json beside moves.json) is each
contract's daily change in yield, never a price.
"""
from __future__ import annotations

import csv
import io
import json
import time
from collections import defaultdict
from datetime import date
from http.client import HTTPException
from pathlib import Path
from urllib.request import Request, urlopen

from scripts.freshness import lag

BP = dict(asset_class="Rates", unit="bp")
SEED = Path(__file__).with_name("eurex_seed.json")
PUBLISHED = "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/seasonality-data/"
FAILED = (OSError, HTTPException, KeyError, IndexError, TypeError, ValueError)
SPANISH = dict(ENE=1, FEB=2, MAR=3, ABR=4, MAY=5, JUN=6, JUL=7, AGO=8, SEP=9, OCT=10, NOV=11, DIC=12)


def fetch(url, timeout=40, waits=(0, 3, 10)):
    for wait in waits:
        time.sleep(wait)
        try:
            with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "*/*"}), timeout=timeout) as r:
                return r.read()
        except (OSError, HTTPException) as exc:
            error = exc
    raise error


# ---- central banks and the index owner ---------------------------------------------------------------------------
def spain(start):
    """Banco de España: the German 10Y yield and Spain's spread to it, both read at the end of the day."""
    table = csv.reader(io.StringIO(fetch(
        "https://www.bde.es/webbe/es/estadisticas/compartido/datos/csv/si_1_2.csv").decode("latin-1")))
    codes = next(table)
    bund, premium = codes.index("DPUDNBBN308"), codes.index("DPUG0B1F0ZPD")
    days, yields, spreads = [], [], []
    for r in table:
        part = r[0].split() if r else []
        if len(part) != 3 or part[1] not in SPANISH:
            continue
        try:                        # "_" marks a day without a reading
            a, b = float(r[bund]), float(r[premium])
        except ValueError:
            continue
        day = date(int(part[2]), SPANISH[part[1]], int(part[0]))
        if day >= start:
            days.append(day)
            yields.append(100 * (a + b))
            spreads.append(100 * b)
    calendar = "XECB+XETR"          # 24 and 31 December are not full sessions
    yield "ES10Y", "Bonds", "Spain 10Y yield", BP, days, yields, calendar
    yield "ES10YDE", "Rates", "Spain-Germany 10Y spread", BP, days, spreads, calendar


def france(start):
    """Riksbank's international bond yields: both legs from the same Refinitiv cut."""
    from history.country_feed import SWEA, SWEA_CLIENT
    fr, de = ({r["date"]: float(r["value"]) for r in json.loads(SWEA_CLIENT.fetch(
        f"{SWEA}{c}GVB10Y/{start}/{date.today()}", timeout=40, headers={"User-Agent": "Mozilla/5.0"}))
        if r.get("value") is not None} for c in ("FR", "DE"))
    days = sorted(fr.keys() & de)
    yield ("FR10YDE", "Rates", "France-Germany 10Y spread", BP, days, [100 * (fr[d] - de[d]) for d in days],
           "SEK+XECB")


def euro_area(start):
    """ECB spot curves: every euro area government over the AAA ones, the periphery premium in one number."""
    curve = defaultdict(dict)
    for r in csv.DictReader(io.StringIO(fetch(
            "https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A+G_N_C.SV_C_YM.SR_10Y"
            f"?startPeriod={start}&format=csvdata", timeout=60).decode("utf-8-sig"))):
        curve[r["INSTRUMENT_FM"]][r["TIME_PERIOD"]] = float(r["OBS_VALUE"])
    aaa, every = curve["G_N_A"], curve["G_N_C"]
    days = sorted(aaa.keys() & every)
    yield ("EU10YALL", "Rates", "Euro area 10Y spread, all issuers over AAA", BP, days,
           [100 * (every[d] - aaa[d]) for d in days], "XECB")


def vstoxx(start):
    days, values = [], []
    for line in fetch("https://www.stoxx.com/document/Indices/Current/HistoricalData/h_v2tx.txt").decode().split("\n")[1:]:
        part = line.strip().split(";")
        if len(part) >= 3 and part[2]:
            day = date(*map(int, reversed(part[0].split("."))))
            if day >= start:
                days.append(day)
                values.append(float(part[2]))
    yield "V2TX", "Vol", "Euro Stoxx 50 VSTOXX", dict(asset_class="Vol", unit="vol_pt"), days, values, "XETR"


OFFICIAL = {"Spain 10Y yield and spread": spain, "France-Germany 10Y spread": france,
            "Euro area 10Y spread": euro_area, "Euro Stoxx 50 VSTOXX": vstoxx}


# ---- Eurex bond futures ------------------------------------------------------------------------------------------
EUREX_API = "https://www.eurex.com/api/v1/overallstatistics/{}?filtertype=overview"
# product: (Eurex id, years to maturity of the bond it follows). With yields under the 6% coupon that is the shortest
# bond the contract accepts.
EUREX = {"FBTP": (34680, 8.75), "FGBL": (34656, 8.75), "CONF": (70016, 8.5), "FBTS": (42076, 2.1)}
PAUSE = 30              # seconds between calls, Eurex's own crawl delay
CALLS = 24              # per run; after a longer outage the next runs fill the rest, newest days first
KEEP = 130              # trading days kept per contract; the 20 day column needs 83


def bond_yield(price, years, coupon=6.0):
    """Yield in percent of a notional bond at this price."""
    lo, hi = -4.0, 40.0
    for _ in range(60):
        y = (lo + hi) / 2 or 1e-9
        v = 1 + y / 100
        value = coupon * (1 - v ** -years) / (v - 1) + 100 * v ** -years
        lo, hi = (y, hi) if value > price else (lo, y)
    return y


def settlements(product, day=""):
    """(trading days Eurex serves, oldest first; {delivery: (yield in bp, open interest)} on one of them)."""
    pid, years = EUREX[product]
    url = EUREX_API.format(pid) + (f"&busdate={day.replace('-', '')}" if day else "")
    doc = json.loads(fetch(url, waits=(0, PAUSE)))
    if doc["meta"]["productCode"] != product:
        raise ValueError("Unexpected Eurex product")
    days = sorted(f"{x[6:10]}-{x[3:5]}-{x[:2]}" for x in doc["header"]["tradingDates"])
    rows = {r["date"]: (100 * bond_yield(r["dSettle"], years), r["openInt"] or 0)
            for r in doc["dataRows"] if r["contractType"] == "M" and r["dSettle"] > 0}
    if not days or not rows:
        raise ValueError("No Eurex settlements")
    return days, rows


def last_kept():
    """{"front": {product: delivery}, "moves": {product: {delivery: {day: change in bp}}}}: the committed seed, then what
    the last edition kept."""
    out = json.loads(SEED.read_text())
    try:
        later = json.loads(fetch(PUBLISHED + "moves_kept.json", timeout=20))
        out["front"].update(later["front"])
        for product, contracts in later["moves"].items():
            for delivery, moves in contracts.items():
                out["moves"].setdefault(product, {}).setdefault(delivery, {}).update(moves)
    except FAILED:
        pass                        # Eurex's own three months rebuild it over the next runs
    return out


def refresh(kept, read=settlements, pause=PAUSE, calls=CALLS):
    """Add the trading days not seen yet, newest first, and note each product's contract with the most open interest."""
    front, store, wanted, used = kept["front"], kept["moves"], [], 0

    def ask(*what):
        nonlocal used
        if used:
            time.sleep(pause)
        used += 1
        return read(*what)

    for product in EUREX:
        try:
            days, latest = ask(product)
        except FAILED:
            continue
        front[product] = max(latest, key=lambda k: latest[k][1])
        seen = store.setdefault(product, {}).get(front[product], {})
        levels = {days[-1]: latest}
        wanted += [(day, before, product, levels) for before, day in zip(days, days[1:]) if day not in seen]
    for day, before, product, levels in sorted(wanted, key=lambda x: x[0], reverse=True):
        need = [d for d in (day, before) if d not in levels]
        if used + len(need) > calls:
            break
        try:
            for d in need:
                levels[d] = ask(product, d)[1]
        except FAILED:
            continue
        for delivery in levels[day].keys() & levels[before]:
            store[product].setdefault(delivery, {})[day] = round(
                levels[day][delivery][0] - levels[before][delivery][0], 2)
    for product, contracts in store.items():    # expired contracts go
        store[product] = {k: dict(sorted(m.items())[-KEEP:]) for k, m in contracts.items() if k >= front.get(product, k)}
    return kept


def path(moves):
    """Running total of the daily changes since the last missing session. Only differences of it are ever used."""
    days, total, out = sorted(moves), 0.0, {}
    for before, day in zip([None, *days], days):
        if before and lag("XETR", date.fromisoformat(before), date.fromisoformat(day)) > 1:
            out = {}
        total += moves[day]
        out[day] = total
    return out


def eurex_rows(kept):
    """Italy and Switzerland from the contract most held; Italy against Germany over the same settlements."""
    front = kept["front"]
    follow = {p: path(kept["moves"].get(p, {}).get(k, {})) for p, k in front.items()}
    name = {p: p + {"03": "H", "06": "M", "09": "U", "12": "Z"}.get(k[4:6], "") + k[2:4] for p, k in front.items()}
    for product, sid, title in (("FBTP", "IT10YF", "Italy 10Y yield, BTP future"),
                                ("FBTS", "IT2YF", "Italy 2Y yield, short BTP future"),
                                ("CONF", "CH10YF", "Switzerland 10Y yield, Conf future")):
        if follow.get(product):
            yield sid, "Bonds", title, BP, list(follow[product]), list(follow[product].values()), "XETR", name[product]
    italy, germany = follow.get("FBTP") or {}, follow.get("FGBL") or {}
    days = sorted(italy.keys() & germany)
    if days:
        yield ("IT10YDE", "Rates", "Italy-Germany 10Y spread, futures", BP, days, [italy[d] - germany[d] for d in days],
               "XETR", f"{name['FBTP']} {name['FGBL']}")
