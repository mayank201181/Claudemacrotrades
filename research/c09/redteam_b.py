"""Independent US discovery stresses of the locked questions. No transfer or live state.

Inputs are the published US sign, state and release ledgers, pinned C08 phase changes,
private US closes for the state and horizon audits, and the dated US IP input for Q10.
No candidate generation or ranking.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from functools import lru_cache
import gzip
from hashlib import sha256
import json

import numpy as np
import pandas as pd

from protocol import HERE, REF, WORK


TOL = 1e-12
ERAS = ("pre2000", "2000_17", "2018plus")
CYCLES = (("1970-01", "1970-11"), ("1973-11", "1975-03"), ("1980-01", "1980-07"),
          ("1981-07", "1982-11"), ("1990-07", "1991-03"), ("2001-03", "2001-11"),
          ("2007-12", "2009-06"), ("2020-02", "2020-04"))
HORIZONS = (21, 63, 126)


def days(index):
    return pd.DatetimeIndex(index).to_numpy(dtype="datetime64[D]").astype("i8")


def stream(*fields):
    label = "|".join(map(str, (20261217, "C09", *fields))).encode()
    return np.random.default_rng(int.from_bytes(sha256(label).digest()[:8], "little"))


def questions():
    path = HERE / "shortlist.csv"
    if not path.is_file():
        path = WORK / "discovery/locked_questions.csv"
    x = pd.read_csv(path)
    assert x.id.tolist() == [f"Q{i:02d}" for i in range(1, 21)]
    assert (x.target_iso == "USA").all() and (x.economy == "USA").all()
    assert set(x.market) == {"SPX", "DXY", "RUT", "NDX"}
    return x


def ledgers(q):
    """Load only relevant US rows. The last historical decision is in November."""
    receipt = json.loads((HERE / "grid_receipt.json").read_text())
    for file in ("signals.csv", "discovery_clocks.csv.gz", "common_clocks.csv.gz", "targets.csv"):
        if sha256((HERE / file).read_bytes()).hexdigest() != receipt["sha256"][file]:
            raise ValueError(f"Changed frozen grid input {file}")
    meta = pd.read_csv(HERE / "signals.csv", index_col="signal")
    ids = set(q.signal) | set(q.confirm[q.confirm >= 0])
    assert meta.loc[sorted(ids)].economy.eq("USA").all()
    clocks = {}
    for name in ("discovery", "common"):
        for chunk in pd.read_csv(HERE / f"{name}_clocks.csv.gz", chunksize=80_000):
            for key, part in chunk[chunk.signal.isin(ids)].groupby("signal"):
                floor = int(meta.at[key, "discovery_start"][:4]) if name == "discovery" else 1976
                if name == "common":
                    part = part.loc[part.year == floor]
                assert part.month.ge(floor * 10_000).all() and floor >= 1970
                clocks.setdefault((key, floor), []).append(part)
    for k, pieces in clocks.items():
        x = pd.concat(pieces)
        x["available"] = pd.to_datetime(x.available, format="%Y%m%d")
        assert x.available.is_monotonic_increasing and x.available.is_unique
        clocks[k] = x
    paths = {}
    targets = pd.read_csv(HERE / "targets.csv", index_col="target")
    targets = targets[(targets["mode"] == "forward") & (targets.sign == 1)
                      & targets.instrument.isin(q.market) & (targets.economy == "USA")]
    with gzip.open(HERE / "market_signs.csv.gz", "rt") as file:
        ids = set(targets.index.astype(str))
        markets = pd.DataFrame(r for r in csv.DictReader(file) if r["target"] in ids)
        markets = markets.astype({"target": int, "sign": int})
    for idx, sub in markets.groupby("target"):
        t = targets.loc[idx]
        x = sub.copy()
        x["end"] = pd.to_datetime(x.end, format="%Y%m%d")
        x.index = pd.to_datetime(x.date, format="%Y%m%d")
        assert x.index.min().year >= 1970 and x.index.max() < pd.Timestamp("2026-12-01")
        assert np.all(np.diff(x.index.to_period("M").asi8) == 1)
        paths[t.instrument, t.horizon] = x
    states = pd.read_csv(HERE / "state_clocks.csv.gz")
    states.index = pd.to_datetime(states.date, format="%Y%m%d")
    states = {key: z.value for key, z in states[states.state.isin(q.state)].groupby(
        ["state", "symbol", "start"])}
    with gzip.open(REF / "phase_changes.csv.gz", "rt") as file:
        values = {row["date"]: row["phase"] for row in csv.DictReader(file)
                  if row["economy"] == "USA" and row["date"] >= "1970-01-01"}
    phases = pd.Series(values, dtype=str)
    phases.index = pd.to_datetime(phases.index)
    return meta, clocks, paths, states, phases.sort_index()


@lru_cache(None)
def price_path(name, floor):
    """US discovery only. Drop the December partial month before numerical conversion."""
    if name in ("US2Y", "US10Y"):
        assert floor >= 1976
    else:
        assert floor >= 1970 and name in ("SPX", "NDX", "RUT", "DXY")
    filename = "fx" if name == "DXY" else "cash"
    with (WORK / f"inputs/{filename}.csv").open() as file:
        rows = {z["date"]: float(z[name]) for z in csv.DictReader(file)
                if f"{floor}-01-01" <= z["date"] < "2026-12-01" and z[name]}
    x = pd.Series(rows, dtype=float)
    x.index = pd.to_datetime(x.index)
    return x


@lru_cache(None)
def state_history(state, asset, floor):
    if state == "slope_pos":
        s = (price_path("US10Y", floor) - price_path("US2Y", floor)).dropna()
        clock = np.maximum.accumulate(days(s.index) + np.where(s.index.year < 1990, 14, 1))
        return clock, np.array(s > 0, dtype=float), 7
    s = price_path(asset, floor)
    values = []
    for _, part in s.groupby(s.index.to_series().diff().dt.days.gt(7).cumsum()):
        if state == "dd10":
            x = part.cummax() * .9 - part
            flag = x.ge(0)
        elif state == "high_rv":
            v = np.log(part).diff().rolling(20).std()
            x = v - v.rolling(252).quantile(.8).shift(1)
            flag = x.gt(0)
        else:
            assert state in ("above_ma", "bull", "bear")
            x = part - part.rolling(200).mean()
            flag = x.le(0) if state == "bear" else x.gt(0)
        values.extend(np.where(x.isna(), np.nan, flag.astype(float)))
    return days(s.index), np.array(values), 7 if state in ("high_rv", "above_ma") else 0


def prior_session(dates, state, market, floor, observed):
    if state == "all":
        return observed
    asset = market if state in ("high_rv", "above_ma") else "SPX"
    t, code, age = state_history(state, asset, floor)
    today = days(dates)
    idx = t.searchsorted(today, side="right") - 1
    known = (idx >= 0) & (today-t[idx] <= age) & np.isfinite(code[idx])
    np.testing.assert_array_equal(observed, np.where(known, code[idx], -1))
    j = np.maximum(idx-1, 0)
    usable = known & (idx >= 1) & (t[idx]-t[j] <= 7) & np.isfinite(code[j])
    return np.where(usable, code[j], -1)


def onsets(day, active, gap):
    flag = np.zeros(len(active), bool)
    last = -1_000_000
    for i in np.flatnonzero(active & ~np.r_[False, active[:-1]]):
        if day[i] - last > gap:
            flag[i] = True
            last = day[i]
    return flag


@dataclass
class Trigger:
    covered: np.ndarray
    fire: np.ndarray
    recent: np.ndarray
    eligible: np.ndarray
    latest: list


def trigger(legs, day, q, lag=0):
    ok = np.ones(len(day), bool)
    fired, recent, verified = ok.copy(), ok.copy(), ok.copy()
    chosen = []
    for tape, direction, _ in legs:
        when = days(tape.available) + lag
        first = when.searchsorted(day-q.to_days)
        last = when.searchsorted(day-q.from_days, side="right")
        ok &= (last-first >= (5 if q.window == 0 else 7))
        turns = np.r_[-1, np.flatnonzero(tape.direction.to_numpy() == direction)]
        best = turns[turns.searchsorted(last)-1]
        present = best >= first
        fired &= present
        verified &= present & (np.r_[tape.eligible.to_numpy(), 0][best] == 1)
        nonzero = np.r_[-1, np.flatnonzero(tape.direction.to_numpy())]
        recent &= present & (best == nonzero[nonzero.searchsorted(last)-1])
        chosen.append(np.where(present, np.r_[when, -1_000_000][best], -1_000_000))
    return Trigger(ok, ok & fired, ok & recent, verified, chosen)


@dataclass
class Rates:
    n: int
    hits: int
    expected: float
    free: int
    loss_if_flip: float

    @property
    def lift(self):
        return 100 * (self.hits-self.expected)/self.n if self.n else np.nan

    @property
    def score(self):
        return (self.hits-self.expected)/(self.n+10)

    def fields(self, prefix):
        return {prefix+"_n": self.n, prefix+"_hits": self.hits,
                prefix+"_share": self.hits/self.n if self.n else np.nan,
                prefix+"_matched": self.expected/self.n if self.n else np.nan,
                prefix+"_lift_pp": self.lift}


def compare(groups, base, events, outcome):
    """One observation per calendar month, so spare matches always span years."""
    sample = base & events
    n = sample.sum()
    if not n:
        return Rates(0, 0, 0., 0, 0.)
    selected = groups[sample]
    available = np.bincount(groups[base])
    hits = np.bincount(groups[base & outcome], minlength=len(available))
    retained = np.bincount(selected, minlength=len(available))
    expected = (hits[selected] / available[selected]).sum()
    free = (available[selected] > retained[selected]).sum()
    win = groups[sample & outcome]
    loss = (1 - retained[win] / available[win]).max(initial=0)
    return Rates(n, outcome[sample].sum(), expected, free, loss)



class Study:
    def __init__(self, q, tables):
        self.q = q
        meta, clocks, paths, states, phases = tables
        self.meta = meta
        signals = [(q.signal, q.side)]
        if q.confirm >= 0:
            signals.append((q.confirm, q.side2))
        self.floor = max([1976 if q.state == "slope_pos" else 1970] +
                         [int(meta.at[k, "discovery_start"][:4]) for k, _ in signals])
        self.legs = [(clocks[k, self.floor], side, meta.at[k, "series"]) for k, side in signals]
        self.gap = max(q.to_days-q.from_days, 270)
        self.paths = {h: paths[q.market, h].loc[str(self.floor):] for h in HORIZONS}
        x = self.paths[q.horizon]
        self.dates, self.end = x.index, x.end
        self.day = days(self.dates)
        self.win = x.sign.to_numpy() == q.target_sign
        assert x.end.notna().equals(x.sign.ne(-9))
        assert all(self.dates.equals(y.index) for y in self.paths.values())
        self.symbol = q.market if q.state in ("above_ma", "high_rv") else "USA"
        if q.state == "all":
            self.state = np.ones(len(x), dtype=int)
        else:
            self.state = states[q.state, self.symbol, self.floor].loc[self.dates].to_numpy()
        prev = phases.reindex(self.dates-pd.Timedelta(days=1), method="ffill").fillna("")
        self.groups = 12 * pd.factorize(prev)[0] + self.dates.month.to_numpy()
        self.matchable = prev.ne("").to_numpy()
        self.core = self.matchable & x.end.notna().to_numpy()
        self.trigger = trigger(self.legs, self.day, q)
        self.active = self.trigger.fire & (self.state == 1)
        self.base = self.core & self.trigger.covered & (self.state >= 0)
        self.onset = onsets(self.day, self.active, self.gap)
        self.selected = self.base & self.onset
        self.stats = self.rate()
        assert self.selected.sum() == q.n_episodes
        assert self.base.sum() == q.n_base and (self.base & self.active).sum() == q.n_events
        assert self.stats.hits == q.hits and self.stats.free == q.multiyear == q.free
        assert abs(self.stats.lift - q.lift_pp) < 1e-9
        assert all(len(np.unique(t[self.selected])) == self.stats.n for t in self.trigger.latest)

    def rate(self, mask=True):
        return compare(self.groups, self.base & mask, self.onset, self.win)

    def stressed(self, *, lag=0, state=None, recent=False):
        state = self.state if state is None else state
        source = trigger(self.legs, self.day, self.q, lag) if lag else self.trigger
        activation = (source.recent if recent else source.fire) & (state == 1)
        base = source.covered & (state >= 0) & self.core
        anchors = onsets(self.day, activation, self.gap)
        return compare(self.groups, base, anchors, self.win), int((anchors & self.selected).sum())

    def crossing(self):
        """Q10 is a threshold test on a change in growth, not the sign of growth."""
        tape = self.legs[0][0]
        assert self.q.series == "IP_USA" and self.q.rule == "mean" and self.q.transform == "d3"
        with (WORK / "inputs/usmacro.csv").open() as f:
            data = {r["date"]: float(r["value"]) for r in csv.DictReader(f)
                    if r["series"] == "IP_USA" and "1970-01-01" <= r["date"] < "2026-12-01"}
        values = pd.Series(data)
        values.index = pd.to_datetime(values.index)
        values = values.sort_index().asfreq("ME")
        delta = values.diff(3).where(values.rolling(4).count() == 4)
        gap = (delta - delta.shift().rolling(36).mean()).round(10)
        idx = days(tape.available).searchsorted(self.trigger.latest[0][self.selected])
        matched = pd.to_datetime(tape.month.iloc[idx], format="%Y%m%d") + pd.offsets.MonthEnd(0)
        assert (gap.lt(0) & gap.shift().ge(0)).loc[matched].all()
        return dict(cross_positive_ip=int(values.loc[matched].gt(0).sum()),
                    cross_positive_change=int(delta.loc[matched].gt(0).sum()))

    def diagnostics(self):
        x = self.q
        s = self.stats
        result = dict(id=x.id, cell=x.cell, market=x.market, horizon=x.horizon,
                      sign=x.target_sign, n=s.n, hits=s.hits, lift_pp=s.lift, score=s.score)
        result.update(fresh_share=s.hits/s.n, fresh_matched=s.expected/s.n)
        state = self.state == 1
        fired = self.trigger.fire
        result["no_local_eligibility"] = int((self.selected & ~self.trigger.eligible).sum())
        result["opposite_now_latest"] = int((self.selected & ~self.trigger.recent).sum())
        old = self.selected & np.r_[False, fired[:-1] & (self.state[:-1] == 0)]
        result["state_flip_prior_signal"] = int(old.sum())
        for latest in self.trigger.latest:
            old[1:] &= latest[:-1] >= self.day[1:]-x.to_days
        result["state_reactivation"] = int(old.sum())
        result["same_turn_no_refresh"] = int(np.logical_and.reduce(
            [old]+[np.r_[False, stamp[1:] == stamp[:-1]] for stamp in self.trigger.latest]).sum())
        result["coverage_restart"] = int((self.selected & ~np.r_[False, self.trigger.covered[:-1]]).sum())
        conditional = self.rate(state)
        result.update(in_state_base=self.win[self.base & state].mean(),
                      in_state_matched=conditional.expected/conditional.n,
                      in_state_free=conditional.free, in_state_lift_pp=conditional.lift)
        # Distinguish switches into the state from mere continuation.
        prior_state = np.r_[-1, self.state[:-1]]
        control = compare(3*self.groups+prior_state+1, self.base & state, self.onset, self.win)
        result.update(same_transition_lift_pp=control.lift, same_transition_free=control.free)
        continuing = self.active & np.r_[False, self.active[:-1]]
        for label, sample in [("all_active", self.active), ("other_active", self.active & ~self.onset),
                              ("continuing", continuing),
                              ("cooldown", self.active & ~(continuing | self.onset))]:
            result.update(compare(self.groups, self.base, sample, self.win).fields(label))
        assert result["all_active_n"] == s.n + result["other_active_n"]
        assert result["other_active_n"] == result["continuing_n"] + result["cooldown_n"]
        for h, path in self.paths.items():
            ok = self.matchable & path.end.notna().to_numpy() & self.trigger.covered & (self.state >= 0)
            a = compare(self.groups, ok, self.onset, path.sign.to_numpy() == x.target_sign)
            result[f"n_{h}"] = a.n
            result[f"lift_{h}_pp"] = a.lift
            result[f"share_{h}"] = a.hits / a.n
            result[f"matched_{h}"] = a.expected / a.n
        for lag in (1, 7, 30):
            rate, unchanged = self.stressed(lag=lag)
            moved = trigger(self.legs, self.day, x, lag)
            lost = int((self.selected & ~moved.covered).sum())
            changed = int((self.selected & moved.covered & ~moved.fire).sum())
            result.update({f"delay_{lag}_pp": rate.lift, f"delay_{lag}_n": rate.n,
                           f"delay_{lag}_hits": rate.hits, f"same_onsets_{lag}": unchanged,
                           f"lost_coverage_{lag}": lost, f"lost_trigger_{lag}": changed,
                           f"lost_onset_{lag}": s.n-lost-changed-unchanged})
        prior = prior_session(self.dates, x.state, x.market, self.floor, self.state)
        delayed, overlap = self.stressed(state=prior)
        opposite, _ = self.stressed(recent=True)
        result.update(lagged_state_pp=delayed.lift, lagged_state_n=delayed.n,
                      same_ons_lag_state=overlap, latest_turn_pp=opposite.lift, latest_turn_n=opposite.n)

        # Retain only controls whose measured intervals avoid every episode of the same question.
        # Exclude active controls too. Date-through-terminal is slightly stricter than close-to-close.
        clear = self.base & state & ~self.active
        for i in np.flatnonzero(self.selected):
            clear &= (self.dates > self.end.iloc[i]) | (self.end < self.dates[i]).to_numpy()
        count = np.bincount(self.groups[clear], minlength=self.groups.max()+1)
        good = np.bincount(self.groups[clear & self.win], minlength=len(count))
        ids = self.selected & (count[self.groups] > 0)
        delta = self.win[ids] - good[self.groups[ids]] / count[self.groups[ids]]
        result.update(inactive_n=len(delta), inactive_lift_pp=100*delta.mean() if len(delta) else np.nan)

        # Keep the original onsets when deleting intervals. Both cases and controls are exposed
        # from the oldest permitted release to the horizon close, even for a later actual trigger.
        deleted, touched = {}, {}
        for start, end in CYCLES:
            if pd.Period(end).year < self.floor:
                continue
            mask = (self.dates - pd.Timedelta(days=x.to_days) <= pd.Period(end).end_time)
            mask &= self.end.ge(pd.Timestamp(start)).to_numpy()
            touched[start] = mask
            deleted[start] = self.rate(~mask).lift
            result["omit_"+start+"_pp"] = deleted[start]
        weakest = min(deleted, key=deleted.get)
        crisis = touched["2007-12"] | touched["2020-02"]
        result.update(weakest_omission=weakest, weakest_omit_pp=deleted[weakest])
        for start, label in [("2007-12", "gfc"), ("2020-02", "pandemic")]:
            hit = self.selected & touched[start]
            result[label+"_n"] = hit.sum()
            result[label+"_hits"] = self.win[hit].sum()
        for label, drop in [("both", crisis), ("all", np.logical_or.reduce(list(touched.values())))]:
            a = self.rate(~drop)
            result["exclude_"+label+"_n"] = a.n
            result["exclude_"+label+"_pp"] = a.lift
        eras = [(self.end.dt.year < 2000).to_numpy(),
                (self.dates.year >= 2000) & (self.end.dt.year < 2018).to_numpy(), self.dates.year >= 2018]
        for era, keep in zip(ERAS, eras):
            stats = self.rate(keep)
            assert stats.n == getattr(x, era+"_n_episodes")
            np.testing.assert_allclose(stats.lift, getattr(x, era+"_lift_pp"), atol=1e-10)
            result[era+"_n"] = stats.n
            result[era+"_free"] = stats.free
            result[era+"_hits"] = stats.hits
            result[era+"_pp"] = stats.lift
            result[era+"_one_flip_pp"] = stats.lift-100*stats.loss_if_flip/stats.n if stats.n else np.nan
        result.update(selection_p=x.selection_p, bh_q=x.bh_q, rw_p=x.rw_p,
                      state_perm_p=x.state_perm_p, rotation_p=x.marginal_rotation_p)
        if x.id == "Q10":
            result.update(self.crossing())
        return result



def score_paths(study, matrix):
    """Reform the fresh date set before requiring horizon coverage or phase."""
    g, mask = study.groups, study.base
    n = np.bincount(g[mask])
    pos = np.bincount(g[mask & study.win], minlength=len(n))
    excess = np.zeros(len(g))
    excess[mask] = study.win[mask] - pos[g[mask]] / n[g[mask]]
    out = np.full(len(matrix), np.nan)
    for i, status in enumerate(matrix):
        idx = onsets(study.day, status, study.gap) & mask
        total = idx.sum()
        if total < 10:
            continue
        counts = np.bincount(g[idx], minlength=len(n))
        if counts[counts < n].sum() >= 5:
            out[i] = excess[idx].sum() / (total+10)
    return out


def null_check(study, record, maximum):
    q = study.q
    score = study.stats.score
    selected = (1 + (maximum >= score-TOL).sum()) / 1001
    assert abs(q.selection_p - selected) < TOL

    def check(paths, n, p):
        values = score_paths(study, paths)
        rankable = np.isfinite(values).sum()
        exceed = (values >= score-TOL).sum()
        assert rankable == n and abs(p - (1+exceed)/1001) < TOL
        return (1+exceed)/(1+rankable)

    rotated = np.broadcast_to(study.trigger.covered & (study.state == 1),
                             (1000, len(study.dates))).copy()
    for tape, sign, name in study.legs:
        nd = len(tape)
        assert nd >= 48
        shifts = 24 + (stream("Bshift", name).random(1000) * (nd-47)).astype(int)
        t = days(tape.available)
        begin = t.searchsorted(study.day-q.to_days)
        stop = t.searchsorted(study.day-q.from_days, side="right")
        flags = tape.direction.to_numpy() == sign
        # Count the rolled releases using prefix sums on a doubled history.
        counts = np.r_[0, np.cumsum(np.tile(flags, 2))]
        offset = nd - shifts[:, None]
        rotated &= counts[offset+stop] > counts[offset+begin]
    record["rankable_rotation_p"] = check(rotated, q.rotation_n, q.marginal_rotation_p)
    if q.state != "all":
        family = {"above_ma": "ma", "high_rv": "rv", "slope_pos": "slope"}.get(q.state, "spx")
        gen = stream("Bstate", family, study.floor, study.symbol)
        valid = np.flatnonzero(study.state >= 0)
        active = np.zeros_like(rotated)
        blocks = np.array_split(valid, np.arange(12, len(valid), 12))
        for i in range(len(active)):
            perm = np.concatenate([blocks[j] for j in gen.permutation(len(blocks))])
            active[i, valid] = study.state[perm] == 1
        record["rankable_state_p"] = check(active & study.trigger.fire, q.state_perm_rankable,
                                           q.state_perm_p)
    record["state_perm_rankable"] = q.state_perm_rankable


def co_occurrence(studies, results):
    """Compare the onset cap with actual overlap in subsequent price intervals."""
    episodes = {}
    for k, s in studies.items():
        row = s.q
        d = s.dates[s.selected]
        prices = price_path(row.market, s.floor)
        dates = prices.index
        idx = dates.searchsorted(d, side="right")
        assert (dates[idx] > d).all() and ((dates[idx]-d).days <= 7).all()
        assert np.array_equal(dates[idx+row.horizon], s.end.loc[d])
        moves = prices.to_numpy()[idx+row.horizon] - prices.to_numpy()[idx]
        np.testing.assert_array_equal(moves * row.target_sign > 0, s.win[s.selected])
        episodes[k] = pd.DataFrame(dict(id=k, family=row.target_family, market=row.market,
                                        date=d, entry=dates[idx], end=s.end.loc[d].to_numpy(),
                                        sign=row.target_sign))
    all_rows = pd.concat(episodes.values(), ignore_index=True)
    for k, a in episodes.items():
        q = studies[k].q
        same_family = [(len(set(a.date) & set(b.date)) / min(len(a), len(b)), name)
                       for name, b in episodes.items()
                       if name != k and studies[name].q.target_family == q.target_family]
        frac, best = max(same_family)
        assert frac <= .6
        metrics = results[k]
        metrics.update(nearest_dates=best, max_date_overlap=frac)
        remaining = studies[k].rate(~studies[k].dates.isin(episodes[best].date))
        metrics.update(omit_nearest_dates_pp=remaining.lift, omit_nearest_dates_n=remaining.n)
        other = all_rows[(all_rows.id != k) & (all_rows.market == q.market)]
        overlap = ((a.entry.to_numpy()[:, None] < other.end.to_numpy()) &
                   (a.end.to_numpy()[:, None] > other.entry.to_numpy()))
        metrics["same_ticker_window_overlap"] = int(overlap.any(axis=1).sum())
        conflicts = other.sign.to_numpy() != q.target_sign
        metrics["opposite_overlapping"] = int(overlap[:, conflicts].any(axis=1).sum())
        same_day = a.date.to_numpy()[:, None] == other.date.to_numpy()
        metrics["opposite_same_date"] = int(same_day[:, conflicts].any(axis=1).sum())
        metrics["agreement_same_date"] = int(same_day[:, ~conflicts].any(axis=1).sum())
    return all_rows


def run(q, tables):
    from types import SimpleNamespace

    rows, studies = {}, {}
    null = pd.read_csv(HERE / "null_top3_b.csv")
    maximum = null.loc[null.kind == "shifted", "rank_1"].to_numpy()
    assert len(maximum) == 1000
    for item in q.to_dict("records"):
        study = Study(SimpleNamespace(**item), tables)
        k = item["id"]
        row = study.diagnostics()
        null_check(study, row, maximum)
        rows[k], studies[k] = row, study
    all_rows = co_occurrence(studies, rows)
    return pd.DataFrame(rows.values()), all_rows, maximum



def pp(x):
    return "—" if pd.isna(x) else f"{x:+.1f}"


def markdown(a, events, maximum):
    info = json.loads((HERE / "corrections_b.json").read_text())
    selected = json.loads((HERE / "shortlist_selection.json").read_text())
    with_state = a[a.state_perm_p.notna()]
    assert (with_state.state_perm_rankable == 1000).all()
    assert a.n.sum() == len(events)
    blocks = np.unique((days(events.date)-days(["1900-01-01"])[0]) // 270).size
    fragile = (a[[k+"_one_flip_pp" for k in ERAS]] <= TOL).any(axis=1)
    sparse = (a[[k+"_n" for k in ERAS]] < 5).any(axis=1)
    peak = np.isclose(a[[f"lift_{h}_pp" for h in HORIZONS]].max(axis=1), a.lift_pp).sum()
    q = a.set_index("id")
    rows = [
        f"# C09 | {info['cells']:,} discovery cells, {len(a)} locked questions",
        "",
        f"**Freshness matters.** Across the {len(a)} selected questions, median lift falls from "
        f"{pp(a.lift_pp.median())} percentage points at the first eligible onset to "
        f"{pp(a.other_active_lift_pp.median())} in other active months. The median for all "
        f"active observations is {pp(a.all_active_lift_pp.median())}. "
        f"{(a.other_active_lift_pp <= 0).sum()} questions lose their positive sign outside the fresh sample.",
        "",
        "**The search can explain the extremes.** The most favourable locked selection p is "
        f"{a.selection_p.min():.3f}. The most favourable stepdown p is {a.rw_p.min():.3f}. "
        f"All BH q-values are {a.bh_q.min():.2f}. The discovery odds describe unusually strong "
        "historical samples. None of these stresses changes the list or grades.",
        "",
        "## Which comparison is informative?",
        "",
        "Each lift is in percentage points relative to the month and prior-day phase match. "
        "Fresh includes only the first onset surviving the spacing rule. Other active includes "
        "both ongoing runs and recurrences suppressed by spacing. Each sample receives its own "
        "matched mix. The per-question [table](redteam_b.csv) gives denominators, raw shares and "
        "matched shares for all four samples plus the combined active sample. Monthly observations "
        "can share future returns and cannot be counted as independent trials.",
        "",
        "| ID | Fresh hits | Fresh lift | Other active hits | Other lift | All active lift | Same state | Same transition (free) | State reactivations |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in a.itertuples():
        state = f"{pp(r.in_state_lift_pp)} | {pp(r.same_transition_lift_pp)} ({r.same_transition_free}) | {r.state_reactivation}"
        rows.append(f"| {r.id} | {r.hits}/{r.n} | {pp(r.lift_pp)} | "
                    f"{r.other_active_hits}/{r.other_active_n} | {pp(r.other_active_lift_pp)} | "
                    f"{pp(r.all_active_lift_pp)} | {state if pd.notna(r.state_perm_p) else '— | — | —'} |")
    rows += [
        "",
        f"* Among {with_state.n.sum()} fresh observations with a state filter, "
        f"{a.state_reactivation.sum()} arise when that state switches on while earlier triggers remain valid. Every "
        "required leg was already in the window a month earlier and its qualifying print still fits. "
        f"In {a.same_turn_no_refresh.sum()} cases no leg has a newer qualifying print. "
        f"Q18 has {q.at['Q18','state_reactivation']}/{q.at['Q18','n']} such reactivations.",
        f"* For the {len(with_state)} filtered questions, median lift moves from "
        f"{pp(with_state.lift_pp.median())} against the full pool to "
        f"{pp(with_state.in_state_lift_pp.median())} within the required state, then "
        f"{pp(with_state.same_transition_lift_pp.median())} after also matching last month's state "
        "(on, off or unknown). Free counts show anchors with a spare year in the exact stratum. "
        "A fixed stratum mechanically contributes zero. Q01 retains only "
        f"{q.at['Q01','same_transition_free']}/{q.at['Q01','n']} free anchors under this last comparison. "
        "A state switch need not be fresh macro news.",
        "* A separate inactive comparison removes active months and all potential controls from "
        "the same state whose decision-to-terminal intervals touch a case interval. Only anchors "
        "with an alternative remain. Its denominator changes and controls can still overlap one another.",
        f"* Of {a.other_active_n.sum():,} other active months, {a.continuing_n.sum():,} follow a "
        f"previous active month and {a.cooldown_n.sum():,} restart too soon. The median lifts "
        f"are {pp(a.continuing_lift_pp.median())} and {pp(a.cooldown_lift_pp.median())} respectively. "
        "Use the appropriate historic frequency for each type of observation.",
        "",
        "## Calendar and horizon sensitivity",
        "",
        "The first three columns hold the trigger and direction fixed and vary the forward close. "
        "Bold denotes the chosen question. The delay columns shift every assessment, including "
        "neutral releases on both legs, then rebuild coverage, onsets and matched controls. "
        "Prior state uses one earlier observed session, or one earlier published slope, in the "
        "state filter. It tests the assumption that the same-date market state was observable. "
        "The target move starts at a strictly later close in every case.",
        "",
        "| ID | 21 | 63 | 126 | +1 day | +7 days | +30 days | Prior state | Latest sign | Local flag missing |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in a.itertuples():
        horizons = [pp(q.at[r.id, f"lift_{h}_pp"]) for h in HORIZONS]
        ix = HORIZONS.index(r.horizon)
        horizons[ix] = "**"+horizons[ix]+"**"
        old = pp(r.lagged_state_pp) if pd.notna(r.state_perm_p) else "—"
        rows.append(f"| {r.id} | {' | '.join(horizons)} | {pp(r.delay_1_pp)} | {pp(r.delay_7_pp)} | "
                    f"{pp(r.delay_30_pp)} | {old} | {pp(r.latest_turn_pp)} | {r.no_local_eligibility}/{r.n} |")
    rows += [
        "",
        f"* {peak}/{len(a)} lifts peak at the selected horizon. Q12 even reverses sign at 21 sessions. "
        "This is within-sample horizon choice. The three horizons share start dates.",
        "* Q11's 13/13 falls to 8/12 with one extra day, retaining six dates. Five of the original "
        "dates lose the required report count and two lose a signed trigger. A week changes the "
        "calendar again. Q17 loses ten qualifying dates after one day. Fixed day windows, "
        "month ends and spacing make the response to delay discontinuous. These checks cannot "
        "establish that a historical release was late.",
        f"* In {a.opposite_now_latest.sum()} cases an opposite assessment occurred later within "
        "the window on at least one leg. The original rule keeps any qualifying turn. Latest sign "
        "requires the most recent nonzero turn on each leg to agree and re-forms the episodes.",
        "* The last column counts cases where at least one assigned release lacks its local "
        "input quality flag. It is a measurement warning. It cannot test whether the first print "
        "would have changed sign. The Philadelphia Fed and manufacturing hours histories are revised. "
        "BCI is lagged and revised. ISM history extensions use archive proxies. The Sahm series "
        "is a retrospective reconstruction. Earlier claims and permits history uses revised prefixes. "
        "A positive flag can also reflect a convention such as month end plus seven days for Baa.",
        "* Q02, Q05 and Q14 require an upturn in claims growth after undoing the sign reversal. "
        "Q03 concerns the annual change in manufacturing hours. Q04 means narrowing Baa. "
        "Q15 requires a downturn in the Sahm measure. Q01 and Q13 are turns in annual changes in survey indices. "
        "Q10 crosses below the prior 36-month mean of the three-month change in IP growth. "
        f"The annual growth rate was still positive at {q.at['Q10','cross_positive_ip']:.0f}/23 "
        f"qualifying prints, and the change itself at {q.at['Q10','cross_positive_change']:.0f}/23.",
        "* DXY's daily close has no verified intraday ordering against the US equity close here. "
        "The prior-session test stresses that alignment. Q17 uses matured SPX and DXY joint incidence "
        "and Q19 uses a product of marginal SPX and NDX frequencies. Both summaries overlap heavily "
        "through time and can encode existing equity trends. Their inputs end before the decision.",
        "",
        "## Cycles and sparse eras",
        "",
        "An exposure runs from the oldest admissible publication through the horizon close. "
        "The [NBER chronology](https://www.nber.org/research/data/us-business-cycle-expansions-and-contractions) "
        "is used after the fact from the peak month through the trough month, clipped at the "
        "discovery boundary. Drop affected cases and controls, preserve all other episode dates, "
        "then rematch. GFC covers December 2007 to June 2009 and pandemic February to April 2020. "
        "An empty group supplies no evidence.",
        "",
        "| ID | Era n, pre-2000 / 2000–17 / 2018+ | GFC hits | Pandemic hits | Omit both | Weakest single omission | Omit all recessions |",
        "|---|---:|---:|---:|---:|---|---:|",
    ]
    for r in a.itertuples():
        eras = " / ".join(str(q.at[r.id, k+"_n"]) for k in ERAS)
        gfc = f"{r.gfc_hits}/{r.gfc_n}" if r.gfc_n else "—"
        covid = f"{r.pandemic_hits}/{r.pandemic_n}" if r.pandemic_n else "—"
        rows.append(f"| {r.id} | {eras} | {gfc} | {covid} | {pp(r.exclude_both_pp)} | "
                    f"{str(r.weakest_omission)}, {pp(r.weakest_omit_pp)} | {pp(r.exclude_all_pp)} |")
    rows += [
        "",
        f"Every locked lift stays positive after excluding both crises. But {sparse.sum()} questions "
        "have fewer than five episodes in at least one era. A single successful case changed to "
        "a miss can erase a positive era for "+", ".join(a.loc[fragile, "id"])+". This calculation "
        "also reduces the exact control probability in the affected stratum, since cases belong to "
        "the pool. Era counts censor paths crossing the era end.",
        "",
        "## Shared observations and selection",
        "",
        f"* The {len(events)} question-episodes occupy {events.date.nunique()} decision dates "
        f"and {blocks} common 270-day blocks. {a.same_ticker_window_overlap.sum()} have overlapping "
        "entry-to-terminal exposure on the same ticker with another question. "
        f"{a.opposite_overlapping.sum()} overlap a question with opposite direction, sometimes at "
        f"a different horizon. {a.opposite_same_date.sum()} have such a conflict on their start date. "
        "Counts are observations, so each member of a pair counts separately. The initial and "
        "continuing claims questions Q02 and Q05 share 16 of the smaller sample's 27 dates, "
        "just below the 60% exclusion cap. Their frequencies cannot be combined as independent evidence.",
        f"* The frozen order started with {selected['forward_candidates']:,} eligible positive "
        f"forward rows and reached rank {selected['through_rank']} to fill {selected['taken']} "
        "slots. Rebuilding the same 1,000 release rotations and, where applicable, 12-month "
        "state permutations independently reproduces the marginal exceedances and rankable "
        f"counts. State p-values range from {with_state.state_perm_p.min():.3f} to "
        f"{with_state.state_perm_p.max():.3f}. All 1,000 state shuffles qualify for each filtered "
        "row. They vary the state while holding releases and returns fixed. They do not repeat "
        "the search and cannot validate a chosen filter.",
        f"* The highest locked score is {a.score.max():.3f} after shrinking by n/(n+10). The "
        f"median shifted grid maximum is {np.median(maximum):.3f}. The full selection p compares "
        "against this maximum distribution across both retrospective and prospective questions. "
        "The utility order additionally rewards persistence and transfer comparability. Even "
        "with those preferences, the discovery odds will tend to overstate repeatability.",
        "",
        "The [audit code](redteam_b.py) independently rebuilt the signed comparison, month and "
        "phase weights, marginal rotations, state permutations, and the filters at the historical "
        "decision dates. It used only the locked US questions. No transfer, live flag or other "
        "candidate entered this review.",
        "",
    ]
    return "\n".join(rows)


def main():
    q = questions()
    table, events, maximum = run(q, ledgers(q))
    report = markdown(table, events, maximum)
    table.to_csv(HERE / "redteam_b.csv", index=False, float_format="%.12g")
    (HERE / "redteam_b.md").write_text(report)
    print("Reproduced", len(table), "US questions and", len(events), "onsets")


if __name__ == "__main__":
    main()
