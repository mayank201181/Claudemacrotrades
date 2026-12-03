"""Independent A49 checks. Only the data adapter, cost lookup and QA targets are shared.

From the package root:
  python tests/independent.py --bars BARS --coverage COVERAGE --cells cells.csv --out qa

--inventory-only can be run as soon as inputs are present, before the study finishes.
"""

from __future__ import annotations
import argparse
import hashlib
import json
import sys
from pathlib import Path
from functools import lru_cache
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
SEED = 20261204
FOLDS = {"is": (2000, 2014), "oos": (2015, 2026), "recent": (2020, 2026)}


def smooth(x, n, wilder=False):
    raw = np.asarray(x, dtype=float)
    out = np.full(len(raw), np.nan)
    run = 0
    weight = 1 / n if wilder else 2 / (n + 1)
    for i, val in enumerate(raw):
        if not np.isfinite(val):
            run = 0
            continue
        run += 1
        if run == n:
            out[i] = np.mean(raw[i + 1 - n : i + 1])
        elif run > n:
            out[i] = out[i - 1] + weight * (val - out[i - 1])
    return pd.Series(out, index=x.index)


def side(up, down):
    return pd.Series(
        np.select([up, down], [1, -1], default=0), index=up.index, dtype=int
    )


def crossed(x, y):
    return side((x > y) & (x.shift() <= y.shift()), (x < y) & (x.shift() >= y.shift()))


