"""Gap sensitivity for frozen primary 1 ATR / 2R cells. No event reselection or label changes.

A missing interval is >365 calendar days between adjacent D or W observations.
Remove a registered event only if the interval separates the signal and entry,
or its held bracket was still open when entering the gap. Also give a conservative
sensitivity for the full expiry window, even when the bracket had already closed.
"""

import argparse
from pathlib import Path
import json
import pandas as pd
import numpy as np

from technicals import study
from technicals.signals import catalogue, compute


def first_exit(frame, atr, side, hold):
    entry = study.leading(frame.open.to_numpy(float), 1)
    stop, target = entry - side * atr, entry + side * 2 * atr
    offsets = np.full(len(frame), hold, dtype=int)
    for k in range(hold, 0, -1):
        hi, lo = (study.leading(frame[c].to_numpy(float), k) for c in ("high", "low"))
        trigger = (
            (lo <= stop) | (hi >= target) if side > 0 else (hi >= stop) | (lo <= target)
        )
        # Each valid bar includes its open in [low,high]. A gap-through stop
        # or target therefore exits in this same bar. Only exit timing is needed.
        offsets[trigger] = k
    return offsets


def observed(tape, rule, side, fold, hold):
    start, end = tape.stage[fold]
    r = tape.signed[side]["trade"][study.PRIMARY][:, 0]
    events = np.arange(start, max(start, end - hold))
    eligible = (
        (tape.flags[rule][events] == side)
        & (tape.strata[events] >= 0)
        & np.isfinite(r[events])
    )
    return study.separated(study.separated(events[eligible], 5), hold), r


def mean_or_missing(a):
    return float(np.mean(a)) if len(a) else np.nan


def verify(n, mean, ref, split):
    if n != ref[split + "_n"] or not np.isclose(
        mean, ref[split + "_mean"], rtol=1e-7, atol=1e-8, equal_nan=True
    ):
        raise ValueError(
            f"Frozen base mismatch {ref.name}, {split}, n={n}, mean={mean}"
        )


def row(asset, tf, rule, side, split, n, orig, n2, m2, n3, m3, label):
    return dict(
        asset=asset,
        timeframe=tf,
        signal=rule,
        direction=side,
        split=split,
        original_n=n,
        original_mean_r=orig,
        brackets_removed=n - n2,
        adjusted_n=n2,
        adjusted_mean_r=m2,
        delta_mean_r=m2 - orig,
        full_window_removed=n - n3,
        full_window_n=n3,
        full_window_mean_r=m3,
        label=label,
    )


