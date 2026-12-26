"""Create as-of feature states before joining forward labels. No price files in Git."""
from __future__ import annotations

from hashlib import sha256
from functools import lru_cache

import numpy as np
import pandas as pd

from design import (ASOF_FX, BREAK, CLASS, COST, END, FLOOR, HORIZONS, LAST, LINKS,
                    MARKETS, ROOT, SIGNALS, START, TIMED, WORK, costs, save)
from sessions import (cut_times, schedule_matrix, sessions, stamp_rows, venue)


def trailing_scale(x, length, floor):
    """Today's denominator excludes today's move, even after a missing link."""
    return (1.2533 * x.abs().rolling(length).mean().shift(1)).clip(lower=floor)


def flag(valid, test):
    return np.where(valid, np.asarray(test).astype(float), np.nan)


def week_inside(high, low):
    """Only Fridays with two completed, populated weeks. Never forward-fill."""
    week = high.index.to_period("W-FRI").end_time.normalize()
    temp = pd.DataFrame({"hi": high, "lo": low}, index=high.index)
    g = temp.groupby(week)
    counts = g.size()
    w = g.agg(hi=("hi", "max"), lo=("lo", "min"))
    w.loc[(counts < 3) | g.count().min(axis=1).ne(counts)] = np.nan
    prev = w.shift(freq="7D").reindex(w.index)
    ok = w.notna().all(axis=1) & prev.notna().all(axis=1)
    val = (w.hi < prev.hi) & (w.lo > prev.lo)
    tag = pd.Series(flag(ok, val), index=w.index)
    # The all-days base is retained for covered weeks. Weekday matching then
    # compares Friday with Friday, and distinguishes missing Friday candles.
    out = tag.reindex(high.index)
    out.loc[(high.index.weekday != 4) & high.notna()] = 0.
    return out


def states(m, bars):
    """Each input block has one economic cut, and no long suspensions."""
    is_rate = CLASS.get(m) == "rates"
    floor = FLOOR[m]
    linked = bars.close.shift() + bars.prev_adjust
    move = bars.close - linked
    if not is_rate:
        move = 1e4 * move / linked.abs().replace(0, np.nan)
    move = move.mask(bars.segment.ne(bars.segment.shift()))
    # Use only earlier valid moves. A checked same-clock provider change can
    # supply history, but never contributes a cross-provider return.
    valid = move.dropna()
    x = pd.DataFrame(index=valid.index)
    x["move"] = valid
    for window in [21, 250]:
        denom = trailing_scale(valid, window, floor)
        x[f"z{window}"] = valid / denom
        x[f"floor{window}"] = flag(denom.notna(), denom == floor)
    abs_move = valid.abs()
    next_scale = (1.2533 * abs_move.rolling(21).mean()).clip(lower=floor)
    long_scale = (1.2533 * abs_move.rolling(250).mean()).clip(lower=floor)
    x["scale"] = next_scale
    x["short_ratio"] = np.log(
        (1.2533 * abs_move.rolling(5).mean()).clip(lower=floor) / next_scale).clip(-3, 3)
    x["slow_ratio"] = np.log(next_scale / long_scale).clip(-3, 3)
    x["abs_z"] = x.z21.abs().clip(upper=6)
    rv = (valid.pow(2).rolling(21).mean()) ** .5
    hist = rv.shift().rolling(252)
    x["rv"] = rv
    x["rv_rank"] = rv.rolling(253).rank(pct=True)
    x["rv_low"] = flag(hist.min().notna(), rv <= hist.min())
    x["rv_high"] = flag(hist.min().notna(), rv > hist.quantile(.9))
    for k in HORIZONS:
        extreme = x.z21.abs().rolling(k).max()
        x[f"big{k}"] = flag(extreme.notna(), extreme >= 2)
    stretch = valid.rolling(21).sum() / (next_scale.shift(21) * np.sqrt(21))
    x["z21_move"] = flag(stretch.notna(), stretch.abs() >= 2)
    x["move_z21"] = stretch
    x = x.reindex(bars.index)
    # Forward adjust prices for past switches only, so every historical level
    # comparison is invariant to changes in future spreads.
    gap = bars.prev_adjust.cumsum()
    c = bars.close - gap
    hi, lo = bars.high - gap, bars.low - gap
    r = c.rolling(21).max() - c.rolling(21).min()
    if not is_rate:
        r = r / bars.close.abs().replace(0, np.nan)
    q = r.shift().rolling(756).quantile(.10)
    x["tight_range"] = flag(q.notna() & r.notna(), r <= q)
    x["inside_week"] = week_inside(hi, lo)
    if CLASS.get(m) == "commodity":
        # Daily OHLC can include trades after settlement. Wait one session.
        x["inside_week"] = x.inside_week.shift(1)
    x["inside_close"] = week_inside(c, c)
    x["extreme52"] = flag(c.rolling(252).min().notna(), (c == c.rolling(252).max()) |
                          (c == c.rolling(252).min()))
    x["roll"] = bars.roll
    x["fx_ny"] = bars.fx_ny
    return x


