"""Market clocks, increments and common-session arithmetic. All yield units are bp."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import re

import holidays
import numpy as np
import pandas as pd

from .fx import G10, PAIRS
from .sources import END, FUT, TICKERS, BARS, stamp

CUTOFF = pd.Timestamp(END)
SPLIT = pd.Timestamp("2019-01-01")
CLASSES = ("rates", "equity", "FX", "energy", "metals", "credit", "volatility")
EQUITY = "SPX NDX RTY SX5E DAX FTSE NKY TOPIX KOSPI TAIEX HSI HSCEI CSI300 NIFTY STI ASX200 JCI BOVESPA".split()
REQUESTED = (PAIRS + "US2 US5 US10 US30 DE2 DE10 UK10 JP10 AU10".split() + EQUITY
             + "BRN WTI NG TTF GOLD SILVER COPPER VIX".split())
EXTRA = "SOX SPXEW SX7P EXV1 CAC MIB IBEX".split()
CLOSE = {
    "SPX": "16:00 New York", "NDX": "16:00 New York", "RTY": "16:00 New York",
    "SPXEW": "16:00 New York", "SOX": "by 16:30 New York",
    "SX5E": "17:30 Central Europe", "DAX": "17:30 Frankfurt", "FTSE": "16:30 London",
    "NKY": "15:00/15:30 Tokyo", "TOPIX": "15:00/15:30 Tokyo",
    "KOSPI": "15:00/15:30 Seoul", "TAIEX": "13:30 Taipei",
    "HSI": "16:10 Hong Kong", "HSCEI": "16:10 Hong Kong", "CSI300": "15:00 Shanghai",
    "NIFTY": "15:30 Mumbai", "STI": "17:10 Singapore", "ASX200": "16:10 Sydney",
    "JCI": "by 16:15 Jakarta", "BOVESPA": "by 18:00 Sao Paulo",
    "CAC": "17:35 Paris", "MIB": "17:35 Milan", "IBEX": "17:35 Madrid",
    "SX7P": "by 18:00 Central Europe", "EXV1": "17:30 Frankfurt",
    "HY": "US close, use next US business day", "VIX": "16:15 New York",
    "MOVE": "US daily mark, allow next US business day", "USD9": "17:00 New York",
    "GOLD": "13:30 New York", "SILVER": "13:25 New York", "COPPER": "13:00 New York",
}
RATE_CLOCK = dict(US="15:30 New York, publication by evening", JP="15:00 Tokyo, T+1",
                  DE="Frankfurt reference, allow T+1", UK="16:30 London, T+1",
                  AU="Sydney close, weekly F2/F16", FR="Paris reference, allow T+1",
                  IT="Italian benchmark close, allow T+1", ES="Spanish cash yield, allow T+3")
# These are conservative cost budgets. See frozen.md for sources and interpretation.
RATE_COST = dict(US=.60, JP=.75, DE=.70, UK=.90, AU=1.10, IT=1.50, FR=1., ES=1.50)
ENERGY = {"BRN": ("$/bbl", .10, .06), "WTI": ("$/bbl", .10, .06),
          "NG": ("$/MMBtu", .01, .012), "TTF": ("EUR/MWh", .10, .18),
          "RB": ("$/gal", .003, .004), "HO": ("$/gal", .003, .004)}
METAL_COST = dict(GOLD=.08, SILVER=.16, COPPER=.14)


@dataclass(frozen=True)
class Spec:
    group: str
    unit: str
    floor: float
    cost: float
    clock: str
    source: str
    log: bool = False


def spec(key):
    if key == "TTF_USD":
        return Spec("energy", "$/MMBtu", .04, .08, "NY FX conversion", "TTF and EURUSD")
    if key in PAIRS or key == "USD9":
        liquid = key in G10 or key == "USD9"
        return Spec("FX", "%", .04 if liquid else .10, .04 if liquid else .15, "17:00 New York",
                    "nine NY dollar pairs, equal log weights" if key == "USD9"
                    else "FX receipts, session-validated intraday or OANDA", True)
    if key in EQUITY + EXTRA:
        src = {"CSI300": "SHSZ300 + baostock + 000300", "TOPIX": "TPX + chart0 TOPIX",
               "SX7P": "Cross-asset SX7P Index", "SX5E": "SX5E + Yahoo",
               "NIFTY": "NIFTY + Yahoo"}.get(key, "Yahoo " + TICKERS.get(key, ""))
        rt = .08 if key in {"SPX", "NDX", "DAX", "SX5E", "NKY", "FTSE"} else (
            .20 if key in {"CSI300", "JCI", "BOVESPA", "TAIEX", "HSCEI", "NIFTY"} else .15)
        return Spec("equity", "%", .10, rt, CLOSE[key], src, True)
    if key in FUT:
        return Spec("metals", "%", .10, METAL_COST[key], CLOSE[key], "COMEX via Yahoo " + TICKERS[key], True)
    if key == "HY":
        return Spec("credit", "bp", 1., 25., CLOSE[key], "ICE BofA US HY OAS via two FRED archives")
    if key in ("VIX", "MOVE"):
        return Spec("volatility", "pts", .1 if key == "VIX" else .5, .25 if key == "VIX" else 2.,
                    CLOSE[key], "Yahoo ^VIX" if key == "VIX" else "Global Macro Pulse MOVE Index")
    if key.startswith(tuple(ENERGY)):
        root = re.sub(r"(?:spot|12|1|4)$", "", key)
        unit, floor, cost = ENERGY[root]
        if key.endswith("spot"):
            clock = "delivery day, outcome only" if root == "TTF" else "EIA assessment, outcome only"
        else:
            clock = "European settlement" if root == "TTF" else "14:30 New York or archive EOD"
        return Spec("energy", unit, floor, cost * (2 if key.endswith(("12", "4")) else 1),
                    clock, "Energy receipts and contract calendar")
    if key.endswith(("_CBOE", "_RANGE")):
        return Spec("rates", "bp", .5, RATE_COST[key[:2]], "vendor EOD, range audit only",
                    TICKERS[key] if key in TICKERS else "archived daily government benchmark candle")
    cc = "US" if key == "REAL10" else key[:2]
    src = {"US": "Treasury constant maturity", "JP": "MoF JGB, pre-launch cash where available",
           "DE": "Bundesbank BBSIS Svensson", "UK": "BoE zero curve", "FR": "French cash then TEC",
           "ES": "Spanish bid benchmark then BdE", "IT": "GBTPGR10 benchmark",
           "AU": "RBA F16 long cash estimate" if key == "AU30" else "RBA F2"}[cc]
    cost = 1.25 if key == "REAL10" else RATE_COST[cc] * (1.5 if key.endswith(("20", "30", "40")) else 1)
    return Spec("rates", "bp", .50, cost, RATE_CLOCK[cc], src)


@lru_cache
def holiday_calendar(cc):
    years = range(1999, 2029)
    if cc == "US":
        closed = set(holidays.financial_holidays("XSIF", years=years))
    else:
        closed = set(holidays.country_holidays(cc, years=years,
                     subdiv={"UK": "England", "AU": "NSW"}.get(cc)))
    if cc == "JP":
        closed.update(pd.Timestamp(f"{yr}-{day}").date()
                      for yr in years for day in ("01-02", "01-03", "12-31"))
    return np.busdaycalendar(holidays=np.array(sorted(closed), dtype="datetime64[D]"))


def released(key, ds, x=None):
    """Day by whose end the signal may first be evaluated, in local-session labels."""
    days = ds.to_numpy("datetime64[D]")
    if key in ("MOVE", "HY"):
        return pd.DatetimeIndex(np.busday_offset(days, 1, roll="backward", busdaycal=holiday_calendar("US")))
    if spec(key).group != "rates" or key.startswith("US") or key == "REAL10":
        if x is not None and "segment" in x and x.segment.str.startswith("GLBX UTC").any():
            return pd.DatetimeIndex(np.where(x.segment.str.startswith("GLBX UTC"),
                                              np.busday_offset(days, 1, roll="forward"), days))
        return ds
    cc = key[:2]
    cal = holiday_calendar(cc)
    if cc == "AU":
        # First Friday whose publication can include this quote. The weekly
        # batch contributes only its last available observation in any test.
        earliest = np.busday_offset(days, 2, roll="backward", busdaycal=cal)
        friday = earliest + pd.to_timedelta((4 - pd.DatetimeIndex(earliest).weekday) % 7, unit="D").to_numpy()
        return pd.DatetimeIndex(np.busday_offset(friday.astype("datetime64[D]"), 0,
                                                  roll="forward", busdaycal=cal))
    answer = pd.DatetimeIndex(np.busday_offset(days, 3 if cc == "ES" else 1,
                                               roll="backward", busdaycal=cal))
    if cc == "UK":
        answer = answer.where(~((ds > "2026-12-17") & (ds < "2027-01-04")), pd.Timestamp("2027-01-04"))
    return answer


def usd_basket(marks):
    """C18's nine USD orientations, all pairs required. No intraday basket ranges."""
    logs = pd.concat({k: np.log(marks[k].close) * (1 if k.startswith("USD") else -1)
                      for k in G10}, axis=1).dropna()
    return np.exp(logs.mean(axis=1)).to_frame("close")


