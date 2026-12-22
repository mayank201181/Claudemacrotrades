"""Daily official files that History does not carry, for Attention > Moves (seasonality/moves.py).

Each reader yields (id, group, name, meta, dates, values, calendar) in the publisher's unit. The values stay inside
the job: what is published are moves and dates only.

Three sources give only a few days a call, so a run asks for the days it has not seen and the rest is kept between runs
(moves_seed.json at first, then moves_kept.json beside moves.json), as daily changes in yield and never a price:
Eurex, one product and one day a call with 30 seconds between calls; the Bank of Korea, ten rows a call; ASX, one
report a day.

Italy and Switzerland have no free daily yield (their central banks release the month's days in one batch), so their
rows come from Eurex bond futures: each settlement is turned into the yield of the contract's own notional 6% bond.
The Reserve Bank of Australia posts its yields once a week and New Zealand's bank none to download, so Australia's bond
rows and both countries' bill rows come from ASX futures, which are quoted as 100 minus the yield.
"""
from __future__ import annotations

import csv
import io
import json
import re
import time
from collections import defaultdict
from datetime import date, datetime, timedelta
from functools import partial
from http.client import HTTPException
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from scripts.freshness import is_session

BP = dict(asset_class="Rates", unit="bp")
SEED = Path(__file__).with_name("moves_seed.json")
PUBLISHED = "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/seasonality-data/"
FAILED = (OSError, HTTPException, KeyError, IndexError, TypeError, ValueError)
SPANISH = dict(ENE=1, FEB=2, MAR=3, ABR=4, MAY=5, JUN=6, JUL=7, AGO=8, SEP=9, OCT=10, NOV=11, DIC=12)


def fetch(url, timeout=40, waits=(0, 3, 10), form=None):
    query = Request(url, urlencode(form).encode() if form else None, {"User-Agent": "Mozilla/5.0", "Accept": "*/*"})
    for wait in waits:
        time.sleep(wait)
        try:
            with urlopen(query, timeout=timeout) as r:
                return r.read()
        except (OSError, HTTPException) as exc:
            error = exc
    raise error


# ---- trading days -------------------------------------------------------------------------------------------------
# The settlement tables of these currencies hold no lunar holidays after 2026 and miss Korea's newest ones (3 June and
# 17 July 2026). Their exchanges' tables have them.
EXCHANGE = dict(CNY="XSHG", HKD="XHKG", IDR="XIDX", INR="XNSE", KRW="XKRX", TWD="XTAI")


def sessions_between(calendar, a: date, b: date):
    """Sessions after a, up to and including b; weekdays when the calendar is unknown."""
    calendar = "+".join(x for c in calendar.split("+") for x in (c, EXCHANGE.get(c)) if x)
    n, d = 0, a
    while d < b:
        d += timedelta(days=1)
        if d.weekday() < 5:
            try:
                n += is_session(calendar, d) if calendar else True
            except Exception:  # noqa: BLE001 - a venue without a holiday table counts weekdays
                n += 1
    return n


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


# ---- Asia ---------------------------------------------------------------------------------------------------------
def singapore(start):
    """MAS benchmark yields, the average of the primary dealers' closing bids."""
    url = "https://eservices.mas.gov.sg/statistics/fdanet/BenchmarkPricesAndYields.aspx"
    page, name = fetch(url).decode("utf-8", "replace"), "ctl00$ContentPlaceHolder1$"
    form = dict(re.findall(r'<input type="hidden" name="([^"]+)" id="[^"]*" value="([^"]*)"', page))
    # The end is the latest month the page itself offers: it refuses any other, such as a new year without data yet.
    year, month = (re.search(k + r'DropDownList".*?selected="selected" value="(\d+)"', page, re.S)[1]
                   for k in ("EndYear", "EndMonth"))
    form |= {name + k: v for k, v in dict(
        StartYearDropDownList=start.year, StartMonthDropDownList=start.month, EndYearDropDownList=year,
        EndMonthDropDownList=month, FrequencyDropDownList="D", DownloadButton="Download",
        **{f"{n}YearBondYieldCheckBox": "on" for n in ("Two", "Five", "Ten", "Thirty")}).items()}
    closes, year, month = {}, "", ""
    for r in csv.reader(io.StringIO(fetch(url, form=form).decode("utf-8-sig"))):
        if len(r) >= 7 and r[2].isdigit():          # the year and the month stand on the first row of each only
            year, month = r[0] or year, r[1] or month
            if all(r[3:7]):
                closes[datetime.strptime(f"{year} {month} {r[2]}", "%Y %b %d").date()] = [100 * float(x) for x in r[3:7]]
    days = [d for d in sorted(closes) if d >= start]
    for i, tenor in enumerate(("2Y", "5Y", "10Y", "30Y")):
        yield "SG" + tenor, "Bonds", f"Singapore {tenor} yield", BP, days, [closes[d][i] for d in days], "SGD"
    yield ("SG2s10s", "Rates", "Singapore 2s10s curve", BP, days, [closes[d][2] - closes[d][0] for d in days], "SGD")


