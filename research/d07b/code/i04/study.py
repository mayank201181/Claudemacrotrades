"""Replay D07 t03 at sale 10 and 11, preserving distinct Korean and US calendars.

From research/d07b with the frozen D07 and common panels staged (see ../README.md),
run python code/i04/acquire.py, then python code/i04/study.py.
"""
from __future__ import annotations

import argparse
import io
import math
from itertools import product

import numpy as np
import pandas as pd

from acquire import CACHE, D07, OUT, fetch, git_blob
import common
import t03

CLOCKS = {
    "k": ("long KOSPI from the Seoul signal close", +1, 0.02),
    "d": ("long KOSPI from the next Seoul close", +1, 0.02),
    "f": ("short USDKRW from the same-day H.10 noon NY fix", -1, 0.105),
}
HORIZONS = {20: 35, 60: 100}
AGES = (10, 11)


def save(file, rows):
    pd.DataFrame(rows).to_csv(OUT / f"{file}.csv", index=False, date_format="%Y-%m-%d",
                              float_format="%.12g", lineterminator="\n")


def state(px):
    """Reuse C12 via D07. No rates or CFTC inputs are needed for these particular splits."""
    cols = {"fx_pre": "level", "fx_5d_pct": "w", "fx_21d_pct": "m",
            "above_50": "ma50", "above_200": "ma200", "ma_50": "mean50", "ma_200": "mean200"}
    assert px.index.is_monotonic_increasing and px.index.is_unique and px.gt(0).all()
    history = common.fx.state(px)[list(cols)].rename(columns=cols)
    history["pre"] = history.index
    return history


def paths(events, px, h, direction):
    """Gross close-to-close path diagnostics, including the starting wealth for drawdown."""
    out = []
    for event in events.itertuples():
        prices = px.loc[event.entry:event.exit]
        assert len(prices) == h + 1 and prices.index[0] == event.entry and prices.index[-1] == event.exit
        wealth = 1 + direction * (prices.to_numpy() / prices.iloc[0] - 1)
        assert min(wealth) > 0 and np.isclose(100 * (wealth[-1] - 1), direction * event.gross)
        dd = 100 * (wealth / np.maximum.accumulate(wealth) - 1)
        trough = dd.argmin()
        peak = wealth[:trough + 1].argmax()
        floor = 1 + wealth[1:].argmin()
        out.append(dict(peak=prices.index[peak], trough=prices.index[trough],
                        max_drawdown_pct=dd[trough], worst_mark=prices.index[floor],
                        worst_from_entry_pct=100 * (wealth[floor] - 1)))
    return events.join(pd.DataFrame(out, index=events.index))


def panel(dates, px, clock, history):
    """Map D07 outcomes at observed marks back to the signal calendar, with no forward fill."""
    # Shift the index of entry dates once for the lagged equity reference only.
    entries = dates.to_series().shift(-1) if clock == "d" else dates.to_series()
    marks = t03.outcomes(px, pd.DatetimeIndex(entries.dropna()))
    d = marks.reindex(pd.DatetimeIndex(entries)).set_axis(dates)
    prior = t03.prior_state(history, dates)
    assert (prior.pre < dates).all()
    return d.join(prior[["w", "ma50", "ma200", "pre"]])


def match_d07(events, clock, age, h, scan):
    """Check the trigger set, clocks, trend and all completed paths against the scan ledger."""
    tag = "next_" if clock == "d" else ""
    asset = "USDKRW" if clock == "f" else "KOSPI"
    ref = scan.loc[scan.asset.eq(asset) & scan.day.eq(age) & scan.both_low].set_index("event")
    ref = ref.dropna(subset=[f"{tag}+{h}"])
    assert events.index.equals(ref.index)
    assert pd.to_datetime(ref[tag + "entry_date"]).equals(events.entry)
    assert pd.to_datetime(ref[f"{tag}end{h}"]).equals(events.exit)
    for old_col, new_col in [(f"{tag}+{h}", "gross"), (tag + "entry", "entry_level"),
                             ("w", "w"), ("ma50", "ma50"), ("ma200", "ma200"), ("sale_tn", "sale_tn")]:
        np.testing.assert_allclose(ref[old_col], events[new_col], rtol=1e-8, atol=1e-9)
    if clock == "k" and h == 60:
        np.testing.assert_allclose(ref.worst_close_1_to_60, events.worst_from_entry_pct, rtol=1e-8)


