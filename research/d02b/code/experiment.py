"""Fixed grid, censoring, close-crossing paths and sample reports."""
from __future__ import annotations

from decimal import Decimal
from itertools import product

import numpy as np
import pandas as pd

from inference import SIDES, adjust, compare, match, proportions

# Integer tenths of a percentage point. Equity numbers are absolute falls.
PAIRS = tuple(product((10, 15, 20), (15, 20)))
HORIZONS = (5, 10, 20)
PRIMARY = "15_20_10"
SPLIT = pd.Timestamp("2017-01-01")
START = pd.Timestamp("2003-01-01")
LOW = Decimal("0.986")
HIGH = Decimal("1.014")


def day(x):
    return pd.Timestamp(x).date().isoformat()


def deciles(fx):
    ret = np.log(fx / fx.shift(1))
    rv = ret.rolling(20, min_periods=20).std(ddof=1).to_numpy() * np.sqrt(252)
    dec = np.zeros(len(rv), dtype=int)
    for j, x in enumerate(rv):
        hist = rv[max(0, j - 756):j]
        m = np.isfinite(hist).sum()
        if np.isfinite(x) and m >= 60:
            dec[j] = min(10, 1 + 10 * np.sum(hist < x) // m)
    return rv, dec


def crosses(values, threshold, up):
    """Compare decimal source values by cross multiplication, including exact ties."""
    prices = [Decimal(str(x)) if np.isfinite(x) else None for x in values]
    factor = 1000 + threshold if up else 1000 - threshold
    out = np.zeros(len(prices), dtype=bool)
    for j, (p, q) in enumerate(zip(prices, prices[1:]), start=1):
        if p is not None and q is not None:
            out[j] = q * 1000 >= factor * p if up else q * 1000 <= factor * p
    return out


def cooldown(raw):
    kept = np.zeros_like(raw, dtype=bool)
    prior = -11
    for j in np.flatnonzero(raw):
        if j - prior > 10:
            kept[j], prior = True, j
    return kept


def features(panel):
    f = panel.copy()
    f["rv20"], f["decile"] = deciles(f.fx)
    f["rx"] = 100 * f.fx.pct_change(fill_method=None)
    f["rk"] = 100 * f.kospi.pct_change(fill_method=None)
    valid = (f.index >= START) & f.entry_ok.to_numpy()
    fx_flags = {a: crosses(f.fx, a, True) for a in {x for x, _ in PAIRS}}
    eq_flags = {b: crosses(f.kospi, b, False) for b in {y for _, y in PAIRS}}
    for a, b in PAIRS:
        raw = valid & fx_flags[a] & eq_flags[b]
        f[f"raw_{a}_{b}"] = raw
        f[f"keep_{a}_{b}"] = cooldown(raw)
    return f


def first_hit(entry, prices):
    # Decimal thresholds mapped to their nearest representable quoted float.
    upper, lower = float(Decimal(str(entry)) * HIGH), float(Decimal(str(entry)) * LOW)
    touched = np.flatnonzero((prices >= upper) | (prices <= lower))
    if not len(touched):
        return 0, None
    j = touched[0]
    return (1 if prices[j] >= upper else -1), int(j)


def race_paths(f, hours):
    """Daily alone, then union with hourly closes in (t,t+20]."""
    closes = pd.Series(f.fx.to_numpy(), index=pd.DatetimeIndex(f.cut_utc))
    assert closes.index.is_unique and closes.index.is_monotonic_increasing
    hours = hours.loc[~hours.index.isin(closes.index)]
    assert hours.index.is_unique and hours.index.is_monotonic_increasing
    observed = pd.concat([closes, hours]).sort_index() if len(hours) else closes
    positions = observed.index.get_indexer(closes.index)
    daily, all_px = closes.to_numpy(), observed.to_numpy()
    valid = np.flatnonzero(f["ok20"].to_numpy())
    for j in valid:
        i0, i1 = positions[j], positions[j + 20]
        a, k = first_hit(daily[j], daily[j + 1:j + 21])
        b, l = first_hit(daily[j], all_px[i0 + 1:i1 + 1])
        when = observed.index[i0 + 1 + l] if l is not None else None
        yield (f.index[j], a, b, int(i1 - i0 - 20), k + 1 if k is not None else None,
               when.isoformat() if when is not None else "",
               bool(when is not None and when in hours.index))


def endpoints(panel, hours, holdout):
    """Do not evaluate a forward return across the split, even temporarily."""
    f = features(panel)
    crisis = f.index.year.isin([2008, 2009])
    f["crisis"] = crisis
    for h in HORIZONS:
        # Any part of the 20-return history, entry or path intersects 2008–09.
        f[f"x{h}"] = f.crisis.rolling(21 + h).max().shift(-h).eq(0)
    f = f.loc[f.index >= SPLIT] if holdout else f.loc[(f.index >= START) & (f.index < SPLIT)]
    f = f.copy()
    assert len(f) and f.index.is_monotonic_increasing and f.index.is_unique
    start_ok = f.entry_ok & (f.decile > 0) & np.isfinite(f.rx) & np.isfinite(f.rk)
    for h in HORIZONS:
        full = f.fx.rolling(h + 1).count().shift(-h).eq(h + 1)
        f[f"ok{h}"] = start_ok & full
        f[f"return{h}"] = (100 * (f.fx.shift(-h) / f.fx - 1)).where(f[f"ok{h}"])
    cols = ["date", "daily", "mixed", "hourly_count", "daily_hit_session", "first_utc", "hour_won"]
    paths = pd.DataFrame(race_paths(f, hours), columns=cols).set_index("date")
    return f.join(paths)


def race(f, eligible, kept, matched):
    sel = eligible & kept
    draw = matched.draw()
    out = {"hourly_starts": {}, "extra_hours": {}, "changed_side": {}}
    n_hours = f.hourly_count.to_numpy()
    for kind, ix in [("signal", sel), ("all_days", eligible), ("draw", draw)]:
        out["hourly_starts"][kind] = int((n_hours[ix] > 0).sum())
        out["extra_hours"][kind] = int(n_hours[ix].sum())
        out["changed_side"][kind] = int((f.mixed.to_numpy()[ix] != f.daily.to_numpy()[ix]).sum())
    out["draw_dates"] = [day(d) for d in f.index[draw]]
    for name in ("mixed", "daily"):
        a = f[name].to_numpy()
        out[name] = dict(signal=proportions(a[sel]), all_days=proportions(a[eligible]),
                         matched_draw=proportions(a[draw]),
                         expected_matched={v: matched.weights[a == k].sum() if len(draw) else None
                                           for k, v in SIDES.items()})
    return out


def summarize(f, exclude=False):
    """Retain original calendar rows, including zero-influence dates, in all tests."""
    strata = f.decile.to_numpy() + 10 * (f.index >= SPLIT)
    crisis = f.crisis.to_numpy()
    cells, races = {}, {}
    for a, b in PAIRS:
        key = f"{a}_{b}"
        raw, kept = f["raw_" + key].to_numpy(), f["keep_" + key].to_numpy()
        for h in HORIZONS:
            eligible = f[f"ok{h}"].to_numpy().copy()
            if exclude:
                eligible &= f[f"x{h}"].to_numpy()
            m = match(eligible, raw, kept, strata)
            result = compare(f[f"return{h}"].to_numpy(), eligible, kept, m)
            n = result["signal"]["n"]
            n_crisis = int((kept & eligible & crisis).sum())
            cells[f"{key}_{h}"] = dict(fx_pct=a / 10, kospi_pct=-b / 10, h=h,
                                        crisis_n=n_crisis, crisis_share=n_crisis / n if n else None,
                                        **result)
            if h == 20:
                races[key] = race(f, eligible, kept, m)
    assert len(cells) == 18 and len(races) == 6
    adjust(list(cells.values()))
    return dict(cells=cells, races=races)


def verdict(dev, hold):
    a, b = (s["cells"][PRIMARY]["excess"] for s in [dev, hold])
    if min(a["n"], b["n"]) >= 5 and b["p"] is not None and b["p"] < .05:
        signs = np.sign([a["mean"], b["mean"], hold["cells"][PRIMARY]["signal"]["mean"]])
        if (signs == -1).all():
            return "FADE SUPPORTED"
        if (signs == 1).all():
            return "CONTINUATION"
    return "NO EDGE"


def ledger(f):
    """Persist each retained start once, including censored dates and exact rule membership."""
    out = []
    for date, row in f.iterrows():
        rules = [f"{a}_{b}" for a, b in PAIRS if row[f"keep_{a}_{b}"]]
        if not rules:
            continue
        path = None
        if row.ok20:
            path = dict(mixed=SIDES[int(row.mixed)], daily=SIDES[int(row.daily)],
                        hourly_count=int(row.hourly_count), first_utc=row.first_utc or None,
                        daily_hit_session=(int(row.daily_hit_session)
                                           if pd.notna(row.daily_hit_session) else None),
                        hourly_first=bool(row.hour_won))
        out.append(dict(date=day(date), pairs=rules, fx_pct=row.rx, kospi_pct=row.rk,
                        decile=int(row.decile), rv20_pct=row.rv20 * 100, path=path,
                        returns_pct={str(h): row[f"return{h}"] if row[f"ok{h}"] else None
                                     for h in HORIZONS},
                        outside_crisis=[h for h in HORIZONS if row[f"ok{h}"] and row[f"x{h}"]]))
    return out


def features_audit(f):
    out = {}
    for a, b in PAIRS:
        key = f"{a}_{b}"
        raw, keep = f["raw_" + key], f["keep_" + key]
        out[key] = dict(raw=int(raw.sum()), kept=int(keep.sum()),
                        skipped=[day(x) for x in f.index[raw & ~keep]],
                        incomplete={str(h): [day(x) for x in f.index[keep & ~f[f"ok{h}"]]]
                                    for h in HORIZONS})
    return out
