"""Independent C01 point estimates. The only model specification is definitions.md.

Reads normalized CSVs and an explicit list of keys. There is no grid discovery,
search, classification, randomization, or comparison against existing results.
"""
from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

CUTOFF = np.datetime64("2026-12-14T14:50:24", "ns")
SPLITS = {
    "is": ("2000-01-01", "2014-12-31"),
    "validation": ("2015-01-01", "2021-12-31"),
    "holdout": ("2022-01-01", "2026-12-14"),
}
COLUMNS = (
    "cell", "n", "members",
    "atr_mean", "atr_median", "atr_hit", "atr_p05", "atr_p95",
    "unit_mean", "unit_median", "unit_hit", "unit_p05", "unit_p95",
    "ev_gross", "ev_net", "delta_atr", "delta_unit", "delta_ev",
)


def table(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, float_precision="round_trip", keep_default_na=False,
                       na_values=[""], encoding="utf-8-sig")


def days(s) -> np.ndarray:
    return np.asarray(s, dtype="datetime64[D]")


def times(s) -> np.ndarray:
    return pd.to_datetime(s, format="mixed", utc=True).to_numpy(dtype="datetime64[ns]")


def segments(d: np.ndarray) -> np.ndarray:
    return np.cumsum(np.r_[True, np.diff(d) > np.timedelta64(7, "D")])


def rolling(a: np.ndarray, seg: np.ndarray, span: int, operation: str) -> np.ndarray:
    """Right-aligned, complete windows only. No window crosses a price reset."""
    r = getattr(pd.Series(a).rolling(span), operation)().to_numpy()
    if len(a) >= span:
        r[span - 1:][seg[span - 1:] != seg[:len(a) - span + 1]] = np.nan
    return r


def change(a: np.ndarray, seg: np.ndarray, lag: int) -> np.ndarray:
    r = np.full(len(a), np.nan)
    r[lag:] = np.where(seg[lag:] == seg[:-lag], a[lag:] - a[:-lag], np.nan)
    return r


@dataclass
class Events:
    """A backward join on publication time, with a separate staleness clock."""
    available: np.ndarray
    value: np.ndarray
    origin: np.ndarray | None = None
    age_limit: int | None = None

    def at(self, cuts: np.ndarray, sessions: np.ndarray) -> np.ndarray:
        out = np.full(len(cuts), np.nan)
        if not len(self.available):
            return out
        if np.isnat(self.available).any() or np.any(self.available[1:] < self.available[:-1]):
            raise ValueError("Invalid publication times")
        i = np.searchsorted(self.available, cuts, side="right") - 1
        good = (i >= 0) & ~np.isnat(cuts)
        if self.age_limit is not None:
            good &= (sessions - self.origin[i]) <= np.timedelta64(self.age_limit, "D")
        out[good] = self.value[i[good]]
        return out


def from_publications(frame: pd.DataFrame, series: str) -> Events:
    if series in ("DXY", "VIX"):
        frame = frame.sort_values("date", kind="stable")
        origin = days(frame.date)
        price = frame.close.to_numpy(float)
        seg = segments(origin)
        if series == "DXY":
            value = change(price, seg, 63)
        else:
            value = price - rolling(price, seg, 252, "median")
        life = 7
    else:
        value = frame.value.to_numpy(float)
        if series == "fed":
            origin = days(frame.release)
            life = 120
        else:
            month = np.asarray(frame.reference, dtype="datetime64[M]")
            origin = (month + 1).astype("datetime64[D]") - 1
            life = 100
    available = times(frame.available_utc)
    order = np.lexsort((origin, available))
    return Events(available[order], value[order], origin[order], life)


def positioning(frame: pd.DataFrame) -> Events:
    """Update the published window by release batch. A revision never backfills history."""
    f = frame.sort_values(["release_date", "report_date"], kind="stable")
    history = {}
    events = []
    for released, batch in f.groupby("release_date", sort=True):
        for row in batch.itertuples(index=False):
            end_week = int(np.datetime64(row.week_end, "D").astype(int))
            history[end_week] = float(row.net) * float(row.orientation)
        observed = [history.get(w, np.nan) for w in range(end_week - 155 * 7, end_week + 1, 7)]
        z = np.nan
        if np.isfinite(observed).all():
            sigma = np.std(observed, ddof=1)
            if sigma > 0:
                z = (observed[-1] - np.mean(observed)) / sigma
        events.append((released, z, row.report_date))
    # Admission requires release < session date AND release < UTC date.
    return Events(days([r for r, _, _ in events]) + 1,
                  np.array([v for _, v, _ in events], dtype=float),
                  days([t for _, _, t in events]), 14)


