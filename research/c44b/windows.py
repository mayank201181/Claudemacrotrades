"""Causal event clock, roll-neutral paths and fixed delivery windows."""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np
import pandas as pd

from sources import END
from tapes import EARLY, START, SPLIT, hh_raw

DAY = pd.Timedelta(days=1)
SEASONS = np.array(["DJF", "MAM", "JJA", "SON"])
CENTS = (20, 50, 100)


@dataclass
class Window:
    key: str
    unit: str
    horizon: int
    base: float
    f: pd.DataFrame
    path: np.ndarray             # cumulative narrowing, columns 1 through horizon
    costs: np.ndarray            # total round trip if liquidated at each close
    dates: np.ndarray            # outcome dates by session
    contracts: np.ndarray
    front: np.ndarray            # cumulative contribution of the near leg

    def subset(self, mask):
        mask = np.asarray(mask)
        return Window(self.key, self.unit, self.horizon, self.base, self.f.loc[mask].copy(),
                      *(a[mask] for a in (self.path, self.costs, self.dates, self.contracts, self.front)))


def era(index):
    ix = pd.DatetimeIndex(index)
    return np.where(ix < START, 0, np.where(ix < SPLIT, 1, 2))


def events(f, which="fall"):
    side = f.z.le(-2) if which == "fall" else f.z.ge(2)
    return side & f.prior.gt(0) & f.z.notna()


