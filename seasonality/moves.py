"""Attention > Moves: how far each market moved over 1, 2, 5, 10 and 20 sessions, against its own usual day.

Owner's ask of 22 Dec 2026. Built inside the History job from the closes seasonality.build has already loaded, and
published with the Seasonality files (seasonality-data/moves.json). Moves, dates and counts only, never a level.

    usual day = average absolute one-session move over the 21 sessions (1, 2, 5) or 63 sessions (10, 20)
                that ended just BEFORE the move being measured, so a shock does not hide itself
    sigma     = move / (1.2533 x usual day x sqrt(sessions))

1.2533 turns an average absolute move into a standard deviation, so 2 means a two-standard-deviation move on every
horizon. Yields, swaps and spreads move in bp, volatility indices in points, everything else in percent.

Futures are never read from a front-month series: a move across two delivery months is not a market move (audit of
22 Dec 2026). Each future uses the one contract with the most volume over the last five sessions, for every horizon
and for its usual day. No usable contract means no row, never a fallback.
"""
from __future__ import annotations

import json
import math
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote

from scripts.freshness import is_session
from . import core

HORIZONS = (1, 2, 5, 10, 20)
BASE = {1: 21, 2: 21, 5: 21, 10: 63, 20: 63}
MIN_BASE = {21: 15, 63: 45}
TO_SD = math.sqrt(math.pi / 2)
MAX_BEHIND = 5          # sessions; an older close is listed as late, not ranked
MONTHS = "FGHJKMNQUVXZ"

# ---- universe -------------------------------------------------------------------------------------------------
USD_PAIRS = ("EURUSD GBPUSD AUDUSD NZDUSD USDJPY USDCAD USDCHF USDSEK USDNOK USDCNH USDCNY USDHKD USDKRW USDTWD USDSGD "
             "USDINR USDIDR USDMYR USDTHB USDPHP USDMXN USDBRL USDCLP USDCOP USDPEN USDZAR USDPLN USDHUF USDCZK "
             "USDILS").split()
CROSSES = ("EURGBP EURJPY EURCHF EURSEK EURNOK EURAUD EURNZD EURCAD GBPJPY GBPCHF GBPAUD GBPNZD GBPCAD GBPSEK GBPNOK "
           "AUDJPY AUDNZD AUDCAD AUDCHF NZDJPY NZDCAD NZDCHF CADJPY CADCHF CHFJPY NOKSEK NOKJPY SEKJPY AUDNOK AUDSEK "
           "CADNOK EURPLN EURHUF EURCNH EURSGD EURKRW EURINR EURMXN EURBRL EURZAR AUDCNH AUDSGD AUDKRW AUDINR GBPSGD "
           "GBPINR GBPZAR CNHJPY SGDJPY KRWJPY TWDJPY INRJPY THBJPY SGDCNH SGDKRW SGDTWD SGDINR SGDTHB").split()
INDICES = {
    "SPX": "S&P 500", "NDX": "Nasdaq 100", "DJI": "Dow Jones", "RTY": "Russell 2000", "SOX": "US semiconductors (SOX)",
    "TSX": "Canada TSX", "MEXBOL": "Mexico IPC", "BOVESPA": "Brazil Bovespa", "SX5E": "Euro Stoxx 50", "DAX": "DAX",
    "CAC40": "CAC 40", "IBEX": "Spain IBEX 35", "MIB": "Italy FTSE MIB", "SMI": "Swiss SMI", "AEX": "Netherlands AEX",
    "OMX": "Sweden OMX 30", "FTSE": "FTSE 100", "JSE": "South Africa All Share", "N225": "Nikkei 225",
    "TOPIX": "TOPIX", "KOSPI": "KOSPI", "KOSDAQ": "KOSDAQ", "TAIEX": "Taiwan TAIEX", "HSI": "Hang Seng",
    "HSCEI": "HSCEI", "HSTECH": "Hang Seng Tech", "CSI300": "CSI 300", "SSEC": "Shanghai Composite",
    "NIFTY": "India Nifty 50", "STI": "Singapore STI", "ASX200": "ASX 200", "KLCI": "Malaysia KLCI",
    "JKSE": "Indonesia Jakarta", "PSEI": "Philippines PSEi", "SET": "Thailand SET",
}
COUNTRY = dict(US="US", CA="Canada", DE="Germany", FR="France", IT="Italy", ES="Spain", EU="Euro area AAA", UK="UK",
               CH="Switzerland", SE="Sweden", NO="Norway", JP="Japan", AU="Australia", NZ="New Zealand", CN="China",
               HK="Hong Kong", KR="Korea", TW="Taiwan", SG="Singapore", MY="Malaysia", TH="Thailand", ID="Indonesia",
               PH="Philippines", IN="India")