class Sources:
    def __init__(self, root: Path):
        self.root = root
        self.meta = {r.asset: r for r in table(root / "inventory.csv").itertuples(index=False)}

    @cached_property
    def history(self):
        names = ("growth_us", "growth_oecd", "inflation", "fed", "DXY", "VIX")
        return {k: from_publications(table(self.root / f"{k}.csv"), k) for k in names}

    @cached_property
    def policies(self):
        result = {}
        for currency, f in table(self.root / "rates.csv").groupby("currency"):
            t = times(f.available_utc)
            k = np.argsort(t, kind="stable")
            result[currency] = Events(t[k], f.rate.to_numpy(float)[k])
        return result

    @cached_property
    def reports(self):
        return {a: positioning(f) for a, f in table(self.root / "positions.csv").groupby("asset")}

    def masks(self, cuts: np.ndarray, dates: np.ndarray):
        y = {name: pub.at(cuts, dates) for name, pub in self.history.items()}
        masks = {("all", "all"): np.ones(len(dates), bool)}
        for key in ("growth_us", "growth_oecd", "inflation"):
            masks[key, "up"] = y[key] > 0
            masks[key, "down"] = y[key] < 0
        for region in ("us", "oecd"):
            for g in ("up", "down"):
                for p in ("up", "down"):
                    masks["quad_" + region, g + "_" + p] = (
                        masks["growth_" + region, g] & masks["inflation", p])
        masks["fed", "hiking"] = y["fed"] > 0
        masks["fed", "hold"] = y["fed"] == 0
        masks["fed", "cutting"] = y["fed"] < 0
        masks["dollar", "up"] = y["DXY"] > 0
        masks["dollar", "down"] = y["DXY"] < 0
        masks["vix", "above"] = y["VIX"] > 0
        masks["vix", "below"] = y["VIX"] < 0
        return masks


def wilder(high, low, close, seg):
    """Wilder ATR and exact midrank terciles. Restart when a range is unavailable."""
    atr = np.full(len(high), np.nan)
    tr = np.maximum(high - low, np.maximum(abs(high - np.roll(close, 1)),
                                            abs(low - np.roll(close, 1))))
    first = np.r_[True, seg[1:] != seg[:-1]]
    tr[first] = (high - low)[first]
    count = 0
    for i, current in enumerate(tr):
        if first[i]:
            count = 0
        if not np.isfinite(current):
            count = 0
            continue
        count += 1
        if count == 20:
            atr[i] = np.mean(tr[i - 19:i + 1])
        elif count > 20:
            atr[i] = atr[i - 1] + (current - atr[i - 1]) / 20.0
    tier = np.zeros(len(atr), np.int8)
    if len(atr) >= 250:
        windows = sliding_window_view(atr, 250)
        ok = np.isfinite(windows).all(axis=1)
        a = windows[ok]
        last = a[:, -1:]
        rank = ((a < last).sum(axis=1) + ((a == last).sum(axis=1) + 1) / 2.0) / 250
        tier[249:][ok] = 1 + (rank > 1 / 3).astype(int) + (rank > 2 / 3).astype(int)
    return atr, tier


def sma_sign(left, right):
    diff = left - right
    tied = np.abs(diff) <= 1e-12 * np.maximum(1, np.maximum(np.abs(left), np.abs(right)))
    return np.where(tied, 0., np.sign(diff))


def technicals(close, low, high, seg):
    raw = {f"ts{k}": np.sign(change(close, seg, k)) for k in (21, 63, 252)}
    raw["rev5"] = -np.sign(change(close, seg, 5))
    short = rolling(close, seg, 5, "mean")
    trend = sma_sign(short, rolling(close, seg, 35, "mean"))
    if np.isnan(low).all() and np.isnan(high).all():
        low = high = close
    floor = np.r_[np.nan, rolling(low, seg, 5, "min")[:-1]]
    ceiling = np.r_[np.nan, rolling(high, seg, 5, "max")[:-1]]
    active = np.isfinite(trend) & (trend != 0) & np.isfinite(close)
    aligned = sma_sign(close, short) * trend >= 0
    limit = np.where(trend > 0, floor, ceiling)
    through = (close - limit) * trend < 0
    away = active & ~aligned & np.isfinite(limit)
    raw["M0"] = np.where(active & aligned, trend, 0.)
    raw["M1"] = np.where(away & ~through, trend, 0.)
    raw["M2"] = np.where(away & through, trend, 0.)
    return raw


