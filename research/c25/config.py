"""C25 frozen universe, clock conventions, modelled charges and family."""
from __future__ import annotations

from pathlib import Path
import os
import sys

OUT = Path(__file__).resolve().parent
REPO = OUT.parents[1]
sys.path.insert(0, str(REPO))
CACHE = Path(os.environ.get("C25_CACHE", "/workspace/scratch/c25")).resolve()
if CACHE.is_relative_to(REPO):
    raise ValueError("Raw public inputs and intermediate data must stay outside the repository")

ASOF = "2026-12-25"  # last possible completed sessions at the Dec 26 UTC extraction
START = "2000-01-01"
SPLIT = "2019-01-01"
NY = "America/New_York"
DATE_LO, DATE_HI = 2000, 2026
PERIODS = ("all", "2000-18", "2019-26")
ENTRIES = ("close", "open")
DIR_H = (1, 2, 5, 10)
VOL_H = (5, 10, 21)
SEED = 251226
DRAWS = 2_000
FDR = 0.10
G10 = "EUR JPY GBP CHF AUD NZD CAD SEK NOK".split()
MANAGED = "CNH INR IDR MYR SGD TWD KRW PHP THB".split()
FREE = G10 + "BRL MXN ZAR".split()
FX = FREE + MANAGED
RATES = "US2 US5 US10 US30 DE2 DE10 UK10 JP10 AU10".split()
DELAYED = {"US2", "DE2", "DE10", "UK10", "JP10", "AU10"}
EQUITY = ("SPX NDX RUT SX5E DAX FTSE N225 TOPIX KOSPI TAIEX HSI HSCEI CSI300 "
          "NIFTY STI ASX200 JCI BOVESPA").split()
ENERGY = "BRENT WTI NG TTF".split()
METAL = "GOLD SILVER COPPER".split()
FUTURES = ENERGY + ["COPPER"]
CORE = FX + RATES + EQUITY + ENERGY + METAL + ["VIX"]
EXTRA = "DJI SOX TSX CAC SMI IBEX SENSEX SHCOMP MXX KOSDAQ AEX".split()
UNIVERSE = CORE + EXTRA
CLASSES = {"FX": FX, "Rates": RATES, "Equity": EQUITY + EXTRA,
           "Energy": ENERGY, "Metals": METAL, "Volatility": ["VIX"]}
CLASS = {m: k for k, markets in CLASSES.items() for m in markets}
BASE_USD = set(FX) - {"EUR", "GBP", "AUD", "NZD"}
TICKER = {m: ("USD" + m if m in BASE_USD else m + "USD") for m in FX}
TICKER.update({m: m for m in UNIVERSE if m not in FX})