SWAP5 = dict(USD5YSOFR="US 5Y SOFR swap", CAD5YCORRA="Canada 5Y CORRA swap", EUR5YESTR="Euro 5Y ESTR swap",
             EUR5YEURIBOR6M="Euro 5Y Euribor swap", GBP5YSONIA="UK 5Y SONIA swap", PLN5YWIBOR6M="Poland 5Y swap",
             HUF5YIRS="Hungary 5Y swap", KRW5YCD91D="Korea 5Y swap", TWD5YTAIBOR3M="Taiwan 5Y swap",
             SGD5YSORA="Singapore 5Y SORA swap", INR5YMIBOR="India 5Y OIS", THB5YTHOR="Thailand 5Y THOR swap",
             MYR5YKLIBOR3M="Malaysia 5Y swap", MXN5YFTIIE="Mexico 5Y TIIE swap", CLP5YICP="Chile 5Y swap",
             COP5YIBR="Colombia 5Y swap")
SWAP_CURVE = {"US": (2, 10), "EU": (2,), "JP": (2, 10, 30), "KR": (2, 10), "IN": (2,), "AU": (10,), "MX": (2, 10),
              "PL": (2,), "CL": (2, 10), "CO": (2, 10)}
SWAP_NAME = dict(COUNTRY, EU="Euro", MX="Mexico", PL="Poland", CL="Chile", CO="Colombia")
SLOPES = {c: ((2, 10), (10, 30)) for c in ("US", "DE", "UK", "JP", "CN")} | {"AU": ((2, 10),), "CA": ((2, 10),)}
OAS = dict(BAMLC0A0CM="US investment grade spread", BAMLH0A0HYM2="US high yield spread",
           BAMLEMCBPIOAS="EM corporate spread")
# FRED series History does not carry (percent, one day behind like the three above).
MORE_OAS = dict(BAMLC0A4CBBB="US BBB spread", BAMLH0A1HYBB="US BB spread", BAMLH0A3HYC="US CCC spread",
                BAMLHE00EHYIOAS="Euro high yield spread", BAMLEMRACRPIASIAOAS="Asia corporate dollar spread")
VOLS = dict(VIX="VIX", VIX9D="VIX 9-day", VIX3M="VIX 3-month", VXN="Nasdaq VXN", RVX="Russell 2000 RVX",
            VXEEM="EM equity VXEEM", OVX="Oil OVX", GVZ="Gold GVZ", INDIAVIX="India VIX")
