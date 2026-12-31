"""Attention > Moves: how far each market moved over 1, 2, 3, 4, 5, 10 and 20 sessions, against its own recent moves.

Owner's ask of 22 Dec 2026. Built inside the History job from the closes seasonality.build has already loaded, and
published with the Seasonality files (seasonality-data/moves.json). Moves, dates, quote times and counts only, never a level.

    base(h) = mean absolute h-session change over overlapping windows ending at or before the starting close
              (21 sessions for 1d/2d, 63 for 3d/4d/5d/10d, 126 for 20d, with 15/45/90 valid windows respectively)
    sigma   = move / (1.2533 x base(h))

Only a window spanning extra sessions is scaled by sqrt(h / elapsed), in both the base and the numerator.
The published move is always the actual change between closes.

1.2533 turns an average absolute move into a standard deviation, so 2 means a two-standard-deviation move on every
horizon. Yields, swaps and spreads move in bp, volatility indices in points, everything else in percent.

Futures are never read from a front-month series: a move across two delivery months is not a market move (audit of
22 Dec 2026). Each future uses the one contract with the most volume over the last five sessions, for every horizon
and for its base, and ends on the exchange's settlement. No usable contract means no row, never a fallback.

The dollar index and the crosses are products of the dollar pairs at one 17:00 New York close. Yahoo's own index close
can be struck hours early (18 Dec 2026: 14bp from where the index stood at 17:00).

A row whose last close is the highest or lowest of three months or more says since when (seasonality/moves_extremes.py).
"""
from __future__ import annotations

import json
import math
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache, partial
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from zoneinfo import ZoneInfo

import numpy as np

from history.fx_quotes import old_hours
from scripts.settlement import NY, WINDOWS, at_settlement

from . import core, moves_extremes as extremes, moves_feeds as feeds, moves_swaps
from .moves_feeds import sessions_between

HORIZONS = (1, 2, 5, 10, 20)
# External readers index the first five. Append optional readings in this order.
EXTRA = (3, 4)
DAILY = HORIZONS + EXTRA
BASE = {1: 21, 2: 21, 3: 63, 4: 63, 5: 63, 10: 63, 20: 126}
MIN_BASE = {21: 15, 63: 45, 126: 90}
# Two loose windows can each need two extra sessions. N ends span N-1 intervals.
WARMUP = max(n + 2 * (h + 2) for h, n in BASE.items())
TO_SD = math.sqrt(math.pi / 2)
MAX_BEHIND = 5          # sessions; an older close is listed as late, not ranked
MONTHS = "FGHJKMNQUVXZ"
ONE = "this contract"

# ---- universe -------------------------------------------------------------------------------------------------
USD_PAIRS = ("EURUSD GBPUSD AUDUSD NZDUSD USDJPY USDCAD USDCHF USDSEK USDNOK USDCNH USDCNY USDHKD USDKRW USDTWD USDSGD "
             "USDINR USDIDR USDMYR USDTHB USDPHP USDMXN USDBRL USDCLP USDCOP USDPEN USDZAR USDPLN USDHUF USDCZK "
             "USDILS").split()
CROSSES = ("EURGBP EURJPY EURCHF EURSEK EURNOK EURAUD EURNZD EURCAD GBPJPY GBPCHF GBPAUD GBPNZD GBPCAD GBPSEK GBPNOK "
           "AUDJPY AUDNZD AUDCAD AUDCHF NZDJPY NZDCAD NZDCHF CADJPY CADCHF CHFJPY NOKSEK NOKJPY SEKJPY AUDNOK AUDSEK "
           "CADNOK EURPLN EURHUF EURCNH EURSGD EURKRW EURINR EURMXN EURBRL EURZAR AUDCNH AUDSGD AUDKRW AUDINR GBPSGD "
           "GBPINR GBPZAR CNHJPY SGDJPY KRWJPY TWDJPY INRJPY THBJPY SGDCNH SGDKRW SGDTWD SGDINR SGDTHB").split()
DXY = dict(EURUSD=-.576, USDJPY=.136, GBPUSD=-.119, USDCAD=.091, USDSEK=.042, USDCHF=.036)  # ICE's weights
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
SWAP_CURVE = {"US": (1, 2, 10, 30), "EU": (1, 2), "UK": (2, 10, 30), "JP": (1, 2, 5, 10, 30), "KR": (1, 2, 10), "IN": (1, 2),
              "AU": (5, 10), "NZ": (2,), "MX": (1, 2, 10), "PL": (2,), "CZ": (2, 5), "HU": (2,), "ZA": (5,), "CL": (2, 10),
              "CO": (2, 10)}
SWAP_NAME = dict(COUNTRY, EU="Euro", MX="Mexico", PL="Poland", CZ="Czech", HU="Hungary", ZA="South Africa", CL="Chile",
                 CO="Colombia")
SLOPES = {c: ((2, 10), (5, 30), (10, 30)) for c in ("US", "DE", "UK", "JP", "CN")} | {"AU": ((2, 10),), "CA": ((2, 10),)}
OAS = dict(BAMLC0A0CM="US investment grade spread", BAMLH0A0HYM2="US high yield spread",
           BAMLEMCBPIOAS="EM corporate spread")
