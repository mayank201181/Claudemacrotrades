"""Run the single confirmation, then the complete frozen secondary family."""
from __future__ import annotations

from time import monotonic

import numpy as np
import pandas as pd

from config import CLASS, CLASSES, DAYS, FOCUS, HS, SIDES, NY, csv, verify_task
from inference import Family, Set, date_pool, measures, rotations
from intraday import intervals
from releases import load
from precision import block_bands
from tapes import Tape, daily_panel, grid_indices, timing_table, yen_features


def bit(values, condition):
    return np.where(np.isfinite(values), condition.astype(float), np.nan)


def splits(sample, v, states, yield_z=None):
    """Dynamic flags must be rebuilt at *each placebo date*."""
    idx, f = sample.matrix, sample.frame
    first = v["first"].to_numpy()
    z = first[idx]
    units = np.abs(f.units.to_numpy())
    strength = units >= 2
    yield "big_day", bit(z, np.abs(z) >= 2.)
    yield "move_ge_surprise_units", bit(z, np.abs(z) >= units)
    yield "surprise_twice_cut", strength.astype(float)
    yield "large_gap_small_move", np.where(strength, bit(z, np.abs(z) < 1.), np.nan)
    yield "large_move_small_gap", np.where(~strength, bit(z, np.abs(z) >= 1.), np.nan)
    def at(col):
        return states[col].to_numpy()[idx % len(DAYS)]
    near = at("sessions_to_fed")
    yield "fed_0_10", bit(near, near <= 10)
    priced = at("priced_bp")
    yield "fed_half_step", bit(priced, np.abs(priced) >= 12.5)
    yield "priced_in_news_direction", np.where(np.abs(priced) >= 12.5, (priced * np.sign(f.gap.to_numpy()) > 0).astype(float), np.nan)
    yield "year_turn", at("turn").astype(float)
    yield "january", at("january").astype(float)
    if yield_z is None:
        return
    change = yield_z[idx]
    yield "yield_agrees", np.where((change != 0) & np.isfinite(change), (change * z > 0).astype(float), np.nan)
    trend = at("trend")
    yield "month_up", bit(trend, trend > 0)
    yield "with_trend", np.where((trend != 0) & np.isfinite(trend), (trend * z > 0).astype(float), np.nan)
    yield "high_vol", bit(at("vol_ratio"), at("vol_ratio") > 1.)
    long, short = at("cot_yen_long"), at("cot_yen_short")
    yield "yen_net_short", np.where(short == True, 1., np.where(long == True, 0., np.nan))  # noqa: E712
    yield "close_with_news", bit(z, z * f.gap.to_numpy() > 0)


def jobs_splits(jobs):
    surprise = jobs.frame.gap.to_numpy()
    u3 = jobs.frame.u3_gap.to_numpy()
    yield "opposite_jobs_u3", np.where(np.isfinite(u3) & (u3 != 0), (surprise * u3 > 0).astype(float), np.nan)
    for key, tag in (("revision2", "two_month"), ("revision", "one_month")):
        rev = jobs.frame[key].to_numpy()
        yield tag + "_offset", bit(rev, surprise * rev < 0)
        yield tag + "_cancels", bit(rev, surprise * (surprise + rev) <= 0)


def shared_clock(d, yen):
    # Identical release date and terminal NY dates, without carrying a holiday close.
    def same_day(column):
        def day(f):
            return pd.to_datetime(f[column], utc=True, unit="m").dt.tz_convert(NY).dt.date
        return day(d) == day(yen)
    return ((d.same_date & same_day("bell") & same_day("end")) & (d.end <= yen.end)).to_numpy()


