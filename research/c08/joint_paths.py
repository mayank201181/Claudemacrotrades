"""C08 v2, event time. Trailing-year matured joint rates around separate dated turns.

Default run builds paths.csv and paths/curves.npz under .cache/joint/.
Use --replay to verify both hashes or --charts to rebuild the offline viewer
and PNGs in .cache/joint/paths/. The optional --event ID export contains
individual dated paths with counts and derived rates, never prices.
Use --event-chart ID to draw those individual paths and their median.
"""
from __future__ import annotations

import argparse
import atexit
import base64
import ctypes
from functools import lru_cache
import gzip
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
import pandas as pd

from snapshots import REPO, END, CACHE, SEED, DRAWS, STUDY

sys.path.insert(0, str(REPO))
from hybrid import attention, evolving
from panel import CALENDAR, LOCAL, KEY
from positioning import FX
from regimes import CURRENCIES
from turning import candidates, groups, random_indices

FOLDER = CACHE / "joint" / "paths"
TABLE = FOLDER.parent / "paths.csv"
MONTHS = np.arange(-6, 7)
SIDES = [(1, 1), (1, -1), (-1, 1), (-1, -1)]
DRIVERS = ("US2Y", "SPX", "local_equity", "BRENT", "GOLD")
TENORS = (21, 63)
EPS = 1e-12
LABELS = ["pair", "driver", "tenor", *KEY, "dir_a", "dir_b"]
OTHERS = ("neff neff_full J_full J_cond dJ I_full I_cond X_full X_cond legs_pp correl_pp "
          "placebo_dJ placebo_dX placebo_pctl placebo_x_pctl joint_lo joint_hi correl_lo correl_hi p").split()
SIZES = ("n_events n_free n_years n_controls n_windows n_unique n_windows_full n_unique_full n_boot").split()


def unix(dates):
    return pd.DatetimeIndex(dates).to_numpy(dtype="datetime64[D]").astype("int64")


@lru_cache(None)
def anniversaries():
    """Calendar anniversaries, never rolling forward to a later trading day."""
    dates = np.column_stack([unix(CALENDAR + pd.DateOffset(months=int(m))) for m in MONTHS])
    at = dates - unix(CALENDAR)[0]
    # A final sentinel slot receives all out-of-bounds dates.
    return np.where((at < 0) | (at >= len(CALENDAR)), len(CALENDAR), at).astype("int32")


def spans(starts, expiries, tenor, grid=CALENDAR):
    """For each daily cutoff, rows starting within a year and already mature."""
    starts, expiries, grid = map(pd.DatetimeIndex, (starts, expiries, grid))
    if not (len(starts) == len(expiries) and starts.is_monotonic_increasing and starts.is_unique
            and expiries.is_monotonic_increasing and expiries.is_unique and (starts < expiries).all()):
        raise ValueError("Market windows must be strictly chronological")
    lo = starts.searchsorted(grid - pd.DateOffset(years=1))
    hi = expiries.searchsorted(grid, side="right")
    ok = (hi - lo >= 2 * tenor) & (grid <= END)
    if len(expiries):
        ok &= unix(grid) - unix(expiries)[np.maximum(hi - 1, 0)] <= 7
    return np.column_stack((lo, hi)), ok


def _reusable_bits(seed, n):
    """Call the original Hybrid generator, exposing only its random words to NumPy."""
    out = np.empty(n, "uint64")
    _bridge()(seed, n, out)
    return out


@lru_cache(None)
def _bridge():
    FOLDER.mkdir(parents=True, exist_ok=True)
    source = Path(evolving.__file__).with_name("evolving_kernel.cpp")
    # Existing kernel exports cohort_stats only. The binding below lets every
    # repeated membership share the same random weight, including across sides.
    binding = b"""
    extern "C" void words(uint64_t seed, int n, uint64_t *out) {
        Generator g{seed};
        for (int i=0; i<n; ++i) out[i] = g.next();
    }
    """
    with tempfile.TemporaryDirectory(dir=FOLDER) as tmp:
        name = Path(tmp) / "words.so"
        subprocess.run([os.getenv("CXX", "c++"), "-std=c++17", "-O3", "-fPIC", "-shared",
                        "-include", str(source), "-x", "c++", "-", "-o", str(name)],
                       input=binding, check=True)
        fn = ctypes.CDLL(str(name)).words
        fn.argtypes = [ctypes.c_uint64, ctypes.c_int, np.ctypeslib.ndpointer(
            dtype=np.uint64, flags="C_CONTIGUOUS")]
        fn.restype = None
        return fn


def block_starts(n, tenor, draws=evolving.DRAW_COUNT):
    seed = SEED ^ (n << 32) ^ (n << 12) ^ tenor
    blocks = (n + tenor - 1) // tenor
    return (_reusable_bits(seed, draws * blocks) % n).reshape(draws, blocks).astype("int64")


def circular(n, tenor, draws=evolving.DRAW_COUNT):
    """Dated multiplicities. Each circular block is paired, truncated at n."""
    starts = block_starts(n, tenor, draws)
    ends = (starts + np.minimum(tenor, n - np.arange(0, n, tenor)))
    change = np.zeros((draws, n + 1), dtype="int16")
    row = np.arange(draws)[:, None]
    np.add.at(change, (row, starts), 1)
    np.add.at(change, (row, ends % n), -1)
    change[:, 0] += (ends >= n).sum(axis=1)
    weights = change[:, :n].cumsum(axis=1, dtype="int16").T
    assert (weights >= 0).all() and (weights.sum(axis=0) == n).all()
    return weights


def cumulative(values):
    return np.concatenate((np.zeros_like(values[:1], dtype=int), values.cumsum(axis=0)))


def counts(c, bounds):
    return c[bounds[..., 1]] - c[bounds[..., 0]]


def rates(z):
    """Last dimension is n, then nA, nB, nJ by side. Return J and X."""
    first = z[..., :1, None]
    marginal = z[..., 1:].reshape(*z.shape[:-1], -1, 3) / first
    j = marginal[..., 2]
    x = j - marginal[..., 0] * marginal[..., 1]
    return np.stack((j, x), axis=-1)


def paired_prefix(values, weights):
    """Cumulative counts under shared draws, time x draws x measures."""
    n, draws = weights.shape
    dtype = "int16" if n <= 32767 else "int32"
    out = np.zeros((n + 1, draws, values.shape[1]), dtype)
    for k, v in enumerate(values.T):
        np.cumsum(v[:, None] * weights, axis=0, dtype=dtype, out=out[1:, :, k])
    return out