class Independent:
    def __init__(self, bars, tf):
        self.bars = bars
        self.tf = tf
        self.close = bars.close.astype(float)
        self.high = bars.high.astype(float)
        self.low = bars.low.astype(float)
        prev = self.close.shift()
        self.tr = pd.concat(
            [self.high - self.low, (self.high - prev).abs(), (self.low - prev).abs()],
            axis=1,
        ).max(axis=1)
        self.tr = self.tr.where(self.high.notna() & self.low.notna())
        self.atr = smooth(self.tr, 20, True)
        self.period = 250 if tf == "D" else 52
        self.rank = self.atr.rolling(self.period).rank(pct=True) * 100
        self.tercile = pd.Series(
            np.select(
                [self.rank <= 100 / 3, self.rank <= 200 / 3, self.rank.notna()],
                [1, 2, 3],
                default=0,
            ),
            index=bars.index,
        )
        avg = self.close.rolling(200).mean()
        self.trend = np.sign(self.close - avg)
        self.mom = np.sign(self.close - self.close.shift(252 if tf == "D" else 52))
        self.range = self.high - self.low
        mu = self.close.rolling(20).mean()
        sd = self.close.rolling(20).std(ddof=0)
        self.upper = mu + 2 * sd
        self.lower = mu - 2 * sd
        self.width = 4 * sd / mu.abs().where(mu != 0)
        self.setup = {
            "inside": (self.high < self.high.shift()) & (self.low > self.low.shift()),
            "squeeze": self.width.rolling(self.period).rank(pct=True) <= 0.1,
            "nr4": self.range < self.range.shift().rolling(3).min(),
            "nr7": self.range < self.range.shift().rolling(6).min(),
        }

    @lru_cache(maxsize=None)
    def flags(self, rule):
        base, *parts = rule.split("__")
        if parts:
            flag = self.flags(base)
            for f in parts:
                if f == "vol":
                    movement = self.close.diff()
                    if str(self.bars.attrs.get("asset_class", "")).lower() != "rates":
                        movement = movement / self.close.shift().abs().replace(
                            0, np.nan
                        )
                    vol = movement.rolling(63 if self.tf == "D" else 13).std()
                    flag = flag.where(vol > 0, 0)
                elif f.startswith("atr"):
                    flag = flag.where(self.tercile == int(f[-1]), 0)
                elif f in ("with_sma", "against_sma", "with_ts", "against_ts"):
                    comparator = self.trend if f.endswith("sma") else self.mom
                    dirn = 1 if f.startswith("with") else -1
                    flag = flag.where(flag * comparator == dirn, 0)
                else:
                    raise ValueError(rule)
            return flag
        c, h, l = self.close, self.high, self.low
        if base.startswith("sma") and base != "sma50_stretch":
            n = int(base.split("_")[0][3:])
            avg = c.rolling(n).mean()
            return crossed(c, avg) if base.endswith("cross") else side(c > avg, c < avg)
        if base == "golden_death":
            return crossed(c.rolling(50).mean(), c.rolling(200).mean())
        if base == "ema20_50":
            return crossed(smooth(c, 20), smooth(c, 50))
        if base.startswith("donchian") or base == "breakout52w":
            if base == "breakout52w" and self.tf == "D":
                hi = h.rolling("364D", closed="left").max()
                lo = l.rolling("364D", closed="left").min()
                full = (c.index - c.index[0]).days >= 364
                return side((c > hi) & full, (c < lo) & full)
            n = (
                52
                if base == "breakout52w"
                else int(base[8:])
                if base.startswith("donchian")
                else 0
            )
            return side(c > h.shift().rolling(n).max(), c < l.shift().rolling(n).min())
        if base == "adx14":
            up = h.diff()
            dn = -l.diff()
            valid = up.notna() & dn.notna()
            plus = up.where((up > 0) & (up > dn), 0).where(valid)
            minus = dn.where((dn > 0) & (dn > up), 0).where(valid)
            tr = smooth(self.tr.where(valid), 14, True)
            di1 = (100 * smooth(plus, 14, True) / tr).where(tr != 0, 0)
            di2 = (100 * smooth(minus, 14, True) / tr).where(tr != 0, 0)
            total = di1 + di2
            dx = (100 * (di1 - di2).abs() / total).where(total != 0, 0)
            valid = smooth(dx, 14, True) > 25
            return side((di1 > di2) & valid, (di1 < di2) & valid)
        if base.startswith("ts"):
            n = {"ts1": 21, "ts3": 63, "ts6": 126, "ts12": 252, "ts12_skip1": 252}[base]
            near = c.shift(21) if base.endswith("skip1") else c
            return side(near > c.shift(n), near < c.shift(n))
        if base in ("macd_signal", "macd_zero"):
            diff = smooth(c, 12) - smooth(c, 26)
            level = (
                smooth(diff, 9)
                if base == "macd_signal"
                else pd.Series(0.0, index=c.index)
            )
            return crossed(diff, level)
        if base in ("rsi14_exit", "rsi2"):
            n = 14 if base == "rsi14_exit" else 2
            change = c.diff()
            g = smooth(change.clip(lower=0), n, True)
            loss = smooth((-change).clip(lower=0), n, True)
            total = g + loss
            rsi = (100 * g / total).where(total != 0, 50)
            if n == 14:
                return side(
                    (rsi > 30) & (rsi.shift() <= 30), (rsi < 70) & (rsi.shift() >= 70)
                )
            return side(rsi < 5, rsi > 95)
        if base == "roc10":
            return side(c > c.shift(10), c < c.shift(10))
        if base == "bb_out":
            return side(c < self.lower, c > self.upper)
        if base == "bb_reentry":
            inside = c.between(self.lower, self.upper)
            return side(
                (c.shift() < self.lower.shift()) & inside,
                (c.shift() > self.upper.shift()) & inside,
            )
        if base == "sma50_stretch":
            d = c - c.rolling(50).mean()
            return side(d < -3 * self.atr, d > 3 * self.atr)
        if base == "z5":
            m = c.shift().rolling(5).mean()
            s = c.shift().rolling(5).std(ddof=0)
            return side((c < m - 2 * s) & (s > 0), (c > m + 2 * s) & (s > 0))
        if base in ("sweep_long", "sweep_short"):
            inside = (c > l.shift()) & (c < h.shift())
            return (
                ((l < l.shift()) & inside).astype(int)
                if base.endswith("long")
                else -((h > h.shift()) & inside).astype(int)
            )
        if base == "outside":
            return side(
                (l < l.shift()) & (c > h.shift()), (h > h.shift()) & (c < l.shift())
            )
        if base == "key_reversal":
            return side(
                (l < l.shift()) & (c > c.shift()), (h > h.shift()) & (c < c.shift())
            )
        if base == "weekly_prior":
            return side(c > h.shift(), c < l.shift())
        if base == "higher_lows":
            return ((l > l.shift()) & (l.shift() > l.shift(2))).astype(int)
        if base == "lower_highs":
            return -((h < h.shift()) & (h.shift() < h.shift(2))).astype(int)
        pattern, kind = base.rsplit("_", 1)
        setup = self.setup[pattern]
        if kind == "break":
            # At each time t, identify the latest of the preceding three setups and
            # test whether today's close is the first exit from that setup's range.
            out = pd.Series(0, index=c.index)
            newer = pd.Series(False, index=c.index)
            for k in (1, 2, 3):
                start = setup.shift(k, fill_value=False) & ~newer
                lower, upper = l.shift(k), h.shift(k)
                pending = start.copy()
                for prev in range(1, k):
                    pending &= c.shift(prev).between(lower, upper)
                out += side(pending & (c > upper), pending & (c < lower))
                newer |= setup.shift(k, fill_value=False)
            return out
        return setup.astype(int) * (1 if kind == "long" else -1)


