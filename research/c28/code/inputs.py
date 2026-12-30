"""Clocks, point-in-time covariates and the forward path, in that order."""
from __future__ import annotations
from functools import lru_cache
from pathlib import Path
import json
import os
import sys

import numpy as np
import pandas as pd
from figures import FX, FIGURES, MANAGED

OUT = Path(__file__).resolve().parents[1]
REPO = OUT.parents[1]
WORK = Path(os.environ.get("C28_WORK", "/workspace/scratch/c28")).resolve()
if REPO == WORK or REPO in WORK.parents:
    raise ValueError("C28_WORK must be outside the checkout")
sys.path.insert(0, str(REPO))
from research.c14.calendar_markets import banks_for   # noqa: E402

RATES = "US2Y US5Y US10Y US30Y DE2Y DE10Y UK10Y JP10Y AU10Y".split()
EQUITY = ("SPX NDX SOX RUT SX5E DAX FTSE N225 TOPIX KOSPI TAIEX HSI HSCEI CSI300 "
          "NIFTY STI ASX200 JCI BOVESPA").split()
FUTURES = "BRENT WTI NATGAS TTF SILVER COPPER".split()
CLASSES = dict(FX=FX, rates=RATES, equity=EQUITY, commodity=["XAUUSD", "XAGUSD"] + FUTURES,
               volatility=["VIX"])
CL = {s: name for name, seq in CLASSES.items() for s in seq}
PANEL = list(CL)
ADDED = {"rates": "US10Y US2Y DE10Y JP10Y".split(),
         "equity": "SPX NDX SOX N225 KOSPI TAIEX HSI HSCEI".split(),
         "commodity": "BRENT WTI NATGAS XAUUSD SILVER COPPER".split()}
FOCUS = FX + sum(ADDED.values(), []) + ["XAGUSD"]
PROXY_FX = set("USDBRL USDINR USDIDR USDKRW USDMYR USDPHP USDTHB USDTWD".split())
BASE = {s: ("rv60" if s in RATES else "rv21") for s in PANEL}
YEAR0, YEAR1, SPLIT = 2000, 2026, 2019
DAYS = pd.bdate_range("2000-01-03", "2026-12-31")
YEARS = YEAR1 - YEAR0 + 1
# The empty one or two slots in short years are missing, never synthetic prices.
SLOTS = 262
N = YEARS * SLOTS
INDEX = pd.Series((DAYS.year - YEAR0) * SLOTS +
                  pd.Series(DAYS.year).groupby(DAYS.year).cumcount().values, index=DAYS)
WEEKDAYS = pd.bdate_range("1999-01-01", "2028-01-01")
PLANNED = WEEKDAYS[~((WEEKDAYS.month == 12) & (WEEKDAYS.day == 25) |
                     (WEEKDAYS.month == 1) & (WEEKDAYS.day == 1))]
HOLIDAY = np.array([d for d in PLANNED if d.month == 12 and
                    (d + pd.offsets.BDay(1)).year != d.year], dtype="datetime64[ns]")
ERA = pd.Timestamp("2019-01-01")


def pct_bp(symbol):
    """Round-trip notional bp based on AQR B1 with an explicit EM stress floor."""
    base = dict(FX=6., rates=2., commodity=20., equity=12., volatility=20.)[CL[symbol]]
    floor = {
        "USDSGD": 6., "USDCNH": 12., "USDINR": 15., "USDKRW": 15.,
        "USDIDR": 25., "USDTWD": 15., "USDMYR": 20., "USDPHP": 20.,
        "USDTHB": 15., "USDBRL": 20., "USDMXN": 12., "USDZAR": 20.,
        "EURSEK": 10., "EURNOK": 10., "USDNOK": 10., "USDSEK": 10.,
        "TTF": 40., "VIX": 40.,
    }.get(symbol, 0.)
    return max(base, floor)


def costs(s, dates):
    earlier = dict(FX=12., rates=4., commodity=38., equity=22., volatility=40.)[CL[s]]
    return np.maximum(pct_bp(s), np.where(dates.year <= 2002, earlier, 0.))