def test_markets(family, name, panel, samples, states, us10, yen):
    new = samples["new"]
    stats = {}
    for h in (5, 1, 2, 10):
        v = panel[h]
        stats[h] = x = measures(v)
        for k in ("fade", "kept"):
            family.test(name, "new", h, k, x, new)
        if name not in FOCUS:
            continue
        same = shared_clock(v, yen[h])
        if CLASS[name] != "FX":
            family.test(name, "matched_NY_dates", h, "fade", x, new, flag=same[new.matrix].astype(float))
        for tag in SIDES:
            for k in ("fade", "kept"):
                family.test(name, tag, h, k, x, samples[tag])
        if name == "USDJPY":
            news = measures(v, "news")
            for tag in ("new", "requested", "all", "strict_poll", "single", "spaced", *SIDES):
                family.test(name, tag, h, "news", news, samples[tag])
                if tag not in SIDES and tag != "new":
                    family.test(name, tag, h, "fade", x, samples[tag])
            for label, flag in jobs_splits(samples["jobs"]):
                family.test(name, label, h, "fade", x, samples["jobs"], flag=flag, comparison=True)
        if name == "USDJPY" or h == 5:
            for tag, flag in splits(new, v, states, us10 if name == "USDJPY" else None):
                family.test(name, tag, h, "fade", x, new, flag=flag, comparison=True)
            if name == "USDJPY":
                for tag, flag in splits(samples["NFP_below"], v, states, us10):
                    family.test(name, "weak_" + tag, h, "fade", x, samples["NFP_below"], flag=flag, comparison=True)
    return stats


def test_paths(family, name, bars, samples):
    fresh = samples["precise"]
    for h in HS:
        if name == "USDJPY" or h == 5:
            first = measures(bars["hour", h])
            half = bars["hour", h].half.to_numpy()
            initial = measures(bars["pre", h])
            for metric in ("fade", "kept"):
                family.test(name, "new", h, metric, initial, fresh, basis="pre")
            family.test(name, "half_undone", h, "fade", first, fresh, flag=half[fresh.matrix], basis="hour")
            family.test(name, "half_vs_held", h, "fade", first, fresh, flag=half[fresh.matrix], comparison=True, basis="hour")
            if name == "USDJPY":
                for tag in SIDES:
                    s = samples["precise_" + tag]
                    family.test(name, tag, h, "fade", first, s, flag=half[s.matrix], basis="hour")
        if h not in (5, 10):
            continue
        path = measures(bars["touch", h], "touch")
        for tag in (["new", *SIDES] if name == "USDJPY" else ["new"]):
            s = fresh if tag == "new" else samples["precise_" + tag]
            for kind in ("touch", "walk"):
                family.test(name, tag, h, kind, path, s, basis="pre")


def extract(name, d, ledger, h, basis):
    index = grid_indices(ledger)
    v = d.iloc[index].reset_index(drop=True)
    t = ledger[["date", "side", "fresh_leader", "utc", "precise"]].reset_index(drop=True)
    if basis != "close":
        v.loc[~t.precise, "after"] = np.nan
    good = np.isfinite(v["after"]) & (v["first"] != 0)
    t = t.assign(market=name, h=h, basis=basis, first_z=v["first"], after_z=v["after"], cost_z=v.cost,
                 gross_fade_z=-np.sign(v["first"]) * v["after"], control_dates=v.donors,
                 control_n=v.controls, control_post_z=v.base_after, control_cost_z=v.base_cost,
                 control_first_z=v.base_first, control_reversal=np.where(v["first"] > 0, v.base_down, v.base_up))
    t["cost_source"] = "markets.csv#" + name
    t["net_fade_z"] = t.gross_fade_z - t.cost_z
    t["retained"] = 1 - t.gross_fade_z / t.first_z.abs().replace(0, np.nan)
    if basis == "hour":
        t["retained"] = (v.hour_close + t.after_z) / t.first_z.replace(0, np.nan)
    t["big"] = t.first_z.abs() >= 2.
    t["control_fade_z"] = -np.sign(t.first_z) * t.control_post_z
    t["control_net_z"] = t.control_fade_z - t.control_cost_z
    t["control_reversal"] = t.control_reversal.where(t.control_n > 0)
    if basis == "close":
        actual = pd.to_datetime(t.utc, utc=True).astype("int64").to_numpy() // 60_000_000_000
        if (good & ((v.prior >= actual) | (v.bell <= actual))).any():
            raise ValueError("Announcement outside the claimed session " + name)
        t = pd.concat([t, timing_table(v), v[["same_date", "announced"]]], axis=1)
    else:
        t = pd.concat([t, v[[k for k in ("anchor", "pre_to_close", "hour", "half", "touch", "walk", "touch_day",
                                       "run_low", "run_high", "base_touch", "base_walk", "minute_touch", "minute_day",
                                       "minute_low", "minute_high") if k in v]]], axis=1)
    return t[good].copy()


