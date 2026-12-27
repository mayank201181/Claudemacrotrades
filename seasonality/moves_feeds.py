"""Daily official files that History does not carry, for Attention > Moves (seasonality/moves.py).

Each reader yields (id, group, name, meta, dates, values, calendar) in the publisher's unit. The values stay inside
the job: what is published are moves and dates only.

Four sources give only a few days a call, so a run asks for the days it has not seen and the rest is kept between runs
(moves_seed.json at first, then moves_kept.json beside moves.json), as daily changes in yield and never a price:
Eurex, one product and one day a call with 30 seconds between calls; the Bank of Korea, ten rows a call; ASX, one
report a day; the Swiss National Bank, the last five days (and the whole month once it has ended).

Germany, France, Italy and Spain come from Eurex bond futures at the 17:15 Frankfurt settlement. The Bundesbank fixes
its yields at midday, so the afternoon of an ECB day shows up one day late there; the Bank of Spain reads early too, the
Bank of Italy releases the month's days in one batch and France arrives a day later. A settlement times a bond's
conversion factor is that bond's price, and the bond with the lowest yield among those that can be delivered is the one
the future follows. The Reserve Bank of Australia posts its yields once a week and New Zealand's bank none to download,
so Australia's bond rows and both countries' bill rows come from ASX futures, which are quoted as 100 minus the yield.
"""
from __future__ import annotations

import csv
import io
import json
import re
import time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from functools import partial
from http.client import HTTPException
from pathlib import Path
from statistics import median
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from scripts.freshness import is_session

BP = dict(asset_class="Rates", unit="bp")
SEED = Path(__file__).with_name("moves_seed.json")
TEN_YEARS = timedelta(days=3653)        # for the highs and lows; a row's moves need the last months only
PUBLISHED = "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/seasonality-data/"
FAILED = (OSError, HTTPException, KeyError, IndexError, TypeError, ValueError)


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
# The settlement tables of these currencies hold no lunar holidays after 2026, and miss Korea's newest ones (3 June and
# 17 July 2026) and Poland's Christmas Eve (since 2025). Their exchanges' tables have them.
EXCHANGE = dict(CNY="XSHG", HKD="XHKG", IDR="XIDX", INR="XNSE", KRW="XKRX", PLN="XWAR", TWD="XTAI")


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
def euro_area(start):
    """ECB spot curves: every euro area government over the AAA ones, the periphery premium in one number."""
    curve = defaultdict(dict)
    for r in csv.DictReader(io.StringIO(fetch(
            "https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A+G_N_C.SV_C_YM.SR_10Y"
            f"?startPeriod={start - timedelta(days=1100)}&format=csvdata", timeout=60).decode("utf-8-sig"))):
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
            days.append(date(*map(int, reversed(part[0].split(".")))))
            values.append(float(part[2]))
    yield "V2TX", "Vol", "Euro Stoxx 50 VSTOXX", dict(asset_class="Vol", unit="vol_pt"), days, values, "XETR"


# ---- Asia ---------------------------------------------------------------------------------------------------------
def singapore(start):
    """MAS benchmark yields, the average of the primary dealers' closing bids."""
    start -= TEN_YEARS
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
    start -= TEN_YEARS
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
    """Refresh the latest ten rows first, then fill older pages until 20d has a full base.

    BOK's public reader allows ten observations. Overlap pages by one close so
    the join is a genuine one-day change. An unavailable page leaves today's
    data and all previously collected changes intact.
    """
    today = date.today()
    for tenor, item in KTB.items():
        end = today
        for page in range(12):
            try:
                raw = fetch("https://ecos.bok.or.kr/api/StatisticSearch/sample/json/en/1/10/817Y002/D/"
                            f"{end - timedelta(days=13):%Y%m%d}/{end:%Y%m%d}/{item}",
                            **({"waits": (0,), "timeout": 8} if page else {}))
                rows = json.loads(raw)["StatisticSearch"]["row"]
                closes = sorted((str(date.fromisoformat(r["TIME"])), 100 * float(r["DATA_VALUE"])) for r in rows)
            except FAILED:
                break
            if len(closes) < 2 or (page and closes[-1][0] != str(end)):
                break
            line = kept["moves"].setdefault("KTB", {}).setdefault(tenor, {})
            line.update({day: round(b - a, 2) for (_, a), (day, b) in zip(closes, closes[1:])})
            # A missing report can leave a large store but only a short usable tail.
            linked = path(line, "KRW")
            if len(linked) >= 170:
                break
            earliest = date.fromisoformat(min(linked))
            if earliest >= end:
                break
            end = earliest


