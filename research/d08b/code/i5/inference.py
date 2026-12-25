"""Spread changes. Return no economic P&L in the absence of executable legs."""
from __future__ import annotations

from dataclasses import dataclass
import itertools
import math

import numpy as np
import pandas as pd

N = 1000
SEED = 2026122205


def stats(frame):
    """Intercept only, finite-cluster adjustment on connected closed intervals."""
    d = frame.dropna(subset=["bp"]).sort_values("entry")
    r = d.bp.to_numpy()
    n = len(r)
    if not n:
        return dict(n=0, hit_pct=np.nan, median_bp=np.nan, mean_bp=np.nan,
                    t_cluster=np.nan, clusters=0)
    end, scores = None, []
    for row in d.itertuples():
        if end is None or row.entry > end:
            scores.append(0.0)
            end = row.exit
        scores[-1] += row.bp - r.mean()
        end = max(row.exit, end)
    g = len(scores)
    if g > 1:
        se = np.sqrt(g / (g - 1) * np.dot(scores, scores)) / n
    else:
        se = np.nan
    return dict(n=n, hit_pct=100 * (r > 0).mean(), median_bp=np.median(r),
                mean_bp=r.mean(), t_cluster=r.mean() / se if se > 1e-12 else np.nan, clusters=g)


@dataclass
class Test:
    key: str
    group: str
    ids: np.ndarray
    a: int
    b: int
    measure: str
    outcomes: np.ndarray
    role: str = "test"
    minus: np.ndarray | None = None

    def score(self, dates):
        """The annual and quarterly slots, if present, have independent means."""
        obs = self.outcomes[dates[..., self.ids]].mean(axis=-1)
        if self.minus is not None:
            obs = obs - self.outcomes[dates[..., self.minus]].mean(axis=-1)
        return obs

    def all_slots(self):
        return self.ids if self.minus is None else np.r_[self.ids, self.minus]


def p_raw(draws, obs):
    if not np.isfinite(draws).all() or not np.isfinite(obs):
        return np.nan
    # Compare at sub-micro-bp precision so exact ties stay in the upper tail.
    return (1 + (draws.round(9) >= np.round(obs, 9)).sum()) / (N + 1)


def sample_dates(rng, pools, separation, strict):
    """Uniform product draws followed by joint rejection of overlapping intervals.

    Exact matches can be too scarce to fill a disjoint basket. In that case only,
    return a with-replacement reference and separately flag the shortfall.
    """
    if any(len(pool) == 0 for pool in pools):
        return None, "missing"
    saved, n = [], 0
    for _ in range(100):
        trial = np.column_stack([rng.choice(p, 4096) for p in pools])
        ok = (np.diff(np.sort(trial, axis=1), axis=1) > separation).all(axis=1)
        saved.append(trial[ok])
        n += int(ok.sum())
        if n >= N:
            return np.vstack(saved)[:N], "disjoint"
    if strict:
        raise ValueError("Sparse shuffled grid")
    return np.column_stack([rng.choice(p, N) for p in pools]), "with replacement"