@dataclass
class Trades:
    t: np.ndarray
    data: np.ndarray
    uncond: np.ndarray


class Bars:
    """One instrument, ordered by its own session dates."""

    def __init__(self, src: Sources, asset: str, f: pd.DataFrame):
        f = f.sort_values("date", kind="stable")
        self.asset = asset
        self.info = src.meta[asset]
        self.session = days(f.date)
        if np.any(np.diff(self.session) <= np.timedelta64(0, "D")):
            raise ValueError(f"{asset} has non-unique dates")
        self.seg = segments(self.session)
        self.o, high, low, self.c = f[["open", "high", "low", "close"]].to_numpy(float).T
        self.atr, self.tier = wilder(high, low, self.c, self.seg)
        cuts = times(f.cut_utc)
        self.raw = technicals(self.c, low, high, self.seg)
        self.masks = src.masks(cuts, self.session)
        self.inactive = np.zeros(len(self.c))
        if self.info.asset_class == "FX":
            lhs, rhs = asset[:3], asset[3:]
            if lhs in src.policies and rhs in src.policies:
                self.raw["carry"] = np.sign(src.policies[lhs].at(cuts, self.session) -
                                            src.policies[rhs].at(cuts, self.session))
        if self.info.has_cot and asset in src.reports:
            known = np.minimum(self.session, cuts.astype("datetime64[D]"))
            z = src.reports[asset].at(known, self.session)
            self.raw["follow"] = np.where(np.abs(z) < 1.5, np.sign(z), 0.)
            self.raw["fade"] = np.where(np.abs(z) > 2, -np.sign(z), 0.)

    def eligible(self, h: int, split: str):
        """Eligibility at t, determined before applying any signal or regime."""
        if len(self.c) <= h:
            return np.empty(0, int)
        start, end = map(np.datetime64, SPLITS[split])
        exit_path = sliding_window_view(self.c[1:], h)
        entry = self.o[1:len(self.c) - h + 1]
        return np.flatnonzero(
            (self.session[:-h] >= start) & (self.session[h:] <= end) &
            (self.seg[:-h] == self.seg[h:]) &
            np.isfinite(self.atr[:-h]) & (self.atr[:-h] > 0) & (self.tier[:-h] > 0) &
            (entry != 0) & np.isfinite(entry) & np.isfinite(exit_path).all(axis=1))

    def orientation(self, variant: str, h: int, is_dates: np.ndarray):
        if variant not in ("M0", "M1", "M2"):
            return 1
        state = self.raw[variant]
        t = is_dates[state[is_dates] != 0]
        if not len(t):
            return 0
        along = state[t] * (self.c[t + h] - self.o[t + 1]) / self.atr[t]
        return -1 if along.mean() < 0 else 1


class Horizon:
    """Price paths at all eligible dates for a single h. Compute stops once per side."""

    def __init__(self, bars: Bars, h: int, split: str):
        self.bars = bars
        self.h = h
        self.t = t = bars.eligible(h, split)
        self.is_dates = t if split == "is" else bars.eligible(h, "is")
        self.by_side = {}
        if not len(t):
            return
        entry = bars.o[t + 1]
        paths = sliding_window_view(bars.c[1:], h)[t] - entry[:, None]
        a = bars.atr[t]
        r_unit = 1.5 * a
        cost = bars.info.cost_quote
        if pd.isna(cost):
            cost = a * bars.info.fallback_atr
        for side in (1, -1):
            signed = side * paths
            stopped = signed <= -r_unit[:, None]
            stopped[:, -1] = True
            first_exit = np.argmax(stopped, axis=1)
            gross_r = signed[np.arange(len(t)), first_exit] / r_unit
            net_r = gross_r - cost / r_unit
            full = signed[:, -1] - cost
            unit = full if bars.info.asset_class == "Rates" else 100 * full / np.abs(entry)
            self.by_side[side] = np.column_stack((full / a, unit, gross_r, net_r))

    def trade(self, variant: str) -> Trades | None:
        if not len(self.t):
            return None
        d = self.bars.orientation(variant, self.h, self.is_dates)
        side = d * self.bars.raw.get(variant, self.bars.inactive)[self.t]
        take = np.isfinite(side) & (side != 0)
        if not take.any():
            return None
        data = np.where((side[take] > 0)[:, None],
                        self.by_side[1][take], self.by_side[-1][take])
        return Trades(self.t[take], data, data.mean(axis=0))


