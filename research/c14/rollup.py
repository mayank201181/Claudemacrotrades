"""Small review tables from the full comparison files. No resampling or model fitting."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from attention.forward import HORIZONS
from research.c13.outcomes import read
from . import conditions, sample

NAMES = ("Meeting or speech", "Policy data", "Seasonal shift", "MA5 turn",
         "Peer turn", "Change into event", "Run-up")


def number(v):
    return "—" if pd.isna(v) else f"{v:+.3f}".replace("-0.000", "+0.000")


def coverage_rows(view, coverage):
    """Break out comparable extremes without dropping empty or direction-free sources."""
    levels = coverage[coverage.band.ne("change") & coverage.h.eq(5) & coverage.test.eq("1")]
    ext = view[view.band.ne("change")]
    for field, header in (("band", "Score"), ("tab", "Source")):
        yield f"| {header} | 5d outcomes | Cells | Comparisons | ≥20 dates | Nothing | Mixed | C / R |"
        yield "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"
        for key, n in levels.groupby(field).all_n.sum().items():
            z = ext[ext[field].eq(key)]
            counts = z.with_read.value_counts()
            assert counts.index.isin(["nothing", "mixed", "continuation", "reversal"]).all()
            yield (f"| {key} | {n:,} | {z.cell.nunique():,} | {len(z):,} | "
                   f"{z.with_dates5.ge(20).sum():,} | {counts.get('nothing', 0):,} | "
                   f"{counts.get('mixed', 0):,} | {counts.get('continuation', 0)} / "
                   f"{counts.get('reversal', 0)} |")
        yield ""


def checks(c13, work, exact):
    """Count repeated dates and rerate against the originally published quartiles."""
    folder = work / ("exact" if exact else "inclusive")
    q = pd.read_csv(folder / "directional.csv", dtype={"test": str})
    original = sample.reference(c13)
    for a in ("with", "without", "all"):
        pinned = []
        for r in q.itertuples():
            if r.band == "change":
                pinned.append(None)
                continue
            values = set()
            for h in HORIZONS:
                base = original.loc[r.cell, h]
                values.add(read(getattr(r, a + "_n" + str(h)), getattr(r, a + "_median" + str(h)),
                                r.direction, base.base_q25, base.base_q75))
            pinned.append(values.pop() if len(values) == 1 else "mixed")
        q[a + "_pinned"] = pinned
    counts = []
    tags = sample.read(work, "tags.csv", "event")
    f, _ = sample.events(c13, work)
    outcomes = sample.read(c13, "mapping.csv", "map").outcome
    leaders = q[q.with_read.isin(["continuation", "reversal"]) | q.with_pinned.isin(["continuation", "reversal"])]
    for r in leaders.itertuples():
        g = f[f.cell == r.cell].copy()
        g["market_year"] = g["map"].map(outcomes) + "|" + g.entry_date.str[:4]
        flags = tags.loc[g.index, conditions.FLAGS].to_numpy()
        membership = conditions.tests(flags, exact=exact)[:, conditions.TESTS.index(r.test)]
        for h in HORIZONS:
            x = g.assign(z=sample.measurements(g, h)[:, 0]).dropna(subset=["z"])
            row = dict(cell=r.cell, test=r.test, h=h, enough_without=r.enough_without,
                       with_read=r.with_read, without_read=r.without_read,
                       all_read=r.all_read, pinned_with=r.with_pinned, pinned_without=r.without_pinned,
                       pinned_all=r.all_pinned, base_n=getattr(r, f"base_n{h}"),
                       base_median=getattr(r, f"base_median{h}"))
            # Compare the same quote and year on both sides, taking medians
            # by date, then within each market-year, then across market-years.
            members = {s: x[x.index.isin(g.index[membership == s])] for s in (1, 0)}
            shared = set(members[1].market_year) & set(members[0].market_year)
            row["shared_market_years"] = len(shared)
            for name, status in (("with", 1), ("without", 0), ("all", None)):
                arm = x if status is None else members[status]
                common = arm[arm.market_year.isin(shared)]
                common_days = common.groupby(["market_year", "entry_date"]).z.median()
                matched = common_days.groupby(level=0).median()
                assert len(arm) == getattr(r, f"{name}_n{h}")
                dates = arm.groupby("entry_date").z
                row.update({name + "_" + k: v for k, v in dict(
                    n=len(arm), median=arm.z.median(), equal_date_median=dates.median().median(),
                    shared_n=len(common), shared_median=matched.median(),
                    dates=dates.ngroups, largest_day=dates.size().max(), years=arm.entry_date.str[:4].nunique(),
                    start=arm.entry_date.min(), end=arm.entry_date.max()).items()})
            counts.append(row)
    if counts:
        pd.DataFrame(counts).to_csv(folder / "episodes.csv", index=False, float_format="%.8g")
    return q[q.enough_without]


def render(c13, work, destination):
    lines = [
        "# How often did the direction change?", "",
        "[Study](study.md) · [Methods and column definitions](README.md)", "",
        "Read each row across comparable directional cells. The **Cells** column counts comparisons with at least 20 "
        "observations in both arms at each horizon. The four return columns show the median of cell medians "
        "at five sessions, in σ, with the signal sign applied. Positive means continuation and negative reversal. "
        "Every cell has the same weight. **Δ** is the median within-cell difference between with and without. "
        "It need not equal the difference of the two displayed medians.", "",
        "**C / R** counts medians outside the daily interquartile range in the same direction at 2, 5 and 10 "
        "sessions. **New C / R** restricts that count to cases where both the unfiltered readings and the "
        "without arm read nothing at all three horizons. These counts reuse dates, correlated markets and "
        "overlapping conditions. Thin cells, missing observations and direction-free cases remain available "
        "in the [full files](https://github.com/mayank201181/Claudemacrotrades/tree/astra/c14-catalyst-data/research/c14/results).", "",
        " / ".join(f"{i} {label}" for i, label in enumerate(NAMES, 1)), "",
    ]
    for mode in ("inclusive", "exact"):
        q = checks(c13, work, mode == "exact")
        summary = pd.read_csv(work / mode / "summary.csv", dtype={"test": str})
        for pop, name in (("extreme", "Score 60–100"), ("change", "Additional changes")):
            lines.extend([f"## {name} · {mode}", "",
                          "| Test | Cells | With | Without | Daily | All readings | Δ | C / R | New C / R |",
                          "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"])
            for r in summary[summary.population.eq(pop)].itertuples():
                label = r.test + (" " + NAMES[int(r.test)-1] if r.test.isdigit() else "")
                values = [r.with_signal_5, r.without_signal_5, r.base_signal_5, r.all_signal_5, r.shift_5]
                lines.append(f"| {label} | {r.both_20:,} | " + " | ".join(map(number, values)) +
                             f" | {r.continuation} / {r.reversal} | {r.new_continuation} / {r.new_reversal} |")
            lines.append("")
            if pop == "extreme":
                ext = q[q.band.ne("change")]
                diffs = sum(ext.with_read.ne(ext.with_pinned))
                lines.extend([f"Using the original C13 daily quartiles changed the three-horizon classification "
                              f"of the with arm in {diffs:,} of {len(ext):,} comparisons. A change between "
                              "nothing and mixed also counts here.", ""])
        cov = pd.read_csv(work / mode / "coverage.csv", dtype={"test": str})
        lines.extend([f"## Which extremes could be compared? · {mode}", "",
                      "The five-day outcomes include every extreme, even if direction or catalyst status is unknown. "
                      "The cell count includes each directional C13 cell with at least one split having 20 or more "
                      "readings in each arm at every horizon. The comparisons column counts those splits. The dates column "
                      "counts how many also have at least 20 distinct five-day starts in the with arm. "
                      "Nothing, mixed and C / R use each cell's matched daily range at all three horizons. "
                      "The two tables describe the same outcomes from different angles.", "",
                      *coverage_rows(q, cov)])
        lines.extend([f"## Five-session counts · {mode}", "",
                      "All outcome records, including direction-free rows and thin samples. "
                      "The same event can contribute to different tests. Excluded includes unobserved "
                      "states and, in exact mode, supersets of the named condition. The unfiltered total "
                      "for each population is the sum of the three counts on a row.", "",
                      "| Test | Extreme with | Without | Excluded | Change with | Without | Excluded |",
                      "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"])
        totals = cov[cov.h.eq(5)].groupby([cov.band.eq("change"), "test"])[
            ["with_n", "without_n", "unknown_n"]].sum()
        for label in conditions.TESTS:
            numbers = [int(v) for group in (False, True) for v in totals.loc[(group, label)]]
            name = label + (" " + NAMES[int(label)-1] if label.isdigit() else "")
            lines.append("| " + name + " | " + " | ".join(f"{n:,}" for n in numbers) + " |")
        lines.append("")
    destination.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("c13", "work", "destination"):
        parser.add_argument(name, type=Path)
    render(**vars(parser.parse_args()))