# Funds use closes adjusted for distributions: an ex-dividend day is not a price move.
FUNDS = {
    "HYG": ("Credit", "US high yield bonds (HYG)"), "LQD": ("Credit", "US investment grade bonds (LQD)"),
    "EMB": ("Credit", "EM dollar bonds (EMB)"), "BKLN": ("Credit", "US leveraged loans (BKLN)"),
    "BIZD": ("Credit", "Private credit lenders (BIZD)"), "EMLC": ("Credit", "EM local bonds (EMLC)"),
    "EEM": ("Equities", "MSCI EM (EEM)"), "KRE": ("Equities", "US regional banks (KRE)"),
    "XLK": ("Equities", "US technology (XLK)"), "XLF": ("Equities", "US financials (XLF)"),
    "XLE": ("Equities", "US energy (XLE)"), "XLV": ("Equities", "US health care (XLV)"),
    "XLY": ("Equities", "US consumer discretionary (XLY)"), "XLP": ("Equities", "US consumer staples (XLP)"),
    "XLI": ("Equities", "US industrials (XLI)"), "XLU": ("Equities", "US utilities (XLU)"),
    "XLB": ("Equities", "US materials (XLB)"), "XLRE": ("Equities", "US real estate (XLRE)"),
    "XLC": ("Equities", "US communications (XLC)"),
}
# root: (Yahoo venue, delivery months, name)
FUTURES = {
    "CL": ("NYM", MONTHS, "WTI crude"), "BZ": ("NYM", MONTHS, "Brent crude"), "NG": ("NYM", MONTHS, "US natural gas"),
    "RB": ("NYM", MONTHS, "US gasoline"), "HO": ("NYM", MONTHS, "US heating oil"), "TTF": ("NYM", MONTHS, "Dutch TTF gas"),
    "GC": ("CMX", "GJMQVZ", "Gold"), "SI": ("CMX", "HKNUZ", "Silver"), "HG": ("CMX", "HKNUZ", "Copper"),
    "PL": ("NYM", "FJNV", "Platinum"), "PA": ("NYM", "HMUZ", "Palladium"), "ZW": ("CBT", "HKNUZ", "Chicago wheat"),
    "KE": ("CBT", "HKNUZ", "Kansas wheat"), "ZC": ("CBT", "HKNUZ", "Corn"), "ZS": ("CBT", "FHKNQUX", "Soybeans"),
    "ZM": ("CBT", "FHKNQUVZ", "Soybean meal"), "ZL": ("CBT", "FHKNQUVZ", "Soybean oil"),
    "ZR": ("CBT", "FHKNUX", "Rough rice"), "ZO": ("CBT", "HKNUZ", "Oats"), "SB": ("NYB", "HKNV", "Sugar"),
    "CC": ("NYB", "HKNUZ", "Cocoa"), "KC": ("NYB", "HKNUZ", "Coffee"), "CT": ("NYB", "HKNVZ", "Cotton"),
    "OJ": ("NYB", "FHKNUX", "Orange juice"), "LE": ("CME", "GJMQVZ", "Live cattle"),
    "GF": ("CME", "FHJKQUVX", "Feeder cattle"), "HE": ("CME", "GJKMNQVZ", "Lean hogs"),
}


def universe():
    """History series id -> (asset class, plain name)."""
    out = {"DXY": ("FX", "US dollar index (DXY)")}
    out.update({k: ("FX", f"{k[:3]}/{k[3:]}") for k in USD_PAIRS})
    out.update({k: ("FX crosses", f"{k[:3]}/{k[3:]}") for k in CROSSES})
    out.update({k: ("Equities", v) for k, v in INDICES.items()})
    for c, name in COUNTRY.items():
        for t in (2, 5, 10, 30):
            # The curve id is the official node. The short id is the benchmark where no curve is published.
            out[f"CRV_{c}_GOV_{t}Y"] = ("Bonds", f"{name} {t}Y yield")
            out[f"{c}{t}Y"] = ("Bonds", f"{name} {t}Y yield")
    out.update({k: ("Rates", v) for k, v in SWAP5.items()})
    out.update({f"CRV_{c}_SWAP_{t}Y": ("Rates", f"{SWAP_NAME[c]} {t}Y swap") for c, ts in SWAP_CURVE.items() for t in ts})
    out.update({f"CRV_{c}_{k}_{t}Y": ("Rates", f"{c} {t}Y {n}") for c in ("US", "UK")
                for k, n in (("REAL", "real yield"), ("BE", "breakeven")) for t in (5, 10, 30)})
    out["USD5YSPREAD"] = ("Rates", "US 5Y swap spread")
    out.update({k: ("Credit", v) for k, v in OAS.items()})
    out.update({k: ("Vol", v) for k, v in VOLS.items()})
    return out


# ---- arithmetic -----------------------------------------------------------------------------------------------
def sessions_between(calendar, a: date, b: date):
    """Sessions after a, up to and including b; weekdays when the calendar is unknown."""
    n, d = 0, a
    while d < b:
        d += timedelta(days=1)
        if d.weekday() < 5:
            try:
                n += is_session(calendar, d) if calendar else True
            except Exception:  # noqa: BLE001 - a venue without a holiday table counts weekdays
                n += 1
    return n