def forward(z, h):
    path = np.stack([z.shift(-j).to_numpy() for j in range(1, h + 1)], axis=1)
    valid = np.isfinite(path).all(axis=1)
    big = np.abs(path) >= 2
    hit = big.any(axis=1)
    y = flag(valid, hit)
    first = np.take_along_axis(path, big.argmax(axis=1)[:, None], axis=1)[:, 0]
    return y, np.where(hit & valid, first, np.nan)


def information_times(m, country, b):
    """Economic measurement clock and a separate publication clock."""
    nominal = stamp_rows(b.index, b.cut, b.zone)
    known = stamp_rows(b.index + pd.to_timedelta(b.lag, unit="D"), b.pub_cut, b.zone)
    # Per-row source clocks include early closes, historical bell changes and
    # closing-auction buffers. The venue session calendar is for forward tags.
    return nominal, pd.DatetimeIndex(np.maximum.accumulate(
        np.maximum(known.values, nominal.values)))


def known_state(x, known, close):
    i = known.searchsorted(close, "right") - 1
    good = i >= 0
    loc = np.maximum(i, 0)
    age = (x.index - x.index[loc]).days
    out = x.iloc[loc].copy().set_axis(x.index)
    out["state_date"] = x.index[loc]
    out["state_known"] = known[loc]
    out.loc[~good | (age > 16), :] = np.nan
    if (out.state_known > close).any():
        raise AssertionError("Own price from the future")
    return out


def build_tape(m, country, b):
    close, known = information_times(m, country, b)
    if not close.is_monotonic_increasing or close.has_duplicates:
        raise ValueError(f"Out-of-order cut {m}")
    reset = (b.index.to_series().diff().dt.days.gt(20) | b.fx_ny.ne(b.fx_ny.shift()) |
             b.zone.ne(b.zone.shift()))
    if "reset" in b:
        reset |= b.reset.astype(bool)
    parts = []
    for _, loc in b.groupby(reset.cumsum()).indices.items():
        bars = b.iloc[loc]
        x = states(m, bars)
        a = known_state(x, known[loc], close[loc])
        out = a.drop(columns=["move", "floor21", "floor250", "roll", "fx_ny"])
        out["cut_utc"], out["available"] = close[loc], known[loc]
        out["market"], out["country"] = m, country
        out["class"] = CLASS.get(m, "equity")
        out["ny17"] = (bars.fx_ny == 1) | (CLASS.get(m) != "FX")
        out["age_hours"] = bars["age_hours"].fillna(0) if "age_hours" in bars else 0.
        out["segment"] = bars.segment
        out["roll"] = bars.roll
        out["at_floor"] = x.floor21
        out["at_floor250"] = x.floor250
        out["actual_z"] = x.z21
        out["actual_z250"] = x.z250
        out["move"] = x.move
        out["zone"] = bars.zone
        out["usual_cut"] = bars.cut.mode().iat[0]
        out["clock"] = bars.cut
        for j in range(1, 6):
            out[f"zplus{j}"] = x.z21.shift(-j)
            out[f"zlong{j}"] = x.z250.shift(-j)
        for h in HORIZONS:
            last = x.index.to_series().shift(-h)
            resolved = out.available.shift(-h)
            ok = (resolved <= LAST) & ~((x.index.year < BREAK) & (last.dt.year >= BREAK))
            for length in (21, 250):
                y, signed = forward(x[f"z{length}"], h)
                suffix = "" if length == 21 else "_250"
                out[f"hit{h}{suffix}"] = np.where(ok, y, np.nan)
                out[f"first{h}{suffix}"] = np.where(ok, signed, np.nan)
            out[f"end{h}"] = last
            out[f"resolved{h}"] = resolved
            out[f"sum{h}"] = x.move.rolling(h).sum().shift(-h).where(ok)
            out[f"sq{h}"] = x.move.pow(2).rolling(h).sum().shift(-h).where(ok)
            out[f"roll{h}"] = x["roll"].rolling(h).max().shift(-h)
            endpoint = bars.close.shift(-h) - bars.close
            if CLASS.get(m) != "rates":
                endpoint = (1e4 * endpoint / bars.close.abs()).where(bars.close > 0)
            out[f"terminal{h}"] = endpoint.where(ok & (out[f"roll{h}"] == 0))
        parts.append(out)
    return pd.concat(parts)