def samples_for(ledger, shifts):
    new = ledger[ledger.fresh_leader]
    requested = ledger[ledger.qualified & ledger.side.ne("NFP_below")].drop_duplicates("date")
    # Strictly disjoint follow-up windows selected without checking outcomes.
    ordered = DAYS.get_indexer(new.date)
    chosen = []
    for i, k in enumerate(ordered):
        if not chosen or k - ordered[chosen[-1]] > 10:
            chosen.append(i)
    samples = {"new": Set.build(new, shifts), "spaced": Set.build(new.iloc[chosen], shifts), "precise": Set.build(new[new.precise], shifts),
               "requested": Set.build(requested, shifts), "all": Set.build(ledger[ledger.leader], shifts),
               "strict_poll": Set.build(new[new.same_pre_side], shifts),
               "single": Set.build(new[new.same_day_count == 1], shifts),
               "jobs": Set.build(ledger[ledger.qualified & ledger.series.eq("NFP")], shifts)}
    for tag in SIDES:
        s = Set.build(ledger[ledger.side == tag], shifts)
        samples[tag] = s
        samples["precise_" + tag] = s.subset(s.frame.precise)
    return samples


def pools(family, collection, new):
    drop = Family(family.shifts)
    for h in HS:
        for asset in ["ALL", *CLASSES]:
            use = [x[h] for name, x in collection.items() if CLASS[name] != asset]
            joint = date_pool(use)
            target = family if asset == "ALL" else drop
            for metric in ("fade", "kept"):
                target.test("ALL" if asset == "ALL" else "ex_" + asset, "new", h, metric, joint, new)
    family.class_drops = pd.DataFrame(drop.rows)


def main():
    start = monotonic()
    verify_task()
    ledger, states, _ = load()
    shifts = rotations()
    csv(pd.DataFrame(shifts[1:], columns=["early_offset", "late_offset"]).assign(draw=np.arange(1, len(shifts))),
        "audit/shifts.csv")
    family = Family(shifts)
    samples = samples_for(ledger, shifts)
    yen_tape = Tape.load("USDJPY")
    for col, feature in yen_features(yen_tape).items():
        states[col] = feature
    yen = daily_panel(yen_tape, states)
    ref = daily_panel(Tape.load("US10Y"), states)[5]
    us10 = ref["first"].where(ref.announced & ref.same_date).to_numpy()
    # No tests are performed before the first call on USDJPY / new / close / +5.
    daily, paths, combined = [], [], {}
    qualified = ledger[ledger.qualified]
    for name in CLASS:
        print(name, round(monotonic() - start, 1), "s", flush=True)
        tape = yen_tape if name == "USDJPY" else Tape.load(name)
        panel = yen if name == "USDJPY" else daily_panel(tape, states)
        combined[name] = test_markets(family, name, panel, samples, states, us10, yen)
        for h in HS:
            daily.append(extract(name, panel[h], qualified, h, "close"))
        if name == "USDJPY":
            g = grid_indices(qualified)
            state_log = qualified[["date", "side"]].copy()
            state_log["us10y_day_z"] = us10[g]
            state_log["usd_jpy_day_z"] = yen[5]["first"].to_numpy()[g]
            state_log["usd_jpy_month_sign"] = np.sign(states.trend.reindex(qualified.date).to_numpy())
            state_log["vol_over_trailing_median"] = states.vol_ratio.reindex(qualified.date).to_numpy()
            csv(state_log, "audit/yen_states.csv")
        if name in FOCUS and name != "US2Y":
            bars = intervals(tape, states, panel)
            test_paths(family, name, bars, samples)
            if name == "USDJPY":
                block_bands(samples, bars, panel)
            for (basis, h), p in bars.items():
                paths.append(extract(name, p, qualified, h, basis))
    print("date pools", round(monotonic() - start, 1), "s", flush=True)
    pools(family, combined, samples["new"])
    csv(pd.concat(daily, ignore_index=True), "moves.csv.gz")
    csv(pd.concat(paths, ignore_index=True), "paths.csv.gz")
    tests = family.finish()
    assert tests.test.iloc[0] == "USDJPY/new/close/5/fade"
    print("Registered rows", len(tests), "seconds", round(monotonic() - start, 1), flush=True)


if __name__ == "__main__":
    main()