def build(df, covers, fixed):
    selected = covers.status.isin(["Annual", "Green only", "Quarterly"])
    planned = covers.loc[selected].sort_values("report_date").reset_index(drop=True)
    grid = df.index
    day = grid.get_indexer(pd.to_datetime(planned.report_date))
    assert (day >= 0).all()
    broad = np.flatnonzero(planned.status.isin(["Annual", "Green only"]))
    annual = np.flatnonzero(planned.status == "Annual")
    records = np.flatnonzero(planned.evidence == "Record")
    ctl = np.flatnonzero(planned.status == "Quarterly")
    tests = []

    def add(label, g, slots, a=5, b=20, measure="DE", role="test", minus=None):
        if measure == "fixed":
            x = fixed.fixed_bp
        else:
            x = df[measure].shift(-a) - df[measure].shift(-b)
        # Do not count a close-to-close change across a D08 provider stitch.
        for d in ("2018-02-01", "2026-11-06", "2026-12-09"):
            loc = grid.searchsorted(d)
            split = (np.arange(len(grid)) + a < loc) & (np.arange(len(grid)) + b >= loc)
            x = x.mask(split)
        z = x.round(8).to_numpy()
        slots = slots[np.isfinite(z[day[slots]])]
        assert len(slots) and (minus is None or np.isfinite(z[day[minus]]).all())
        tests.append(Test(label, g, slots, a, b, measure, z, role, minus))

    add("annual", "Annual financing reports", annual, role="primary")
    add("next_close", "D0 one session later", annual, 6, 21)
    add("alternate_swap", "EUSA10 swap leg", annual, measure="EUSA")
    add("same_isin", "Noon fixed Bund vs 10y IRS", annual, measure="fixed")
    add("bobl", "German 5y transfer", annual, measure="Bobl")
    add("oat", "French 10y transfer", annual, measure="FR")
    add("quarterly", "Named quarterly reports", ctl)
    add("annual_less_quarterly", "Annual less quarterly means", annual, minus=ctl)
    # Reconstruct timing and record-status choices explicitly shown in D08 T09.
    for key, label, slots in (("broad", "D08 including green", broad),
                              ("record", "D08 records", records)):
        for a, b in itertools.product((-1, 0, 2, 5), (5, 20)):
            if a < b:
                add(f"{key}_{a}_{b}", label, slots, a, b)
    return planned, day, tests


def matching(df, day, test, rng, pre=False):
    """Exact report weekday, calendar month and D-1 DE spread above/below 20d mean."""
    grid = df.index
    gate = ((grid.year >= 2000) & (grid.year < 2016)) if pre else (
        (grid.year >= 2016) & (grid.year <= 2025))
    if pre:
        gate &= np.arange(len(grid)) + test.b < grid.searchsorted("2016-01-01")
    gate &= np.isfinite(test.outcomes) & df.trend.notna().to_numpy()
    # Exclude overlap with an observed event in the same measurement window.
    for t in day:
        gate &= np.abs(np.arange(len(grid)) - t) > test.b - test.a
    sign = df.trend.to_numpy() > 0
    slots = test.all_slots()
    pools = []
    for i in day[slots]:
        keep = ((grid.month == grid[i].month) & (grid.weekday == grid[i].weekday()) &
                (sign == sign[i]) & gate)
        pools.append(np.flatnonzero(keep))
    draw, mode = sample_dates(rng, pools, test.b - test.a, False)
    if draw is None:
        return np.full(N, np.nan), pools, mode
    x = test.outcomes[draw]
    answer = x[:, :len(test.ids)].mean(axis=1)
    if test.minus is not None:
        answer -= x[:, len(test.ids):].mean(axis=1)
    return answer, pools, mode


