"""Map frozen C13 paths and C14 tags into a compact, sorted scan input.

Run outside the repository for all scratch I/O. A separate series number keeps
the older sub-60 row and the C14 "change" subset independently addressable.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from attention.forward import HORIZONS
from research.c13.aggregate import IDENTITY
from research.c13.model import external
from research.c14 import conditions, sample
from research.c14.prices import AS_OF

FIRST = 2005
LAST = int(AS_OF[:4])
CPI = ("below2", "2to4", "above4")
STATES = dict(vix=("lt15", "15to25", "gt25"), vix_med=("below", "above"),
              fxvol=("bottom", "middle", "top"), ratesvol=("bottom", "middle", "top"),
              us_cpi=CPI, local_cpi=CPI, usd=("below", "above"),
              drawdown=("gt10", "le10"), curve=("normal", "inverted"),
              fed=("hiking", "holding", "cutting"))
WINDOWS = (("10y", 10, 10), ("5y", 5, 5), ("2y", 2, 2), ("rolling", 2, 1))
TESTS = [m + k for m in ("i", "e") for k in conditions.TESTS]

# Match Event in scan.cpp. None of these private records goes to git.
EVENT = np.dtype([
    ("series", "<i4"), ("contract", "<i4"), ("day", "<i4"), ("ticket", "<i4"),
    ("side", "<i4"), ("tagged", "<i4"), ("yes", "<u8"), ("no", "<u8"),
    ("cut", "<u2", (20,)), ("paths", "<f8", (3, 3))])
TICKET = np.dtype([("contract", "<i4"), ("day", "<i4"), ("depth", "<i4")])


def windows(first=FIRST, last=LAST):
    """The archive appendix stops at 2004. No window straddles the study boundary."""
    yield "pooled", first, last, last - first + 1
    split = (first + last) // 2
    yield "half", first, split, split - first + 1
    yield "half", split+1, last, last - split
    for family, width, step in WINDOWS:
        stop = last if family == "rolling" else last + 1
        for start in range(first, stop, step):
            yield family, start, min(start + width - 1, last), width


def cuts():
    rows = []
    for family, start, end, width in windows():
        rows.append(("period", family, f"{start}-{end}", start, end, int(end-start+1 < width)))
    for family, states in STATES.items():
        rows.extend(("regime", family, state, FIRST, LAST, 0) for state in states)
    # Separate, unpromoted calendar appendix for the older part of the export.
    for family, width, step in WINDOWS:
        end = FIRST - 1
        while end >= 1899:
            start = end - width + 1
            rows.append(("archive", family, f"{start}-{end}", start, end, int(start < 1899)))
            end -= step
    table = pd.DataFrame(rows, columns=["kind", "family", "label", "start", "end", "stub"])
    table.index = pd.RangeIndex(1, len(table)+1, name="cut")
    return table


def masks(flags):
    """Two bits per test distinguish present, absent and excluded."""
    yes = np.zeros(len(flags), dtype=np.uint64)
    no = np.zeros_like(yes)
    for exact in (False, True):
        cols = conditions.tests(flags, exact=exact)
        for j, status in enumerate(cols.T):
            bit = np.uint64(1 << (j + len(conditions.TESTS) * exact))
            yes[status == 1] |= bit
            no[status == 0] |= bit
    if np.any(yes & no):
        raise ValueError("Overlapping catalyst arms")
    return yes, no


def labels(root):
    expected = pd.date_range(f"{FIRST}-01-01", AS_OF).strftime("%Y-%m-%d")
    books = []
    for filename in ("markets.csv", "inflation.csv"):
        book = pd.read_csv(root / filename, index_col="date", keep_default_na=False)
        if not expected.equals(book.index):
            raise ValueError(f"{filename} calendar not complete")
        books.append(book)
    return pd.concat(books, axis=1, verify_integrity=True)


def classifications(frame, daily):
    # Use the C14 publication date, never the CFTC as-of or macro reference month.
    if (frame.known_date > frame.entry_date).any() or frame.known_date.isna().any():
        raise ValueError("Invalid information cutoff")
    ix = daily.index.get_indexer(frame.known_date)
    if np.any((ix < 0) & (frame.known_date.to_numpy() >= f"{FIRST}-01-01")):
        raise ValueError("Missing known date")
    jurisdictions = daily.columns.get_indexer(frame.country)
    observed = daily.to_numpy()
    result = {}
    for name, allowed in STATES.items():
        if name == "local_cpi":
            v = observed[ix, jurisdictions].copy()
            v[jurisdictions < 0] = ""
        else:
            field = "US" if name == "us_cpi" else name
            v = daily[field].to_numpy()[ix].copy()
        v[ix < 0] = ""
        code = pd.Categorical(v, categories=allowed).codes
        if ((code == -1) & (v != "")).any():
            raise ValueError(f"Unexpected regime label in {name}")
        result[name] = code
    return result


def membership(frame, daily, table):
    """Up to seven calendar labels and ten independent regime labels per event."""
    output = np.zeros((len(frame), 20), dtype=np.uint16)
    years = frame.entry_date.str[:4].to_numpy(dtype=int)
    by_year = {}
    for year in np.unique(years):
        match = table[(table.kind != "regime") & (table.start <= year) & (table.end >= year)]
        if len(match) > 7 or match.empty:
            raise ValueError(f"Bad window count in {year}")
        by_year[year] = np.pad(match.index.to_numpy(), (0, 7 - len(match)))
    first = min(by_year)
    by_date = np.stack([by_year.get(y, np.zeros(7, int)) for y in range(first, max(by_year)+1)])
    output[:, :7] = by_date[years - first]
    for i, (name, values) in enumerate(classifications(frame, daily).items(), start=7):
        lookup = table[table.family == name]
        if list(lookup.label) != list(STATES[name]):
            raise ValueError(f"Wrong label order for {name}")
        output[:, i] = np.r_[lookup.index.to_numpy(), 0][values]
    return output


def _cohort(catalog):
    combined = catalog.tab.eq("combined")
    count = catalog.metric.eq("count")
    low = catalog.band.eq("<60") | (count & catalog.band.eq("0"))
    pooled = combined & catalog.signal.eq("any_mix")
    return np.select([combined & catalog.signal.eq("single"), pooled & low, pooled, combined & low, combined,
                      catalog.band.eq("change"), low],
                     ["single", "pooled_low", "pooled_multi", "combo_low", "combined", "change", "low"], "extreme")


def pooled(combo):
    """Second view of the *same* multi-tab votes before stratifying by sign agreement."""
    mix = combo[combo.signal != "single"].copy()
    mix["signal"] = "any_mix"
    types = pd.MultiIndex.from_frame(mix[list(IDENTITY)])
    mix["cell"] = mix["series"] = pd.factorize(types, sort=True)[0] + 300001
    return mix


def native(root):
    """Every tagged event plus the *complete* unconditioned C13 sub-60 sample."""
    c13, c14 = root / "c13", root / "c14"
    frame, catalog = sample.events(c13, c14)
    tags = sample.read(c14, "tags.csv", "event")
    if (len(tags) != len(frame) or not tags.loc[frame.index, ["cell", "map", "band", "entry_date"]]
            .equals(frame[["cell", "map", "band", "entry_date"]])):
        raise ValueError("C14 tags on different outcomes")
    frame = frame.join(tags[["known_date", *conditions.FLAGS]], validate="1:1")
    frame["tagged"] = 1
    catalog = catalog.reset_index()
    catalog["series"] = catalog.cell + 50000 * (catalog.band.eq("change") & (catalog.cell < 50000))
    frame["series"] = frame.cell.map(catalog.set_index("cell").series)
    frame["source_event"] = frame.index

    reference = sample.reference(c13).xs(2, level="h")
    small = reference[reference.band == "<60"][list(IDENTITY)].reset_index()
    small["series"] = small.cell
    other = sample.read(c13, "events.csv", "event")
    other = other.loc[other.cell.isin(small.cell)].copy()
    other = other.join(sample.read(c13, "excursions.csv", "event"), validate="1:1")
    release = sample.read(c14, "changes_overlay.csv", "event").release_date
    other["release_date"] = release.reindex(other.index)
    other["known_date"] = sample.cutoffs(other, sample.read(c13, "mapping.csv", "map"))
    other["series"] = other.cell
    other["source_event"] = other.index
    other["tagged"] = 0
    other[conditions.FLAGS] = -1
    return pd.concat([frame, other], ignore_index=True), pd.concat([catalog, small], ignore_index=True)


def tickets(root, contracts):
    """Shared permutation keys across all tabs and tests, ordered by horizon availability."""
    pieces = [sample.read(folder, name, "event")[["entry_date", "r2", "r5", "r10"]]
              for folder, name in ((root / "c13", "events.csv"), (root / "c14", "changes.csv"))]
    full = pd.concat(pieces, verify_integrity=True)
    base = pd.DataFrame({"contract": contracts.reindex(full.index), "day": sample.days(full.entry_date),
                         "depth": full[["r2", "r5", "r10"]].notna().sum(axis=1)})
    if base.isna().any().any() or base.depth.min() < 1:
        raise ValueError("Missing calendar key")
    unique = (base.groupby(["contract", "day"], as_index=False).depth.max()
              .sort_values(["contract", "depth", "day"], ascending=[True, False, True], ignore_index=True))
    lookup = pd.MultiIndex.from_frame(unique[["contract", "day"]])
    ids = lookup.get_indexer(pd.MultiIndex.from_frame(base[["contract", "day"]]))
    if ids.min() < 0:
        raise ValueError("No draw ticket")
    unique.to_records(index=False).astype(TICKET).tofile(root / "scratch" / "tickets.bin")
    base["ticket"] = ids
    return base


def encode(frame, daily, table, index):
    if frame.series.isna().any() or frame.direction.isna().any():
        raise ValueError("Unmapped scan input")
    rows = np.zeros(len(frame), dtype=EVENT)
    rows["series"], rows["side"] = frame.series, frame.direction
    rows["day"] = sample.days(frame.entry_date)
    keys = index.loc[frame.source_event]
    if not np.array_equal(rows["day"], keys.day.to_numpy()):
        raise ValueError("Entry clock drift")
    rows["contract"], rows["ticket"] = keys.contract, keys.ticket
    rows["tagged"] = frame.tagged
    rows["yes"], rows["no"] = masks(frame[conditions.FLAGS].to_numpy(dtype=np.int8))
    rows["cut"] = membership(frame, daily, table)
    for i, h in enumerate(HORIZONS):
        values = sample.measurements(frame, h)
        if np.isinf(values).any() or not np.array_equal(np.isnan(values).any(axis=1), np.isnan(values).all(axis=1)):
            raise ValueError("Inconsistent raw path")
        rows["paths"][:, i] = values
    return rows


def build(root, *, skip_combo=False):
    root = external(root)
    scratch, results = root / "scratch", root / "results"
    results.mkdir(exist_ok=True)
    daily = labels(root)
    table = cuts()
    table.to_csv(results / "cuts.csv")
    cross = pd.read_csv(root / "crosswalk.csv", keep_default_na=False, index_col="map")
    index = tickets(root, pd.read_csv(scratch / "contract_index.csv", index_col="event").contract)
    frame, catalog = native(root)
    frame["country"] = frame["map"].map(cross.country)
    if not skip_combo:
        combo = pd.read_csv(root / "combo" / "events.csv.gz", dtype={"band": str}, low_memory=False)
        combo["series"] = combo.cell
        combo["tagged"] = 1
        if not combo.event.is_unique or not combo.tab.eq("combined").all():
            raise ValueError("Duplicate or mislabelled composite")
        combo["country"] = combo["map"].map(cross.country)
        combo = pd.concat([combo, pooled(combo)], ignore_index=True)
        types = combo[["series", "cell", *IDENTITY]].drop_duplicates()
        frame = pd.concat([frame, combo[frame.columns.intersection(combo.columns)]], ignore_index=True)
        catalog = pd.concat([catalog, types], ignore_index=True)
    catalog = catalog.set_index("series", verify_integrity=True).sort_index()
    catalog["cohort"] = _cohort(catalog)
    for key in ("direction", "tab", "role", "band"):
        frame[key] = frame.series.map(catalog[key])
    if frame.country.isna().any() or frame.duplicated(["series", "source_event"]).any():
        raise ValueError("Missing crosswalk or duplicate path in series")
    part = catalog.tab.copy()
    part[catalog.role == "joint"] = "joint"
    part[catalog.role == "leg_a"] = "leg_a"
    part[catalog.role == "leg_b"] = "leg_b"
    part[catalog.cohort == "single"] = "single"
    part[catalog.signal == "any_mix"] = "pooled_multi"
    catalog["part"] = part
    catalog.to_csv(results / "cells.csv")
    frame["cohort"] = frame.series.map(catalog.cohort)
    frame["period"] = np.where(frame.entry_date.str[:4].astype(int) >= FIRST, "study", "earlier")
    (frame.groupby(["period", "cohort", "tab"]).agg(first=("entry_date", "min"), last=("entry_date", "max"),
        n2=("r2", "count"), n5=("r5", "count"), n10=("r10", "count"), dates=("entry_date", "nunique"),
        series=("series", "nunique")).to_csv(results / "population.csv"))
    order = ["series", "entry_date", "source_event"]
    for name, positions in frame.groupby(frame.series.map(part), sort=True).indices.items():
        group = frame.iloc[positions].sort_values(order).reset_index(drop=True)
        data = encode(group, daily, table, index)
        data.tofile(scratch / f"{name}.events")
        print(name, len(data), group.series.nunique(), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--skip-combo", action="store_true")
    build(**vars(parser.parse_args()))