def effective_cost(s, x, sigma_h):
    """One notional round trip expressed in entry-horizon SDs.

    A delta-equivalent friction scenario, not option quote data. For rates
    use an explicit duration approximation in the bp change coordinate.
    """
    bp = x.rt_bp.to_numpy()
    if s in RATES:
        cost_move = bp / (.8 * float(s[2:-1]))
    elif s in FUTURES:
        cost_move = bp * np.abs(x.front.to_numpy()) / 1e4
    else:
        cost_move = bp / 1e4
    return np.divide(cost_move, sigma_h, out=np.full(len(x), np.nan),
                     where=sigma_h > 0)


def floor_spec(s):
    if s in RATES:
        return .25, "yield bp"
    if s in FUTURES:
        return .0005, "fraction of |front| (min 1 unit)"
    return (.0005 if s in MANAGED or s == "USDBRL" or s not in FX else .0001), "log"


def known_extra(s, name, dates, ny):
    path = WORK / "extra" / name / f"{s}.csv"
    if not path.exists():
        return np.full(len(dates), np.nan)
    x = pd.read_csv(path, index_col="date", parse_dates=["date"])[name]
    if not x.index.is_unique or not x.index.is_monotonic_increasing:
        raise ValueError(f"Ambiguous factor observations {path.name}")
    # Input dates already include publication lags. Give early clocks another day.
    stamps = dates - pd.to_timedelta((~ny).astype(int), unit="D")
    tol = 4 if name == "iv" else 14
    a = x.reindex(stamps, method="ffill", tolerance=pd.Timedelta(days=tol))
    return a.to_numpy(float)


@lru_cache(None)
def calendar():
    data = json.loads((OUT.parent / "c14/calendar.json").read_text())
    tracked, plan = {}, {}
    for cc, kind, start, stop in data["monitored"]:
        if kind == "meeting":
            tracked.setdefault(cc, []).append((pd.Timestamp(start), pd.Timestamp(stop)))
    for cc, kind, known, when, label, _, retired in data["dates"]:
        if kind != "meeting" or "LPR" in label or cc == "CN":
            continue
        plan.setdefault(cc, []).append((pd.Timestamp(known), pd.Timestamp(when),
                                        pd.Timestamp(retired or "2100-01-01")))
    return tracked, plan


@lru_cache(None)
def known_policy(cc):
    # C14 known/retired are the first usable and first obsolete days.
    monitored, plan = calendar()
    seen = np.zeros(len(DAYS), bool)
    nxt = np.full(len(DAYS), np.datetime64("2100-01-01"), dtype="datetime64[ns]")
    for a, b in monitored.get(cc, ()):
        seen |= (DAYS >= a) & (DAYS <= b)
    for first, event, retired in plan.get(cc, ()):
        ok = (DAYS >= first) & (DAYS < event) & (DAYS < retired)
        nxt[ok] = np.minimum(nxt[ok], event.to_datetime64())
    return seen, nxt


def prospective(s, dates, h, ny):
    # No ex-post expiry dates, unscheduled policy decisions or later releases.
    end = PLANNED[PLANNED.searchsorted(dates, side="right") + h - 1].values
    yearend = HOLIDAY.searchsorted(end, side="right") > HOLIDAY.searchsorted(dates.values, side="right")
    issuers = banks_for({"instrument": s})
    hits = np.zeros(len(dates), bool)
    absent = np.ones(len(dates), bool) if issuers else hits.copy()
    j = DAYS.get_indexer(dates)
    assert np.all(j >= 0)
    for cc in issuers:
        seen, nxt = known_policy(cc)
        # For early markets require a schedule visible by the preceding weekday
        # and still current. A change on entry itself is not a negative.
        known = np.where(ny, j, np.maximum(0, j - 1))
        same = nxt[j] == nxt[known]
        published = nxt[j] < np.datetime64("2100-01-01")
        hits |= same & (nxt[j] <= end)
        absent &= same & seen[known] & seen[j] & published & (nxt[j] > end)
    policy = np.select([hits, absent], [1., 0.], np.nan)
    return yearend.astype(float), policy