SLOPES = dict(HK="Hong Kong", ID="Indonesia", PH="Philippines", TH="Thailand")


def adb_slopes(start):
    """The Asian Development Bank's 2s10s, whole basis points, a value on every weekday. It keeps no yields to download."""
    years = "^".join(map(str, range(start.year, date.today().year + 1)))
    text = fetch("https://asianbondsonline.adb.org/downloads/standard_download_csv_v2.php?" + urlencode(dict(
        code="Int_rate_spread_2yrvs10yr", module="data-portal", economies="^".join(SLOPES), years=years,
        frequency="Daily", add_opts="", frequency_switch="1000"))).decode("utf-8-sig")
    curve = defaultdict(dict)
    for r in csv.reader(io.StringIO(text)):
        if len(r) == 3 and r[0] in SLOPES and r[1] >= str(start):
            curve[r[0]][date.fromisoformat(r[1])] = float(r[2])
    for c, name in SLOPES.items():
        yield c + "2s10s", "Rates", f"{name} 2s10s curve", BP, sorted(curve[c]), [curve[c][d] for d in sorted(curve[c])], ""


KTB = {"2Y": "010195000", "5Y": "010200001", "10Y": "010210000", "30Y": "010230000"}


def korea(kept):
    """Bank of Korea's market rates: the last two weeks, added to the days already kept."""
    today = date.today()
    for tenor, item in KTB.items():
        try:
            rows = json.loads(fetch("https://ecos.bok.or.kr/api/StatisticSearch/sample/json/en/1/10/817Y002/D/"
                                    f"{today - timedelta(days=13):%Y%m%d}/{today:%Y%m%d}/{item}"))["StatisticSearch"]["row"]
            closes = sorted((str(date.fromisoformat(r["TIME"])), 100 * float(r["DATA_VALUE"])) for r in rows)
        except FAILED:
            continue                # the row keeps its last close and says how old it is
        kept["moves"].setdefault("KTB", {}).setdefault(tenor, {}).update(
            {day: round(b - a, 2) for (_, a), (day, b) in zip(closes, closes[1:])})


# ---- ASX rate futures ----------------------------------------------------------------------------------------------
ASX = "https://www.asx.com.au/data/futures/reports/EODWebMarketSummary{:%y%m%d}{}FT.htm"
ASX_REPORTS = dict(S=(("YT", "XT"), "IR"), Z=((), "BB"))      # 3 and 10 year bond futures, 90-day bill future


def asx_report(day, market):
    """{product: {delivery: (change in yield in bp, open interest)}} for one trading day."""
    page = fetch(ASX.format(day, market), waits=(0, 3)).decode("latin-1")
    if f"close of trade date {day:%d/%m/%y}" not in page:
        raise ValueError("Unexpected ASX report")
    number = lambda x: 0.0 if x == "-" else float(x.replace(",", ""))  # noqa: E731
    out = {}
    for part in page.split('class="Headbold"')[1:]:
        # expiry, open, high, low, last, settlement, its change, open interest, its change, volume; "-" is nil
        rows = re.findall('<TD align="left">([A-Z][a-z]{2} [0-9]{4})</TD>' + '<TD align="right">([-0-9.,]+)</TD>' * 9, part)
        out[re.search(r">(\w\w) - ", part)[1]] = {
            f"{datetime.strptime(r[0], '%b %Y'):%Y%m}": (round(-100 * number(r[6]), 2) + 0.0, number(r[7]))
            for r in rows if r[5] != "-"}
    return out


