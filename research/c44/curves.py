"""Contract identity, additive links and exact common-date decompositions."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .inputs import END, RANKS, MON, _calendar_grid, stage

OIL = "USD/bbl"
HUB = "USD/MMBtu"
EU = "EUR/MWh"
MWH = 3.412141633
# US product marks here are always per barrel.
RULES = {
    "WTI": (OIL, .06, .10), "BRENT": (OIL, .06, .10), "NG": (HUB, .012, .01),
    "TTF": (EU, .18, .10), "ICE": (EU, .18, .10),
    "RB": (OIL, .004*42, .003*42), "HO": (OIL, .004*42, .003*42),
}
FLOOR = {OIL: .05, HUB: .005, EU: .05}
TENORS = (2, 6, 12)
FUELS = ("WTI", "BRENT", "RB", "HO", "NG", "TTF")
CRACKS = ("HO_WTI", "RB_WTI")
BASIS = ("BRENT_WTI", "TTF_NG")
WINTER = ("NG_JF", "NG_MA", "TTF_JF", "TTF_MA")
SPREADS = tuple(f"{s}_1_{k}" for s in FUELS for k in TENORS) + WINTER + CRACKS + BASIS


def scale(s, floor):
    """Exactly the preceding 21 measured steps. Ineligible steps do not enter."""
    observed = s.dropna().abs()
    trailing = (observed.rolling(21, min_periods=21).mean()*1.2533).reindex(s.index)
    return trailing.ffill().shift().clip(lower=floor)


@dataclass
class Market:
    key: str
    f: pd.DataFrame
    unit: str
    cost: float
    floor: float
    asset: str = "energy"
    legs: dict[str, float] = field(default_factory=dict)
    clock: str = "NYMEX 14:30 New York or completed daily mark"
    source: str = ""

    def __post_init__(self):
        ix = self.f.index
        if (not ix.is_unique or not ix.is_monotonic_increasing or ix.tz is not None
                or (ix.dayofweek >= 5).any() or ix.max() > END):
            raise ValueError(f"Bad calendar {self.key}")
        if "known" not in self.f:
            self.f["known"] = ix
        if "roll" not in self.f:
            self.f["roll"] = False
        if "before" not in self.f:
            self.f["before"] = ix.to_series().shift()
        if "segment" not in self.f:
            self.f["segment"] = self.key
        if "contract" not in self.f:
            self.f["contract"] = ""
        if "switches" not in self.f:
            self.f["switches"] = self.f.roll.astype(int)
        self.f["normal"] = scale(self.f.move, self.floor)
        if self.asset == "energy":
            # A stale block must not import its last winter's denominator.
            measured = self.f.index.to_series().where(self.f.move.notna())
            oldest = measured.dropna().shift(20).reindex(ix).ffill().shift()
            self.f["normal"] = self.f.normal.where((ix.to_series()-oldest).dt.days.le(49))
        self.f["z"] = self.f.move / self.f.normal

    @classmethod
    def other(cls, key, f):
        meta = f.attrs
        return cls(key, f.loc[:END].copy(), meta["unit"], meta["cost"], meta["floor"],
                   meta["asset"], clock=meta["clock"], source=meta["source"])


def link(px, months, rank, source, *, ids=None, incoming=None):
    """Always pay today's delivery against its own previous quote on a roll."""
    ix = px.index
    today = px[rank]
    if ids is None:
        code = pd.Series((months+rank-1).astype(str), index=ix)
        distance = pd.Series(months.asi8, index=ix).diff()
        same, bridge = distance.eq(0), distance.eq(1)
    else:
        code = ids[rank].astype("Int64").astype(str)
        same = ids[rank].eq(ids[rank].shift())
        bridge = (ids[rank].eq(ids[rank+1].shift()) if rank+1 in ids
                  else pd.Series(False, index=ix))
    switch = ~same & code.shift().notna()
    alt = px[rank+1].shift() if rank+1 in px else pd.Series(np.nan, index=ix)
    if incoming is not None:
        bridge &= incoming.reindex(ix).sub(today).abs().le(.00001)
    prior = today.shift().where(same, alt.where(bridge))
    valid = ix.to_series().diff().dt.days.le(7) & today.shift().notna()
    out = pd.DataFrame({"close": today, "move": (today-prior).where(valid), "roll": switch,
                        "contract": code, "segment": source, "before": ix.to_series().shift()})
    out["known"] = ix + (pd.offsets.BDay() if source == "GLBX UTC" else pd.Timedelta(0))
    return out