# FRED, percent. The three above are read again here: History's copy can be a session older.
MORE_OAS = dict(OAS, BAMLC0A4CBBB="US BBB spread", BAMLH0A1HYBB="US BB spread", BAMLH0A3HYC="US CCC spread",
                BAMLHE00EHYIOAS="Euro high yield spread", BAMLEMRACRPIASIAOAS="Asia corporate dollar spread")
VOLS = dict(VIX="VIX", VIX9D="VIX 9-day", VIX3M="VIX 3-month", VXN="Nasdaq VXN", RVX="Russell 2000 RVX",
            VXEEM="EM equity VXEEM", OVX="Oil OVX", GVZ="Gold GVZ", INDIAVIX="India VIX")
MORE_VOLS = dict(VXTLT="US Treasury bond VXTLT", VVIX="Vol of vol VVIX", VXHYG="US high yield VXHYG",
                 VXFXI="China equity VXFXI", VXSLV="Silver VXSLV", DSPX="S&P 500 dispersion DSPX")  # Cboe, not in History
# History's own dated checks. Only an open finding against the close itself matters here.
CLOSE_CHECKS = {"secondary", "publisher_sample", "fx_triangle_close", "fx_computed", "duplicate", "jumps"}
# Findings that blame the other source, or that only say there is none.
CLEARED = {"alternate_outlier", "fx_secondary", "fx_stale_secondary", "unconfirmed_move"}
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
    "FEF": ("SGX", MONTHS, "Iron ore, Singapore"), "TF": ("SGX", MONTHS, "Rubber, Singapore"),
}
SGX = dict(FEF="FX", TF="XSES")     # trading days: iron ore stops only for Christmas and New Year
FAR = ("CL", "BZ")                  # also next year's December, the far end of the oil curve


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
    out.update({f"CRV_EU_SWAP6M_{t}Y": ("Rates", f"Euro {t}Y Euribor swap") for t in (10, 30)})
    out.update({f"CRV_{c}_{k}_{t}Y": ("Rates", f"{c} {t}Y {n}") for c in ("US", "UK")
                for k, n in (("REAL", "real yield"), ("BE", "breakeven")) for t in (5, 10, 30)})
    out["USD5YSPREAD"] = ("Rates", "US 5Y swap spread")
    out.update({k: ("Credit", v) for k, v in OAS.items()})
    out.update({k: ("Vol", v) for k, v in VOLS.items()})
    return out


# ---- arithmetic -----------------------------------------------------------------------------------------------
@dataclass
class Windows:
    """Each array is indexed by close. base[i] is known at i, before the next move starts."""
    start: np.ndarray
    length: np.ndarray
    move: np.ndarray
    base: np.ndarray
    sigma: np.ndarray


@lru_cache(maxsize=262144)
def _sessions(calendar, a, b):
    return sessions_between(calendar, a, b)


def session_clock(dates, calendar):
    days = dates.astype(object)
    return np.r_[0, np.fromiter((_sessions(calendar, a, b) for a, b in zip(days, days[1:])), int)]


def _usual(values, one, clock, need):
    """Mean of valid magnitudes in the last N session slots, including this close.

    A missing end consumes a slot. A peg is judged on one-session changes even for
    the longer horizons. Invalid readings never turn into zero observations.
    """
    left = np.searchsorted(clock, clock - need, side="right")

    def count(mask):
        prefix = np.r_[0, np.cumsum(mask)]
        return prefix[1:] - prefix[left]

    n = count(np.isfinite(values))
    live = 2 * count(one > 1e-9) > count(np.isfinite(one))
    # Sum each window independently. Subtracting large cumulative floats loses
    # small changes after a shock and can make the full tape disagree with a prefix.
    padded = np.pad(np.nan_to_num(values), (need - 1, 0))
    recent = np.lib.stride_tricks.sliding_window_view(padded, need)
    if np.any(np.diff(clock) > 1):
        # A gap can put even the last N observations outside the N sessions.
        width = np.arange(1, len(values) + 1) - left
        recent = np.where(np.arange(need, 0, -1) <= width[:, None], recent, 0)
    total = recent.sum(axis=1)
    ok = (n >= MIN_BASE[need]) & live & (total > 0)
    return np.divide(total, n, out=np.full_like(total, np.nan), where=ok)


def rolling(clock, loose, change, bad, switches=None, *, raw_only=False, horizons=DAILY):
    """Shared live and historical measurements. Only the denominator uses past windows.

    clock counts venue sessions. The print clock also counts a real observation
    when a calendar marked it closed. bad marks closes no base move may start or end
    on. One inside a window does not matter: the move never reads it.
    """
    end = np.arange(len(clock))
    traded = np.cumsum(np.r_[0, np.maximum(1, np.diff(clock))])
    result = {}
    for h in horizons:
        if loose:
            start = np.searchsorted(traded, traded - h, side="right") - 1
            i = np.maximum(start, 0)
            length = traded - traded[i]
            valid = (start >= 0) & (length <= h + (2 if h >= 5 else 0))
        else:
            i = np.maximum(end - h, 0)
            length = np.maximum(h, clock - clock[i])
            valid = (end >= h) & (length <= h + int(h >= 5))
        move = change(i, end, valid)
        if raw_only:  # Historical percentile samples need neither bases nor forward moves.
            result[h] = move
            continue
        normalized = move * np.sqrt(h / np.maximum(length, h))
        usable = ~(bad[i] | bad[end])
        if switches is not None:
            # At a verified roll the preceding adjusted close doubles as the
            # new contract's first close. Keep that first genuine step.
            usable &= switches[np.minimum(i + 1, end)] == switches[end]
        sample = np.where(usable, np.abs(normalized), np.nan)
        if h == 1:
            one = sample
        base = _usual(sample, one, traded, BASE[h])
        result[h] = Windows(i, length, move, base, normalized / (TO_SD * base[i]))
    return result, traded