def policy_year(today):
    """The December whose rate futures say where policy is heading: 6 to 18 months away."""
    return today.year + (today.month > 6)


def asx(kept, read=asx_report, today=None, reports=12):
    """Add the trading days not seen yet, newest first. A day's change is always one contract's own: for bonds the
    contract most held that day, for bills each of the next two Decembers."""
    today = today or date.today()
    ends = [f"{policy_year(today) + i}12" for i in (0, 1)]
    # There is a settlement, and a report, on every day that Sydney or Auckland is open: Australia Day too.
    days = [d for d in (today - timedelta(days=i) for i in range(170)) if is_session("XASX", d) or is_session("XNZE", d)]
    for market, (bonds, bill) in ASX_REPORTS.items():
        follow = {p: kept["moves"].setdefault(p, {}).setdefault("front", {}) for p in bonds}
        bills = {k: kept["moves"].setdefault(bill, {}).setdefault(k, {}) for k in ends}
        for day in [d for d in days if str(d) not in bills[ends[0]]][:reports]:
            try:
                book = read(day, market)
                fronts = {p: max(book[p], key=lambda k: book[p][k][1]) for p in bonds}
                changes = {k: book[bill][k][0] for k in ends if k in book[bill]}
            except FAILED:
                continue            # not out yet, or none that day
            for p, front in fronts.items():
                follow[p][str(day)] = book[p][front][0]
                kept["front"][p] = max(front, kept["front"].get(p, front))
            for k, change in changes.items():
                bills[k][str(day)] = change


# ---- metals and SGX -----------------------------------------------------------------------------------------------
METALS = dict(Al="Aluminium", Zn="Zinc", Ni="Nickel", Pb="Lead", Sn="Tin")


def lme(metal, start):
    """The London Metal Exchange's official 3-month price, set at midday, from Westmetall's table of each year."""
    closes = {}
    for year in range(start.year, date.today().year + 1):
        page = fetch("https://www.westmetall.com/en/markdaten.php?action=table"
                     f"&field=LME_{metal}_cash&year={year}").decode("utf-8", "replace")
        for day, price in re.findall(r"<td[^>]*>(\d\d\. \w+ \d{4})</td>\s*<td[^>]*>[^<]*</td>\s*<td[^>]*>([\d,]+\.\d\d)</td>",
                                     page):
            closes[datetime.strptime(day, "%d. %B %Y").date()] = float(price.replace(",", ""))
    days = sorted(d for d in closes if d >= start)
    yield ("LME" + metal.upper(), "Commodities", f"{METALS[metal]}, LME 3-month", dict(asset_class="Commodities", unit="price"),
           days, [closes[d] for d in days], "XLON")


def sgx(symbol):
    """(dates, settlements, volumes) of one SGX contract; a holiday row carries a zero and is left out."""
    got = json.loads(fetch(f"https://api.sgx.com/derivatives/v1.0/history/symbol/{symbol}?days=1y&category=futures"
                           "&params=base-date%2Ctotal-volume%2Cdaily-settlement-price-abs"))["data"] or []
    rows = sorted((date.fromisoformat(r["base-date"]), r["daily-settlement-price-abs"], r["total-volume"] or 0)
                  for r in got if r["daily-settlement-price-abs"])
    return [list(x) for x in zip(*rows)]


OFFICIAL = {"Spain 10Y yield and spread": spain, "France-Germany 10Y spread": france,
            "Euro area 10Y spread": euro_area, "Euro Stoxx 50 VSTOXX": vstoxx,
            "Singapore yields": singapore, "Asian 2s10s curves": adb_slopes,
            **{f"{name}, LME 3-month": partial(lme, metal) for metal, name in METALS.items()}}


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
        days = [d for d in days if is_session("XETR", date.fromisoformat(d))]   # whatever it lists for 24 and 31 December
        wanted += [(day, before, product, levels) for before, day in zip(days, days[1:]) if day not in seen]
    for day, before, product, levels in sorted(wanted, key=lambda x: x[0], reverse=True):
        need = [d for d in (day, before) if d not in levels]
        if used + len(need) > calls:
            break
        try:
            for d in need:
                levels[d] = ask(product, d)[1]
        except (OSError, HTTPException):
            break                   # down, or refusing: the next run asks again
        except FAILED:
            continue                # nothing settled that day
        for delivery in levels[day].keys() & levels[before]:
            store[product].setdefault(delivery, {})[day] = round(
                levels[day][delivery][0] - levels[before][delivery][0], 2)
    for product, contracts in store.items():    # expired contracts go
        store[product] = {k: dict(sorted(m.items())[-KEEP:]) for k, m in contracts.items() if k >= front.get(product, k)}
    return kept


