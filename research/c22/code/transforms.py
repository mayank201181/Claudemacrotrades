"""Fixed definitions shared by the historical and update calculations."""
import numpy as np
import pandas as pd


def gas(raw, seasonal_wedge):
    """SA/NSA growth ratio from the last observable same month, applied multiplicatively."""
    return 100*((1+raw/100)*seasonal_wedge-1)


def movement(a,b):
    return 100*(a/b-1) if pd.notna(b) and b>0 else np.nan


def barrier(model_width):
    """Threshold in unshrunk direct nowcast minus poll units."""
    return .5*model_width/.25


def rounding_class(printed, poll, unrounded):
    """No claim about unobserved survey precision. See frozen.md."""
    if any(pd.isna(x) for x in [printed,poll,unrounded]):
        return "missing"
    if abs(printed-unrounded)>.050001:
        return "conflict"
    if abs(printed-poll)<1e-8:
        return "exact"
    if abs(abs(printed-poll)-.1)<1e-8:
        if abs(unrounded-poll)<=.05+1e-8:
            return "within_half"
        if abs(unrounded-poll)<=.075+1e-8:
            return "boundary"
        return "other_tenth"
    return "larger"


def agreement(cast, poll, actual):
    diff = abs(cast-actual)-abs(poll-actual)
    return "equal" if abs(diff)<1e-9 else ("nowcast" if diff<0 else "poll")


def signed_multiplier(asset,release):
    if asset in ["TY","TU"]:
        return -1
    if asset in ["ES","SP500","SPX"] and release!="gdp":
        return -1
    return 1