# Exchange identifiers are external inputs independently enumerated here.
WEEK_VENUES = {
    "N225": "XTKS",
    "KOSPI": "XKRX",
    "NIFTY": "XBOM",
    "TAIEX": "XTAI",
    "ASX200": "XASX",
    "SET": "XBKK",
    "STI": "XSES",
    "CSI300": "XSHG",
    "BOVESPA": "BMF",
    "HSI": "XHKG",
    "HSCEI": "XHKG",
    "HSTECH": "XHKG",
    "FTXIN9": "XSHG",
    "FTSE": "XLON",
    "DAX": "XETR",
    "SX5E": "XETR",
    "BRENT": "ICE",
    "DXY": "ICE",
    **dict.fromkeys(
        [
            "SPX",
            "NDX",
            "RTY",
            "EWZ",
            "CPER",
            "TLT",
            "GLD",
            "USO",
            "VIX",
            "VXN",
            "OVX",
            "MOVE",
        ],
        "XNYS",
    ),
    **dict.fromkeys(["WTI", "NATGAS", "COPPER", "GOLD_FUT", "SILVER_FUT"], "CMES"),
}


@lru_cache(maxsize=96)
def expected_sessions(venue, begin_year, end_year):
    import exchange_calendars as xc

    first = pd.Timestamp(begin_year, 1, 1) - pd.Timedelta(days=7)
    last = pd.Timestamp(end_year, 12, 31)
    if venue:
        try:
            return xc.get_calendar(venue, start=first, end=last).sessions
        except (ValueError, KeyError):
            pass
    return pd.date_range(first, last, freq="B")


def load_bars(coverage, directory, asset, tf):
    info = coverage.loc[asset]
    b = pd.read_csv(directory / (asset + ".csv"), parse_dates=["date"]).set_index(
        "date"
    )
    if tf == "W":
        b = b.loc[: info["last_week"]]
        k = b.index.to_period("W-FRI")
        if len(b) and b.index[0].weekday() != 0:
            b = b.loc[k != k[0]]
            k = b.index.to_period("W-FRI")
        sessions = b.close.groupby(k).count()
        dates = b.index
        b = b.groupby(k).agg(
            {"open": "first", "high": "max", "low": "min", "close": "last"}
        )
        fx = str(info["asset_class"]).startswith("FX") and asset != "DXY"
        if fx:
            b = b.loc[sessions.eq(5)]
        elif len(dates):
            obligation = expected_sessions(
                WEEK_VENUES.get(asset), dates.min().year, dates.max().year
            )
            missing_weeks = obligation.difference(dates).to_period("W-FRI")
            eligible_weeks = (
                obligation.to_period("W-FRI").unique().difference(missing_weeks)
            )
            b = b.loc[b.index.isin(eligible_weeks)]
        b = b.dropna()
        b.index = b.index.to_timestamp(how="end").normalize()
    b.attrs["asset_class"] = "ETF" if asset == "TLT" else info["asset_class"]
    return b


def select_separated(events, minimum):
    kept = []
    for j in events:
        if not kept or j - kept[-1] >= minimum:
            kept.append(j)
    return np.asarray(kept, dtype=int)


def one_trade(data, i, atr, hold, sgn, multiple=2, stop_type="atr"):
    if i + hold >= len(data) or not np.isfinite(data[i + hold, 3]):
        return (np.nan,) * 4
    entry = data[i + 1, 0]
    risk = atr
    if stop_type == "bar":
        sl = data[i, 2] - 0.1 * atr if sgn == 1 else data[i, 1] + 0.1 * atr
        risk = sgn * (entry - sl)
    if not np.isfinite(entry + risk) or risk <= 0:
        return (np.nan,) * 4
    worst = best = 0
    for op, hi, lo, cl in data[i + 1 : i + hold + 1]:
        if not np.isfinite(op + hi + lo + cl):
            return (np.nan,) * 4
        low, high = sorted((sgn * (lo - entry) / risk, sgn * (hi - entry) / risk))
        worst = min(worst, low)
        best = max(best, high)
        gap = sgn * (op - entry) / risk
        if gap <= -1:
            r = gap
            break
        if gap >= multiple:
            r = multiple
            break
        if low <= -1:
            r = -1
            break
        if high >= multiple:
            r = multiple
            break
    else:
        r = sgn * (cl - entry) / risk
    return r, -worst, best, risk


