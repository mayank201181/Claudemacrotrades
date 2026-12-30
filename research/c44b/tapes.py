"""Build the study tapes. A contract's roll-day change is against itself."""
from __future__ import annotations

from functools import lru_cache
import json
import re

import numpy as np
import pandas as pd

from sources import END, WORK, curves, inputs

EARLY = pd.Timestamp("1990-01-01")
START = pd.Timestamp("2000-01-03")
SPLIT = pd.Timestamp("2019-01-01")
CLOCK = {
    "NG": "NYMEX close, regular settlement 14:30 New York",
    "WTI": "NYMEX 14:30 New York. GLBX midnight UTC bins delayed one further weekday",
    "RB": "NYMEX close, regular settlement 14:30 New York",
    "HO": "NYMEX close, regular settlement 14:30 New York",
    "BRENT": "ICE London EOD or verified BZ 14:30 New York pair. No intraday ordering assumed",
    "TTF": "Eikon Europe EOD then TG completed session. Actual minute unverified",
}


def archive(raw, cal):
    """Named US gas, including deliveries before 2000 omitted from C44."""
    doc = json.loads(raw)
    if doc["meta"]["market"] != "HH" or doc["meta"]["unit"] != "USD/MMBtu":
        raise ValueError("Wrong gas archive")
    quotes = {}
    for sym, data in doc["contracts"].items():
        if not re.fullmatch(r"NG[FGHJKMNQUVXZ]\d\d", sym):
            raise ValueError(sym)
        yy = int(sym[-2:])
        month = pd.Period(year=yy+(1900 if yy >= 80 else 2000),
                          month=inputs.MON.index(sym[2])+1, freq="M")
        ix = pd.Timestamp(data["d0"]) + pd.to_timedelta(np.cumsum(data["dt"]), unit="D")
        x = pd.Series(data["p"], index=ix, dtype=float).dropna()
        if (not x.index.is_unique or not x.index.is_monotonic_increasing or (x <= 0).any()
                or x.index.max() > pd.Timestamp(data["x"]) or month in quotes):
            raise ValueError("Corrupt delivery "+sym)
        quotes[month] = x.loc[:min(END, cal.at[month])]
    x = pd.DataFrame(quotes).sort_index().sort_index(axis=1).dropna(how="all")
    return x.loc[(x.index.weekday < 5) & (x.index >= EARLY)]


@lru_cache(maxsize=1)
def hh_raw():
    reader, store = inputs.store(WORK, True)
    cal = reader._calendar(store)["NG"]
    return reader, cal, archive(store.read("yh_ng"), cal)


def market(key, f, cost=None):
    unit, rt, _ = curves.RULES[key]
    return curves.Market(key, f.copy(), unit, 3*rt if cost is None else cost,
                         curves.FLOOR[unit], legs={"front": rt, "far": 2*rt}, clock=CLOCK[key])


def named_gas(rank=4, old=True):
    """Use a single independent chain in both eras, including rank k+1 bridges."""
    reader, cal, px = hh_raw()
    x = px.loc[:"1999-12-31"] if old else px.loc["1999-12-01":]
    front = reader._delivery(cal, x.index)
    strip = pd.DataFrame({r: reader._select(x, front+r-1)
                          for r in (1, 2, rank, rank+1)})
    a, b = [curves.link(strip, front, r, "NG dated") for r in (1, rank)]
    f = a.copy()
    f["close"] = a.close-b.close
    f["a"], f["b"] = a.move, -b.move
    f["move"] = f.a+f.b
    f["contract"] = a.contract+"/"+b.contract
    f["switches"] = a.roll.astype(int)+b.roll.astype(int)
    return market("NG", f)


