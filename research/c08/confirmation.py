"""C08 Part 3. Independent clocks for the price action, prior release and outcome.

Run after the calendar freeze. The unadjusted grid stays in .cache until the
joint BH pass. No raw prices or individual release values leave the cache.
"""
from __future__ import annotations

import gzip
import hashlib
import io
import json
from functools import lru_cache

import numpy as np
import pandas as pd

from snapshots import CACHE, DRAWS, END, ROOT, SEED, STUDY, blob, stage

HORIZON = 63
LAG_MIN, LAG_MAX, MIN_REPORTS = 30, 270, 7
ERAS = {
    "2000-17": (pd.Timestamp("2000-01-01"), pd.Timestamp("2017-12-31")),
    "2018+": (pd.Timestamp("2018-01-01"), END),
}
TL_NAMES = ("TL1_P", "TL1_S", "TL1_M")
MKT_NAMES = ("MA5", "M1_HL", "M1_C", "M2_HL", "M2_C")
TL_SYMBOL = {"US2Y": "UST2Y", "ASX200": "AS51", "TAIEX": "TWSE"}
# Do not substitute a series with observations accruing between infrequent publications or a sub-year yield archive.
BATCH_OR_LATE = {"AU2Y", "CH2Y", "IN2Y", "KR2Y"}


def dayno(index):
    return pd.DatetimeIndex(index).to_numpy(dtype="datetime64[D]").astype("int64")


def empty():
    return pd.Series(index=pd.DatetimeIndex([]), dtype="int8")


@lru_cache(maxsize=1)
def reference():
    """Materialize the unchanged, pinned C01 features and TL1 change logic."""
    stage()
    import features
    from scripts.trendlabels.trendlabels import changes
    return features, changes


def read_prices():
    """Collect aligned, unfilled observations. Require explicit availability for markets."""
    def table(stem):
        x = pd.read_csv(CACHE / (stem + ".csv"), index_col="date", parse_dates=["date"], low_memory=False,
                        float_precision="round_trip")
        if not x.index.is_unique or not x.index.is_monotonic_increasing:
            raise ValueError(f"Bad ordering in {stem}")
        return x.loc[:END]

    tapes = {}
    for stem in ("fx", "markets", "fx_other"):
        c = table(stem)
        known = table(stem + "_available") if stem == "markets" else None
        h = table(stem + "_high") if stem != "fx_other" else None
        l = table(stem + "_low") if stem != "fx_other" else None
        for symbol in c.columns:
            if symbol in tapes:
                raise ValueError(f"Duplicate {symbol}")
            x = c[symbol].dropna().to_frame("close")
            if x.empty:
                continue
            x["high"] = h[symbol] if h is not None and symbol in h else np.nan
            x["low"] = l[symbol] if l is not None and symbol in l else np.nan
            x["available"] = x.index if known is None else pd.to_datetime(known[symbol])
            tapes[symbol] = x
    return tapes


def action_clock(dates, available, size):
    """Use the last required publication and retain only the newest quote then observable.

    A historic batch contains many closes but gives at most one current state.
    A late old quote must never replace a more recent published close.
    """
    dates = pd.DatetimeIndex(dates)
    available = pd.DatetimeIndex(available)
    if (available < dates).any():
        raise ValueError("Price released before its reference date")
    pub = pd.Series(dayno(available), dtype=float).mask(available.isna())
    ready = pub.rolling(size).max()
    admissible = ready.notna() & (ready <= dayno(dates) + 7)
    # In release order, the greatest observation index seen by each as-of date.
    order = np.argsort(pub.fillna(np.inf).to_numpy(), kind="stable")
    stamps = pub.to_numpy()[order]
    last = np.searchsorted(stamps, ready.fillna(-np.inf), side="right") - 1
    live = np.maximum.accumulate(order)[last] == np.arange(len(dates))
    # These are whole civil days. Only convert finite days, keeping missing
    # windows out of pandas' float-to-nanoseconds conversion.
    take = (admissible & live).to_numpy()
    resolved = np.full(len(dates), np.datetime64("NaT"), dtype="datetime64[ns]")
    resolved[take] = ready.to_numpy()[take].astype("int64").astype("datetime64[D]")
    return pd.DatetimeIndex(resolved)