def run_length(flag):
    f = np.asarray(flag, dtype=bool)
    i = np.arange(len(f))
    return i - np.maximum.accumulate(np.where(f, -1, i))


def extension_carry(s, x):
    # Exposure always means holding the quoted series UP, short duration
    # when the series is a yield. All true publication lags are external.
    from distributions import FUNDS
    def policy(cc):
        return known_extra(cc, "carry", x.index, x.ny.to_numpy())
    if s in RATES:
        return policy({"DE": "EUR", "US": "USD", "JP": "JPY"}.get(s[:2], "missing")) - x.close.to_numpy()/1e4
    if s in ("XAUUSD", "XAGUSD"):
        return -policy("USD")
    if s in FUNDS:
        cc = dict(SPX="USD", NDX="USD", SOX="USD", N225="JPY",
                  KOSPI="KRW", TAIEX="TWD", HSI="HKD", HSCEI="HKD")[s]
        path = WORK / "raw/distributions" / f"{s}.json"
        data = json.loads(path.read_bytes())["chart"]["result"][0]
        idx = pd.to_datetime(data["timestamp"], unit="s", utc=True).tz_convert(
            "America/New_York").tz_localize(None).normalize()
        prev = pd.Series(data["indicators"]["quote"][0]["close"], index=idx).shift()
        events = pd.Series(0., index=idx)
        for item in data["events"]["dividends"].values():
            ex = pd.Timestamp(item["date"], unit="s", tz="UTC").tz_convert(
                "America/New_York").tz_localize(None).normalize()
            if ex in idx and prev[ex] > 0:
                events.loc[ex] += item["amount"]/prev.loc[ex]
        ttm = events.rolling("365D", min_periods=225).sum()
        div = ttm.reindex(x.index-pd.Timedelta(days=7), method="ffill",
                          tolerance=pd.Timedelta(days=7)).to_numpy()
        return div - policy(cc)
    if s in FUTURES:
        path = WORK / "extra/term" / f"{s}.csv"
        if path.is_file():
            z = pd.read_csv(path, index_col="date", parse_dates=["date"])
            # Front/next slope (positive backwardation). A state proxy only.
            ratio = (z.front / z.second).where((z.front > 0) & (z.second > 0))
            slope = np.log(ratio).clip(-.25, .25)
            return slope.reindex(x.index-pd.Timedelta(days=8), method="ffill",
                                 tolerance=pd.Timedelta(days=5)).to_numpy()
    return np.full(len(x), np.nan)


def drift_fit(x, base, reduced=False):
    """One-step conditional mean. Last training *outcome* is in 2018.

    Targets are changes in units of the previous close's volatility.
    Coefficients use only completed targets. All training is within market.
    """
    y = x.move.to_numpy() / x[base].shift().to_numpy()
    a = np.column_stack((np.ones(len(x)), np.zeros(len(x)) if reduced else x.carry.to_numpy() / .03,
                         x.trend_z.clip(-4, 4).to_numpy()))
    b = np.roll(a, 1, axis=0)
    use = np.isfinite(b).all(axis=1) & np.isfinite(y) & (x.index < ERA)
    use[0] = False
    b[~use] = 0.
    lhs = np.cumsum(b[:, :, None] * b[:, None, :], axis=0)
    rhs = np.cumsum(b * np.where(use, y, 0.)[:, None], axis=0)
    coeff = np.linalg.solve(lhs + 25. * np.eye(3), rhs[:, :, None])[:, :, 0]
    terms = coeff * a
    terms[(np.cumsum(use) < 252) | ~np.isfinite(a).all(axis=1)] = np.nan
    return terms


