"""Post-scan checks on three Scanner samples. Requires the completed Scanner grid."""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from attention.forward import HORIZONS
from research.c13.model import external
from research.c13.outcomes import Outcomes, day_num, iso, read
from research.c14 import conditions, prices, sample

from . import analysis, diagnostics, h4, hybrid_checks as audit, prepare
from .shuffle import DRAWS

# Scanner's Equity, APAC eq and EM eq groups. Keep VIX separate.
EQUITY = {"SPX", "NDX", "RUT", "SOX", "SX5E", "DAX", "N225", "KOSPI", "TAIEX",
          "HSI", "HSCEI", "CSI300", "NIFTY", "ASX200", "STI", "IBOV", "MEXBOL", "JSE ALSI"}
FOCUS = {
    12930: (64, ("i6", "i6+7", "i2+6", "i2+7")),
    12911: (46, ("i3+",)),
    13018: (1, ("i1", "i1+6")),
}


def populations(root, labels, cuts):
    """Keep the older C14 entrants as a separate sensitivity, including their original tags."""
    catalog = sample.reference(root / "c13").xs(2, level="h")
    fields = catalog[list(audit.GROUP)]
    groups = {key: catalog.loc[fields.eq(fields.loc[key]).all(axis=1) & catalog.band.ne("<60"), "band"]
              for key in FOCUS}
    keys = pd.concat(groups.values()).index
    events = pd.concat(g[g.cell.isin(keys)] for g in pd.read_csv(
        root / "c13/events.csv", index_col="event", chunksize=100000)).sort_values("entry_date", kind="stable")
    tags = pd.read_csv(root / "c14/tags.csv.gz", index_col="event",
                       usecols=["event", "known_date", *conditions.FLAGS])
    events = events.join(tags, validate="1:1")
    maps = sample.read(root / "c13", "mapping.csv", "map")
    events["asset"] = events["map"].map(maps.outcome)
    events["symbol"] = events["map"].map(maps.id)
    events["side"] = events.cell.map(catalog.direction)
    events["contract"] = pd.read_csv(root / "scratch/contract_index.csv", index_col="event").contract
    events["day"] = sample.days(events.entry_date)
    for family in ("drawdown", "vix"):
        events[family] = events.known_date.map(labels[family])
    events["pooled"] = cuts.at[1, "label"]
    for h in HORIZONS:
        events[f"recorded{h}"] = events[f"r{h}"] / (events.sd60 * np.sqrt(h))
    if (not events.entry_date.equals(events.known_date) or not events.entry_date.equals(events.obs_date)
            or events[["contract", "side", "asset", *conditions.FLAGS]].isna().any().any()):
        raise ValueError("Incomplete Scanner mapping or unexpected clock")
    return events, groups


def cohorts(events, cuts):
    for key, (cut, tests) in FOCUS.items():
        family, state = cuts.loc[cut, ["family", "label"]]
        parent = events[(events.cell == key) & events[family].eq(state) & (events.entry_date >= str(prepare.FIRST))]
        for test in tests:
            yield (key, cut, test), parent, audit.choose(parent, test)[0]


def eligibility(frame, test):
    """Upper bounds from historical positives. A proxy cannot supply a price-dependent tag."""
    signals = frame[conditions.FLAGS].copy()
    price = ["c3", "c4", "c5", "c7"]
    signals.loc[frame.symbol.isin(["WTI", "HenryHub", "CSI300"]), price] = -1
    possible = audit.choose(signals, test)[0].index
    signals[price] = -1
    calendar = audit.choose(signals, test)[0].index
    return pd.DataFrame(dict(proxy_ok=frame.index.isin(possible), calendar_change_only=frame.index.isin(calendar)),
                        index=frame.index)


def schedule(frame, dates):
    """Validate against the pinned as-of calendar. Compare dates to actual native closes."""
    from research.c14 import calendar_events
    calendar = calendar_events.load()
    result = frame.join(dates, validate="1:1")
    for row in result.itertuples():
        dated = calendar_events.events_for({"id": row.symbol}, calendar, row.known_date, after=row.entry_date)
        for num, name in enumerate(("meeting", "data"), 1):
            archived = getattr(row, f"c{num}")
            event = dated[name]
            expectation = (getattr(row, name + "_date"), getattr(row, name + "_name"))
            status = -1 if event is None else int(bool(event))
            if status != archived or (status == 1 and event != expectation):
                raise ValueError("Mismatched C14 date")
    return result