def price_turns(x):
    """Each dated series includes its eligible non-firing observations as zero."""
    features, _ = reference()
    if not x.index.is_unique or not x.index.is_monotonic_increasing:
        raise ValueError("Non-unique or unsorted prices")
    if x.empty:
        return {k: empty() for k in MKT_NAMES}
    candles = x[["close", "high", "low"]].reset_index(drop=True)
    candles["date"] = x.index
    if not np.isfinite(candles.close).all():
        raise ValueError("Missing close")
    ranges = (np.isfinite(candles.high) & np.isfinite(candles.low)
              & candles.high.ge(candles.close) & candles.low.le(candles.close))
    candles.loc[~ranges, ["high", "low"]] = np.nan
    hl = features.price_features(candles.copy())
    co = features.price_features(candles.assign(high=np.nan, low=np.nan))
    same = hl.segment.eq(hl.segment.shift())
    ma = hl.close.groupby(hl.segment).transform(lambda z: z.rolling(5).mean())
    side = features.sma_compare(hl.close, ma)
    through = np.select(
        [(side > 0) & (side.shift() <= 0), (side < 0) & (side.shift() >= 0)], [1, -1],
        default=0,
    )
    clocks = {w: action_clock(x.index, x.available, w) for w in (6, 36)}

    def stream(ok, direction, size):
        when = clocks[size]
        mask = ok.to_numpy() & when.notna() & (when <= END)
        result = pd.Series(np.asarray(direction)[mask], index=when[mask], dtype="int8")
        if not result.index.is_unique or not result.index.is_monotonic_increasing:
            raise ValueError("Ambiguous release clock")
        return result

    out = {"MA5": stream(same & side.notna() & side.shift().notna(), through, 6)}
    # The two consecutive C01 states need the union of the two prior five-bar
    # windows. If any range is missing, compute BOTH states from closes alone.
    full = ranges.shift(fill_value=False).rolling(6).sum().eq(6)
    for src, suffix, choose in ((hl, "_HL", full), (co, "_C", ~full)):
        now, old = src.state, src.state.shift()
        ok = same & choose & now.ne("") & old.ne("")
        fixed = src.trend.eq(src.trend.shift())
        m1 = fixed & old.eq("M0") & now.eq("M1")
        m2 = fixed & old.isin(["M0", "M1"]) & now.eq("M2")
        for name, moved in (("M1", m1), ("M2", m2)):
            out[name + suffix] = stream(ok, np.where(moved, -src.trend, 0), 36)
    return out


def tl1(history):
    """Apply the actual TL1 reversal flags to the score-free d/p/s/m snapshot."""
    _, changes = reference()
    dates, values = [], []
    previous = None
    for raw in history:
        date = pd.Timestamp(raw["d"])
        if date > END:
            continue
        state = {"primary": raw["p"], "short": raw["s"], "mom": raw["m"]}
        if previous is not None:
            if date <= prior_date:
                raise ValueError("Out-of-order TL1 rows")
            items = changes(previous, state)
            # A transition into a flat primary carries no signed direction.
            flags = [any(s.startswith(prefix) for s in items) for prefix in
                     ("primary trend", "short trend", "momentum turned")]
            signs = [state["primary"] or 0, state["short"], np.sign(state["mom"])]
            dates.append(date)
            values.append([int(v) if flag else 0 for flag, v in zip(flags, signs, strict=True)])
        previous, prior_date = state, date
    table = pd.DataFrame(values, index=pd.DatetimeIndex(dates), columns=TL_NAMES, dtype="int8")
    return {name: table[name] for name in TL_NAMES}


def tl1_book():
    doc = json.loads(blob("trend-data", "labels.json"))
    if doc["version"] != "TL1":
        raise ValueError("Unexpected trend label version")
    book = {r["asset"]: tl1(r["history"]) for r in doc["rows"]}
    if any(len(v) and v.index[0] + pd.Timedelta(days=HORIZON) <= END
           for series in book.values() for v in series.values()):
        raise ValueError("TL1 coverage differs from the frozen short-history design")
    return book