def strip(px, months, source, *, ids=None, incoming=None):
    front = link(px, months, 1, source, ids=ids, incoming=incoming)
    out = {1: front}
    for k in TENORS:
        b = link(px, months, k, source, ids=ids)
        f = front.copy()
        f["close"] = front.close - b.close
        f["move"] = front.move - b.move
        f["a"], f["b"] = front.move, -b.move
        f["contract"] = front.contract + "/" + b.contract
        f["roll"] = front.roll | b.roll
        f["switches"] = front.roll.astype(int) + b.roll.astype(int)
        out[k] = f
    return out


def _joined(frames):
    parts = [f for f in frames if len(f)]
    x = pd.concat(parts)
    if not x.index.is_unique or not x.index.is_monotonic_increasing:
        raise ValueError("Price source overlap")
    # A change of source is never itself a price move.
    swap = x.segment.ne(x.segment.shift()) & x.segment.shift().notna()
    x.loc[swap, "roll"] = True
    x.loc[swap, "move"] = np.nan
    return x


def _marks(frame, price, factor, tolerance):
    ok = frame.close.sub(price.close.reindex(frame.index)*factor).abs().le(tolerance)
    for field in ("open", "high", "low"):
        frame[field] = price[field].reindex(frame.index).mul(factor).where(ok)


def _ranked(e, p, symbol, ix, root, calendar):
    quotes = e._yahoo_bars(root, p["y"])
    near = e._delivery(calendar, ix)
    named = pd.DataFrame({k: e._traded(quotes, root, near+k-1, ix) for k in RANKS})
    named_front = named[1].copy()
    named[1] = p["y"][root+"=F"].close.reindex(ix)
    return named, named_front


def _build_us(e, p, key):
    root = e.ROOTS[key]
    c = p["cal"][root]
    y = p["y"][root+"=F"]
    o = p["eia"][key].dropna(subset=["f1"])
    mult = 42 if key in ("HO", "RB") else 1
    a = p["us"][key].reindex(o.index).copy()
    if key == "NG":
        named = p["ranked"]["NG"].reindex(o.index)
        tol = e._eia_tolerance("NG", o)
        keep = named[1].sub(o.f1).abs().le(tol) & named[2].sub(o.f2).abs().le(tol)
        a = named.where(keep, axis=0).combine_first(a).reindex(o.index)
    for k in (1, 2, 3):
        a[k] = o[f"f{k}"]
    early = strip(a*mult, e._delivery(c, a.index), "EIA and named strip")
    _marks(early[1], y, mult, e._eia_tolerance(key, o)*mult)
    ix = y.loc[y.index > o.index.max()].index
    b, named_front = _ranked(e, p, key, ix, root, c)
    if key == "NG":
        named = p["ranked"][key].reindex(ix)
        ok = named[1].sub(b[1]).abs().le(.0051)
        named_front = named[1]
        for k in RANKS[1:]:
            b[k] = named[k].where(ok).combine_first(b[k])
    late = strip(b*mult, e._delivery(c, ix), "NYMEX and named strip", incoming=named_front*mult)
    _marks(late[1], y, mult, 1e-5)
    pieces = {k: [early[k], late[k]] for k in (1, *TENORS)}
    if key == "WTI":
        # Both legs use the same midnight UTC bin. Keep settlement data on
        # the front outright and through 5 April 2024 for the short spread.
        for k in TENORS:
            start = "2024-04-06" if k == 2 else "2023-10-20"
            ix = o.index.union(y.index[y.index > o.index.max()])
            ix = ix[(ix >= start) & (ix < "2026-01-01")]
            months = e._delivery(c, ix)
            z = pd.DataFrame({r: e._traded(p["glbx"], "CL", months+r-1, ix) for r in RANKS})
            utc = strip(z, months, "GLBX UTC")[k]
            pieces[k] = [early[k].loc[early[k].index < start], utc, late[k].loc["2026":]]
    return {k: _joined(v) for k, v in pieces.items()}