def rejected(days, excluded):
    """Closes another source disputes, or History withdrew."""
    return np.isin(days, np.array(list(excluded), dtype="datetime64[D]"))


def switch_blocks(days, excluded):
    """Cumulative breaks on both sides of a contract switch, even one absent from the tape."""
    breaks = np.zeros(len(days), dtype=int)
    if excluded:
        bad = np.asarray(list(excluded), dtype="datetime64[D]")
        at = days.searchsorted(bad)
        at = at[at < len(days)]
        breaks[at] = 1
        held = np.flatnonzero(np.isin(days[:-1], bad))
        breaks[held + 1] = 1
    return np.cumsum(breaks)


def _latest(series, calendar, loose, excluded, *, extra=0):
    # Preserve the unit of the whole tape, including historical nonpositive prices.
    offset = max(0, series.n - WARMUP - extra)
    days = series.d[offset:]
    clock = np.cumsum(session_clock(days, calendar))

    def change(a, b, valid):
        return np.where(valid, series.move(a + offset, b + offset), np.nan)

    return rolling(clock, loose, change, rejected(days, excluded))[0], offset


def windows(series: core.Series, calendar="", loose=False):
    """Starting close and actual sessions spanned by each available move."""
    if not series.n:
        return {}
    readings, offset = _latest(series, calendar, loose, ())
    return {h: (int(w.start[-1]) + offset, int(w.length[-1]))
            for h, w in readings.items() if np.isfinite(w.move[-1])}


def measure(series: core.Series, calendar="", loose=False, *, excluded=(), bases=None, starts=None):
    """Raw move and sigma for the final close. A missing scale never erases the move."""
    out = dict.fromkeys(DAILY)
    if not series.n:
        return out
    readings, offset = _latest(series, calendar, loose, excluded)
    for h, w in readings.items():
        if np.isfinite(w.move[-1]):
            i = w.start[-1]
            out[h] = float(w.move[-1]), float(w.sigma[-1]) if np.isfinite(w.sigma[-1]) else None
            if bases is not None:
                bases[h] = float(w.base[i]) if np.isfinite(w.base[i]) else None
            if starts is not None:
                starts[h] = int(i) + offset
    return out


def quarantined(meta):
    return {q["date"] for q in meta.get("quarantine") or () if q.get("action") == "quarantine"}


def quote_notes(item, series, j):
    """Use this tape's two actual endpoints, including a cross's shared start."""
    hours = series.meta.get("_quote_hours")
    if not hours:
        return
    end = str(series.d[j])
    start = str(series.d[j-1]) if j and item["move"][0] is not None else None
    for pair, times in hours.items():
        if end in times:
            item.setdefault("oldQuote", {})[pair] = times[end]
        elif start in times:
            item.setdefault("oldStart", {})[pair] = times[start]


@lru_cache(maxsize=64)
def _bells(calendar, year):
    """Exchange closes, including half days. Some OTC series have only a date."""
    try:
        import exchange_calendars as xc
        cal = xc.get_calendar(calendar, start=f"{year}-01-01", end=f"{year}-12-31")
        return {d.date(): t.to_pydatetime() for d, t in cal.schedule["close"].items()}
    except Exception:  # noqa: BLE001 - an unknown calendar cannot cost the daily edition
        return {}


