"""As-of features, charge estimates, matched earlier observations and coverage."""
from __future__ import annotations

import numpy as np
import pandas as pd

from config import (ASOF, BASE_USD, CACHE, CLASS, CORE, DELAYED, ENERGY, EQUITY, FX,
                    G10, IV, IV_BUFFER, METAL, NY, OUT, RATES, SPLIT, START, TICKER, UNIVERSE,
                    cost_spec, scale_floor, source_group, tier)
from calendar_input import decorate
from clocks import date_features, reference_end
from research.c15.markets import _prior

STATES = {
    "scheduled": ("listed", "no-listed"), "action": ("official", "no-action"),
    "company": ("shared", "alone"), "breakout": ("break", "inside"),
    "trend": ("with-trend", "against-trend"), "trend_up": ("rising", "falling"),
    "month_end": ("month-end", "other"), "quarter_end": ("quarter-end", "other"),
    "expiry": ("expiry", "other"), "thin": ("holiday", "other"),
    "finish": ("extreme", "gave-half"), "vix_high": ("high", "low"),
    "move_high": ("high", "low"), "evz_high": ("high", "low"),
    "fxrv_high": ("high", "low"), "carry_support": ("favoured", "opposed"),
}
MASTER = pd.bdate_range(START, ASOF)


def read():
    parts = [pd.read_csv(CACHE / name / "bars.csv.gz", parse_dates=["date"])
             for name in ("cash", "curves", "fx")]
    x = pd.concat(parts, ignore_index=True)
    x["close_utc"] = pd.to_datetime(x.close_utc, utc=True, format="mixed")
    x["available_utc"] = pd.to_datetime(x.available_utc, utc=True, format="mixed").fillna(x.close_utc)
    x["native_close"] = x.native_close.fillna(x.close)
    x["roll"] = x.roll.fillna(0).astype(int)
    if (set(x.market) != set(UNIVERSE) or x.duplicated(["market", "date"]).any()
            or x.close.isna().any() or (x.available_utc < x.close_utc).any()
            or not x.date.isin(MASTER).all()):
        raise ValueError("Invalid instrument, date, price, clock or universe")
    x = x.sort_values(["market", "date"]).reset_index(drop=True)
    x["asset"] = x.market.map(CLASS)
    x["tier"] = [tier(m, q) for m, q in zip(x.market, x.quality)]
    x.loc[x.source.str.startswith("LBMA "), "tier"] = "fixing"
    fed = x.source.eq("Fed H.10 noon")
    x.loc[fed, "available_utc"] = x.loc[fed, "close_utc"] + pd.Timedelta(days=10)
    x["basis"] = np.where(x.tier.eq("proxy"), x.source, x.tier)
    x.loc[x.market.isin(["GOLD", "SILVER"]), "basis"] = x.source
    # Carry forward no price across a seam. Reset scales and censor all exits.
    reset = (x.market.ne(x.market.shift()) | x.break_before.eq(1) | x.basis.ne(x.basis.shift()))
    x["segment"] = reset.cumsum()
    x["year"] = x.date.dt.year
    x["era"] = x.date.ge(SPLIT).astype(np.int8)
    x["day"] = MASTER.get_indexer(x.date)
    x["prev_utc"] = x.groupby("market").close_utc.shift()
    return x