def proxy_for(family, instrument, local, tapes):
    if family.lower().startswith(("equity", "fx")):
        return instrument
    fx, equity, rate = local
    if rate in BATCH_OR_LATE:
        rate = ""
    order = (rate, fx, equity) if family.lower().startswith("policy") else (equity, fx, rate)
    return next((x for x in order if x and x in tapes), "")


def quote_sign(proxy):
    """Positive economic orientation means up for XXXUSD, down for USDXXX."""
    return -1 if proxy.startswith("USD") and len(proxy) == 6 else 1


def releases(history):
    """Only distinct eligible publication days count toward the minimum history."""
    if not isinstance(history.index, pd.DatetimeIndex) or not history.index.is_unique:
        raise ValueError("Need one observation per reference month")
    if not history.index.to_period("M").is_unique:
        raise ValueError("Ambiguous reference month")
    keep = history["usable"].eq(True) & history["eligible"].eq(True)
    a = history.loc[keep, ["available", "direction"]].copy()
    a["available"] = pd.to_datetime(a["available"])
    if a.available.isna().any() or (a.available < a.index).any() or not a.direction.isin([-1, 0, 1]).all():
        raise ValueError("Missing or invalid eligible lead stamp")
    days = dayno(a.available)
    return {side: np.unique(days if not side else days[a.direction.to_numpy() == side])
            for side in (-1, 0, 1)}


def lead_match(t, reports, sign):
    """A prior turn needs an actual release in the closed [t−270, t−30] interval."""
    def count(days):
        return (np.searchsorted(days, t - LAG_MIN, side="right")
                - np.searchsorted(days, t - LAG_MAX, side="left"))
    return count(reports[0]) >= MIN_REPORTS, count(reports[sign]) > 0


def covered(times, known):
    """One vote per target event, however many fires preceded it."""
    return np.searchsorted(times, known) > np.searchsorted(times, known - HORIZON)


def successes(times, known):
    """One vote per fire, however many recognitions followed it."""
    return (np.searchsorted(known, times + HORIZON, side="right")
            > np.searchsorted(known, times, side="right"))


def rng_for(*fields):
    key = "|".join(map(str, (SEED, "confirmation", *fields)))
    return np.random.Generator(np.random.PCG64(int.from_bytes(
        hashlib.sha256(key.encode("utf-8")).digest()[:8], "little")))


def placebo(days, known, strata, actual, rng):
    """Draw without replacement within strata, preserving overlaps by event identity.

    A date is summarized by the contiguous range of recognised events it covers.
    Multivariate hypergeometric draws on these categories are exactly equivalent
    to uniform date subsets of fixed size without replacement. Empty intervals
    form a single category. This avoids materializing large day x draw arrays.
    """
    hits = np.zeros(DRAWS, dtype=np.int32)
    seen = np.zeros((DRAWS, len(known)), dtype=bool)
    exchangeable = 0
    n = int(actual.sum())
    if not n:
        return np.nan, 0.0 if len(known) else np.nan, np.nan, exchangeable
    lo = np.searchsorted(known, days, side="right")
    hi = np.searchsorted(known, days + HORIZON, side="right")
    width = len(known) + 1
    groups = np.where(hi > lo, 1 + lo * width + hi, 0)
    obs = np.count_nonzero(groups[actual])
    for label in np.unique(strata[actual]):
        keep = strata == label
        draw_n = np.count_nonzero(actual[keep])
        ids, freq = np.unique(groups[keep], return_counts=True)
        if draw_n < freq.sum():
            exchangeable += draw_n
        if len(ids) == 1 or draw_n == freq.sum():
            simulated = np.broadcast_to([draw_n] if len(ids) == 1 else freq,
                                        (DRAWS, len(ids)))
        else:
            simulated = rng.multivariate_hypergeometric(freq, draw_n, size=DRAWS, method="marginals")
        for code, counts in zip(ids, simulated.T, strict=True):
            if code:
                start, stop = divmod(code - 1, width)
                hits += counts.astype(np.int32)
                seen[:, start:stop] |= counts[:, None] > 0
    precision = hits.mean() / n
    coverage = seen.mean() if seen.size else np.nan
    p = (1 + np.count_nonzero(hits >= obs)) / (DRAWS + 1)
    return precision, coverage, p, exchangeable


