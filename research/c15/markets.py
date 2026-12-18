"""Strictly lagged market states at the C14 observation clock. See markets.md."""
from __future__ import annotations

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from research.c13.model import external
from research.c14.prices import AS_OF, load

START = "2005-01-01"
HISTORY = "2000-01-01"
G10_FIX = ("USD", "JPY", "GBP", "CHF", "CAD", "AUD", "NZD", "NOK", "SEK")
ECB = ("https://data-api.ecb.europa.eu/service/data/EXR/D." + "+".join(G10_FIX)
       + f".EUR.SP00.A?startPeriod={HISTORY}&endPeriod={AS_OF}&format=csvdata")
TAPES = {
    # VIX buckets and the sign of 2s10s require *absolute* closes.
    "tech:VIX": ("%", "Yahoo ^VIX · exchange daily"),
    "tech:US2Y": ("bp", "US Treasury par curve · close only"),
    "tech:US10Y": ("bp", "US Treasury par curve · close only"),
    # The common multiplicative scale cancels in these two comparisons.
    "DXY": ("%", "Analogs · Yahoo Finance DX-Y.NYB · exchange index, early vendor reconstruction"),
    "SPX": ("%", "Analogs · Yahoo Finance ^GSPC · includes predecessor history"),
}


def fx_basket(raw: bytes) -> pd.Series:
    """Equal-weight mean of the nine G10 ex-USD log prices, each in USD."""
    data = pd.read_csv(BytesIO(raw), usecols=[
        "KEY", "CURRENCY", "TIME_PERIOD", "OBS_VALUE", "OBS_STATUS", "UNIT_MULT"])
    if (set(data.CURRENCY) != set(G10_FIX) or not data.UNIT_MULT.eq(0).all()
            or not data.KEY.eq("EXR.D." + data.CURRENCY + ".EUR.SP00.A").all()
            or not data.OBS_STATUS.isin(["A", "H"]).all()
            or not data.OBS_VALUE.isna().equals(data.OBS_STATUS.eq("H"))):
        raise ValueError("Unexpected ECB fixing series, unit or observation status")
    data["date"] = pd.to_datetime(data.TIME_PERIOD, format="%Y-%m-%d")
    fix = data.pivot(index="date", columns="CURRENCY", values="OBS_VALUE").sort_index()
    # H = holiday. No carried leg, composition change or asynchronous return.
    fix = fix.loc[HISTORY:AS_OF, list(G10_FIX)].dropna()
    if fix.empty or not np.isfinite(fix.to_numpy()).all() or (fix <= 0).any().any():
        raise ValueError("Invalid or missing common ECB fixings")
    # USD per EUR divided by CCY per EUR gives USD per CCY, including EUR itself.
    crosses = fix.drop(columns="USD").assign(EUR=1.)
    return np.log(crosses.rdiv(fix.USD, axis="index")).mean(axis=1).rename("fx_log")


def _prior(values: pd.Series, years: int, *, include_today=False):
    """Exact calendar years, no expanding shortcut at the head of a series."""
    index = pd.api.indexers.VariableOffsetWindowIndexer(
        index=values.index, offset=pd.DateOffset(years=years))
    return values.rolling(index, min_periods=220 * years,
                          closed="right" if include_today else "left")


def _buckets(x, lo, hi, labels):
    low, high = x < lo, x > hi
    valid = x.notna() & pd.notna(lo) & pd.notna(hi)
    return pd.Series(np.select([low, high], [labels[0], labels[2]], labels[1]),
                     index=x.index).where(valid)


def _side(x, point, labels=("below", "above")):
    return pd.Series(np.where(x < point, *labels), index=x.index).where(x.notna() & pd.notna(point))


def volatility(x):
    """21 daily changes. A 3y reference distribution strictly before the current RV."""
    changes = x.diff().where(x.index.to_series().diff() <= pd.Timedelta(days=7))
    # Round away machine noise on identical windows of whole-bp Treasury changes.
    rv = changes.rolling(21).std(ddof=1).round(12)
    if not rv.notna().any():
        return pd.Series(index=x.index, dtype=object)
    prior = _prior(rv, 3)
    labels = _buckets(rv, prior.quantile(1 / 3), prior.quantile(2 / 3), ("bottom", "middle", "top"))
    return labels.where(rv.index >= rv.first_valid_index() + pd.DateOffset(years=3))


