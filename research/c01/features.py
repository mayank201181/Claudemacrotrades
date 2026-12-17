"""Point-in-time joins and causal signals. This module never leads prices."""
from __future__ import annotations

import numpy as np
import pandas as pd

from design import BUCKETS, NOW, read
from assemble import MACRO, MARKETS
from technicals.signals import _wilder


def times(s):
    return pd.to_datetime(s, format="mixed", utc=True)


def segmented(dates):
    return dates.diff().dt.days.gt(7).cumsum()


def categories(value, positive, negative, tie=""):
    return np.select([value > 0, value < 0, value == 0], [positive, negative, tie], default="")


def tagged_join(frame, event, key, fields):
    """Carry the event row even if its value is explicitly missing."""
    columns = ["available_utc", *fields]
    merged = pd.merge_asof(frame[["cut_utc"]], event[columns], left_on="cut_utc",
                           right_on="available_utc", direction="backward", allow_exact_matches=True)
    assert (merged.available_utc.isna() | (merged.available_utc <= frame.cut_utc)).all()
    for name in columns:
        frame[key + "_" + name] = merged[name]
    return merged


def to_weekly(book):
    panel = {}
    for asset, rows in book.groupby("asset", sort=False):
        src = rows.sort_values("week_end").reset_index(drop=True)
        assert src.release_date.is_monotonic_increasing and src.week_end.is_unique
        runs = src.week_end.diff().dt.days.ne(7).cumsum()
        x = src.net * src.orientation
        rolling = x.groupby(runs).rolling(156)
        mean, sd = rolling.mean().to_numpy(), rolling.std(ddof=1).to_numpy()
        src["z"] = (x - mean) / np.where(sd > 0, sd, np.nan)
        # Both the UTC and local session dates must have advanced.
        src["available_utc"] = (src.release_date + pd.Timedelta(days=1)).dt.tz_localize("UTC")
        panel[asset] = src
    return panel


class History:
    def __init__(self, inputs):
        self.inputs = inputs
        self.inv = read(inputs / "inventory.csv").set_index("asset")
        self.events = {}
        for name in MACRO:
            events = read(inputs / (name + ".csv"), parse_dates=["reference", "release"])
            events["available_utc"] = times(events.available_utc)
            self.events[name] = events.sort_values("available_utc", kind="stable")
        for name, market in zip(("dollar", "vix"), MARKETS):
            rows = read(inputs / (market + ".csv"), parse_dates=["date"])
            rows["available_utc"] = times(rows.available_utc)
            sessions = rows.groupby(segmented(rows.date)).close
            if name == "dollar":
                difference = sessions.diff(63)
            else:
                difference = rows.close - sessions.transform(lambda x: x.rolling(252).median())
            self.events[name] = rows.assign(value=difference, reference=rows.date, release=rows.date,
                                            status="completed_session", source=market)
        for frame in self.events.values():
            assert frame.available_utc.is_monotonic_increasing
        rates = read(inputs / "rates.csv")
        rates["available_utc"] = times(rates.available_utc)
        self.rates = {c: q.sort_values("available_utc") for c, q in rates.groupby("currency")}
        book = read(inputs / "positions.csv", parse_dates=["release_date", "report_date", "week_end"],
                    dtype={"contract": str})
        self.cot = to_weekly(book)

    def regime(self, bars):
        """Missingness is explicit. In particular a missing CPI comparison is not a flat regime."""
        bars["all"] = "all"
        for name, events in self.events.items():
            row = tagged_join(bars, events, name, ["reference", "release", "value", "status", "source"])
            if name in ("growth_us", "growth_oecd", "inflation"):
                age = (bars.date - (row.reference + pd.offsets.MonthEnd(0))).dt.days
                limit = 100
            else:
                age = (bars.date - row.release).dt.days
                limit = 120 if name == "fed" else 7
            current = row.value.where(age.between(0, limit))
            bars[name + "_expired"] = age.gt(limit)
            if name == "fed":
                label = categories(current, "hiking", "cutting", "hold")
            elif name == "vix":
                label = categories(current, "above", "below")
            else:
                label = categories(current, "up", "down")
            bars[name] = label
        for suffix in ("us", "oecd"):
            growth, inflation = bars["growth_" + suffix], bars.inflation
            bars["quad_" + suffix] = (growth + "_" + inflation).where(
                growth.ne("") & inflation.ne(""), "")
        return bars

    def carry(self, bars, asset):
        for leg, currency in (("base", asset[:3]), ("quote", asset[3:])):
            if currency not in self.rates:
                bars[leg + "_rate"] = np.nan
                bars[leg + "_quality"] = "no_comparable_policy"
                continue
            tagged_join(bars, self.rates[currency], leg,
                        ["rate", "quality", "decision_date", "effective_date"])
        bars["diff_pp"] = bars.base_rate - bars.quote_rate
        bars["carry"] = np.sign(bars.diff_pp)

    def position(self, bars, asset):
        cut = pd.concat([bars.date.dt.tz_localize("UTC"), bars.cut_utc], axis=1).min(axis=1)
        when = pd.DataFrame(dict(cut_utc=cut))
        row = tagged_join(when, self.cot[asset], "cot", ["report_date", "release_date", "z", "quality"])
        for name in when.columns[1:]:
            bars[name] = when[name]
        assert not (row.release_date >= bars.date).any()
        age = (bars.date - row.report_date).dt.days
        z = row.z.where(age.between(0, 14))
        bars["z"] = z
        bars["follow"] = np.sign(z).where(z.abs() < 1.5, 0).where(z.notna())
        bars["fade"] = (-np.sign(z)).where(z.abs() > 2, 0).where(z.notna())

    def panel(self, asset, through=None, cut=None):
        path = self.inputs / "bars" / (asset + ".csv")
        bars = read(path, parse_dates=["date"])
        if through is not None:
            bars = bars[bars.date <= pd.Timestamp(through)].copy()
        if cut is not None:
            bars = bars.iloc[:cut].copy()
        bars["cut_utc"] = times(bars.cut_utc)
        if bars.empty:
            return bars
        assert bars.cut_utc.le(NOW).all()
        if self.inv.at[asset, "asset_class"] == "FX":
            self.carry(bars, asset)
        if asset in self.cot:
            self.position(bars, asset)
        return self.regime(price_features(bars))

    def snapshot(self):
        data = pd.DataFrame({"cut_utc": [NOW], "date": [NOW.tz_localize(None).normalize()]})
        r = self.regime(data).iloc[0]
        pending = read(self.inputs / "released_not_usable.csv")
        rows = []
        for k in BUCKETS:
            if k == "all":
                continue
            parts = [k] if k in self.events else [k.replace("quad_", "growth_"), "inflation"]
            def field(key):
                return " / ".join(str(r[p + "_" + key])[:10] if key in ("reference", "release")
                                  else str(r[p + "_" + key]) for p in parts)
            extra = pending[pending.series.isin(parts)] if "series" in pending else pending.iloc[:0]
            scope = "expired" if any(r[p + "_expired"] for p in parts) else (
                "eligible" if r[k] else "missing_or_tied")
            rows.append(dict(as_of_utc=NOW.isoformat(), regime=k, bucket=r[k], status=scope,
                             inputs=" / ".join(parts), reference=field("reference"),
                             release=field("release"), available_utc=field("available_utc"),
                             release_basis=field("status"), source=field("source"),
                             pending_reference=" / ".join(extra.reference.astype(str)),
                             pending_release=" / ".join(extra.release.astype(str)),
                             pending_available_utc=" / ".join(extra.available_utc.astype(str))))
        return pd.DataFrame(rows)


