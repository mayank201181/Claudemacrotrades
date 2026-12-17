"""C08 v2 · independent replication of 25 seeded random comparisons.

Each stage can be run separately. 'select' uses only identifiers and independently
constructed window eligibility. 'measure' seals estimates in the ignored working
cache. Only 'compare' opens the new result grids. No C08 or Hybrid code imports.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from bisect import bisect_right
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
CACHE = HERE / ".cache"
BASE = CACHE / "joint"
OUT = BASE / "replica"
V2 = json.loads((HERE / "manifest_v2.json").read_text())
V1 = json.loads((HERE / "manifest.json").read_text())
SEED, R, B = (V2[k] for k in ("seed", "placebo_draws", "bootstrap_draws"))
CUT = pd.Timestamp(V2["asof"])
KEY = ("rho_id", "tenor", "dir_a", "dir_b")
NAN = float("nan")
EPS = 1e-12
SAMPLE_SHA = "26a126ef5b8e6d92c8774ee601ed2747080f86be24de90e65e2719885aaab843"

# Each slot draws independently from the V1 identities for its key. Conditioning
# uses only window counts and coverage, never joint or marginal hit statistics.
FX_POOL = [
    ("D", "fx", 21, 1, 1), ("D", "fx", 21, 1, -1),
    ("D", "fx", 63, -1, 1), ("D", "fx", 63, -1, -1),
    ("W", "fx", 63, 1, 1), ("W", "fx", 63, 1, -1),
    ("W", "fx", 21, -1, 1), ("W", "fx", 21, -1, -1),
    ("D", "US2Y", 21, 1, 1), ("W", "spread", 63, -1, -1),
    ("D", "SPX", 21, 1, -1), ("W", "local_equity", 63, -1, 1),
    ("D", "BRENT", 21, -1, -1), ("W", "GOLD", 63, 1, 1),
    ("D", "VIX", 63, -1, 1),
]
TAIL_POOL = [
    ("fx", "M", "turn", 21, -1, 1), ("equity", "M", "turn", 63, 1, -1),
    ("yield", "M", "turn", 63, -1, -1), ("official", "M", "turn", 21, 1, 1),
    ("official", "Q", "turn", 21, 1, -1), ("fx", "M", "lo10", 63, -1, -1),
    ("equity", "M", "lo20", 21, -1, -1), ("yield", "M", "hi90", 21, 1, 1),
    ("official", "M", "hi80", 63, 1, 1), ("official", "Q", "hi90", 63, 1, 1),
]
BANDS = [f"{family}_{width}" for family in ("policy", "equity15", "equity10", "fx", "macro")
         for width in (3, 6)]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def guard(path, expected):
    if digest(path) != expected:
        raise ValueError(f"SHA-256 mismatch for {path}")


def verify():
    first = json.loads((HERE / "analysis_start.json").read_text())
    start = json.loads((HERE / "analysis_start_v2.json").read_text())
    guard(HERE / "manifest.json", first["manifest_sha256"])
    guard(HERE / "manifest_v2.json", start["manifest_sha256"])
    if not V1["sealed_utc"] < first["opened_utc"] < V2["sealed_utc"] < start["opened_utc"]:
        raise ValueError("Unexpected ordering of the two analysis freezes")
    if V1["seed"] != SEED or V1["asof"] != V2["asof"]:
        raise ValueError("Seed or cut changed between studies")
    for name, sha in V2["sha256"].items():
        guard(HERE / name, sha)
    for name, sha in V1["cache_sha256"].items():
        guard(CACHE / name, sha)
    receipt = json.loads((HERE / "first_run.json").read_text())
    for name in ("fx_regime_corr.csv", "tail_corr.csv"):
        guard(HERE / name, V2["grid_sha256"][name])
        guard(CACHE / name, receipt["runs"][name]["sha256"])


def stream(*parts):
    key = "|".join(str(i) for i in (SEED, *parts))
    number = int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], "little")
    return np.random.Generator(np.random.PCG64(number))


@cache
def market_data():
    result = {}
    for name in ("fx", "fx_other", "markets"):
        q = pd.read_csv(CACHE / f"{name}.csv", index_col="date", parse_dates=["date"])
        assert q.index.is_unique and q.index.is_monotonic_increasing
        assert q.index.max() <= CUT
        for k in q:
            result[k] = q[k].dropna()
    return result


@cache
def market(sym):
    if "-" in sym:
        left, right = sym.split("-")
        return (market(left) - market(right)).dropna()
    return market_data()[sym]


@cache
def assessments():
    return pd.read_csv(CACHE / "lead_panel.csv", parse_dates=["month", "available"])


@cache
def official():
    fields = ["series", "date", "available", "value", "eligible"]
    frames = [pd.read_csv(CACHE / f"{name}.csv", usecols=fields, parse_dates=["date", "available"])
              for name in ("official", "macro", "china_orders")]
    q = pd.concat(frames, ignore_index=True)
    q = q[(q.available <= CUT) & (q.date < CUT.replace(day=1))]
    return q.sort_values(["series", "available", "date"]).drop_duplicates(["series", "available"], keep="last")


@cache
def event_months(iso, family, skip):
    name = "equity" if family.startswith("equity") else family
    q = pd.read_csv(HERE / f"events/{name}.csv", usecols=["family", "instrument", "date", "economy"])
    country = q.economy == iso
    if iso in {"DEU", "ESP", "FRA", "IRL", "ITA", "NLD"}:
        country |= (q.economy == "EMU") & q.instrument.isin(["EURUSD", "ECB"])
    dates = pd.to_datetime(q.loc[country & q.family.eq(family) & q.instrument.ne(skip), "date"])
    return set(dates.dt.to_period("M").astype(int))


def supported(index, t):
    """Require all T gaps to be short, and count weekdays at both endpoints."""
    day = index.to_numpy(dtype="datetime64[D]")
    if len(day) <= t:
        return np.empty(0, dtype=int)
    business = np.busday_count(day[:-t], day[t:] + np.timedelta64(1, "D"))
    gaps = np.lib.stride_tricks.sliding_window_view(np.diff(day).astype(int), t)
    return np.flatnonzero((gaps.max(axis=1) <= 7) & (4 * business <= 5 * (t + 1)))


@dataclass
class Eligible:
    """Selected starts and support. This object does not contain any computed hits."""
    selection: np.ndarray
    index: np.ndarray
    width: int
    left: object
    right: object
    clock: object = None
    state: object = None


@cache
def regimes(pair, freq):
    f = CACHE / "states" / f"{pair}_{freq}.csv"
    return pd.read_csv(f, index_col="date", parse_dates=["date"])


def fx_support(key):
    x, y, t = market(key["pair"]), market(key["instrument"]), key["tenor"]
    dates = x.index.intersection(y.index)
    dates = dates[dates.dayofweek < 5]
    ix = supported(dates, t)
    if len(ix) < 50:
        return
    x, y = x.loc[dates].to_numpy(), y.loc[dates].to_numpy()
    keep = (x[ix] != 0) & (x[ix+t] != 0) & (y[ix] != 0) & (y[ix+t] != 0)
    if not key["instrument"].endswith("2Y"):
        positive = np.lib.stride_tricks.sliding_window_view(y, t + 1).min(axis=1) > 0
        keep &= positive[ix]
    ix = ix[keep]
    if len(ix) < 50:
        return
    weekly = key["freq"] == "W"
    previous = dates[ix] - (pd.Timedelta(days=7) if weekly else pd.offsets.BDay(1))
    observed = previous.isin(dates)
    state = regimes(key["pair"], key["freq"])[key["regime"]].reindex(dates[ix])
    base = state.notna().to_numpy() & observed
    width = math.ceil(t / 5) if weekly else t
    return Eligible(state.to_numpy()[base] == 1, ix, width, x, y, dates, base)


def release_bounds(q, s, e):
    # Count publication stamps in (s,e] by date. One row per distinct issue.
    z = pd.DatetimeIndex(q.available)
    assert z.is_unique and z.is_monotonic_increasing
    return np.stack([z.searchsorted(t, side="right") for t in (s, e)])


def tail_support(key):
    t, target, kind = key["tenor"], key["target"], key["kind"]
    market_leg = market("SPX" if kind == "official" else target)
    dates = market_leg.index
    ix = supported(dates, t)
    x = market_leg.to_numpy()
    if kind != "official":
        ix = ix[(x[ix] != 0) & (x[ix+t] != 0)]
    s, e = dates[ix], dates[ix+t]
    q = assessments()
    a = q[q.series.eq(key["series"]) & q.usable].sort_values("available")
    ai = release_bounds(a, s, e)
    support = ai[1] - ai[0] >= (1 if t == 21 else 2)
    if kind == "official":
        q = official()
        b = q[q.series.eq(target)]
        bi = release_bounds(b, s, e)
        support &= bi[1] - bi[0] >= (1 if t == 21 or key["freq"] == "Q" else 2)
        right = b, bi[:, support]
    else:
        right = x
    fam, band = key["event_window"].rsplit("_", 1)
    months = event_months(key["economy"], fam, key["series"])
    mask = {m+d for m in months for d in range(-int(band), int(band)+1)}
    inside = s[support].to_period("M").astype(int).isin(list(mask))
    return Eligible(inside, ix[support], t, (a, ai[:, support]), right, dates)


def draw_keys():
    """Choose supported comparisons by drawing v1 keys, without opening v2 results."""
    fx = pd.read_csv(CACHE / "fx_regime_corr.csv",
                     usecols=["pair", "freq", "driver", "instrument", "regime"])
    tails = pd.read_csv(CACHE / "tail_corr.csv",
                        usecols=["series", "economy", "kind", "target", "freq", "window"])
    for slot, (freq, driver, t, a, b) in enumerate(FX_POOL):
        driver_mask = fx.driver.isin(fx.pair.unique()) if driver == "fx" else fx.driver.eq(driver)
        subset = fx[fx.freq.eq(freq) & driver_mask]
        for raw_id in stream("joint_replica", "regime", slot).permutation(subset.index):
            key = dict(grid="regime", rho_id=int(raw_id), tenor=t, dir_a=a, dir_b=b,
                       **subset.loc[raw_id].to_dict())
            if key["instrument"] == "unavailable":
                continue
            w = fx_support(key)
            if w is not None and min(w.selection.sum(), (~w.selection).sum()) >= 2*w.width:
                yield key
                break
        else:
            raise RuntimeError(f"No supported FX comparison for slot {slot}")
    for slot, (kind, freq, label, t, a, b) in enumerate(TAIL_POOL):
        ok = tails.window.isin(BANDS) if label == "turn" else tails.window.eq(label)
        subset = tails[ok & tails.kind.eq(kind) & tails.freq.eq(freq)]
        slots = [(int(i), band) for i in subset.index
                 for band in ([subset.at[i, "window"]] if label == "turn" else BANDS)]
        for rank in stream("joint_replica", "tail", slot).permutation(len(slots)):
            raw_id, band = slots[rank]
            key = dict(grid="tail", rho_id=raw_id, tenor=t, dir_a=a, dir_b=b,
                       event_window=band, **subset.loc[raw_id].to_dict())
            if key["target"] == "unavailable":
                continue
            w = tail_support(key)
            if min(w.selection.sum(), (~w.selection).sum()) >= 2*w.width:
                yield key
                break
        else:
            raise RuntimeError(f"No supported tail comparison for slot {slot}")


def select():
    verify()
    OUT.mkdir(parents=True, exist_ok=True)
    cells = list(draw_keys())
    assert len(cells) == 25 and len({json.dumps(k, sort_keys=True) for k in cells}) == 25
    target = OUT / "selection.json"
    target.write_text(json.dumps(cells, indent=2, sort_keys=True) + "\n")
    print("Selected", len(cells), "SHA-256", digest(target))


def changes(x, gap, rate):
    """Calculate signed terminal changes. Preserve the 0.01 bp quote grid."""
    origin, final = x[:-gap], x[gap:]
    if not rate:
        return 100 * ((final - origin) / origin)
    scaled = np.rint(10000*x)
    tick = np.abs(scaled / 10000 - x) <= 8*np.finfo(float).eps
    valid = tick[gap:] & tick[:-gap]
    exact = ((scaled[gap:] - scaled[:-gap]) / 100) / 100
    return np.where(valid, exact, final-origin)


def fit_partner(values, target, rate):
    """Count directly above the strike at each iteration, without sorting."""
    unit = 100 if rate else 1
    side = 1 if np.sum(values >= .01/unit) >= np.sum(values <= -.01/unit) else -1
    fraction = lambda strike: np.count_nonzero(side * values >= strike/unit) / len(values)
    if fraction(.01) <= target:
        return side, .01
    start, end = 0., 200. if rate else 30.
    for _ in range(20):
        trial = (start + end) * .5
        err = fraction(trial) - target
        if err > 0:
            start = trial
        else:
            end = trial
        if abs(err) < .01:
            break
    return side, math.floor((start + end)*5 + .5)/10


def volatility_bins(x, t, rate, starts):
    delta = changes(x, 1, rate)
    paths = np.lib.stride_tricks.sliding_window_view(delta, t)[starts]
    sd = np.std(paths, axis=1, ddof=1)
    thresholds = np.percentile(sd, [20, 40, 60, 80], method="linear")
    return (sd[:, None] > thresholds).sum(axis=1)


def fx_hits(k, w):
    t = k["tenor"]
    x = market(k["pair"])
    x = x[x.index.dayofweek < 5]
    i = supported(x.index, t)
    target = np.mean(k["dir_a"] * changes(x.to_numpy(), t, False)[i] >= 5.)
    is_rate = k["instrument"].endswith("2Y")
    m = changes(w.right, t, is_rate)[w.index]
    side, strike = fit_partner(m, target, is_rate)
    idx = w.index[w.state]
    a = (k["dir_a"] * changes(w.left, t, False)[idx] >= 5.)
    b = (k["dir_b"] * m[w.state] >= strike / (100 if is_rate else 1))
    bins = 5*volatility_bins(w.left, t, False, idx) + volatility_bins(w.right, t, is_rate, idx)
    out = dict(strike_a=5., strike_b=strike, preferred_b=side, target_a=target)
    return a, b, bins, out


def print_hits(q, i, sign, threshold):
    """Publication-date slices. Strict support requires every selected issue."""
    if threshold is None:
        relevant = q.direction.to_numpy() == sign
    else:
        signed = q.value.to_numpy()
        relevant = sign * (signed - np.quantile(signed, threshold)) > 0
    good = q.eligible.to_numpy().astype(bool)
    matched = np.fromiter((any(relevant[a:b]) for a, b in i.T), dtype=bool)
    strict = np.fromiter((all(good[a:b]) for a, b in i.T), dtype=bool)
    return matched, strict


def check_publication_dates(w, is_official):
    """Cross-check each published window with scalar date comparisons."""
    arms = [w.left, w.right] if is_official else [w.left]
    for q, positions in arms:
        stamps = q.available.tolist()
        for j, start in enumerate(w.index):
            entry, expiry = w.clock[start], w.clock[start + w.width]
            lo, hi = bisect_right(stamps, entry), bisect_right(stamps, expiry)
            if (lo, hi) != tuple(positions[:, j]) or lo == hi:
                raise ValueError("Wrong publication interval")
            if not all(entry < stamp <= expiry for stamp in stamps[lo:hi]):
                raise ValueError("Publication outside the measured window")


def activity_hits(k, w):
    check_publication_dates(w, k["kind"] == "official")
    threshold = None if k["window"] in BANDS else int(k["window"][2:])/100
    a, strict = print_hits(*w.left, k["dir_a"], threshold)
    if k["kind"] == "official":
        notes, ix = w.right
        if k["target"].endswith(("_UNRATE", "_UNE")):
            notes = notes.assign(value=-notes.value)
        b, clock = print_hits(notes, ix, k["dir_b"], threshold or (.8 if k["dir_b"] > 0 else .2))
        strict &= clock
    else:
        rate = k["kind"] == "yield" or k["target"].endswith("2Y")
        m = changes(w.right, k["tenor"], rate)[w.index]
        b = k["dir_b"]*m >= (.25 if rate else 5.)
    return a, b, None, dict(n_eligible_cond=strict[w.selection].sum(),
                             n_eligible_ref=strict[~w.selection].sum())


def effective(joint, width):
    """Use a Bartlett lag sum instead of a running boxcar counter."""
    n, p = len(joint), joint.mean()
    if n < 2*width or p in (0., 1.):
        return NAN
    r = joint.astype(float) - p
    total = (r @ r) * width
    for lag in range(1, width):
        total += 2 * (width-lag) * (r[lag:] @ r[:-lag])
    return min(n, p*(1-p) * n**2 * width/total) if total > 0 else NAN


def jix(counts):
    """Input columns are number of windows, A hits, B hits and joint hits."""
    n, a, b, j = np.moveaxis(np.asarray(counts, dtype=np.int64), -1, 0)
    return np.stack([j/n, a*b/n**2, (j*n-a*b)/n**2], axis=-1)


def splitmix(seed, size):
    """Vector form of the 64-bit mixer that indexes the tab's redraws."""
    v = np.arange(1, size+1, dtype=np.uint64) * np.uint64(0x9e3779b97f4a7c15) + np.uint64(seed)
    v = (v ^ (v >> 30)) * np.uint64(0xbf58476d1ce4e5b9)
    v = (v ^ (v >> 27)) * np.uint64(0x94d049bb133111eb)
    return v ^ (v >> 31)


