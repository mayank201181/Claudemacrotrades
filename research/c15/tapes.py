"""Check the daily controls against the C13 mapping and C14 coverage receipt."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import pandas as pd

from attention.forward import HORIZONS
from research.c13.model import external
from research.c13.outcomes import read
from research.c14 import prices


REFERENCE = ["source", "unit", "c13_first", "c13_last", "c13_sessions", "n"]
OBSERVED = ["first", "last", "sessions", "date_matched", "risk_matched"]


def fingerprint(ctx, symbol, row):
    """Fingerprint the sessions and exact prices in the C15 replay, never publish levels."""
    if symbol not in ctx.prices:
        return None
    if ctx.units[symbol] != row.unit or ctx.sources[symbol] != row.source:
        raise ValueError(f"Source or unit changed for {symbol}")
    s = ctx.prices[symbol]
    if (s.empty or s.index[0] < pd.Timestamp(row.c13_first)
            or s.index[-1] > pd.Timestamp(row.c13_last)):
        raise ValueError(f"Outside the C13 date range for {symbol}")
    h = sha256(s.index.to_numpy("datetime64[D]").astype("<i8").tobytes())
    h.update(s.to_numpy(dtype="<f8").tobytes())
    return h.hexdigest()


def compare(ctx, coverage, reference):
    """Check all mapped outcomes, including markets with no retained individual event."""
    now = coverage.set_index("outcome", verify_integrity=True).sort_index()
    old = reference.set_index("outcome", verify_integrity=True).sort_index()
    if not now[REFERENCE].equals(old[REFERENCE]):
        raise ValueError("C13 mapping or event counts differ from C14")
    now["tape_sha256"] = [fingerprint(ctx, k, row) for k, row in now.iterrows()]
    # C14 recorded summary counts, not hashes. Matching counts cannot rule out revisions.
    now["same_audit_as_c14"] = now.reindex(columns=OBSERVED).eq(old[OBSERVED]).all(axis=1)
    return now.join(old[OBSERVED].add_prefix("c14_")).reset_index()


CONTROL = ["n", "up", "down", "q25", "median", "q75"]


def endpoints(scratch):
    """Keep only returns in memory. Validate the contract layout and every horizon count."""
    from .controls import DAILY

    meta = pd.read_csv(scratch / "contracts.csv", index_col="contract")
    if not meta.index.equals(pd.RangeIndex(1, len(meta) + 1)):
        raise ValueError("Unexpected contract IDs")
    expected = meta[[f"n{h}" for h in HORIZONS]].to_numpy(dtype=np.int64)
    offsets = np.r_[0, np.cumsum(expected[:, 0])]
    path = scratch / "daily.bin"
    if path.stat().st_size != offsets[-1] * DAILY.itemsize:
        raise ValueError("Wrong daily file length")
    values = np.empty((offsets[-1], len(HORIZONS)))
    actual = np.zeros_like(expected)
    with path.open("rb") as f:
        last_contract, last_day = 0, 0
        for start in range(0, len(values), 250_000):
            batch = np.fromfile(f, dtype=DAILY, count=250_000)
            stop = start + len(batch)
            contract = batch["contract"]
            if not np.array_equal(contract, offsets.searchsorted(np.arange(start, stop), side="right")):
                raise ValueError("Misaligned contract identifiers")
            if (np.any((np.diff(contract) == 0) & (np.diff(batch["day"]) <= 0))
                    or (contract[0] == last_contract and batch["day"][0] <= last_day)):
                raise ValueError("Duplicate or unordered daily date")
            last_contract, last_day = contract[-1], batch["day"][-1]
            values[start:stop] = batch["paths"][:, :, 0]
            for j in range(len(HORIZONS)):
                valid = np.isfinite(values[start:stop, j])
                actual[:, j] += np.bincount(contract[valid], minlength=len(meta)+1)[1:]
    if not np.array_equal(actual, expected):
        raise ValueError("Invalid number of daily paths")
    return offsets, values


def controls_for(events, offsets, values):
    """One vote per eligible daily start, each instrument or joint contract-year once."""
    rows = []
    for j, h in enumerate(HORIZONS):
        which = events.loc[events[f"r{h}"].notna(), ["cell", "contract"]].drop_duplicates()
        for cell, group in which.groupby("cell", sort=False).contract:
            pool = np.concatenate([values[offsets[k-1]:offsets[k], j] for k in group])
            pool = pool[np.isfinite(pool)]
            q = np.percentile(pool, [25, 50, 75]) if len(pool) else [np.nan] * 3
            rows.append((cell, h, len(group), len(pool), (pool > 0).sum(), (pool < 0).sum(), *q))
    return pd.DataFrame(rows, columns=["cell", "h", "contracts", *CONTROL])


def reconcile(scratch, c13, c14):
    """Independently regroup every populated archived cell before C15 date filters."""
    fields = ["event", "cell", *[f"r{h}" for h in HORIZONS]]
    c = pd.read_csv(scratch / "contract_index.csv", index_col="event").contract
    original = pd.read_csv(c13 / "events.csv", usecols=fields, index_col="event")
    changes = pd.read_csv(c14 / "changes.csv", usecols=fields, index_col="event")
    source = pd.concat([original, changes], verify_integrity=True)
    if not source.index.equals(c.index):
        raise ValueError("Unpaired event list")
    source["contract"] = c
    tags = pd.read_csv(c14 / "tags.csv.gz", usecols=["event", "cell"], index_col="event").cell
    if not tags.index.is_unique or not source.loc[tags.index, "cell"].equals(tags):
        raise ValueError("Wrong C14 event codes")
    offsets, values = endpoints(scratch)
    if c.min() < 1 or c.max() >= len(offsets):
        raise ValueError("Unmapped daily contract")
    keys = ["cell", "h"]
    ref13 = pd.read_csv(c13 / "forward_table.csv", usecols=keys + ["base_" + k for k in CONTROL])
    ref13.columns = ref13.columns.str.removeprefix("base_")
    ref14 = pd.read_csv(c14 / "baseline.csv.gz", usecols=keys + CONTROL)
    out = []
    for edition, ref, events in (("C13", ref13, source.iloc[:len(original)]),
                                 ("C14", ref14, source.loc[tags.index])):
        new = controls_for(events, offsets, values)
        frame = new.merge(ref.loc[ref.n > 0], how="outer", on=keys, suffixes=("", "_archive"),
                          validate="1:1")
        if frame[["n", "n_archive"]].isna().any().any():
            raise ValueError(f"Different populated {edition} groups")
        frame.insert(0, "edition", edition)
        frame["matches"] = np.logical_and.reduce([
            np.isclose(frame[k], frame[k + "_archive"], rtol=1e-6 if k in CONTROL[3:] else 0., atol=1e-9)
            for k in CONTROL])
        out.append(frame)
    return pd.concat(out, ignore_index=True).sort_values(["edition", *keys])


def sensitivity(cells, c13, c14):
    """Swap only the daily reference. Apply the original studies' own thin rules."""
    base = cells.set_index(["edition", "cell", "h"], verify_integrity=True)

    def label(key, n, value, side):
        lo, hi = limits[key]
        return read(n, value, side, lo, hi) if np.isfinite([lo, hi]).all() else "unavailable"

    fields = ["cell", "h", "n", "median", "direction", "read"]
    old = pd.read_csv(c13 / "forward_table.csv", usecols=fields)
    eligible = old.loc[old.n.ge(20) & old.direction.ne(0)]
    modes = {m: pd.read_csv(c14 / m / "directional.csv") for m in ("inclusive", "exact")}
    for suffix in ("_archive", ""):
        limits = dict(zip(base.index, base[["q25" + suffix, "q75" + suffix]].to_numpy()))
        changed = sum(label(("C13", r.cell, r.h), r.n, r.median, r.direction) != r.read
                      for r in eligible.itertuples())
        counts = {"C13": (changed, len(eligible))}
        for mode, frame in modes.items():
            changed = 0
            for r in frame.itertuples():
                labels = {label(("C14", r.cell, h), getattr(r, f"with_n{h}"),
                                getattr(r, f"with_median{h}"), r.direction) for h in HORIZONS}
                changed += (labels.pop() if len(labels) == 1 else "mixed") != r.with_read
            counts["C14 " + mode] = (changed, len(frame))
        if suffix and any(n for n, _ in counts.values()):
            raise ValueError("Published controls fail to reproduce archived classifications")
    return counts