def compare(days, opportunities, phase, known, enough, aligned, seed_fields):
    """Calculate within a single cohort. Arrays arrive in chronological order.

    `opportunities` is true at a directional fire, false on the other calculable
    days. Exclude missing phase and insufficient release history before comparing
    desk alone with desk plus prior lead. The denominator for event coverage is
    fixed across both arms. Precision instead counts individual fires.
    """
    phase_ok = phase != ""
    ok = phase_ok & enough
    t = days[ok]
    fired = opportunities[ok]
    matched = aligned[ok] & fired
    n, n_plus = int(fired.sum()), int(matched.sum())
    seen = known[covered(t, known)]
    n_events = len(seen)
    response = successes(t, seen)
    n_hit, n_plus_hit = int(response[fired].sum()), int(response[matched].sum())
    n_cov = int(covered(t[fired], seen).sum())
    n_plus_cov = int(covered(t[matched], seen).sum())
    out = dict(n_phase_gap=int(np.count_nonzero(~phase_ok & opportunities)),
               n_release_gap=int(np.count_nonzero(phase_ok & ~enough & opportunities)),
               n_eligible=len(t), n_events=n_events, n_days=len(np.unique(seen)),
               n=n, n_hit=n_hit, n_plus=n_plus, n_plus_hit=n_plus_hit,
               hit_rate=n_cov / n_events if n_events else np.nan,
               hit_rate_plus=n_plus_cov / n_events if n_events else np.nan,
               precision=n_hit / n if n else np.nan,
               precision_plus=n_plus_hit / n_plus if n_plus else np.nan,
               false_alarm=(n-n_hit) / n if n else np.nan,
               false_alarm_plus=(n_plus-n_plus_hit) / n_plus if n_plus else np.nan)
    if not n:
        reason = ("phase_gap" if not phase_ok.any() else
                  "release_gap" if not len(t) else "no_fire")
        return dict(out, desk_null_hit=out["hit_rate"], placebo_hit=out["hit_rate_plus"],
                    n_free=0, reason=reason)
    # Use distinct random streams even if firings happen to coincide.
    months = t.astype("datetime64[D]").astype("datetime64[M]").astype("int64") % 12
    strata = np.unique(phase[ok], return_inverse=True)[1] * 12 + months
    ref, ref_cov, _, _ = placebo(t, seen, strata, fired, rng_for(*seed_fields, "days"))
    selected = matched[fired]
    p0, c0, p, exchangeable = placebo(t[fired], seen, strata[fired], selected,
                                       rng_for(*seed_fields, "fires"))
    reason = ("no_prior_turn" if not n_plus else
              "no_event" if not n_events else
              "fixed_strata" if not exchangeable else "")
    return dict(out, desk_null_precision=ref, desk_null_hit=ref_cov,
                placebo_precision=p0, placebo_hit=c0, placebo_false_alarm=1-p0,
                n_free=exchangeable, p=p, reason=reason)


def timing_for(actions, sign, date, known):
    """Descriptive dates alone, never input to the matched tests."""
    all_times = dayno(actions.index)
    fires = all_times[actions.to_numpy() == sign]
    date, known = dayno([date, known])
    output = {}
    for tag, centre, start, stop, last in (
        ("pre_date", date, date - HORIZON, date, True),
        ("from_date", date, date, date + HORIZON + 1, False),
        ("pre_known", known, known - HORIZON, known, True),
        ("from_known", known, known, known + HORIZON + 1, False),
    ):
        i, j = np.searchsorted(fires, [start, stop])
        m, n = np.searchsorted(all_times, [start, stop])
        output["obs_" + tag] = int(n - m)
        output["n_" + tag] = int(j - i)
        diff = fires[j-1 if last else i] - centre if j > i else ""
        output[tag + "_d"] = diff
    for tag, centre in (("date", date), ("known", known)):
        i, j = np.searchsorted(fires, [centre - HORIZON, centre + HORIZON + 1])
        output["all_" + tag + "_d"] = "|".join(map(str, fires[i:j] - centre))
    return output