def blocks(matrix, uniforms, width):
    # Actual positions, with wraparound and truncated final block. The same
    # position is used for A, B and joint membership, as well as sample n.
    starts = (uniforms % np.uint64(len(matrix))).astype(int)
    indices = (starts[:, :, None] + np.arange(width)).reshape(len(starts), -1)[:, :len(matrix)]
    dates = indices % len(matrix)
    return np.column_stack([matrix[:, i][dates].sum(axis=1) for i in range(4)])


def intervals(matrix, cond, width, outside):
    n, nr = len(cond), int(cond.sum())
    old, new = matrix[~cond], matrix[cond]
    if min(nr, n-nr) < 2*width or not new[:, 1:3].any(axis=0).all():
        return [NAN]*4
    stem = SEED ^ (n << 32) ^ (nr << 12) ^ width
    l, r = math.ceil((n-nr)/width), math.ceil(nr/width)
    vec = splitmix(stem, B*(l+r)).reshape(B, -1)
    older = blocks(old, vec[:, :l], width)
    selected = blocks(new, vec[:, l:], width)
    difference = jix(selected) - jix(older if outside else older+selected)
    valid = selected[:, 1] > 0
    bounds = []
    for col in (0, 2):
        data = difference[valid, col]
        if len(data) < .8*B or np.ptp(data) == 0:
            bounds.extend([NAN]*2)
        else:
            bounds.extend(np.quantile(data, [.025, .975]))
    return bounds