def measures(x, m):
    """One market. Work in native additive price units or in yield bp."""
    x = x.copy()
    mult = 100 if m in RATES else 1
    for key in ("close", "native_close", "open", "high", "low"):
        x[key] *= mult
    same = lambda lag: x.segment.eq(x.segment.shift(lag))
    c = x.close
    d = c.diff().where(same(1))
    native_previous = x.native_close - d
    denominator = x.native_close.shift().abs()
    # All rolling statistics exclude the big day. A current roll never changes yesterday's scale.
    mad = d.abs().shift().rolling(21).mean() * 1.2533
    floor = scale_floor(m)
    absolute_floor = floor if m in RATES or m == "VIX" else denominator * floor / 1e4
    normal = mad.clip(lower=absolute_floor).where((mad > 0) & same(22))
    x["normal"] = normal
    x["floor_used"] = normal.gt(mad)
    x["z"] = d / normal
    x["sign"] = np.sign(x.z)
    x["match_scale"] = normal if m in RATES else normal / denominator.replace(0, np.nan)
    # The unavailable percent move through a non-positive settlement is never a zero.
    x["return"] = d if m in RATES else (100 * d / native_previous).where(
        native_previous.gt(0) & x.native_close.gt(0))
    x["rv_prior"] = np.sqrt(252 * x["return"].pow(2).shift().rolling(21).mean())
    tr = (np.maximum(x.high, c.shift()) - np.minimum(x.low, c.shift())).where(same(1))
    seen = tr.shift().rolling(21, min_periods=15).mean().where(same(22))
    fixed, mult = cost_spec(m)
    x["cost"] = (mult * seen.fillna(np.sqrt(8/np.pi) * normal)).clip(lower=fixed) / normal
    # Variance time left in the first session at the next open, known at t.
    intraday = (c - x.open).pow(2).shift().rolling(21).sum()
    total = d.pow(2).shift().rolling(21).sum()
    x["first_fraction"] = (intraday / total).where(same(22)).clip(.05, 1.).fillna(1.)
    x["prior_trend"] = (c.shift() - c.shift(51)).where(same(51))
    trend = np.sign(x.prior_trend).replace(0, np.nan)
    x["trend"] = ((x.sign * trend + 1) / 2)
    x["trend_up"] = (trend + 1) / 2
    past = c.shift().rolling(252)
    x["breakout"] = pd.Series(np.where(d.gt(0), c.gt(past.max()), c.lt(past.min())),
                              index=x.index).astype(float).where(same(252))
    extension = pd.Series(np.where(d.gt(0), c - x.low, x.high - c), index=x.index)
    x["location"] = (extension / (x.high - x.low)).where(x.high.gt(x.low))
    x["finish"] = np.select([x.location.ge(.90), x.location.le(.50)], [1., 0.], default=np.nan)
    # Publication time is intentionally distinct from the settlement timestamp.
    x["finish_close"] = x.finish.where(x.available_utc.le(x.close_utc))
    calendar = date_features(m, pd.DatetimeIndex(x.date))
    x[calendar.columns] = calendar.to_numpy()
    return x


def linked(m):
    if m in FX:
        return FX
    if m in RATES:
        return RATES
    if m in ENERGY + METAL:
        return ENERGY + METAL
    return EQUITY + ["VIX"]


def link_sign(m):
    if m in FX:
        return 1 if m in BASE_USD else -1
    return -1 if m == "VIX" else 1


def breadth(x):
    """One peer close per local event interval, including synchronized cuts."""
    by = {m: g for m, g in x.groupby("market", sort=False)}
    seen, any_big, aligned = (np.zeros(len(x), np.int16) for _ in range(3))
    for m, target in by.items():
        t = target.close_utc.astype("int64").values
        prev = target.prev_utc.astype("int64").values
        idx = target.index.to_numpy()
        s = target.sign.to_numpy() * link_sign(m)
        for peer in linked(m):
            if m == peer or peer not in by:
                continue
            y = by[peer]
            # Do not let a later publication or a noon proxy into an earlier decision.
            y = y.loc[y.tier.eq("core")]
            if y.empty:
                continue
            stamps = y.close_utc.astype("int64").values
            released = y.available_utc.astype("int64").values
            if np.any(np.diff(released) < 0):
                raise ValueError("Non-monotonic peer availability")
            j = np.searchsorted(released, t, side="right") - 1
            z = y.z.to_numpy()[j] * link_sign(peer)
            ok = (j >= 0) & (stamps[j] > prev) & np.isfinite(z)
            seen[idx] += ok
            any_big[idx] += ok & (np.abs(z) >= 2)
            aligned[idx] += ok & (s * z >= 2)
    x["peers"], x["peer_big"], x["peer_same"] = seen, any_big, aligned
    x["company"] = np.select([aligned >= 5, (seen >= 5) & (any_big == 0)], [1., 0.], np.nan)


def asof_regime(x, series, times, key):
    """At least 220 observations in the preceding calendar year, no later fixes."""
    median = _prior(series, 1).median()
    ok = median.notna() & (series.index >= series.index[0] + pd.DateOffset(years=1))
    frame = pd.DataFrame({key: (series >= median).astype(float).where(ok).values,
                          key + "_utc": times})
    left = x.close_utc.sort_values()
    y = pd.merge_asof(left.to_frame(), frame.sort_values(key + "_utc"), left_on="close_utc",
                      right_on=key + "_utc", direction="backward", tolerance=pd.Timedelta(days=7))
    y.index = left.index
    x[key] = y[key]
    x[key + "_utc"] = y[key + "_utc"]
    if (x[key + "_utc"] > x.close_utc).any():
        raise ValueError("Future regime")