def _build_brent(e, p):
    c = p["cal"]["BRN"]
    y = p["y"]["BZ=F"]
    a = p["co"]
    original = strip(a, e._delivery(c, a.index), "ICE CO")
    ix = y.index[y.index > a.index.max()]
    x, incoming = _ranked(e, p, "BRENT", ix, "BZ", c)
    ext = p["extension"]
    for k in (2, 3, 6, 7):
        x[k] = ext[k].reindex(ix).combine_first(x[k])
    # CO2 at the previous close is the incoming front only on an
    # independently matched CO1 day or on a named BZ agreement.
    incoming = ext[1].reindex(ix).combine_first(incoming)
    late = strip(x, e._delivery(c, ix), "BZ with named or verified CO strip", incoming=incoming)
    _marks(original[1], y, 1, .00001)
    _marks(late[1], y, 1, .00001)
    return {k: _joined([original[k], late[k]]) for k in original}


def _build_ttf(e, p):
    raw = p["ric"]
    f = raw["TTFFM"].loc["2010":]
    months = f.index.to_period("M")+1
    named = pd.DataFrame({k: v.close for k, v in raw.items() if k[3:].isdigit()}).reindex(f.index)
    a = pd.DataFrame({k: e._select(named, (months+k-1).strftime("TTF%m%y")) for k in RANKS})
    if a[1].sub(f.close).abs().dropna().gt(1e-8).any():
        raise ValueError("Eikon contract assignment")
    a.loc[a[1].isna(), :] = np.nan
    a[1] = f.close
    early = strip(a, months, "Eikon next calendar month")
    _marks(early[1], f, 1, 1e-8)
    y = p["y"]["TTF=F"]
    b = p["ranked"]["TTF"].copy()
    b.loc[b[1].sub(y.close.reindex(b.index)).abs().gt(.05), :] = np.nan
    late = strip(b, e._delivery(p["cal"]["TTF"], b.index), "NYMEX TG archive")
    _marks(late[1], y, 1, .001)
    return {k: _joined([early[k], late[k]]) for k in early}


def winter(e, p, symbol, month, calendar):
    """One named winter vintage per year, June through expiry of the first leg."""
    x = p["gas"][symbol]
    leg = pd.PeriodIndex.from_fields(year=calendar.year.to_numpy() + (calendar.month >= 6).astype(int),
                         month=np.full(len(calendar), month), freq="M")
    if not np.array_equal(leg.year, calendar.year + (calendar.month >= 6).astype(int)):
        raise ValueError("Unexpected winter year")
    a = e._select(x.reindex(calendar), e._names(symbol, leg))
    b = e._select(x.reindex(calendar), e._names(symbol, leg+1))
    last = p["cal"][symbol].reindex(leg).to_numpy()
    valid = (calendar <= last) & ((calendar.month >= 6) | (calendar.month < month))
    arm = pd.Series(leg.astype(str), index=calendar)
    prev = calendar.to_series().shift()
    ok = arm.eq(arm.shift()) & (calendar.to_series()-prev).dt.days.le(7)
    f = pd.DataFrame({"close": a-b, "move": (a-b).diff().where(ok), "a": a.diff().where(ok),
                      "b": -b.diff().where(ok), "contract": arm+"/"+(leg+1).astype(str),
                      "before": prev, "segment": arm})
    f.loc[~valid, ["close", "move", "a", "b"]] = np.nan
    f.loc[f.close.shift().isna(), "move"] = np.nan
    return f


