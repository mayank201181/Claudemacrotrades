"""Dated, public, cash-yield archives only. No curve-derived OHLC.

All helpers return yield points in bp. Session dates must exist on the
domestic reference calendar. Keep fixing / benchmark transitions visible.
"""
from __future__ import annotations

from io import BytesIO
import json
from urllib.parse import quote

import pandas as pd

from other_fetch import DAY, START, get
from other_roll import OHLC

GIT = "https://raw.githubusercontent.com/"
BID = (GIT + "cz-aron/Complexity-Theory-Masters-Thesis/476765f6a177cc0123eea1fe936b9ecbee382be8/"
       "Data/Germany_Benchmark_Yields.csv")
BBSIS = (GIT + "MikeMclaughlin/financial-dashboard/354e7daaf6e092e37b94f8239df386b8ca7ce74b/"
         "data/bunds.json")
WT1010 = (GIT + "Charleslez114/french-political-risk-2027/7398b66a3cee17ce34840b3eaf60a4ff1d457df5/"
          "data/raw/yields_daily.csv")
DE_2013 = (GIT + "vatsaladagar/spain-sovereign-risk-event-study/29850cfe0e42a8e2c31f50f3c4388301d264b6d0/"
           "data/Germany_10year_raw.csv")
DE_2025 = (GIT + "ignatiusarviant/Bond-Price-Prediction/37a936f10d348c12d40733d0f3ab6d5a3e22da29/" +
           quote("Germany 10-Year Bond Yield Historical Data.csv"))
BONDS = (GIT + "conquerv0/PortfolioAgent/bd5433a6e403572a9f457c5306a1f809c5c7bfac/data/" +
         quote("Government Bond Yield Data/"))
US2 = (GIT + "BennyAng48/FX/8d5b57690ba23b7655f6be3338c59a98a870c8dd/" +
       quote("United States 2-Year Bond Yield Historical Data.csv"))
COUNTRIES = {"JP10Y": "Japan", "DE10Y": "Germany", "AU10Y": "Australia", "UK10Y": "United Kingdom"}


def quotes(url, sessions):
    x = pd.read_csv(BytesIO(get(url)), index_col="Date", parse_dates=["Date"], date_format="%m/%d/%Y")
    x.columns = x.columns.str.lower()
    x = x.rename(columns={"price": "close"})[OHLC].astype(float).sort_index()
    if not x.index.is_unique or x.index.hasnans:
        raise ValueError("Malformed rate quote dates")
    return (100 * x.loc[x.index.isin(sessions)]).round(7)


def bid_yield(official):
    x = pd.read_csv(BytesIO(get(BID)), index_col="Date", parse_dates=["Date"])
    x = x.loc[x.index.isin(official.dropna().index)].dropna().sort_index()
    # Drop exact repeated entire curve, not repeated ten-year marks alone.
    x = x.loc[~x.diff().eq(0).all(axis=1)]
    return (100 * x["GERMANY GVT BMK BID YLD 10Y"]).round(7)


def matching_extension(base, later):
    """Require identical prints on identical dates across two archives of one series."""
    a = base.dropna().sort_index()
    b = later.dropna().sort_index()
    if not a.index.is_unique or not b.index.is_unique:
        raise ValueError("Duplicate rate dates")
    overlap = a.loc[b.index[0]:]
    if len(overlap) < 60 or not overlap.equals(b.loc[:a.index[-1]]):
        raise ValueError("German spot archives do not match")
    return pd.concat([a, b.loc[b.index > a.index[-1]]], verify_integrity=True)


def german_spot(original, checks, compare):
    """Bundesbank daily Svensson 2Y for the panel, 10Y for clock checks only."""
    obj = json.loads(get(BBSIS))
    if obj["status"] != "ok" or obj["unit"] != "percent" or "BBSIS" not in obj["source"]:
        raise ValueError("German curve identity")
    out = {}
    for tenor in (2, 10):
        other = pd.DataFrame(obj[f"de{tenor}y"])
        other.index = pd.to_datetime(other.date, format="%Y-%m-%d")
        later = (other.value * 100).round(7)
        out[tenor] = matching_extension(original[tenor], later)
        compare(checks, f"DE{tenor}Y", "BBSIS archive overlap", later, original[tenor], bp=True)
    return out


def current_bund(bids, spot, checks, compare):
    """The near-noon Bundesbank print is separate from the late bid throughout."""
    quotes = pd.read_csv(BytesIO(get(WT1010)), index_col="date", parse_dates=["date"])
    noon = (quotes.loc[quotes.series.eq("bund_10y"), "value"].dropna() * 100).round(7).sort_index()
    noon = noon.loc[START:DAY]
    if not noon.index.is_unique or (noon.index.weekday > 4).any():
        raise ValueError("Invalid Bundesbank dates")
    compare(checks, "DE10Y", "WT1010 vs BBSIS 10Y fixed-time reference", noon, spot, bp=True)
    compare(checks, "DE10Y", "WT1010 vs later benchmark bid", noon, bid_yield(spot), bp=True,
            same_cut=False)
    tail = noon.loc[noon.index > bids.index[-1]].to_frame("close").assign(segment="BBSSY_WT1010")
    return pd.concat([bids, tail], verify_integrity=True)


def extend(original, suffix):
    """Require exact OHLC agreement on every overlapping day."""
    common = original.index.intersection(suffix.index)
    if len(common) < 20 or not original.loc[common, OHLC].equals(suffix.loc[common, OHLC]):
        raise ValueError("Unverified benchmark quote overlap")
    return pd.concat([original, suffix.loc[suffix.index > original.index[-1]]], verify_integrity=True)


def split(base, blocks, key, fixing):
    """Keep measured ranges within source segments. Never bridge absent quotes."""
    out = base.to_frame("close").reindex(columns=OHLC)
    out["segment"] = ""
    for block in blocks:
        actual = base.loc[block.index.min():block.index.max()].index
        if not block.index.equals(actual) or out.loc[actual, "segment"].ne("").any():
            raise ValueError(f"Missing or conflicting benchmark days in {key}")
        out.loc[actual, OHLC] = block[OHLC]
        out.loc[actual, "segment"] = key + "_cash"
    marker = out.segment.ne(out.segment.shift()).cumsum()
    out["segment"] = out.segment.replace("", fixing) + "_" + marker.astype(str)
    return out


def with_cash(key, base, fixing, checks, compare):
    refs = []
    if key == "DE10Y":
        base = bid_yield(base)
        refs.append(BID)
    base = base.dropna().sort_index().loc[START:DAY]
    if key == "US2Y":
        refs.append(US2)
        block = quotes(US2, base.index)
        # The early file contains only a repeated close in all four fields.
        # Exclude the last archive row because its completion is unverified.
        block = block.loc[block.index[block.high.gt(block.low)][0]:].iloc[:-1]
        parts = [block]
    else:
        path = BONDS + quote(COUNTRIES[key] + " 10-Year Bond Yield Historical Data.csv")
        refs.append(path)
        part = quotes(path, base.index)
        if key == "DE10Y":
            refs.extend([DE_2013, DE_2025])
            parts = [quotes(DE_2013, base.index), extend(part, quotes(DE_2025, base.index))]
        else:
            parts = [part]
    for part in parts:
        compare(checks, key, f"Cash benchmark vs {fixing}", part.close, base, bp=True)
    return split(base, parts, key, fixing), refs