def switzerland(kept):
    """The Swiss National Bank's 10Y Confederation yield: a file that ends with the last full month and a feed of the
    last five days."""
    start, closes = date.today() - timedelta(days=365), {}
    for url, line in (
            (f"https://data.snb.ch/api/cube/rendeiduebd/data/csv/en?fromDate={start}&dimSel=D0(CHF),D1(10J)",
             r'"(?P<day>[-0-9]{10})";"CHF";"10J";"(?P<rate>[-0-9.]+)"'),
            ("https://www.snb.ch/public/rss/en/interestRates", r"CH: (?P<rate>[-0-9.]+) R10 (?P<day>[-0-9]{10})")):
        try:
            page = fetch(url).decode("utf-8-sig")
        except FAILED:
            continue
        closes.update({m["day"]: 100 * float(m["rate"]) for m in re.finditer(line, page)})
    days = sorted(closes)
    kept["moves"].setdefault("CHF", {}).setdefault("10Y", {}).update(
        {b: round(closes[b] - closes[a], 2) for a, b in zip(days, days[1:])
         if sessions_between("XSWX", date.fromisoformat(a), date.fromisoformat(b)) == 1})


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
    days = [d for d in (today - timedelta(days=i) for i in range(365)) if is_session("XASX", d) or is_session("XNZE", d)][:KEEP]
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


def lme_year(metal, year, read=None):
    """The third column is the three-month official price. An unavailable year can repeat the latest table."""
    page = (read or fetch)("https://www.westmetall.com/en/markdaten.php?action=table"
                           f"&field=LME_{metal}_cash&year={year}").decode("utf-8", "replace")
    prices = {}
    for day, price in re.findall(r"<td[^>]*>(\d{1,2}\. \w+ \d{4})</td>\s*<td[^>]*>[^<]*</td>\s*<td[^>]*>([\d,]+\.\d\d)</td>",
                                 page):
        d = datetime.strptime(day, "%d. %B %Y").date()
        if d.year == year:
            prices[d] = float(price.replace(",", ""))
    return prices


def lme(metal, start):
    """The London Metal Exchange's official 3-month price, set at midday, from Westmetall's table of each year."""
    closes = {}
    for year in range(start.year, date.today().year + 1):
        closes.update(lme_year(metal, year))
    days = sorted(closes)
    yield ("LME" + metal.upper(), "Commodities", f"{METALS[metal]}, LME 3-month", dict(asset_class="Commodities", unit="price"),
           days, [closes[d] for d in days], "XLON")


SGX_API = "https://api.sgx.com/derivatives/v1.0/"


def sgx(symbol):
    """(dates, settlements, volumes) of one SGX contract; a holiday row carries a zero and is left out. The history gains a
    day only in the course of the next one. Until then that day's settlement, made about 20:00 Singapore time, stands on
    the contract's quote as the preliminary one."""
    got = json.loads(fetch(f"{SGX_API}history/symbol/{symbol}?days=1y&category=futures"
                           "&params=base-date%2Ctotal-volume%2Cdaily-settlement-price-abs"))["data"] or []
    rows = {date.fromisoformat(r["base-date"]): (r["daily-settlement-price-abs"], r["total-volume"] or 0)
            for r in got if r["daily-settlement-price-abs"]}
    if rows:
        try:
            for r in json.loads(fetch(f"{SGX_API}symbol/{symbol}?category=futures"))["data"]:
                day, price = date.fromisoformat(r["base-date"]), r["preliminary-settlement-price-abs"]
                if price and day > max(rows) and r["last-update-time"] > f"{day} 21":     # the evening after, not before
                    rows[day] = price, 0
        except FAILED:
            pass                    # the row then ends a day earlier and says so
    return [list(x) for x in zip(*((day, *rows[day]) for day in sorted(rows)))]