def classify(prices: dict[str, pd.Series]):
    """Market states stamped on the completed input session. No forward prices."""
    vix = prices["tech:VIX"].round(2)
    dxy, spx = prices["DXY"], prices["SPX"]
    spread = (prices["tech:US10Y"] - prices["tech:US2Y"]).round(6)
    median = _prior(vix, 1).median().where(vix.index >= vix.index[0] + pd.DateOffset(years=1))
    peak = _prior(spx, 1, include_today=True).max().where(
        spx.index >= spx.index[0] + pd.DateOffset(years=1))
    return {
        "vix": _buckets(vix, 15, 25, ("lt15", "15to25", "gt25")),
        "vix_med": _side(vix, median),
        "fxvol": volatility(prices["fx_log"]),
        "ratesvol": volatility(prices["tech:US10Y"]),
        "usd": _side(dxy, dxy.rolling(200).mean()),
        "drawdown": _side(spx, .9 * peak, ("gt10", "le10")),
        "curve": _side(spread, 0, ("inverted", "normal")),
    }


def as_known(states, days):
    """Join only strictly earlier sessions. An unmeasurable state resets the clock."""
    dates = pd.DataFrame(index=days)
    labels, stamps = dates.copy(), dates.copy()
    for name, series in states.items():
        if not series.index.is_monotonic_increasing or not series.index.is_unique:
            raise ValueError("Duplicate or unordered market sessions")
        source = series.rename("state").to_frame().assign(session=series.index)
        prior = pd.merge_asof(dates, source, left_index=True, right_index=True,
                              allow_exact_matches=False, tolerance=pd.Timedelta(days=7))
        labels[name] = prior.state
        stamps[name] = prior.session.where(prior.state.notna())
    return labels, stamps


def _receipt(series):
    if (not series.index.is_unique or not series.index.is_monotonic_increasing
            or not series.index.equals(series.index.normalize()) or series.index.hasnans
            or not np.isfinite(series.to_numpy()).all() or series.empty):
        raise ValueError("Invalid input history")
    digest = sha256(series.to_csv(header=False, float_format="%.12g").encode()).hexdigest()
    return dict(first=str(series.index[0].date()), last=str(series.index[-1].date()),
                n=len(series), sha256=digest)


def build(tapes, work, out, fetch=False):
    """Use the C14 reconstruction and one public ECB extract. Export no quotes."""
    work, out = external(work), external(out)
    work.mkdir(parents=True, exist_ok=True)
    exr = work / "exr"
    if fetch and not exr.exists():
        response = requests.get(ECB, timeout=90, allow_redirects=False)
        if response.status_code != 200:
            raise OSError(f"ECB EXR HTTP {response.status_code}")
        fx_basket(response.content)  # validate before caching
        exr.write_bytes(response.content)
    raw = exr.read_bytes()
    ctx = load(tapes)
    prices = {}
    for symbol, expected in TAPES.items():
        if (ctx.units[symbol], ctx.sources[symbol]) != expected:
            raise ValueError(f"Unexpected unit or provider for {symbol}")
        series = ctx.prices[symbol].loc[HISTORY:AS_OF]
        prices[symbol] = series[series.index.weekday < 5]
    prices["fx_log"] = fx_basket(raw)
    inputs = {key: _receipt(series) for key, series in prices.items()}
    for key in ("tech:VIX", "DXY", "SPX"):
        if (prices[key] <= 0).any():
            raise ValueError(f"Non-positive index level for {key}")
    dates = pd.date_range(START, AS_OF, name="date")
    labels, stamps = as_known(classify(prices), dates)
    lag = stamps.apply(lambda stamp: (dates - stamp).dt.days)
    if not lag.stack().between(1, 7).all() or not stamps.isna().equals(labels.isna()):
        raise ValueError("Invalid market state date")
    receipt = dict(through=AS_OF, start=START, ecb_url=ECB, ecb_sha256=sha256(raw).hexdigest(),
                   inputs=inputs, calendar_days=len(dates), available=labels.count().to_dict(),
                   max_age_days=lag.max().fillna(-1).astype(int).to_dict())
    out.mkdir(parents=True, exist_ok=True)
    labels.to_csv(out / "markets.csv")
    stamps.to_csv(out / "markets_dates.csv")
    (out / "markets_audit.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    return labels


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("tapes", "work", "out"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--fetch", action="store_true", help="Download the ECB extract once")
    print(build(**vars(parser.parse_args())).count())
