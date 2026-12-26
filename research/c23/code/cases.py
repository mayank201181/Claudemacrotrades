"""Generate one index per eligible observation. No outcome is used to select it."""
from collections import defaultdict
from itertools import combinations

import numpy as np
import pandas as pd

import evidence
from panel import (GRID, K, SIDES, MAIN, D_BUCKETS, H, triggers, trigger_rows, first, failure,
                   match_bins, controls, forward, range_arrays, runs)
from durations import at_entry, stay_rows, age_risk, rarity
from stay import oscillators


def oscillator_rows(frame, side, run, osc, add):
    """Standalone runs, intersections, and marginal splits at the same age."""
    ok_rsi = np.isfinite(osc["rsi"])
    ok_macd = np.isfinite(osc["macd_atr"]) & np.isfinite(osc["macd_p05"])
    rsi, macd = osc["rsi_side"] == side, osc["macd_side"] == side
    cross = triggers(frame, side)[0]
    t = np.arange(len(frame))
    counts = []
    for label, active, known in (
        ("RSI", rsi, ok_rsi), ("MACD", macd, ok_macd), ("both", rsi & macd, ok_rsi & ok_macd),
        ("RSI_only", rsi & ~macd, ok_rsi & ok_macd), ("MACD_only", macd & ~rsi, ok_rsi & ok_macd)):
        idx = np.flatnonzero(active & known)
        if len(idx):
            gaps = (np.diff(idx) > 3) | (np.diff(frame.block.to_numpy()[idx]) != 0)
            begin = np.maximum.accumulate(np.where(np.r_[True, gaps], idx, -1))
            age = idx-begin+1
        else:
            begin, age = idx, idx
        for bucket, a, b in zip(D_BUCKETS, (1, 3, 6, 11), (2, 5, 10, len(t))):
            for gate, passes in (("plain", True), ("ma5", cross[idx])):
                where = np.flatnonzero((age >= a) & (age <= b) & passes)
                add("D", bucket, label, gate, idx[first(where, begin)])
        for name, ent in {**run.buckets(), "21+": run.entries(21)}.items():
            for flag, mask in (("with", active), ("without", ~active)):
                add("D_price", name, label, flag, ent[known[ent] & mask[ent]])
        for period, era in [("all", np.ones(len(t), bool)),
                            ("since_2000", frame.date.dt.year.to_numpy() >= 2000),
                            ("through_2015", frame.date.dt.year.to_numpy() <= 2015),
                            ("2016_2026", frame.date.dt.year.to_numpy() >= 2016)]:
            both_known = run.known & known & era
            counts.append(dict(period=period, side=SIDES[side], indicator=label,
                               comparable=both_known.sum(), price_days=(run.zone & both_known).sum(),
                               indicator_days=(active & both_known).sum(),
                               shared=(active & run.zone & both_known).sum()))
    return counts


def conditions(flags):
    """Missing is never evidence against a combination."""
    for name, present in flags.items():
        yield name, present
    for a, b in combinations(flags, 2):
        if evidence.FAMILIES[a] != evidence.FAMILIES[b]:
            yield a+"+"+b, flags[a]*flags[b]


def evidence_rows(run, side, facts, add):
    idx = np.flatnonzero(run.zone & (run.age >= 21))
    flags = evidence.flags(facts.loc[idx], side)
    ids = run.start[idx]
    primary = first(np.arange(len(idx)), ids)
    for name, present in conditions(flags):
        for arm, target in (("with", 1), ("without", 0)):
            add("E", "21+", name, arm, idx[primary[present[primary] == target]])
        # A separate first-date scan catches information which arrives later.
        for arm, sel in (("first_hit", present == 1), ("observable", np.isfinite(present))):
            add("E_any", "21+", name, arm, idx[first(np.flatnonzero(sel), ids)])
    peers = facts.loc[idx, "peers"].to_numpy()
    for label, selected in (("0", peers == 0), ("1-2", (peers >= 1) & (peers <= 2)),
                            ("3-5", (peers >= 3) & (peers <= 5)), ("6+", peers >= 6)):
        add("E_count", "21+", "peers", label, idx[primary[selected[primary]]])


