"""Recompute the cross-market and lookback reports from private daily closes.

Usage: python code/check_companions.py WORK [PHASE5]
Only WORK/companion_checks.csv is written. No network or production imports.
Use the published SPX case assignments and Phase 1 ranks as inputs. Check
their memberships, calendar mappings and continuations, without re-ranking
the matches or treating the realised SPX groups as forecasts.
"""
from __future__ import annotations

import argparse
import base64
from bisect import bisect_right
from collections import Counter, defaultdict
from datetime import date
import gzip
import itertools
import json
import math
from pathlib import Path
import re
from statistics import median

import numpy as np
import pandas as pd


MARKETS = ("SPX NDX SOX BKX SPXEW RUT EEM N225 KOSPI TAIEX HSI DAX SX5E DXY "
           "EURUSD AUDUSD AUDJPY GBPUSD USDJPY USDCNH VIX HYG_LQD US2Y US10Y "
           "US2Y10Y BRENT COPPER GOLD_FUT").split()
FX = set("DXY EURUSD AUDUSD AUDJPY GBPUSD USDJPY USDCNH".split())
DIFFERENCES = {"US2Y", "US10Y", "US2Y10Y", "VIX"}
CASES = ("Rebound", "Continue", "Worse")
TENORS = ("SPX", "BASKET", "NDX", "SOX", "HSI", "NKY")
WINDOWS = np.arange(5, 757)
METHODS = ("vol", "shape", "dtw")
TOL = 1e-9


class Audit:
    def __init__(self):
        self.total = Counter()
        self.failed = Counter()
        self.first = {}
        self.notes = {}

    def check(self, test, ok, key="", n=1):
        self.total[test] += n
        if not ok:
            self.failed[test] += 1
            self.first.setdefault(test, str(key)[:140])

    def save(self, work):
        rows = []
        for name, n in self.total.items():
            bad = self.failed[name]
            detail = f"{n:,} {'check' if n == 1 else 'checks'}. " + self.notes.get(name, "")
            if bad:
                detail += f" {bad} failed. First discrepancy at {self.first[name]}."
            rows.append((name, "FAIL" if bad else "PASS", detail.strip()))
        pd.DataFrame(rows, columns=["check", "status", "detail"]).to_csv(
            work / "companion_checks.csv", index=False, lineterminator="\n")
        return bool(rows) and not self.failed


def series(work, asset, cutoff):
    """Read market-date observations available by the current snapshot."""
    if asset == "HYG_LQD":
        # Arithmetic on native dates before any holiday mapping.
        a, b = (series(work, name, cutoff) for name in ("HYG", "LQD"))
        return a.div(b).dropna()
    name = "N225" if asset == "NKY" else asset
    p = next(root / "bars" / (name + ".csv") for root in [work / "core", work / "wide"]
             if (root / "bars" / (name + ".csv")).is_file())
    x = pd.read_csv(p, float_precision="round_trip")
    for col in ("available_utc", "cut_utc"):
        if col in x:
            dt = pd.to_datetime(x[col], utc=True, format="mixed")
            x = x[dt.isna() | dt.le(cutoff)]
    result = x.loc[x.date <= cutoff.date().isoformat()].set_index("date").close.dropna()
    if not (len(result) and result.index.is_unique and result.index.is_monotonic_increasing
            and np.isfinite(result).all()):
        raise ValueError(f"Invalid daily calendar for {name}")
    return result


def book(file):
    text = file.read_text(encoding="utf-8")
    raw = re.search(r'<script [^>]*application/json[^>]*>(.*?)</script>', text, re.S)[1]
    if raw.startswith("gzip:"):
        raw = gzip.decompress(base64.b64decode(raw[5:]))
    data = json.loads(raw)["pages"]
    pages = {file.name + "#" + p["key"]: p for p in data}
    if len(data) != len(pages):
        raise ValueError("Duplicate page key in " + file.name)
    return pages


