"""Rebuild both original B engine input streams solely from signed public ledgers.

The digests were recorded before the first production batch. No raw quotes,
new vintages or transfer-market inputs are required.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from replay_full import HERE, check, digest
from replay_null import FAMILIES, generator

INPUT = "7b40653ac5a89286dbde2f23a01b2233d5523acb3f617103a064b126cf99ee9b"
WEIGHTS = "ca98f5953ec8c3783de44c6aca52075b3232b65b15797d23abee507ffeed9a0c"
SYMBOLS = "USA SPX NDX RUT SPXEW DXY DTWEXBGS NEER_USA US2Y US10Y GOLD COPPER".split()
STATES = ["all"] + [s for group in FAMILIES.values() for s in group]
WINDOWS = [(30, 180, 5), (30, 270, 7), (60, 365, 7), (90, 450, 7)]
BLOCKS = 172
ORIGIN = np.datetime64("1900-01-01", "D")
UNIX = int((np.datetime64("1970-01-01", "D") - ORIGIN).astype(int))


def ints(out, *values):
    np.asarray(values, dtype="<i4").tofile(out)


def columns(out, *fields):
    np.column_stack(fields).astype("<i4").tofile(out)


def days(field):
    # The panels use calendar dates as eight-digit integers.
    codes, dates = pd.factorize(field)
    assert (codes >= 0).all()
    values = pd.to_datetime(dates.astype(str), format="%Y%m%d")
    return (values.to_numpy(dtype="datetime64[D]") - ORIGIN).astype(int)[codes]


def release_tapes(out, metadata):
    native = pd.read_csv(HERE/"discovery_clocks.csv.gz", usecols=["signal", "available", "direction"])
    native["year"] = metadata.discovery_start.str[:4].astype(int).to_numpy()[native.signal]
    later = pd.read_csv(HERE/"common_clocks.csv.gz", usecols=["signal", "year", "available", "direction"])
    dates = pd.concat([native, later], ignore_index=True)
    dates["day"] = days(dates.available)
    groups = dates.groupby(["signal", "year"], sort=False).indices
    all_signals = pd.concat([metadata, pd.read_csv(HERE/"common_signals.csv")], ignore_index=True)
    ints(out, len(all_signals))
    for s in all_signals.itertuples(index=False):
        start, n = int(s.discovery_start[:4]), s.n
        ix = groups.get((s.signal, start), [])
        assert len(ix) == n
        ints(out, s.signal, start, n)
        columns(out, dates.day.to_numpy()[ix]-UNIX, dates.direction.to_numpy()[ix])
        raw = generator("Bshift", s.series).random(1000)
        if n >= 48:
            offset = 24 + (raw*(n-47)).astype(int)
        elif n > 1:
            valid = np.array([k for k in range(24, 24+n) if k % n])
            offset = valid[(raw*len(valid)).astype(int)] % n
        else:
            offset = np.zeros(1000)
        ints(out, 0, *offset)


def markets(out, phase):
    labels = pd.read_csv(phase, keep_default_na=False, parse_dates=["date"])
    labels["day"] = (labels.date.to_numpy(dtype="datetime64[D]")-ORIGIN).astype(int)
    changes = {k: (v.day.to_numpy(), v.phase.to_numpy()) for k, v in labels.groupby("economy")}
    assets = pd.read_csv(HERE/"targets.csv")
    event = pd.read_csv(HERE/"event_masks.csv.gz")
    forward = pd.read_csv(HERE/"market_signs.csv.gz")
    event["day"] = days(event.date)
    forward["day"] = days(forward.date)
    event["value"] = event.event
    event["end_year"] = event.date // 10000
    forward["value"] = forward.sign
    forward["end_year"] = forward.end.fillna(99990000).astype(int) // 10000
    groups = {}
    for frame in (event, forward):
        for key, part in frame.groupby("target"):
            assert key not in groups
            groups[key] = tuple(part[k].to_numpy() for k in ("day", "date", "end_year", "value"))
    empty = (np.empty(0, dtype=int),)*4
    ints(out, len(assets))
    for t in assets.itertuples(index=False):
        ident = t.target if t.sign >= 0 else t.target-1
        day, dates, ends, values = groups.get(ident, empty)
        assert np.all(np.diff(day) > 0)
        # The last change strictly before the decision, never on that day.
        time, label = changes[t.economy]
        previous = time.searchsorted(day, side="left")-1
        names = np.where(previous >= 0, label[previous], "").astype(str)
        rank = pd.factorize(names, sort=True)[0]
        group = np.where(names != "", 12*rank+(dates//100)%100-1, -1)
        if t.sign:
            values = np.where(values == -9, -1, (values*t.sign > 0).astype(int))
        start = 1900 if t.economy != "USA" else 1976 if t.instrument in ("US2Y", "US10Y") else 1970
        sym = SYMBOLS.index(t.instrument) if t.instrument in SYMBOLS else 0
        ints(out, t.target, int(not t.sign), start, sym, len(day))
        # The wire format uses Unix dates and a separate block index from 1900.
        columns(out, day-UNIX, dates//10000, day//270, group, values, ends)


def regimes(out):
    families = {s: f for f, names in FAMILIES.items() for s in names}
    states = pd.read_csv(HERE/"state_clocks.csv.gz").groupby(["state", "symbol", "start"], sort=True)
    ints(out, len(states))
    for (name, sym, year), group in states:
        assert group.date.is_monotonic_increasing
        values = group.value.to_numpy(dtype=np.int8)
        ints(out, STATES.index(name), SYMBOLS.index(sym), year, len(values))
        keep = values >= 0
        usable = values[keep]
        chunk = [usable[i:i+12] for i in range(0, len(usable), 12)]
        rng = generator("Bstate", families[name], str(year), sym)
        panel = np.tile(values, (1001, 1))
        if chunk:
            for row in panel[1:]:
                row[keep] = np.concatenate([chunk[j] for j in rng.permutation(len(chunk))])
        panel.tofile(out)


def exposures(out, metadata):
    menus = pd.read_csv(HERE/"menus.csv").groupby("menu", sort=True)
    ints(out, len(menus))
    for menu, group in menus:
        assert np.array_equal(group.slot, np.arange(len(group)))
        ints(out, menu, len(group), *group.target)
    grid = pd.read_csv(HERE/"grid.csv.gz")
    starts = metadata.discovery_start.str[:4].astype(int).to_numpy()
    initial = np.maximum(starts[grid.signal], np.where(grid.confirm >= 0, starts[grid.confirm], 1900))
    floor = np.maximum(initial, np.where(grid.state.str.startswith("slope_"), 1976, 1900))
    ints(out, len(grid))
    columns(out, grid.first_cell, grid.batch, grid.signal, grid.side, grid.confirm, grid.side2, grid.window,
            grid.state.map(STATES.index), grid.menu, grid["size"], floor)
    sample = pd.read_csv(HERE/"audit_cells.csv")
    ints(out, len(sample), *sample.cell)


def rebuild(work, private):
    phase = work / "research" / "c08" / "phase_changes.csv.gz"
    check(phase)
    assert not private.resolve().is_relative_to(HERE.parents[1])
    private.mkdir(parents=True, exist_ok=False)
    metadata = pd.read_csv(HERE/"signals.csv")
    with (private/"inputs.bin").open("xb") as out:
        ints(out, 20261217, 1000, BLOCKS, STATES.index("above_ma"))
        for window in WINDOWS:
            ints(out, *window)
        release_tapes(out, metadata)
        markets(out, phase)
        regimes(out)
        exposures(out, metadata)
        ints(out, 20261217)
    rng = generator("B")
    weights = rng.multinomial(BLOCKS, np.full(BLOCKS, 1/BLOCKS), size=2000)
    (weights.T-1).astype("<f8").tofile(private/"weights.bin")
    for name, expected in [("inputs.bin", INPUT), ("weights.bin", WEIGHTS)]:
        observed = digest(private / name)
        print(name, observed)
        assert observed == expected, name


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without Python optimization flags")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--private", type=Path, required=True)
    args = parser.parse_args()
    rebuild(args.work, args.private)
