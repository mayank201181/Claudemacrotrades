"""Fixed C24 definitions. The public response cache must live outside Git."""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]
WORK = Path(os.environ.get("C24_WORK", "/workspace/scratch/c24")).resolve()
if WORK.is_relative_to(REPO):
    raise ValueError("Keep inputs outside the checkout")
WORK.mkdir(exist_ok=True, parents=True)
TABLES = ROOT / "tables"
START = pd.Timestamp("2000-01-03")
END = pd.Timestamp("2026-12-24")
LAST = pd.Timestamp("2026-12-24 22:00:00")
BREAK = 2019
HORIZONS = (1, 3, 5)
SEED, DRAWS, FDR = 20261226, 2000, .10
PERIODS = ("all", "early", "late")
CLASSES = ("FX", "rates", "equity", "commodity", "vol")
UNIVERSE = {
    "FX": "EURUSD USDJPY GBPUSD USDCHF AUDUSD NZDUSD USDCAD USDSEK USDNOK USDCNH USDKRW USDINR USDIDR USDTHB USDSGD USDTWD USDMYR USDPHP USDBRL USDMXN USDZAR",
    "rates": "US2Y US5Y US10Y US30Y DE2Y DE10Y GB10Y JP10Y AU10Y",
    "equity": "SPX NDX RUT SX5E DAX FTSE N225 TOPIX KOSPI TAIEX HSI HSCEI CSI300 NIFTY STI ASX200 JCI IBOV",
    "commodity": "BRENT WTI NATGAS TTF GOLD SILVER COPPER",
    "vol": "VIX",
}
CLASS = {m: c for c, market_list in UNIVERSE.items() for m in market_list.split()}
MARKETS = tuple(CLASS)
ASIA_FX = set("USDKRW USDINR USDIDR USDTHB USDSGD USDTWD USDMYR USDPHP".split())
ASIA = ASIA_FX | {"USDCNH", "USDJPY"}
US_EQUITY = {"SPX", "NDX", "RUT", "VIX"}
US_RATES = {"US2Y", "US5Y", "US10Y", "US30Y"}
MAJORS = set("EURUSD USDJPY GBPUSD USDCHF AUDUSD NZDUSD USDCAD USDSEK USDNOK".split())
# Move and cost units are bp of price, or bp of yield. These are budgets.
COST = {
    **dict.fromkeys(MAJORS, 4.), "USDNOK": 6., "USDSEK": 6.,
    "USDCNH": 6., "USDKRW": 10., "USDINR": 10., "USDIDR": 20.,
    "USDTHB": 12., "USDSGD": 5., "USDTWD": 10., "USDMYR": 15.,
    "USDPHP": 15., "USDBRL": 15., "USDMXN": 8., "USDZAR": 12.,
    "US2Y": .75, "US5Y": .6, "US10Y": .5, "US30Y": .6, "DE2Y": .8,
    "DE10Y": .6, "GB10Y": .8, "JP10Y": .8, "AU10Y": 1.,
    "SPX": 2., "NDX": 3., "RUT": 5., "SX5E": 4., "DAX": 4., "FTSE": 5.,
    "N225": 5., "TOPIX": 6., "KOSPI": 6., "TAIEX": 8., "HSI": 8.,
    "HSCEI": 9., "CSI300": 10., "NIFTY": 10., "STI": 10., "ASX200": 6.,
    "JCI": 15., "IBOV": 12., "BRENT": 10., "WTI": 10., "NATGAS": 20.,
    "TTF": 25., "GOLD": 5., "SILVER": 10., "COPPER": 8., "VIX": 75.,
    "SOX": 5.,
}
FLOOR = {k: (0.5 if v == "rates" else 5. if k in ASIA_FX | {"USDCNH"}
             else 1. if v == "FX" else 2.) for k, v in CLASS.items()} | {"SOX": 2.}
CONTRACTS = set(UNIVERSE["commodity"].split())
SCHEDULE = ("payrolls", "us_cpi", "fed", "ecb", "boj", "boe", "rba", "lpr",
            "local_cpi", "local_cb", "opec", "eia_gas", "own_event", "us_event")
FLOWS = ("month_end", "quarter_end", "option_month", "option_quarter", "futures_roll",
         "msci", "auction10", "auction30", "post_holiday", "golden_jp", "golden_cn",
         "lunar_new_year", "year_end", "local_expiry", "local_quarterly", "pre_roll")
TIMED = SCHEDULE + FLOWS
QUIET = ("tight_range", "inside_week", "rv_low")
OWN = ("big1", "big3", "big5", "rv_high")
STRETCH = ("extreme52", "z21_move", "cot_low", "cot_high", "cot_tail")
LINKS = {
    "us2y_big": ("US2Y", set(UNIVERSE["FX"].split())),
    "us10y_big": ("US10Y", set(UNIVERSE["FX"].split())),
    "sox_big": ("SOX", {"KOSPI", "TAIEX"}),
    "brent_big": ("BRENT", {"USDINR", "USDNOK"}),
    "copper_big": ("COPPER", {"AUDUSD"}),
    "cnh_big": ("USDCNH", ASIA_FX | {"USDJPY"}),
}
NEIGHBOURS = tuple(LINKS) + ("us_rates_big",)
SIGNALS = TIMED + QUIET + OWN + STRETCH + NEIGHBOURS
BLOCKS = (OWN, SCHEDULE, FLOWS, QUIET, STRETCH, NEIGHBOURS)
NAMES = ("own_vol", "schedule", "flows", "quiet", "stretched", "neighbours")
ITEM = {f: i for i, group in enumerate(
    [SCHEDULE, FLOWS, QUIET, OWN, STRETCH, NEIGHBOURS, ("iv_high", "iv_rich")], 1)
        for f in group}