def shift_draws(matrix, cond):
    """Direct circular reindexing. No FFT or production sampling helper."""
    n = len(cond)
    offsets = stream("joint_shift", n).integers(1, n, size=R)
    ids = np.flatnonzero(cond)
    return np.stack([matrix[(ids+int(offset)) % n].sum(axis=0) for offset in offsets])


def vol_draws(matrix, cond, bins):
    draws = np.zeros((R, 4), dtype=int)
    cls = matrix[:, 1] + 2 * matrix[:, 2]
    for i in range(25):
        mask = bins == i
        k = int(np.sum(mask & cond))
        if k == 0:
            continue
        counts = np.bincount(cls[mask], minlength=4)
        if k == counts.sum() or np.count_nonzero(counts) == 1:
            draws += matrix[mask & cond].sum(axis=0)
        else:
            rng = stream("joint_vol", i, k, *counts)
            samples = rng.multivariate_hypergeometric(counts, k, size=R, method="marginals")
            draws += samples @ np.array([[1,0,0,0], [1,1,0,0], [1,0,1,0], [1,1,1,1]])
    assert np.all(draws[:, 0] == cond.sum())
    return draws


def midrank(sample, obs):
    return 100 * (np.sum(sample < obs-EPS) + .5*np.sum(np.abs(sample-obs) <= EPS))/len(sample)