def build_features(s, df, *, auxiliary=True):
    """Only historical data enter this function. The output is defined at t."""
    x = df.copy()
    d = x.index
    if not d.is_monotonic_increasing or d.has_duplicates or (d.weekday > 4).any():
        raise ValueError(f"Non-session, unordered or duplicate dates in {s}")
    if not (d.isin(DAYS)).all() or not np.isfinite(x.close).all():
        raise ValueError(f"Bad range/close for {s}")
    for key in ("open", "high", "low"):
        if key not in x:
            x[key] = np.nan
    if x.segment.isna().any() or x.clock.isna().any():
        raise ValueError("Clock and segment required")
    valid = x.high.notna() & x.low.notna()
    if (valid & ~x.close.between(x.low - 1.e-8, x.high + 1.e-8)).any():
        raise ValueError(f"Bad candle for {s}")
    x["slot"] = INDEX.reindex(d).to_numpy(int)
    x["ny"] = x.clock.eq("NY17")
    x["yr"] = d.year
    x["mon"] = d.month
    x["block"] = (d.year - YEAR0) * 2 + (d.month > 6).astype(int)
    x["rt_bp"] = costs(s, d)
    if "front" not in x:
        x["front"] = x.close
    x["seq"] = (x.segment.ne(x.segment.shift()) |
                d.to_series().diff().gt(pd.Timedelta(days=7))).cumsum()
    x["obs"] = x.groupby("seq").cumcount()
    if s in RATES or s in FUTURES:
        x["p"], x["hi"], x["lo"] = x.close, x.high, x.low
    else:
        if (x[["close", "high", "low"]] <= 0).any().any():
            raise ValueError(f"Nonpositive log level in {s}")
        x["p"], x["hi"], x["lo"] = np.log(x.close), np.log(x.high), np.log(x.low)
    x["move"] = x.p.diff().where(x.obs > 0)
    floor = floor_spec(s)[0]
    x["floor"] = floor * x.front.abs().clip(lower=1.) if s in FUTURES else floor
    # A normal day at t is the forecast for t+1. z(t) uses t-1's forecast.
    x["raw_day"] = 1.2533 * x.move.abs().rolling(21).mean()
    x["day"] = np.maximum(x.raw_day, x.floor)
    x["z"] = x.move / x.day.shift()
    x["rv21_raw"] = x.move.rolling(21).std(ddof=1)
    x["rv21"] = np.maximum(x.rv21_raw, x.floor)
    v252 = x.move.rolling(252).var(ddof=1)
    x["blend"] = np.maximum(np.sqrt((x.rv21_raw**2 + v252) / 2), x.floor)
    x["rv60"] = np.maximum(x.move.rolling(60).std(ddof=1), x.floor)
    x["blend60"] = np.maximum(np.sqrt((x.rv60**2 + v252) / 2), x.floor)
    base = BASE[s]
    x["rv_mid"] = x[base].shift(1).rolling(252).median()
    x["lowvol"] = (x[base] < x.rv_mid).astype(float).where(x.rv_mid.notna() & x[base].notna())
    x["trend_z"] = ((x.p - x.p.shift(50)) / (np.sqrt(50.) * x[base])).where(x.obs >= 50)
    x["trend"] = x.trend_z.gt(0).astype(float).where(x.trend_z.notna())
    high, low = x.p.rolling(252).max(), x.p.rolling(252).min()
    x["range"] = ((x.p - low) / (high - low)).where(x.obs >= 251)
    x["edge"] = np.select([x["range"] >= .9, x["range"] <= .1,
                           x["range"].notna()], [1., -1., 0.], np.nan)
    # A printed extreme remains a lower bound if a few prior candles are absent.
    x["complete252"] = x.hi.rolling(252).count().eq(252) & (x.obs >= 251)
    x["max252"] = x.hi.rolling(252, min_periods=247).max().where(x.obs >= 251)
    x["min252"] = x.lo.rolling(252, min_periods=247).min().where(x.obs >= 251)
    for name in ("carry", "iv"):
        key = "SILVER" if s == "XAGUSD" and name == "iv" else s
        x[name] = known_extra(key, name, d, x.ny.to_numpy()) if auxiliary else np.nan
    if auxiliary and s in FX:
        import re
        for f in sorted((WORK/"extra/iv").glob(s+"*.csv")):
            extra = f.stem[len(s):]
            if re.fullmatch(r"[0-9]+[MWY]", extra):
                x["iv_"+extra] = known_extra(f.stem, "iv", d, x.ny.to_numpy())/np.sqrt(252.)
    x["iv"] = x.iv / np.sqrt(252.)
    if s in FUTURES:
        x["iv"] = x.iv * x.front.abs()
    if auxiliary and s in RATES:
        x["move_iv"] = known_extra("MOVE", "iv", d, x.ny.to_numpy()) / np.sqrt(252.)
    if auxiliary and s not in FX:
        x["carry"] = extension_carry(s, x)
    x["positive"] = x.carry.gt(0).astype(float).where(x.carry.notna())
    x[["mu_const", "mu_carry", "mu_trend"]] = drift_fit(x, base)
    x[["red_const", "red_zero", "red_trend"]] = drift_fit(x, base, reduced=True)
    x["calm"] = run_length(x.lowvol.eq(1) & x.z.abs().lt(2))
    x["calm_start"] = x.calm.eq(21)
    for h in (5, 10, 21, 63):
        x[f"yearend{h}"], x[f"meeting{h}"] = prospective(s, d, h, x.ny.to_numpy())
    return x