def main(bars_dir, coverage_path, base_path, out):
    out.mkdir(parents=True, exist_ok=True)
    rates = pd.read_csv(base_path)
    keys = ["asset", "timeframe", "signal", "direction"]
    ref = rates.set_index(keys, verify_integrity=True)
    coverage = pd.read_csv(coverage_path)
    cells, gaps = [], []
    checked = 0
    for rec in coverage[(coverage.bar_type == "ohlc") & (coverage.rows > 0)].to_dict(
        "records"
    ):
        sym = rec["asset"]
        for tf, frame in study.read_bars(bars_dir, rec):
            edges = (
                np.flatnonzero(np.diff(frame.index.values) > np.timedelta64(365, "D"))
                + 1
            )
            if not len(edges):
                continue
            tape = study.tape(sym, rec["asset_class"], tf, frame)
            ind, _ = compute(frame, tf)
            hold = 10 if tf == "D" else 6
            until = {
                d: first_exit(frame, ind.atr20.to_numpy(), d, hold) for d in (1, -1)
            }
            ledger = []
            for e in edges:
                before, after = frame.index[e - 1], frame.index[e]
                item = dict(
                    asset=sym,
                    timeframe=tf,
                    before=before.date(),
                    after=after.date(),
                    calendar_days=(after - before).days,
                )
                for fold in ("is", "oos"):
                    for k in (
                        "candidate",
                        "entry_or_open",
                        "deferred_entry",
                        "already_exited",
                    ):
                        item[fold + "_" + k] = 0
                gaps.append(item)
                ledger.append(item)
            for rule, meta in catalogue(tf).items():
                for d in meta["directions"]:
                    side = "long" if d > 0 else "short"
                    lookup = ref.loc[(sym, tf, rule, side)]
                    for fold in ("is", "oos"):
                        ix, r = observed(tape, rule, d, fold, hold)
                        n = len(ix)
                        orig = mean_or_missing(r[ix])
                        verify(n, orig, lookup, fold)
                        checked += 1
                        window = (ix[:, None] < edges) & (edges <= ix[:, None] + hold)
                        if not window.any():
                            continue
                        opened = window & (edges <= ix[:, None] + until[d][ix, None])
                        for j in np.flatnonzero(window.any(axis=0)):
                            ledger[j][fold + "_candidate"] += int(window[:, j].sum())
                            ledger[j][fold + "_entry_or_open"] += int(
                                opened[:, j].sum()
                            )
                            ledger[j][fold + "_deferred_entry"] += int(
                                (ix + 1 == edges[j]).sum()
                            )
                            ledger[j][fold + "_already_exited"] += int(
                                (window[:, j] & ~opened[:, j]).sum()
                            )
                        a = r[ix[~opened.any(axis=1)]]
                        b = r[ix[~window.any(axis=1)]]
                        cells.append(
                            row(
                                sym,
                                tf,
                                rule,
                                side,
                                fold,
                                n,
                                orig,
                                len(a),
                                mean_or_missing(a),
                                len(b),
                                mean_or_missing(b),
                                lookup.label,
                            )
                        )
    g = pd.DataFrame(gaps)
    details = pd.DataFrame(cells)
    pool = []
    # Reweight eligible per-asset means exactly as the frozen pooled estimator.
    affected = details.merge(coverage[["asset", "asset_class"]], on="asset").query(
        "asset != 'TLT'"
    )
    for (group, tf, rule, side, fold), subset in affected.groupby(
        ["asset_class", "timeframe", "signal", "direction", "split"]
    ):
        selected = rates[
            (rates.asset_class == group)
            & (rates.timeframe == tf)
            & (rates.signal == rule)
            & (rates.direction == side)
            & (~rates.asset.str.startswith("@"))
            & (rates[fold + "_n"] > 0)
            & (rates.asset != "TLT")
        ].set_index("asset")
        q = subset.set_index("asset")
        n = int(selected[fold + "_n"].sum())
        m = selected[fold + "_mean"].mean()
        sym = "@" + group
        lookup = ref.loc[(sym, tf, rule, side)]
        verify(n, m, lookup, fold)

        def combine(which):
            counts = selected[fold + "_n"].copy()
            means = selected[fold + "_mean"].copy()
            counts.loc[q.index] = q[which + "_n"]
            means.loc[q.index] = q[which + "_mean_r"]
            return int(counts.sum()), mean_or_missing(means[counts > 0])

        n2, m2 = combine("adjusted")
        n3, m3 = combine("full_window")
        pool.append(row(sym, tf, rule, side, fold, n, m, n2, m2, n3, m3, lookup.label))
    g.to_csv(out / "gap_observability.csv", index=False)
    pd.concat([details, pd.DataFrame(pool)], ignore_index=True).to_csv(
        out / "gap_cell_sensitivity.csv.gz",
        index=False,
        float_format="%.8g",
        compression={"method": "gzip", "mtime": 0},
    )
    affected = details[details.brackets_removed > 0]
    summary = dict(
        threshold_calendar_days_strictly_above=365,
        asset_timeframe_gaps=len(g),
        assets_with_gaps=sorted(g.asset.unique()),
        registered_asset_cell_split_values_checked=checked,
        registered_original_discrepancies=0,
        unique_asset_cells_with_actual_removals=len(affected[keys].drop_duplicates()),
        per_asset_cell_events_removed=details.groupby("split")
        .brackets_removed.sum()
        .astype(int)
        .to_dict(),
        full_window_candidates=details.groupby("split")
        .full_window_removed.sum()
        .astype(int)
        .to_dict(),
        largest_abs_change_in_mean_R=float(details.delta_mean_r.abs().max()),
        new_labels_or_pvalues=False,
    )
    (out / "gap_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for flag in ("bars", "coverage", "base", "out"):
        p.add_argument("--" + flag, type=Path, required=True)
    a = p.parse_args()
    main(a.bars, a.coverage, a.base, a.out)