def prices(coverage):
    books = {}
    for m, metadata in coverage.iterrows():
        if m not in set(MARKETS) | {"SOX"}:
            continue
        path = WORK / "bars" / f"{m}.csv"
        if sha256(path.read_bytes()).hexdigest() != metadata.tape_sha256:
            raise ValueError(f"Tape changed for {m}")
        b = pd.read_csv(path, index_col="date", parse_dates=["date"])
        if not b.index.is_monotonic_increasing or b.index.has_duplicates or b.index.max() > END:
            raise ValueError(f"Unclean sessions {m}")
        books[m] = build_tape(m, metadata.country, b)
    return books


def neighbours(m, t, books):
    """A fresh, publicly visible move in the immediately preceding target interval."""
    for col, (source, targets) in LINKS.items():
        if m not in targets or source not in books:
            continue
        s = books[source]
        ix = pd.DatetimeIndex(s.available).searchsorted(t.cut_utc, "right") - 1
        it = s.iloc[np.maximum(ix, 0)].set_axis(t.index)
        ok = ((ix >= 0) & (it.available > t.cut_utc.shift()) &
              ((t.cut_utc - it.available) < pd.Timedelta(days=5)) & it.actual_z.notna())
        if (it.available[ok] > t.cut_utc[ok]).any():
            raise AssertionError(f"Future {source} in {m}")
        t[col] = flag(ok, it.actual_z.abs() >= 2)
        t[col + "_date"] = pd.Series(s.index[np.maximum(ix, 0)], index=t.index).where(ok)
    if "us2y_big" in t and "us10y_big" in t:
        either = (t.us2y_big == 1) | (t.us10y_big == 1)
        t["us_rates_big"] = flag(either | (t.us2y_big.notna() & t.us10y_big.notna()), either)


def positioning(t, reports):
    if reports.empty:
        return
    rows = reports.sort_values("release")
    net = rows.net
    low, high = (net.shift().rolling(156, min_periods=104).quantile(q) for q in (.05, .95))
    observed = pd.DatetimeIndex(t.cut_utc)
    announcements = pd.DatetimeIndex(rows.release)
    pos = observed.searchsorted(announcements, "left")
    age = observed.take(np.minimum(pos, len(t) - 1)) - announcements
    printed = ((pos > 0) & (pos < len(t)) & (age <= pd.Timedelta(days=7)))
    prev = announcements.searchsorted(observed, "right") - 1
    latest = np.maximum(0, prev)
    covered = ((prev >= 0) & (observed - announcements.take(latest) <= pd.Timedelta(days=10))
               & low.notna().to_numpy()[latest])
    for col, test in [("cot_low", net < low), ("cot_high", net > high),
                      ("cot_tail", (net < low) | (net > high))]:
        valid = low.notna().to_numpy() & printed
        out = np.where(covered, 0., np.nan)
        # Keep only the latest report if two were first visible at one close.
        out[pos[valid]] = test[valid].astype(float)
        t[col] = out
    t["cot_observed"] = np.nan
    t.iloc[pos[printed], t.columns.get_loc("cot_observed")] = (
        rows.timing.ne("estimated calendar").to_numpy()[printed].astype(float))
    t["cot_release"] = np.nan
    t.iloc[np.unique(pos[printed]), t.columns.get_loc("cot_release")] = 1.


def make_schedule(m, t, archive=False, verified=False):
    # Clock changes are separate price regimes. Use the local venue calendar
    # within each, never the realised future non-missing bar dates.
    pieces = []
    for (zone, cut), part in t.groupby(["zone", "usual_cut"]):
        s = schedule_matrix(m, part.country.iat[0], part.index,
                            pd.DatetimeIndex(part.cut_utc), zone, cut, archive, verified)
        pieces.append(s)
    return pd.concat(pieces).sort_index()


def alternate_fx(books):
    """Isolate old local fixings and uninterrupted strict closing runs."""
    rows = []
    for m in MARKETS:
        if CLASS[m] != "FX":
            continue
        t = books[m]
        keep = (t.zone == "America/New_York") & (t.clock == "17:00")
        samples = {"primary": t[keep], "historical fixing": t[~keep]}
        if m in ASOF_FX:
            b = pd.read_csv(WORK / "bars_ny" / f"{m}.csv", index_col="date", parse_dates=["date"])
            b["reset"] = b.segment.ne(b.segment.shift())
            # At least 21 valid moves before the first normalised move.
            long_enough = b[b.groupby("segment").segment.transform("size") >= 23]
            samples["uninterrupted terminal quotes"] = (
                build_tape(m, t.country.iat[0], long_enough) if len(long_enough) else t.iloc[:0])
        books[m] = t[keep].copy()
        for label, a in samples.items():
            if a.empty and label != "uninterrupted terminal quotes":
                continue
            for h in HORIZONS:
                for period in ("all", "early", "late"):
                    y = a[f"hit{h}"]
                    cut = a.index.year < BREAK
                    if period != "all":
                        y = y[cut if period == "early" else ~cut]
                    rows.append(dict(market=m, clock=label, horizon=h, period=period,
                                     first=y.first_valid_index(), last=y.last_valid_index(),
                                     n=y.count(), hits=int(y.sum()), normal=y.mean()))
    save(pd.DataFrame(rows), "fx_windows.csv")