def close_enough(value, target):
    if target is None:
        return pd.isna(value)
    return math.isclose(float(value), target, rel_tol=0, abs_tol=TOL)


def memberships(phase, spx, clock, steps, audit):
    raw = pd.read_csv(phase / "scenarios.csv", keep_default_na=False)
    origins = book(phase / "scenarios.html")
    masks = {"CORE": raw.core.eq("Keep"), "WIDER": raw.wider.eq("Keep"),
             "BOTH": raw.lens.eq("BOTH"), "DROP": raw.lens.eq("DROP")}
    selected = {}
    for key, mask in masks.items():
        s = raw.loc[mask]
        selected[key] = dict(zip(s.match, s.scenario))
        audit.check("One SPX date per collection", s.match.is_unique, key)
        if key in ("BOTH", "DROP") and max(clock["prior_5"], clock["prior_20"]) >= 0:
            audit.check("No current decline on both spans", s.empty, key)
    dates = pd.read_csv(phase / "companions_dates.csv", keep_default_na=False)
    union = set.union(*(set(group) for group in selected.values()))
    audit.check("SPX date union", dates.match.is_unique and set(dates.match) == union)
    audit.notes["SPX date union"] = f"{len(union)} distinct dates. " + ", ".join(
        f"{key} {len(v)}" for key, v in selected.items()) + "."
    for rec in dates.to_dict("records"):
        day = rec["match"]
        i = spx.index.get_loc(day)
        for key, sample in selected.items():
            ref = rec["spx_figure_" + key.lower()]
            on = day in sample
            ok = rec[key.lower()] == on and (not ref if not on else
                sample[day] == rec["scenario"] and ref in origins and
                day in {line["end"] for line in origins[ref]["lines"][1:]})
            audit.check("SPX labels and source paths", ok, (key, day))
        for tag, step in steps.items():
            audit.check("SPX target sessions", rec["spx_" + tag] == spx.index[i + step], (day, tag))
    return selected, union


def path_check(line, dates, values, i, stop, gap, diff, audit, key):
    start = i
    while start and i - start < 60 and (dates[start] - dates[start-1]).days <= gap:
        start -= 1
    expected = [dates[k].isoformat() for k in (start, i, stop)]
    actual = [line[k] for k in ("start", "end", "through")]
    audit.check("Dated overlays and local anchors", expected == actual and line["zero"] == i-start, key)
    yy = values[start:stop+1] - values[i] if diff else 100 * (values[start:stop+1] / values[i] - 1)
    xx = [(d - dates[i]).days * 12 / 365.2425 for d in dates[start:stop+1]]
    ok = (len(line["y"]) == len(yy) and len(line["x"]) == len(xx)
          and np.allclose(xx, line["x"], atol=5.0001e-6, rtol=0)
          and np.allclose(yy, line["y"], atol=5.0001e-6, rtol=0))
    audit.check("Companion plotted coordinates", ok, key, len(xx))
    return i - start


