"""FX funding and timestamp comparators. Prices are quote currency per base unit."""
from __future__ import annotations
from collections.abc import Iterable
import numpy as np
import pandas as pd

CURRENCIES = frozenset("USD EUR JPY CHF CAD NOK SEK GBP AUD NZD CNH MXN BRL ZAR SGD THB INR KRW PHP IDR TWD TRY HUF".split())
# The reference STI is a US-listed ETF, as are several region-labelled instruments.
ASIAN_CLOSES = frozenset("KOSPI NIKKEI N225 SET HSI HSCEI HSTECH CSI300 FTXIN9 NIFTY50".split())

def is_fx_pair(asset: str) -> bool:
    key = asset.upper().replace("/", "")
    return len(key) == 6 and key[:3] in CURRENCIES and key[3:] in CURRENCIES

def is_asia_equity(asset: str) -> bool:
    return asset.upper() in ASIAN_CLOSES

def shift_asian_closes(series: pd.Series) -> pd.Series:
    """Move each available observation one local trading session later (lag only)."""
    return series.dropna().shift(1).reindex(series.index)

def fx_forward_factor(asset: str, starts: Iterable, ends: Iterable,
                      rates: pd.DataFrame) -> np.ndarray:
    """Model F/S=(1+r_quote * yearfrac)/(1+r_base * yearfrac), ACT/365F.
    
    rates is already availability-lagged and stale observations expired by the
    data builder. Calendar labels match exactly so missing values stay missing.
    Non-FX instruments have no FX strike adjustment.
    """
    start = pd.DatetimeIndex(starts)
    end = pd.DatetimeIndex(ends)
    if not is_fx_pair(asset):
        return np.ones(len(start))
    key = asset.upper().replace("/", "")
    if not {key[:3], key[3:]} <= set(rates.columns):
        return np.full(len(start), np.nan)
    selected = rates.reindex(start)
    tau = (end - start).days.to_numpy(dtype=float) / 365.0
    base = selected[key[:3]].to_numpy(dtype=float) / 100.0
    quote = selected[key[3:]].to_numpy(dtype=float) / 100.0
    den = 1.0 + base * tau
    num = 1.0 + quote * tau
    with np.errstate(invalid='ignore', divide='ignore'):
        return np.where((tau >= 0) & (den > 0) & (num > 0), num / den, np.nan)
