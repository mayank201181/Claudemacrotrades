"""Reading changes *before* checking the calendar, including quiet-score CFTC.

The C13 archive supplies the native winners. Also replay all CFTC participant
groups on their own 10-session clocks. Keep the first reading, even if it
lacks an upcoming event. Never choose between simultaneous opposing flows by
their subsequent returns. Only derived labels and outcomes leave scratch.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import date, datetime, time
from math import isfinite
from pathlib import Path
from statistics import stdev

import pandas as pd

from attention.score import _score_slots
from cftc_live.build import GROUPS, MARKETS, WIN, week, week_ago
from cftc_live.schedule import NY, expected_report
from research.c13 import cftc
from research.c13.aggregate import IDENTITY
from research.c13.model import external
from research.c13.outcomes import Event, Outcomes, day_num, iso
from .changes_weekly import NATIVE, SOURCES, alerts
from .prices import load

N = WIN["3y"]
FIRST_CELL = 100001
FIRST_EVENT = 1000001


def net_change(values, last_delta, week_delta):
    """Mirror the C14 desk detector on a complete latest-per-week prefix.

    The most recent report can be a second print that week. Both the
    previous-report and nearest-week net can differ from the chart. The
    current change never enters its own same-horizon SD denominator.
    """
    if len(values) != N or any(v is None or not isfinite(v) for v in values):
        raise ValueError("Expected a complete three-year CFTC window")
    net, prior = values[-1], values[:-1]
    for move in (last_delta, week_delta):
        if move is not None and isfinite(move) and net * (net - move) < 0:
            return "net_flip", "FLIP", 1 if net > 0 else -1
    largest, weeks = 0., None
    for lag in (1, 2, 3):
        move = week_delta if lag == 1 else net - prior[-lag]
        if move is None or not isfinite(move):
            continue
        sd = stdev(b - a for a, b in zip(prior, prior[lag:]))
        if sd and abs(move / sd) > abs(largest):
            largest, weeks = move / sd, lag
    if abs(largest) >= 2:
        positive = largest > 0
        return f"net_{weeks}w", "SURGE" if positive else "DROP", 1 if positive else -1
    return None


@dataclass(frozen=True)
class Reading:
    contract: str
    group: str
    obs: str
    release: str
    available: str
    kind: str = ""
    signal: str = ""
    direction: int = 0
    score: float | None = None


def readings(contract, asset, dataset, history, as_of, source):
    """Yield each report only when public, without persisting its inputs."""
    dates, weeks = history["d"], {}
    groups = sorted(GROUPS.keys() & history.keys())
    for i, day in enumerate(dates):
        weeks[week(day)] = i
        if len(weeks) < N or week(day) - N + 1 not in weeks:
            continue
        latest = list(weeks.values())[-N:]
        if week(dates[latest[0]]) != week(day) - N + 1:
            continue
        release = cftc.release_date(day, dataset)
        if not release or release.isoformat() > as_of:
            continue
        expected, _ = expected_report(datetime.combine(release, time(15, 30), NY))
        if not expected or day < expected:
            continue  # Match C13's delayed-report / holiday handling.
        available = cftc._available(release, cftc._TARGETS[contract], asset, source)
        w = week_ago(dates[:i+1])
        for group in groups:
            raw = history[group]
            values = [raw[j] for j in latest]
            if None in values:
                continue
            net = values[-1]
            last = net - raw[i-1] if raw[i-1] is not None else None
            delta = (net - raw[w] if w is not None and raw[w] is not None
                     and week(day) - week(dates[w]) == 1 else None)
            change = net_change(values, last, delta)
            fields = contract, group, day, release.isoformat(), available
            if not change:
                yield Reading(*fields)
                continue
            # The C11 score uses 1w and 4w changes even for a new 2w/3w event.
            # A decile transition changes the original label but not that score.
            score = _score_slots(net, values[:-1], tab="cftc", item_id=contract, label=contract,
                                 obs=date.fromisoformat(day), cutoff=release, stale=False,
                                 lags=(1, 4), deltas=(delta, net - values[-5]))["score"]
            yield Reading(*fields, *change, score)


def spaced(rows, tape):
    """Freeze the extra sample before measuring paths, by participant series."""
    last = {}
    for row in rows:
        if not row.kind:
            continue
        start = day_num(row.available)
        pos = int(tape.days.searchsorted(start))
        if pos == len(tape.days) or tape.days[pos] - start > 7:
            continue
        key = row.contract, row.group
        if pos - last.get(key, -10) >= 10:
            last[key] = pos
            yield row, pos


def cot(ctx, cases, mapping):
    """Return CFTC overlay and additional CFTC changes not counted as extremes."""
    history = cftc.histories(ctx)
    maps = mapping[mapping.tab == "cftc"].set_index("id", verify_integrity=True)
    native = {(r.id, r.metric, r.obs_date): r for r in cases.itertuples(index=False)}
    if len(native) != len(cases):
        raise ValueError("Repeated native CFTC observation")
    outcomes = Outcomes(ctx)
    additions, overlay, ids = [], [], {}
    for key, _, code, asset, _, dataset, _ in MARKETS:
        target = cftc._TARGETS[key]
        m = maps.loc[key]
        if m.outcome != target or m.unit != "%":
            raise ValueError("Unexpected CFTC outcome")
        rows = list(readings(key, asset, dataset, history[code], ctx.as_of, m.source))
        covered = set()
        for row in rows:
            observed = native.get((key, row.group, row.obs))
            if observed:
                if row.kind and observed.score != row.score:
                    raise ValueError("CFTC score differs from C13")
                covered.add(observed.event)
                overlay.append((observed.event, row.kind, row.release))
        # A shorter chart can identify the immutable event clock even when
        # public data no longer suffice to reconstruct the position change.
        for case in cases[(cases.id == key) & ~cases.event.isin(covered)].itertuples():
            overlay.append((case.event, "unknown", cftc.release_date(case.obs_date, dataset).isoformat()))
        if target not in ctx.prices:
            ctx.missing.add(f"CFTC outcome {target}")
            continue
        tape = outcomes.single(target)
        for row, pos in spaced(rows, tape):
            observed = native.get((key, row.group, row.obs))
            if observed and observed.score >= 60:
                continue  # This reading already enters via the C13 extreme.
            identity = ("cftc", row.group, row.signal, row.direction, "own", "%", "change")
            stamp = iso(tape.days[pos])
            event = Event(identity, m.instrument, key, row.obs, stamp, "", row.score, target, None, None, pos)
            result = outcomes.measure(event)
            if not result:
                continue
            sd, values = result
            record = dict(event=FIRST_EVENT + len(additions), cell=ids.setdefault(identity, FIRST_CELL + len(ids)),
                          map=m["map"], obs_date=row.obs, entry_date=stamp, bar_utc="", score=row.score,
                          sd60=sd, release_date=row.release, change_kind=row.kind, **dict(zip(IDENTITY, identity)))
            for h, (ret, _, mfe, _, mae, _) in values.items():
                record.update({f"r{h}": ret, f"mfe{h}": mfe, f"mae{h}": mae})
            additions.append(record)
    return pd.DataFrame(overlay, columns=["event", "change_kind", "release_date"]), pd.DataFrame(additions)


def other(cases, weekly):
    """Use the published label, plus C11 weekly changes hidden by other labels."""
    native = cases.signal.isin(NATIVE)
    # Hybrid has no weekly field, by construction. Its published classification
    # is exhaustive. For other rows an unrecovered field is unknown, not absent.
    known = native | cases.tab.eq("hybrid") | cases.event.isin(weekly.index)
    rows = cases[["event"]].copy()
    rows["change_kind"] = "unknown"
    rows.loc[known, "change_kind"] = ""
    rows.loc[rows.event.isin(weekly[weekly == 1].index), "change_kind"] = "weekly"
    rows.loc[native, "change_kind"] = cases.loc[native, "signal"].str.lower()
    rows["release_date"] = ""
    scanner = (cases.tab == "scanner") & (cases.metric == "CFTC")
    # Identical publication dates after the report-specific start gates, which
    # C13 already applied when retaining these scanner observations.
    rows.loc[scanner, "release_date"] = cases.loc[scanner, "obs_date"].map(
        lambda d: cftc.release_date(d, "disagg").isoformat())
    return rows


def build(c13, work, out):
    work, out = external(work), external(out)
    ctx = load(work)
    cases = alerts(c13)
    if cases.event.max() >= FIRST_EVENT or cases.cell.max() >= FIRST_CELL:
        raise ValueError("New CFTC IDs overlap archive")
    mapping = pd.read_csv(c13 / "mapping.csv", keep_default_na=False)
    is_cot = cases.tab.eq("cftc")
    overlay, additions = cot(ctx, cases[is_cot], mapping)
    weekly = pd.concat([pd.read_csv(work / "weekly" / f"{name}.csv", index_col="event").big
                        for name in SOURCES], verify_integrity=True)
    targets = cases[~is_cot & ~cases.tab.eq("hybrid") & ~cases.signal.isin(NATIVE)]
    if not weekly.isin([0, 1]).all() or not weekly.index.isin(targets.event).all():
        raise ValueError("Unexpected weekly flag or alert")
    overlay = pd.concat([overlay, other(cases[~is_cot], weekly)]).sort_values("event")
    if (not overlay.event.is_unique or
            not overlay.event.reset_index(drop=True).equals(cases.event.sort_values(ignore_index=True))):
        raise ValueError("Bad overlay join")
    out.mkdir(parents=True, exist_ok=True)
    overlay.to_csv(out / "changes_overlay.csv", index=False)
    additions.to_csv(out / "changes.csv", index=False, float_format="%.9g")
    print("Known changes and negatives by tab:",
          cases.assign(covered=cases.event.isin(overlay.event[overlay.change_kind != "unknown"]))
          .groupby("tab").covered.agg(["sum", "size"]))
    print("Additional CFTC readings:", additions.change_kind.value_counts())
    if ctx.missing:
        print("Sources wanted:", sorted(ctx.missing))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("c13", "work", "out"):
        p.add_argument("--" + arg, type=Path, required=True)
    args = p.parse_args()
    build(args.c13, args.work, args.out)