def market_cases(market, frame, meta, regimes, peer_ids, offset):
    """Return the daily population and indices for all tests, including empty arms."""
    dates = frame.date.to_numpy("datetime64[D]").astype(str)
    year = frame.date.dt.year.to_numpy()
    base = forward(frame, market, meta.unit)
    bins = match_bins(frame)
    ranges = {L: range_arrays(frame, L) for L in sorted(set(x[0] for x in GRID))}
    pos = {k: pair[0] for k, pair in ranges.items()}
    outside = (pos[252] > .1+1e-12) & (pos[252] < .9-1e-12)
    control = controls(base, bins, outside, year)
    facts_idx = np.union1d(np.flatnonzero((frame.side != 0) & (frame.age >= 21)), [len(frame)-1])
    facts = evidence.features(market, frame, facts_idx)
    last = facts.tail(1).to_dict("records")[0]
    last.update(peer_ids=peer_ids, peer_observed=int(frame.observed.iat[-1]), date=dates[-1])
    osc = {k: np.asarray(v, dtype=float) for k, v in oscillators(
        frame.close.tolist(), frame.high.tolist(), frame.low.tolist(), segments=frame.segment.tolist()).items()}
    daily = dict(segment=frame.segment.to_numpy(dtype="<U24"), day=frame.date.to_numpy("datetime64[D]").astype(np.int32),
                 year=year, month=year*12+frame.date.dt.month.to_numpy()-1,
                 bin=bins, outside=outside, peers=frame.peers.to_numpy(), **base, **control)
    for key in ("vix", "dollar", "curve_level", "curve_slope"):
        daily[key] = np.asarray(regimes[key].fillna(""), dtype="<U20")
    for key in ("vix_date", "dollar_date", "curve_level_date", "curve_slope_date"):
        daily[key] = pd.to_datetime(regimes[key], errors="coerce").to_numpy("datetime64[D]")
    registry, grid = {}, {}
    lengths, spells, risk, overlaps = [], [], [], []
    for s in SIDES:
        def add(section, age, signal, arm, q):
            key = (section, age, signal, arm, s)
            assert key not in registry
            registry[key] = (q+offset).astype(np.int32)

        for spec in GRID:
            length, pct, mode = spec
            run = runs(pos[length], s, pct, mode, frame.block.to_numpy(), ranges[length][1])
            lengths.append(rarity(frame, market, meta.asset_class, dates, run, s, spec))
            if pct == 10 and mode == "grace":
                spells.extend(stay_rows(frame, market, meta.asset_class, dates, run, s, length, base))
            trigger = trigger_rows(frame, run, s, 21)
            if spec != MAIN:
                for k in K:
                    grid[spec+("B", str(k), s)] = (run.entries(k)+offset).astype(np.int32)
                for tag in ("paired_ma5", "paired_bar"):
                    grid[spec+("C", tag, s)] = (trigger[tag]+offset).astype(np.int32)
                ent = run.entries(21)
                seasonal = evidence.seasonal_support(frame, ent, s)
                for name, val in (("with", 1), ("without", 0)):
                    grid[spec+("E", name, s)] = (ent[seasonal == val]+offset).astype(np.int32)
                continue

            risk.extend(age_risk(run, s, market, meta.asset_class, dates))
            proxy = frame.is_proxy.to_numpy()
            cum = np.r_[0, np.cumsum(proxy)]
            used = (run.start >= 0) & (cum[1:] > cum[np.maximum(run.start, 0)])
            daily[SIDES[s]+"_proxy"] = used
            outside_sum = np.r_[0, np.cumsum(~run.zone)]
            daily[SIDES[s]+"_outside"] = (outside_sum[1:]-outside_sum[np.maximum(run.start, 0)]).astype(np.int32)
            exits = at_entry(frame, run, s, mode)
            exits["fail_live"] = failure(frame, run, s)
            daily.update({SIDES[s]+"_"+key: v for key, v in exits.items()})
            daily[SIDES[s]+"_start"] = (run.start+offset).astype(np.int32)
            daily[SIDES[s]+"_age"] = run.age.astype(np.int32)
            for k in K:
                add("B", str(k), "reached", "once", run.entries(k))
                add("B_days", str(k), "reached", "daily", np.flatnonzero(run.zone & (run.age >= k)))
            for age, q in run.buckets().items():
                add("B_bucket", age, "age", "once", q)
            add("B_bucket", "21+", "age", "once", run.entries(21))
            for threshold in (11, 21):
                entries = trigger if threshold == 21 else trigger_rows(frame, run, s, threshold)
                for label, idx in entries.items():
                    add("C", str(threshold)+"+", "turn", label, idx)
                for label, idx in trigger_rows(frame, run, s, threshold, inside=False).items():
                    add("C_live", str(threshold)+"+", "turn", label, idx)
            overlaps.extend(oscillator_rows(frame, s, run, osc, add))
            evidence_rows(run, s, facts, add)
    return daily, registry, grid, lengths, spells, risk, overlaps, last


def key_pair(test, side):
    """Fixed primary family. Only C is selected on the same observed pairs."""
    if test == "B":
        return [("B", k, "reached", "once", side) for k in ("45", "1")]
    if test == "C":
        return [("C", "21+", "turn", arm, side) for arm in ("paired_ma5", "paired_bar")]
    if test == "E":
        return [("E", "21+", "season_for", arm, side) for arm in ("with", "without")]
    raise KeyError(test)
