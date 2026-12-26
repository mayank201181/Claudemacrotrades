"""Fixed local-session features and outcomes for the public index panel."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from capture import CUT
from indices import CONFIG, COUP, CURRENCIES, RELATIVE
from markets import CLASSES, daily, read_panel, standardize

SPLIT = pd.Timestamp("2019-01-01")
PERIODS = ("through_2018", "2019_2026", "all")
CELLS = [a + "_" + b for a in ("low", "middle", "high") for b in ("above", "below")]
# Friday 25 December 2026, or last scheduled session to then, by venue.
VENUE = dict(
    NKVI="XTKS",
    VKOSPI="XKRX",
    INDIAVIX="XBOM",
    VHSI="XHKG",
    AVIX="XASX",
    VIXTWN="XTAI",
    iVX="XSHG",
    QVIX50="XSHG",
    VIX="XNYS",
    VXN="XNYS",
    VSTOXX="XEUR",
)


def scheduled_last(key):
    import exchange_calendars as xc

    return xc.get_calendar(VENUE[key], start="2025-01-01", end="2026-12-31").date_to_session(
        CUT, direction="previous"
    )


def previous(x, dates, max_days=5, *, forward=False):
    """Strictly previous published day, or first same/following close for *outcomes*.

    Missing values on a selected date are preserved. Never search back for a
    nicer quote. The passed index is the clock's complete sequence of dates.
    """
    if x.index.has_duplicates or not x.index.is_monotonic_increasing:
        raise ValueError("Unordered as-of source")
    i = x.index.searchsorted(dates, side="left") - (not forward)
    chosen = x.index.take(np.clip(i, 0, len(x) - 1))
    diff = (chosen - dates).days * (1 if forward else -1)
    valid = (i >= 0) & (i < len(x)) & (diff >= int(not forward)) & (diff <= max_days)
    out = x.reindex(chosen).set_axis(dates)
    out.loc[~valid] = np.nan
    return out


def trailing(s, years, want_median=False):
    """Midrank within prior calendar years only. Require a full history and enough data."""
    dates = s.index
    x = s.to_numpy(dtype=float)
    first = dates - pd.DateOffset(years=years)
    lefts = dates.searchsorted(first)
    ok = np.flatnonzero(np.isfinite(x))
    rank, med = np.full(len(x), np.nan), np.full(len(x), np.nan)
    if len(ok):
        begin = dates[ok[0]]
        for i in ok:
            if first[i] < begin - pd.Timedelta(days=7):
                continue
            a = x[lefts[i] : i]
            a = a[np.isfinite(a)]
            if len(a) >= years * 180:
                rank[i] = (np.count_nonzero(a < x[i]) + 0.5 * np.count_nonzero(a == x[i])) / len(a)
                if want_median:
                    med[i] = np.median(a)
    return (
        (pd.Series(rank, index=dates), pd.Series(med, index=dates))
        if want_median
        else pd.Series(rank, index=dates)
    )


def variance(r, h=21):
    return 252 * r.pow(2).rolling(h, min_periods=h).mean()


def fresh_series(x):
    return x.index.to_series().diff().dt.days.le(14)


def base_features(x, iv, breadth):
    """Full underlying calendar first. Missing IV never compresses 21 cash sessions."""
    d = x.index.to_series()
    good = fresh_series(x)
    r = (100 * np.log(x.close).diff()).where(good)
    gap = (100 * np.log(x.open / x.close.shift())).where(good)
    day = (100 * np.log(x.close / x.open)).where(good)
    z, _, normal = standardize(r, 0.05)
    v = iv.reindex(x.index)
    f = pd.DataFrame(dict(r=r, normal=normal, z=z, gap=gap, day=day, iv=v))
    f["same_open"] = x.open.eq(x.close.shift()).where(gap.notna())
    f["cc"] = variance(r)
    f["rv"] = np.sqrt(f.cc)
    f["fv"] = f.rv.shift(-21)
    f["g2"], f["d2"] = variance(gap), variance(day)
    f["lag_gap_share"] = f.g2 / (f.g2 + f.d2)
    f["fg2"], f["fd2"] = f.g2.shift(-21), f.d2.shift(-21)
    f["premium"] = f.iv - f.fv
    f["carry"] = f.iv - f.rv
    f["iv_change"] = v.diff().where(good)
    f["v_z"], _, _ = standardize(f.iv_change, 0.05)
    f["five_z"] = r.rolling(5).sum() / (np.sqrt(5) * normal.shift(4))
    f["quiet"] = z.abs().rolling(21).max()
    for h in (1, 5, 10, 21, 22):
        f[f"end{h}"] = d.shift(-h)
        f[f"ret{h}"] = r.rolling(h).sum().shift(-h)
        f[f"div{h}"] = v.shift(-h) - v
    f["big_fall21"] = z.le(-2).astype(float).where(z.notna()).rolling(21).max().shift(-21)
    f["delayed"] = f.ret22 - f.ret1
    f["iv_delayed"] = f.div22 - f.div1
    f["next_open"] = f.ret21 - gap.shift(-1)
    f["delayed_premium"] = v.shift(-1) - f.fv.shift(-1)
    f["rv_rank"] = trailing(f.rv, 1)
    for years in (1, 3, 10):
        f[f"p{years}"] = trailing(v, years)
    f["cell"] = cells(f.p1, f.carry)
    f["up"] = r.gt(0) & f.iv_change.notna()
    f["co_up"] = f.up & f.iv_change.gt(0)
    f = f.join(breadth[CLASSES])
    return f


def cells(rank, spread):
    where = np.select([rank.le(0.1), rank.ge(0.9)], ["low", "high"], default="middle")
    sign = np.where(spread.gt(0), "_above", "_below")
    return pd.Series(np.char.add(where, sign), index=rank.index).where(rank.notna() & spread.notna())


def relative(f, us):
    ref = previous(us.rename("us").to_frame().assign(us_date=us.index), f.index)
    f = f.join(ref)
    f["spread"] = f.iv - f.us
    f["relative_rank"], f["target"] = trailing(f.spread, 3, True)
    for h in (5, 10, 21):
        f[f"narrow{h}"] = -f.spread.diff(h).shift(-h)
        f[f"us_chg{h}"] = f.us.diff(h).shift(-h)
    return f


def fx_link(f, symbol, ins):
    x = read_panel(symbol)
    r = daily(symbol, x, ins).r
    dates = pd.bdate_range(x.index.min(), x.index.max())
    dates = dates[~(((dates.month == 1) & (dates.day == 1)) | ((dates.month == 12) & (dates.day == 25)))]
    v = np.sqrt(variance(r.reindex(dates), 5))
    known = pd.DataFrame(dict(fx_date=dates, fxv=v, fx_old=v.shift(5)))
    floor = 0.05 if symbol in ins.MANAGED else 0.01
    known["fx_jump"] = known.fxv / known.fx_old.clip(lower=floor * np.sqrt(252)) - 1
    # A forecast made in Asia must not include the part of the already-open
    # New York day preceding the signal. Start measurement at its terminal cut.
    outcomes = pd.DataFrame(dict(fx_start=dates, ny_before=v))
    for h in (5, 21):
        outcomes[f"fx_end{h}"] = dates.to_series().shift(-h)
        outcomes[f"fx_move{h}"] = v.shift(-h) - v
    f = f.join(previous(known, f.index)).join(previous(outcomes, f.index, forward=True))
    f["iv_jump"] = f.iv / f.iv.shift(5) - 1
    return f


def curve_link(f, d, key):
    a = pd.DataFrame(dict(slope=d.m2 - d.m1, curve_date=d.index, near=d.near, far=d.far))
    if key == "VIX":
        return f.join(a)
    return f.join(previous(a, f.index))


def build(spots, closes, curves, breadth, events, ins):
    frames = {}
    for key, (under, *_) in CONFIG.items():
        f = base_features(spots[under], closes[key], breadth)
        if key in RELATIVE:
            f = relative(f, closes["VIX"])
        if key in CURRENCIES:
            f = fx_link(f, CURRENCIES[key], ins)
        if key in curves:
            f = curve_link(f, curves[key], key)
        for state in ("election", "us_vote", "budget", "lunar", "policy"):
            selected = events.loc[events["index"].eq(key) & events.state.eq(state)]
            if len(selected):
                f[state] = f.index.isin(selected.signal)
        frames[key] = f
    frames["KOSPI"] = base_features(spots["KOSPI"], closes["VKOSPI"], breadth)
    return frames


def era_ok(index, end):
    """Purge all outcomes extending beyond the train split."""
    return end.notna() & ((index >= SPLIT) | end.lt(SPLIT))


def period(index, label):
    if label == PERIODS[0]:
        return index < SPLIT
    if label == PERIODS[1]:
        return index >= SPLIT
    if label == PERIODS[2]:
        return np.ones(len(index), dtype=bool)
    raise KeyError(label)


def directions(key):
    return [
        ("fall", 1),
        ("melt", -1),
        ("quiet21", -1),
        ("top", 1),
        ("bottom", -1),
        ("co_up", 1),
        ("election", 1),
        ("us_vote", 1),
        ("budget", 1),
        ("lunar", 1),
        ("policy", 1),
    ] + [("like_" + a, 1 if a.endswith("above") else -1) for a in CELLS]


@dataclass
class Spec:
    group: str
    name: str
    key: str
    field: str
    sign: int
    outcome: pd.Series
    reference: pd.Series
    signal: pd.Series
    end: pd.Series
    pair: bool = False
    # Estimand is the event minus the all-eligible mean within market and era.
    # For a paired premium test it is the positive fraction minus one half.

    @property
    def uid(self):
        return ".".join((self.group, self.name, self.key))

    @property
    def unit(self):
        return (
            "share"
            if self.pair or self.field == "big_fall21"
            else "log_pct"
            if self.field.startswith("ret")
            else "vol_points"
        )

    def mask(self, event=True):
        valid = self.outcome.notna() & era_ok(self.end.index, self.end)
        return valid & self.reference & (self.signal if event else True)


def specifications(frames, event_scope):
    """Generate the entire family, including no-data partitions. No sample selection."""
    out = []
    for key, f in frames.items():
        always = pd.Series(True, index=f.index)
        base = f.iv.notna() & f.z.notna() & f.rv.notna()

        def add(group, name, field, sign, signal, ref=base, *, end="end21", pair=False):
            y = f[field].astype(float)
            out.append(
                Spec(
                    group, name, key, field, sign, y, ref.fillna(False), signal.fillna(False), f[end], pair
                )
            )

        if key != "KOSPI":
            add("T1", "positive", "fv", 1, always, pair=True)
            for month in ("2015-08", "2020-03", "2024-08", "2026"):
                tag = pd.Series(f.index.strftime("%Y-%m" if "-" in month else "%Y") == month, index=f.index)
                add("T1", month, "premium", -1, tag)
            for state, sign in directions(key):
                ref = base
                if state == "fall":
                    flag = f.z.le(-2)
                elif state == "melt":
                    flag, ref = f.five_z.ge(2), base & f.five_z.notna()
                elif state == "quiet21":
                    flag, ref = f.quiet.lt(2), base & f.quiet.notna()
                elif state in {"top", "bottom"}:
                    flag = f.p1.ge(0.9) if state == "top" else f.p1.le(0.1)
                    ref = base & f.p1.notna()
                elif state == "co_up":
                    flag, ref = f.co_up, base & f.iv_change.notna()
                elif state.startswith("like_"):
                    flag = f.cell.eq(state[5:])
                    ref = base & f.cell.notna()
                elif (key, state) in event_scope:
                    flag = f[state] if state in f else ~always
                else:
                    continue
                add("T2", state, "premium", sign, flag, ref)
        if key in COUP or key == "KOSPI":
            for field, sign in [("ret21", -1), ("div21", 1), ("big_fall21", 1)]:
                add("T3", "warn_" + field, field, sign, f.co_up, base & f.up)
                add("T3", "surge_" + field, field, sign, f.co_up & f.v_z.ge(2), base & f.up & f.v_z.notna())
        if key in RELATIVE:
            for tag, side in [("wide", 1), ("cheap", -1)]:
                r = f.relative_rank
                edge = r.ge(0.9) if side == 1 else r.le(0.1)
                same = r.ge(0.5) if side == 1 else r.lt(0.5)
                flag = edge & ~edge.shift(1, fill_value=False) & r.shift().notna()
                add("T4", tag, "narrow21", side, flag, base & same & r.shift().notna())
        if key != "KOSPI":
            add("T5", "overnight", "premium", -1, f.lag_gap_share.ge(0.50), base & f.lag_gap_share.notna())
        if key in CURRENCIES:
            ok = base & f.fx_jump.notna() & f.iv_jump.notna()
            add("T6", "fx_leads", "div5", 1, f.fx_jump.ge(0.50), ok & f.iv_jump.le(0.10), end="end5")
            add("T6", "iv_leads", "fx_move5", 1, f.iv_jump.ge(0.20), ok & f.fx_jump.le(0.10), end="fx_end5")
        if key in ("VIX", "VSTOXX"):
            ref = base & f.slope.notna()
            add("T7", "inverted_iv", "div21", -1, f.slope.lt(0), ref)
            add("T7", "inverted_gap", "premium", 1, f.slope.lt(0), ref)
    if len({s.uid for s in out}) != len(out):
        raise ValueError("Colliding test names")
    return out
