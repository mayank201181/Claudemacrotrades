"""As-of peer scan. This module receives no future return or excursion columns."""
from collections import defaultdict
from functools import lru_cache

import numpy as np
import pandas as pd

from research.c13.outcomes import change, iso, GAP
from .calendar_markets import CCY
from .prices import momentum, release_days
from .sample import days

EQUITY = dict(US="SPX", EA="SX5E", JP="NKY", AU="ASX200", CA="TSX", GB="FTSE",
              IN="NIFTY", CN="CSI300", KR="KOSPI", BR="BOVESPA", TW="TAIEX",
              SG="STI", MX="MXX", CH="SMI", TH="SET", MY="KLSE", ZA="JSE40",
              PH="PSEI", ID="JKSE", NZ="NZX50")
ALIASES = dict(N225="NKY", AS51="ASX200", GOLD_FUT="GOLD", SILVER_FUT="SILVER", TWSE="TAIEX")


def ticker(name):
    key = name.rsplit(":", 1)[-1]
    return ALIASES.get(key, key)


def indices(name, unit):
    code = ticker(name)
    if len(code) == 6 and code[:3] in CCY and code[3:] in CCY:
        regions = (CCY[code[:3]], CCY[code[3:]])
    elif unit == "bp":
        regions = ({"EU": "EA", "UK": "GB", "DE": "EA"}.get(code[:2], code[:2]),)
    else:
        return ()
    return tuple(EQUITY[r] for r in regions if r in EQUITY)


def crosses(series, unit):
    """Last nonzero crossing within five observed sessions. Equality is not a cross."""
    signs, _ = momentum(series, unit)
    signs = np.nan_to_num(signs).astype("int8")
    pos = np.arange(len(signs))
    last = np.maximum.accumulate(np.where(signs, pos, -1))
    return np.where((last >= 0) & (pos - last < 5), last, -1), signs


class Scan:
    """Take the latest available close on both tapes, never a future leg settlement."""
    def __init__(self, ctx):
        self.ctx = ctx
        self.data = {}
        self.common = lru_cache(maxsize=512)(self._common)
        self.leader = lru_cache(maxsize=10000)(self._leader)
        self.waiting = lru_cache(maxsize=10000)(self._waiting)

    def series(self, symbol):
        if symbol not in self.data:
            p = self.ctx.prices[symbol]
            d = p.index.to_numpy("datetime64[D]").astype(int)
            self.data[symbol] = (d, p.to_numpy(), release_days(self.ctx, symbol).astype(int),
                                 *crosses(p, self.ctx.units[symbol]))
        return self.data[symbol]

    def _leader(self, symbol, day, side):
        d, _, release, last, sign = self.series(symbol)
        i = release.searchsorted(day, side="right") - 1
        if i < 9 or day - d[i] > 7 or d[i] - d[i-9] > 21:
            return None
        j = last[i]
        if j >= 0 and sign[j] == -side:
            return d[j]
        return None

    def _waiting(self, symbol, day, side):
        """A leader requires the focus still on its original side of MA5."""
        d, p, release, last, sign = self.series(symbol)
        i = release.searchsorted(day, side="right") - 1
        if i < 9 or day - d[i] > 7 or d[i] - d[i-9] > 21:
            return None
        if last[i] >= 0 and sign[last[i]] == -side:
            return False
        return bool(side * (p[i] - p[i-4:i+1].mean()) > 1e-12)

    def _common(self, a, b):
        da, va, ra, *_ = self.series(a)
        db, vb, rb, *_ = self.series(b)
        # Match the published Trend definition: align one-day changes by
        # end date. Do not fill a holiday with zero, or use a later release.
        d, i, j = np.intersect1d(da[1:], db[1:], assume_unique=True, return_indices=True)
        x = change(va[i], va[i+1], self.ctx.units[a])
        y = change(vb[j], vb[j+1], self.ctx.units[b])
        return d, np.maximum(ra[i+1], rb[j+1]), x, y

    def correlation(self, a, b, day):
        d, released, x, y = self.common(*sorted((a, b)))
        i = released.searchsorted(day, side="right") - 1
        if i < 59 or day - d[i] > 7 or np.diff(d[i-59:i+1]).max() > GAP:
            return None
        p, q = x[i-59:i+1], y[i-59:i+1]
        p, q = p - p.mean(), q - q.mean()
        scale = np.sqrt((p @ p) * (q @ q))
        return (p @ q) / scale if scale > 0 else None