def volatility_marks(x):
    v = pd.read_csv(CACHE / "cash" / "iv.csv.gz", parse_dates=["date"])
    v["iv_utc"] = pd.to_datetime(v.available_utc, utc=True)
    x["iv_index"] = x.market.map(IV)
    x["iv_cost"] = x.iv_index.map(IV_BUFFER)
    idx = pd.MultiIndex.from_frame(x[["iv_index", "date"]])
    quotes = v.set_index(["iv_index", "date"], verify_integrity=True).reindex(idx)
    x["iv"] = quotes.iv.to_numpy()
    x["iv_utc"] = quotes.iv_utc.array
    x["iv_close_ok"] = x.iv_utc.le(x.close_utc)
    # All assigned share/commodity exposure clocks open after the index strike.
    # FX/metal opens can immediately follow the NY17 close. No later marks for these.
    x["iv_open_ok"] = x.iv_close_ok | (x.iv.notna() & x.market.isin(
        ["SPX", "NDX", "RUT", "DJI", "BOVESPA", "US5", "US10", "US30", "WTI"]))
    for name in ("VIX", "MOVE", "EVZ"):
        y = v.loc[v.iv_index.eq(name)].set_index("date").sort_index()
        asof_regime(x, y.iv, y.iv_utc.array, name.lower() + "_high")
    # C15's equal log-price basket, here on actual synchronized NY closing sessions.
    fx = x.loc[x.market.isin(G10) & x.tier.eq("core")].pivot(
        index="date", columns="market", values="close").dropna()
    log = np.log(fx).mul([link_sign(m) for m in fx.columns], axis=1).mean(axis=1)
    move = log.diff().where(log.index.to_series().diff().le("7D"))
    rv = move.rolling(21).std().dropna()
    times = (rv.index + pd.Timedelta(hours=17)).tz_localize(NY).tz_convert("UTC")
    asof_regime(x, rv, times, "fxrv_high")


def build():
    raw = read()
    x = pd.concat([measures(g, m) for m, g in raw.groupby("market", sort=False)],
                  ignore_index=True)
    x = pd.concat([x, decorate(x)], axis=1)
    x["carry_support"] = (x.sign * x.carry.replace(0, np.nan) + 1) / 2
    breadth(x)
    volatility_marks(x)
    x["band"] = np.select([x.z.abs().ge(4), x.z.abs().ge(3), x.z.abs().ge(2)],
                          ["4+", "3-4", "2-3"], "ordinary")
    if (x.close_utc < x.prev_utc).any() or not np.isfinite(x.loc[x.z.abs().ge(2), "cost"]).all():
        raise ValueError("Non-monotone clock or missing charge")
    return x


def match(x, events, count=3):
    """Nearest previously observable ordinary days, spaced so their exits do not overlap."""
    out = np.full((len(events), count), -1, dtype=np.int32)
    scales = x.match_scale.to_numpy()
    s = x.sign.to_numpy()
    basis = pd.factorize(pd.MultiIndex.from_frame(x[["market", "basis", "era"]]))[0]
    ordinary = x.z.abs().between(0, 1, inclusive="neither").to_numpy()
    stamps = x.available_utc.astype("int64").to_numpy()
    times = x.close_utc.astype("int64").to_numpy()
    for n, i in enumerate(events):
        if not np.isfinite(scales[i]) or scales[i] <= 0:
            continue
        # Recency breaks ties. Leave the full 21-session outcome behind the event.
        ix = np.arange(i - 22, max(0, i - 1260) - 1, -1)
        valid = ((basis[ix] == basis[i]) & (s[ix] == s[i]) & ordinary[ix]
                 & (stamps[ix + 21] < times[i]) & (basis[ix + 21] == basis[i]))
        ix = ix[valid]
        distance = np.abs(np.log(scales[ix] / scales[i]))
        best = np.argsort(distance, kind="stable")
        use = ix[best[distance[best] <= np.log(1.25)]]
        for col in range(count):
            if len(use) == 0:
                break
            pick = use[0]
            out[n, col] = pick
            use = use[np.abs(use - pick) > 21]
    return out


def coverage(x):
    rows = []
    for (m, t), g in x.groupby(["market", "tier"], sort=True):
        last = g.iloc[-1]
        fixed, mult = cost_spec(m)
        rows.append(dict(market=m, quote=TICKER[m], asset=CLASS[m], tier=t, first=g.date.min().date(),
                         last=last.date.date(), last_utc=last.close_utc.isoformat(),
                         published_by_utc=last.available_utc.isoformat(),
                         sessions=len(g), opens=g.open.count(), ranges=g.high.count(),
                         complete_scales=g.z.notna().sum(), floors=g.floor_used.sum(),
                         min_scale=scale_floor(m), units=("yield bp" if m in RATES else
                         "index point" if m == "VIX" else "bp of preceding price"),
                         cost_floor_native=fixed, range_factor=mult, cost_source=source_group(m),
                         iv=IV.get(m), iv_roundtrip=IV_BUFFER.get(IV.get(m)),
                         reference_end=reference_end(m).date(), sources=" | ".join(g.source.unique())))
    return pd.DataFrame(rows).sort_values(["last_utc", "market"])
