"""Offline Phase 5 rollover regression probes, writing only to a private work tree.

This is a formatting and boundary test, never a historical signal test. Use
actual earlier SPX closes for the clock and hold the source-date list fixed.
Drop the three loss-conditioned groups on rising cutoffs. Preceding phases,
source links, and static exhibits are intentionally fixed inputs. No historical
fixture report is valid market commentary or a reconstruction of information
then available. No fixture bars, rankings or returns appear in the audit file.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import traceback

import numpy as np
import pandas as pd


def examples(x, cutoff):
    """Choose actual positive Fridays and December closes by calendar shape."""
    import scenarios
    rising = (x > x.shift(5)) & (x > x.shift(20))
    good = x.index[(x.index < x.index[-1]) & rising]
    chosen = {}
    for t in reversed(good):
        if t.year < x.index[-1].year - 15:
            break
        dec = t.month == 12
        if not dec and (t.weekday() != 4 or "rising Friday" in chosen):
            continue
        asof = cutoff - (x.index[-1] - t)
        q = scenarios.clock(x.loc[:t], asof)
        m, h = q["to_first_month_end"], q["sessions"]
        if dec and not m:
            if h <= 20:
                chosen.setdefault("short January" if h < 20 else "20-session January", (t, asof, q))
            if not t.is_month_end:
                chosen.setdefault("December closes before 31st", (t, asof, q))
        elif not dec and t.weekday() == 4 and 1 <= m <= 18 and h > 20:
            chosen.setdefault("rising Friday", (t, asof, q))
        if len(chosen) == 4:
            break
    return chosen


def inputs(work, phase, root, raw, t, asof):
    """Copy, never mutate, the source fixtures. Only SPX supplies a new clock."""
    w, out = root / "inputs", root / "study" / "phase5"
    out.mkdir(parents=True)
    (w / "core/bars").mkdir(parents=True)
    for name in ("raw", "wide", "history", "history_cftc", "desk_history", "funding"):
        if (work/name).exists():
            (w / name).symlink_to((work / name).resolve(), target_is_directory=True)
    for folder in ("core", "core/bars"):
        for f in (work / folder).iterdir():
            dest = w / folder / f.name
            if dest.exists() or f.name in ("as_of.txt", "SPX.csv"):
                continue
            dest.symlink_to(f.resolve(), target_is_directory=f.is_dir())
    (w / "core/as_of.txt").write_text(asof.isoformat())
    raw.loc[raw.date <= t].to_csv(w / "core/bars/SPX.csv", index=False)
    for j in range(1, 5):
        src = phase.parent / f"phase{j}"
        temp = out.parent / src.name
        temp.mkdir()
        for f in src.iterdir():
            if f.is_file() and (".csv" in f.name or f.suffix == ".json"):
                shutil.copyfile(f, temp/f.name)
    for f in phase.iterdir():
        if f.is_file() and (".csv" in f.name or f.suffix in (".md", ".json")):
            shutil.copyfile(f, out / f.name)
    # A frozen screen or synchronized overnight print may not have existed
    # yet at the probe clock. Exercise the missing-publication branches.
    snapshots = out/"desk_state.csv"
    records = pd.read_csv(snapshots)
    records["available_by_cutoff"] &= pd.to_datetime(
        records.commit_utc, utc=True, format="mixed", errors="coerce").le(asof)
    records.to_csv(snapshots, index=False)
    source = out.parent/"phase1"/"divergence_episodes.csv"
    overnight = pd.read_csv(source)
    overnight["latest"] &= pd.to_datetime(overnight.date).le(t)
    overnight.to_csv(source, index=False)
    return w, out


def probe(work, phase, root, raw, t, cutoff, clock, check):
    import companions
    import diagnostics
    import scenarios
    import seasonal
    import synthesis
    import check_scenarios

    w, out = inputs(work, phase, root, raw, t, cutoff)
    x = raw.set_index("date").close.loc[:t].rename("SPX")
    h, m = clock["sessions"], clock["to_first_month_end"]
    assert not scenarios.selloffs(x)
    check("positive path disables loss-screen sets",
          min(clock["prior_5"], clock["prior_20"]) > 0, f"m={m}, h={h}")
    calendar_tests = check_scenarios.Checks()
    tape = check_scenarios.calendar(w, clock, calendar_tests)
    check("independent exchange calendar", not calendar_tests.errors.get("NYSE session calendar"), f"h={h}")
    # Hold the existing dates fixed. Do not select any new matches.
    old = pd.concat([pd.read_csv(phase/(name+".csv"), keep_default_na=False)
                     for name in ("scenarios", "scenario_exclusions")], ignore_index=True)
    candidates = old.loc[~old.lens.isin(["SHOCK", "BOTH", "DROP"]), :"detail"]
    y, gaps = scenarios.matched(x, candidates.to_dict("records"), clock)
    y["core"] = scenarios.subset(y, scenarios.ANCHORS)
    y["wider"] = scenarios.subset(y, scenarios.ANCHORS+scenarios.EXTRA)
    y, n = scenarios.render(x, y, clock, out)
    sums = scenarios.summaries(y)
    for k, d in [("scenarios", y), ("scenario_summary", sums), ("scenario_exclusions", gaps)]:
        scenarios.table(d, out/(k+".csv"), "%.12g")
    clock.update(core_lenses=scenarios.ANCHORS, additional_lenses=scenarios.EXTRA,
                 rows=len(y), excluded=len(gaps), pages=n)
    (out/"clock.json").write_text(json.dumps(clock))
    def records(table):
        return {(r["lens"],r["rank"]): r for r in table.to_dict("records")}

    expected = {k: (v, None, None) for k,v in records(candidates).items()}
    accepted = records(y)
    try:
        recomputed = check_scenarios.continuations(tape, expected, accepted, records(gaps), calendar_tests)
        stored = json.loads((out/"clock.json").read_text())
        groups = check_scenarios.groups(stored, recomputed, accepted, calendar_tests)
        check_scenarios.summaries(out, recomputed, groups, calendar_tests)
        check_scenarios.charts(out, tape, recomputed, accepted, groups, stored, calendar_tests)
        broken = [name for name, errors in calendar_tests.errors.items() if errors]
        check("all scenario endpoints, groups and plots", not broken,
              ", ".join(broken) if broken else f"{len(recomputed)} histories, h={h}")
    except IndexError as exc:
        check("short-window QA array bounds", False, str(exc))
    seasonal.build(w, out, cutoff)
    diagnostics.build(w, out, cutoff)
    companions.build(w, out, cutoff)
    synthesis.build(w, out, cutoff)
    check("all producer branches complete", True, f"m={m}, h={h}")
    audit(out, clock, check, x)


def audit(out, clock, check, x):
    """Check labels, denominators and horizon boundaries, never price direction."""
    h, m = clock["sessions"], clock["to_first_month_end"]
    text = (out/"synthesis.md").read_text()
    desk = (out/"desk_balance.md").read_text()
    season = (out/"seasonal.md").read_text()
    tables = [l for l in text.splitlines() if l.startswith(("|SPX outcome|", "|What picked the dates|"))]
    check("both synthesis timing tables", len(tables) == 2, str(len(tables)))
    for i, line in enumerate(tables):
        steps = [int(x) for x in re.findall(r"\|\+(\d+)\b", line)]
        check(f"chronological horizon labels, table {i+1}",
              steps == sorted(set(steps)) and steps[-1:] == [h], str(steps))
    check("no implied current selloff", not re.search(
        "losses need not be as large as today|does the bounce hold|toward a continuing decline",
        text+desk, re.I), "both current windows rising")
    check("no unsupported starting position relative to SMA5",
          x.iat[-1] > x.iloc[-5:].mean() or "stay above the short mean" not in text,
          "tested against the actual five-close average")
    for name, doc in [("synthesis",text), ("desk",desk)]:
        lines = [str(i+1) for i, line in enumerate(doc.splitlines())
                 if re.search(r"\b(?:nan|NaT|[+-]?inf)\b", line, re.I)]
        check(f"no missing-value tokens in {name}", not lines,
              "lines "+", ".join(lines) if lines else "clean")
    y = pd.read_csv(out/"scenarios.csv")
    check("loss group disabled in fixture", not y.lens.isin(["BOTH", "DROP", "SHOCK"]).any(),
          "given a positive trailing path")
    if not m:
        check("zero session stub", y.first_end.eq(0).all() and np.allclose(y.final, y.next_month),
              "each continuation starts at the first month-end")
        check("no current-date endpoint in calendar table",
              not any(f"|{clock['first_month_end']}|" in l for l in desk.splitlines() if l.startswith("|")),
              "no sessions remain in the first month")
        check("seasonal lead addresses month boundary",
              not any("rose into" in line for line in season.splitlines()[:4]),
              "no sessions remain in the first month")
        years = pd.read_csv(out/"seasonal_years.csv")
        for asset, market in years.groupby("asset"):
            for label, past in [("all", market), ("both", market[market.both])]:
                if past.empty:
                    continue
                column = past.next_month_pct
                median = f"{column.median():+.2f}%".replace("-", "−")
                target = f"|{clock['through']}|{len(past)}|{sum(column>0)}|{median}|"
                check(f"only next month in {asset} {label} calendar row",
                      any(l.startswith(f"|{asset}|") and target in l for l in desk.splitlines()),
                      f"{sum(past.to_month_end_sessions>0)} historical stubs excluded from these moves")


def run(work: Path, phase: Path) -> bool:
    work, phase = Path(work).resolve(), Path(phase).resolve()
    rows = []
    directory = work / "rollover_synthesis"
    directory.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", str(directory / "mpl"))

    cutoff = pd.Timestamp((work / "core/as_of.txt").read_text().strip())
    raw = pd.read_csv(work/"core/bars/SPX.csv", parse_dates=["date"], float_precision="round_trip")
    chosen = examples(raw.set_index("date").close, cutoff)
    if len(chosen) < 4:
        raise RuntimeError(f"Missing offline fixtures, found {sorted(chosen)}")

    for name, (t, stamp, clock) in chosen.items():
        def check(label, ok, detail):
            rows.append({"check": name+" · "+label, "status": "PASS" if ok else "FAIL",
                         "detail": str(t.date())+" "+detail})

        print(name, str(t.date()), clock["sessions"], flush=True)
        with tempfile.TemporaryDirectory(dir=directory) as folder:
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    probe(work, phase, Path(folder), raw, t, stamp, clock, check)
            except Exception as exc:
                check("producer or fixture failure", False, f"{type(exc).__name__}: {exc}")
                traceback.print_exc()
        pd.DataFrame(rows).to_csv(work/"rollover_synthesis_checks.csv", index=False)
    tests = pd.DataFrame(rows)
    print(tests.status.value_counts().to_dict())
    print(tests.loc[tests.status.ne("PASS")].to_string(index=False))
    return bool(len(tests)) and tests.status.eq("PASS").all()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--phase", type=Path, default=Path(__file__).resolve().parents[1]/"phase5")
    args = parser.parse_args()
    raise SystemExit(0 if run(args.work, args.phase) else 1)