def descriptive_risk(variant, events):
    """Report path risk for the exact denominator used in each inference row."""
    cut = len(events) - math.ceil(0.30 * len(events))
    for sample, group in [("is", events.iloc[:cut]), ("holdout", events.iloc[cut:]), ("main", events)]:
        assert len(group)
        dd = group.max_drawdown_pct
        floor = group.worst_from_entry_pct
        yield dict(variant=variant, sample=sample, n=len(group),
                   first=group.index[0], last=group.index[-1],
                   median_mdd_pct=dd.median(), worst_mdd_pct=dd.min(),
                   worst_mdd_event=dd.idxmin(), mdd_ge_5pct=(dd <= -5).sum(),
                   median_from_entry_pct=floor.median(), worst_from_entry_pct=floor.min(),
                   loss_ge_5pct=(floor <= -5).sum(), overlap_split=int(
                       (events.exit.iloc[:cut] >= events.entry.iloc[cut]).sum()))


def trend_context(variant, signals, d, cut):
    """Purely descriptive trend breakdown, keeping the conditioned variant’s own cut."""
    s = d.loc[signals.index].dropna(subset=["gross"])
    for sample, group in [("is", s[s.index < cut]), ("holdout", s[s.index >= cut]), ("main", s)]:
        for m50, m200 in product((0, 1), repeat=2):
            g = group[group.ma50.eq(m50) & group.ma200.eq(m200)]
            v = g.gross - g.cost
            yield dict(variant=variant, sample=sample, ma50=m50, ma200=m200,
                       n=len(v), hits=v.gt(0).sum(), hit_pct=100 * v.gt(0).mean(),
                       mean=v.mean(), median=v.median())


def latest(checkpoints, history, ny, flow, turnover):
    result = []
    for age, checkpoint in checkpoints.items():
        row = checkpoint.iloc[-1]
        date = row.event
        prior = history.loc[row.before]
        current = history.loc[date]
        eligible = checkpoint.iloc[:-1].loc[lambda d: d.both_low]
        assert date == flow.index[-(12-age)] and bool(row.both_low)
        assert np.isclose(row.sale_tn, -flow.loc[row.start:date].sum())
        assert np.isclose(row.share_pct, 100 * row.sale_tn / turnover.loc[row.start:date].sum())
        streak_closes = history.loc[row.start:date, "level"]
        result.append(dict(sale=age, start=row.start, date=date, pre=row.before,
                           streak_low=streak_closes.min(), low_date=streak_closes.idxmin(),
                           streak_high=streak_closes.max(), high_date=streak_closes.idxmax(),
                           pre_kospi=prior.level, pre_w=prior.w,
                           pre_mean50=prior.mean50, pre_mean200=prior.mean200,
                           kospi=current.level, kospi_mean50=current.mean50, kospi_mean200=current.mean200,
                           usdkrw_ny17=ny.at[date], sale_tn=row.sale_tn, turnover_tn=row.turnover_tn,
                           share_pct=row.share_pct, last_sale_tn=-flow.at[date],
                           prior_weak_n=len(eligible), prior_weak_sale_max_tn=eligible.sale_tn.max(),
                           prior_weak_turnover_n=eligible.share_pct.count(),
                           prior_weak_share_median_pct=eligible.share_pct.median(),
                           prior_weak_share_max_pct=eligible.share_pct.max(),
                           prior_weak_share_at_least_current=eligible.share_pct.ge(row.share_pct).sum()))
    return result