def exposures(frame, maps, joint):
    """Expand a joint to two signed legs without counting its outcomes twice."""
    leg = frame.role.eq("joint")
    date_field = "known_date" if "known_date" in frame else "entry_date"
    columns = ["tab", date_field, "bar_utc", "map", "direction", "band"]
    single = frame.loc[~leg, columns]
    pair = frame.loc[leg, columns]
    terms = joint.loc[pair.index]
    parts = [single] + [pair.assign(map=terms["map_" + k], direction=terms["side_" + k])
                        for k in ("a", "b")]
    rows = pd.concat(parts)
    rows["symbol"] = rows["map"].map(maps.outcome)
    rows["day"] = days(rows[date_field])
    # No same-day EOD peer signal or settlement at an intraday C13 entry.
    rows["cut"] = rows.day - rows.bar_utc.notna().astype(int)
    return rows[rows.direction.ne(0)]


def scan(frame, maps, joint, ctx):
    """Five weekdays of published C13 extremes. New reading changes are targets only."""
    rows = exposures(frame, maps, joint)
    active = defaultdict(set)
    equity = defaultdict(set)
    index_names = set(EQUITY.values())
    for r in rows.loc[~rows.band.isin(["change", "<60"]), ["day", "tab", "direction", "symbol"]].drop_duplicates().itertuples():
        if r.symbol in ctx.prices:
            active[r.day, r.tab, r.direction].add(r.symbol)
            if ticker(r.symbol) in index_names:
                equity[r.day, ticker(r.symbol), r.direction].add(r.symbol)

    engine = Scan(ctx)

    @lru_cache(maxsize=4096)
    def candidates(day, group, side, is_index):
        book = equity if is_index else active
        recent = np.busday_offset(np.datetime64(int(day), "D"), -4, roll="backward").astype(int)
        possible = set().union(*(book.get((d, group, side), ()) for d in range(recent, day+1)))
        return {s for s in possible if engine.leader(s, day, side) is not None}

    @lru_cache(maxsize=10000)
    def best(symbol, tab, side, day):
        potential = candidates(day, tab, side, False).copy()
        for idx in indices(symbol, ctx.units[symbol]):
            potential.update(candidates(day, idx, side, True))
        result = None
        for s in sorted(potential):
            if ticker(s) == ticker(symbol):
                continue
            corr = engine.correlation(symbol, s, day)
            if corr is not None and corr >= 0.5 and (result is None or corr > result[0]):
                result = (corr, s, iso(engine.leader(s, day, side)))
        return result

    # A turn on either focal leg precludes catalyst 5 on the joint.
    values = {}
    blocked, missing = set(), set()
    eligible = rows[rows.index.isin(frame.index[frame.turn.eq(0)])]
    fields = ["symbol", "tab", "direction", "cut"]
    for event, symbol, tab, side, cut in eligible.sort_values(["symbol", "cut"])[fields].itertuples(name=None):
        if event in blocked:
            continue
        waiting = engine.waiting(symbol, cut, side) if symbol in ctx.prices else None
        if not waiting:
            (missing if waiting is None else blocked).add(event)
            values.pop(event, None)
            continue
        if event in missing:
            continue
        found = best(symbol, tab, side, cut)
        if found and (event not in values or found[0] > values[event][0]):
            values[event] = (*found, symbol)
    out = pd.DataFrame.from_dict(values, orient="index", columns=["rho", "lead", "cross_date", "focal"])
    out = out.reindex(frame.index)
    out["peer"] = np.where(frame.turn.isin([0, 1]), out.lead.notna().astype(int), -1)
    out.loc[list(missing - blocked), "peer"] = -1
    return out