def measure(series: core.Series, calendar="", loose=False):
    """{horizon: (move, sigma)}. A window with sessions missing inside is None, never a longer move in disguise."""
    out, last = {}, series.n - 1
    if last < 1:
        return out
    end = series.d[last].astype(object)
    for h in HORIZONS:
        i, need = last - h, BASE[h]
        if i < 0:
            out[h] = None
            continue
        # One and two sessions are exact. The long windows allow one missing close, for closures no holiday table
        # knew about, and swaps one more, because they print only when they trade.
        spare = 1 + int(loose) if h >= 5 else 0
        if sessions_between(calendar, series.d[i].astype(object), end) > h + spare:
            out[h] = None
            continue
        steps = [abs(float(series.move(j - 1, j))) for j in range(max(1, i - need + 1), i + 1)]
        usual = sum(steps) / len(steps) if len(steps) >= MIN_BASE[need] else 0
        move = float(series.move(i, last))
        # A fixing that did not move on most days (a peg, an administered rate) has no usual day to measure against.
        live = sum(x > 1e-9 for x in steps) > len(steps) / 2 if steps else False
        out[h] = (move, move / (TO_SD * usual * math.sqrt(h)) if usual > 0 and live else None)
    return out


def row(sid, group, name, series, calendar, asof, *, contract="", loose=False, note=""):
    got = measure(series, calendar, loose)
    last = series.d[-1].astype(object)
    item = dict(id=sid, name=name, group=group, unit=series.label, last=str(last),
                behind=sessions_between(calendar, last, asof) if last < asof else 0,
                move=[None if got.get(h) is None else round(got[h][0], 3) for h in HORIZONS],
                sigma=[None if got.get(h) is None or got[h][1] is None else round(got[h][1], 2) for h in HORIZONS])
    if contract:
        item["contract"] = contract
    if note:
        item["note"] = note
    return item


def slopes(history):
    """Same-date curve slopes in bp, from the official nodes only."""
    for c, pairs in SLOPES.items():
        for a, b in pairs:
            short, long = history.get(f"CRV_{c}_GOV_{a}Y"), history.get(f"CRV_{c}_GOV_{b}Y")
            if not short or not long:
                continue
            factor = [100.0 if m.get("unit") == "%" else 1.0 for m in (short[0], long[0])]
            x = dict(zip(short[1], short[2]))
            days = [d for d in long[1] if d in x]
            y = dict(zip(long[1], long[2]))
            closes = [y[d] * factor[1] - x[d] * factor[0] for d in days]
            meta = dict(id=f"{c}{a}s{b}s", asset_class="Rates", unit="bp", calendar=long[0].get("calendar", ""))
            yield meta, f"{COUNTRY[c]} {a}s{b}s curve", days, closes


# ---- outside History: dated futures contracts, adjusted funds, more credit spreads -------------------------------
def listed(root, today, count=6):
    venue, months, _ = FUTURES[root]
    out = []
    for i in range(18):
        y, m = today.year + (today.month - 1 + i) // 12, (today.month - 1 + i) % 12
        if MONTHS[m] in months:
            out.append(f"{root}{MONTHS[m]}{y % 100:02d}.{venue}")
        if len(out) == count:
            break
    return out