@lru_cache(maxsize=1)
def strip_inputs():
    """Reuse C44/C32/main's daily contract readers without other asset classes."""
    e, s = inputs.store(WORK, True)
    cal = e._calendar(s)
    yahoo = {k: inputs._extra_yahoo(e, s, k) for k in s.urls
             if k.endswith("=F") or (k.endswith(".NYM") and not k.startswith("TTF"))}
    official = inputs._eia(e, s, yahoo)
    us = inputs._us(e, s, official, cal)
    ix = official["NG"].index
    ix = ix.union(yahoo["NG=F"].index[yahoo["NG=F"].index > ix.max()])
    ng, grid = inputs._dated_gas(e, s, "NG", ix, cal["NG"])
    return e, s, dict(cal=cal, y=yahoo, eia=official, us=us,
                      gas={"NG": ng}, ranked={"NG": grid})


def original(key):
    e, s, data = strip_inputs()
    if key == "BRENT":
        data["co"], data["extension"] = inputs._brent(e, s, data["y"]["BZ=F"])
        frame = curves._build_brent(e, data)[6]
    elif key == "TTF":
        data["ric"] = e._ttf(s)
        ix = data["y"]["TTF=F"].loc["2018":].index
        data["gas"][key], data["ranked"][key] = inputs._dated_gas(e, s, key, ix, data["cal"][key])
        frame = curves._build_ttf(e, data)[6]
    else:
        if key == "WTI":
            data["glbx"] = e._utc_wti(s)
        frame = curves._build_us(e, data, key)[6]
    return market(key, frame)


def winter(month, calendar):
    """Each June start a new fixed January, February or March against April."""
    reader, cal, quotes = hh_raw()
    ix = pd.DatetimeIndex(calendar)
    leg = pd.PeriodIndex.from_fields(year=(ix.year+(ix.month >= 6).astype(int)).to_numpy(),
                                     month=np.full(len(ix), month), freq="M")
    far = leg+(4-month)
    x = quotes.reindex(ix)
    a, b = (reader._select(x, k) for k in (leg, far))
    valid = (ix <= cal.reindex(leg).to_numpy()) & ((ix.month >= 6) | (ix.month < month))
    arm = pd.Series(leg.astype(str), index=ix)
    f = pd.DataFrame(index=ix)
    f["close"] = (a-b).where(valid)
    linked = arm.eq(arm.shift()) & ix.to_series().diff().dt.days.le(7)
    f["move"] = f.close.diff().where(linked)
    f["contract"] = arm+"/"+far.astype(str)
    f["segment"] = "NG named winter"
    return market("NG", f, .048)


def delivery_checks():
    """Identity checks only. They never change a selected contract or an event."""
    reader, cal, px = hh_raw()
    _, s, base = strip_inputs()
    rows = []
    for key, start, end in [("1990s", "1990", "1999"), ("C44", "2000", "2026")]:
        pair = base["eia"]["NG"].copy()
        if key == "1990s":
            orig = reader.START
            try:
                reader.START = "1990-01-01"
                pair = reader._eia_sheet(s, "ng_old", 2, [f"RNGC{i}" for i in range(1, 5)])
                pair.columns = [f"f{i}" for i in range(1, 5)]
            finally:
                reader.START = orig
        pair = pair.loc[start:end]
        near = reader._delivery(cal, pair.index)
        for i in range(1, 5):
            diff = reader._select(px.reindex(pair.index), near+i-1).sub(pair[f"f{i}"]).abs().dropna()
            rows.append(dict(sample=key, reference="EIA ranks", rank=i,
                             first=diff.index.min(), last=diff.index.max(), n=len(diff),
                             tolerance=.0051, agree=diff.le(.0051).sum()))
    audit = pd.read_csv(WORK/"references/expiry.csv", parse_dates=["delivery", "expiry"])
    check = audit.set_index(audit.delivery.dt.to_period("M")).expiry
    z = (cal-check).dropna().dt.days
    for start, end in [("1994", "1999"), ("2000", "2024")]:
        a = z.loc[start:end]
        rows.append(dict(sample=f"{start}–{end}", reference="Dutta et al. expiry dates",
                         rank=1, first=a.index.min().to_timestamp(), last=a.index.max().to_timestamp(),
                         n=len(a), tolerance=0, agree=a.eq(0).sum(),
                         exceptions=" ".join(map(str, a[a.ne(0)].index))))
    return pd.DataFrame(rows)