def paths(frame, tapes):
    rows = []
    for row in frame.itertuples():
        tape = tapes.single(row.asset)
        result = audit.path(tape, row)
        i = tape.days.searchsorted(day_num(row.entry_date))
        result.update(exit5=iso(tape.days[i+5]), next_exit10=iso(tape.days[i+11]))
        rows.append(result)
    return frame.join(pd.DataFrame(rows, index=frame.index))


def exposure(rows, test):
    """Date-only timing. A same-date announcement may follow the local close."""
    rows = rows.join(eligibility(rows, test))
    upcoming = rows.meeting_date.fillna("9999-12-31")
    data = rows.data_date.fillna("9999-12-31")
    if test in ("i2+6", "i2+7"):
        upcoming = data
    elif test not in ("i1", "i1+6"):
        upcoming = upcoming.where(upcoming <= data, data)
    if not ((upcoming > rows.entry_date) & (upcoming < "9999-12-31")).all():
        raise ValueError("Missing post-entry calendar item")
    rows["scheduled"] = upcoming
    rows["by5"] = upcoming <= rows.exit5
    rows["by_next_close"] = upcoming <= rows.next_date
    rows["dgs2"] = rows.symbol.isin(["UST2Y", "US 2s10s"])
    rows["equity"] = rows.symbol.isin(EQUITY)
    rows["episode"] = h4.episodes(rows.entry_date, rows.exit10)
    return rows


def classification(s, h, side, bounds):
    if s[f"dates{h}"] < 10:
        return "thin"
    return read(s[f"n{h}"], s[f"median{h}"], side, *bounds)