def rank_p(sample, obs):
    hits = min(np.sum(sample <= obs + EPS), np.sum(sample >= obs - EPS))
    return min(1., 2*(hits+1) / (len(sample)+1))


def estimate(k):
    tail = k["grid"] == "tail"
    w = (tail_support if tail else fx_support)(k)
    cond = w.selection
    a, b, bins, output = (activity_hits if tail else fx_hits)(k, w)
    assert len(a) == len(b) == len(cond)
    values = np.column_stack([np.ones(len(a), dtype=int), a, b, a & b])
    full = values.sum(axis=0)
    chosen = values[cond].sum(axis=0)
    reference = full-chosen if tail else full
    output.update(n_full=full[0], n_windows=chosen[0], n_ref=reference[0])
    for label, stats in (("full", full), ("cond", chosen), ("ref", reference)):
        if label != "ref":
            output.update({f"{letter}_{label}": val for letter, val in zip("abj", stats[1:])})
        output.update({f"{letter}_{label}": val for letter, val in zip("JIX", jix(stats))})
    joint = a & b
    output["neff_full"] = effective(joint, w.width)
    output["neff"] = effective(joint[cond], w.width)
    output["neff_ref"] = effective(joint[~cond], w.width) if tail else output["neff_full"]
    differences = jix(chosen) - jix(reference)
    output.update(dJ=differences[0], legs_pp=100*differences[1], correl_pp=100*differences[2])
    output.update(zip(("joint_lo", "joint_hi", "correl_lo", "correl_hi"),
                      intervals(values, cond, w.width, tail)))
    counts = shift_draws(values, cond) if tail else vol_draws(values, cond, bins)
    statistic = jix(counts)
    reference_draw = jix(full-counts) if tail else jix(full)
    contrast = statistic - reference_draw
    output.update(placebo_J=statistic[:, 0].mean(), placebo_X=statistic[:, 2].mean(),
                  placebo_pctl=midrank(statistic[:, 0], jix(chosen)[0]),
                  placebo_x_pctl=midrank(statistic[:, 2], jix(chosen)[2]),
                  p_j=rank_p(contrast[:, 0], differences[0]), p=rank_p(contrast[:, 2], differences[2]))
    return output