def timing(group, frame, desk, direction, instrument):
    for name in MKT_NAMES + TL_NAMES:
        actions = desk.get(name, empty())
        for record in frame.itertuples(index=False):
            date, known = pd.Timestamp(record.date), pd.Timestamp(record.known)
            if pd.isna(known) or pd.isna(date) or known < date or known > END:
                raise ValueError(f"Invalid recognition date in {group}")
            yield dict(status=STUDY, **group, date=date.date(), known=known.date(),
                       eligible=int(record.eligible), proxy=instrument, direction=direction,
                       desk=name, **timing_for(actions, direction, date, known))


def gap(reason, **labels):
    """Asterisk denotes all nested unavailable cells, never a pooled estimate."""
    return dict(labels, n=0, n_hit=0, n_plus=0, n_plus_hit=0, n_events=0, n_days=0,
                n_eligible=0, reason=reason)


def scores(panel, group, frame, proxy, direction, sign, desk, leads, phases):
    """Yield all evaluable comparisons plus explicit zero-support entries."""
    eco, family, symbol, event = group.values()
    calendar = panel.support(eco, family, symbol, event, known=True)
    span = (panel.span(eco, family, symbol, known=True) if calendar.any()
            else (pd.NaT, pd.NaT))
    for period, (a, b) in ERAS.items():
        labels = dict(status=STUDY, **group, proxy=proxy, direction=direction, period=period)
        all_methods = dict(labels, desk="*", series="*")
        yield gap("TL1_short", **labels, desk="TL1", series="*")
        if not proxy or not any(len(desk[k]) for k in MKT_NAMES):
            yield gap("no_proxy", **all_methods)
            continue
        if not leads:
            yield gap("no_lead", **all_methods)
            continue
        if any(pd.isna(edge) for edge in span):
            yield gap("no_calendar", **all_methods)
            continue
        start, stop = max(a, span[0]), min(b, span[1])
        last = stop - pd.Timedelta(days=HORIZON)
        if last < start:
            yield gap("no_calendar", **all_methods)
            continue
        known = dayno(frame.loc[frame.eligible.eq(1) & (frame.known > start)
                                & (frame.known <= stop), "known"].sort_values())
        sessions = {}
        for name in MKT_NAMES:
            actions = desk[name]
            if actions.empty:
                continue  # An absent basis is still shown on the event ledger.
            i, j = actions.index.searchsorted([start, last + pd.Timedelta(days=1)])
            if i == j:
                yield gap("price_gap", **labels, desk=name, series="*")
                continue
            days = actions.index[i:j]
            complete = panel.complete(calendar, days, days + pd.Timedelta(days=HORIZON))
            fired = actions.to_numpy()[i:j] == direction
            censored = int(np.count_nonzero(fired & ~complete))
            if not complete.any():
                yield gap("target_gap", **labels, desk=name, series="*", n_target_gap=censored)
                continue
            sessions[name] = (dayno(days[complete]), fired[complete],
                              phases[name][i:j][complete], censored)
        if not sessions:
            continue
        first_day, last_day = dayno([start, last])
        for series, reports in leads.items():
            support = (reports[0] >= first_day - LAG_MAX) & (reports[0] <= last_day - LAG_MIN)
            if np.count_nonzero(support) < MIN_REPORTS:
                yield gap("release_gap", **labels, desk="*", series=series)
                continue
            for name, (times, triggers, bins, censored) in sessions.items():
                enough, aligned = lead_match(times, reports, sign)
                rng_key = (*group.values(), proxy, period, name, series)
                metrics = compare(times, triggers, bins, known, enough, aligned, rng_key)
                yield dict(labels, desk=name, series=series, n_target_gap=censored, **metrics)