# The first exchange calendar is also the official session-month proxy.
# Explicit fallback clock is local. Exchange short closes override the clock.
CASH = {
    "SPX": ("^GSPC", "XNYS", NY, "16:00"),
    "NDX": ("^NDX", "XNYS", NY, "16:00"),
    "RUT": ("^RUT", "XNYS", NY, "16:00"),
    "SX5E": ("^STOXX50E", "XETR", "Europe/Berlin", "17:30"),
    "DAX": ("^GDAXI", "XETR", "Europe/Berlin", "17:30"),
    "FTSE": ("^FTSE", "XLON", "Europe/London", "16:30"),
    "N225": ("^N225", "XTKS", "Asia/Tokyo", "15:30"),
    "TOPIX": ("TOPIX", "XTKS", "Asia/Tokyo", "15:30"),
    "KOSPI": ("^KS11", "XKRX", "Asia/Seoul", "15:30"),
    "TAIEX": ("^TWII", "XTAI", "Asia/Taipei", "13:30"),
    "HSI": ("^HSI", "XHKG", "Asia/Hong_Kong", "16:00"),
    "HSCEI": ("^HSCE", "XHKG", "Asia/Hong_Kong", "16:00"),
    "CSI300": ("000300", "XSHG", "Asia/Shanghai", "15:00"),
    "NIFTY": ("^NSEI", "XBOM", "Asia/Kolkata", "15:30"),
    "STI": ("^STI", "XSES", "Asia/Singapore", "17:00"),
    "ASX200": ("^AXJO", "XASX", "Australia/Sydney", "16:00"),
    "JCI": ("^JKSE", "XIDX", "Asia/Jakarta", "16:00"),
    "BOVESPA": ("^BVSP", "BVMF", "America/Sao_Paulo", "17:00"),
    "VIX": ("^VIX", "XNYS", NY, "16:15"),
    "DJI": ("^DJI", "XNYS", NY, "16:00"),
    "SOX": ("^SOX", "XNYS", NY, "16:00"),
    "TSX": ("^GSPTSE", "XTSE", "America/Toronto", "16:00"),
    "CAC": ("^FCHI", "XPAR", "Europe/Paris", "17:30"),
    "SMI": ("^SSMI", "XSWX", "Europe/Zurich", "17:30"),
    "IBEX": ("^IBEX", "XMAD", "Europe/Madrid", "17:30"),
    "SENSEX": ("^BSESN", "XBOM", "Asia/Kolkata", "15:30"),
    "SHCOMP": ("000001.SS", "XSHG", "Asia/Shanghai", "15:00"),
    "MXX": ("^MXX", "XMEX", "America/Mexico_City", "15:00"),
    "KOSDAQ": ("^KQ11", "XKRX", "Asia/Seoul", "15:30"),
    "AEX": ("^AEX", "XAMS", "Europe/Amsterdam", "17:30"),
}
VENUES = {k: v[1] for k, v in CASH.items()} | {
    "US2": "XNYS", "US5": "XNYS", "US10": "XNYS", "US30": "XNYS",
    "DE2": "XETR", "DE10": "XETR", "UK10": "XLON", "JP10": "XTKS", "AU10": "XASX",
    "GOLD": "XNYS", "SILVER": "XNYS", "BRENT": "XNYS", "WTI": "XNYS",
    "COPPER": "XNYS", "NG": "XNYS", "TTF": "XLON",
}
IV = {
    "SPX": "VIX", "NDX": "VXN", "RUT": "RVX", "WTI": "OVX", "GOLD": "GVZ",
    "SILVER": "VXSLV", "EUR": "EVZ", "BOVESPA": "VXEWZ", "DJI": "VXD",
    "US2": "MOVE", "US5": "MOVE", "US10": "MOVE", "US30": "MOVE",
}
IV_BUFFER = {"VIX": 1., "VXN": 1., "RVX": 1., "VXD": 1., "OVX": 2., "GVZ": 1.,
             "VXSLV": 2., "EVZ": .5, "VXEWZ": 2., "MOVE": 5.}


def scale_floor(m):
    """bp of prior close, except absolute yield bp and VIX index points."""
    if m in RATES:
        return .50
    if m == "VIX":
        return .05
    if m in MANAGED:
        return 10.
    return 3. if m in FX else 5.


def cost_spec(m):
    """A33 twice the cash estimate, with a stressed range budget and native floors."""
    from technicals.costs import price_costs
    fixed = 2 * price_costs().get(TICKER[m], 0.)
    if m in RATES:
        fixed = .25 if m.startswith("US") else .5  # yield bp
    if m == "VIX":
        fixed = .2
    # Rate constants are scenarios. No conversion from a particular bond's DV01.
    multiple = .04 if m in G10 + METAL else .06
    return fixed, multiple


def source_group(m):
    if m in RATES:
        return "A33 fallback plus yield-bp scenario"
    if m == "VIX":
        return "A33 fallback plus index-point scenario"
    return ("A33 doubled and stressed range" if cost_spec(m)[0] else
            "A33 range proxy, stress budget")


def tier(m, quality):
    if m in EXTRA:
        return "extra"
    if m in DELAYED:
        return "fixing"
    if m in FX and quality != "ny17":
        return "proxy"
    return "core"