def assemble():
    source = pd.read_csv(ROOT / "coverage.csv", keep_default_na=False).set_index(
        "market", verify_integrity=True)
    books = prices(source)
    if len(set(books).intersection(MARKETS)) < 55:
        raise ValueError("Fewer than 55 markets")
    alternate_fx(books)
    cot = pd.read_csv(WORK / "cot.csv").merge(
        pd.read_csv(ROOT / "cot_releases.csv")[["asof", "timing"]], on="asof",
        how="left", validate="many_to_one")
    assert cot.timing.notna().all()
    cot["release"] = pd.to_datetime(cot.release, utc=True).dt.tz_localize(None)
    panels, retros, times, announcements = [], [], [], []
    for m in MARKETS:
        if m not in books:
            continue
        t = books[m].copy()
        neighbours(m, t, books)
        positioning(t, cot[cot.market == m])
        s = make_schedule(m, t)
        tracking = s.filter(regex=r"^announcement_")
        announcements.append(tracking.assign(market=m, date=t.index).reset_index(drop=True))
        t = t.join(s.drop(columns=tracking.columns))
        clean = make_schedule(m, t, verified=True)
        t = t.join(clean.drop(columns=["holiday_flag", "planned_1", "planned_3", "planned_5"]).add_prefix("verified_"))
        for h in HORIZONS:
            u = t[f"us_event_{h}"]
            o = t.get(f"own_event_{h}", np.nan)
            t[f"own_vs_us_{h}"] = np.where((o + u) == 1, o, np.nan)
        if (ROOT / "schedule_archive.csv").exists():
            archive = make_schedule(m, t, True).assign(market=m)
            retros.append(archive.rename_axis("date").reset_index())
        for h in HORIZONS:
            t[f"exact{h}"] = t[f"end{h}"].eq(t[f"planned_{h}"])
        for h in HORIZONS:
            t[f"ny{h}"] = t.ny17.rolling(22 + h).min().shift(-h).eq(1)
        t["year"] = t.index.year
        t["dow"] = t.index.weekday
        t["match_bin"] = np.where(t.rv_rank.isna(), 3, np.minimum(2,
                                     np.floor(t.rv_rank.fillna(.5) * 3))).astype(int)
        t["date"] = t.index
        # A signal and its outcome are separate. Only the former must have
        # been available by this cut. Do not drop a last row with unresolved y.
        t = t[(t.date >= START) & (t.date <= END) & (t.cut_utc <= LAST)]
        panels.append(t.reset_index(drop=True))
        last = t.iloc[-1]
        times.append(dict(market=m, entry=last.date.date(), close_utc=last.cut_utc.isoformat(),
                          clock=last.clock, zone=last.zone, last_public_state=last.state_date,
                          state_known_utc=str(last.state_known), floor=FLOOR[m],
                          last_quote_age_hours=last.age_hours, NY17_cut=bool(last.ny17)
                          if CLASS[m] == "FX" else None,
                          floor_days=int(t.at_floor.sum()), denom_days=t.at_floor.count(),
                          floor_days250=int(t.at_floor250.sum()), normal_days_1=t.hit1.count(),
                          NY17_rows=t.ny17.sum() if CLASS[m] == "FX" else None,
                          planned1=last.planned_1, planned3=last.planned_3, planned5=last.planned_5,
                          stale_days=(END - last.date).days))
        print("panel", m, len(t), flush=True)
    panel = pd.concat(panels, ignore_index=True)
    for f in SIGNALS:
        for h in HORIZONS if f in TIMED else [None]:
            name = f if h is None else f"{f}_{h}"
            if name not in panel:
                panel[name] = np.nan
    if retros:
        past = pd.concat(retros, ignore_index=True)
        past.to_pickle(WORK / "archive.pkl")
    if panel.duplicated(["market", "date"]).any():
        raise ValueError("Duplicate entry")
    pd.concat(announcements, ignore_index=True).to_pickle(WORK / "announcements.pkl")
    panel.to_pickle(WORK / "panel.pkl")
    save(pd.DataFrame(times).sort_values("close_utc"), "clocks.csv")
    save(costs(), "costs.csv")
    return panel


if __name__ == "__main__":
    assemble()