def close_time(item, day, calendar, group):
    """Publish a verified session cut only. An execution or a release can differ."""
    from datetime import datetime as instant

    sid, contract = item["id"], item.get("contract", "")
    root = sid[:-1] if sid in ("CLZ", "BZZ", "ZQZ") else sid
    end = None
    if group in ("FX", "FX crosses"):
        end = instant(day.year, day.month, day.day, 17, tzinfo=NY)
    elif sid.split("-")[0] in feeds.EUREX:
        end = instant(day.year, day.month, day.day, 17, 15, tzinfo=ZoneInfo("Europe/Berlin"))
    elif sid.startswith(("CRV_JP_GOV_", "JP2s", "JP5s", "JP10s")):
        end = instant(day.year, day.month, day.day, 15, tzinfo=ZoneInfo("Asia/Tokyo"))
    elif contract == "late trades":
        from technicals.sdr_calendars import CLOSE, ZONES
        zone = ZONES.get("USD" if sid == "USD5YSPREAD" else calendar)
        if zone:
            end = instant.combine(day, CLOSE, ZoneInfo(zone))
    elif root in WINDOWS and (sid in FUTURES or root != sid) and not contract.endswith(UNSETTLED):
        start, minutes = WINDOWS[root]
        end = instant.combine(day, start, NY) + timedelta(minutes=minutes)
    elif sid in INDICES or sid in FUNDS or sid in ("VIX", "INDIAVIX"):
        venue = dict(XJPX="XTKS", XNSE="XBOM", BVMF="BMF", MYR="XKLS", PHP="XPHS", THB="XBKK").get(calendar, calendar)
        if venue:
            end = _bells(venue, day.year).get(day)
            if sid == "VIX" and end:
                end += timedelta(minutes=15)
    if end:
        item["end"] = end.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def row(sid, group, name, series, calendar, asof, *, contract="", loose=False, doubt=(), older=None, other=None, basis="",
        captured=None):
    """One table row. doubt holds the dates on which another source disputes this market's close. older, other and basis
    are for its highs and lows: {name: a longer history}, the closes to look at instead, and what they are."""
    starts, bases = {}, {}
    got = measure(series, calendar, loose, excluded=set(doubt) | quarantined(series.meta), starts=starts, bases=bases)
    last = series.d[-1].astype(object)
    item = dict(id=sid, name=name, group=group, unit=series.label, last=str(last),
                behind=sessions_between(calendar, last, asof) if last < asof else 0,
                move=[None if got.get(h) is None else round(got[h][0], 3) for h in HORIZONS],
                sigma=[None if got.get(h) is None or got[h][1] is None else round(got[h][1], 2) for h in HORIZONS])
    quote_notes(item, series, series.n - 1)
    if contract:
        item["contract"] = contract
    used = {str(last), *(str(series.d[starts[h]]) for h in HORIZONS if h in starts)}
    if used & set(doubt):
        item["disputed"] = sorted(used & set(doubt))
    if found := extremes.mark(series, (older or {}).get(name), other, basis):
        item["extreme"] = found
    item.update(m34=[round(got[h][0], 3) if got[h] else None for h in EXTRA],
                s34=[round(got[h][1], 2) if got[h] and got[h][1] is not None else None for h in EXTRA],
                avg=[round(bases[h], 6) if bases.get(h) is not None else None for h in DAILY])
    close_time(item, last, calendar, group)
    if captured is not None:
        # Multiple candidates can share an id or name. Keep only a private reference
        # by object identity, so edition() also selects the exact winning tape.
        captured[id(item)] = series, calendar, loose, set(doubt)
    return item


def doubts(meta):
    """Dates on which History's second source disagrees with this close and nothing has settled which is right."""
    groups = ((meta.get("accuracy") or {}).get("verdicts") or {}).get("groups") or ()
    return {day for g in groups if g.get("verdict") == "UNRESOLVED" and g.get("check") in CLOSE_CHECKS
            and g.get("reason") not in CLEARED for day in g.get("dates") or ()}


def struck(name):
    """What the table says of a History rate that is not a close."""
    if name == "Hungary 5Y swap":
        return "11:00 fixing"
    if "swap" in name or name.endswith(" OIS"):
        return "median trade"       # History's, up to two sessions old: only when moves_swaps could not read the trades
    # The Bundesbank's yields. They stand in only until the day's futures settlement is out.
    return "midday fixing" if name.startswith("Germany ") else ""


def dollar_legs(pair):
    """{dollar pair: power} whose product is the cross."""
    def leg(currency, sign):
        return (currency + "USD", sign) if currency + "USD" in USD_PAIRS else ("USD" + currency, -sign)
    return dict((leg(pair[:3], 1), leg(pair[3:], -1)))


def basket(history, powers):
    """(meta, dates, closes, doubt) of a product of dollar pairs on the days all of them closed; None without them all."""
    if any(k not in history for k in powers):
        return None
    legs = [(dict(zip(history[k][1], history[k][2])), p) for k, p in powers.items()]
    days = sorted(set.intersection(*(set(x) for x, _ in legs)))
    # A nonpositive FX leg cannot be inverted or raised to a fractional basket weight.
    days = [d for d in days if all(x[d] > 0 for x, _ in legs)]
    calendar = "+".join(sorted({c for k in powers for c in (history[k][0].get("calendar") or "FX").split("+")}))
    held = [q for k in powers for q in history[k][0].get("quarantine") or () if q.get("action") == "quarantine"]
    return (dict(asset_class="FX", unit="price", calendar=calendar, quarantine=held), days,
            [math.prod(x[d] ** p for x, p in legs) for d in days], set().union(*(doubts(history[k][0]) for k in powers)))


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
            meta["quarantine"] = [q for leg in (short, long) for q in leg[0].get("quarantine") or ()
                                  if q.get("action") == "quarantine"]
            yield meta, f"{COUNTRY[c]} {a}s{b}s curve", days, closes, doubts(short[0]) | doubts(long[0])


# ---- outside History: dated futures contracts, adjusted funds, more credit spreads and volatility indices --------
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


def without_dividends(res):
    """Yahoo's adjusted closes, with a dividend it has listed but not yet taken out of the closes before the ex-date.

    On the evening of an ex-date the adjusted closes can still be the plain ones: BIZD's 0.377 dollars of 29 December
    2026 stood in Movers as a fall of 3.5%, 3.2 usual days, instead of 0.45%.
    """
    stamps, plain = res.get("timestamp", []), res["indicators"]["quote"][0]["close"]
    closes = list(res["indicators"]["adjclose"][0]["adjclose"])
    for event in ((res.get("events") or {}).get("dividends") or {}).values():
        on = next((i for i, t in enumerate(stamps) if t >= event["date"] and closes[i] and plain[i]), None)
        before = on and next((i for i in range(on - 1, -1, -1) if closes[i] and plain[i]), None)
        if before is None or not 0 < event["amount"] < plain[before]:
            continue
        due = 1 - event["amount"] / plain[before]
        done = closes[before] / plain[before] / (closes[on] / plain[on])
        if done > (1 + due) / 2:
            closes[:on] = [c and c * due for c in closes[:on]]
    return closes