def measure():
    verify()
    path = OUT / "selection.json"
    cells = json.loads(path.read_text())
    guard(path, SAMPLE_SHA)
    records = [dict(k, **estimate(k)) for k in cells]
    target = OUT / "measured.csv"
    pd.DataFrame(records).to_csv(target, index=False, float_format="%.17g")
    print("Independent estimates", len(records), "SHA-256", digest(target))


# Compare the unrounded stage before publication. rho_id starts at zero in
# each v1 grid, and a tail quantile row can have several event bands.
COUNTS = ("n_full", "n_windows", "n_ref", "a_full", "b_full", "j_full",
          "a_cond", "b_cond", "j_cond")
POINTS = ("J_full", "I_full", "X_full", "J_cond", "I_cond", "X_cond",
          "J_ref", "I_ref", "X_ref", "dJ", "legs_pp", "correl_pp")
BOOT = ("joint_lo", "joint_hi", "correl_lo", "correl_hi")
NULL = ("placebo_J", "placebo_X", "placebo_pctl", "placebo_x_pctl", "p_j", "p")
OVERLAP = ("neff_full", "neff", "neff_ref")
DETAIL = dict(regime=("strike_a", "strike_b", "preferred_b", "target_a"),
              tail=("n_eligible_cond", "n_eligible_ref"))