def percentiles(v: np.ndarray, weights: np.ndarray | None):
    p = (0.5, 0.05, 0.95)
    if weights is None:
        return np.quantile(v, p, method="linear")
    order = np.argsort(v, kind="stable")
    w = weights[order]
    pos = np.cumsum(w) - w / 2
    pos = (pos - pos[0]) / (pos[-1] - pos[0])
    return np.interp(p, pos, v[order])


def summary(groups: list[tuple[np.ndarray, np.ndarray]]) -> list:
    if not groups:
        return [0, 0] + [np.nan] * (len(COLUMNS) - 3)
    # Groups are supplied in asset-name order, with rows in ascending time.
    values, controls = zip(*groups)
    m = len(values)
    v = np.concatenate(values)
    w = None if m == 1 else np.concatenate([np.full(len(a), 1 / (m * len(a))) for a in values])
    means = np.array([a.mean(axis=0) for a in values])
    pooled = means.mean(axis=0)
    delta = pooled - np.mean(controls, axis=0)
    hits = np.mean([(a[:, :2] > 0).mean(axis=0) for a in values], axis=0)
    result = [len(v), m]
    for j in range(2):
        median, p05, p95 = percentiles(v[:, j], w)
        result.extend((pooled[j], median, hits[j], p05, p95))
    return result + [pooled[2], pooled[3], delta[0], delta[1], delta[3]]


def read_bars(src: Sources, asset: str, split: str) -> Bars | None:
    path = src.root / "bars" / (asset + ".csv")
    if not path.is_file() or not path.stat().st_size:
        return None
    f = table(path)
    if split == "holdout":
        use = ((days(f.date) <= CUTOFF.astype("datetime64[D]")) &
               (times(f.cut_utc) <= CUTOFF))
    else:
        use = days(f.date) <= np.datetime64("2021-12-31")
    return Bars(src, asset, f.loc[use]) if use.any() else None


def run(root: Path, keys: Path, split: str, out: Path):
    with keys.open(encoding="utf-8-sig", newline="") as handle:
        requests = list(csv.DictReader(handle))
    src = Sources(root)
    by_class = defaultdict(list)
    for asset in sorted(src.meta):
        by_class[src.meta[asset].asset_class].append(asset)
    work = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for q in requests:
        h = int(q["h"])
        if h not in (5, 20, 60):
            raise ValueError("Unknown horizon")
        check = "|".join(q[k] for k in ("asset", "variant", "h", "regime", "bucket"))
        if check != q["cell"]:
            raise ValueError(f"Malformed key {q['cell']}")
        work[q["asset_class"]][h][q["variant"]].append(q)

    answer = {}
    for cls, horizons in work.items():
        panels = {}
        for name in by_class[cls]:
            panel = read_bars(src, name, split)
            if panel is not None:
                panels[name] = panel
        for h, variants in horizons.items():
            paths = {name: Horizon(b, h, split) for name, b in panels.items()}
            for variant, rows in variants.items():
                trades = {name: paths[name].trade(variant) for name in paths}
                for q in rows:
                    names = by_class[cls] if q["asset"].startswith("@") else [q["asset"]]
                    contributing = []
                    for name in names:
                        sample = trades.get(name)
                        if sample is None:
                            continue
                        selected = panels[name].masks[q["regime"], q["bucket"]][sample.t]
                        if selected.any():
                            contributing.append((sample.data[selected], sample.uncond))
                    answer[q["cell"]] = summary(contributing)
    with out.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(COLUMNS)
        for q in requests:
            cid = q["cell"]
            writer.writerow([cid] + [v if np.isfinite(v) else "" for v in answer[cid]])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--inputs", required=True, type=Path)
    p.add_argument("--keys", required=True, type=Path)
    p.add_argument("--split", required=True, choices=SPLITS)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    run(args.inputs, args.keys, args.split, args.out)