def timing(cal, parent, rows, cut, legacy=None):
    daily, state, _ = cal.reference(parent, cut)
    reference = np.nanpercentile(daily, [25, 50, 75], axis=0)
    side, = rows.side.unique()
    keys = pd.MultiIndex.from_frame(rows[["contract", "day"]])
    ids = cal.index.get_indexer(keys)
    if min(ids) < 0 or rows.r10.isna().any():
        raise ValueError("Missing market-year or maturity")
    sims = cal.simulate(rows, cal.draws[ids])
    for name in ("recorded", "next", "residual"):
        day = "entry_date" if name == "recorded" else "next_date"
        s = h4.stats(rows, name, day)
        values = rows[name + "5"]
        ordered = rows.sort_values(day, kind="stable")
        end = "next_exit10" if name == "next" else "exit10"
        episodes = h4.episodes(ordered[day], ordered[end])
        s.update(second_start=ordered[day].iloc[len(rows)//2], episodes=episodes.nunique(),
                 episode_median5=values.groupby(episodes).median().median(),
                 proxy_ok_n=int(rows.proxy_ok.sum()), calendar_change_only_n=int(rows.calendar_change_only.sum()),
                 by_next_close_n=int(rows.by_next_close.sum()), best5=values.max())
        for field, mask in (("by5", rows.by5), ("later", ~rows.by5),
                            ("since2016", rows.entry_date >= "2016"), ("ex_vix", rows.symbol != "VIX"),
                            ("equity", rows.equity), ("ex_equity", ~rows.equity), ("ex_dgs2", ~rows.dgs2),
                            ("after_next", ~rows.by_next_close),
                            ("slopes", rows.symbol.isin(["US 2s10s", "US 5s30s"])),
                            ("outrights", rows.symbol.isin(["UST2Y", "UST5Y", "UST10Y", "UST30Y"]))):
            s[field+"_n"] = int(mask.sum())
            s[field+"_median5"] = values[mask].median() if mask.any() else np.nan
        if name != "residual":
            obs = np.array([s[f"median{h}"] for h in HORIZONS])
            s.update(diagnostics.shuffled(sims, obs, reference))
            s["shuffle_pct"] = 100 * s["beats"] / DRAWS
            s["shuffle5_pct"] = 100 * s["beats5"] / DRAWS
            for j, h in enumerate(HORIZONS):
                s[f"read{h}"] = classification(s, h, side, reference[[0, 2], j])
                s[f"edge{h}"] = reference[0 if side == 1 else 2, j]
                if state is not None:
                    s[f"state_read{h}"] = classification(s, h, side, np.nanpercentile(state[:, j], [25, 75]))
                if legacy is not None:
                    s[f"old_read{h}"] = classification(s, h, side, legacy.loc[h, ["q25", "q75"]])
        yield dict(entry=name, **s)


def restore(root, events, test, old, current):
    """Cross C14 and C15 daily thresholds with both versions of the event window."""
    both = audit.choose(events[events.cell == 13018], test)[0]
    scan = pd.read_csv(root / "c14/inclusive/directional.csv", dtype={"test": str})
    actual = scan[(scan.cell == 13018) & scan.test.eq(test[1:])].iloc[0]
    s = h4.stats(both, "recorded")
    for h in HORIZONS:
        n, med = s[f"n{h}"], s[f"median{h}"]
        np.testing.assert_allclose([n, med, s[f"dates{h}"]], [actual[f"with_{k}{h}"] for k in ("n", "median", "dates")])
        s[f"old_read{h}"] = classification(s, h, 1, old.loc[h, ["q25", "q75"]])
        s[f"read{h}"] = classification(s, h, 1, [current[f"base_q25_h{h}"], current[f"base_q75_h{h}"]])
        s[f"old_edge{h}"] = old.at[h, "q25"]
    return dict(entry="full_C14", **s)


def build(root):
    root = external(root)
    labels, cuts = prepare.labels(root), prepare.cuts()
    events, groups = populations(root, labels, cuts)
    window = events[events.entry_date >= str(prepare.FIRST)]
    samples = list(cohorts(events, cuts))
    keys = pd.concat([s for _, _, s in samples]).index.unique()
    dates = pd.read_csv(root / "c14/schedule.csv.gz", index_col="event",
                        usecols=["event", "meeting_date", "meeting_name", "data_date", "data_name"])
    # Validate the earlier FOMC calendar as well, but leave those entries
    # out of the 2005-onwards execution check.
    legacy_keys = events.index[events.cell.eq(13018) & events.c1.eq(1)]
    checked = schedule(events.loc[keys.union(legacy_keys, sort=False)], dates)
    table = paths(checked.loc[keys], Outcomes(prices.load(root / "tapes")))
    cal = diagnostics.Calendar(root, labels)
    legacy = pd.read_csv(root / "c14/baseline.csv.gz").query("cell == 13018").set_index("h")
    diagnostics_table = pd.read_csv(root / "results/diagnostics.csv").set_index(analysis.ID)
    cases, variants, neighbors = [], [], []
    for (key, cut, test), parent, selected in samples:
        family = cuts.at[cut, "family"]
        for record in audit.adjacent(root, window, groups[key], family, "scanner", test[1:]):
            if record["test"] != "all" or test == FOCUS[key][1][0]:
                neighbors.append(record)
        rows = exposure(table.loc[selected.index], test)
        featured = diagnostics_table.loc[(key, cut, test)]
        stats = list(timing(cal, parent, rows, cuts.loc[cut], legacy if key == 13018 else None))
        for field in ("beats", "beats5", *(f"median{h}" for h in HORIZONS)):
            np.testing.assert_allclose(stats[0][field], featured[field])
        if key == 13018:
            stats.append(restore(root, events, test, legacy, featured))
        variants.extend(dict(series=key, cut=cut, test=test, **s) for s in stats)
        keep = ["symbol", "asset", "known_date", "entry_date", "next_date", "exit5", "exit10", "episode",
                *conditions.FLAGS, "meeting_date", "meeting_name", "data_date", "data_name", "scheduled", "by5",
                "by_next_close", "proxy_ok", "calendar_change_only", "equity", "dgs2"]
        keep += [k + str(h) for k in ("recorded", "next", "residual") for h in HORIZONS]
        cases.append(rows[keep].assign(series=key, cut=cut, test=test))
    out = root / "results/scanner_checks"
    out.mkdir(exist_ok=True)
    analysis.save(pd.concat(cases).rename_axis("event").reset_index(), out / "cases.csv")
    analysis.save(pd.DataFrame(variants), out / "timing.csv")
    analysis.save(pd.DataFrame(neighbors), out / "neighbors.csv")
    print(pd.DataFrame(variants)[["series", "test", "entry", "median5", "dates5", "episodes", "shuffle_pct"]])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    build(**vars(parser.parse_args()))
