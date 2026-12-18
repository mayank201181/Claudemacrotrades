"""Audit the published C15 results directory, including compressed grid shards.

The census counts labels in populated series/cuts, with thin including empty.
A null counts once per eligible distinct positive arm within each series/cut.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
import hashlib
from pathlib import Path
import re
from typing import NamedTuple

import numpy as np
import pandas as pd

from . import analysis, query

H = (2, 5, 10)
READS = ("thin", "nothing", "continuation", "reversal", "unavailable")
MODES = ("unconditional", "inclusive", "exact")
KEYS = ["all", *(k for t in query.TESTS[1:] for k in (t, t + "_no"))]
REVIEW = [k for k in query.ARM if k in query.REQUIRED_ARM]
OTHER = ["n", "dates", "median", "read"]
PARENT = ["n", "median", "read"]
DAILY = ["n", "q25", "median", "q75", "absent"]
GROUPS = ["part", "sample", "cohort", "mode", "h"]
SUMMARY = {
    "by_cut.csv": ["cohort", "cut", "family", "label", "mode"],
    "by_test.csv": ["cohort", "sample", "mode", "condition"],
    "regime_catalysts.csv": ["cohort", "cut", "mode", "condition"],
}
BATCH = 1024  # at most 117 distinct arms × 3 horizons per series/cut


class Partition(NamedTuple):
    totals: Counter
    census: pd.DataFrame
    population: pd.DataFrame
    comparable: pd.DataFrame
    signatures: dict


def check(ok, why):
    if not np.all(ok):
        raise ValueError(why)


def verify_hashes(root):
    manifest = root / "SHA256SUMS"
    if not manifest.is_file():
        return
    seen = set()
    for line in manifest.read_text(encoding="utf-8").splitlines():
        digest, name = line.split(maxsplit=1)
        path = root / name.removeprefix("*")
        check(re.fullmatch(r"[0-9a-fA-F]{64}", digest) is not None and path not in seen
              and path.resolve().is_relative_to(root.resolve()) and path != manifest,
              f"Bad SHA256SUMS entry {name}")
        seen.add(path)
        actual = hashlib.sha256()
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                actual.update(chunk)
        check(actual.hexdigest() == digest.lower(), f"SHA256 mismatch in {name}")
    missing = {p for p in root.rglob("*") if p.is_file() and p != manifest} - seen
    check(not missing, f"Missing from SHA256SUMS: {sorted(missing)}")


def files(folder, stem, suffix):
    single = folder / f"{stem}.csv.gz"
    parts = sorted(folder.glob(f"{stem}-*.csv.{suffix}"))
    if not parts:
        return [single] if single.exists() else []
    expected = [folder / f"{stem}-{i:03d}.csv.{suffix}" for i in range(len(parts))]
    check(not single.exists() and parts == expected, f"Mixed or missing {stem} shards")
    return parts


def chunks(paths, columns=None, **kwargs):
    for path in paths:
        with pd.read_csv(path, chunksize=65536, usecols=columns, float_precision="round_trip",
                         **kwargs) as reader:
            for rows in reader:
                if len(rows):
                    yield rows


class Stream:
    """Read exactly the derived row count, even across a shard boundary."""
    def __init__(self, paths, columns=None):
        check(bool(paths), "Missing arm files")
        self.name = str(paths[0])
        self.blocks = chunks(paths, columns)
        self.buf = pd.DataFrame()

    def take(self, n):
        if not n:
            return pd.DataFrame(columns=["series", "cut", "arm", *query.NULL], dtype=float)
        pieces = []
        while n:
            if self.buf.empty:
                self.buf = next(self.blocks, None)
                check(self.buf is not None, f"Missing rows in {self.name}")
            pieces.append(self.buf.iloc[:n])
            self.buf = self.buf.iloc[n:]
            n -= len(pieces[-1])
        return pd.concat(pieces, ignore_index=True, copy=False)

    def finish(self):
        check(self.buf.empty and next(self.blocks, None) is None, f"Extra rows in {self.name}")


def layout(keys, cells, cuts):
    """Convert local arm IDs to row offsets, reserving -1 for the implicit empty arm."""
    check(keys.columns.tolist() == ["series", "cut", *KEYS], "Wrong catalyst labels")
    check(keys.series.isin(cells.index) & keys.cut.isin(cuts.index), "Unknown or misplaced series/cut")
    meta = cells.loc[keys.series]
    tagged = meta.cohort.ne("low").to_numpy()
    values = keys[KEYS].to_numpy(dtype=float, copy=True)
    check((values[:, 0] == 1) & (np.isnan(values[:, 1:]) == ~tagged[:, None]).all(axis=1),
          "Missing or extra catalyst labels")
    values[~tagged, 1:] = 0
    check((values[:, KEYS.index("i4+5")] == 0) & (values[:, KEYS.index("e4+5")] == 0),
          "Impossible turn and peer-turn pair")
    check((values >= 0) & (values <= len(KEYS)) & (values == np.floor(values)), "Invalid arm id")
    ids = values.astype(np.int64)
    check(np.diff(np.sort(ids, axis=1), axis=1) <= 1, "Non-contiguous arm ids")
    counts = ids.max(axis=1)
    first = counts.cumsum() - counts
    owners = np.repeat(np.arange(len(keys)), counts)
    arm = np.arange(len(owners)) - first[owners] + 1
    index = np.where(ids, ids + first[:, None] - 1, -1)
    row, test = np.nonzero(tagged[:, None] | (np.arange(59) == 0))
    yes = index[row, np.maximum(2*test - 1, 0)]
    no = np.where(test, index[row, 2*test], -1)
    check((yes != no) | (yes == -1), "Same arm on both sides")
    return meta, owners, arm, first, row, test, yes, no


def validate_counts(frame, columns):
    counts = frame[columns].to_numpy()
    check(np.isfinite(counts) & (counts >= 0) & (counts == np.floor(counts)), "Invalid counts")
    check(frame.up + frame.down <= frame.n, "Up/down counts exceed sample")


def validate_grid(keys, meta, owners, arm, arms, base):
    for table, index in ((base, np.arange(len(keys))), (arms, owners)):
        check(np.array_equal(table.h.to_numpy().reshape(-1, 3), np.broadcast_to(H, (len(index), 3))),
              "Missing or out-of-order horizon")
        for k in ("series", "cut"):
            check(table[k].to_numpy() == np.repeat(keys[k].to_numpy()[index], 3), f"Incorrect {k} reference")
    check(arms.arm.to_numpy() == np.repeat(arm, 3), "Incorrect arm reference")
    for frame in (base, arms):
        for k in ("mean", "median", "mfe", "mae"):
            check((frame.n > 0) == np.isfinite(frame[k]), f"Missing or extraneous {k}")
        check((frame.n == 0) | ((frame.mfe >= 0) & (frame.mae <= 0)), "Invalid excursion signs")
    validate_counts(base, ["n", "up", "down", "contracts", "absent"])
    check(base.absent <= base.contracts, "Missing calendars exceed contracts")
    check((base.n == 0) == (base.absent == base.contracts), "Inconsistent daily coverage")
    check(((base.n == 0) & base.q25.isna() & base.q75.isna()) |
          ((base.q25 <= base["median"]) & (base["median"] <= base.q75)), "Bad quartiles")
    validate_counts(arms, ["n", "up", "down", "dates", "first_n", "second_n", "first_dates", "second_dates"])
    check((arms.first_n + arms.second_n == arms.n) & (arms.first_dates + arms.second_dates == arms.dates)
          & (2*arms.first_n <= arms.n), "Broken chronological split")
    for prefix in ("", "first_", "second_"):
        n, d = arms[prefix + "n"], arms[prefix + "dates"]
        check((d <= n) & ((n == 0) == (d == 0)) & ((n > 0) == np.isfinite(arms[prefix + "median"])),
              f"Bad {prefix}sample")
    for k in ("n", "dates"):
        values = arms[k].to_numpy().reshape(-1, 3)
        if k == "n":
            check(values[:, 0] > 0, "Stored empty arm")
        check(np.diff(values, axis=1) <= 0, "Non-nested horizon coverage")
    n, dates = arms.n.to_numpy(), arms.dates.to_numpy()
    check(arms[["start", "second_start", "end"]].isna().to_numpy() == (n == 0)[:, None],
          "Missing or extraneous dates")
    check((n == 0) | (arms.second_start.between(arms.start, arms.end) &
                       ((arms.first_n == 0) == (arms.start == arms.second_start))), "Dates split across halves")
    side = np.repeat(meta.direction.to_numpy()[owners], 3)
    hits = np.where(side == 1, arms.up, arms.down)
    rate = np.divide(100.*hits, n, out=np.full(len(n), np.nan), where=(n > 0) & (side != 0))
    check(np.isclose(rate, arms.hit_pct, rtol=1e-9, equal_nan=True), "Hit rate inconsistent with sign")
    daily = (owners[:, None]*3 + np.arange(3)).ravel()
    q1, q3 = [base[k].to_numpy()[daily] for k in ("q25", "q75")]
    thin = (n < 20) | (dates < 10)
    for m, k in (("median", "read"), ("date_median", "date_read")):
        med = arms[m].to_numpy()
        check(np.isfinite(med) == (n > 0), f"Missing {m}")
        code = pd.Categorical(arms[k], categories=READS).codes
        direction = np.where(med * side > 0, 2, 3)
        observed = np.select([thin, side == 0, np.isnan(q1), (med != 0) & ((med < q1) | (med > q3))],
                             [0, 1, 4, direction], default=1)
        # The scanner stores ten significant figures. A strict crossing may round to equality.
        tie = (~thin & (side != 0) & (med != 0) & ((med == q1) | (med == q3)) & (code == direction))
        check((observed == code) | tie, f"Incorrect {k}")
        if k == "read":
            codes = code.reshape(-1, 3)
    return codes


def verify_null(stream, arms, base, meta, owners, yes, codes):
    # Only the first appearance of each eligible positive ID creates a null row.
    unique, first = np.unique(yes[yes >= 0], return_index=True)
    ordered = unique[first.argsort()]
    complete = ((base.n > 0) & (base.absent == 0)).to_numpy().reshape(-1, 3).all(axis=1)
    eligible = (complete & meta.direction.ne(0).to_numpy())[owners] & (codes != 0).all(axis=1)
    chosen = ordered[eligible[ordered]]
    null = stream.take(len(chosen))
    if len(chosen):
        for k in ("series", "cut", "arm"):
            check(null[k].to_numpy() == arms[k].to_numpy()[3*chosen], f"Wrong distinct null {k}")
        m = arms["median"].to_numpy().reshape(-1, 3)[chosen]
        b = base["median"].to_numpy().reshape(-1, 3)[owners[chosen]]
        diff = m - b
        gap = np.maximum(0., np.maximum(diff.min(axis=1), -diff.max(axis=1)))
        scale = np.maximum(np.abs(m), np.abs(b)).max(axis=1)
        check((null.gap >= 0) & (np.abs(gap - null.gap) <= 3e-9 * np.maximum(1., scale)),
              "Wrong common displacement")
        check(null.draws.isin([0, 500]), "Invalid draw count")
        wins = null[query.NULL[2:]].to_numpy(dtype=float)
        done = null.draws.to_numpy() == 500
        check(np.isnan(wins[~done]), "Counts on missing draws")
        check((wins[done] >= 0) & (wins[done] <= 500) & (wins[done] == np.floor(wins[done])), "Bad null count")
        check(~done | ((null.null_as_strong <= null.null_consistent) &
                       (null.null_as_strong + null.beats <= 500) &
                       ((null.gap > 0) | ((null.beats == 0) & (null.null_as_strong == null.null_consistent)))),
              "Inconsistent null counts")
    return null


def reconcile(arms, first, row, test, yes, no):
    """The last row (index -1) stands for zero observations on every horizon."""
    counts = np.vstack((arms.n.to_numpy().reshape(-1, 3), np.zeros(3, dtype=int)))
    unknown = counts[first[row]] - counts[yes] - counts[no]
    check((unknown >= 0).all() and (np.diff(unknown, axis=1) <= 0).all(), "Invalid unassessed count")
    inclusive, exact = (test > 0) & (test < 30), test >= 30
    for ids in (yes, no):
        check(counts[ids[exact]] <= counts[ids[inclusive]], "Exact group exceeds inclusive group")
    # The exact singletons and pairs are disjoint members of the fully observed <3 group.
    exact_n = counts[yes[exact]].reshape(-1, 29, 3)
    check(exact_n[:, :-1].sum(axis=1) <= counts[no[test == 58]], "Overlapping exact groups")
    for k in ("up", "down"):
        directions = np.vstack((arms[k].to_numpy().reshape(-1, 3), np.zeros(3, dtype=int)))
        omitted = directions[first[row]] - directions[yes] - directions[no]
        check((omitted >= 0) & (omitted <= unknown), f"Overlapping or incomplete {k} arms")
        if k == "up":
            missing_up = omitted
    check(missing_up + omitted <= unknown, "Inconsistent unassessed up/down")
    return counts, unknown


def census(part, meta, cuts, row, test, yes, no, counts, codes, unknown):
    labels = pd.MultiIndex.from_arrays([analysis._family(cuts), meta.cohort])
    bins, groups = pd.factorize(labels)
    segment = 3*bins[row] + np.select([test == 0, test <= 29], [0, 1], default=2)
    stats = []
    for i, h in enumerate(H):
        n, other = counts[yes, i], counts[no, i]
        read = np.r_[codes[:, i], 0]
        state = read[yes]
        fields = dict(labels=np.ones(len(row)), nonempty=n > 0, empty=n == 0,
                      nonempty_thin=(state == 0) & (n > 0),
                      both_non_thin=(test != 0) & (state != 0) & (read[no] != 0),
                      sum_with_n=n, sum_without_n=other, sum_unknown_n=unknown[:, i],
                      sum_all_n=n+other+unknown[:, i])
        fields.update({k: state == j for j, k in enumerate(READS)})
        frame = pd.DataFrame({k: np.bincount(segment, weights=v, minlength=3*len(groups)).astype(np.int64)
                              for k, v in fields.items()})
        frame["part"], frame["h"] = part, h
        frame["mode"] = np.tile(MODES, len(groups))
        frame["sample"] = groups.get_level_values(0).repeat(3)
        frame["cohort"] = groups.get_level_values(1).repeat(3)
        stats.append(frame[frame.labels > 0])
    return pd.concat(stats, ignore_index=True)


def review_rows(stream, keys, arms, base, first, row, test, yes, no, codes, unknown):
    """Rebuild all columns independently from the compact grid, including the thin comparator."""
    mask = (yes >= 0) & (codes[yes, 0] != 0)
    ctx, a, b = row[mask], yes[mask], no[mask]
    if not len(ctx):
        return None
    def offsets(ids):
        return (ids[:, None]*3 + np.arange(3)).ravel()

    pos, neg, parent, ref = map(offsets, (a, b, first[ctx], ctx))
    missing = neg < 0
    expected = dict(series=np.repeat(keys.series.to_numpy()[ctx], 3), cut=np.repeat(keys.cut.to_numpy()[ctx], 3),
                    test=np.repeat(np.asarray(query.TESTS)[test[mask]], 3),
                    arm=arms.arm.to_numpy()[pos], other=np.where(missing, 0, arms.arm.to_numpy()[neg]),
                    h=np.tile(H, len(ctx)))
    expected.update({k: arms[k].to_numpy()[pos] for k in REVIEW})
    for k in OTHER:
        empty = "thin" if k == "read" else np.nan if k == "median" else 0
        expected["without_" + k] = np.where(missing, empty, arms[k].to_numpy()[neg])
    expected["unknown_n"] = unknown[mask].ravel()
    expected.update({"all_" + k: arms[k].to_numpy()[parent] for k in PARENT})
    expected.update({"base_" + k: base[k].to_numpy()[ref] for k in DAILY})
    actual = stream.take(len(pos))
    check(set(actual) == set(expected), "Wrong review columns")
    for k, values in expected.items():
        check(np.array_equal(actual[k].to_numpy(), values, equal_nan=values.dtype.kind in "fi"),
              f"Review differs in {k}")
    return actual


def fingerprints(store, data):
    """Per-column signatures preserve row order within part, independent of chunk boundaries."""
    if data.empty:
        return
    for key, col in data.items():
        # Earlier exports combined the quartile and horizon digits without a separator.
        key = re.sub(r"^base_(q25|q75)(2|5|10)$", r"base_\1_h\2", key)
        digest = store.setdefault(key, hashlib.sha256())
        if pd.api.types.is_numeric_dtype(col):
            values = col.to_numpy(dtype="<f8", copy=True)
            values[np.isnan(values)] = np.nan
            values[values == 0] = 0
            digest.update(values.tobytes())
        else:
            digest.update(("\n".join(col.fillna("").astype(str)) + "\n").encode())


def collect(frame, expected):
    frame["sample"] = analysis._family(frame)
    fingerprints(expected["comparisons"], frame[frame.directional])
    fingerprints(expected["consistent"], frame[frame.consistent.isin(analysis.READS)])
    fingerprints(expected["nominal"], frame[frame.assessment.eq("worth a look")])
    fields = ("series test cut cohort family kind label sample mode condition consistent new_direction "
              "dates20 assessment date_read null_consistent draws").split()
    return frame.loc[frame.comparable, fields].copy()


def calendar_grid(books, cells, cuts):
    frame = pd.concat(books, ignore_index=True).join(cuts[["kind", "family", "start", "end"]], on="cut")
    check((frame["first"].str[:4].astype(int) >= frame.start) &
          (frame["last"].str[:4].astype(int) <= frame.end), "Sample dates outside cut")
    cols = ["n2", "n5", "n10", "dates2", "dates5", "dates10"]
    for kind, anchor in (("period", "pooled"), ("archive", "10y")):
        periods = frame[frame.kind == kind]
        if periods.empty:
            continue
        expected = periods[periods.family == anchor].groupby("series")[cols].sum()
        for family in set(cuts.loc[cuts.kind == kind, "family"]) - {anchor, "rolling"}:
            actual = periods[periods.family == family].groupby("series")[cols].sum()
            check(expected.equals(actual), f"Calendar {kind}/{family} does not partition {anchor}")
    reg = frame[frame.kind == "regime"].groupby(["series", "family"])[cols[:3]].sum()
    if len(reg):
        total = frame.loc[frame.family == "pooled"].set_index("series")[cols[:3]]
        check(reg.to_numpy() <= total.reindex(reg.index.get_level_values(0)).to_numpy(),
              "Regime counts exceed pooled sample")
    population = frame[(frame.family == "pooled") | ((frame.kind == "archive") & (frame.family == "10y"))].copy()
    population["period"] = np.where(population.kind == "archive", "earlier", "study")
    return population.join(cells[["tab", "cohort"]], on="series")


def verify_part(root, part):
    cells, cuts = catalogs(root)
    cells = cells[cells.part == part]
    folder = root / "grid" / part
    arms = Stream(files(folder, "arms", "xz"), ["series", "cut", "arm", "h", *query.ARM])
    base = Stream([folder / "base.csv.gz"])
    null = Stream([folder / "null.csv.gz"])
    review = Stream([folder / "review.csv.gz"])
    book, tallies, reports = [], [], []
    signatures = {name: {} for name in ("comparisons", "consistent", "nominal")}
    totals = Counter()
    previous = -1
    with pd.read_csv(folder / "keys.csv.gz", chunksize=BATCH) as source:
        for keys in source:
            if keys.empty:
                continue
            keys.reset_index(drop=True, inplace=True)
            ids = keys.series.to_numpy() * (int(cuts.index.max()) + 1) + keys.cut.to_numpy()
            check(np.diff(np.r_[previous, ids]) > 0, "Duplicate or unsorted series/cut")
            previous = ids[-1]
            meta, owners, arm, first, row, test, yes, no = layout(keys, cells, cuts)
            data = arms.take(3*len(owners))
            ref = base.take(3*len(keys))
            codes = validate_grid(keys, meta, owners, arm, data, ref)
            scores = verify_null(null, data, ref, meta, owners, yes, codes)
            counts, unknown = reconcile(data, first, row, test, yes, no)
            tallies.append(census(part, meta, cuts.loc[keys.cut], row, test, yes, no, counts, codes, unknown))
            sample = keys[["series", "cut"]].copy()
            for j, h in enumerate(H):
                sample[f"n{h}"] = counts[first, j]
                sample[f"dates{h}"] = data.dates.to_numpy()[first*3+j]
            sample["first"] = data.start.to_numpy()[first*3]
            sample["last"] = data.end.to_numpy()[first*3]
            book.append(sample)
            rebuilt = review_rows(review, keys, data, ref, first, row, test, yes, no, codes, unknown)
            totals.update(series_cuts=len(keys), stored_arms=len(owners), logical_labels=len(row),
                          distinct_nulls=len(scores), missing_draws=int((scores.draws == 0).sum()))
            if rebuilt is not None:
                classified = analysis.classify(rebuilt, scores, cells, cuts)
                reports.append(collect(classified, signatures))
                totals.update(review_labels=len(classified), directional_labels=int(classified.directional.sum()),
                              comparable_labels=int(classified.comparable.sum()))
    for stream in (arms, base, null, review):
        stream.finish()
    check(bool(book), f"Empty partition {part}")
    population = calendar_grid(book, cells, cuts)
    counts = pd.concat(tallies).groupby(GROUPS, as_index=False).sum()
    check((counts.groupby("h").labels.sum() == totals["logical_labels"]).all(), "Horizon count mismatch")
    signatures = {k: {field: d.hexdigest() for field, d in cols.items()} for k, cols in signatures.items()}
    return Partition(totals, counts, population, pd.concat(reports) if reports else pd.DataFrame(), signatures)


def catalogs(root):
    cells = pd.read_csv(root / "cells.csv", index_col="series", dtype={"band": str})
    cuts = pd.read_csv(root / "cuts.csv", index_col="cut")
    for table in (cells, cuts):
        check(table.index.is_unique and pd.api.types.is_integer_dtype(table.index)
              and (table.index > 0).all() and not table.isna().any().any(), "Invalid or incomplete catalog")
    check(cells.direction.isin([-1, 0, 1]) & cells.part.str.fullmatch(r"[A-Za-z0-9_-]+"), "Bad series catalog")
    check(cuts.kind.isin(["regime", "period", "archive"]) & (cuts.start <= cuts.end), "Bad cut catalog")
    return cells, cuts


def detail_exports(root, signatures):
    for name in ("consistent", "nominal", "comparisons"):
        paths = files(root, name, "gz") if name == "comparisons" else [root / f"{name}.csv"]
        if not paths:  # The flat comparisons view is optional, the compact records are sufficient.
            continue
        actual = defaultdict(dict)
        for frame in chunks(paths, dtype={"band": str, "condition": str, "label": str}):
            check(frame.part.isin(signatures), f"Unexpected {name} part")
            for part, block in frame.groupby("part", sort=False):
                fingerprints(actual[part], block)
        for part, part_expected in signatures.items():
            expected = part_expected[name]
            observed = {k: d.hexdigest() for k, d in actual[part].items()}
            bad = [k for k in observed.keys() | expected.keys() if observed.get(k) != expected.get(k)]
            check(not bad, f"{name} rows disagree with {part} grid in {sorted(bad)}")


def compare(name, actual, expected, by):
    check(set(actual) == set(expected), f"Incorrect {name} columns")
    if actual.empty and expected.empty:
        return
    try:
        pd.testing.assert_frame_equal(actual[expected.columns].set_index(by).sort_index(),
                                      expected.set_index(by).sort_index(), check_dtype=False,
                                      check_exact=False, atol=1e-10, rtol=1e-9)
    except AssertionError as exc:
        raise ValueError(f"{name} differs from grid: {exc}") from exc


def global_tables(root, cuts, population, reports):
    by = ["period", "cohort", "tab"]
    population = population.groupby([*by, "series"], as_index=False).agg(
        first=("first", "min"), last=("last", "max"), n2=("n2", "sum"), n5=("n5", "sum"),
        n10=("n10", "sum"), dates2=("dates2", "sum"))
    pop = population.groupby(by).agg(first=("first", "min"), last=("last", "max"), series=("series", "nunique"),
                                      n2=("n2", "sum"), n5=("n5", "sum"), n10=("n10", "sum"),
                                      lower=("dates2", "max"), upper=("dates2", "sum")).reset_index()
    actual = pd.read_csv(root / "population.csv")
    dates = actual[by + ["dates"]].merge(pop, on=by, validate="1:1")
    check(dates.dates.between(dates.lower, dates.upper), "Population dates outside feasible range")
    compare("population", actual.drop(columns="dates"), pop.drop(columns=["lower", "upper"]), by)

    primary = reports[reports.kind != "archive"]
    for name, by in SUMMARY.items():
        data = primary.loc[primary.kind == "regime"] if name == "regime_catalysts.csv" else primary
        compare(name, pd.read_csv(root / name, dtype={"condition": str}), analysis.tally(data, by), by)
    compare("persistence", pd.read_csv(root / "persistence.csv.gz"), analysis.persistence(primary, cuts),
            ["series", "test", "family"])

    by = ["sample", "cohort", "mode"]
    summary = analysis.tally(reports[reports.draws == 500], by)
    summary["observed"] = summary.continuation + summary.reversal
    summary["share_pct"] = 100 * summary.observed / summary.cells
    summary["expected_share_pct"] = 100 * summary.expected / summary.cells
    summary["draws"] = 500
    cols = by + ["cells", "observed", "share_pct", "draws", "expected", "expected_share_pct"]
    chance = pd.read_csv(root / "chance.csv")
    compare("chance", chance[cols], summary[cols], by)
    # Joint draw paths are private scratch. Only the marginal means can be reproduced exactly here.
    hits = chance.draws_at_least_observed
    total = (chance.expected * chance.draws).round()
    check((hits == np.floor(hits)) & (hits * chance.observed <= total) &
          (total <= hits * chance.cells + (chance.draws - hits) * (chance.observed - 1)),
          "Chance frequency incompatible with mean")
    check(chance.p05.between(0, chance["median"]) & chance.p95.between(chance["median"], chance.cells) &
          chance.draws_at_least_observed.between(0, chance.draws) &
          ((chance.observed != 0) | (chance.draws_at_least_observed == chance.draws)), "Bad chance range")


def verify(root, *, workers=2, parts=None):
    root = Path(root)
    check(1 <= workers <= 4, "Workers must be between 1 and 4")
    verify_hashes(root)
    cells, cuts = catalogs(root)
    folders = {p.name for p in (root / "grid").iterdir() if p.is_dir()}
    if parts is None:
        check(set(cells.part) == folders, "Catalog and grid partitions differ")
        names = sorted(folders)
    else:
        check(bool(parts) and set(parts) <= folders & set(cells.part), "Invalid partition selection")
        names = sorted(set(parts))
    if workers == 1:
        results = {name: verify_part(root, name) for name in names}
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            jobs = {name: pool.submit(verify_part, root, name) for name in names}
            results = {k: job.result() for k, job in jobs.items()}
    if parts is None:
        detail_exports(root, {k: r.signatures for k, r in results.items()})
        global_tables(root, cuts, pd.concat([r.population for r in results.values()], ignore_index=True),
                      pd.concat([r.comparable for r in results.values()], ignore_index=True))
    totals = pd.DataFrame({k: dict(r.totals) for k, r in results.items()}).T.fillna(0).astype(np.int64)
    report = pd.concat([r.census for r in results.values()], ignore_index=True)
    if parts is None and (root / "census.csv").is_file():
        compare("census", pd.read_csv(root / "census.csv"), report, GROUPS)
    for h in H:
        selected = report[report.h == h].groupby("part")
        for field in ("nonempty", "thin"):
            totals[f"{field}{h}"] = selected[field].sum()
    totals.loc["total"] = totals.sum()
    return totals, report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="directory containing cells.csv, cuts.csv and grid/")
    parser.add_argument("--workers", type=int, default=2, choices=range(1, 5))
    parser.add_argument("--census", type=Path, help="create a new CSV of label counts and horizon reads")
    parser.add_argument("--parts", nargs="+", help="partial check of named grid folders, skipping global exports")
    args = parser.parse_args(argv)
    totals, report = verify(args.root, workers=args.workers, parts=args.parts)
    if args.census:
        report.to_csv(args.census, index=False, mode="x")
    print("Verified selected grid parts only" if args.parts else "Verified grids and summary exports")
    print(totals.to_string())


if __name__ == "__main__":
    main()