def fmt_rng(*key):
    digest = hashlib.sha256(repr((SEED, *key)).encode("utf8")).digest()
    return np.random.default_rng(int.from_bytes(digest[:8], "big"))


def primary(ind, signal, direction, asset, tf, fold, values, cost):
    hold = 10 if tf == "D" else 6
    flag = ind.flags(signal).to_numpy()
    atr = ind.atr.to_numpy()
    g, mae, mfe, risk = values.T
    net = g - cost * atr / risk
    y = ind.bars.index.year
    in_period = np.where((y >= FOLDS[fold][0]) & (y <= FOLDS[fold][1]))[0]
    if len(in_period) <= hold:
        return {"n": 0}
    start, end = in_period[0], in_period[-1] - hold
    tr = ind.trend.to_numpy()
    tercile = ind.tercile.to_numpy()
    eli = np.isfinite(g) & np.isfinite(tr) & (tercile > 0)
    cands = np.arange(start, end + 1)
    ev = select_separated(
        select_separated(cands[eli[cands] & (flag[cands] == direction)], 5), hold
    )
    if len(ev) == 0:
        return {"n": 0}

    def avg(x):
        vals = x[np.isfinite(x)]
        return np.mean(vals) if len(vals) else np.nan

    gross = g[ev]
    stat = {
        "n": len(ev),
        "hit": np.mean(gross > 0),
        "mean": avg(gross),
        "win": avg(gross[gross > 0]),
        "loss": avg(gross[gross < 0]),
        "mae": avg(mae[ev]),
        "mfe": avg(mfe[ev]),
        "net": avg(net[ev]),
        "p": np.nan,
        "p05": np.nan,
        "p95": np.nan,
    }
    rng = fmt_rng("placebo", asset, tf, direction, fold, ev.astype("<i8").tobytes())
    sim = np.zeros(1000)
    expected = []
    for k, i in enumerate(ev):
        a = start if k == 0 else (ev[k - 1] + i - hold) // 2 + hold
        b = end if k == len(ev) - 1 else (i + ev[k + 1] - hold) // 2
        options = np.arange(a, b + 1)
        pool = g[
            options[
                eli[options] & (tercile[options] == tercile[i]) & (tr[options] == tr[i])
            ]
        ]
        expected.append(float(np.mean(pool)))
        sim += pool[0] if len(pool) == 1 else rng.choice(pool, len(sim), replace=True)
    sim /= len(ev)
    if len(ev) >= 30:
        stat["p"] = (1 + (sim >= stat["mean"] - 1.0e-12).sum()) / (len(sim) + 1)
    stat["matched"] = np.mean(expected)
    stat["excess"] = stat["mean"] - stat["matched"]
    stat["p05"], stat["p95"] = np.quantile(sim, [0.05, 0.95])
    return stat