def comparisons(work, phase, clock, audit):
    cutoff = pd.Timestamp(clock["as_of_utc"])
    spx = series(work, "SPX", cutoff)
    days = [date.fromisoformat(v) for v in spx.index]
    audit.check("Cutoff and latest SPX print", cutoff == pd.Timestamp(
        (work / "core/as_of.txt").read_text().strip()) and spx.index[-1] == clock["spx_close"])
    steps = dict(zip(("1", "3", "5", "10", "20", "final"), (1, 3, 5, 10, 20, int(clock["sessions"]))))
    selected, union = memberships(phase, spx, clock, steps, audit)
    pages = book(phase / "companions.html")
    observed = pd.read_csv(phase / "companions.csv", float_precision="round_trip")
    coverage = pd.read_csv(phase / "companions_coverage.csv").set_index("asset", verify_integrity=True)
    audit.check("Full companion inventory", set(coverage.index) == set(MARKETS)
                and set(observed.asset) == set(MARKETS) and not observed.duplicated(["asset", "match"]).any())
    local_moves = defaultdict(list)
    seen, current_pages = set(), set()
    error = 0.
    for a in MARKETS:
        prices = series(work, a, cutoff)
        dr = [date.fromisoformat(v) for v in prices.index]
        q = prices.to_numpy(float)
        gap = 7 if a in FX else 14
        unit = "pts" if a == "VIX" else "bp" if a in DIFFERENCES else "%"
        current = bisect_right(dr, days[-1]) - 1
        scope = observed[observed.asset.eq(a)]
        audit.check("Every date and market", set(scope.match) == union and scope.unit.eq(unit).all(), a)
        counts = Counter()
        for r in scope.to_dict("records"):
            day = r["match"]
            j = spx.index.get_loc(day)
            groups = [key for key in selected if day in selected[key]]
            audit.check("Date flags and outcome", all(r[key.lower()] == (key in groups) for key in selected)
                        and all(selected[key][day] == r["scenario"] for key in groups), (a, day))
            i = bisect_right(dr, days[j]) - 1
            if i < 0:
                base_status = "before_history"
            elif (days[j] - dr[i]).days > 3:
                base_status = "older_than_3d"
            elif a not in DIFFERENCES and q[i] == 0:
                base_status = "zero_base"
            else:
                base_status = "ok"
            ok = base_status == "ok"
            same = ((r["local_match"] == prices.index[i] and r["lag_days"] == (days[j]-dr[i]).days)
                    if ok else pd.isna(r["local_match"]) and pd.isna(r["lag_days"]))
            audit.check("Three-day local anchor mapping", same and base_status == r["base_status"]
                        and r["current"] == prices.index[current], (a, day))
            counts[base_status] += 1
            counts["earlier"] += int(ok and dr[i] < days[j])
            has_move = False
            for tag, step in steps.items():
                target = days[j + step]
                k = bisect_right(dr, target) - 1
                status = base_status
                if ok:
                    if (target - dr[k]).days > 3:
                        status = "older_than_3d"
                    elif k <= i:
                        status = "no_fresh_close"
                    elif any((dr[b] - dr[b-1]).days > gap for b in range(i+1, k+1)):
                        status = "gap"
                amount = None
                if status == "ok":
                    has_move = True
                    counts["n_" + tag] += 1
                    amount = q[k] - q[i] if a in DIFFERENCES else (q[k] - q[i]) * 100 / abs(q[i])
                    for collection in groups:
                        local_moves[collection, r["scenario"], a, tag].append((day, amount))
                if tag == "final" and ok:
                    counts["terminal_" + status] += 1
                recorded = r["next_" + tag if tag != "final" else tag]
                if amount is not None:
                    error = max(error, abs(recorded-amount))
                valid_date = (r["date_" + tag] == prices.index[k] if status == "ok"
                              else pd.isna(r["date_" + tag]))
                where = (a, day, tag)
                audit.check("Horizon dates, market holidays and breaks",
                            valid_date and r["status_" + tag] == status, where)
                audit.check("Local moves and missing observations", close_enough(recorded, amount), where)
            audit.check("Only measured histories have overlays", pd.notna(r["figure"]) == has_move, (a, day))
            if not has_move:
                continue
            counts["plotted"] += 1
            last = bisect_right(dr, days[j+max(steps.values())]) - 1
            stop = next((b-1 for b in range(i+1, last+1) if (dr[b]-dr[b-1]).days > gap), last)
            ref, slot = r["figure"], int(r["slot"])
            page = pages[ref]
            if ref not in current_pages:
                current_pages.add(ref)
                path_check(page["lines"][0], dr, q, current, current, gap, a in DIFFERENCES, audit, (ref, 0))
            key = (ref, slot)
            line = page["lines"][slot]
            audit.check("Unique local line and correct SPX case",
                        key not in seen and slot > 0 and ref.startswith(f"companions.html#{a}-{r['scenario']}-")
                        and line["start"] == r["start"] and line["through"] == r["through"]
                        and page["clock"] == "Months from local match", key)
            seen.add(key)
            width = path_check(line, dr, q, i, stop, gap, a in DIFFERENCES, audit, key)
            counts["partial"] += int(width < 60)
        target = dict(unit=unit, first=prices.index[0], last=prices.index[current], candidate_dates=len(union),
                      gap_limit_days=gap, mapped=counts["ok"], earlier_close=counts["earlier"],
                      before_history=counts["before_history"], stale_anchor=counts["older_than_3d"],
                      terminal_too_old=counts["terminal_older_than_3d"], terminal_gap=counts["terminal_gap"],
                      plotted=counts["plotted"], shorter_prehistories=counts["partial"])
        target.update({"n_" + tag:counts["n_" + tag] for tag in steps})
        for key, value in target.items():
            audit.check("Per-market coverage and denominators", coverage.at[a, key] == value, (a, key))
    audit.notes["Local moves and missing observations"] = f"Maximum absolute difference {error:.4g}."
    audit.notes["Companion plotted coordinates"] = "Elapsed months and moves rounded to five decimal places."
    all_paths = {(ref, i) for ref, page in pages.items() for i in range(1, len(page["lines"]))}
    audit.check("All local charts accounted for", seen == all_paths and current_pages == set(pages))
    audit.notes["All local charts accounted for"] = f"{len(seen):,} historical lines across {len(pages):,} pages."
    stats = pd.read_csv(phase / "companions_summary.csv", float_precision="round_trip")
    keys = ["collection", "scenario", "asset"]
    audit.check("All summary rows including empty groups",
                set(stats[keys].itertuples(index=False, name=None)) == set(itertools.product(selected, CASES, MARKETS))
                and not stats.duplicated(keys).any())
    for r in stats.to_dict("records"):
        k = tuple(r[x] for x in keys)
        audit.check("Scenario denominator", r["n_spx"] == list(selected[k[0]].values()).count(k[1]), k)
        for tag in steps:
            points = local_moves[k + (tag,)]
            actual = r["median_" + tag]
            expected = median(v for _, v in points) if points else None
            audit.check("Conditional medians and available counts",
                        r["n_" + tag] == len(points) and close_enough(actual, expected), (*k,tag))
        terminal = local_moves[k + ("final",)]
        included = [] if pd.isna(r["terminal_matches"]) else r["terminal_matches"].split()
        audit.check("Terminal composition and range", sorted(included) == sorted(d for d, _ in terminal)
                    and close_enough(r["min_final"], min((v for _, v in terminal), default=None))
                    and close_enough(r["max_final"], max((v for _, v in terminal), default=None)), k)


