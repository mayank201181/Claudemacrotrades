"""Independent all-length checks. Run with a private work directory and phase1.

This script imports no atlas code. A chronological dynamic program evaluates
each sampled length in isolation. A second pass checks every retained endpoint
and every public numeric continuation. No levels are written to the report.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re

import numpy as np
import pandas as pd
from numba import njit


SEED = 20261215
BUCKETS = ("vol", "shape", "dtw")
HORIZONS = (5, 10, 20, 60)
BASKET = ("SPX", "DXY", "US10Y", "BRENT", "GOLD", "VIX")
ALIASES = {"NKY": "N225", "GOLD": "GOLD_FUT"}
LIMITED = {"USIG", "USHY", "BAA10Y", "BAA20Y", "BAA_AAA"}
ROOT = Path(__file__).resolve().parents[1] / "phase1"


class Checks:
    def __init__(self):
        self.failed = defaultdict(list)
        self.messages = {}
        self.n = defaultdict(int)

    def test(self, name, result, case="", detail=None):
        self.n[name] += 1
        if detail is not None:
            self.messages[name] = detail
        if not result:
            self.failed[name].append(str(case))

    def write(self, filename):
        rows = []
        for name, n in self.n.items():
            failures = self.failed.get(name, [])
            note = self.messages.get(name, f"{n:,} checks")
            if failures:
                note += f". {len(failures)} failures. " + ", ".join(failures[:8])
            rows.append(dict(check=name, status="FAIL" if failures else "PASS", detail=note))
        data = pd.DataFrame(rows)
        data.to_csv(filename, index=False)
        print(data.to_string(index=False), flush=True)
        return not self.failed


def close(a, b, tol=1e-9):
    return np.allclose(a, b, equal_nan=True, rtol=tol, atol=tol)


def previous_run(dates):
    gaps = np.zeros(len(dates), dtype=bool)
    gaps[1:] = np.diff(dates.to_numpy(dtype="datetime64[D]")).astype(int) > 14
    return np.maximum.accumulate(np.arange(len(dates)) * gaps)


def risk(x, rates, start):
    change = np.diff(x, axis=0)
    for leg in np.flatnonzero(~rates):
        change[:, leg] *= 100 / abs(x[:-1, leg])
    v = np.full(x.shape, np.nan)
    if len(x) > 60:
        blocks = np.lib.stride_tricks.sliding_window_view(change, 60, axis=0)
        centered = blocks - blocks.mean(axis=2, keepdims=True)
        v[60:] = np.sqrt((centered ** 2).sum(axis=2) / 59)
    v[(np.arange(len(x)) - start) < 60] = np.nan
    v[v <= 1e-12] = np.nan
    return v


def most_recent_turn(x, length, sigma, rate):
    last = len(x) - 1
    # Walk forward, retaining the latest already confirmed extreme.
    found = (None, None)
    for j in range(max(last-504, last-length+60), last-9):
        if not np.isfinite(sigma[j]):
            continue
        step = sigma[j] * (1 if rate else abs(x[j])/100)
        left = x[j-10:j]
        right = x[j+1:j+11]
        if x[j] <= min(left.min(), right.min()) and min(left.max(), right.max()) - x[j] >= 3 * step:
            found = (last-j, "low")
        if x[j] >= max(left.max(), right.max()) and x[j] - max(left.min(), right.min()) >= 3 * step:
            found = (last-j, "high")
    return found


def support_limits(x, start, v, ceiling):
    # For each endpoint determine the longest eligible length and the
    # shortest length with variation in EVERY leg. A histogram yields all
    # eligibility counts without needing to consult a distance or a return.
    n = len(x)
    t = n-1
    j = np.arange(n)
    allowed = ((j >= start + 60) & ((j+60) < t-60)
               & (start[np.minimum(j+60, t)] == start)
               & np.isfinite(v).all(axis=1))
    longest = np.where(allowed, np.minimum(j-start, t-j-61), -1)
    longest = np.minimum(longest, min(ceiling, t-start[-1]))
    minimum = np.ones(n, dtype=int)
    for col in x.T:
        # The latest actual price change must lie inside the window.
        # Floating cancellation between equal slopes can leave residuals
        # of order 1e-13 bp. These do not constitute price variation.
        changed = np.r_[False, abs(np.diff(col)) > 1e-11]
        minimum = np.maximum(minimum, j - np.maximum.accumulate(j * changed) + 1)
    minimum = np.maximum(minimum, minimum[-1])
    return longest, minimum


def count_support(lengths, sizes, minimum):
    def counts(floor):
        keep = lengths >= floor
        delta = np.bincount(floor[keep], minlength=int(sizes[-1])+2)
        delta -= np.bincount(lengths[keep]+1, minlength=int(sizes[-1])+2)
        return np.cumsum(delta)[sizes]
    return counts(np.ones_like(minimum)), counts(minimum)


@njit
def independent_cost(x, rates, v, indices, w):
    """Chronological single-width implementation. No reversed prefix state."""
    n, dim = x.shape
    m = w + 1
    origin = np.empty((m, dim))
    trial = np.empty_like(origin)
    for k in range(dim):
        for j in range(m):
            origin[j, k] = (x[n-m+j, k] - x[-1, k]) / v[-1, k]
            if not rates[k]:
                origin[j, k] = origin[j, k] * 100 / abs(x[-1, k])
    out = np.empty((len(indices), 3))
    band = max(1, min(5, w // 10))
    state = np.empty((2, m+2))
    for seq in range(len(indices)):
        z = indices[seq]
        rms = 0.
        corr = 0.
        for k in range(dim):
            a, b = 0., 0.
            for j in range(m):
                r = (x[z-w+j, k] - x[z, k]) / v[z, k]
                if not rates[k]:
                    r = 100 * r / abs(x[z, k])
                trial[j, k] = r
                a += r
                b += origin[j, k]
                rms += (origin[j, k] - r) ** 2
            u, p, q = 0., 0., 0.
            for j in range(m):
                left = trial[j, k] - a / m
                right = origin[j, k] - b / m
                u += left * right
                p += left * left
                q += right * right
            if min(p, q) <= 1.e-14:
                corr = np.nan
            else:
                corr += min(1., max(-1., u / np.sqrt(p*q)))
        out[seq, 0] = np.sqrt(rms / (dim*m))
        out[seq, 1] = 1 - corr / dim
        # Dynamic program including both extremities of the chronological path.
        # Start from a sentinel column and a sentinel row.
        state[0, :] = np.inf
        state[0, 0] = 0.
        for i in range(1, m+1):
            current = i % 2
            old = 1-current
            left = max(i-band, 1)
            right = min(i+band, m)
            state[current, left-1] = np.inf
            state[current, right+1] = np.inf
            for j in range(left, right+1):
                cost = 0.
                for k in range(dim):
                    cost += (trial[i-1, k] - origin[j-1, k])**2
                prev = min(state[old, j-1], state[old, j], state[current, j-1])
                state[current, j] = prev + cost
        out[seq, 2] = np.sqrt(state[m % 2, m] / (m*dim))
    return out


def windows_to_check(cov):
    rng = np.random.default_rng(SEED)
    selected = defaultdict(set)
    usable = cov[cov.matches > 0]
    for a in rng.choice(usable.index, size=min(36, len(usable)), replace=False):
        selected[a].add(int(rng.integers(5, int(cov.at[a, "max_width"])+1)))
    for a, widths in {
        "SPX": [5, 756], "BASKET": [6, 47, 250, 756], "DJI": [756],
        "ETF1306": [213], "WTI": [10, 366], "NATGAS": [57, 499],
        "USIG": [5, -1], "USHY": [-1], "BAA_AAA": [5],
        "AU2Y5Y10Y": [259], "JP5Y10Y30Y": [38], "US2Y10Y": [52],
        "SGDCNH": [99, -1], "USDTHB": [5, -1], "USDTWD": [5, 120],
        "EURUSD": [9, 19], "USDHKD": [41], "ETF3033": [-1], "BTCUSD": [420, -1],
        "USDCNH": [250], "USDTRY": [95], "GOLD": [333],
    }.items():
        if a in usable.index:
            limit = int(cov.at[a, "max_width"])
            selected[a].update(limit if w == -1 else w for w in widths
                               if w <= min(756, cov.at[a, "current_run"] - 1))
    for a in ["BASKET", "SPX", "EURUSD", "USIG", "WTI", "AU5Y", "KODEX200", "NATGAS"]:
        if a in usable.index and pd.notna(cov.at[a, "age"]):
            selected[a].add(int(cov.at[a, "age"]))
    return selected


def verify_sample(asset, widths, tape, matches, support, report, tally):
    dates, x, rates, v, start = tape
    t = len(x)-1
    for w in sorted(widths):
        name = f"{asset}/{w}"
        candidates = np.arange(max(60, w), max(0, t-max(60, w)-60))
        valid = ((start[candidates+60] <= candidates-max(60, w))
                 & np.isfinite(v[candidates]).all(axis=1))
        pool = candidates[valid]
        ds = independent_cost(x, rates, v, pool, int(w))
        tally["trials"] += len(pool)
        tally["sample"] += 1
        for c, metric in enumerate(BUCKETS):
            tag = f"{name}/{metric}"
            observed = matches[(matches.window == w) & (matches.method == metric)].sort_values("rank")
            available = np.isfinite(ds[:, c])
            report.test("Sample eligibility", available.sum() == support.at[w, "eligible_" + metric], tag)
            retained = dates.get_indexer(observed.end)
            report.test("Sample rank count", len(retained) == support.at[w, "n_" + metric], tag)
            if len(retained) in range(1, 5):
                tally["partial"] += 1
            for j, score in zip(retained, observed.distance):
                idx = np.flatnonzero(pool == j)
                if not len(idx) or not available.any():
                    report.test("Chronological rank", False, tag)
                    break
                ids = np.flatnonzero(available)
                winner = ids[np.argmin(ds[ids, c])]
                actual = ds[idx[0], c]
                near = np.isclose(actual, ds[winner, c], rtol=2e-10, atol=2e-10)
                report.test("Chronological rank", near, tag)
                if near and winner != idx[0]:
                    tally["numerical_ties"] += 1
                    tally["tie_examples"] = tag
                gap = abs(actual-score)
                tally["maxdiff"] = max(gap, tally["maxdiff"])
                report.test("Chronological distance", close(actual, score, 2e-10), tag)
                available &= np.abs(pool - j) >= 60
            report.test("Sample exhausted", len(retained) == 5 or not available.any(), tag)


def source_folder(work, feed):
    if feed in {"cash", "fx", "rates"}:
        return work / "core"
    return work / feed if feed in {"curve_extra", "supplement"} else work / "wide"


def load_data(work, cov, cutoff, report, tally):
    data = {}
    totals = []
    for feed in ("cash", "fx", "rates", "extended", "extended_fx", "curves", "credit",
                 "curve_extra", "supplement"):
        folder = source_folder(work, feed)
        if not (folder / f"coverage_{feed}.csv").is_file():
            continue
        rows = pd.read_csv(folder / f"coverage_{feed}.csv")
        rows = rows[~rows.asset.str.endswith("_M")].copy()
        rows.asset = rows.asset.replace({v:k for k,v in ALIASES.items()})
        totals.append(rows)
    source = pd.concat(totals, ignore_index=True).drop_duplicates("asset").set_index("asset")
    report.test("Source list", set(source.index) | {"BASKET"} == set(cov.index), "union")
    for a, row in cov.drop(index="BASKET").iterrows():
        folder = source_folder(work, row.feed)
        code = ALIASES.get(a, a)
        nq = int(row.n)
        report.test("Input coverage", int(source.at[a, "n"]) == nq
                    and source.at[a, "status"] == row.status, a)
        report.test("Units", bool(row.rate) == (row.asset_class == "Rates" or a in LIMITED), a)
        if not nq:
            report.test("Unavailable series", not row.matches and pd.notna(row.issue), a)
            continue
        q = pd.read_csv(folder / "bars" / (code + ".csv"), float_precision="round_trip")
        ix = pd.DatetimeIndex(q.date)
        y = q.close.to_numpy(float)
        report.test("Dates and closes", len(ix) == nq and ix.is_unique and ix.is_monotonic_increasing
                    and q.date.iloc[-1] == row["last"] and q.date.iloc[0] == row["first"]
                    and np.isfinite(y).all(), a)
        cut = pd.to_datetime(q.cut_utc, utc=True, format="mixed")
        report.test("Observation cutoff", cut.notna().all() and cut.max() <= cutoff, a)
        if "available_utc" in q:
            publication = pd.to_datetime(q.available_utc, utc=True, format="mixed")
            unknown = publication.isna()
            tally["unknown_time"] += int(unknown.sum())
            report.test("Publication cutoff", publication.dropna().le(cutoff).all()
                        and (not unknown.any() or (a == "UK10Y" and not unknown.iloc[-1])), a)
            report.test("Publication order", (publication.dropna() >= cut[~unknown]).all(), a)
        if row.feed in {"fx", "extended_fx"}:
            local = cut.dt.tz_convert("America/New_York")
            report.test("FX close clock", local.dt.hour.eq(17).all() and local.dt.minute.eq(0).all()
                        and np.array_equal(local.dt.strftime("%Y-%m-%d"), q.date), a)
        lag = (pd.Timestamp(row.expected) - ix[-1]).days
        report.test("Stale labels", lag == row.stale_days and lag >= 0
                    and (row.status == "stale") == (lag > 0)
                    and (not row.matches or lag <= 14), a)
        if row.rate:
            report.test("Rate scaling", np.abs(y).max() < 5000, a)
        else:
            relative = np.abs(np.diff(y) / np.abs(y[:-1]))
            # A level discontinuity across an explicit exclusion gap is not
            # a daily change (e.g. two disjoint fragments in the FX feed).
            relative = relative[np.diff(ix.to_numpy(dtype="datetime64[D]")).astype(int) <= 14]
            if "unscaled_close" in q:
                report.test("Level link", close(y, q.unscaled_close * q.raw_to_adjusted, 1e-12)
                            and q.raw_to_adjusted.gt(0).all(), a)
            report.test("Price signs", np.all(y != 0) and (a == "WTI" or np.all(y > 0)), a)
            if row.asset_class not in {"Volatility", "Crypto", "Commodities"}:
                report.test("Scale jumps", (relative < .50).all(), a)
            if (relative > .40).any():
                tally["large_moves"] += int((relative > .40).sum())
        data[a] = pd.Series(y, index=ix, name=a)
        tally["input_points"] += nq
    joint = pd.concat([data[c] for c in BASKET], axis=1, join="inner")
    data["BASKET"] = joint
    r = cov.loc["BASKET"]
    report.test("Basket intersection", len(joint) == r.n and str(joint.index[-1].date()) == r["last"]
                and str(joint.index[0].date()) == r["first"], "join")
    # Verify every plain, zero-coupon and three-point spread against the inputs.
    for name, values in data.items():
        m = re.fullmatch(r"(US|DE|AU|UK|JP)((?:[0-9]+Y){2,3})(_ZC)?", name)
        if not m:
            continue
        keys = [m[1]+code+(m[3] or "") for code in re.findall("[0-9]+Y", m[2])]
        if any(k not in data for k in keys):
            report.test("Slope and fly", False, name)
            continue
        joined = pd.concat([data[k] for k in keys], axis=1, join="inner")
        coeff = [-1, 1] if len(keys) == 2 else [-1, 2, -1]
        report.test("Slope and fly", values.index.equals(joined.index)
                    and close(values, joined.to_numpy() @ coeff), name)
    return data


def make_tape(name, data, cov):
    values = data[name]
    rates = np.array([cov.at[k, "rate"] for k in (BASKET if name == "BASKET" else (name,))], bool)
    x = np.ascontiguousarray(values.to_numpy().reshape(len(values), -1), dtype=float)
    first = previous_run(values.index)
    return values.index, x, rates, risk(x, rates, first), first



@njit
def pair_excursions(paths, rate):
    """Enumerate all earlier/later pairs, independent of any rolling extrema."""
    answer = np.zeros((len(paths), len(HORIZONS), 2))
    for i, path in enumerate(paths):
        fixed = np.min(path) <= 0
        h = 0
        up, down = 0., 0.
        for b in range(1, len(path)):
            for a in range(b):
                r = path[b] - path[a]
                if not rate:
                    r *= 100 / (abs(path[0]) if fixed else path[a])
                down, up = min(down, r), max(up, r)
            if b == HORIZONS[h]:
                answer[i, h, 0], answer[i, h, 1] = down, up
                h += 1
    return answer


def verify_forwards(name, frame, tape, report, tally, equity=False):
    dates, x, rates, v, start = tape
    symbols = BASKET if name == "BASKET" else ("SPX" if equity else name,)
    report.test("Episode legs", set(frame.leg) == set(symbols), name)
    day = dates.strftime("%Y-%m-%d").to_numpy()
    for k, leg in enumerate(symbols):
        ep = frame[frame.leg == leg]
        tag = name + "/" + leg
        r = rates[k]
        report.test("Forward units", ep.unit.eq("bp" if r else "%").all(), tag)
        end = pd.DatetimeIndex(ep.end)
        j = dates.searchsorted(end, side="right") - 1
        if equity:
            report.test("Credit becomes SPX", ((end-dates[j]).days <= 5).all()
                        and np.array_equal(day[j], ep.equity_origin), tag)
            tally["substituted"] += len(ep)
        else:
            report.test("Endpoint dated", np.array_equal(day[j], ep.end), tag)
            tally["private"] += len(ep)
        report.test("Endpoint continuity", (j >= 60).all() and (j+60 < len(x)).all()
                    and (start[j+60] <= j-60).all(), tag)
        paths = x[j[:, None] + np.arange(61), k]
        sigma = v[j, k]
        fixed = (paths.min(axis=1) <= 0) & (not r)
        basis = np.where(fixed, "fixed origin", "bp" if r else "rolling extreme")
        report.test("Excursion basis", np.array_equal(basis, ep.drawdown_basis), tag)
        tally["nonpositive"] += fixed.sum()
        pair = pair_excursions(paths, bool(r))
        native = paths - paths[:, :1]
        if not r:
            native *= 100 / np.abs(paths[:, :1])
        expected = {"daily_vol": sigma}
        for pos, h in enumerate(HORIZONS):
            report.test("Forward expiry", np.array_equal(day[j+h], ep[f"expiry_{h}"]), tag)
            expected[f"next_{h}"] = native[:, h]
            expected[f"min_{h}"] = native[:, :h+1].min(axis=1)
            expected[f"max_{h}"] = native[:, :h+1].max(axis=1)
            expected[f"drawdown_{h}"] = pair[:, pos, 0]
            expected[f"runup_{h}"] = pair[:, pos, 1]
            for col in ("next", "drawdown", "runup"):
                expected[f"{col}_{h}_vol"] = expected[f"{col}_{h}"] / (sigma * np.sqrt(h))
        vals = ep[list(expected)].to_numpy(dtype=float)
        predicted = np.column_stack(list(expected.values()))
        err = np.abs(predicted-vals)
        tally["eq_err" if equity else "fwd_err"] = max(
            tally["eq_err" if equity else "fwd_err"], np.max(err / (1+abs(predicted))))
        report.test("SPX continuation" if equity else "Private continuation",
                    np.isfinite(predicted).all() and close(vals, predicted, 1.e-7 if equity else 1.e-9),
                    tag)


def verify_credit(frame, report, name):
    report.test("Credit hidden", frame.leg.eq("SPX").all() and frame.unit.eq("%").all()
                and not frame.backdrop.fillna("").str.contains(
                    r"over 20 sessions|[+−-]\d+(?:\.\d+)?\s*bp|\b(?:USIG|USHY|BAA_AAA|BAA10Y|BAA20Y)\b",
                    flags=re.I).any(), name)


def check_public(name, support, matches, episode, archive, equity, report, tally):
    listed = archive["matches"][name]
    public = archive["outcomes"][name]
    report.test("Public support", archive["support"][name].equals(support), name)
    report.test("Public match keys", matches.drop(columns="distance").equals(
        listed.drop(columns="distance")), name)
    report.test("Public keys", set(public.end) == set(matches.end)
                and len(public) == len(episode) and not public.duplicated(["leg", "end"]).any(), name)
    if name in LIMITED:
        report.test("Masked distance", listed.distance.isna().all(), name)
        verify_credit(public, report, name)
        verify_forwards(name, public, equity, report, tally, True)
    else:
        report.test("Public distance", np.array_equal(matches.distance.astype(np.float32),
                                                       listed.distance), name)
        nums = list(episode.select_dtypes(include="float").columns)
        rest = [c for c in episode if c not in nums]
        report.test("Public continuation", public[rest].equals(episode[rest])
                    and np.array_equal(public[nums], episode[nums].astype("float32")), name)


def check_core(name, core, search, support, matches, ep, report, tally):
    table = search[search.asset == name]
    if table.empty:
        return
    for row in table.itertuples():
        tally["core_cases"] += 1
        if row.sessions in support.index:
            rec = support.loc[int(row.sessions)]
            report.test("Core support", row.eligible == rec["eligible_" + row.method]
                        and row.retained == rec["n_" + row.method]
                        and row.as_of == rec.as_of and row.current_start == rec.current_start, name)
        else:
            report.test("Core unsupported", row.eligible == row.retained == 0, name)
    sub = core[core.asset == name].copy()
    tally["core_rows"] += len(sub)
    report.test("Core rank count", len(sub) == table.retained.sum() * (6 if name == "BASKET" else 1), name)
    if not len(sub):
        return
    m = sub.drop(columns="window").rename(columns={"sessions": "window"})
    idx = m[["window", "method", "rank"]].merge(matches, how="left", validate="many_to_one")
    report.test("Core dates", np.array_equal(sub.start, idx.start)
                and np.array_equal(sub.end, idx.end), name)
    report.test("Core distance", close(sub.distance, idx.distance, 1e-8), name)
    link = m[["leg", "end"]].merge(ep, how="left", validate="many_to_one")
    cols = ep.select_dtypes("float").columns
    report.test("Core continuation", close(sub[cols], link[cols], 1.e-8), name)


def check_default(name, now, row, archive, report):
    q = now[now.asset == name].reset_index(drop=True)
    ls = archive["matches"][name]
    w = min(120, row.max_width)
    z = ls[(ls.method == "vol") & (ls.window == w)]
    detail = z.merge(archive["outcomes"][name], on=["asset", "end"]).merge(
        archive["support"][name], on=["asset", "window"])
    numeric = detail.select_dtypes(include="number").columns
    text = [c for c in detail if c not in numeric]
    report.test("Default snapshot", w == row.chart_window and len(q) == len(detail)
                and np.array_equal(q[text].fillna(""), detail[text].fillna(""))
                and close(q[numeric], detail[numeric], 1.e-7), name)
    if name in LIMITED:
        report.test("Default credit masked", q.distance.isna().all(), name)
        verify_credit(q, report, "default/" + name)


def check_all(name, row, tape, support, matches, episode, limits, minimum, report, tally, ceiling):
    dates, x, rates, v, first = tape
    t = len(x) - 1
    widths = np.arange(5, min(t-first[-1], ceiling)+1)
    day = dates.strftime("%Y-%m-%d")
    report.test("Current windows", np.array_equal(widths, support.window) and
                np.array_equal(day[t-widths], support.current_start)
                and support.as_of.eq(day[t]).all(), name)
    counts, shapes = count_support(limits, widths, minimum)
    report.test("Eligible windows", np.array_equal(counts, support.eligible_vol)
                and np.array_equal(counts, support.eligible_dtw)
                and np.array_equal(shapes, support.eligible_shape), name)
    tally["eligibility"] += len(widths)
    age, kind = most_recent_turn(x[:, 0], t-first[-1], v[:, 0], rates[0])
    report.test("Latest confirmed turn", (age is None and pd.isna(row.age) and pd.isna(row.kind))
                or (age == row.age and kind == row.kind), name)
    report.test("Search coverage", (support.n_vol > 0).sum() == row.widths
                and (support.n_vol == 5).sum() == row.full_widths
                and (support.n_shape > 0).sum() == row.shape_widths
                and support.window[support.n_vol > 0].max() == row.max_width
                and matches.end.nunique() == row.n_distinct and counts.sum() == row.evaluated
                and t-first[-1]+1 == row.current_run and np.count_nonzero(np.diff(first)) == row.gap_count,
                name)
    report.test("Private keys", len(matches) == row.matches
                and not matches.duplicated(["window", "method", "rank"]).any()
                and set(episode.end) == set(matches.end)
                and not episode.duplicated(["leg", "end"]).any()
                and len(episode) == matches.end.nunique() * x.shape[1], name)
    w = matches.window.to_numpy(int)
    j = day.get_indexer(matches.end)
    k = matches["rank"].to_numpy(int) - 1
    m = matches.method.map(dict(zip(BUCKETS, range(3)))).to_numpy(int)
    report.test("Endpoint eligibility", np.all((j >= w) & (w <= limits[j]))
                and np.array_equal(day[j-w], matches.start)
                and (w[m == 1] >= minimum[j[m == 1]]).all(), name)
    report.test("Embargo", ((j+60) < t-np.maximum(w, 60)).all()
                and (first[j+60] <= j-np.maximum(w, 60)).all(), name)
    ids = np.full((3, len(support), 5), -1, dtype=int)
    ds = np.full_like(ids, np.nan, dtype=float)
    ids[m, w-5, k] = j
    ds[m, w-5, k] = matches.distance
    sorted_ids = np.sort(ids, axis=2)
    pairs = sorted_ids[:, :, :-1] >= 0
    report.test("60-change spacing", np.all(np.diff(sorted_ids, axis=2)[pairs] >= 60), name)
    tally["spacing"] += int(pairs.sum())
    tally["matches"] += len(matches)
    present = ids >= 0
    report.test("Distance order", np.isfinite(ds[present]).all()
                and np.all(ds[present] >= -1.e-12)
                and (np.diff(ds, axis=2)[present[:, :, 1:]] >= 0).all(), name)
    n = np.stack([support["n_" + metric].to_numpy(int) for metric in BUCKETS], axis=0)
    elig = np.stack([counts, shapes, counts])
    report.test("Rank support", np.array_equal(present, n[:, :, None] > np.arange(5))
                and np.all(n <= elig) and np.array_equal(elig > 0, n > 0)
                and np.all((n == 5) | (n*119 >= elig)), name)


def load_partition(paths, stem):
    d = pd.read_parquet(paths / stem, use_threads=False)
    return {a: g.reset_index(drop=True) for a, g in d.groupby("asset", sort=False)}


def curve_flags(work, data, report):
    """Ex post data-quality screen. No observation or rank is modified."""
    import xlrd

    found = {}
    for issuer in ("US", "DE", "UK", "JP", "AU"):
        keys = [f"{issuer}{y}Y" for y in (2, 5, 10)]
        if not set(keys) <= data.keys():
            continue
        legs = pd.concat([data[k] for k in keys], axis=1, join="inner")
        # Compare the five-year belly with a straight line across maturities.
        spread = legs.iloc[:, 1] - (legs.iloc[:, 0]*5 + legs.iloc[:, 2]*3)/8
        deviation = spread - spread.rolling(11, center=True).median()
        flag = ((deviation.abs() >= 75) & (spread.diff().abs() >= 75)
                & (spread.diff(-1).abs() >= 75))
        report.test("Five-year curve screen", not flag.any() or issuer == "AU", issuer)
        if flag.any():
            found[issuer] = spread[flag].index
    if "AU" not in found:
        return {}, {}
    # Compare the exact supplied observations with the publisher's workbook.
    candidates = sorted((work / "raw/curves").glob("*/files/*.json"), reverse=True)
    for path in candidates:
        record = json.loads(path.read_text())
        if record.get("url", "").endswith("/f02dhist.xls"):
            break
    else:
        raise FileNotFoundError("RBA F2 historical workbook")
    raw = path.with_suffix("").read_bytes()
    report.test("RBA archive digest", hashlib.sha256(raw).hexdigest() == record["sha256"], path.name)
    workbook = xlrd.open_workbook(file_contents=raw)
    tab = workbook.sheet_by_name("Data")
    mnemonic = "FCMYGBAG5D"
    header = next(i for i in range(20) if mnemonic in tab.row_values(i))
    col = tab.row_values(header).index(mnemonic)
    supplied = {}
    for i in range(header+1, tab.nrows):
        cell = tab.cell(i, 0)
        if cell.ctype not in (xlrd.XL_CELL_DATE, xlrd.XL_CELL_NUMBER):
            continue
        date = pd.Timestamp(xlrd.xldate_as_datetime(cell.value, workbook.datemode))
        if date in found["AU"]:
            supplied[date] = tab.cell_value(i, col) * 100
    check = all(date in supplied and close(supplied[date], data["AU5Y"].loc[date], 1e-12)
                for date in found["AU"])
    report.test("RBA source confirmation", check, mnemonic,
                "RBA F2 values as supplied, retained. Flagged 5Y deviations on "
                + ", ".join(found["AU"].strftime("%Y-%m-%d")))
    if not check:
        raise ValueError("RBA print could not be confirmed")
    source = dict(source="Reserve Bank of Australia F2", source_url=record["url"],
                  source_sha256=record["sha256"], source_series=mnemonic)
    return found, source


def affected_rows(name, days, matches, found, source, rows, report):
    if (name[:2] not in found or "5Y" not in name or name.endswith("_ZC")):
        return
    points = days.get_indexer(found[name[:2]])
    ends = days.get_indexer(pd.DatetimeIndex(matches.end))
    starts = ends-matches.window.to_numpy(int)
    points = points[points >= 0]
    for k in np.flatnonzero(np.isin(ends[:, None]-points, np.arange(-60, 61)).any(axis=1)
                            | ((starts[:, None] <= points) & (points <= ends[:, None])).any(axis=1)):
        match = matches.iloc[k]
        j = ends[k]
        mask = (points >= min(j-60, starts[k])) & (points <= j+60)
        dates = days[points[mask]].strftime("%Y-%m-%d")
        if not len(dates):
            continue
        isolated = (match.method == "shape" and (points[mask] < starts[k]).all()
                    and (points[mask] >= j-60).all())
        report.test("Flag exposure", isolated, name+"/"+match.end)
        rows.append(dict(asset=name, method=match.method, window=int(match.window),
                         rank=int(match["rank"]), start=match.start, end=match.end,
                         flag="verified_source_outlier", observation_dates="|".join(dates),
                         affected_fields="daily_vol|*_vol" if isolated else "requires review",
                         note=("Official 5Y observations retained in the 60-change risk denominator. "
                               "The shape ranking and unscaled moves exclude those observations.")
                         if isolated else "Review path and forward overlap with source observations.",
                         **source))


def validate(work, phase):
    report = Checks()
    tally = defaultdict(int)
    base = phase / "wide"
    cutoff = pd.Timestamp((work / "core/as_of.txt").read_text().strip())
    manifest = json.loads((base / "manifest.json").read_text())
    report.test("Common cutoff", cutoff == pd.Timestamp(manifest["as_of_utc"]),
                "wide", cutoff.isoformat())
    for file, digest in manifest["outputs"].items():
        if file.endswith((".parquet", ".csv", ".csv.gz")):
            report.test("Table hashes", hashlib.sha256((base/file).read_bytes()).hexdigest() == digest, file)
    cov = pd.read_csv(base / "coverage.csv").set_index("asset")
    status = pd.read_csv(work / "scans/status.csv").set_index("asset")
    active = set(cov[cov.matches > 0].index)
    report.test("Scan coverage", cov.index.is_unique and status.index.is_unique and
                set(cov.index) == set(status.index) and
                cov[["issue", "matches"]].fillna("").equals(status.reindex(cov.index).fillna("")),
                "status.csv", f"{len(cov)} attempted, {len(active)} matched, {len(cov)-len(active)} without ranks")
    report.test("Credit set", set(cov[cov.restricted].index) == LIMITED, "restricted")
    receipts = pd.read_csv(base / "sources.csv.gz")
    known = ~receipts.status.fillna("").str.startswith("HTTPError")
    report.test("Source receipts", receipts.loc[known, "sha256"].fillna("").str.fullmatch(
                    r"[0-9a-f]{64}").all(), "sources", f"{known.sum()} hashes, {(~known).sum()} HTTP errors")
    data = load_data(work, cov, cutoff, report, tally)
    found, source = curve_flags(work, data, report)
    flagged = []
    equity = make_tape("SPX", data, cov)
    sampled = windows_to_check(cov)
    search = pd.read_csv(phase / "search_coverage.csv")
    single = pd.read_csv(phase / "analogs_now.csv")
    basket = pd.read_csv(phase / "basket_now.csv")
    core = pd.concat([single.assign(leg=single.asset), basket.assign(leg=basket.asset, asset="BASKET")])
    now = pd.read_csv(base / "analogs_now.csv")
    report.test("Default coverage", set(now.asset) == active, "analogs_now.csv")
    for a in sorted(set(cov.index) - active):
        row = cov.loc[a]
        if not row.n:
            expected = "No clean price series"
        elif row.n <= 120:
            expected = "At most 120 observations"
        else:
            tape = make_tape(a, data, cov)
            dates, x, rates, v, first = tape
            if not np.isfinite(v[-1]).all():
                expected = "Incomplete current volatility history"
            elif row.stale_days > 14:
                expected = "No current endpoint within 14 calendar days"
            else:
                limits, _ = support_limits(x, first, v, 756)
                expected = "No complete disjoint historical window" if max(limits) < 5 else ""
        report.test("Reason without ranks", row.issue == expected, a)
        check_core(a, core, search, pd.DataFrame(), None, None, report, tally)
    files = base / "windows"
    seen = set()
    for f in sorted(files.glob("matches_*.parquet")):
        key = f.name.split("_", 1)[-1]
        archive = {label: load_partition(files, label+"_"+key)
                   for label in ["matches", "support", "outcomes"]}
        assets = set(archive["matches"])
        report.test("Partition inventory", assets == set(archive["support"]) == set(archive["outcomes"])
                    and not (assets & seen) and all((files/(label+"_"+key)).stat().st_size < 20_000_000
                                                   for label in archive), key)
        seen |= assets
        for a in sorted(assets):
            row = cov.loc[a]
            tape = make_tape(a, data, cov)
            dates, x, rates, v, first = tape
            ceiling = 756
            if a == "BTCUSD":
                ceiling = max(756, int((dates >= dates[-1]-pd.DateOffset(years=3)).sum())-1)
                report.test("Seven-day market", row.max_width == ceiling, a,
                            f"{ceiling:,} changes for three calendar years, {row.matches:,} ranks")
            limits, minimum = support_limits(x, first, v, ceiling)
            src = work / "scans" / a
            matches, support, episode = [pd.read_parquet(src/(z+".parquet"), use_threads=False)
                                         for z in ("matches", "support", "episodes")]
            check_all(a, row, tape, support, matches, episode, limits, minimum, report, tally, ceiling)
            affected_rows(a, dates, matches, found, source, flagged, report)
            verify_forwards(a, episode, tape, report, tally)
            check_public(a, support, matches, episode, archive, equity, report, tally)
            check_default(a, now, row, archive, report)
            support = support.set_index("window")
            check_core(a, core, search, support, matches, episode, report, tally)
            if a in sampled:
                verify_sample(a, sampled[a], tape, matches, support, report, tally)
    report.test("All active markets", active == seen, "union")
    pd.DataFrame(flagged).to_csv(work / "wide_flags.csv", index=False)
    report.messages.update({
        "Flag exposure": f"{len(flagged)} ranks, risk denominator only. See wide_flags.csv.",
        "Dates and closes": f'{tally["input_points"]:,} observations before basket intersection',
        "Publication cutoff": f'Known timestamps checked. {tally["unknown_time"]:,} historical UK10Y observations lack publication time.',
        "Scale jumps": f'Within runs, no 50% jump in equity, ETF or FX. {tally["large_moves"]} moves above 40% across all non-rate instruments.',
        "Eligible windows": f'{tally["eligibility"]:,} market-widths checked across all three methods',
        "Embargo": f'{tally["matches"]:,} ranks. All continuations end before current path and scale window.',
        "60-change spacing": f'{tally["spacing"]:,} adjacent selected pairs. Historical lookbacks themselves may overlap.',
        "Core support": f'{tally["core_cases"]:,} searches including unsupported cases',
        "Core continuation": f'{tally["core_rows"]:,} rows compared including basket components',
        "Private continuation": f'{tally["private"]:,} endpoint-legs across four horizons. Max error / (1 + |value|) {tally["fwd_err"]:.3g}.',
        "Excursion basis": f'{tally["nonpositive"]:,} with fixed origin. All ordered pairs tested.',
        "Credit becomes SPX": f'{tally["substituted"]:,} equity-only endpoints checked separately',
        "SPX continuation": f'Public float32. Max error / (1 + |value|) {tally["eq_err"]:.3g}.',
        "Sample eligibility": f'Seed {SEED}. {tally["sample"]} widths in {len(sampled)} markets. {tally["trials"]:,} endpoint comparisons per metric.',
        "Sample rank count": f'{tally["partial"]} sampled results with one to four ranks',
        "Chronological rank": f'Global minima after spacing. Numerical ties at 2e-10 relative and absolute tolerance = {tally["numerical_ties"]}. {tally.get("tie_examples", "")}',
        "Chronological distance": f'Largest absolute distance difference {tally["maxdiff"]:.3g}. Public distances additionally checked at float32 precision.'
    })
    return report.write(work / "wide_checks.csv")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--phase", type=Path, default=ROOT)
    args = parser.parse_args()
    raise SystemExit(0 if validate(args.work, args.phase) else 1)