def inventory(cov, bars_dir, out):
    from technicals.signals import compute

    summaries = []
    wide = []
    records = []
    files = [a for a in sorted(cov.index) if (bars_dir / (a + ".csv")).is_file()]
    for asset in files:
        for tf in ("D", "W"):
            tape = load_bars(cov, bars_dir, asset, tf)
            if len(tape) == 0:
                # A daily feed may have no full NY-roll week. Preserve those
                # missing asset/timeframe-years explicitly in the annual audit.
                start = pd.Timestamp(cov.loc[asset, "first"]).year
                for y in range(max(start, 2000), 2027):
                    summaries.append((asset, tf, y, 0, 0, 0, 0))
                    wide.append({"asset": asset, "timeframe": tf, "year": y})
                continue
            _, flags = compute(tape, tf)
            counts = flags.ne(0).groupby(flags.index.year).sum()
            years = range(max(2000, int(tape.index[0].year)), 2027)
            counts = counts.reindex(years, fill_value=0)
            counts.index.name = "year"
            n_bars = pd.Series(1, index=tape.index).groupby(tape.index.year).sum()
            live_days = flags.ne(0).any(axis=1).groupby(flags.index.year).sum()
            base = [c for c in flags if "__" not in c]
            for y, s in counts.iterrows():
                bars_n = int(n_bars.get(y, 0))
                n = int(s.sum())
                summaries.append(
                    (
                        asset,
                        tf,
                        int(y),
                        bars_n,
                        int(live_days.get(y, 0)),
                        int(s[base].sum()),
                        n,
                    )
                )
                wide.append(
                    {
                        "asset": asset,
                        "timeframe": tf,
                        "year": int(y),
                        **s.astype(int).to_dict(),
                    }
                )
            eventdays = flags.ne(0).any(axis=1).to_numpy()
            eligible = np.flatnonzero(
                eventdays
                & (np.arange(len(tape)) >= 20)
                & (np.arange(len(tape)) + 10 < len(tape))
            )
            if len(eligible):
                rng = fmt_rng("prefix-candidates", asset, tf)
                for idx in rng.choice(eligible, min(2, len(eligible)), replace=False):
                    records.append((asset, tf, int(idx)))
    annual = pd.DataFrame(
        summaries,
        columns=[
            "asset",
            "timeframe",
            "year",
            "bars",
            "bars_with_signal",
            "base_rule_fires",
            "directional_signal_rows",
        ],
    )
    annual.to_csv(out / "annual_counts.csv", index=False)
    pd.DataFrame(wide).to_csv(
        out / "annual_by_signal.csv.gz",
        index=False,
        compression={"method": "gzip", "mtime": 0},
    )
    by_asset = annual.groupby(["asset", "year"], as_index=False).agg(
        bars=("bars", "sum"), fires=("directional_signal_rows", "sum")
    )
    bad = by_asset.loc[by_asset.fires.eq(0)].to_dict("records")
    empty_frames = annual.loc[
        annual.directional_signal_rows.eq(0), ["asset", "timeframe", "year", "bars"]
    ].to_dict("records")
    rng = fmt_rng("prefix-selection")
    chosen = [
        records[i]
        for i in rng.choice(len(records), size=min(20, len(records)), replace=False)
    ]
    tests = []
    from technicals.study import reference

    for asset, tf, i in chosen:
        tape = load_bars(cov, bars_dir, asset, tf)
        all_ind, all_flags = compute(tape, tf)
        p_ind, p_flags = compute(tape.iloc[: i + 1], tf)
        errors = []
        if not all_flags.iloc[i].equals(p_flags.iloc[-1]):
            errors.append("flags changed")
        for key in all_ind.columns:
            left = all_ind[key].iloc[i]
            right = p_ind[key].iloc[-1]
            if pd.isna(left) and pd.isna(right):
                continue
            if isinstance(left, (int, float, np.number)) and np.isclose(
                left, right, equal_nan=True
            ):
                continue
            if left != right:
                errors.append(key + " changed")
        active = all_flags.iloc[i]
        name = active[active != 0].index[0]
        direction = int(active[name])
        atr = all_ind.atr20.iloc[i]
        h = 10 if tf == "D" else 6
        # Freeze today's decision and ATR. Altering the signal candle cannot
        # change the fixed-ATR trade; the high/low probe on the next session can.
        seg = tape.iloc[i : i + h + 1].copy()
        vals = np.full(len(seg), atr)
        fees = np.zeros(len(seg))
        next_open = seg.open.iloc[1]
        if (
            np.isfinite(atr)
            and atr > 0
            and np.isfinite(seg[["open", "high", "low", "close"]].to_numpy()).all()
        ):
            base = reference(seg, vals, fees, direction, h, False, 2)[0, 0]
            seg.iloc[0, seg.columns.get_indexer(["open", "high", "low", "close"])] = [
                0,
                atr * 1e6,
                -atr * 1e6,
                0,
            ]
            after = reference(seg, vals, fees, direction, h, False, 2)[0, 0]
            if not np.isclose(base, after, equal_nan=True):
                errors.append("pre-entry candle changed bracket")
            for outcome in (-1, 2):
                # On the first eligible bar, create only a stop or only a target.
                other = next_open + direction * atr * (outcome * 1.05)
                seg.iloc[
                    1, seg.columns.get_indexer(["open", "high", "low", "close"])
                ] = [next_open, max(next_open, other), min(next_open, other), other]
                measured = reference(seg, vals, fees, direction, h, False, 2)[0, 0]
                if not np.isclose(measured, outcome):
                    errors.append("t+1 outcome incorrect")
            outcome_probe = "actual next-open bracket plus two perturbations"
        else:
            outcome_probe = "closed-bar indicator check only; missing forward OHLC"
            errors.append("no executable path for the t+1 test")
        tests.append(
            dict(
                asset=asset,
                timeframe=tf,
                signal=name,
                date=tape.index[i].date(),
                next_bar=tape.index[i + 1].date(),
                checked_indicators=len(all_ind.columns),
                checked_flags=len(active),
                outcome_probe=outcome_probe,
                status="FAIL" if errors else "PASS",
                detail=" | ".join(errors),
            )
        )
    prefix = pd.DataFrame(tests)
    prefix.to_csv(out / "prefix_dates.csv", index=False)
    return {
        "annual": {
            "asset_year_frames": len(annual),
            "asset_years": len(by_asset),
            "empty_timeframe_years": empty_frames,
            "empty": bad,
            "status": "FAIL" if bad else "PASS",
        },
        "lookahead": {
            "dates": len(tests),
            "failed": sum(x["status"] == "FAIL" for x in tests),
            "status": "PASS"
            if len(tests) == 20 and all(x["status"] == "PASS" for x in tests)
            else "FAIL",
        },
    }