def chart(mp, symbol, adjusted=False):
    path = f"/v8/finance/chart/{quote(symbol)}?range=1y&interval=1d&includePrePost=false&events=div"
    res = json.loads(mp.get("https://query1.finance.yahoo.com" + path, timeout=20, tries=1))["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    closes = res["indicators"]["adjclose"][0]["adjclose"] if adjusted else q["close"]
    raw = [(t, None, None, None, c, v or 0) for t, c, v in zip(res.get("timestamp", []), closes, q["volume"])]
    return res["meta"], raw


def bars(mp, meta, raw, now, cal, ny_cut):
    """Completed sessions through the market pack's own rules: (dates, closes, volumes)."""
    dates, rows, _ = mp.session_bars(meta, raw, now, ny_cut=ny_cut, cal=cal)
    return dates, [r[4] for r in rows], [r[5] for r in rows]


def pick(books):
    """The contract with the most volume over its last five sessions, among those as current as the newest one."""
    books = {k: v for k, v in books.items() if len(v[0]) >= 22}
    if not books:
        return None
    newest = max(v[0][-1] for v in books.values())
    fresh = {k: v for k, v in books.items() if v[0][-1] == newest}
    return max(fresh, key=lambda k: sum(fresh[k][2][-5:]))


def outside_rows(asof, now=None, mp=None):
    if mp is None:
        from scripts.marketpack import marketpack as mp
    now = now or datetime.now(timezone.utc).timestamp()
    today = datetime.fromtimestamp(now, timezone.utc).date()
    out, missing = [], []

    def load(symbol, adjusted=False, ny_cut=True):
        for wait in (0, 2, 5):
            time.sleep(wait)
            try:
                return bars(mp, *chart(mp, symbol, adjusted), now, "US", ny_cut)
            except HTTPError as exc:
                if exc.code == 404:  # a delivery month Yahoo does not list
                    return None
            except Exception:  # noqa: BLE001 - the caller reports the market as missing
                pass
        return None

    def future(root):
        books = {s: b for s in listed(root, today) if (b := load(s))}
        best = pick(books)
        if not best:
            return None
        d, c, _ = books[best]
        s = core.Series(dict(id=root, asset_class="Commodities", unit="price"), d, c)
        return row(root, "Commodities", FUTURES[root][2], s, "XCME", asof, contract=best.split(".")[0])

    def fund(symbol):
        group, name = FUNDS[symbol]
        got = load(symbol, True, False)
        if not got or len(got[0]) < 22:
            return None
        s = core.Series(dict(id=symbol, asset_class=group, unit="price"), got[0], got[1])
        return row(symbol, group, name, s, "XNYS", asof)

    def spread(sid):
        try:
            got = mp.fred_series(sid, (today - timedelta(days=200)).isoformat())
        except Exception:  # noqa: BLE001 - reported as missing
            return None
        if len(got) < 22:
            return None
        s = core.Series(dict(id=sid, asset_class="Rates", unit="%"), [d for d, _ in got], [v for _, v in got])
        return row(sid, "Credit", MORE_OAS[sid], s, "XSIF", asof)

    with ThreadPoolExecutor(5) as pool:
        for fn, keys in ((future, FUTURES), (fund, FUNDS), (spread, MORE_OAS)):
            for key, got in zip(keys, pool.map(fn, keys)):
                out.append(got) if got else missing.append(key)
    return out, missing


# ---- build ------------------------------------------------------------------------------------------------------
def build(index, rows, extra=outside_rows):
    asof = date.fromisoformat(index["asof"])
    history = {m["id"]: (m, d, c) for m, d, c in rows}
    items, missing = [], []

    def add(meta, group, name, d, c):
        s = core.Series(meta, d, c)
        if s.n < 2:
            return
        items.append(row(meta["id"], group, name, s, meta.get("calendar", ""), asof,
                         loose=meta.get("cadence") == "print",
                         note="source mismatch" if meta.get("status") == "mismatch" else ""))

    for sid, (group, name) in universe().items():
        if sid in history:
            m, d, c = history[sid]
            add(m, group, name, d, c)
    for meta, name, d, c in slopes(history):
        add(meta, "Rates", name, d, c)
    more, missing = extra(asof)
    items.extend(more)
    # One row per market: the official curve and the benchmark can both exist. Keep the newer close.
    best = {}
    for x in items:
        old = best.get((x["group"], x["name"]))
        if not old or (x["last"], sum(v is not None for v in x["sigma"])) > (
                old["last"], sum(v is not None for v in old["sigma"])):
            best[(x["group"], x["name"])] = x
    items = list(best.values())
    short = [x for x in items if all(v is None for v in x["sigma"])]
    late = [x for x in items if x not in short and x["behind"] > MAX_BEHIND]
    ranked = [x for x in items if x not in short and x not in late]
    if len(ranked) < 100:
        raise ValueError(f"Only {len(ranked)} markets measured")
    brief = lambda x: dict(name=x["name"], group=x["group"], last=x["last"])  # noqa: E731
    return dict(version=1, asof=index["asof"], built_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                horizons=list(HORIZONS), base=[BASE[h] for h in HORIZONS], count=len(ranked),
                rows=sorted(ranked, key=lambda x: (x["group"], x["name"])),
                late=[brief(x) for x in late], short=[brief(x) for x in short], missing=missing)


def write(index, rows, out: Path, extra=outside_rows):
    doc = build(index, rows, extra)
    out.mkdir(parents=True, exist_ok=True)
    (out / "moves.json").write_text(json.dumps(doc, separators=(",", ":"), allow_nan=False))
    return doc