def renew(kept):
    for source in (korea, asx, refresh):
        try:
            source(kept)
        except Exception as exc:  # noqa: BLE001 - its rows keep their last close and say how old it is
            print(f"Moves: {source.__name__} stopped ({type(exc).__name__})")


def path(moves, calendar="XETR"):
    """Running total of the daily changes since the last missing session. Only differences of it are ever used."""
    days, total, out = sorted(moves), 0.0, {}
    for before, day in zip([None, *days], days):
        if before and sessions_between(calendar, date.fromisoformat(before), date.fromisoformat(day)) > 1:
            out = {}
        total += moves[day]
        out[day] = total
    return out


def delivery(product, k):
    return product + {"03": "H", "06": "M", "09": "U", "12": "Z"}.get(k[4:6], "") + k[2:4]


def kept_rows(kept, today=None):
    """Korea; Australia and New Zealand; Italy and Switzerland from the contract most held; Italy against Germany over
    the same settlements."""
    def less(a, b):
        days = sorted(a.keys() & b)
        return days, [a[d] - b[d] for d in days]

    front, store = kept["front"], kept["moves"]
    won = {t: path(m, "KRW") for t, m in store.get("KTB", {}).items()}
    for tenor, line in won.items():
        yield f"KTB{tenor}", "Bonds", f"Korea {tenor} yield", BP, list(line), list(line.values()), "KRW"
    if {"2Y", "10Y"} <= won.keys():
        yield "KTB2s10s", "Rates", "Korea 2s10s curve", BP, *less(won["10Y"], won["2Y"]), "KRW"
    name = {p: delivery(p, k) for p, k in front.items()}
    # Named like the Reserve Bank's own row, which then stands in only when this one is missing or older.
    aussie = {p: path(store.get(p, {}).get("front", {}), "XASX") for p in ("YT", "XT")}
    for p, sid, title in (("YT", "AU3YF", "Australia 3Y yield"), ("XT", "AU10YF", "Australia 10Y yield")):
        if aussie[p]:
            yield sid, "Bonds", title, BP, list(aussie[p]), list(aussie[p].values()), "XASX", name[p]
    if all(aussie.values()):
        yield ("AU3s10s", "Rates", "Australia 3s10s curve", BP, *less(aussie["XT"], aussie["YT"]), "XASX",
               f"{name['YT']} {name['XT']}")
    year = policy_year(today or date.today())
    for p, calendar, title in (("IR", "XASX", "Australia 90-day bill"), ("BB", "XNZE", "New Zealand 90-day bill")):
        line = path(store.get(p, {}).get(f"{year}12", {}), calendar)
        if line:
            yield (p + "Z", "Rates", f"{title}, December {year}", BP, list(line), list(line.values()), calendar,
                   delivery(p, f"{year}12"))
    follow = {p: path(store.get(p, {}).get(front[p], {})) for p in EUREX if p in front}
    for product, sid, title in (("FBTP", "IT10YF", "Italy 10Y yield, BTP future"),
                                ("FBTS", "IT2YF", "Italy 2Y yield, short BTP future"),
                                ("CONF", "CH10YF", "Switzerland 10Y yield, Conf future")):
        if follow.get(product):
            yield sid, "Bonds", title, BP, list(follow[product]), list(follow[product].values()), "XETR", name[product]
    if follow.get("FBTP") and follow.get("FGBL"):
        yield ("IT10YDE", "Rates", "Italy-Germany 10Y spread, futures", BP, *less(follow["FBTP"], follow["FGBL"]), "XETR",
               f"{name['FBTP']} {name['FGBL']}")