def run(panel):
    tapes, tl = read_prices(), tl1_book()

    @lru_cache(maxsize=None)
    def desk_for(proxy):
        price = (price_turns(tapes[proxy]) if proxy in tapes else
                 {k: empty() for k in MKT_NAMES})
        flags = tl.get(TL_SYMBOL.get(proxy, proxy), {})
        return {**price, **{k: flags.get(k, empty()) for k in TL_NAMES}}

    @lru_cache(maxsize=None)
    def phase_for(economy, proxy):
        streams = desk_for(proxy)
        values = {}
        for k in MKT_NAMES:
            dates = streams[k].index
            if dates.empty:
                continue
            bins = np.asarray(panel.phase(economy, dates))
            if bins.shape != (len(dates),) or pd.isna(bins).any():
                raise ValueError(f"Unexpected phase data, {economy} {proxy} {k}")
            values[k] = bins.astype(str)
        return values

    @lru_cache(maxsize=None)
    def leads_for(economy):
        return {k: releases(df) for k, df in panel.activities(economy)}

    result, ledger = [], []
    for eco, family, symbol, event, frame in panel.event_groups():
        group = dict(economy=eco, family=family, instrument=symbol, event=event)
        frame = frame.copy()
        frame["date"] = pd.to_datetime(frame["date"])
        frame["known"] = pd.to_datetime(frame["known"])
        frame["eligible"] = pd.to_numeric(frame["eligible"]) if "eligible" in frame else 1
        if not frame.eligible.isin([0, 1]).all():
            raise ValueError(f"Bad event eligibility for {group}")
        frame["eligible"] = frame["eligible"].astype(int)
        proxy = proxy_for(family, symbol, panel.LOCAL.get(eco, ("", "", "")), tapes)
        sign = panel.activity_sign(symbol, event)
        if sign not in (-1, 1):
            raise ValueError(f"Missing economic direction for {group}")
        direction = sign * quote_sign(proxy)
        desk = desk_for(proxy)
        ledger.extend(timing(group, frame, desk, direction, proxy))
        leads = {k: v for k, v in leads_for(eco).items() if k != symbol}
        result.extend(scores(panel, group, frame, proxy, direction, sign, desk, leads,
                             phase_for(eco, proxy)))
    keys = ["economy", "family", "instrument", "event", "proxy", "direction"]
    order = (["status"] + keys + [
        "period", "desk", "series", "n_eligible", "n_target_gap", "n_phase_gap", "n_release_gap",
        "n_events", "n_days", "n", "n_hit", "n_plus", "n_plus_hit", "hit_rate", "hit_rate_plus",
        "precision", "precision_plus", "false_alarm", "false_alarm_plus",
        "desk_null_precision", "desk_null_hit", "placebo_precision", "placebo_hit",
        "placebo_false_alarm", "n_free", "p", "reason",
    ])
    grid = pd.DataFrame(result).reindex(columns=order)
    cell_key = keys + ["period", "desk", "series"]
    if grid.empty or grid.duplicated(cell_key).any():
        raise ValueError("Empty or duplicated Part 3 grid")
    for k in ("n_target_gap", "n_phase_gap", "n_release_gap", "n_free"):
        grid[k] = grid[k].astype("Int64")
    assert (grid.n >= grid.n_plus).all() and (grid.n_hit >= grid.n_plus_hit).all()
    assert grid.p.notna().equals(grid.n_plus > 0)
    assert (grid.hit_rate_plus.fillna(0) <= grid.hit_rate.fillna(0)).all()
    grid = grid.sort_values(cell_key, kind="stable")
    timing_table = pd.DataFrame(ledger).sort_values(keys + ["date", "known", "desk"], kind="stable")
    return grid, timing_table


def main():
    from freeze import verify
    verify()
    import panel
    grid, timing_table = run(panel)
    raw = CACHE / "confirmation.csv"
    ledger = ROOT / "confirmation_timing.csv.gz"
    grid.to_csv(raw, index=False, float_format="%.12g")
    with ledger.open("wb") as f, gzip.GzipFile(fileobj=f, filename="", mode="wb", mtime=0) as z:
        with io.TextIOWrapper(z, encoding="utf-8", newline="") as stream:
            timing_table.to_csv(stream, index=False, lineterminator="\n")
    print(STUDY, len(grid), "Part 3 rows,", grid.p.count(), "with placebo tests,",
          len(timing_table), "timing rows,", raw.stat().st_size, "+", ledger.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