MOF = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/"


def japan(day):
    """Japan's official yields up to that day, in History's form, or {} until the finance ministry has it: it posts the
    15:00 yields at 09:30 Tokyo time on the next business day."""
    def table(page):
        lines = fetch(MOF + page).decode("cp932", "replace").splitlines()[1:]
        return {datetime.strptime(r["Date"], "%Y/%m/%d").date(): r for r in csv.DictReader(lines) if r["Date"][:1].isdigit()}
    month = table("jgbcme.csv")
    if day not in month:
        return {}
    rows = table("historical/jgbcme_all.csv") | month       # up to the end of last month, then this one
    out = {}
    for t in (2, 5, 10, 30):            # "-" before a maturity existed
        closes = {d: float(rows[d][f"{t}Y"]) for d in sorted(rows) if d <= day and rows[d][f"{t}Y"] not in ("", "-")}
        out[f"CRV_JP_GOV_{t}Y"] = dict(asset_class="Rates", unit="%", calendar="JPY"), list(closes), list(closes.values())
    return out


SET_HOURS = "https://query1.finance.yahoo.com/v8/finance/chart/%5ESET.BK?range=1y&interval=1h"


def bangkok(history, read=fetch):
    """History collects the SET's closes only since December 2026, too few to rank it. The days before them come from
    hourly bars: the last price of continuous trading, at 16:30, ahead of the closing auction."""
    meta, days, closes = history["SET"]
    own = {str(d)[:10]: float(c) for d, c in zip(days, closes) if c == c}
    if len(own) >= 170:           # enough of its own by now
        return
    bars, hourly = json.loads(read(SET_HOURS))["chart"]["result"][0], {}
    for t, c in zip(bars["timestamp"], bars["indicators"]["quote"][0]["close"]):
        at = datetime.fromtimestamp(t, timezone.utc) + timedelta(hours=7)
        if c and at.hour >= 16:
            hourly[str(at.date())] = float(c)
    if not median([abs(hourly[d] / own[d] - 1) for d in own.keys() & hourly.keys()] or [1]) < .01:
        raise ValueError("The hourly bars are not this index")
    whole = dict(sorted({**{d: c for d, c in hourly.items() if d < max(own)}, **own}.items()))
    first = date.fromisoformat(min(own))
    history["SET"] = dict(meta, struck=f"16:30 prices before {first.day} {first:%b}"), list(whole), list(whole.values())


OFFICIAL = {"Euro area 10Y spread": euro_area, "Euro Stoxx 50 VSTOXX": vstoxx,
            "Singapore yields": singapore, "Asian 2s10s curves": adb_slopes,
            **{f"{name}, LME 3-month": partial(lme, metal) for metal, name in METALS.items()}}


# ---- Eurex bond futures ------------------------------------------------------------------------------------------
EUREX_API = "https://www.eurex.com/api/v1/overallstatistics/{}?filtertype=overview"
EUREX_BONDS = "https://www.eurex.com/ex-en/data/clearing-files/notified-deliverable-bonds-conversion-factors"
EUREX = dict(FGBS=(34678, "Germany 2Y"), FGBM=(34670, "Germany 5Y"), FGBL=(34656, "Germany 10Y"), FGBX=(42066, "Germany 30Y"),
             FOAT=(34684, "France 10Y"), FBTP=(34680, "Italy 10Y"), FBTS=(42076, "Italy 2Y"), FBON=(34690, "Spain 10Y"))
EUREX_GAPS = (("Germany 2s10s curve", "FGBL", "FGBS"), ("Germany 5s30s curve", "FGBX", "FGBM"),
              ("Germany 10s30s curve", "FGBX", "FGBL"), ("France-Germany 10Y spread", "FOAT", "FGBL"),
              ("Italy-Germany 10Y spread", "FBTP", "FGBL"), ("Spain-Germany 10Y spread", "FBON", "FGBL"))