def supplemental_stats(ind, rule, direction, tf, period, arrays, cost):
    """Scalar event and trade reference. Metrics follow the rounded packed-field order."""
    h = 10 if tf == "D" else 6
    b = ind.bars
    year = b.index.year
    indices = np.flatnonzero((year >= FOLDS[period][0]) & (year <= FOLDS[period][1]))
    events = select_separated(
        indices[ind.flags(rule).to_numpy()[indices] == direction], 5
    )
    isbar = rule.split("__")[0] in (
        "outside",
        "key_reversal",
        "sweep_long",
        "sweep_short",
        "weekly_prior",
        "higher_lows",
        "lower_highs",
    )
    nbar = len(b)
    close = b.close.to_numpy()
    opens = b.open.to_numpy()
    atr = ind.atr.to_numpy()
    scale = np.ones(nbar)
    if "__vol" in rule:
        israte = str(b.attrs["asset_class"]).lower() == "rates"
        changes = (
            b.close.diff()
            if israte
            else b.close.diff() / b.close.shift().abs().replace(0, np.nan)
        )
        vol = changes.rolling(63 if tf == "D" else 13).std(ddof=1) * np.sqrt(
            252 if tf == "D" else 52
        )
        scale = ((100 if israte else 0.1) / vol.where(vol > 0)).clip(upper=3).to_numpy()

    def fstat(x):
        valid = x[np.isfinite(x)]
        if not len(valid):
            return [0] + [np.nan] * 5
        lo, mid, hi = np.quantile(valid, [0.1, 0.5, 0.9])
        return [len(valid), np.mean(valid > 0), np.mean(valid), mid, lo, hi]

    def ts(a):
        x = a[np.isfinite(a[:, 0])]
        if not len(x):
            return [0] + [np.nan] * 7
        r, mae, mfe, net = x.T

        def avg(z):
            return np.nanmean(z) if np.any(np.isfinite(z)) else np.nan

        return [
            len(x),
            np.mean(r > 0),
            avg(r),
            avg(net),
            avg(r[r > 0]),
            avg(r[r < 0]),
            avg(mae),
            avg(mfe),
        ]

    last = indices[-1] if len(indices) else -1
    stats = {}
    for lag in (1, 5, 10, 20) if tf == "D" else (1, 4, 8):
        for price in ("c", "o"):
            ix = events[events + lag <= last]
            ix_all = indices[indices + lag <= last]

            def payoff(idx):
                first = close[idx] if price == "c" else opens[idx + 1]
                return direction * (close[idx + lag] - first) / atr[idx] * scale[idx]

            cond = fstat(payoff(ix))
            drift = fstat(payoff(ix_all)) if cond[0] else [0] + [np.nan] * 5
            stats[period + "_" + price + str(lag)] = cond
            stats[period + "_drift_" + price + str(lag)] = [drift[2]]
    ev = events[events + h <= last]
    for kind in ("atr", "bar") if isbar else ("atr",):
        for target in (1, 2):
            key = (kind, target)
            if key not in arrays:
                data = b[["open", "high", "low", "close"]].to_numpy(float)
                arrays[key] = np.asarray(
                    [
                        one_trade(data, j, atr[j], h, direction, target, kind)
                        for j in range(len(b))
                    ]
                )
            val = arrays[key][ev].copy()
            with np.errstate(divide="ignore", invalid="ignore"):
                val[:, 3] = val[:, 0] - cost[ev] * atr[ev] / val[:, 3]
            stats[period + "_" + kind + str(target)] = ts(val)
    return stats


