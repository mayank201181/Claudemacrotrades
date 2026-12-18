"""Rebuild tables embedded in the three notes from the published data only."""
import argparse
from pathlib import Path

import pandas as pd

from .verify import files

STATES = (
    "VIX <15", "VIX 15–25", "VIX >25", "VIX below median", "VIX ≥ median",
    "G10 FX RV low", "G10 FX RV mid", "G10 FX RV high",
    "US 10y RV low", "US 10y RV mid", "US 10y RV high",
    "US CPI <2%", "US CPI 2–4%", "US CPI >4%",
    "Local CPI <2%", "Local CPI 2–4%", "Local CPI >4%",
    "DXY <200d", "DXY ≥200d", "SPX drawdown >10%", "SPX drawdown ≤10%",
    "2s10s ≥0", "2s10s <0", "Fed hiking", "Fed holding", "Fed cutting")
WINDOW = {"10y": "10y", "5y": "5y", "2y": "2y", "rolling": "Roll"}
METHOD = {"equal": "Equal", "count": "Count", "max": "Max", "fitted": "Fitted",
          "positioning": "Positioning", "technical": "Technical"}
MODES = ("unconditional", "inclusive", "exact")


def tabulate(columns, rows, left=1):
    def render(row):
        if len(row) != len(columns):
            raise ValueError("Unequal length table row")
        return "| " + " | ".join(map(str, row)) + " |"
    return "\n".join([render(columns), render(["---"]*left + ["---:"]*(len(columns)-left)),
                      *[render(r) for r in rows]])


def score(panel):
    if panel.empty:
        return "—"
    return f"{panel.continuation.sum()}/{panel.reversal.sum()} of {panel.cells.sum():,}"


def title(k, info):
    if info.kind == "period":
        return f"{WINDOW[info.family]} {info.label.replace('-', '–')}" + ("†" if info.stub else "")
    return STATES[k-44]


def blocks(data, which):
    rows = []
    for cut, info in data["cuts"].iterrows():
        if info.kind != which or cut < 4:
            continue
        z = data["by_cut"]
        part = z[z.cut.eq(cut)]
        native = part[part.cohort.eq("extreme")]
        methods = part[part.cohort.eq("combined")]
        rows.append([cut, title(cut, info), *[score(native[native["mode"] == m]) for m in MODES],
                     native.qualify.sum(), score(methods)])
    return tabulate(["Cut", "Block" if which == "period" else "State", "Unconditional", "Inclusive", "Exact",
                     "Native flags", "Multi-tab"], rows, 2)


def catalysts(data):
    frame = data["regime_catalysts"]
    frame = frame[frame.cohort.eq("extreme") & frame["mode"].eq("inclusive")]
    rows = []
    for cut, label in enumerate(STATES, 44):
        z = frame[frame.cut.eq(cut)]
        cells = [z[z.condition == str(i)] for i in range(1, 8)]
        rows.append([label, *[f"{int((s.continuation+s.reversal).sum())}/{s.cells.sum():,}"
                              if len(s) else "—" for s in cells]])
    return tabulate(["State", "CB", "Data", "Season", "Turn", "Peer", "Change", "Run-up"], rows)


def signal(r):
    role = {"leg_a": "A", "leg_b": "B", "joint": "Joint", "own": r.metric if r.metric != "1D" else "Moves"}
    return f"{r.series} {r.signal.lower()} {role[r.role]}{'↑' if r.direction == 1 else '↓'} " + (
        "bp" if r.unit == "bp" else "%" if r.unit == "%" else "")


def fmt(v):
    return f"{v:+.3f}".replace("-", "−")


def leads(data, which, comparable):
    x = data["diagnostics"]
    x = x[(x["sample"] == which) & (x.comparable == comparable) & x.cohort.eq("extreme") &
          (x.assessment == "worth a look")].sort_values(["cut", "series", "test"])
    rows = []
    for _, part in x.groupby(["cut", "series", "path_set"], sort=False):
        r = part.iloc[0]
        tests = ", ".join(part.test)
        state = title(r.cut, data["cuts"].loc[r.cut])
        label = r.consistent[0].upper()
        rows.append([state, f"{signal(r).strip()} · {r.band}", tests, label, f"{r.n5}/{r.dates5}",
                     f"{fmt(r.median5)} / {fmt(r.date_median5)}", f"{fmt(r.first_median5)} / {fmt(r.second_median5)}",
                     f"{r.shuffle_pct:g} / {r.shuffle5_pct:g}"])
    return tabulate(["State" if which == "regime" else "Block", "Series · band", "Test", "Read", "n/dates",
                     "5d / by date", "5d halves", "Pct / 5d"], rows, 3)