ATOL, NEFF_ATOL = 1e-11, 1e-8


def rowkey(row):
    return tuple(row[name] for name in KEY) + (row.get("event_window", ""),)


def lookup(path, sample):
    """Read the requested rows. Missing or duplicated cells fail the audit."""
    ids = {key[0] for key in sample}
    matches = {}
    with path.open(newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
        loc = header.index("rho_id")
        for fields in reader:
            if fields[loc] not in ids:
                continue
            item = dict(zip(header, fields, strict=True))
            key = rowkey(item)
            if key in sample:
                if key in matches:
                    raise ValueError(f"Duplicate {key} in {path}")
                matches[key] = item
    if matches.keys() != sample:
        raise ValueError(f"Missing rows {sample - matches.keys()} in {path}")
    return matches


def inspect_cell(row, actual):
    errors = {}
    grid = row["grid"]
    fields = COUNTS + POINTS + BOOT + NULL + OVERLAP + DETAIL[grid]
    missing = 0
    largest = {"neff": 0., "other": 0.}
    if actual["status"] != V2["status"]:
        errors["status"] = actual["status"]
    for name in fields:
        lhs, rhs = row[name], actual[name]
        # The two staging writers serialise an undefined estimate as either
        # an empty field or the IEEE NaN token. Preserve missing versus zero.
        if rhs.lower() == "nan":
            rhs = ""
        if lhs == rhs == "":
            missing += 1
            continue
        if lhs != "" and rhs != "":
            d = abs(float(lhs) - float(rhs))
            group = "neff" if name in OVERLAP else "other"
            tol = NEFF_ATOL if name in OVERLAP else ATOL
            if name in COUNTS or name.startswith("n_") or name == "preferred_b":
                tol = 0.
            largest[group] = max(largest[group], d)
            if d <= tol:
                continue
        errors[name] = dict(replica=lhs, study=rhs)
    detail = dict(status=V2["status"], grid=grid, **{k: row[k] for k in KEY},
                  event_window=row["event_window"], leg_a=row["pair"] or row["series"],
                  leg_b=row["instrument"] or row["target"], freq=row["freq"],
                  condition=row["regime"] or row["window"], n_windows=row["n_windows"],
                  n_ref=row["n_ref"], fields=len(fields), both_blank=missing,
                  max_error=f"{largest['other']:.3g}", max_neff_error=f"{largest['neff']:.3g}",
                  differences=" ".join(errors), check="FAIL" if errors else "PASS")
    return detail, errors


def comparison(rows, path):
    expected = {rowkey(row) for row in rows}
    if len(rows) != len(expected):
        raise ValueError("Duplicate keys in replica")
    actual = lookup(path, expected)
    for row in rows:
        yield inspect_cell(row, actual[rowkey(row)])


def compare():
    verify()
    measured = OUT / "measured.csv"
    keys = OUT / "selection.json"
    guard(keys, SAMPLE_SHA)
    with measured.open(newline="") as f:
        records = list(csv.DictReader(f))
    selection = json.loads(keys.read_text())
    if len(records) != 25:
        raise ValueError("Expected 25 preselected estimates")
    for frozen, row in zip(selection, records, strict=True):
        if any(str(val) != row[key] for key, val in frozen.items()):
            raise ValueError("Measurement differs from the locked selection")
    checks = []
    failures = {}
    for grid in ("regime", "tail"):
        cohort = [row for row in records if row["grid"] == grid]
        for detail, errors in comparison(cohort, BASE / f"{grid}.csv"):
            checks.append(detail)
            if errors:
                failures[len(checks)] = errors
    (OUT / "differences.json").write_text(json.dumps(failures, indent=2) + "\n")
    with (HERE / "joint_replication.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(checks[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(checks)
    result = "FAIL" if failures else "PASS"
    text = ["# Independent replication of joint hit rates\n",
            f"**DESCRIPTIVE · {result}** · {len(checks)-len(failures)}/{len(checks)} comparisons. "
            "See [the audit by cell](joint_replication.csv).\n",
            "| Grid | Passed | Numeric fields | Paired missing fields | Max error excluding effective n "
            "| Max effective n error |",
            "|---|---:|---:|---:|---:|---:|"]
    for grid in ("regime", "tail"):
        sub = [d for d in checks if d["grid"] == grid]
        passed = sum(d["check"] == "PASS" for d in sub)
        blanks = sum(d["both_blank"] for d in sub)
        total = sum(d["fields"] for d in sub)
        err = max(float(d["max_error"]) for d in sub)
        ne = max(float(d["max_neff_error"]) for d in sub)
        text.append(f"| {grid} | {passed}/{len(sub)} | {total-blanks} | {blanks} | {err:.3g} | {ne:.3g} |")
    text.append(f"""
The [independent Python implementation](joint_replication.py) follows the [v2 definitions](definitions_v2.md)
and imports no C08 or Hybrid estimators. It uses the frozen market histories, releases, event dates,
v1 identifiers and state labels. Data acquisition, state construction, the other grids and the
study-wide screen are outside this check.

- **Sampling used eligibility alone.** Each slot has a separate PCG64 permutation with seed {SEED}.
  Take the first eligible v1 key with at least two block widths inside and outside. Slots cover
  both tenors and all four sign combinations, daily and weekly FX, activity turns and large moves
  versus FX, equities, yields and monthly or quarterly releases. Zero hits and missing intervals
  stay in the sample.
- **The replica rebuilt trading calendars, publication windows, event masks and FX strikes.**
  Every included release must fall after entry and by expiry. Checks cover counts, release timing
  eligibility, J, I, X, signed attribution, effective n via a Bartlett lag sum, {B} paired block
  draws using explicit positions and {R:,} placebos using joint volatility bins or direct shifts.
  Both placebo means, percentiles and unadjusted rank probabilities enter the comparison.
  Assigned publication lags remain subject to the v1 caveats.
- **The audit uses unrounded study rows.** Counts and preferred signs must match exactly.
  Absolute tolerances are {NEFF_ATOL:g} for effective n and {ATOL:g} for other estimates.
  Empty fields and NaN both denote missing estimates. A numeric zero never matches a missing value.
- **To replay the audit**, run `python joint_replication.py` here with the frozen inputs and
  staging grids in `.cache`. The stages `select` and `measure` save independent estimates before
  `compare` opens the two study grids. Run `python -m unittest test_joint_replication` for
  [synthetic boundary tests](test_joint_replication.py).

SHA-256 of selected keys `{digest(keys)}`

SHA-256 of independent estimates `{digest(measured)}`""")
    (HERE / "joint_replication.md").write_text("\n".join(text) + "\n")
    print("\n".join(text[:6]))
    if failures:
        raise RuntimeError(f"See {OUT / 'differences.json'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    tasks = {"select": select, "measure": measure, "compare": compare}
    parser.add_argument("stage", choices=["all", *tasks], nargs="?", default="all")
    mode = parser.parse_args().stage
    for task, function in tasks.items():
        if mode in ("all", task):
            function()
