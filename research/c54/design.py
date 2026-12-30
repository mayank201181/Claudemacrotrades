"""Fixed geometry for C54. See frozen.md before running the study."""

from __future__ import annotations

import hashlib
import os
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd

from technicals.feeds import fx_closed

OUT = Path(__file__).resolve().parent
REPO = OUT.parents[1]
HOME = Path(os.environ.get("C54_CACHE", "/workspace/scratch/c54/cache")).resolve()
if HOME == REPO or REPO in HOME.parents:
    raise ValueError("C54_CACHE must be outside the checkout")

BRIEF = "astra_tasks/C54_asia_fx_rules_2026-12-27.md"
BRIEF_SHA = "6c57ee39183c0854fbbc2dd886fe7858bed5ece36ea7e11e9cfee5511825f75f"
START, CUT = pd.Timestamp("2005-01-01"), pd.Timestamp("2019-01-01")
ASOF = "2026-12-27"
LIVE_FROM = "2026-06-27"
END = pd.Timestamp("2026-12-24")
NY = "America/New_York"
HOLIDAYS = pd.to_datetime(["2016-12-26", "2017-01-02", "2022-12-26"])
_w = pd.bdate_range("2003-01-01", "2027-01-05")
CAL = _w[~fx_closed(_w) & ~_w.isin(HOLIDAYS)]
DAYS = CAL[CAL <= END]
CLOSE = (CAL + pd.Timedelta(hours=17)).tz_localize(NY).tz_convert("UTC")
N, FIRST, SPLIT = len(DAYS), int(DAYS.searchsorted(START)), int(DAYS.searchsorted(CUT))
SEED, DRAWS, FDR = 20261227, 2000, 0.10
PERIODS = ("all", "early", "late")
HORIZONS = (0, 5, 20, 60)
FAMILIES = ("cost", "conversion", "window", "hedge", "limit")
CURRENCIES = ["CNH", "INR", "IDR", "KRW", "MYR", "THB", "PHP", "TWD"]
PEERS = CURRENCIES + ["JPY", "SGD"]
TARGETS = CURRENCIES + ["CNY"]
BOOKS = ("ny17", "reference")
ZONE = {
    "CNH": "Asia/Shanghai",
    "INR": "Asia/Kolkata",
    "IDR": "Asia/Jakarta",
    "KRW": "Asia/Seoul",
    "MYR": "Asia/Kuala_Lumpur",
    "THB": "Asia/Bangkok",
    "PHP": "Asia/Manila",
    "TWD": "Asia/Taipei",
    "HKD": "Asia/Hong_Kong",
}
# C24 round-trip budgets. CNY uses the CNH budget. All prices in log bp.
COST = {
    "CNH": 6.0,
    "CNY": 6.0,
    "KRW": 10.0,
    "INR": 10.0,
    "IDR": 20.0,
    "THB": 12.0,
    "SGD": 5.0,
    "TWD": 10.0,
    "MYR": 15.0,
    "PHP": 15.0,
    "JPY": 4.0,
}
FLOOR = 10.0
DXY = {
    "EUR": -0.576,
    "JPY": 0.136,
    "GBP": -0.119,
    "CAD": 0.091,
    "SEK": 0.042,
    "CHF": 0.036,
}
FAMILY = tuple("type_" + f for f in FAMILIES)
SIGN = {"stronger": -1, "weaker": 1, "unclear": 0}
BASE = (
    "all",
    "against",
    "with",
    "near_high",
    "near_low",
    "interior",
    "dollar_up",
    "dollar_down",
    "first",
    "repeat",
    "rate_week",
    "spot_week",
    "no_companion_seen",
    "rate_and_spot",
)
NARROW = ("positions", "exporter", "pension_hedge")
INTERACTIONS = tuple(t + "_" + s for t in FAMILY + NARROW for s in ("against", "with"))
DETAIL = (
    "hour_known",
    "deferred",
    "immediate_or_undated",
    "non_retroactive",
    "stronger_local",
    "weaker_local",
    "reserves",
    "oil_window",
    "core",
    "core_against",
    "core_with",
    "other_limits",
    "other_limits_against",
    "pension_swap",
    "against_first",
    "against_repeat",
    "against_extreme",
    "against_interior",
    "against_dollar_up",
    "against_dollar_down",
    "prior_action",
    "no_prior_action_seen",
)
PRIMARY = BASE + FAMILY + NARROW + INTERACTIONS
GROUPS = PRIMARY + DETAIL
OBS = (
    "usd_0",
    "usd_5",
    "usd_20",
    "usd_60",
    "basket_0",
    "basket_5",
    "basket_20",
    "basket_60",
    "rv_20",
    "iv_20",
)
SPOT = "spot"
POLICY = "https://data.bis.org/static/bulk/WS_CBPOL_csv_col.zip"
IV_FILE = "https://www.bis.org/publications/statistics-qt2409a-data_1.xlsx"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=REPO)


def verify_freeze():
    """Guard the first acquisition and subsequent replays against an unfrozen local design."""
    if sha((REPO / BRIEF).read_bytes()) != BRIEF_SHA:
        raise ValueError("Task checksum")
    for p in [
        *OUT.glob("*.py"),
        OUT / "frozen.md",
        OUT / "rules.csv",
        OUT / "companions.csv",
    ]:
        blob = git("show", "HEAD:" + str(p.relative_to(REPO)))
        if p.read_bytes() != blob:
            raise ValueError(f"Commit the full design before acquisition: {p.name}")
    if not (OUT / "test_study.py").exists() or not (OUT / "study.py").exists():
        raise ValueError("Missing tests or study")


def shifts():
    # A single offset vector, shared by every currency, clock and test.
    return np.r_[0, np.random.default_rng(SEED).integers(1, N - FIRST, size=DRAWS)]


def shift_days(days, offset):
    return FIRST + (np.asarray(days) - FIRST + np.asarray(offset)) % (N - FIRST)


def fmt_date(day):
    return str(CAL[int(day)].date()) if 0 <= day < len(CAL) else ""


def write_csv(rows, filename):
    t = rows if isinstance(rows, pd.DataFrame) else pd.DataFrame(rows)
    t.to_csv(OUT / filename, index=False, float_format="%.6f", lineterminator="\n")
