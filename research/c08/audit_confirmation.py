"""Audit C08 Part 3 without rerunning the estimator.

Run after confirmation.py with the frozen inputs and full precision grid in
.cache. Walk backward from the timing ledger to reproduce each arm's two
success counts. This uses the shared target coverage mask. It does not refit
price states, draw placebos or replace the separate independent replication.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import panel
from freeze import verify
from snapshots import CACHE, DRAWS, END, ROOT, STUDY

EVENT = panel.KEY + ["date", "known", "eligible"]
FIRE = panel.KEY + ["proxy", "direction", "desk"]
DESKS = {"MA5", "M1_HL", "M1_C", "M2_HL", "M2_C", "TL1_P", "TL1_S", "TL1_M"}
PERIODS = {
    "2000-17": (pd.Timestamp("2000-01-01"), pd.Timestamp("2017-12-31")),
    "2018+": (pd.Timestamp("2018-01-01"), END),
}


def check_calendar(timing):
    expected = panel.read_all()
    assert len(timing) == len(DESKS) * len(expected)
    assert not timing.duplicated(EVENT + ["desk"]).any()
    assert set(timing.desk) == DESKS
    assert timing.date.le(timing.known).all() and timing.known.le(END).all()
    seen = timing[EVENT].drop_duplicates().sort_values(EVENT).reset_index(drop=True)
    reference = expected[EVENT].sort_values(EVENT).reset_index(drop=True)
    pd.testing.assert_frame_equal(seen, reference, check_dtype=False)


def offsets(value):
    return [] if pd.isna(value) else list(map(int, value.split("|")))


def check_offsets(timing):
    for stamp in ("date", "known"):
        names = [f"all_{stamp}_d", f"n_pre_{stamp}", f"n_from_{stamp}",
                 f"obs_pre_{stamp}", f"obs_from_{stamp}", f"pre_{stamp}_d", f"from_{stamp}_d"]
        for row in timing[names].itertuples(index=False, name=None):
            raw, n0, n1, obs0, obs1, d0, d1 = row
            v = offsets(raw)
            assert sorted(set(v)) == v
            a = [d for d in v if -63 <= d < 0]
            b = [d for d in v if 0 <= d <= 63]
            assert a + b == v
            assert len(a) == n0 <= obs0 <= 63 and len(b) == n1 <= obs1 <= 64
            assert (a[-1] == d0 if a else pd.isna(d0))
            assert (b[0] == d1 if b else pd.isna(d1))


def check_grid(grid):
    assert not grid.duplicated(FIRE + ["series", "period"]).any()
    assert grid[grid.desk.eq("TL1")].n.eq(0).all()
    assert not grid.instrument.eq(grid.series).any()
    assert set(grid.period) == set(PERIODS)
    assert grid.n_days.between(0, grid.n_events).all()
    for a, b in [("n", "n_eligible"), ("n_plus", "n"), ("n_hit", "n"),
                 ("n_plus_hit", "n_plus"), ("n_plus_hit", "n_hit")]:
        assert grid[a].between(0, grid[b]).all()
    assert ((grid.n - grid.n_hit) >= (grid.n_plus - grid.n_plus_hit)).all()
    assert grid.p.notna().equals(grid.n_plus.gt(0))
    for col in ["desk_null_precision", "desk_null_hit", "placebo_precision", "placebo_hit",
                "hit_rate", "hit_rate_plus", "false_alarm", "false_alarm_plus",
                "precision", "precision_plus"]:
        assert grid[col].dropna().between(0, 1).all()
    for suffix in ["", "_plus"]:
        n = grid["n" + suffix]
        successes = grid["n" + suffix + "_hit"]
        assert np.allclose(grid["precision" + suffix], successes / n, equal_nan=True, atol=1e-10, rtol=0)
        assert np.allclose(grid["false_alarm" + suffix], (n - successes) / n,
                           equal_nan=True, atol=1e-10, rtol=0)
        h = grid["hit_rate" + suffix]
        assert h.notna().equals(grid.n_events.gt(0))
        assert h.gt(0).equals(successes.gt(0))
        n_covered = h * grid.n_events
        assert np.allclose(n_covered, n_covered.round(), equal_nan=True, atol=1e-8, rtol=0)
    assert (grid.hit_rate_plus.fillna(0) <= grid.hit_rate.fillna(0)).all()


def check_placebo(tests):
    assert tests.p.between(1 / (DRAWS + 1) - 1e-10, 1).all()
    assert tests.n_free.between(0, tests.n_plus).all()
    assert tests.loc[tests.n_free.eq(0), "p"].eq(1).all()
    rank = tests.p * (DRAWS + 1)
    assert np.allclose(rank, rank.round(), rtol=0, atol=1e-8)
    assert np.allclose(tests.placebo_precision + tests.placebo_false_alarm, 1, rtol=0, atol=1e-10)


def days(x):
    return np.asarray(x, dtype="datetime64[D]").astype("int64")


def prior_calendar():
    release = pd.read_csv(ROOT / "lead_calendar.csv.gz", parse_dates=["available"])
    phase = pd.read_csv(ROOT / "phase_changes.csv.gz", parse_dates=["date"], keep_default_na=False)
    regimes = {eco: (days(r.date), r.phase.to_numpy()) for eco, r in phase.groupby("economy")}
    reports = {}
    for key, r in release[release.eligible.eq(1)].groupby("series"):
        dates = days(r.available)
        reports[key] = (np.unique(dates), {
            sign: np.unique(dates[r.direction.to_numpy() == sign]) for sign in (-1, 1)})
    return regimes, reports


def candidates(history, phase, target_support):
    """Give each event its own ID even if two recognitions coincide."""
    votes = []
    for k, stamp, raw in zip(history.index, days(history.known), history.all_known_d, strict=True):
        votes.extend((k, stamp + d) for d in offsets(raw) if d < 0)
    event_id, t = np.array(votes, dtype=int).T
    changed, states = phase
    previous = np.searchsorted(changed, t - 1, side="right") - 1
    available = (previous >= 0) & (states[previous] != "")
    # Inclusive [t,t+63] requires 64 consecutive days of target support.
    windows = np.lib.stride_tricks.sliding_window_view(target_support.to_numpy(), 64)
    index = t - days([target_support.index[0]])[0]
    available &= (index >= 0) & (index < len(windows))
    available &= windows[np.clip(index, 0, len(windows) - 1)].all(axis=1)
    return t[available], event_id[available]


def count_prior(releases, t):
    return (np.searchsorted(releases, t - 30, side="right")
            - np.searchsorted(releases, t - 270, side="left"))


def check_successes(live, timing):
    regimes, reports = prior_calendar()
    observed = timing[timing.eligible.eq(1) & timing.n_pre_known.gt(0)]
    by_target = {key: r for key, r in observed.groupby(FIRE)}
    n_verified = 0
    for key, group in live.groupby(FIRE):
        eco, family, symbol, event, proxy, direction, desk = key
        sign = panel.activity_sign(symbol, event)
        assert direction == sign * (-1 if len(proxy) == 6 and proxy.startswith("USD") else 1)
        if key not in by_target:
            # No fire in any pre-recognition window. The hit counts must all be zero.
            assert group.n_hit.eq(0).all()
            n_verified += len(group)
            continue
        mask = panel.support(eco, family, symbol, event, known=True)
        t, ids = candidates(by_target[key], regimes[eco], mask)
        start, end = panel.span(eco, family, symbol, known=True)
        for period, cells in group.groupby("period"):
            a, b = PERIODS[period]
            lo, hi = days([max(a, start), min(b, end)])
            same_period = (t >= lo) & (t + 63 <= hi)
            dates, events = t[same_period], ids[same_period]
            for row in cells.itertuples(index=False):
                all_days, turns = reports[row.series]
                enough = count_prior(all_days, dates) >= 7
                extra = enough & (count_prior(turns[sign], dates) > 0)
                for selected, hits, rate in [(enough, row.n_hit, row.hit_rate),
                                             (extra, row.n_plus_hit, row.hit_rate_plus)]:
                    expected = round(rate * row.n_events) if row.n_events else 0
                    assert len(np.unique(dates[selected])) == hits, (key, period, row.series)
                    assert len(np.unique(events[selected])) == expected, (key, period, row.series)
                n_verified += 1
    assert n_verified == len(live)


def main():
    if not __debug__:
        raise RuntimeError("This audit requires Python assertions")
    verify()
    grid = pd.read_csv(CACHE / "confirmation.csv", dtype={"proxy": "string"}, float_precision="round_trip")
    timing = pd.read_csv(ROOT / "confirmation_timing.csv.gz", low_memory=False, parse_dates=["date", "known"],
                         dtype={"all_date_d": "string", "all_known_d": "string", "proxy": "string"})
    for x in (grid, timing):
        x["proxy"] = x.proxy.fillna("")
        assert x.status.eq(STUDY).all()
    tests = grid[grid.p.notna()]
    live = grid[grid.n.gt(0)]
    tasks = [
        ("Event ledger", len(timing), "event and desk rows", check_calendar, (timing,),
         "All calendar events and proxy variants, including missing histories."),
        ("Timing offsets", 2 * len(timing), "offset lists", check_offsets, (timing,),
         "Ordering, window limits, counts and nearest dates around each reference and recognition."),
        ("Comparison arithmetic", len(grid), "rows", check_grid, (grid,),
         "Unique keys, denominators, nested counts, precision, false alarms and event coverage."),
        ("Placebo arithmetic", len(tests), "tests", check_placebo, (tests,),
         "Feasible randomization ranks, fixed strata and complementary false alarms."),
        ("Backward reconstruction", len(live), "cells with desk fires", check_successes, (live, timing),
         "Both success counts in each arm from eligible recognitions, dated fires, prior releases and phase."),
    ]
    rows = []
    for name, n, unit, check, args, evidence in tasks:
        assert n > 0
        check(*args)
        rows.append(dict(status=STUDY, check=name, n=n, unit=unit, result="PASS", evidence=evidence))
    table = pd.DataFrame(rows)
    table.to_csv(ROOT / "audit_confirmation.csv", index=False)
    print(table[["status", "check", "n", "result"]].to_string(index=False))


if __name__ == "__main__":
    main()