PAUSE = 30              # seconds between calls, Eurex's own crawl delay
CALLS = 24              # per run; after a longer outage the next runs fill the rest, newest days first
KEEP = 200              # 126 overlapping 20d windows plus the current 20d need 166 sessions


def bond_yield(price, years, coupon):
    """Yield in percent of a bond at this price."""
    lo, hi = -4.0, 40.0
    for _ in range(60):
        y = (lo + hi) / 2 or 1e-9
        v = 1 + y / 100
        value = coupon * (1 - v ** -years) / (v - 1) + 100 * v ** -years
        lo, hi = (y, hi) if value > price else (lo, y)
    return y


def future_yield(settled, delivery, bonds):
    """Yield in bp, on the delivery day, of the bond that is cheapest to deliver at this settlement."""
    day = datetime.strptime(delivery, "%Y%m%d").date()
    return 100 * min(bond_yield(settled * factor, (date.fromisoformat(matures) - day).days / 365.25, coupon)
                     for coupon, matures, factor in bonds)


def settlements(product, day=""):
    """(trading days Eurex serves, oldest first; {delivery: (settlement, open interest)} on one of them)."""
    doc = json.loads(fetch(EUREX_API.format(EUREX[product][0]) + (f"&busdate={day.replace('-', '')}" if day else ""),
                           waits=(0, PAUSE)))
    if doc["meta"]["productCode"] != product:
        raise ValueError("Unexpected Eurex product")
    days = sorted(f"{x[6:10]}-{x[3:5]}-{x[:2]}" for x in doc["header"]["tradingDates"])
    rows = {r["date"]: (r["dSettle"], r["openInt"] or 0) for r in doc["dataRows"] if r["contractType"] == "M" and r["dSettle"] > 0}
    if not days or not rows:
        raise ValueError("No Eurex settlements")
    return days, rows


def deliverable(pause=PAUSE):
    """{"FGBL20270308": [[coupon, maturity, conversion factor], ...]} for every listed contract."""
    page = fetch(EUREX_BONDS, waits=(0, pause)).decode("utf-8", "replace")
    time.sleep(pause)
    table = fetch("https://www.eurex.com" + re.search(r'href="(/resource/[^"]+/deliverable-bonds-and-conversion-factors\.csv)"',
                                                      page)[1], waits=(0, pause)).decode("utf-8-sig")
    out = defaultdict(list)
    for r in csv.reader(io.StringIO(table), delimiter=";"):         # CONF SI 20270308 PS;ISIN;coupon;dd.mm.yyyy;factor
        contract = r[0].split()
        if contract[0] in EUREX:
            out[contract[0] + contract[2]].append([float(r[2]), "-".join(reversed(r[3].split("."))), float(r[4])])
    return dict(out)


def last_kept():
    """{"front": {product: contract most held}, "bonds": what deliverable() gave, "moves": {product: {series: {day: change
    in bp}}}}: the committed seed, then what the last edition kept."""
    out = json.loads(SEED.read_text())
    try:
        later = json.loads(fetch(PUBLISHED + "moves_kept.json", timeout=20))
        out["front"].update(later["front"])
        out["bonds"].update(later["bonds"])
        for product, lines in later["moves"].items():
            for name, moves in lines.items():
                out["moves"].setdefault(product, {}).setdefault(name, {}).update(moves)
    except FAILED:
        pass                        # Eurex's own three months rebuild it over the next runs
    return out