def normal(d, floor=0., window=21):
    return (d.abs().rolling(window).mean().shift() * 1.2533).clip(lower=floor)


def boundaries(index, segments, max_gap=12):
    gap = index.to_series().diff().dt.days.gt(max_gap)
    for s in segments:
        gap |= s.ne(s.shift())
    return gap.cumsum()


@dataclass
class Grid:
    """Each row is one common clean session. Columns are synchronous legs."""
    keys: tuple
    level: pd.DataFrame
    delta: pd.DataFrame
    ready: pd.DatetimeIndex
    segment: pd.Series

    @property
    def days(self):
        return self.delta.index

    def cost(self, weights):
        return np.abs(np.asarray(weights)) @ np.array([spec(k).cost for k in self.keys])

    def changes(self, weights):
        return pd.Series((self.delta.to_numpy() * np.asarray(weights)).sum(axis=1), index=self.days)

    def history(self, length):
        return self.segment.eq(self.segment.shift(length))

    def forward(self, asof, h, weights, mode="move"):
        """Never use the signal close. A window contains h *subsequent* increments."""
        n = len(self.days)
        boundary = asof + pd.Timedelta(days=1) if "TTFspot" in self.keys else asof
        j = self.days.searchsorted(boundary, side="right")
        k = j + h
        valid = k < n
        j, k = np.minimum(j, n-1), np.minimum(k, n-1)
        segment = self.segment.to_numpy()
        valid &= segment[j] == segment[k]
        enter, exit = self.days[j], self.days[k]
        valid &= (enter > asof) & ((enter - asof).days <= 12) & ((exit - enter).days <= 2*h + 10)
        valid &= self.ready[k] <= CUTOFF
        valid &= (asof < SPLIT) == (exit < SPLIT)
        if mode == "rho":
            x = self.delta.iloc[:, 0]
            y = self.delta.iloc[:, 1]
            payoff = -x.rolling(h).corr(y).clip(-1., 1.).to_numpy()[k]
        elif mode == "risk":
            payoff = self.changes(weights).abs().rolling(h).mean().to_numpy()[k] * 1.2533
        else:
            c = self.delta.fillna(0).cumsum().to_numpy()
            payoff = ((c[k] - c[j]) * np.asarray(weights)).sum(axis=1)
        cost = 0. if mode != "move" else self.cost(weights)
        return (np.where(valid, payoff, np.nan), np.broadcast_to(cost, len(asof)).copy(),
                enter.where(valid), exit.where(valid))