def history(s):
    path = WORK / "bars" / f"{s}.csv"
    df = pd.read_csv(path, parse_dates=["date"], index_col="date",
                     float_precision="round_trip").loc["2000-01-01":"2026-12-25"]
    x = build_features(s, df)
    hour = WORK / "hours" / f"{s}.csv"
    x["hour_hi"], x["hour_lo"] = np.nan, np.nan
    if hour.is_file():
        z = pd.read_csv(hour, index_col="date", parse_dates=["date"])
        if not z.empty:
            z = z.reindex(x.index)
            x["hour_hi"], x["hour_lo"] = np.log(z.high), np.log(z.low)
    return x


def state_axes(x, h):
    return dict(vol=x.lowvol.to_numpy(), trend=x.trend.to_numpy(),
                carry=x.positive.to_numpy(), edge=x.edge.to_numpy(),
                meeting=x[f"meeting{h}"].to_numpy(), yearend=x[f"yearend{h}"].to_numpy())


LABELS = dict(vol={1: "low", 0: "high"}, trend={1: "up", 0: "flat_down"},
              carry={1: "positive", 0: "zero_negative"},
              edge={1: "upper", 0: "middle", -1: "lower"},
              meeting={1: "yes", 0: "no"}, yearend={1: "yes", 0: "no"})


def forward(x, h, mode="hl"):
    """Unscaled forward excursions, including zero. First observed session t+1."""
    upper, lower = {"hl": ("hi", "lo"), "close": ("p", "p"),
                    "hour": ("hour_hi", "hour_lo")}[mode]
    high, low = x[upper], x[lower]
    out = pd.DataFrame(index=x.index)
    out["up"] = (high.rolling(h).max().shift(-h) - x.p).clip(lower=0)
    out["down"] = (x.p - low.rolling(h).min().shift(-h)).clip(lower=0)
    out["terminal"] = x.p.shift(-h) - x.p
    out["end"] = x.index.to_series().shift(-h)
    ok = (x.seq == x.seq.shift(-h)) & ((x.yr < SPLIT) == (x.yr.shift(-h) < SPLIT))
    finite = out[["up", "down", "terminal"]].notna().all(axis=1)
    out["valid"] = ok & finite
    out["strict"] = x.ny.rolling(h + 1).min().shift(-h).eq(1) & out.valid
    if ((out.terminal > out.up + 1.e-7) |
        (-out.terminal > out.down + 1.e-7))[out.valid].any():
        raise ValueError("A finish beyond a barrier requires a touch on that path")
    return out


def study_window(s, fw):
    # Strict 17:00 entries and future closes where an active tape exists.
    # Eight weaker markets retain the labelled within-market proxy sample.
    if s not in FX or s in PROXY_FX:
        return fw
    out = fw.copy()
    out["valid"] = fw.strict
    return out


def disjoint(x, h):
    """Deterministic phase, with no dependence on signal or forward outcome."""
    return (x.obs.to_numpy() % h) == 0
