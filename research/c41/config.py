"""Fixed clocks, hypotheses and immutable upstream inputs for C41."""
import os
from pathlib import Path
from hashlib import sha256
import subprocess
from io import BytesIO
import json

import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
CACHE = Path(os.environ.get("C41_CACHE", REPO.parent / "scratch/c41")).resolve()
if CACHE.is_relative_to(REPO):
    raise ValueError("Keep public source bodies and all price data outside Git")
SOURCES = CACHE / "sources"
MARKET = CACHE / "market"
AUDIT = MARKET / "public/research/c24"
NY = "America/New_York"
END = pd.Timestamp("2026-12-24")
ASOF = pd.Timestamp("2026-12-24T22:00:00Z")
START = pd.Timestamp("2007-01-01")  # first historical survey archive
BREAK = pd.Timestamp("2019-01-01")
DAYS = pd.bdate_range(START, END)
SEED = 411227
DRAWS = 2000
HS = (1, 2, 5, 10)
ERAS = ("all", "early", "late")
PINS = {
    "base": "9f754c6833c9bcc7757b4d2305b2474f30efedec",
    "inputs": "7347b50e9ea982b251341c058608c93cbc1b2d0a",
    "c03": "9d8052a742960f610468e3fbab950ae261984177",
    "c18": "5ebdd803ee0c5f39d6aea6764f5180e471320acc",
    "c19": "eba8be1011363e3f2a1e04b293cc72281d870445",
    "c21": "7c2d526b037382f7bd6031206dfe3449eb6b4f6c",
    "c22": "b32e0f9553681425e390b85c2cd81a9651061b64",
    "c23": "b4c4555ac7683de6496729f564091696234231bc",
    "c24": "9565b1ed99593c02856414964d0bfcf63778697b",
    "c28": "094c4b9e114c2d076da24462e370964c656d7b98",
    "c33": "b10de2c4b4a95db5ecc7ab7349a35f8b288a5fba",
}
WEB = "https://github.com/mayank201181/Claudemacrotrades/blob/"
TASK = "astra_tasks/C41_after_us_data_what_is_left_2026-12-27.md"
HASH = "804664af00483020d16b4f53d63047851b908475da53579400a3be8fcefdd9b2"
CLASSES = {
    "FX": "USDJPY EURUSD GBPUSD USDCHF AUDUSD USDCAD USDKRW USDSGD NZDUSD USDSEK USDNOK USDCNH USDINR USDIDR USDTHB USDTWD USDMYR USDPHP USDBRL USDMXN USDZAR",
    "rates": "US2Y US5Y US10Y US30Y DE2Y DE10Y GB10Y JP10Y AU10Y",
    "equity": "SPX NDX RUT SX5E DAX FTSE N225 TOPIX KOSPI TAIEX HSI HSCEI CSI300 NIFTY STI ASX200 JCI IBOV",
    "energy": "BRENT WTI NATGAS TTF",
    "metals": "GOLD SILVER COPPER",
    "volatility": "VIX",
}
CLASS = {m: a for a, names in CLASSES.items() for m in names.split()}
FOCUS = "USDJPY EURUSD GBPUSD USDCHF AUDUSD USDCAD USDKRW USDSGD US2Y US5Y US10Y GOLD SPX NDX".split()
MINUTES = "USDJPY EURUSD GBPUSD USDCHF AUDUSD USDCAD USDSGD".split()
CUTS = {"NFP": 50., "CPI": .1, "PCE": .1, "RETAIL": .3, "ISM_M": 1., "ISM_S": 1., "AHE": .1}
LABEL = {"NFP": "Nonfarm payrolls", "CPI": "Core CPI", "PCE": "Core PCE", "RETAIL": "Retail sales",
         "ISM_M": "Manufacturing ISM", "ISM_S": "Services ISM", "AHE": "Average hourly earnings"}
SIDES = [k + "_" + side for k in CUTS for side in ("above", "below")]
CLOCKS = ("08:30", "10:00")
SCHEDULE = {"ISM_M": "01-05", "ISM_S": "01-07", "NFP": "01-08", "AHE": "01-08",
            "CPI": "01-13", "RETAIL": "01-15"}
FF = {"NFP": "Non-Farm Employment Change", "CPI": "Core CPI m/m",
      "PCE": "Core PCE Price Index m/m", "RETAIL": "Retail Sales m/m",
      "ISM_M": "ISM Manufacturing PMI", "ISM_S": "ISM Services PMI",
      "AHE": "Average Hourly Earnings m/m", "U3": "Unemployment Rate"}
TV = FF | {"NFP": "Non Farm Payrolls", "CPI": "Core Inflation Rate MoM", "PCE": "Core PCE Price Index MoM",
           "RETAIL": "Retail Sales MoM", "AHE": "Average Hourly Earnings MoM"}
FILES = {
    "inputs": ["us_surveys/us_calendar_tradingview_20261226.csv", "us_surveys/philly_realtime_payrolls.xlsx"],
    "c03": ["events.csv"],
    "c19": ["tables/target_history.csv", "tables/exceptions.csv", "tables/evidence_polls.csv"],
    "c21": ["data/events.csv", "tables/payroll_vintages.csv", "tables/ism_dates.csv", "tables/sources.csv"],
    "c22": ["tables/calendar_selected.csv", "tables/alternate_polls.csv"],
    "c24": ["schedule.csv", "schedule_coverage.csv", "code/design.py"],
    "c33": ["events.csv", "markets.csv", "late.csv", "sources/intraday_sources.csv"],
}


def source(pin, file):
    return file if pin in ("base", "inputs") else f"research/{pin}/{file}"


def git(pin, file):
    return subprocess.check_output(["git", "show", PINS[pin] + ":" + source(pin, file)], cwd=REPO)


def read(pin, file, **kwargs):
    return pd.read_csv(BytesIO(git(pin, file)), **kwargs)


def verify_task():
    if sha256(git("base", TASK)).hexdigest() != HASH:
        raise RuntimeError("C41 assignment checksum mismatch")


def csv(frame, name):
    dest = HERE / name
    dest.parent.mkdir(exist_ok=True, parents=True)
    extra = {"compression": {"method": "gzip", "mtime": 0}} if name.endswith(".gz") else {}
    frame.to_csv(dest, index=False, float_format="%.10g", lineterminator="\n", **extra)


def emit(data, name):
    (HERE / name).write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