def build():
    fetch(offline=True)
    # Isolate t03’s sources from the shared market cache.
    t03.BASE = CACHE
    k, fix, ny, _, flows, turnover, _ = t03.inputs()
    flow = flows["KRX"]
    runs = t03.episodes("KRX", flow, turnover)
    assert runs.iloc[-1].open_at_cut
    ks, fs = state(k), state(fix)
    checkpoints = {age: t03.flow_rows(runs, age, ks) for age in AGES}
    # Count forward once using only the history up to each mark. Never use final run length.
    c = 0
    count = []
    for value in flow:
        c = c + 1 if value < 0 else 0
        count.append(c)
    count = pd.Series(count, index=flow.index)
    prior = t03.prior_state(ks, flow.index)
    weak = prior.ma50.eq(0) & prior.ma200.eq(0)
    for age, signals in checkpoints.items():
        assert signals.index.equals(flow.index[count.eq(age)])
        assert signals[signals.both_low].index.equals(flow.index[weak & count.eq(age)])
    scan = pd.read_csv(io.BytesIO(git_blob(D07, "research/d07/code/t03_events.csv")),
                       parse_dates=["event"])
    tasks, risk, trends, coverage, dropped = [], [], [], [], []
    for clock, (description, sign, cost) in CLOCKS.items():
        px, hist = (fix, fs) if clock == "f" else (k, ks)
        base = panel(flow.index, px, clock, hist)
        for age, h in product(AGES, HORIZONS):
            variant = f"i04_{clock}{age}_h{h}"
            d = base[["entry_date", f"end{h}", "entry", f"+{h}", "pre", "w", "ma50", "ma200"]].copy()
            d.columns = ["entry", "exit", "entry_level", "gross", "pre", "w", "ma50", "ma200"]
            d["cost"] = cost
            d["date"] = d.index
            d["exit_level"] = px.reindex(d.exit).to_numpy()
            d["horizon"] = h
            signal = checkpoints[age]
            eligible = signal[signal.both_low]
            candidates = d.loc[eligible.index]
            for miss in candidates[candidates.gross.isna()].itertuples():
                dropped.append(dict(variant=variant, date=miss.date,
                                    reason="no entry mark" if pd.isna(miss.entry) else "incomplete exit"))
            # Every clock retains all of its own complete observations.
            fields = ["start", "sale_tn", "turnover_tn", "share_pct", "k_w", "k_ma50", "k_ma200", "before"]
            events = candidates.dropna(subset=["gross"]).join(eligible[fields])
            events = paths(events, px, h, sign)
            match_d07(events, clock, age, h, scan)
            controls = d[weak & count.lt(10)].dropna(subset=["gross"])
            assert events.index.intersection(controls.index).empty
            assert count.loc[controls.index].lt(10).all()
            assert (events.pre < events.date).all()
            assert (events.date <= events.entry).all()
            risk.extend(descriptive_risk(variant, events))
            if clock == "k":
                cut = events.index[-math.ceil(0.30 * len(events))]
                trends.extend(trend_context(variant, signal, d, cut))
            coverage.append(dict(variant=variant, checkpoints=len(signal), both_low=len(eligible),
                                 complete=len(events), excluded=len(candidates)-len(events),
                                 controls=len(controls), prior_start=flow.index[0], cut=flow.index[-1],
                                 last_outcome_mark=px.index[-1]))
            tasks.append(dict(variant=variant, events=events.reset_index(drop=True),
                              controls=controls[["date", "entry", "exit", "gross", "cost"]].reset_index(drop=True),
                              direction=sign, unit="%", lag_days=HORIZONS[h],
                              description=f"Sale {age}, {description} to +{h} own marks"))
    save("path_risk", risk)
    save("trend_context", trends)
    save("coverage", coverage)
    save("exclusions", dropped)
    save("state", latest(checkpoints, ks, ny, flow, turnover))
    return tasks


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--panels-only", action="store_true", help="Check D07 identity and path arithmetic")
    args = parser.parse_args()
    tasks = build()
    if not args.panels_only:
        from inference import evaluate, publish
        publish("i04", [evaluate(**params) for params in tasks])