def compare_cells(cov, bars_dir, cells_path, out):
    from scipy.stats import false_discovery_control

    # The cost register is an external input to both implementations.
    price_costs = (
        pd.read_csv(ROOT / "technicals/a33_cost_map.csv")
        .set_index("asset")
        .round_trip_quote_units.to_dict()
    )
    cols = ["asset", "timeframe", "signal", "direction", "q", "is_p", "label", "oos_n"]
    wanted = sorted(
        set(pd.read_csv(cells_path, nrows=0).columns)
        & (
            set(cols)
            | {
                f"{f}_{v}"
                for f in FOLDS
                for v in (
                    "n",
                    "hit",
                    "mean",
                    "net",
                    "win",
                    "loss",
                    "mae",
                    "mfe",
                    "p",
                    "p05",
                    "p95",
                    "matched",
                    "excess",
                )
            }
        )
    )
    cells = pd.read_csv(cells_path, usecols=wanted)
    known = cells.is_p.notna()
    bh = np.full(len(cells), np.nan)
    if known.any():
        bh[known] = false_discovery_control(
            cells.loc[known, "is_p"].to_numpy(), method="bh"
        )
    qmatch = np.isclose(bh, cells.q, atol=2e-7, rtol=2e-7, equal_nan=True)
    positive = cells.is_mean.gt(0) & cells.oos_mean.gt(0)
    passed = (
        positive
        & (bh < 0.10)
        & cells.oos_n.ge(30)
        & cells.oos_net.gt(0)
        & cells.oos_mean.gt(cells.oos_p95)
    )
    watch = positive & (
        ((bh < 0.10) & cells.oos_n.between(1, 29)) | ((bh >= 0.10) & (bh < 0.20))
    )
    expected_labels = np.select([passed, watch], ["PASS", "WATCH"], default="NO EDGE")
    label_matches = np.array(expected_labels == cells.label)

    eligible = (
        cells.loc[(~cells.asset.str.startswith("@")) & (cells.oos_n > 0)]
        .sort_values(["asset", "timeframe", "signal", "direction"])
        .index.to_numpy()
    )
    rng = fmt_rng("15-independent-cells")
    chosen = rng.choice(eligible, min(15, len(eligible)), replace=False)
    # Load supplementary columns for these fifteen rows only, to stay within
    # the memory budget of the offline, full-family research run.
    subset = set(int(i) for i in chosen)
    selected = pd.read_csv(
        cells_path, skiprows=lambda line: line != 0 and line - 1 not in subset
    )
    selected.index = sorted(subset)
    records = []
    for i in chosen:
        row = cells.loc[i]
        asset, tf, signal = row.asset, row.timeframe, row.signal
        direction = 1 if row.direction == "long" else -1
        b = load_bars(cov, bars_dir, asset, tf)
        ind = Independent(b, tf)
        arr = b[["open", "high", "low", "close"]].to_numpy(dtype=float)
        atr = ind.atr.to_numpy()
        if asset in price_costs:
            costs = np.divide(
                price_costs[asset], atr, out=np.full(len(atr), np.nan), where=atr > 0
            )
        else:
            grp = str(cov.loc[asset, "asset_class"]).lower()
            is_metal = asset.upper() in {
                "XAUUSD",
                "XAGUSD",
                "GC",
                "SI",
                "GOLD",
                "SILVER",
                "GOLD_FUT",
                "SILVER_FUT",
            }
            costs = np.full(
                len(arr), 0.04 if (is_metal or "metal" in grp or "fx" in grp) else 0.06
            )
        horizon = 10 if tf == "D" else 6
        val = np.array(
            [one_trade(arr, j, atr[j], horizon, direction) for j in range(len(arr))]
        )
        errors = []
        num = 0
        largest = 0.0
        supp_count = 0
        reference_arrays = {("atr", 2): val}
        for fold in FOLDS:
            st = primary(ind, signal, direction, asset, tf, fold, val, costs)
            for k in (
                "n",
                "mean",
                "hit",
                "win",
                "loss",
                "mae",
                "mfe",
                "p",
                "p05",
                "p95",
                "net",
                "matched",
                "excess",
            ):
                field = fold + "_" + k
                if field not in row:
                    continue
                observed = row[field]
                independent = st.get(k, np.nan)
                num += 1
                if np.isfinite(observed) and np.isfinite(independent):
                    largest = max(largest, abs(observed - independent))
                if not np.isclose(
                    observed, independent, rtol=2e-7, atol=2e-7, equal_nan=True
                ):
                    errors.append(f"{field}: {observed} vs {independent:.8g}")
            for col, estimate in supplemental_stats(
                ind, signal, direction, tf, fold, reference_arrays, costs
            ).items():
                encoded = selected.loc[i, col]
                if pd.isna(encoded):
                    actual = [np.nan] * len(estimate)
                else:
                    actual = [
                        float(x) if x else np.nan for x in str(encoded).split(" ")
                    ]
                if len(actual) != len(estimate) or not np.allclose(
                    estimate, actual, atol=0.005001, rtol=0, equal_nan=True
                ):
                    errors.append(col + " inconsistent at displayed precision")
                supp_count += len(estimate)
        records.append(
            dict(
                asset=asset,
                timeframe=tf,
                signal=signal,
                direction=row.direction,
                fields=num,
                supplementary_fields=supp_count,
                max_abs_difference=largest,
                status="FAIL" if errors else "PASS",
                detail=" | ".join(errors),
            )
        )
        ind.flags.cache_clear()
    pd.DataFrame(records).to_csv(out / "independent_cells.csv", index=False)
    return {
        "cells": {
            "n": len(records),
            "draw_universe": "per-asset rule/direction/timeframe with at least one executable OOS trade",
            "eligible_cells": len(eligible),
            "fields": sum(r["fields"] for r in records),
            "supplementary_fields": sum(r["supplementary_fields"] for r in records),
            "failed": sum(r["status"] == "FAIL" for r in records),
            "BH_checked": int(known.sum()),
            "BH_differences": int((~qmatch).sum()),
            "label_differences": int((~label_matches).sum()),
            "status": "PASS"
            if len(records) == 15
            and all(r["status"] == "PASS" for r in records)
            and qmatch.all()
            and label_matches.all()
            else "FAIL",
        }
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bars", type=Path, required=True)
    p.add_argument("--coverage", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--cells", type=Path, default=ROOT / "cells.csv")
    p.add_argument("--inventory-only", action="store_true")
    p.add_argument("--cells-only", action="store_true")
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    cov = pd.read_csv(args.coverage).set_index("asset")

    def fingerprint():
        files = {
            "coverage": args.coverage,
            **{
                "bars/" + a: args.bars / (a + ".csv")
                for a in cov.index
                if (args.bars / (a + ".csv")).is_file()
            },
        }
        if not args.inventory_only:
            files["cells"] = args.cells
        result = {}
        for name, path in sorted(files.items()):
            with path.open("rb") as src:
                result[name] = hashlib.file_digest(src, "sha256").hexdigest()
        return result

    initial_inputs = fingerprint()
    results = {}
    if not args.cells_only:
        results.update(inventory(cov, args.bars, args.out))
    if not args.inventory_only:
        results.update(compare_cells(cov, args.bars, args.cells, args.out))
    if initial_inputs != fingerprint():
        raise RuntimeError(
            "QA input bytes changed during verification; rerun on an immutable replay."
        )
    hashes = pd.Series(initial_inputs, name="sha256").rename_axis("input")
    hashes.to_csv(
        args.out
        / (
            "input_receipt_inventory.csv"
            if args.inventory_only
            else "input_receipt_cells.csv"
        )
    )
    summary = args.out / "qa_summary.json"
    prev = json.loads(summary.read_text()) if summary.exists() else {}
    prev.update(results)
    summary.write_text(json.dumps(prev, indent=2) + "\n")
    print(json.dumps(results))
    if not all(i["status"] == "PASS" for i in results.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