class Book:
    def __init__(self, marks):
        self.marks = marks
        self.marks["USD9"] = usd_basket(marks)
        self.cache = {}

    def grid(self, *keys):
        if keys not in self.cache:
            self.cache[keys] = combine({k: self.marks[k] for k in keys})
        return self.cache[keys]


def combine(inputs):
    """On different calendars use endpoint-to-endpoint moves. Omit both legs
    across unpriced switches. A gap or source change starts a fresh segment."""
    level = pd.concat({k: f.close for k, f in inputs.items()}, axis=1, join="inner").dropna().sort_index()
    ix = level.index
    if ix.empty:
        raise ValueError(f"No joint sessions for {list(inputs)}")
    ready = ix
    cols, segments = {}, []
    skip = pd.Series(False, index=ix)
    for k, f in inputs.items():
        obs = f.index
        m = f.reindex(ix)
        visible = released(k, ix, m)
        ready = pd.DatetimeIndex(np.maximum(ready, visible))
        if "segment" in f:
            segments.append(m.segment)
        if "delta" in f:
            missed = f.delta.isna().astype(int).cumsum().reindex(ix).diff().gt(0)
            skip |= missed
            d = f.delta
            if spec(k).log:
                d = 100 * np.log(f.close / f.close.shift()).where(d.notna())
            cols[k] = d.fillna(0).cumsum().reindex(ix).diff()
        else:
            if spec(k).log and (level[k] <= 0).any():
                raise ValueError(f"Non-positive log input {k}")
            cols[k] = (100 * np.log(level[k]) if spec(k).log else level[k]).diff()
    seg = boundaries(ix, segments)
    initial = seg.ne(seg.shift())
    keep = ~skip | initial
    delta = pd.DataFrame(cols, index=ix).loc[keep].round(10)
    delta.loc[initial[keep]] = np.nan
    return Grid(tuple(inputs), level.loc[keep], delta, ready[keep], seg[keep])


def energy_usd(ttf, eur):
    """Dollar price per MMBtu, with same-date NY EUR conversion and no roll jump."""
    px = ttf.join(eur.close.rename("fx"), how="inner")
    out = px[["close", "segment", "roll"]].copy()
    out["close"] = px.close * px.fx / 3.412
    dq = ttf.delta.fillna(0).cumsum().reindex(px.index).diff()
    miss = ttf.delta.isna().cumsum().reindex(px.index).diff().gt(0)
    out["delta"] = ((dq * px.fx + (px.close - dq) * px.fx.diff()) / 3.412).mask(miss)
    return out