def rest(data, which):
    """List every other consistent native read individually, grouped by cut."""
    z = data["consistent"]
    z = z[(z["sample"] == which) & z.cohort.eq("extreme") & z.comparable &
          (z.assessment == "chance level")]
    rows = []
    for cut, part in z.sort_values(["cut", "series", "test"]).groupby("cut"):
        row = [title(cut, data["cuts"].loc[cut])]
        for read in ("continuation", "reversal"):
            labels = []
            for r in part[part.consistent == read].itertuples(index=False):
                why = ("D" if not r.dates20 else "") + ("H" if not r.both_halves else "")
                if r.shuffle_pct <= 95:
                    why += "S"
                if not why:
                    raise ValueError("Unexpected chance-level assessment")
                labels.append(f"{r.series} {r.test} ({why})")
            row.append(", ".join(labels) or "—")
        rows.append(row)
    return tabulate(["State" if which == "regime" else "Block", "Continuation", "Reversal"], rows, 3)


def horizons(data, sample):
    x = data["comparisons"]
    x = x[x["sample"].eq(sample) & x.cohort.eq("extreme")]
    rows = []
    for mode in MODES:
        p = x[x["mode"].eq(mode)]
        counts = []
        for h in (2, 5, 10):
            fields = p[f"read{h}"].value_counts()
            counts.append(f"{fields.get('continuation', 0):,}/{fields.get('reversal', 0):,}")
        rows.append([mode.title(), f"{len(p):,}", *counts, int(p.consistent.isin(["continuation", "reversal"]).sum()),
                     int((p.assessment == "worth a look").sum())])
    return tabulate(["Native test", "Eligible", "2d C/R", "5d C/R", "10d C/R", "Consistent", "Flags"], rows)


def methods(data):
    x = data["comparisons"]
    rows = []
    for key, method in METHOD.items():
        panel = x[x.metric.eq(key)]
        row = [method]
        for cohort in ("combined", "pooled_multi"):
            for sample in ("period", "regime"):
                z = panel[panel.cohort.eq(cohort) & panel["sample"].eq(sample)]
                count = z.consistent.isin(["continuation", "reversal"]).sum()
                row.append(f"{count} / {len(z):,}")
        rows.append(row)
    return tabulate(["Method", "By sign mix · blocks", "By sign mix · states",
                     "All mixes · blocks", "All mixes · states"], rows)


def replace(text, label, block):
    start, end = f"<!-- {label} -->", f"<!-- /{label} -->"
    if text.count(start) != 1 or text.count(end) != 1 or text.index(end) < text.index(start):
        raise ValueError(f"Missing or duplicate markers for {label}")
    return text.split(start)[0] + start + "\n" + block + "\n" + end + text.split(end)[1]


def build(root, check=False):
    data = {f: pd.read_csv(root / (f + ".csv"), dtype={"band": str, "condition": str})
            for f in ("cuts", "by_cut", "regime_catalysts", "diagnostics", "consistent")}
    data["cuts"] = data["cuts"].set_index("cut")
    if list(data["cuts"].query("kind == 'regime'").index) != list(range(44, 44+len(STATES))):
        raise ValueError("Check regime ordering")
    columns = ["series", "cut", "metric", "comparable", "sample", "cohort", "mode", "assessment",
               "consistent", "read2", "read5", "read10"]
    parts = [pd.read_csv(p, usecols=columns) for p in files(root, "comparisons", "gz")]
    full = pd.concat(parts, ignore_index=True)
    data["comparisons"] = full[full.comparable & (full["sample"] != "archive")]
    if len(data["comparisons"]) != data["by_cut"].cells.sum():
        raise ValueError("Truncated data")
    for key in ("period", "regime", "combined"):
        path = Path(__file__).with_name("combined.md" if key == "combined" else key + "s.md")
        before = path.read_text(encoding="utf-8")
        if key == "combined":
            after = replace(before, "methods", methods(data))
        else:
            after = replace(before, "blocks", blocks(data, key))
            after = replace(after, "horizons", horizons(data, key))
            after = replace(after, "flags", leads(data, key, True))
            after = replace(after, "thin", leads(data, key, False))
            after = replace(after, "rest", rest(data, key))
            if key == "regime":
                after = replace(after, "catalysts", catalysts(data))
        if check:
            if before != after:
                raise ValueError(f"Stale tables in {path.name}")
        else:
            path.write_text(after, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="results folder in the data checkout")
    parser.add_argument("--check", action="store_true", help="Only verify embedded numbers")
    build(**vars(parser.parse_args()))