def tenors(work, phase, clock, audit):
    """Reprice every rank from the actual price tapes, never the episode cache."""
    cutoff = pd.Timestamp(clock["as_of_utc"])
    wide = phase.parent / "phase1" / "wide"
    catalogue = pd.read_csv(wide / "chart_index.csv").set_index("asset").offline_file
    public = pd.read_csv(phase / "tenor_context.csv.gz", float_precision="round_trip")
    key = ["asset", "method", "window"]
    audit.check("Complete lookback grid",
                set(public[key].itertuples(index=False, name=None)) == set(itertools.product(TENORS, METHODS, WINDOWS))
                and not public.duplicated(key).any() and public.n.eq(5).all())
    spans = (5, 10, 20, 60)
    error = 0.
    for asset in TENORS:
        if asset == "BASKET":
            leg = "SPX"
            components = [series(work, s, cutoff) for s in ("SPX", "DXY", "US10Y", "BRENT", "GOLD_FUT", "VIX")]
            spx = components[0]
            calendar = set.intersection(*(set(v.index) for v in components))
            tape = spx.loc[sorted(calendar)]
        else:
            leg = asset
            tape = series(work, asset, cutoff)
        raw = pd.read_parquet(work / "scans" / asset / "matches.parquet")
        actual = tape.to_numpy(float)
        days = tape.index.to_numpy()
        for method in METHODS:
            rows = public[public.asset.eq(asset) & public.method.eq(method)].sort_values("window")
            selection = raw[raw.method.eq(method)].sort_values(["window", "rank"])
            audit.check("Stored ranks for every length",
                        np.array_equal(selection.window, WINDOWS.repeat(5))
                        and np.array_equal(selection["rank"], np.tile(np.arange(1, 6), len(WINDOWS))),
                        (asset, method), len(selection))
            matches = selection.end.to_numpy().reshape(len(WINDOWS), 5)
            positions = tape.index.get_indexer(selection.end).reshape(len(WINDOWS), 5)
            valid = ((positions >= WINDOWS[:, None]).all()
                     and (positions + 60 < len(days)-1 - np.maximum(WINDOWS[:, None], 60)).all()
                     and (np.diff(np.sort(positions), axis=1) >= 60).all())
            audit.check("Lookback dates, spacing and separation", valid and rows.leg.eq(leg).all()
                        and rows.as_of.eq(days[-1]).all()
                        and np.array_equal(rows.current_start, days[-WINDOWS - 1])
                        and np.array_equal(days[positions - WINDOWS[:, None]].ravel(), selection.start)
                        and np.array_equal(rows[[f"end_{i}" for i in range(1, 6)]], matches),
                        (asset, method), len(rows))
            repeats = [len(set(a) & set(b)) for a, b in zip(matches, matches[1:])]
            audit.check("Reused dates across adjacent lengths",
                        pd.isna(rows.shared_with_previous.iat[0])
                        and np.array_equal(rows.shared_with_previous.to_numpy()[1:], repeats),
                        (asset, method), len(rows))
            for h in spans:
                moves = 100 * (actual[positions + h] / actual[positions] - 1)
                middle = np.sort(moves, axis=1)[:, 2]
                discrepancy = np.abs(middle - rows[f"median_{h}_pct"].to_numpy())
                error = max(error, float(discrepancy.max()))
                # First matching rank identifies the date shown for tied returns.
                ranks = np.argmax(np.isclose(moves, middle[:, None], atol=1e-12, rtol=0), axis=1)
                refs = matches[np.arange(len(WINDOWS)), ranks]
                audit.check("Five-match medians and middle endpoint dates",
                            (discrepancy <= TOL).all() and np.array_equal(refs, rows[f"median_{h}_end"]),
                            (asset, method, h), len(middle))
            filename = catalogue.at[asset]
            links = [f"../phase1/wide/{filename}#{asset}/{w}/{method}/0" for w in WINDOWS]
            audit.check("Lookback keys and SPX basket leg",
                        (wide / filename).is_file() and rows.overlay.tolist() == links,
                        (asset, method), len(links))
    audit.notes["Five-match medians and middle endpoint dates"] = (
        f"Repriced from native closes and the six-way date intersection. Maximum absolute difference {error:.4g}."
    )
    keys = set(public.overlay)
    for link in re.findall(r"\]\(([^()]+)\)", (phase / "tenor_context.md").read_text()):
        audit.check("Published lookback links", link in keys if "#" in link else (phase / link).is_file(), link)


def run(work: Path, phase: Path) -> bool:
    work, phase = Path(work), Path(phase)
    tests = Audit()
    for task in (comparisons, tenors):
        try:
            task(work, phase, json.loads((phase / "clock.json").read_text()), tests)
        except Exception as exc:
            # Preserve the independent part and the failure even if an input is absent.
            reason = Path(exc.filename).name if isinstance(exc, OSError) and exc.filename else str(exc)
            tests.check(task.__name__ + " audit completed", False, f"{type(exc).__name__} {reason}")
    return tests.save(work)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("work", type=Path)
    cli.add_argument("phase", type=Path, nargs="?", default=Path(__file__).resolve().parents[1] / "phase5")
    args = cli.parse_args()
    raise SystemExit(0 if run(args.work, args.phase) else 1)