def intervals(prefix, bounds):
    """Recompute each event's proportions at its two endpoints before averaging."""
    sampled = counts(prefix, bounds)
    good = (sampled[..., 0] > 0).all(axis=(0, 1))
    size = int(good.sum())
    width = (sampled.shape[-1] - 1) // 3
    if size < .8 * len(good):
        return size, np.full((width, 2, 2), np.nan)
    estimates = rates(sampled[:, :, good, :])
    changes = (estimates[:, 1] - estimates[:, 0]).mean(axis=0)
    result = np.quantile(changes, [.025, .975], axis=0).transpose(1, 2, 0)
    result[np.ptp(changes, axis=0) <= EPS] = np.nan
    return size, result


@lru_cache(1)
def init_kernel():
    atexit.register(evolving._kernel().tempdir.cleanup)


def depth(values, intervals_, tenor):
    """Total exposures, de-duplicated windows and joint-HR HAC depth per side."""
    gap = np.zeros(len(values) + 1, int)
    np.add.at(gap, intervals_[:, 0], 1)
    np.add.at(gap, intervals_[:, 1], -1)
    weight = np.cumsum(gap)[:-1]
    unique = values[weight > 0, 1:].reshape(-1, (values.shape[1] - 1) // 3, 3)
    init_kernel()
    eff = [evolving.cohort_stats(a, b, [0], tenor, SEED)[0, 4] for a, b, _ in unique.transpose(1, 2, 0)]
    return int(weight.sum()), len(unique), np.asarray(eff)


def columns(panels):
    """Align all four signed contracts. Do not collapse different partner strikes."""
    reference = panels[SIDES[0]]
    rows = [np.ones(len(reference), dtype="uint8")]
    for side in SIDES:
        x = panels[side]
        if not x.index.equals(reference.index) or not x.expiry.equals(reference.expiry):
            raise ValueError("Directional calendars differ")
        if x[["a", "b"]].isna().any().any() or not x[["a", "b"]].isin([True, False]).all().all():
            raise ValueError("Missing or malformed hit flag")
        a, b = (x[col].to_numpy(dtype="uint8") for col in ("a", "b"))
        rows.extend([a, b, a & b])
    return reference.index, pd.DatetimeIndex(reference.expiry), np.column_stack(rows)


class Tape:
    """All data for one quote, companion and tenor."""
    def __init__(self, panels, tenor):
        self.tenor = tenor
        self.starts, self.ends, self.values = columns(panels)
        self.bounds, self.active = spans(self.starts, self.ends, tenor)
        self.prefix = cumulative(self.values)
        # Allocate the bootstrap panel lazily if a usable event is found.
        self._redraw = None
        self.good = np.r_[self.active, False][anniversaries()].all(axis=1)
        self.point = np.full((len(CALENDAR), 4, 2), np.nan)
        if self.active.any():
            self.point[self.active] = rates(counts(self.prefix, self.bounds[self.active]))

    def redraw(self):
        if self._redraw is None:
            self._redraw = paired_prefix(self.values, circular(len(self.values), self.tenor))
        return self._redraw


def relevant(pair, key):
    eco, family, symbol, _ = key
    if family == "policy":
        return eco == CURRENCIES[pair] or symbol == "Fed"
    if family in ("equity10", "equity15"):
        return eco == CURRENCIES[pair] or symbol == "SPX"
    return family == "fx" and symbol == pair and eco == CURRENCIES[pair]


@lru_cache(None)
def event_choices():
    return {key: frame[["date", "known"]].copy() for key, frame in groups()
            if key[1] in ("policy", "equity10", "equity15", "fx")}


@lru_cache(None)
def pool(key):
    dates, states = candidates(key, False)
    table = event_choices()[key]
    ix = CALENDAR.get_indexer(dates)
    keep = (states != "") & (ix >= 0)
    return dates[keep], states[keep], ix[keep], dates.isin(table.date)[keep]


def select(key, tape):
    dates, states, ix, actual = pool(key)
    use = tape.good[ix]
    return dates[use], states[use], ix[use], actual[use]


def skeleton(label, key, n_calendar, code):
    return [dict(status=STUDY, **dict(zip(LABELS, (*label, *key, *side))),
                 n_calendar=n_calendar, **{k: 0 for k in SIZES},
                 **{k: np.nan for k in OTHERS}, reason=code) for side in SIDES]


def summary(tape, key, label, data):
    """Attribution from -6 months to the turn, with complete matched paths."""
    dates, states, ix, mask = data
    n_calendar = len(event_choices()[key])
    if not mask.any():
        reason = ("no_event" if not n_calendar else
                  "no_contract" if not len(tape.starts) else "no_complete_path")
        return skeleton(label, key, n_calendar, reason), None

    observed = anniversaries()[ix[mask]]
    b = tape.bounds[observed]
    endpoint = b[:, [0, 6]]
    jx = tape.point[observed].mean(axis=0)
    change = jx[6] - jx[0]
    n0, u0, eff0 = depth(tape.values, endpoint[:, 0], tape.tenor)
    n1, u1, eff1 = depth(tape.values, endpoint[:, 1], tape.tenor)
    n_boot, ci = intervals(tape.redraw(), endpoint)

    draw, free, years, controls = random_indices(
        dates, states, mask, ("joint_path", *label, *key))
    assert draw.shape == (DRAWS, len(observed))
    # Exact mean path of all draws, avoiding a 1000 x events x 13 x sides cube.
    weights = np.bincount(draw.ravel(), minlength=len(ix))
    sampled = np.flatnonzero(weights)
    support = tape.point[anniversaries()[ix[sampled]]]
    matched = np.average(support, weights=weights[sampled], axis=0)
    sim = (tape.point[ix] - tape.point[anniversaries()[ix, 0]])[draw].mean(axis=1)
    np.testing.assert_allclose(sim.mean(axis=0), matched[6] - matched[0], atol=2e-12, rtol=0)
    # Midranks count floating ties exactly as the Hybrid monthly percentile.
    sim = np.where(abs(sim - change) <= EPS, change, sim)
    tails = np.minimum((sim <= change).sum(axis=0), (sim >= change).sum(axis=0))
    p = np.minimum(1., 2 * (tails + 1) / (DRAWS + 1))
    good = len(observed) >= 5 and free >= 5 and years >= 5
    rows = skeleton(label, key, n_calendar, "" if good else "thin")
    for si, row in enumerate(rows):
        j0, x0 = jx[0, si]
        j1, x1 = jx[6, si]
        dj, dx = change[si]
        pj, px = (attention._percentile(sim[:, si, k].tolist(), float(change[si, k]))
                  for k in (0, 1))
        row.update(n_events=len(observed), n_free=free, n_years=years, n_controls=controls,
                   n_windows=n1, n_unique=u1, neff=eff1[si], n_windows_full=n0,
                   n_unique_full=u0, neff_full=eff0[si], n_boot=n_boot,
                   J_full=j0, J_cond=j1, dJ=dj, I_full=j0 - x0, I_cond=j1 - x1,
                   X_full=x0, X_cond=x1, legs_pp=100 * (dj - dx), correl_pp=100 * dx,
                   placebo_dJ=matched[6, si, 0] - matched[0, si, 0],
                   placebo_dX=matched[6, si, 1] - matched[0, si, 1],
                   placebo_pctl=pj, placebo_x_pctl=px,
                   joint_lo=ci[si, 0, 0], joint_hi=ci[si, 0, 1],
                   correl_lo=ci[si, 1, 0], correl_hi=ci[si, 1, 1],
                   p=p[si, 1] if good else np.nan)
    # Cached event-level counts are sufficient to recreate every plotted line.
    archive = dict(annual=counts(tape.prefix, b), dates=ix[mask],
                   curve=np.concatenate((jx, matched), axis=-1))
    return rows, archive


def specs():
    for pair in FX:
        keys = sorted(k for k in event_choices() if relevant(pair, k))
        for driver in DRIVERS:
            if driver == "local_equity" and LOCAL[CURRENCIES[pair]][1] == "SPX":
                continue
            for tenor in TENORS:
                yield (pair, driver, tenor), keys


def verify():
    from joint_freeze import verify_v2
    verify_v2()


def calculate(replay=False):
    """Write the full table and the fixed-count archive for arbitrary path lookup."""
    verify()
    from joint_market import contracts
    FOLDER.mkdir(parents=True, exist_ok=True)
    destination = FOLDER / "replay.csv" if replay else TABLE
    curvename = FOLDER / ("replay.npz" if replay else "curves.npz")
    rows, hist, curves, events = [], [], [], []
    prior = ""
    for label, keys in specs():
        if label[0] != prior:
            prior = label[0]
            print("Joint trajectories", prior, len(rows), flush=True)
        tape = Tape(contracts(*label), label[2])
        for key in keys:
            rec, archive = summary(tape, key, label, select(key, tape))
            if archive is not None:
                group = len(rows) // len(SIDES)
                curves.append(archive["curve"])
                h = archive["annual"]
                hist.append(h)
                events.extend((group, int(day)) for day in archive["dates"])
            rows.extend(rec)
        del tape
    table = pd.DataFrame(rows)
    table.insert(1, "path_id", np.arange(len(table)))
    assert not table.duplicated(LABELS).any()
    assert (table.iloc[::len(SIDES)].n_events > 0).sum() == len(curves)
    assert table.n_events.sum() == len(events) * len(SIDES)
    assert len(table) == 4 * sum(len(keys) for _, keys in specs())
    table.to_csv(destination, index=False)
    points = np.concatenate(hist)
    assert points.max() <= np.iinfo("uint16").max
    np.savez_compressed(curvename, counts=points.astype("uint16"),
                        events=np.array(events, "int64"), curves=np.stack(curves))
    print("Rows", len(rows), "supported", table.J_cond.count(),
          "testable", table.p.count(), "event memberships", len(events), flush=True)
    if replay:
        from snapshots import sha
        assert sha(destination) == sha(TABLE)
        assert sha(curvename) == sha(FOLDER / "curves.npz")
        print("Byte-for-byte replay", sha(TABLE), sha(curvename), flush=True)
    return table


def lookup(path_id, frame, history):
    """Recover each dated event, its recognition and the matched mean path."""
    if path_id < 0 or path_id >= len(frame):
        raise ValueError("Unknown path_id")
    row = frame.iloc[path_id]
    assert row.path_id == path_id
    if pd.isna(row.J_cond):
        raise ValueError(f"No complete paths for this cell ({row.reason})")
    group, side = divmod(path_id, len(SIDES))
    events = history["events"]
    use = events[:, 0] == group
    idx = events[use, 1]
    # Every group is contiguous and in chronological order.
    chart = np.searchsorted(np.unique(events[:, 0]), group)
    known = event_choices()[tuple(row[k] for k in KEY)].set_index("date").known
    dates = CALENDAR[idx]
    n = len(dates)
    y = history["counts"][use, :, :].astype(int)
    k = 1 + 3 * side
    z = y[:, :, [0, k, k + 1, k + 2]]
    rr = rates(z)[:, :, 0, :]
    control = history["curves"][chart, :, side, :]
    np.testing.assert_allclose(rr.mean(axis=0), control[:, :2], atol=1e-12)
    result = pd.DataFrame({
        "status": STUDY, "path_id": path_id,
        **{k: row[k] for k in LABELS},
        "date": dates.repeat(len(MONTHS)),
        "known": known.loc[dates].to_numpy().repeat(len(MONTHS)),
        "offset_month": np.tile(MONTHS, n),
        "cutoff": CALENDAR[anniversaries()[idx].ravel()],
        "n_windows": z[..., 0].ravel(),
        "a_hits": z[..., 1].ravel(), "b_hits": z[..., 2].ravel(),
        "joint_hits": z[..., 3].ravel(),
        "J": rr[..., 0].ravel(), "I": (rr[..., 0] - rr[..., 1]).ravel(),
        "X": rr[..., 1].ravel(),
        "matched_mean_J": np.tile(control[:, 2], n),
        "matched_mean_X": np.tile(control[:, 3], n)
    })
    assert len(result) == int(row.n_events) * len(MONTHS)
    return result


def example_ids(table):
    ok = table[(table.n_events >= 5) & (table.n_free >= 5) & (table.n_years >= 5)
               & (table.neff >= 8) & (table.neff_full >= 8)
               & table.joint_lo.notna() & table.correl_lo.notna()]
    rising = ok.dJ > EPS
    x = ok.correl_pp / 100
    i = ok.legs_pp / 100
    positive = ok[rising & (x > EPS) & (x > i + EPS)]
    legs = ok[rising & (x <= EPS)]
    result = []
    for title, options, metric in [("Correl-led", positive, "correl_pp"), ("Legs only", legs, "dJ")]:
        if len(options):
            options = options.sort_values([metric, "path_id"], ascending=[False, True])
            result.append((title, int(options.iloc[0].path_id)))
    if not result and table.J_cond.notna().any():
        result.append(("Illustration", int(table.loc[table.J_cond.notna(), "path_id"].iloc[0])))
    return result


def trajectories(table, archive):
    """Shape [supported row, month, (J, X, control J, control X)]."""
    valid = table.J_cond.notna().to_numpy()
    assert (valid.reshape(-1, 4) == valid[::4, None]).all()
    paths = archive["curves"].transpose(0, 2, 1, 3).reshape(-1, 13, 4)
    np.testing.assert_allclose(paths[:, 6, 0], table.J_cond[valid], atol=1e-13)
    np.testing.assert_allclose(paths[:, 0, 0], table.J_full[valid], atol=1e-13)
    np.testing.assert_allclose(paths[:, 6, 1], table.X_cond[valid], atol=1e-13)
    np.testing.assert_allclose(paths[:, 0, 1], table.X_full[valid], atol=1e-13)
    return paths


def driver_name(pair, driver):
    return LOCAL[CURRENCIES[pair]][1] if driver == "local_equity" else driver


def event_name(eco, fam, instr, event):
    depth = " 10%" if fam == "equity10" else " 15%" if fam == "equity15" else ""
    return f"{eco} · {instr}{depth} · {event.replace('_', ' ')}"


def direction(sign):
    return "up" if sign == 1 else "down"


def pp(rate):
    return ("0.00" if abs(rate) < .00005 else f"{100*rate:+.2f}").replace("-", "−")


def png(path, row, title, series, events=None):
    """A two-panel printed example. The standalone viewer holds all estimates."""
    from PIL import Image, ImageDraw, ImageFont
    k = 2
    height = 408
    if events is not None:
        dates = events.loc[events.offset_month == 0, "date"].dt.strftime("%Y-%m-%d").tolist()
        height += 39 + 20*((len(dates) + 7)//8)
    image = Image.new("RGB", (940*k, height*k), "white")
    draw = ImageDraw.Draw(image)
    ink, body, muted, linecol = "#142D43", "#314C61", "#586C7A", "#DAE3EA"
    teal, ochre = "#00796A", "#A14316"

    @lru_cache(None)
    def font(size, bold):
        for stem in ("liberation/LiberationSans", "liberation2/LiberationSans", "dejavu/DejaVuSans"):
            part = "-Bold" if bold else ("" if stem.startswith("dejavu") else "-Regular")
            f = Path("/usr/share/fonts/truetype") / f"{stem}{part}.ttf"
            if f.is_file():
                return ImageFont.truetype(str(f), size*k)
        raise FileNotFoundError("Install Liberation Sans or DejaVu Sans")

    def put(x, y, s, size=13, color=body, align="lm", bold=False):
        draw.text((x*k, y*k), str(s), font=font(size, bold), anchor=align, fill=color)

    def line(x1, y1, x2, y2, color=linecol, width=1):
        draw.line((x1*k, y1*k, x2*k, y2*k), fill=color, width=int(width*k))

    def dot(x, y, c, r=3):
        draw.ellipse(((x-r)*k, (y-r)*k, (x+r)*k, (y+r)*k), fill=c)

    def curve(xs, ys, c, dashed=False, width=2.5):
        for l in range(1, len(xs)):
            x, y = xs[l-1], ys[l-1]
            dx, dy = xs[l] - x, ys[l] - y
            if dashed:
                for step in range(4):
                    a, b = step / 4, (step + .55) / 4
                    line(x+dx*a, y+dy*a, x+dx*b, y+dy*b, c, 1.5)
            else:
                line(x, y, xs[l], ys[l], c, width)

    driver = driver_name(row.pair, row.driver)
    sizes = strikes(row.pair, row.driver, int(row.tenor))
    leg = sizes[1 if row.dir_a == 1 else 2]
    put(24, 24, f"{row.pair} {direction(row.dir_a)} {sizes[0]}  ×  {driver} {direction(row.dir_b)} {leg}"
        f"   ·   {row.tenor} sessions", 20, ink, bold=True)
    put(916, 23, f"DESCRIPTIVE    /    PATH {int(row.path_id)}", 12, muted, "rm", True)
    put(24, 51, event_name(*[row[x] for x in KEY]), 15, body)
    put(916, 51, f"{int(row.n_events)} complete events   ·   {int(row.n_years)} with multiyear controls",
        13, muted, "rm")
    line(24, 72, 916, 72)
    for panel, (name, color) in enumerate([("J   Joint hit rate", teal), ("X   Excess over independence", ochre)]):
        x0 = panel*457 + 73
        x1 = x0 + 381
        y0, y1 = 118, 253
        points = 100 * series[:, [panel, panel+2]]
        top, bottom = np.max(points), min(0., np.min(points))
        if events is not None:
            traces = events.pivot(index="date", columns="offset_month", values=("J", "X")[panel])
            traces = 100 * traces.loc[:, MONTHS].to_numpy()
            top = max(top, np.max(traces), 0)
            bottom = min(bottom, np.min(traces))
        step = next(v for v in (.1, .2, .5, 1., 2., 5., 10., 15., 20., 25., 50.)
                    if (top-bottom)/v <= 4)
        top = np.ceil(top / step) * step
        bottom = np.floor(bottom / step) * step
        if panel == 1:
            top = max(top, 0)
        if top <= bottom:
            top = bottom + step

        def y(v):
            return y1 - (v-bottom)/(top-bottom)*(y1-y0)

        xs = np.linspace(x0, x1, 13)
        put(x0-49, 95, name, 15, color, bold=True)
        for v in np.arange(bottom, top+.1*step, step):
            line(x0, y(v), x1, y(v), "#ACBDC7" if abs(v) < 1e-9 else linecol)
            suffix = "%" if panel == 0 else ""
            put(x0-10, y(v), f"{round(float(v), 2):g}{suffix}", 11, muted, "rm")
        for pos in range(0, 13, 3):
            put(xs[pos], y1+17, "Turn" if pos == 6 else f"{pos-6:+d}", 12,
                ink if pos == 6 else muted, "mm", pos == 6)
        line(xs[6], y0, xs[6], y1, "#95A7B2")
        if events is None:
            curve(xs, y(points[:, 1]), muted, True)
            curve(xs, y(points[:, 0]), color)
            for pos in (0, 6, 12):
                dot(xs[pos], y(points[pos, 0]), color, 3.5)
        else:
            for trace in traces:
                curve(xs, y(trace), "#AABEC9", width=1)
            curve(xs, y(points[:, 1]), muted, True)
            curve(xs, y(np.median(traces, axis=0)), color)
            for pos in range(13):
                dot(xs[pos], y(points[pos, 0]), ink, 2.4)
    put(24, 302, f"{title}    ·    −6 months to turn", 14, ink, bold=True)
    put(914, 302, f"ΔJ   {pp(row.dJ)} pp       =       Legs   {pp(row.legs_pp/100)} pp"
        f"       +       Correl   {pp(row.correl_pp/100)} pp", 14, ink, "rm", True)
    line(24, 322, 916, 322)
    eff = f"{row.neff:.1f}" if np.isfinite(row.neff) else "undefined"
    put(24, 365, f"At the turn, {int(row.n_windows):,} window appearances, {int(row.n_unique):,} unique and effective n {eff}."
        " X is in percentage points.")
    if events is None:
        put(24, 342, f"Months from the dated event. Solid lines average trailing-year rates. Dashes show matched dates ({DRAWS:,} draws).")
        put(24, 388, f"Matched ΔX   {pp(row.placebo_dX)} pp.    Selected extreme. Events may be dated later. Repeated episodes and overlapping windows limit inference.", 12, muted)
    else:
        put(24, 342, f"Thin lines show individual events. Heavy lines mark medians, dots mark means and dashes show matched means ({DRAWS:,} draws).")
        flag = "Thin support. " if row.reason == "thin" else ""
        put(24, 388, f"Matched ΔX   {pp(row.placebo_dX)} pp.    {flag}Events may be confirmed later. Repeated episodes and overlapping windows limit inference.", 12, muted)
        line(24, 406, 916, 406)
        put(24, 425, "Dated turns included in all 13 monthly observations", 13, ink, bold=True)
        for i, date in enumerate(dates):
            put(24 + 112*(i % 8), 446 + 20*(i // 8), date, 12, muted)
    image = image.resize((940, height), Image.Resampling.LANCZOS)
    image.quantize(colors=48, dither=Image.Dither.NONE).save(path, optimize=True)


def strikes(pair, driver, tenor):
    from joint_market import contracts
    panels = contracts(pair, driver, tenor)
    ans = []
    for s in (1, -1):
        attrs = panels[s, 1].attrs
        size = attrs["strike_b"]
        ans.append(f"{size:g}{attrs['unit_b']}" if np.isfinite(size) else "—")
    return [f"{attrs['strike_a']:g}%", *ans]


def stream(paths, units):
    """0.05 pp chart precision. Separate byte planes improve offline compression."""
    scaled = np.rint(paths * units).astype(np.int32)
    delta = np.diff(scaled, axis=1, prepend=0).transpose(2, 0, 1)
    if not np.isfinite(paths).all() or abs(delta).max() > np.iinfo(np.int16).max:
        raise ValueError("Invalid chart values")
    words = np.ascontiguousarray(delta, dtype="<i2")
    return words.view("u1").reshape(-1, 2).T.tobytes()


def category(dj, dx):
    if dj < -EPS:
        return "J fell"
    if dj <= EPS:
        return "J flat"
    if dx <= EPS:
        return "Legs only"
    return "Correl-led" if dx > dj - dx + EPS else "Legs-led"


def dated_counts(table,history):
    """Each contract × calendar cutoff once. Encode exact counts by first differences."""
    contract = table.iloc[::4].groupby(["pair","driver","tenor"],sort=False).ngroup().to_numpy()
    group,day = history["events"].T
    keys = contract[group,None]*len(CALENDAR)+anniversaries()[day]
    _,first,ids = np.unique(keys.ravel(),return_index=True,return_inverse=True)
    all_points = history["counts"].reshape(-1,13)
    compact = all_points[first]
    np.testing.assert_array_equal(compact[ids],all_points)
    # A's event indicator repeats for the mirror strike on B.
    np.testing.assert_array_equal(compact[:,[1,7]],compact[:,[4,10]])
    keep = np.delete(compact,[4,10],axis=1)
    if keep.max()>255 or keep[:,0].min()<1:
        raise ValueError("Update count width for longer cohorts")
    delta = np.diff(keep.astype(np.int32),axis=0,prepend=0).astype(np.uint8)
    return len(first),delta.T.tobytes()


def payload(table, history, paths):
    """gzip one small JSON header and a flat binary sequence of plotted points."""
    dates = [[] for _ in range(len(table) // len(SIDES))]
    for group, i in history["events"]:
        dates[group].append(int(i))
    labels = []
    choices = {key:frame.set_index("date").known for key,frame in event_choices().items()}
    sizes = {}
    for n, r in enumerate(table.iloc[::len(SIDES)].itertuples(index=False)):
        date_list = dates[n]
        if r.path_id != 4*n or len(date_list) != r.n_events:
            raise ValueError("Mismatched event inventory")
        label = (r.pair, r.driver, r.tenor)
        if label not in sizes:
            sizes[label] = strikes(*label)
        recorded = choices[(r.economy,r.family,r.instrument,r.event)]
        known = [int((recorded.loc[CALENDAR[i]]-CALENDAR[0]).days) for i in date_list]
        if any(x<y for x,y in zip(known,date_list)):
            raise ValueError("Recognition precedes event")
        labels.append([r.pair, driver_name(r.pair, r.driver), r.tenor,
                       event_name(r.economy, r.family, r.instrument, r.event),
                       sizes[label], date_list, r.n_calendar, r.n_free, r.n_years,
                       r.n_windows_full, r.n_windows, r.n_unique_full, r.n_unique,
                       r.reason if isinstance(r.reason, str) else "",known])
    # Deltas and ranks are calculated from full precision, not from chart points.
    t = table.loc[table.J_cond.notna()]
    def depth_value(x):
        return round(10*x) if np.isfinite(x) else None

    meta = [[depth_value(r.neff_full), depth_value(r.neff),
             round(r.dJ*10000), round(r.legs_pp*100), round(r.correl_pp*100),
             round(r.placebo_pctl*10), round(r.placebo_x_pctl*10),
             category(r.dJ, r.correl_pp/100)]
            for r in t.itertuples(index=False)]
    keys = [tuple(group[:4]) for group in labels]
    assert len(set(keys)) == len(labels)
    units = 2000
    points,counts = dated_counts(table,history)
    header = dict(labels=labels, examples=example_ids(table), meta=meta, units=units, points=points,
                  origin=CALENDAR[0].date().isoformat(), end=END.date().isoformat())
    line = json.dumps(header, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    binary = line.encode("utf-8") + b"\n" + stream(paths[:,:,2:], units) + counts
    return base64.b64encode(gzip.compress(binary, 9, mtime=0)).decode("ascii")


VIEWER = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>C08 · Joint hits around turns</title>
<style>
:root{color:#142d43;background:#f2f5f7;font:15px/1.45 system-ui,sans-serif;
font-variant-numeric:tabular-nums;--muted:#4f6474;--rule:#d5dfe6;--j:#007566;--x:#99441e}
*{box-sizing:border-box}body{margin:auto;max-width:1160px;padding:24px}header,nav,section{margin-bottom:18px}
h1{font-size:26px;margin:0 0 4px}h2{font-size:19px;margin:0 0 3px}p{margin:4px 0}
small,summary,.sub{font-size:13px;color:var(--muted)}.mark{font-size:12px;font-weight:700;letter-spacing:.1em;color:var(--j)}
nav,.line{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap}
section{border:1px solid var(--rule);border-radius:8px;padding:18px 20px;background:white}
button,select,input{background:white;border:1px solid #a3b2be;border-radius:5px;color:inherit;padding:7px;font:inherit}
button{font-size:13px;font-weight:600;cursor:pointer}button:hover,select:hover{background:#ecf7f6}
label{display:block;color:var(--muted);font-size:13px}select{display:block;width:100%;color:#142d43;margin-top:4px}
.filters{display:grid;grid-template-columns:1fr 1fr 1.1fr 1.2fr 2.8fr;gap:12px}
.inspect{margin-top:12px;padding-top:12px;border-top:1px solid var(--rule);align-items:end}
.inspect select{min-width:min(280px,100%)}.inspect label{max-width:100%}
.inspect input{accent-color:var(--j);vertical-align:middle}
.split{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:20px}
svg{display:block;width:100%;overflow:visible}figure{margin:0}figcaption{font-weight:650}
.result{border-top:1px solid var(--rule);padding:14px 0 3px;margin-top:12px}
.numbers{display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;margin:8px 0}
.numbers div{padding:8px 12px;background:#f4f7f9;border-radius:5px}strong{font-size:20px;display:block}
.numbers div:first-child strong{color:var(--j)}.numbers div:last-child strong{color:var(--x)}
.flag{color:#8d4509;font-weight:600}.smallcaps{font-size:12px;color:var(--muted);font-weight:600}
details{margin-top:10px}summary{cursor:pointer}code{background:#eef3f6;padding:2px}
[hidden]{display:none}table{border-collapse:collapse;width:100%;text-align:right;font-size:13px}
td,th{padding:5px;border-bottom:1px solid var(--rule)}td:first-child,th:first-child{text-align:left}
@media(max-width:850px){body{padding:12px}.filters{grid-template-columns:1fr 1fr}.filters label:last-child{grid-column:1/-1}}
@media(max-width:650px){.split{grid-template-columns:1fr}.numbers{font-size:13px}.numbers div{padding:6px}
strong{font-size:15px}h1{font-size:21px}section{padding:14px}.scroll{overflow-x:auto}}
@media print{body{padding:0;background:white}nav,.filters{display:none}section{break-inside:avoid}}
</style></head><body>
<header><p class="mark" id="stamp">C08 · DESCRIPTIVE</p>
<h1>Joint hits around turning points</h1>
<p class="sub">Choose a turn or inspect the same set of events at every cutoff. All trailing-year contracts have matured by that point.</p></header>
<p id="notice" role="status">Opening the offline chart…</p>
<main hidden id="main">
<nav><div id="examples">Selected extremes &nbsp;</div>
<form id="jump"><label>Path ID <input id="id" type="number" min="0" required> <button>Go</button></label></form></nav>
<section class="filters">
<label>FX quote<select id="pair"></select></label>
<label>Driver<select id="driver"></select></label>
<label>Sessions<select id="tenor"></select></label>
<label>FX × driver<select id="side"></select></label>
<label>Turn calendar<select id="event"></select></label>
</section>
<section aria-live="polite">
<div class="line"><h2 id="title"></h2><b class="smallcaps" id="tag"></b></div>
<p id="subtitle"></p><p class="flag" id="warn"></p>
<div id="plot">
<div class="line inspect">
<label>Observation<select id="observation" aria-label="Observation"></select></label>
<label><input id="traces" type="checkbox"> Show individual paths</label>
<button type="button" id="download">Download event CSV</button>
</div>
<div class="split">
<figure><figcaption style="color:var(--j)">J &nbsp; Joint hit rate (%)</figcaption><div id="j"></div></figure>
<figure><figcaption style="color:var(--x)">X &nbsp; Excess over independence (pp)</figcaption><div id="x"></div></figure>
</div>
<p class="sub">Months from the dated turn. Solid lines show the chosen observation. Dashes always show the group average for 1,000 date sets matched by calendar month and prior-day phase.</p>
<div class="result"><div class="line"><b id="verdict"></b><small id="ranking"></small></div>
<div class="numbers"><div>ΔJ · Joint<strong id="dj"></strong></div>
<div>ΔI · Legs<strong id="di"></strong></div><div>ΔX · Correl<strong id="dx"></strong></div></div>
<p id="support" class="sub"></p><p id="sizes" class="sub"></p>
<details><summary>Monthly rates and group controls</summary><div class="scroll"><table>
<thead><tr><th>Month</th><th>J (%)</th><th>X (pp)</th><th>Matched J (%)</th><th>Matched X (pp)</th></tr></thead>
<tbody id="months"></tbody></table></div></details>
<details><summary>Included event dates</summary><p class="sub" id="dates"></p>
<p class="sub">The CSV gives entry counts, dates of recognition and exact hit frequencies for all included events. For a cache replay use <code id="command"></code>.</p></details>
</div></div></section>
<footer class="sub">
<p>Each contract requires both directional moves to reach at least the displayed thresholds.
X = J − I, where I is the product of the two hit rates within each event. ΔJ = ΔI + ΔX before rounding.</p>
<p>Event recognition can lag the dated turn. Full trajectories select on later coverage. Events may cluster or recur.
Effective n uses unique windows and may be undefined for constant joint outcomes.</p>
<p>Individual rates and event means use exact hit counts. Group controls are plotted to 0.05 pp. Ranks use unrounded data. See <b>joint_turns.csv</b> by path ID for estimates, block intervals and BH flags.</p>
</footer></main>
<script>
"use strict";
const el = id => document.getElementById(id);
const put = (id,value) => el(id).textContent=value;
const integer = n => n.toLocaleString('en-US');
const signed = x => (x>0?'+':x<0?'−':'') + Math.abs(x).toFixed(2)+' pp';
const dirs = ['Up × up','Up × down','Down × up','Down × down'];
const unsupported = {no_event:'No dated event in the source calendar.',
 no_contract:'No eligible paired contract.',no_complete_path:'No complete path across all 13 cutoffs.',
 thin:'Thin support. Fewer than five complete events or insufficient multiyear matches.'};

function graph(data,kind,traces=[]){
  const c = kind?'#99441e':'#007566';
  const vals=data.flatMap(row=>[row[kind],row[kind+2]]).concat(traces.flatMap(t=>t.map(row=>row[kind])));
  const high=Math.max(...vals,0), low=Math.min(...vals,0);
  const step=[.05,.1,.2,.5,1,2,5,10,15,20,25,50].find(v=>(high-low)/v<=4);
  const b=Math.floor(low/step)*step, a=Math.max(b+step,Math.ceil(high/step)*step);
  const x=i=>50+i*35.5, y=v=>176-154*(v-b)/(a-b);
  let out='<svg viewBox="0 0 494 208" role="img" aria-label="'+(kind?'Excess over independence':'Joint hit rate')+
    ' by month. Values in the table below.">';
  for(let j=b;j<=a+step/10;j+=step){
    out+='<path stroke="'+(Math.abs(j)<1e-8?'#acbdc7':'#d8e1e7')+'" d="M50 '+y(j)+'H476"/>'+
      '<text x="42" y="'+(y(j)+4)+'" text-anchor="end" font-size="12" fill="#4f6474">'+Number(j.toFixed(2))+'</text>';
  }
  out+='<path stroke="#8d9eaa" d="M263 22V176"/>';
  for(let i=0;i<13;i+=3){
    out+='<text x="'+x(i)+'" y="197" font-size="12" text-anchor="middle" fill="#345066">'+
      (i==6?'Turn':(i>6?'+':'')+(i-6))+'</text>';
  }
  for(const trace of traces){
    const points=trace.map((r,i)=>x(i)+','+y(r[kind])).join(' ');
    out+='<polyline points="'+points+'" fill="none" stroke="#8a9baa" stroke-opacity=".52" stroke-width="1"/>';
  }
  for(const match of [2,0]){
    const points=data.map((r,i)=>x(i)+','+y(r[kind+match])).join(' ');
    out+='<polyline points="'+points+'" fill="none" stroke="'+(match?'#586c7a':c)+
      '" stroke-width="'+(match?'1.5" stroke-dasharray="5 4':'2.6')+'" stroke-linejoin="round"/>';
  }
  data.forEach((r,i)=>{
    out+='<circle fill="'+c+'" r="'+(i%6?2.4:4)+'" cx="'+x(i)+'" cy="'+y(r[kind])+'"><title>'+
      'Month '+(i-6)+' · '+r[kind].toFixed(2)+' · matched '+r[kind+2].toFixed(2)+'</title></circle>';
  });
  return out+'</svg>';
}

async function unpack(){
  const zipped=Uint8Array.from(atob('@@DATA@@'),c=>c.charCodeAt(0));
  const reader=new Blob([zipped]).stream().pipeThrough(new DecompressionStream('gzip'));
  const bytes=new Uint8Array(await new Response(reader).arrayBuffer());
  const split=bytes.indexOf(10);
  const header=JSON.parse(new TextDecoder().decode(bytes.subarray(0,split)));
  const N=header.meta.length, plane=N*13*2, M=header.points;
  const raw=bytes.subarray(split+1);
  if(raw.length!==plane*2+M*11) throw Error('Incomplete chart data');
  const counts=raw.subarray(plane*2);
  for(let c=0;c<11;c++) for(let i=1;i<M;i++) counts[c*M+i]+=counts[c*M+i-1];
  const keyMap=new Map(), months=new Map(), groups=[], ids=[];
  const origin=Date.parse(header.origin);
  function cutoffs(d){
    if(!months.has(d)){
      const day=new Date(origin+d*86400000), yr=day.getUTCFullYear(), m=day.getUTCMonth();
      months.set(d,Array.from({length:13},(_,i)=>{
        const last=new Date(Date.UTC(yr,m+i-5,0)).getUTCDate();
        return (Date.UTC(yr,m+i-6,Math.min(last,day.getUTCDate()))-origin)/86400000;
      }));
    }
    return months.get(d);
  }
  header.labels.forEach((row,g)=>{
    const key=JSON.stringify(row.slice(0,3));
    if(!keyMap.has(key))keyMap.set(key,new Map());
    const byDate=keyMap.get(key);
    row[5].forEach(day=>cutoffs(day).forEach(c=>byDate.set(c,0)));
    groups.push(byDate);
    if(row[5].length) ids.push(g,g,g,g);
  });
  let at=0;
  for(const mapping of keyMap.values()){
    for(const key of Array.from(mapping.keys()).sort((a,b)=>a-b)) mapping.set(key,at++);
  }
  if(at!==M||ids.length!==N)throw Error('Mismatched contract calendar');
  const trace=(group,side,day)=>cutoffs(day).map(cutoff=>{
    const ix=groups[group].get(cutoff), m=counts[ix], a=counts[(side<2?1:6)*M+ix];
    const k=[2,4,7,9][side], b=counts[k*M+ix], j=counts[(k+1)*M+ix];
    return [100*j/m,100*(j*m-a*b)/(m*m),m,a,b,j,cutoff];
  });
  const path=n=>{
    const group=ids[n], dates=header.labels[group][5];
    const result=Array.from({length:13},()=>[0,0]);
    dates.forEach(day=>trace(group,n%4,day).forEach((r,i)=>{
      for(let k=0;k<2;k++) result[i][k]+=r[k]/dates.length;
    }));
    for(let k=0;k<2;k++){
      let value=0;
      for(let i=0;i<13;i++){
        const pos=(k*N+n)*13+i;
        const word=raw[pos]+256*raw[pos+plane];
        value+=word<32768?word:word-65536;
        result[i].push(value/(header.units/100));
      }
    }
    return result;
  };
  return {...header,path,trace};
}

function start({labels,examples,meta,path,trace,origin,end}){
  const total=labels.length*4;
  put('stamp','C08   /   DESCRIPTIVE   /   THROUGH '+end);
  let ctr=0;
  const offsets=labels.map(r=>{const n=ctr;if(r[5].length) ctr+=4;return n;});
  if(ctr!==meta.length) throw Error('Mismatched path inventory');
  const keys=['pair','driver','tenor','event'];
  const date=n=>new Date(Date.parse(origin)+n*86400000).toISOString().slice(0,10);
  const set=(id,values,current)=>{
    const select=el(id);
    select.replaceChildren(...values.map(v=>new Option(String(v),String(v))));
    select.value=String(current);
  };
  function show(id){
    if(!Number.isInteger(id)||id<0||id>=total) id=examples[0][1];
    const group=Math.floor(id/4), side=id%4;
    const selected=labels[group];
    const [pair,driver,t,event,sizes,dates,calendar,free,years,n0,n1,u0,u1,reason]=selected;
    const rows=labels.filter(row=>row[0]===pair);
    keys.forEach((key,i)=>{
      const values=[...new Set((i?rows:labels).map(r=>r[i]))];
      if(el(key).value!==String(selected[i])||i) set(key,values,selected[i]);
    });
    el('side').selectedIndex=side;
    el('id').value=id;
    if(location.hash!=='#'+id) history.replaceState(null,'','#'+id);
    put('tag','PATH '+id+'   /   '+t+' SESSIONS');
    put('title',pair+(side<2?' up ':' down ')+sizes[0]+' × '+driver+
        (side%2?' down ':' up ')+sizes[side<2?1:2]);
    put('subtitle',event+'  ·  '+dates.length+' complete events from '+calendar+' dated turns');
    put('warn',unsupported[reason]||'');
    el('plot').hidden=!dates.length;
    if(!dates.length) return;
    const n=offsets[group]+side, mean=path(n), known=selected[14];
    const traces=dates.map(d=>trace(group,side,d));
    const [e0,e1,dj,di,dx,pj,px,caption]=meta[n];
    const events=['Mean of '+dates.length+' events',...dates.map((day,i)=>
      date(day)+'  ·  known '+date(known[i]))];
    set('observation',events,events[0]);
    put('dates',dates.map(date).join('   ·   '));
    put('command','python research/c08/joint_paths.py --event '+id);
    function render(){
      const ix=el('observation').selectedIndex-1;
      const data=ix<0?mean:traces[ix].map((r,i)=>[r[0],r[1],mean[i][2],mean[i][3]]);
      const extra=el('traces').checked?traces:[];
      el('j').innerHTML=graph(data,0,extra);
      el('x').innerHTML=graph(data,1,extra);
      if(ix<0){
        put('verdict',caption+'   ·   −6 months to turn');
        put('ranking','Matched percentiles    ΔJ '+(pj/10).toFixed(1)+'   /   ΔX '+(px/10).toFixed(1));
        put('dj',signed(dj/100));put('di',signed(di/100));put('dx',signed(dx/100));
        const eff=x=>x===null?'undefined':(x/10).toFixed(1);
        put('support','At −6 months and the turn, respectively, '+integer(n0)+' → '+integer(n1)+
          ' window appearances, '+integer(u0)+' → '+integer(u1)+' unique, effective n '+eff(e0)+' → '+eff(e1)+'.');
        put('sizes',free+' events had alternative dates in their strata. '+years+
          ' had strata spanning multiple years. Matched draws may include actual turns.');
      }else{
        const change=data[6][0]-data[0][0],excess=data[6][1]-data[0][1];
        put('verdict',date(dates[ix])+'   ·   −6 months to turn');
        put('ranking','Recognised '+date(known[ix]));
        put('dj',signed(change));put('di',signed(change-excess));put('dx',signed(excess));
        const describe=r=>r[5]+' of '+r[2]+' windows';
        put('support','Both legs hit in '+describe(traces[ix][0])+' at −6 months and '+describe(traces[ix][6])+' at the turn.');
        put('sizes','Single episode. The dashed comparison belongs to the full group.');
      }
      el('months').innerHTML=data.map((row,i)=>'<tr><td>'+(i-6)+'</td>'+
        row.map(v=>'<td>'+v.toFixed(2)+'</td>').join('')+'</tr>').join('');
    }
    el('observation').onchange=render;
    el('traces').onchange=render;
    el('download').onclick=()=>{
      const lines=['status,path_id,pair,driver,tenor,dir_a,dir_b,date,known,offset_month,cutoff,n_windows,a_hits,b_hits,joint_hits,J,I,X,group_matched_J,group_matched_X'];
      traces.forEach((rows,z)=>rows.forEach(([_,__,m,a,b,j,cut],i)=>{
        lines.push(['DESCRIPTIVE',id,pair,driver,t,side<2?1:-1,side%2?-1:1,date(dates[z]),date(known[z]),i-6,date(cut),
          m,a,b,j,j/m,a*b/(m*m),(j*m-a*b)/(m*m),mean[i][2]/100,mean[i][3]/100].join(','));
      }));
      const url=URL.createObjectURL(new Blob([lines.join('\\n')+'\\n'],{type:'text/csv;charset=utf-8'}));
      const anchor=document.createElement('a');
      anchor.href=url;anchor.download='C08_events_'+id+'.csv';anchor.click();
      setTimeout(()=>URL.revokeObjectURL(url),1000);
    };
    render();
  }
  const fromHash=()=>show(location.hash?Number(location.hash.slice(1)):-1);
  for(const [title,id] of examples){
    const button=document.createElement('button');
    button.textContent=title+' · '+id;
    button.onclick=()=>show(id);
    el('examples').append(button,' ');
  }
  set('side',dirs,dirs[0]);
  for(const key of [...keys,'side']){
    el(key).onchange=()=>{
      const desired=keys.map(k=>el(k).value);
      let group=-1, best=-1;
      labels.forEach((row,i)=>{
        if(row[0]!==desired[0]) return;
        const score=(row[1]===desired[1]?4:0)+(String(row[2])===desired[2]?2:0)+(row[3]===desired[3]?1:0);
        if(score>best){group=i;best=score;}
      });
      show(group*4+el('side').selectedIndex);
    };
  }
  el('id').max=total-1;
  el('jump').onsubmit=e=>{e.preventDefault();show(Number(el('id').value));};
  window.addEventListener('hashchange',fromHash);
  fromHash();
  el('notice').hidden=true;el('main').hidden=false;
}
unpack().then(start).catch(e=>{
  put('notice','The offline viewer needs a browser with gzip decompression. See joint_turns.csv for the estimates.');
  console.error(e);
});
</script></body></html>
"""


def load():
    verify()
    table = pd.read_csv(TABLE, low_memory=False, float_precision="round_trip")
    if not (table.path_id == table.index).all():
        raise ValueError("Path IDs must be consecutive")
    with np.load(FOLDER / "curves.npz", allow_pickle=False) as archive:
        return table, dict(archive)


def charts(target=FOLDER):
    table, history = load()
    paths = trajectories(table, history)
    target.mkdir(parents=True, exist_ok=True)
    names = {"Correl-led": "correl.png", "Legs only": "legs.png"}
    valid = table[table.J_cond.notna()]
    for title, row_id in example_ids(table):
        name = target / names.get(title, "example.png")
        png(name, table.iloc[row_id], title, paths[valid.index.get_loc(row_id)])
        print(name.name, row_id, name.stat().st_size, flush=True)
    name = target / "paths.html"
    name.write_text(VIEWER.replace("@@DATA@@", payload(table, history, paths)), encoding="utf-8")
    print(name.name, "supported curves", len(paths), "bytes", name.stat().st_size, flush=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group()
    group.add_argument("--replay", action="store_true", help="rerun and verify byte equality")
    group.add_argument("--charts", action="store_true", help="build the offline charts")
    group.add_argument("--event", type=int, metavar="ID", help="export each dated event for path_id to stdout")
    group.add_argument("--event-chart", type=int, metavar="ID", help="plot each dated event plus its group median and mean")
    args = cli.parse_args()
    if args.event is not None or args.event_chart is not None:
        row_id = args.event if args.event is not None else args.event_chart
        table, history = load()
        try:
            events = lookup(row_id, table, history)
        except ValueError as exc:
            cli.error(str(exc))
        if args.event is not None:
            events.to_csv(sys.stdout, index=False)
        else:
            series = events.groupby("offset_month")[["J", "X", "matched_mean_J", "matched_mean_X"]].mean()
            target = FOLDER / f"events_{row_id}.png"
            png(target, table.iloc[row_id], "Mean changes", series.to_numpy(), events)
            print(target)
    elif args.charts:
        charts()
    else:
        calculate(replay=args.replay)


if __name__ == "__main__":
    main()
