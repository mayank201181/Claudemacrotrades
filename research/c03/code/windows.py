"""Release-relative observed sessions. Equality belongs to neither side of the event."""
from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime
from hashlib import sha256

import numpy as np

from c03io import require
from design import DRAWS, HORIZONS, REGIMES, SEED, SPLIT, move_unit
from state import CYCLE, DAY, EMPTY, VOL, sec

BOUND = sec(SPLIT)
OLD = sec("2020-01-01T00:00:00Z")
PREVIOUS = sec("2020-12-15T00:00:00Z")
LATEST = sec("2023-12-15T00:00:00Z")


def labels(releases, cycles, vol):
    out = {"all": np.ones(len(releases), dtype=bool)}
    for i, key in CYCLE.items():
        if key:
            out[key] = cycles == i
    for j, risk in VOL.items():
        if risk:
            out[risk] = vol == j
    out.update({"2012_2019": releases < OLD, "2020_2026": releases >= OLD,
                "last_3y": releases >= LATEST,
                "prior_3y": (releases >= PREVIOUS) & (releases < LATEST)})
    for policy in ("hiking", "hold", "cutting"):
        for risk in ("vix_high", "vix_low"):
            out[policy + "_" + risk] = out[policy] & out[risk]
    require(set(out) == set(REGIMES), "Registration mismatch in strata")
    return out


def marks(prices, asset):
    if move_unit(asset) == "bp":
        return prices.x * 100.
    if asset == "VIX":
        return prices.x
    return 100. * np.log(prices.x)


class Window:
    """Index vectors are -1 where unusable. D5 minus D0 is additive in all units."""

    def __init__(self, prices, asset, times):
        self.p = prices
        self.times = times
        self.asset = asset
        self.values = marks(prices, asset)
        self.moves, self.ends = {}, {}
        n = len(times)
        obs = prices.clock
        self.before = prices.before(times)
        self.first = np.searchsorted(obs, times, side="right")
        self.breaks = np.cumsum(np.r_[0, np.diff(obs) > 7 * DAY])
        valid = (self.before >= 0) & (self.first < len(obs))
        idx = np.flatnonzero(valid)
        valid[idx] &= ((times[idx] - obs[self.before[idx]] <= 7*DAY)
                       & (obs[self.first[idx]] - times[idx] <= 7*DAY))
        for key, h in HORIZONS.items():
            dest = self.first + h
            idx = np.flatnonzero(valid & (dest < len(obs)))
            idx = idx[self.breaks[dest[idx]] == self.breaks[self.before[idx]]]
            ends, values = np.full(n, -1, dtype=np.int64), np.full(n, np.nan)
            ends[idx] = obs[dest[idx]]
            values[idx] = self.values[dest[idx]] - self.values[self.before[idx]]
            self.ends[key] = ends
            self.moves[key] = values
        self.ends["DRIFT_1_5"] = self.ends["D5"]
        self.moves["DRIFT_1_5"] = self.moves["D5"] - self.moves["D0"]
        self.aligned = self.moves["DRIFT_1_5"] * np.sign(self.moves["D0"])
        self.aligned[self.moves["D0"] == 0] = np.nan

    def controls(self, event, wanted, states, policy, risk, split):
        """One reproducible panel of random controls reused across overlapping strata.

        For a pseudo-release to have the proposed D0 it must fall strictly after
        D-1 and before D0. Its own first move sets its sign. No posterior
        choice of direction, outcome, sign or shock magnitude in matching.
        """
        random = np.full((len(self.times), DRAWS), np.nan)
        counts = np.zeros(len(self.times), dtype=np.int32)
        obs, v = self.p.clock, self.values
        if not wanted.any() or len(obs) < 7:
            return random, counts
        anchors = np.arange(1, len(obs)-5)
        is_event = np.zeros(len(obs), dtype=bool)
        is_event[self.first[self.first < len(obs)]] = True
        ok = ((self.breaks[anchors+5] == self.breaks[anchors-1])
              & (v[anchors] != v[anchors-1]) & ~is_event[anchors])
        if split == "is":
            ok &= obs[anchors+5] < BOUND
        else:
            ok &= obs[anchors] >= BOUND
        anchors = anchors[ok]
        if not len(anchors):
            return random, counts
        day = obs // DAY
        year = day.astype("datetime64[D]").astype("datetime64[Y]").astype(int)
        by_weekday = defaultdict(list)
        for a in anchors:
            by_weekday[(year[a], day[a] % 7)].append(a)
        rng = np.random.Generator(np.random.PCG64(int.from_bytes(sha256(
            f"{SEED}|{event}|{self.asset}|{split}".encode()).digest()[:16], "big")))
        for i in np.flatnonzero(wanted):
            j = self.first[i]
            eligible = np.asarray(by_weekday[year[j], day[j] % 7], dtype=np.int64)
            if not len(eligible):
                continue
            fake = obs[eligible] - (obs[j] - self.times[i])
            good = ((fake > obs[eligible-1]) & (fake < obs[eligible]) &
                    (states.policy_state(event[:2], fake) == policy[i]) &
                    (states.risk_state(fake) == risk[i]))
            good &= (fake < BOUND) if split == "is" else (fake >= BOUND)
            eligible = eligible[good]
            counts[i] = len(eligible)
            if len(eligible):
                y = np.sign(v[eligible] - v[eligible-1]) * (v[eligible+5] - v[eligible])
                random[i] = y[rng.integers(len(y), size=DRAWS)]
        return random, counts


class Events:
    def __init__(self, rows, states):
        self.rows = rows
        self.t = np.array([sec(x["release_utc"]) for x in rows], dtype=np.int64)
        require(np.all(np.diff(self.t) > 0), "Duplicate or inverted events")
        self.days = self.t // DAY
        self.policy = states.policy_state(rows[0]["country"], self.t) if rows else np.empty(0, int)
        self.risk = states.risk_state(self.t)
        self.strata = labels(self.t, self.policy, self.risk)
        self.strict = np.array([r["timing"] == "pre_release" for r in rows], dtype=bool)
        self.raw = np.array([float(x["surprise"]) if x["surprise"] not in ("", None) else np.nan
                             for x in rows])
        self.z = {p: np.array([float(x[k]) if x[k] not in ("", None) else np.nan
                               for x in rows]) for p, k in [("primary", "z"), ("pre_only", "pre_z")]}

    def drift_mask(self, w, split):
        active = np.isfinite(self.raw) & (self.raw != 0) & np.isfinite(w.aligned)
        if split == "is":
            return active & (self.t < BOUND) & (w.ends["D5"] < BOUND)
        if split == "oos":
            return active & (self.t >= BOUND)
        raise ValueError("Unknown split")