def infer(df, day, tests):
    """One common shuffled schedule per draw for all variants and cash substitutions."""
    grid = df.index
    rng = np.random.default_rng(SEED)
    slots = len(day)
    eligible = [np.asarray(grid.year == grid[j].year) for j in day]
    for test in tests:
        for i in test.all_slots():
            eligible[i] &= np.isfinite(test.outcomes)
    valid = [np.flatnonzero(p) for p in eligible]
    simulated, _ = sample_dates(rng, valid, 22, True)
    null = np.column_stack([t.score(simulated) for t in tests])
    true = np.array([t.score(day) for t in tests])
    assert np.isfinite(null).all() and np.isfinite(true).all()
    ref, scale = null.mean(axis=0), null.std(axis=0, ddof=1)
    assert (scale > 0).all()
    null_z = (null - ref) / scale
    true_z = (true - ref) / scale
    selected = null_z.max(axis=1)
    rows, counts, draws = [], [], {}
    for i, test in enumerate(tests):
        cross = matching(df, day, test, rng)
        m, pools, mode = cross
        draws[test.key] = m
        for slot, p in zip(test.all_slots(), pools):
            counts.append(dict(variant=test.key, D0=grid[day[slot]], matches=len(p),
                               control_years=len(set(grid[p].year)), joint_sampling=mode,
                               eligible_for_shuffle=len(valid[slot])))
        sh = null[:, i]
        rows.append(dict(
            variant=test.key, role=test.role, n=len(test.ids), p_shuffled=p_raw(sh, true[i]),
            p_matched=p_raw(m, true[i]), p_selected=p_raw(selected, true_z[i]),
            observed_bp=true[i], shuffled_mean_bp=ref[i], shuffled_std_bp=scale[i],
            shuffled_rank_pct=100 * (sh.round(9) < np.round(true[i], 9)).mean(),
            matched_mean_bp=m.mean(), matched_min=min(map(len, pools)), matching=mode,
            z=true_z[i], null_wins=int((null_z.argmax(axis=1) == i).sum()),
            n_subtracted=len(test.minus) if test.minus is not None else 0,
            scope=test.group, entry=test.a, exit=test.b, source=test.measure))
    assert sum(r["null_wins"] for r in rows) == N
    # Diagnostic tails use the same synchronized underlying draws, without a second
    # search. The nested holdout direction is the test plan's separate first gate.
    p = tests[0]
    hold = p.ids[math.floor(.7 * len(p.ids)):]
    h = Test("annual_holdout", "Selected tail", hold, 5, 20, "DE", p.outcomes, "diagnostic")
    hsim = h.score(simulated)
    hmatch, hpools, hmode = matching(df, day, h, rng)
    pre, ppools, pmode = matching(df, day, p, rng, pre=True)
    for key, slot_ids, pools, mode in [("annual_holdout", hold, hpools, hmode),
                                       ("pre_calendar", p.ids, ppools, pmode)]:
        for slot, pool in zip(slot_ids, pools):
            counts.append(dict(variant=key, D0=grid[day[slot]], matches=len(pool),
                               control_years=len(set(grid[pool].year)), joint_sampling=mode,
                               eligible_for_shuffle=len(valid[slot]) if key == "annual_holdout" else 0))
    lookup = dict(hold_shuffled=p_raw(hsim, h.score(day)), hold_matched=p_raw(hmatch, h.score(day)),
                  hold_mode=hmode, pre_mode=pmode, pre_mean=pre.mean(),
                  pre_rank=100 * (pre.round(9) < np.round(true[0], 9)).mean(),
                  selected_winner=tests[true_z.argmax()].key,
                  selected_best_p=p_raw(selected, true_z.max()))
    distributions = pd.DataFrame(dict(draw=np.arange(1, N + 1), annual_bp=null[:, 0],
                                      matched_bp=draws["annual"], pre_calendar_bp=pre,
                                      holdout_bp=hsim, holdout_matched_bp=hmatch,
                                      maximum_z=selected,
                                      selected=[tests[j].key for j in null_z.argmax(axis=1)]))
    return pd.DataFrame(rows), pd.DataFrame(counts), distributions, lookup


def ledger(df, day, tests, planned):
    rows = []
    for t in tests:
        if t.minus is not None:  # two separate reported groups, no invented 1:1 pairing
            continue
        prev = -1
        for k, j in enumerate(t.ids):
            loc = day[j]
            assert loc + t.a > prev
            prev = loc + t.b
            rows.append(dict(variant=t.key, scope=t.group, event=df.index[loc],
                             evidence=planned.evidence.iloc[j], entry=df.index[loc + t.a],
                             exit=df.index[loc + t.b], bp=t.outcomes[loc],
                             week_bp=df.week.iloc[loc], trend_bp=df.trend.iloc[loc],
                             split="fit" if k < math.floor(.7 * len(t.ids)) else "holdout"))
    events = pd.DataFrame(rows)
    cuts = []
    for key, table in events.groupby("variant", sort=False):
        groups = {"all": table, "fit": table.loc[table.split == "fit"],
                  "holdout": table.loc[table.split == "holdout"],
                  "drop best": table.drop(table.bp.idxmax())}
        if key == "annual":
            for dec in (2010, 2020):
                groups[f"{dec}s"] = table.loc[table.event.dt.year // 10 == dec // 10]
            for feature, label in [("week_bp", "week"), ("trend_bp", "trend")]:
                groups[label + " up"] = table.loc[table[feature] > 0]
                groups[label + " down or flat"] = table.loc[table[feature] <= 0]
        if key == "quarterly":
            for month, label in [(3, "March"), (6, "June"), (9, "September")]:
                groups[label] = table.loc[table.event.dt.month == month]
        for name, group in groups.items():
            cuts.append(dict(variant=key, split=name, **stats(group)))
    return events, pd.DataFrame(cuts)