def audit(c13, c14, work, controls=None):
    work = external(work)
    ctx = prices.load(work)
    old = pd.read_csv(c14 / "price_coverage.csv")
    result = compare(ctx, prices.coverage(ctx, c13), old)
    joints = prices.joint_coverage(ctx, c13)
    result.to_csv(work / "coverage.csv", index=False)
    (work / "joints.json").write_text(json.dumps(joints, sort_keys=True) + "\n")
    print("Available", result.tape_sha256.notna().sum(), "of", len(result))
    print("Individual", result[["n", "date_matched", "risk_matched"]].sum().to_dict())
    print("Joint", joints)
    print("Different from C14 audit", result.loc[~result.same_audit_as_c14, "outcome"].tolist())

    if controls:
        del ctx
        cells = reconcile(external(controls), c13, c14)
        cells.to_csv(work / "control_check.csv.gz", index=False, float_format="%.10g",
                     compression={"method": "gzip", "mtime": 0})
        print(cells.groupby("edition").matches.agg(["sum", "size"]))
        print("Changed labels / checked", sensitivity(cells, c13, c14))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for directory in ("c13", "c14", "work"):
        parser.add_argument(directory, type=Path)
    parser.add_argument("--controls", type=Path, help="C15 scratch directory containing daily.bin")
    audit(**vars(parser.parse_args()))