def sma_compare(a, b):
    tol = 1e-12 * np.maximum(1, np.maximum(abs(a), abs(b)))
    return np.sign(a-b).mask((a-b).abs() <= tol, 0)


def price_features(bars):
    bars["segment"] = segmented(bars.date)
    groups = bars.groupby("segment")
    c = bars.close
    prices = groups.close
    prev = prices.shift()
    tr = pd.concat([bars.high - bars.low, (bars.high - prev).abs(),
                    (bars.low - prev).abs()], axis=1).max(axis=1)
    tr = tr.where(bars.high.notna() & bars.low.notna())
    bars["atr"] = tr.groupby(bars.segment).transform(lambda x: _wilder(x, 20))
    rank = bars.atr.groupby(bars.segment).rolling(250).rank(method="average", pct=True).to_numpy()
    bars["tercile"] = np.select([rank <= 1/3, rank <= 2/3, rank <= 1], [1, 2, 3], default=0)
    for k in [5, 21, 63, 252]:
        bars["rev5" if k == 5 else f"ts{k}"] = np.sign(prices.diff(k)) * (-1 if k == 5 else 1)
    fast, slow = [prices.rolling(k).mean().reset_index(level=0, drop=True) for k in (5, 35)]
    sign = sma_compare(fast, slow)
    first = sma_compare(c, fast)
    fixing = bars.high.isna().all() and bars.low.isna().all()
    lo, hi = (c, c) if fixing else (bars.low, bars.high)
    minimum = lo.groupby(bars.segment).transform(lambda x: x.shift().rolling(5).min())
    maximum = hi.groupby(bars.segment).transform(lambda x: x.shift().rolling(5).max())
    m0 = sign * first >= 0
    m2 = ((sign > 0) & (c < minimum)) | ((sign < 0) & (c > maximum))
    ok = sign.notna() & sign.ne(0) & minimum.notna() & maximum.notna()
    bars["trend"] = sign
    bars["state"] = np.select([~ok, m0, m2], ["", "M0", "M2"], default="M1")
    for state in ("M0", "M1", "M2"):
        bars[state] = sign.where(bars.state.eq(state), 0).where(sign.notna())
    return bars