ITEM["own_vs_us"] = 1
ASOF_FX = {"USDINR", "USDIDR", "USDMYR", "USDPHP"}
# Reference list only. No rankings or parameter choices use the later sample.
WATCH = {
    "local_cpi": "GB10Y DE10Y USDJPY AUDUSD USDCNH USDINR",
    "local_cb": "GB10Y DE10Y USDJPY AUDUSD USDCNH USDINR",
    "own_event": "GB10Y DE10Y USDJPY AUDUSD USDCNH USDINR",
    "us_event": "US2Y US10Y EURUSD USDJPY SPX GOLD",
    "month_end": "EURUSD USDJPY GBPUSD US10Y SPX NDX",
    "quarter_end": "EURUSD USDJPY GBPUSD US10Y SPX NDX",
    "year_end": "EURUSD USDJPY GBPUSD US10Y SPX NDX",
    "post_holiday": "USDJPY N225 USDCNH HSI KOSPI TAIEX",
    "local_expiry": "DAX KOSPI N225 TAIEX HSI NIFTY",
    "local_quarterly": "DAX KOSPI N225 TAIEX HSI NIFTY",
    "pre_roll": "WTI BRENT NATGAS GOLD SPX NDX EURUSD US10Y",
    "payrolls": "US2Y US5Y US10Y US30Y EURUSD USDJPY AUDUSD SPX NDX GOLD",
    "us_cpi": "US2Y US5Y US10Y US30Y EURUSD USDJPY GBPUSD SPX NDX GOLD",
    "fed": "US2Y US5Y US10Y US30Y EURUSD USDJPY AUDUSD USDCNH SPX NDX RUT VIX GOLD",
    "ecb": "EURUSD USDCHF DE2Y DE10Y DAX SX5E FTSE US10Y",
    "boe": "GBPUSD GB10Y FTSE EURUSD DE10Y",
    "boj": "USDJPY JP10Y N225 TOPIX US10Y AUDUSD",
    "rba": "AUDUSD NZDUSD AU10Y ASX200", "lpr": "USDCNH CSI300 HSCEI HSI AUDUSD COPPER",
    "opec": "BRENT WTI USDNOK USDCAD USDINR", "eia_gas": "NATGAS TTF WTI",
    "option_month": "SPX NDX RUT VIX DAX N225 KOSPI", "option_quarter": "SPX NDX RUT VIX DAX N225 KOSPI",
    "msci": "KOSPI TAIEX HSI NIFTY CSI300 IBOV USDKRW USDTWD USDINR",
    "futures_roll": "WTI BRENT NATGAS GOLD SPX NDX EURUSD US10Y",
    "auction10": "US10Y US5Y US30Y USDJPY SPX", "auction30": "US30Y US10Y US5Y USDJPY SPX",
    "golden_jp": "USDJPY N225 TOPIX JP10Y", "golden_cn": "USDCNH AUDUSD COPPER HSI CSI300",
    "lunar_new_year": "USDCNH USDKRW USDTWD HSI KOSPI TAIEX CSI300 COPPER",
}
COST_REFS = {
    "FX": "https://www.bis.org/publ/work93.htm",
    "rates": "https://www.federalreserve.gov/econres/notes/feds-notes/what-do-quoted-spreads-tell-us-about-machine-trading-market-stress-march-2020-20200925.html",
    "other": "https://github.com/pst-group/pysystemtrade/blob/bbf5cf823e16be1cca27493a94099eb8cf33f6e7/data/futures/csvconfig/spreadcosts.csv",
}


def costs():
    return pd.DataFrame([dict(market=m, asset_class=c, floor=FLOOR[m], round_trip=COST[m],
                              units="yield bp" if c == "rates" else "bp of price",
                              option_extra_fraction_of_premium=.10,
                              basis="Conservative scenario, not an observed spread",
                              source_context=COST_REFS.get(c, COST_REFS["other"]))
                         for m, c in CLASS.items()])


def save(frame, name, *, location=TABLES):
    location.mkdir(parents=True, exist_ok=True)
    frame.to_csv(location / name, index=False, float_format="%.9g", date_format="%Y-%m-%d",
                 compression={"method": "gzip", "mtime": 0} if name.endswith(".gz") else None)


def era(frame, period):
    year = frame.year.to_numpy()
    return (year < BREAK if period == "early" else year >= BREAK if period == "late"
            else np.ones(len(frame), dtype=bool))


def tagged(base, h):
    return f"{base}_{h}" if base in TIMED or base == "own_vs_us" else base