def signal(m):
    """Keep the observed front premium before the shock. Delay UTC bins."""
    raw = m.f
    ix = raw.index
    s = raw[["z", "normal", "move", "close", "contract", "segment", "known"]].copy()
    s["prior"] = raw.close.shift()
    s["obs"] = ix
    s["bucket"] = (2*raw.move.shift().rolling(5).sum().gt(0).astype(int)
                   + raw.normal.gt(raw.normal.rolling(252, min_periods=63).median().shift()).astype(int))
    s.loc[raw.move.shift().rolling(5).sum().isna()
          | raw.normal.rolling(252, min_periods=63).median().shift().isna(), "bucket"] = 4
    s["month"] = ix.month
    s["delivery"] = pd.to_numeric(s.contract.str.slice(5, 7), errors="coerce")
    # The UTC candle can incorporate NY evening trades. Give it a weekday to
    # become public before applying the usual additional session to entry.
    pos = ix.searchsorted(s.known)
    anchor = ix[np.minimum(pos, len(ix)-1)]
    use = (pos < len(ix)) & ((anchor-s.known).dt.days <= 4)
    s["anchor"] = anchor
    s = s.loc[use].sort_values("known", kind="stable").drop_duplicates("anchor", keep="last")
    x = s.set_index("anchor").reindex(ix)
    x.index.name = "date"
    x["era"] = era(ix)
    x["season"] = SEASONS[(ix.month % 12)//3]
    x["entry"] = ix.to_series().shift(-1)
    x["held"] = raw.contract.shift(-1)
    if ((x.known > ix) | (x.known >= x.entry)).any():
        raise ValueError("Information clock exceeds entry")
    return x


def shifted(array, h):
    return np.column_stack([array.shift(-j-1).to_numpy() for j in range(1, h+1)])


def complete(m, f, path, costs, dates, pairs, near, length, base, old=False):
    """Require every intermediate mark. A censored window never has a payoff."""
    h = path.shape[1]
    ix = f.index
    end = pd.Timestamp("1999-12-31") if old else END
    i = np.arange(len(f))
    j = np.maximum(length-1, 0)
    f["planned"] = length
    f["exit"] = pd.to_datetime(dates[i, j])
    f["days_seen"] = np.isfinite(path).sum(axis=1)
    f["reason"] = np.select(
        [length <= 0, f.entry.isna(), f.exit.isna() | f.exit.gt(end),
         era(f.exit) != era(ix), (f.exit-f.entry).dt.days > 2*length+5,
         ~np.isfinite(path[i, j]) | ~np.isfinite(costs[i, j])],
        ["no pre-expiry holding day", "no entry", "right censored", "era boundary",
         "calendar gap", "missing link or leg"], default="complete")
    ok = f.reason.eq("complete")
    f["gross"] = np.where(ok, path[i, j], np.nan).round(12)
    f["cost"] = np.where(ok, costs[i, j], np.nan).round(12)
    f["net"] = (f.gross-f.cost).round(12)
    f["hit"] = f.net.gt(0).where(ok)
    f["near_effect"] = np.where(ok, near[i, j], np.nan).round(12)
    f["far_effect"] = (f.gross-f.near_effect).round(12)
    f.loc[length <= 0, "exit"] = pd.NaT
    w = Window(m.key, m.unit, h, base, f, path, costs, dates, pairs, near)
    return w.subset((ix >= (EARLY if old else START)) & (ix <= end))


def rolling(m, h=20, old=False):
    raw = m.f
    f = signal(m)
    ix = f.index
    steps = shifted(raw.move, h)
    path = -np.cumsum(steps, axis=1)
    near = -np.cumsum(shifted(raw.a, h), axis=1)
    costs = m.cost*(1+np.cumsum(shifted(raw.switches, h), axis=1)/2)
    costs[np.isnan(path)] = np.nan
    pairs = shifted(raw.contract, h)
    dates = shifted(ix.to_series(), h)
    return complete(m, f, path.round(12), costs.round(12), dates, pairs, near,
                    np.full(len(ix), h), m.cost, old)


def fixed(m, mode="entry", h=20, named=None):
    """Fix the pair at *entry*. Do not treat a last observed price as expiry."""
    reader, cal, px = hh_raw() if named is None else named
    f = signal(m)
    ix = f.index
    entry_pos = np.arange(len(ix))+1
    entry = ix[entry_pos.clip(max=len(ix)-1)]
    nearby = reader._delivery(cal, entry)
    if mode == "entry":
        prompt, far, base = nearby, nearby+5, .036
    else:
        month = int(mode)
        prompt = pd.PeriodIndex.from_fields(year=(entry.year+(entry.month >= 6).astype(int)).to_numpy(),
                                             month=np.full(len(ix), month), freq="M")
        far, base = prompt+(4-month), .048
    expiry = pd.DatetimeIndex(cal.reindex(prompt).values)
    if expiry.isna().any():
        raise ValueError("Unknown requested delivery")
    cap = np.where(expiry <= ix[-1], ix.searchsorted(expiry)-1-entry_pos, h)
    length = np.minimum(h, np.maximum(0, cap))
    f["held"] = prompt.astype(str)+"/"+far.astype(str)
    f["expiry"] = expiry
    f["front_at_entry"] = nearby.month
    f["exit_cap"] = np.where(cap < h, "before expiry", "horizon")
    all_dates = shifted(ix.to_series(), h)
    pairs = np.tile(f.held.to_numpy()[:, None], (1, h))
    quotes = px.reindex(ix)
    q = np.pad(quotes.to_numpy(float), ((0, 1), (0, 1)), constant_values=np.nan)
    rows = (entry_pos[:, None]+np.arange(h+1)).clip(max=len(ix))
    # get_indexer returns -1 for an absent instrument. The padded last column
    # is always missing. No promotion of a later delivery is possible.
    a, b = [q[rows, quotes.columns.get_indexer(k)[:, None]] for k in (prompt, far)]
    gap = np.pad(ix.to_series().diff().dt.days.to_numpy(), (0, 1), constant_values=np.nan)
    absent = (~np.isfinite(a) | ~np.isfinite(b) | (gap[rows] > 7))
    absent[:, 0] = ~np.isfinite(a[:, 0]) | ~np.isfinite(b[:, 0])
    censored = np.maximum.accumulate(absent, axis=1)[:, 1:] | (np.arange(h) >= length[:, None])
    near = a[:, :1]-a[:, 1:]
    gross = near+b[:, 1:]-b[:, :1]
    gross[censored] = np.nan
    near[censored] = np.nan
    costs = np.where(censored, np.nan, base)
    return complete(m, f, gross.round(12), costs, all_dates, pairs, near, length, base)


def episodes(f):
    """Connected components of overlapping open intervals, never by P&L."""
    ordered = f.sort_index()
    if ordered.empty:
        return pd.Series(dtype=int, index=ordered.index)
    if not ordered.entry.is_monotonic_increasing:
        raise ValueError("Non-monotone entries")
    boundary = ordered.entry.ge(ordered.exit.cummax().shift())
    boundary.iloc[0] = True
    return boundary.astype(int).cumsum()


def adverse(path):
    """All numbers in cents. Path is positive for narrowing, excluding entry."""
    p = (np.asarray(path, float)*100).round(9)
    if len(p) != 20 or not np.isfinite(p).all():
        raise ValueError("Need twenty complete settlements")
    before = p[:19]
    worst = int(np.argmin(np.r_[0., before]))
    result = dict(mae=max(0., -before.min()), worst_day=worst,
                  mae_through_20=max(0., -p.min()), favorable=max(0., before.max()),
                  gross=p[-1])
    for threshold in CENTS:
        loss = np.flatnonzero(before <= -threshold)
        win = np.flatnonzero(p >= threshold)
        gain = np.flatnonzero(p > 0.)
        result[f"day_{threshold}"] = loss[0]+1 if len(loss) else np.nan
        result[f"touch_{threshold}"] = int(bool(len(loss)))
        result[f"first_{threshold}"] = int(bool(len(loss)) and (not len(win) or loss[0] < win[0]))
        result[f"before_gain_{threshold}"] = int(bool(len(loss)) and (not len(gain) or loss[0] < gain[0]))
    return result


def roll_audit(m, target):
    x = m.f
    change = x.segment.ne(x.segment.shift()) & x.segment.shift().notna()
    same_vintage = x.contract.str.slice(0, 7).eq(x.contract.shift().str.slice(0, 7))
    reset = ~same_vintage & x.contract.shift().notna() & x.segment.eq("NG named winter")
    take = x.roll | change | reset
    reason = np.select([change, reset, x.move.isna()],
                       ["source reset, excluded", "new winter, excluded", "missing bridge, excluded"],
                       default="switch jump removed, same deliveries repriced")
    return pd.DataFrame(dict(target=target, date=x.index, known=x.known, before=x.contract.shift(),
                             after=x.contract, source=x.segment, action=reason))[take].reset_index(drop=True)