def combine(a, b, key, fx=None):
    """Calendar intersection with exactly the same two endpoints on every leg."""
    ix = a.f.index.intersection(b.f.index)
    if fx is not None:
        ix = ix.intersection(fx.f.index)
    x, y = a.f.loc[ix], b.f.loc[ix]
    z = pd.DataFrame(index=ix)
    prev = ix.to_series().shift()
    def between(m, column):
        # Account for any intervening holiday observed by just one leg.
        underlying = m.f[column]
        count = underlying.isna().astype(int).cumsum().reindex(ix)
        return underlying.fillna(0.).cumsum().reindex(ix).diff().where(count.diff().eq(0))

    align = (ix.to_series()-prev).dt.days.le(7)
    dx, dy = between(a, "move"), between(b, "move")
    z["before"] = prev
    z["known"] = pd.concat([x.known, y.known], axis=1).max(axis=1)
    z["switches"] = between(a, "switches").fillna(0) + between(b, "switches").fillna(0)
    z["roll"] = z.switches.gt(0)
    z["contract"] = x.contract+"/"+y.contract
    z["segment"] = x.segment+"/"+y.segment
    z["close"] = x.close-y.close
    z["a"], z["b"] = dx, -dy
    cost = a.cost + b.cost
    legs = {a.key: a.cost, b.key: b.cost}
    if fx is not None:
        eur = fx.f.loc[ix]
        change = between(fx, "change")
        align &= change.notna()
        z["close"] = x.close*eur.close/MWH-y.close
        z["a"] = dx*eur.close.shift()/MWH
        z["fx"] = x.close*change/MWH
        z["known"] = pd.concat([z.known, eur.known], axis=1).max(axis=1)
        # Dollar-equivalent allowances include the conversion spread.
        cost, legs = .08+b.cost, {a.key: .07, b.key: b.cost, "EURUSD": .01}
    parts = ["a", "b"] + ([] if fx is None else ["fx"])
    z["move"] = z[parts].sum(axis=1, min_count=len(parts)).where(align)
    return Market(key, z, b.unit, cost, FLOOR[b.unit], legs=legs,
                  clock="After both marks" + (" and 17:00 NY FX" if fx else ""),
                  source=" + ".join(legs))


def build(p, work, eur):
    e = stage(work)
    out = {}
    for key in (*FUELS, "ICE"):
        if key == "BRENT":
            curve = _build_brent(e, p)
        elif key == "TTF":
            curve = _build_ttf(e, p)
        elif key == "ICE":
            curve = strip(p["ice"], None, "ICE TFM instruments", ids=p["ids"])
        else:
            curve = _build_us(e, p, key)
        unit, cost, floor = RULES[key]
        for n, f in curve.items():
            name = key if n == 1 else f"{key}_1_{n}"
            legs = {} if n == 1 else {key+"1": cost, key+str(n): 2*cost}
            out[name] = Market(name, f, unit, cost if n == 1 else 3*cost,
                               floor if n == 1 else FLOOR[unit], legs=legs,
                               clock=("ICE Europe daily UTC bin" if key == "ICE" else
                                      "Europe EOD or NYMEX completed session" if key in ("BRENT", "TTF")
                                      else "NY 14:30 or GLBX UTC +1 weekday" if key == "WTI" and n > 1
                                      else "NYMEX 14:30 NY or completed daily mark"),
                               source=" | ".join(f.segment.unique()))
    for symbol in ("NG", "TTF"):
        for month, pair in [(1, "JF"), (3, "MA")]:
            unit, cost, _ = RULES[symbol]
            key = symbol+"_"+pair
            frame = winter(e, p, symbol, month, p["ranked"][symbol].index)
            out[key] = Market(key, frame, unit, 4*cost, FLOOR[unit],
                              legs={symbol+letter: 2*cost for letter in pair},
                              source="Dated NYMEX delivery months")
    for pair in (*BASIS, *CRACKS):
        a, b = pair.split("_")
        out[pair] = combine(out[a], out[b], pair, eur if a == "TTF" else None)
    return out


def hours(p, panel):
    out = {}
    for key, x in p["hours"].items():
        ref = panel[key]
        mult = 42 if key in ("RB", "HO") else 1
        # Half an hour on each side. Exclude every generic roll session.
        f = ref.f[["close", "roll", "switches", "contract", "segment", "known"]].copy()
        f["move"] = (x.close-x.open).mul(mult).reindex(f.index).mask(f.roll)
        out[key+"_10ET"] = Market(key+"_10ET", f, ref.unit, ref.cost, ref.floor,
                                  clock="10:00–11:00 New York", source="Yahoo H1")
    return out