def refresh(kept, read=settlements, bonds=deliverable, pause=PAUSE, calls=CALLS):
    """Add the trading days not seen yet, newest first. A day's change is that of the contract most held that day."""
    front, store, wanted, levels, used = kept["front"], kept["moves"], [], {}, 0

    def ask(source, *what):
        nonlocal used
        if used:
            time.sleep(pause)
        used += 1
        return source(*what)

    rolled = False
    for product in EUREX:
        try:
            days, latest = ask(read, product)
        except FAILED:
            continue
        levels[product] = {days[-1]: latest}
        held = max(latest, key=lambda k: (latest[k][1], k == front.get(product)))     # no holdings yet: the one it was
        rolled |= front.get(product) != held or product + held not in kept["bonds"]
        front[product] = held
        seen = store.setdefault(product, {}).setdefault("front", {})
        days = [d for d in days if is_session("XETR", date.fromisoformat(d))]   # whatever it lists for 24 and 31 December
        wanted += [(day, before, product) for before, day in zip(days, days[1:]) if day not in seen]
    if rolled:                      # a new contract, or one whose list has grown since it was read
        try:
            kept["bonds"] = ask(bonds)
        except FAILED:
            pass
    for day, before, product in sorted(wanted, key=lambda x: x[0], reverse=True):
        known = levels[product]
        need = [d for d in (day, before) if d not in known]
        if used + len(need) > calls:
            break
        try:
            for d in need:
                known[d] = ask(read, product, d)[1]
            both = [k for k in known[day].keys() & known[before] if product + k in kept["bonds"]]
            held = max(both, key=lambda k: (known[day][k][1], known[before][k][1]))
            new, old = (future_yield(known[d][held][0], held, kept["bonds"][product + held]) for d in (day, before))
        except (OSError, HTTPException):
            break                   # down, or refusing: the next run asks again
        except FAILED:
            continue                # nothing settled that day
        store[product]["front"][day] = round(new - old, 2)
    for product, lines in store.items():
        store[product] = {k: dict(sorted(m.items())[-KEEP:]) for k, m in lines.items()}
    return kept


def renew(kept):
    for source in (korea, switzerland, asx, refresh):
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
    """Korea; Switzerland; Australia and New Zealand; the euro area's bond futures and the gaps between them. Where
    History has the market too the names are the same, and the row with the newer close stands."""
    def less(a, b):
        days = sorted(a.keys() & b)
        return days, [a[d] - b[d] for d in days]

    front, store = kept["front"], kept["moves"]
    won = {t: path(m, "KRW") for t, m in store.get("KTB", {}).items()}
    for tenor, line in won.items():
        yield f"KTB{tenor}", "Bonds", f"Korea {tenor} yield", BP, list(line), list(line.values()), "KRW"
    if {"2Y", "10Y"} <= won.keys():
        yield "KTB2s10s", "Rates", "Korea 2s10s curve", BP, *less(won["10Y"], won["2Y"]), "KRW"
    if swiss := path(store.get("CHF", {}).get("10Y", {}), "XSWX"):
        yield "CH10YS", "Bonds", "Switzerland 10Y yield", BP, list(swiss), list(swiss.values()), "XSWX"
    name = {p: delivery(p, k) for p, k in front.items()}
    most_held = {p: path(store.get(p, {}).get("front", {}), "XETR" if p in EUREX else "XASX") for p in (*EUREX, "YT", "XT")}
    titles = {p: title for p, (_, title) in EUREX.items()} | dict(YT="Australia 3Y", XT="Australia 10Y")
    for p, title in titles.items():
        if line := most_held[p]:
            yield (p, "Bonds", title + " yield", BP, list(line), list(line.values()), "XETR" if p in EUREX else "XASX",
                   name.get(p, ""))
    for title, a, b in (*EUREX_GAPS, ("Australia 3s10s curve", "XT", "YT")):
        if most_held[a] and most_held[b]:
            yield (f"{a}-{b}", "Rates", title, BP, *less(most_held[a], most_held[b]), "XETR" if a in EUREX else "XASX",
                   f"{name.get(a, '')} {name.get(b, '')}")
    year = policy_year(today or date.today())
    for p, calendar, title in (("IR", "XASX", "Australia 90-day bill"), ("BB", "XNZE", "New Zealand 90-day bill")):
        line = path(store.get(p, {}).get(f"{year}12", {}), calendar)
        if line:
            yield (p + "Z", "Rates", f"{title}, December {year}", BP, list(line), list(line.values()), calendar,
                   delivery(p, f"{year}12"))
