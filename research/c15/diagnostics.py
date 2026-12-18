"""Audit nominal cells from the original observations, archived tags and scratch calendars.

Keep C13 controls fixed. Separately ask what changes when the reference and
the permutation use only session starts carrying the same prior-day state.
Do not promote or demote any primary result with these sensitivity checks.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd

from attention.forward import HORIZONS
from research.c13.model import external
from research.c13.outcomes import read
from research.c14 import conditions, sample, stats

from . import analysis, controls, prepare, shuffle

# C14's original inclusive split. Retain it irrespective of its C15 assessment.
LEGACY = (11303, 1, "i2+4")


def event_rows(root, wanted):
    frame, _ = prepare.native(root)
    combo = pd.read_csv(root / "combo" / "events.csv.gz", dtype={"band": str}, low_memory=False)
    combo["series"] = combo.cell
    combo = pd.concat([combo, prepare.pooled(combo)], ignore_index=True)
    frame = pd.concat([df[df.series.isin(wanted)] for df in (frame, combo)], ignore_index=True)
    cross = pd.read_csv(root / "crosswalk.csv", keep_default_na=False, index_col="map")
    frame["country"] = frame["map"].map(cross.country)
    frame["market"] = frame["map"].map(cross.asset)
    alt = frame.market.eq("")
    frame.loc[alt, "market"] = frame.loc[alt, "map"].map(cross.outcome)
    contract = pd.read_csv(root / "scratch" / "contract_index.csv", index_col="event").contract
    frame["contract"] = frame.source_event.map(contract)
    frame["day"] = sample.days(frame.entry_date)
    frame["year"] = frame.entry_date.str[:4].astype(int)
    if frame[["contract", "market", "country"]].isna().any().any():
        raise ValueError("Missing contract or attribution")
    for h in HORIZONS:
        frame["y" + str(h)] = sample.measurements(frame, h)[:, 0]
    return frame.sort_values(["series", "day", "source_event"]).reset_index(drop=True)


def in_state(env, family, label, dates, countries):
    """Select states with an independent join, including country-specific CPI."""
    if family == "local_cpi":
        rows = env.index.get_indexer(dates)
        columns = env.columns.get_indexer(countries)
        return (rows >= 0) & (columns >= 0) & (env.to_numpy()[rows, columns] == label)
    key = "US" if family == "us_cpi" else family
    return env[key].reindex(dates).eq(label).to_numpy()


def select(frame, env, row):
    parent = frame[frame.year.between(row.start, row.end)]
    if row.kind == "regime":
        parent = parent[in_state(env, row.family, row.label, parent.known_date, parent.country)]
    if row.test == "all":
        return parent, parent
    flags = parent[conditions.FLAGS].to_numpy(dtype="int8")
    col = conditions.TESTS.index(row.test[1:])
    test = conditions.tests(flags, exact=row.test.startswith("e"))[:, col]
    if (parent.r5.notna() & (test == 0)).sum() != row.without_n5:
        raise ValueError("Wrong comparator")
    return parent, parent[test == 1]


def summarize(frame, row):
    checks = {}
    medians = []
    for h in HORIZONS:
        chosen = frame[frame[f"r{h}"].notna()]
        values = sample.measurements(chosen, h)
        agg = stats.summarize(chosen.day.to_numpy(), values)
        daily = chosen.groupby("entry_date")[f"y{h}"].median()
        agg["date_median"] = daily.median()
        for key in ("n", "dates", "median", "first_n", "first_median", "second_n", "second_median",
                    "date_median", *(("mean", "up", "down", "mfe", "mae") if h == 5 else ())):
            np.testing.assert_allclose(agg[key], getattr(row, key + str(h)), atol=1e-9, rtol=2e-8)
        medians.append(agg["median"])
        if h == 5:
            checks.update({k: agg[k] for k in ("start", "second_start", "end")})
            checks["first_dates"] = sum(daily.index < agg["second_start"])
            checks["second_dates"] = len(daily) - checks["first_dates"]
            checks["positive_dates"] = sum(daily > 0)
            checks["negative_dates"] = sum(daily < 0)
    return checks, np.array(medians)


def largest(series):
    """Break ties by the ascending key. Do not use returns to select a deletion."""
    counts = series.value_counts().sort_index()
    return counts.idxmax(), int(counts.max())


def concentration(frame):
    out = {}
    for key in ("market", "year"):
        lead, n = largest(frame[key])
        rest = frame[frame[key] != lead]
        out.update({key + "s": frame[key].nunique(), "top_" + key: lead, key + "_n": n,
                    "ex_" + key + "_med5": rest.y5.median() if len(rest) else np.nan,
                    "ex_" + key + "_dates": rest.entry_date.nunique()})
    out["market_dates"] = len(frame.drop_duplicates(["market", "entry_date"]))
    out["equal_market_date_med5"] = frame.groupby(["market", "entry_date"]).y5.median().median()
    return out


def calendar_info(frame, schedule):
    """Separate news episodes. Joint flags may refer to either leg.

    Count each unique (release name, scheduled date) once. For timing use
    only the nearest dated release per observation in the specified class.
    """
    idx = frame.source_event.to_numpy()
    dates = schedule.reindex(idx)
    out = {}
    for event in ("meeting", "data"):
        occurrences = set()
        stamp = np.full(len(frame), "9999-12-31", dtype="U10")
        for suffix in ("", "_a", "_b"):
            d, n = (dates[event + k + suffix] for k in ("_date", "_name"))
            occurrences.update(zip(d[d.notna()], n[d.notna()]))
            x = d.fillna("9999-12-31").to_numpy(dtype="U10")
            stamp[x < stamp] = x[x < stamp]
        out[event + "_episodes"] = len(occurrences)
        valid = stamp != "9999-12-31"
        part = frame.loc[valid]
        delay = np.busday_count(part.entry_date.to_numpy(dtype="datetime64[D]"),
                                stamp[valid].astype("datetime64[D]"))
        for key, flag in (("_by5", delay <= 5), ("_after5", delay > 5)):
            out[event + key + "_n"] = int(flag.sum())
            out[event + key + "_med5"] = part.y5[flag].median() if flag.any() else np.nan
    return out


def gap(x):
    """C13 two-tailed common displacement relative to the daily medians."""
    return np.maximum(0., np.maximum(np.min(x, axis=-1), -np.max(x, axis=-1)))


def shuffled(simulated, observed, reference):
    lo, base, hi = reference
    med = np.nanmedian(simulated, axis=0)
    expected = gap(observed - base)
    random = gap(med - base)
    same = (np.abs(np.where((med < lo) | (med > hi), np.sign(med), 0).sum(axis=1)) == 3)
    return dict(gap=expected, beats=int((random < expected).sum()),
                beats5=int((np.abs(med[:, 1]-base[1]) < abs(observed[1]-base[1])).sum()),
                null_consistent=int(same.sum()), null_as_strong=int((same & (random >= expected)).sum()))


class Calendar:
    def __init__(self, root, env):
        scratch = root / "scratch"
        self.daily = np.memmap(scratch / "daily.bin", mode="r", dtype=controls.DAILY)
        self.tickets = np.fromfile(scratch / "tickets.bin", dtype=prepare.TICKET)
        self.draws = np.memmap(scratch / "draws.bin", mode="r", dtype="<u4").reshape(-1, shuffle.DRAWS)
        self.index = pd.MultiIndex.from_arrays([self.tickets["contract"], self.tickets["day"]])
        self.loc = np.cumsum(np.r_[0, np.bincount(self.daily["contract"])])
        self.env = env
        self.days = env.index.to_numpy(dtype="datetime64[D]").astype(int)
        self.states = {}

    def reference(self, parent, row):
        """Form daily controls independently of the C++ quartile routine.

        Within a market-year the state-only control uses all its contributing
        jurisdictions, counting a start at most once. This matters for local CPI.
        """
        base, same, allowed = [], [], {}
        for contract, part in parent.groupby("contract", sort=True):
            i, j = self.loc[contract:contract + 2]
            calendar = self.daily[i:j]
            values = calendar["paths"][:, :, 0].copy()
            supported = part[["r2", "r5", "r10"]].notna().any().to_numpy()
            values[:, ~supported] = np.nan
            base.append(values)
            if row.kind == "regime":
                fields = (sorted(set(part.country)) if row.family == "local_cpi"
                          else ["US" if row.family == "us_cpi" else row.family])
                valid = np.zeros(len(calendar), dtype=bool)
                for name in fields:
                    key = (name, row.label)
                    if key not in self.states:
                        self.states[key] = self.days[self.env[name].eq(row.label).to_numpy()]
                    valid |= np.isin(calendar["day"], self.states[key])
                same.append(values[valid])
                allowed[contract] = np.flatnonzero(valid) + i
        return np.concatenate(base), np.concatenate(same) if same else None, allowed

    def same_state(self, selected, allowed, row):
        """Fisher-Yates for only the required dates. No replacement or fallback."""
        result = np.empty((len(selected), shuffle.DRAWS), dtype=int)
        for contract, indices in selected.groupby("contract").indices.items():
            pool = allowed[contract]
            part = selected.iloc[indices]
            depth = part[["r2", "r5", "r10"]].notna().sum(axis=1).groupby(part.day).max()
            depth = depth.sort_values(ascending=False, kind="stable")
            rng = np.random.default_rng([shuffle.SEED, row.cut, int(contract)])
            horizons = np.isfinite(self.daily["paths"][pool, :, 0]).sum(axis=1)
            picks = shuffle.permutation(depth.to_numpy(), horizons, rng)
            if picks is None:
                return None
            result[indices] = pool[picks[depth.index.get_indexer(part.day)]]
        return result

    def simulate(self, selected, choices):
        if choices is None:
            return None
        if not (self.daily["contract"][choices] == selected.contract.to_numpy()[:, None]).all():
            raise ValueError("Invalid date reassignment")
        simulated = self.daily["paths"][choices, :, 0]
        valid = selected[["r2", "r5", "r10"]].notna().to_numpy()[:, None, :]
        if np.any(valid & ~np.isfinite(simulated)):
            raise ValueError("Missing simulated endpoint")
        return np.where(valid, simulated, np.nan)

    def compare(self, parent, selected, row, observed):
        base, state, allowed = self.reference(parent, row)
        quartiles = np.nanpercentile(base, (25, 50, 75), axis=0)
        for j, h in enumerate(HORIZONS):
            assert np.isfinite(base[:, j]).sum() == getattr(row, f"base_n{h}")
            check = [getattr(row, f"base_q25_h{h}"), getattr(row, f"base_median{h}"),
                     getattr(row, f"base_q75_h{h}")]
            np.testing.assert_allclose(quartiles[:, j], check, atol=1e-9, rtol=2e-8)
        ix = self.index.get_indexer(pd.MultiIndex.from_frame(selected[["contract", "day"]]))
        if np.min(ix) < 0:
            raise ValueError("Unmatched shuffle ticket")
        check = shuffled(self.simulate(selected, self.draws[ix]), observed, quartiles)
        for name, value in check.items():
            np.testing.assert_allclose(value, getattr(row, name), atol=1e-9, rtol=2e-8)
        if state is None or not len(state):
            return {}
        state_q = np.nanpercentile(state, (25, 50, 75), axis=0)
        out = {}
        for j, h in enumerate(HORIZONS):
            lo, med, hi = state_q[:, j]
            out[f"state_n{h}"] = np.isfinite(state[:, j]).sum()
            out[f"state_q25_h{h}"], out[f"state_med{h}"], out[f"state_q75_h{h}"] = lo, med, hi
            out[f"state_read{h}"] = read(getattr(row, f"n{h}"), observed[j], row.direction, lo, hi)
        labels = {out[f"state_read{h}"] for h in HORIZONS}
        out["state_read"] = labels.pop() if len(labels) == 1 else "mixed"
        sim = self.simulate(selected, self.same_state(selected, allowed, row))
        if sim is not None:
            state_checks = shuffled(sim, observed, state_q)
            out["state_shuffle_pct"] = state_checks["beats"] / shuffle.DRAWS * 100
            out["state_chance_pct"] = state_checks["null_as_strong"] / shuffle.DRAWS * 100
        return out


def build(root):
    root = external(root)
    results = root / "results"
    nominal = pd.read_csv(results / "nominal.csv", dtype={"band": str})
    all_consistent = pd.read_csv(results / "consistent.csv", dtype={"band": str})
    legacy = all_consistent[(all_consistent.series == LEGACY[0]) & (all_consistent.cut == LEGACY[1])
                            & (all_consistent.test == LEGACY[2])]
    cases = pd.concat([nominal, legacy]).drop_duplicates(analysis.ID).reset_index(drop=True)
    frame = event_rows(root, cases.series.unique())
    env = prepare.labels(root)
    calendar = Calendar(root, env)
    schedule = sample.read(root / "c14", "schedule.csv", "event")
    checks = []
    for row in cases.itertuples(index=False):
        parent, selected = select(frame[frame.series == row.series], env, row)
        out, observed = summarize(selected, row)
        full = selected[selected.r5.notna()]
        out["path_set"] = sha256(np.sort(selected.source_event.to_numpy(dtype="<i8")).tobytes()).hexdigest()[:20]
        out.update(concentration(full))
        out.update(calendar.compare(parent, selected, row, observed))
        if row.tab != "combined":
            out.update(calendar_info(full, schedule))
        checks.append(out)
    audited = pd.concat([cases, pd.DataFrame(checks).rename(columns={
        "start": "entry_first", "end": "entry_last"})], axis=1, verify_integrity=True)
    analysis.save(audited, results / "diagnostics.csv")
    print(f"Verified {len(audited)} cases and their individual 500-draw comparisons.")
    print(audited.groupby(["sample", "cohort"], observed=True).path_set.agg(["size", "nunique"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    build(**vars(parser.parse_args()))
