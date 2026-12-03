"""A33 normal-block execution counterfactual, converted into each signal's ATR."""
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd


@lru_cache
def price_costs():
    return pd.read_csv(Path(__file__).with_name("a33_cost_map.csv")).set_index("asset").round_trip_quote_units.to_dict()


def round_trip_atr(asset, asset_class, bars, ind):
    if asset in price_costs():
        atr = ind["atr20"]
        return price_costs()[asset] / atr.where(atr > 0)
    normalized = str(asset_class).lower()
    metal = asset in {"XAUUSD", "XAGUSD", "GC", "SI", "GOLD", "SILVER", "GOLD_FUT", "SILVER_FUT"}
    amount = 0.04 if metal or "metal" in normalized or "fx" in normalized else 0.06
    return pd.Series(amount, index=bars.index, dtype=float)