def chart(mp, symbol, adjusted=False, span="1y"):
    path = f"/v8/finance/chart/{quote(symbol)}?range={span}&interval=1d&includePrePost=false&events=div"
    res = json.loads(mp.get("https://query1.finance.yahoo.com" + path, timeout=20, tries=1))["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    closes = without_dividends(res) if adjusted else q["close"]
    raw = [(t, None, None, None, c, v or 0) for t, c, v in zip(res.get("timestamp", []), closes, q["volume"])]
    return res["meta"], raw


def bars(mp, meta, raw, now, cal, ny_cut):
    """Completed sessions through the market pack's own rules: (dates, closes, volumes)."""
    dates, rows, _ = mp.session_bars(meta, raw, now, ny_cut=ny_cut, cal=cal)
    return dates, [r[4] for r in rows], [r[5] for r in rows]


def filled(mp, symbol, adjusted, now):
    """(dates, closes, volumes, loose) of a fund or an index. loose: count its windows in sessions, for a close is missing.

    Yahoo left 22 December 2026 blank for most US funds until the evening of the 23rd: no one-day move, and "five days"
    ran over six sessions (technology +9.9% instead of +6.7%). The market pack finds such a close elsewhere (fill_gaps).
    """
    meta, raw = chart(mp, symbol, adjusted)
    dates, rows, info = mp.session_bars(meta, raw, now, cal="US")
    book = {d: (r[4], r[5]) for d, r in zip(dates, rows)}
    left = list(info["gaps"])
    if left:
        plain, prices, _ = mp.session_bars(meta, chart(mp, symbol)[1], now, cal="US") if adjusted else (dates, rows, 0)
        found, prices, left, _ = mp.fill_gaps(symbol, plain, prices, left, meta, False)
        price = {d: r[4] for d, r in zip(found, prices)}
        for gap in sorted(set(info["gaps"]) - set(left)):
            sides = max(d for d in dates if d < gap), min(d for d in dates if d > gap)
            before, after = (book[d][0] / price[d] for d in sides)
            if math.isclose(before, after, rel_tol=1e-5):
                book[gap] = price[gap] * after, 0
            else:       # a dividend in between: which side of it the close is on is not known here
                left.append(gap)
    if adjusted and 10 <= len(book) < WARMUP:
        # A truncated one-year fund response can lack the 20d base. Only
        # prepend adjusted closes on the same basis, never replace a recent fill.
        try:
            past, prices, volumes = bars(mp, *chart(mp, symbol, True, "2y"), now, "US", False)
            earlier = dict(zip(past, zip(prices, volumes)))
            shared = sorted(book.keys() & earlier.keys())[-20:]
            if len(shared) >= 10 and all(math.isclose(book[d][0], earlier[d][0], rel_tol=1e-5) for d in shared):
                first = min(book)
                book.update({d: pair for d, pair in earlier.items() if d < first})
        except Exception:  # noqa: BLE001 - a failed extension must leave the current fund intact
            pass
    dates = sorted(book)
    return dates, [book[d][0] for d in dates], [book[d][1] for d in dates], bool(left)


def years(mp, symbol, now, days, closes):
    """Ten years of an index or of a fund's price, ending with these closes; these alone when they do not load."""
    days = np.array(days, dtype="datetime64[D]"), np.array(closes, dtype=float)
    try:
        d, c, _ = bars(mp, *chart(mp, symbol, span="10y"), now, "US", False)
        return extremes.continued(days, extremes.unbroken(np.array(d, dtype="datetime64[D]"), np.array(c, dtype=float)), True)
    except Exception as exc:  # noqa: BLE001 - its highs and lows then go back one year
        print(f"Moves: ten years of {symbol} did not load ({type(exc).__name__})")
        return days


UNSETTLED = ", last trade"      # said of a future when its settlement was not out for the edition
WINDOW = ", settlement window"  # and of one that has the price of that window instead (scripts/settlement.py)


def settlements(mp, symbols):
    """{contract: the last settlement its exchange has published}. Yahoo carries it as the previous close."""
    out = {}
    for i in range(0, len(symbols), 20):    # its limit
        url = "https://query1.finance.yahoo.com/v8/finance/spark?range=1d&interval=1h&symbols="
        try:
            got = json.loads(mp.get(url + quote(",".join(symbols[i:i + 20])), timeout=20))
        except Exception as exc:  # noqa: BLE001 - these contracts then end on their last trade
            print(f"Moves: {len(symbols[i:i + 20])} futures settlements did not load ({type(exc).__name__})")
            continue
        out |= {k: v["previousClose"] for k, v in got.items() if v and v.get("previousClose")}
    return out


def settled(mp, meta, raw, now, price):
    """bars() of a futures contract with the exchange's settlement as the last close, then UNSETTLED if it is not.

    Yahoo's older rows are settlements, but the newest one is a live quote. Until the 18:00 New York reopening it is the
    day's last trade, which for coffee comes an hour after the settlement. From then on it belongs to the next day and
    still carries the old date, next to the day's own row, which can be blank. On 22 December 2026 that made silver -1.4%
    instead of -2.3%. price: the contract's settlement (settlements), the day's own until the next one is struck.
    """
    local = lambda stamp: datetime.fromtimestamp(stamp, mp.NY)  # noqa: E731
    quoted, evening = meta.get("regularMarketTime") or 0, lambda stamp: local(stamp).hour >= 18
    dates, closes, volumes = bars(mp, dict(meta, regularMarketTime=None) if evening(quoted) else meta,
                                  [r for r in raw if not evening(r[0])], now, "US", True)
    day, here = mp.expected_session(now, None, ny_cut=True, cal="US"), local(now)
    trading = here.date() != day and here.weekday() < 5 and not mp.closed("US", here.date())
    if not dates or dates[-1] not in (day, mp.prev_weekday(day, "US")) or trading and here.hour >= 11:
        return dates, closes, volumes, ""
    n, reopening = len(dates) - (dates[-1] == day), datetime(day.year, day.month, day.day, 18, tzinfo=mp.NY).timestamp()
    # Yahoo first still shows the settlement of the day before, which this one can repeat. Two hours after the
    # reopening it has moved on.
    moved = quoted >= reopening and here.hour not in (18, 19) or not math.isclose(price or 0, closes[n - 1], rel_tol=1e-6)
    if price and moved:
        return dates[:n] + [day], closes[:n] + [price], (volumes + [0])[:n + 1], ""
    return dates, closes, volumes, UNSETTLED if dates[-1] == day else ""


def windowed(mp, contract, book, now):
    """What settled() returned, with the price of the day's settlement window when the settlement is not out.

    That can be the state of a whole weekend: on a Friday nothing reopens in the evening.
    """
    dates, closes, volumes, said = book
    day = mp.expected_session(now, None, ny_cut=True, cal="US")
    if not dates or dates[-1] == day and not said or dates[-1] not in (day, mp.prev_weekday(day, "US")):
        return book
    try:
        price, traded = at_settlement(contract, day, lambda url: mp.get(url, timeout=20),
                                      closes[-1] if dates[-1] == day else None)
    except Exception:  # noqa: BLE001 - no such window, or no bars of a minute: the row stands
        return book
    n = len(dates) - (dates[-1] == day)
    return dates[:n] + [day], closes[:n] + [price], (volumes + [0])[:n + 1], WINDOW if traded else UNSETTLED


def pick(books):
    """The contract with the most volume over its last five sessions, among those as current as the newest one."""
    books = {k: v for k, v in books.items() if len(v[0]) >= 22}
    if not books:
        return None
    newest = max(v[0][-1] for v in books.values())
    fresh = {k: v for k, v in books.items() if v[0][-1] == newest}
    return max(fresh, key=lambda k: sum(fresh[k][2][-5:]))


def single(asof, sid, group, name, meta, d, c, calendar, contract="", doubt=(), loose=False, **history):
    """[row] of a market read for this page alone, or [] with less than a month of closes."""
    s = core.Series(dict(meta, id=sid), d, c)
    return [row(sid, group, name, s, calendar, asof, contract=contract, doubt=doubt, loose=loose, **history)] if s.n >= 22 else []


def outside_rows(asof, now=None, mp=None, official=None, renew=feeds.renew, sgx=feeds.sgx, older=None, captured=None):
    """(rows, names of what did not load, what the next run needs from this one). older: long histories by name."""
    if mp is None:
        from scripts.marketpack import marketpack as mp
    official = feeds.OFFICIAL if official is None else official
    now = now or datetime.now(timezone.utc).timestamp()
    today = datetime.fromtimestamp(now, timezone.utc).date()
    start = today - timedelta(days=365)    # 166 sessions plus closures and missing days
    older = older or {}
    kept, made = {}, partial(single, asof, older=older, captured=captured)
    december = [f"{root}Z{(today.year + 1) % 100:02d}.NYM" for root in FAR]
    december += [f"ZQZ{year % 100:02d}.CBT" for year in (feeds.policy_year(today), today.year)]
    settles = settlements(mp, [s for root in FUTURES if root not in SGX for s in listed(root, today)] + december)

    def load(symbol, read=None):
        for wait in (0, 2, 5):
            time.sleep(wait)
            try:
                return read() if read else settled(mp, *chart(mp, symbol), now, settles.get(symbol))
            except HTTPError as exc:
                if exc.code == 404:  # a delivery month Yahoo does not list
                    return None
            except Exception:  # noqa: BLE001 - the caller reports the market as missing
                pass
        return None

    def future(root):
        read = (lambda s: sgx(s.split(".")[0])) if root in SGX else load
        books = {s: b for s in listed(root, today) if (b := read(s))}
        best = pick(books)
        got = best and (books[best] if root in SGX else windowed(mp, best, books[best], now))
        front = older.get(extremes.FRONTS.get(root))
        # The private books let Selected date repeat the volume decision at each cut.
        if got:
            books[best] = got
        return got and made(root, "Commodities", FUTURES[root][2], dict(asset_class="Commodities", unit="price", _books=books),
                            *got[:2], SGX.get(root, "XCME"), best.split(".")[0] + "".join(got[3:]),
                            other=front, basis="front month" if front else ONE)

    def far(root):
        symbol = f"{root}Z{(today.year + 1) % 100:02d}"
        got = load(symbol + ".NYM")
        got = got and windowed(mp, symbol + ".NYM", got, now)
        return got and made(root + "Z", "Commodities", f"{FUTURES[root][2]}, December {today.year + 1}",
                            dict(asset_class="Commodities", unit="price"), *got[:2], "XCME", symbol + got[3], basis=ONE)

    def policy(root):
        for year in (feeds.policy_year(today), today.year):     # Yahoo lists fourteen months ahead
            symbol = f"{root}Z{year % 100:02d}"
            if got := load(symbol + ".CBT"):
                got = windowed(mp, symbol + ".CBT", got, now)
                return made(root + "Z", "Rates", f"US fed funds, December {year}", feeds.BP, got[0],
                            [-100 * x for x in got[1]], "XCME", symbol + got[3], basis=ONE)

    def fund(symbol):
        got = load(symbol, lambda: filled(mp, symbol, True, now))
        price = got and load(symbol, lambda: filled(mp, symbol, False, now))
        return got and made(symbol, *FUNDS[symbol], dict(asset_class=FUNDS[symbol][0], unit="price"), *got[:2], "XNYS",
                            loose=got[3], other=years(mp, symbol, now, *price[:2]) if price else None,
                            basis="price" if price else "")

    def vol(symbol):
        got = load("^" + symbol, lambda: filled(mp, "^" + symbol, False, now))
        return got and made(symbol, "Vol", MORE_VOLS[symbol], dict(asset_class="Vol", unit="vol_pt"), *got[:2], "XNYS",
                            loose=got[3], other=got and years(mp, "^" + symbol, now, *got[:2]))

    def spread(sid):
        got = mp.fred_series(sid, (start - timedelta(days=1100)).isoformat())     # it serves three years
        return made(sid, "Credit", MORE_OAS[sid], dict(asset_class="Rates", unit="%"), *zip(*got), "XSIF")

    def bank(name):
        return [r for x in official[name](start) for r in made(*x)]

    def bonds(_):
        kept.update(feeds.last_kept())
        renew(kept)                 # adds to it in place, so a failure here still keeps what was there
        kept["older"] = {x[2]: extremes.ladder(*older[x[2]]) for x in feeds.kept_rows(kept, today) if x[2] in older}
        return [r for x in feeds.kept_rows(kept, today) for r in made(*x, basis=ONE if ", December " in x[2] else "")]

    def safe(job):
        try:
            return job[0](job[1])
        except Exception as exc:  # noqa: BLE001 - reported as missing
            print(f"Moves: {job[2]} did not load ({type(exc).__name__})")
            return None

    jobs = [(bonds, "", "Euro area futures, Korea, Australia, New Zealand and Switzerland"),
            (policy, "ZQ", "US fed funds"), *((bank, k, k) for k in official),
            *((future, k, v[2]) for k, v in FUTURES.items()), *((far, k, f"{FUTURES[k][2]}, next December") for k in FAR),
            *((fund, k, v[1]) for k, v in FUNDS.items()),
            *((spread, k, v) for k, v in MORE_OAS.items()), *((vol, k, v) for k, v in MORE_VOLS.items())]
    with ThreadPoolExecutor(6) as pool:
        got = list(pool.map(safe, jobs))
    return [r for rows in got if rows for r in rows], [j[2] for j, rows in zip(jobs, got) if not rows], kept


# ---- build ------------------------------------------------------------------------------------------------------
def edition(items, missing, asof):
    """The published table, from every row that was read."""
    # One row per market: the official curve and the benchmark can both exist. A row that can be ranked beats one that
    # cannot, then the newer close up to the edition's own day, then the source read for this page: a settlement of
    # that day rather than a midday fixing of that day or the next.
    best = {}
    for x in items:
        filled = sum(v is not None for v in x["sigma"])
        key, rank = (x["group"], x["name"]), (filled > 0, min(x["last"], asof), filled)
        if key not in best or rank >= best[key][0]:
            best[key] = rank, x
    items = [x for _, x in best.values()]
    # A thin history or a peg still has a move, even if no horizon has a usable scale.
    short = [x for x in items if all(v is None for v in x["move"])]
    late = [x for x in items if x not in short and x["behind"] > MAX_BEHIND]
    ranked = [x for x in items if x not in short and x not in late]
    if len(ranked) < 100:
        raise ValueError(f"Only {len(ranked)} markets measured")
    brief = lambda x: dict(name=x["name"], group=x["group"], last=x["last"])  # noqa: E731
    return dict(version=1, asof=asof, built_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                horizons=list(HORIZONS), base=[BASE[h] for h in HORIZONS], count=len(ranked),
                rows=sorted(ranked, key=lambda x: (x["group"], x["name"])),
                late=[brief(x) for x in late], short=[brief(x) for x in short],
                missing=[x for x in missing if not any(r["name"] == x for r in ranked)])


def long_histories(history):
    """{name: (days, values)} of every market here that History has, before anything newer takes its place, and of the
    front months by History's id."""
    found = [(name, history[sid]) for sid, (_, name) in universe().items() if sid in history]
    found += [(sid, history[sid]) for sid in extremes.FRONTS.values() if sid in history]
    found += [(name, (meta, d, c)) for meta, name, d, c, _ in slopes(history)]
    lines = [(name, core.Series(*x)) for name, x in found if len(x[1])]
    return extremes.longest([(name, *extremes.line(s)) for name, s in lines if s.n])


def build(index, rows, extra=None, swaps=moves_swaps.replace, *, archive=None):
    """(moves.json, what the next run needs from this one)."""
    asof = date.fromisoformat(index["asof"])
    hours = old_hours(index)
    history = {m["id"]: (m, d, c) for m, d, c in rows}
    older = long_histories(history)
    captured = {} if archive is not None else None
    if archive is not None:
        # Preserve original History ids, dates and quality findings before swap / SET replacements.
        archive.update(history=history.copy(), older=older, captured=captured)
    try:
        swaps(history, universe())
    except Exception as exc:  # noqa: BLE001 - History's own medians then stand, and the rows say so
        print(f"Moves: the swap trades did not load ({type(exc).__name__})")
    if "SET" in history:
        try:
            feeds.bangkok(history)
        except Exception as exc:  # noqa: BLE001 - the row then waits until History has collected enough closes
            print(f"Moves: the SET's earlier days did not load ({type(exc).__name__})")
    items = []

    def add(meta, group, name, d, c, doubt, legs=()):
        quotes = {pair: hours[pair] for pair in legs if hours.get(pair)}
        s = core.Series(dict(meta, _quote_hours=quotes) if quotes else meta, d, c)
        if s.n >= 2:
            items.append(row(meta["id"], group, name, s, meta.get("calendar", ""), asof,
                             contract=meta.get("struck") or struck(name), loose=meta.get("cadence") == "print", doubt=doubt,
                             older=older, captured=captured))

    for sid, (group, name) in universe().items():
        powers = DXY if sid == "DXY" else dollar_legs(sid) if group == "FX crosses" else None
        built = basket(history, powers) if powers else None
        if built:
            meta, d, c, doubt = built
            add(dict(meta, id=sid), group, name, d, c, doubt, powers)
        elif sid in history:
            m, d, c = history[sid]
            add(m, group, name, d, c, doubts(m), (sid,) if sid in USD_PAIRS else ())
    for meta, name, d, c, doubt in slopes(history):
        add(meta, "Rates", name, d, c, doubt)
    more, missing, kept = extra(asof) if extra else outside_rows(asof, older=older, captured=captured)
    items.extend(more)
    return edition(items, missing, index["asof"]), kept


def check_price_free(value):
    """Guard derived fields before encoding, including compressed supplements."""
    if isinstance(value, dict):
        if {"open", "high", "low", "close", "level", "price", "prices", "closes", "volume", "ohlc", "c"} & value.keys():
            raise ValueError("Private market fields in public Movers output")
        for part in value.values():
            check_price_free(part)
    elif isinstance(value, (list, tuple)):
        for part in value:
            if isinstance(part, (dict, list, tuple)):
                check_price_free(part)


def save(out: Path, doc, kept):
    check_price_free(doc)
    out.mkdir(parents=True, exist_ok=True)
    for name, body in (("moves.json", doc), ("moves_kept.json", kept)):
        (out / name).write_text(json.dumps(body, separators=(",", ":"), allow_nan=False))


def scan_totals(scan):
    """Per-market contributions let a late edition remove both the look and its chance estimate."""
    scan["checked"] = sum(n for n, _ in scan["coverage"].values())
    scan["looks"] = 2 * scan["checked"]
    scan["chance"] = round(sum(expected for _, expected in scan["coverage"].values()), 4)


def _drop_scan(out):
    try:
        (out / "moves_scan.json").unlink(missing_ok=True)
    except OSError:
        # The reader also rejects a mismatch in either edition stamp.
        print("Movers scan could not be removed")


def write(index, rows, out: Path, extra=None, swaps=moves_swaps.replace, *, rolls=None):
    archive = {}
    doc, kept = build(index, rows, extra, swaps, archive=archive)
    save(out, doc, kept)
    # An optional supplement. Never replace a fresh edition with keep_last if it fails.
    try:
        from . import moves_history

        for sid, dates in (rolls or {}).items():
            if sid in archive["history"]:
                m, d, c = archive["history"][sid]
                archive["history"][sid] = dict(m, _rolls=dates), d, c
        lines = moves_history.publish(out, doc["rows"], **archive, stamp=doc, read=feeds.fetch if extra is None else None)
    except Exception as exc:  # noqa: BLE001 - no upstream text or observations in public logs
        print(f"Movers history unavailable ({type(exc).__name__})")
        lines = None
    try:
        if lines:
            moves_history.publish_scan(out, doc, lines, archive["captured"])
        else:
            _drop_scan(out)
    except Exception as exc:  # noqa: BLE001 - independently optional, even after a successful history build
        _drop_scan(out)
        print(f"Movers scan unavailable ({type(exc).__name__})")
    try:
        from . import moves_dates

        moves_dates.publish(out, doc, lines, archive["captured"])
    except Exception as exc:  # noqa: BLE001 - even a malformed tape cannot cost the other publications
        print(f"Movers dates unavailable ({type(exc).__name__})")
    from . import moves_closes
    moves_closes.send("daily", out, doc, archive["captured"])
    return doc


def keep_last(out: Path):
    """After a failed build, publish the previous edition again: the table then calls itself stale."""
    out.mkdir(parents=True, exist_ok=True)
    _drop_scan(out)
    for name in ("moves.json", "moves_kept.json"):
        (out / name).write_bytes(feeds.fetch(feeds.PUBLISHED + name))
