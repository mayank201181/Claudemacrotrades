"""Independent Phase 2 checks for archives.py, excluding the separate JST panel.

Run check_archives.py WORK [--phase PHASE2]. The work directory holds private
downloads, core, wide and history. No atlas code or cached search results are
used. Only a check/status/detail CSV is written. The chart audit decodes the
actual HTML data payload and compares every ordinate with its source path.
"""
from __future__ import annotations

import argparse
import base64
from collections import defaultdict
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re

import numpy as np
from numba import njit
import pandas as pd


DEFAULT_PHASE = Path(__file__).resolve().parents[1] / "phase2"
CLOCK = {"D": "daily", "M": "monthly", "Y": "annual"}
SCALE = {"D": 60, "M": 12, "Y": 5}
WIDTHS = {"D": [20, 60, 120, 250], "M": range(3, 37), "Y": range(3, 11)}
FORWARD = {"D": [5, 10, 20, 60], "M": [1, 3, 6], "Y": [1, 2, 3]}
NAMES = ("vol", "shape", "dtw")
UNIT = {"%": "percent", "turns": "P/E turns", "pp": "percentage points", "bp": "basis points"}


class Audit:
    def __init__(self):
        self.failures = defaultdict(list)
        self.note = {}
        self.n = defaultdict(int)
        self.t = defaultdict(int)

    def test(self, name, result, context):
        self.n[name] += 1
        if not result:
            self.failures[name].append(str(context))

    def write(self, filename):
        rows = []
        for name, n in self.n.items():
            failures = self.failures.get(name, [])
            detail = self.note.get(name, f"{n:,} checks")
            if failures:
                detail += f". {len(failures)} failures. " + " | ".join(failures[:5])
            rows.append(dict(check=name, status="FAIL" if failures else "PASS", detail=detail))
        result = pd.DataFrame(rows)
        result.to_csv(filename, index=False)
        print(result.to_string(index=False))
        return not self.failures


def read(path):
    return pd.read_csv(path, low_memory=False, float_precision="round_trip")


def aligned(values, freq):
    result = pd.Series(values, copy=True).dropna().astype(float)
    if not isinstance(result.index, pd.PeriodIndex):
        result.index = pd.PeriodIndex(result.index, freq=freq)
    assert result.index.is_monotonic_increasing and result.index.is_unique
    return result


def daily_link(work, dow, cutoff, log):
    archive = work / "raw/history_us"
    read_dow = pd.read_csv(archive / "dow.data", skiprows=4)
    old = pd.Series(read_dow.DJIA.to_numpy(),
                    index=pd.to_datetime(read_dow.Date, format="%m/%d/%Y").dt.to_period("D"))
    raw = json.loads((archive/f"dow_yahoo_{cutoff:%Y%m%d}.data").read_text())
    obj = raw["chart"]["result"][0]
    ny = pd.to_datetime(obj["timestamp"], unit="s", utc=True).tz_convert("America/New_York")
    idx = ny.tz_localize(None).to_period("D")
    latest = pd.Series(obj["indicators"]["quote"][0]["close"], index=idx).dropna()
    latest = latest[latest.index <= pd.Period(cutoff.tz_convert("America/New_York").date(), freq="D")]
    overlap = (old/latest-1).abs().dropna()
    split = latest.index.min()
    ref = pd.concat([old.loc[old.index < split], latest])
    log.test("Dow overlap", len(overlap) >= 250 and overlap.median() <= 1.e-4, split)
    log.test("Dow vendor link", dow.index.equals(ref.index)
             and np.allclose(dow.to_numpy(), ref.to_numpy(), rtol=1e-12, atol=1e-12), split)
    log.note["Dow overlap"] = (f"{len(overlap):,} common days. Median discrepancy "
                               f"{1e4 * overlap.median():.5g} bp, largest {100 * overlap.max():.4g}%.")
    log.note["Dow vendor link"] = f"Unscaled archive closes before {split}, Yahoo industrial closes from {split}."


def datasets(work, cutoff, log):
    """Construct each comparison and its permitted independent libraries."""
    h = work / "history"
    output = {}
    meta = pd.concat([read(h/f"coverage_{group}.csv") for group in
                      ["activity", "uk", "uk_tail", "us", "valuation", "fiscal"]]).set_index("asset")
    month = pd.Period(cutoff.date(), freq="M")

    def local(key, unit="%", freq="M"):
        b = read(h / CLOCK[freq] / (key+".csv"))
        record = meta.loc[key]
        log.test("Native coverage", len(b) == record.n and record["first"] == b.date.iloc[0]
                 and record["last"] == b.date.iloc[-1] and record.unit == unit
                 and record.frequency == CLOCK[freq], key)
        return aligned(b.set_index("date").close, freq)

    def monthly(x, minimum, end=False):
        complete = x[x.index.asfreq("M") < month]
        groups = complete.groupby(complete.index.asfreq("M"))
        values = groups.last() if end else groups.mean()
        return values[groups.count() >= minimum]

    def daily(symbol, source="core", minimum=15, end=False, invert=False):
        d = read(work/source/"bars"/(symbol+".csv"))
        log.test("Daily comparator cutoff", pd.to_datetime(d.cut_utc, utc=True, format="mixed").max()
                 <= cutoff, symbol)
        z = aligned(d.set_index("date").close, "D")
        return monthly(1/z if invert else z, minimum, end)

    def add(lens, x, unit="%", freq="M", archive=None, continued=False):
        current = aligned(x, freq)
        if archive:
            permitted = {archive: local(archive, unit, freq)}
            if continued:
                permitted[lens+"_recent"] = current
        else:
            permitted = {lens: current}
        output[lens] = (freq, unit, current, permitted)

    path = work / "raw/long"
    receipt = json.loads((path/"receipt.json").read_text())
    log.test("Shiller download", sha256((path/"data.csv").read_bytes()).hexdigest()
             == receipt["sha256"], "prices")
    long = read(path/"data.csv").set_index("Date")
    long.index = pd.PeriodIndex(long.index, freq="M")
    # Do not turn a single provisional close into a monthly average when
    # the price file has not rolled yet. Check the pinned edition separately.
    workbook = json.loads((h / "valuation_diagnostics.json").read_text())
    terminal = pd.Period(workbook["excluded"], freq="M")
    priced = long[long.SP500 > 0]
    long = priced[(priced.index < month) & (priced.index < terminal)
                  & (priced.index < priced.index.max())]
    index = long["Consumer Price Index"]
    add("US_STOCK", long.SP500)
    add("US_REAL", long.SP500 / index)
    add("US_CPI", (index/index.shift(12, freq="M") - 1) * 100, "pp")
    add("US_RATE", long["Long Interest Rate"]*100, "bp")
    add("US_EPS", local("SHILLER_E_M"))
    # CAPE source is a level, but the chart measures point changes in P/E.
    add("US_CAPE", local("SHILLER_CAPE_M", "turns"), "turns")
    dow = local("USH_DOW_D", freq="D")
    daily_link(work, dow, cutoff, log)
    add("DOW_D", dow, freq="D")
    add("DOW", monthly(dow, 10, True))
    gold = local("USH_GOLD_USD_M")
    add("GOLD", gold)
    add("GOLD_Y", local("USH_GOLD_USD_A", freq="Y"), freq="Y")
    for key, unit in [("US_DEFICIT_R12", "pp"), ("INDPRO", "%"), ("UNRATE", "bp")]:
        add(key, local(key, unit), unit)

    for key, lens in [("funds", "US_FED"), ("curve", "US_SLOPE")]:
        m = read(work/"core/macro"/(key+".csv"))
        known = pd.to_datetime(m.available_utc, utc=True, format="mixed") <= cutoff
        source = m.loc[known].sort_values(["reference", "available_utc"]).groupby("reference").value.last()
        add(lens, aligned(source*100, "M"), "bp")
    sterling = daily("GBPUSD")
    add("STERLING", sterling, archive="BOE_GBPUSD_M", continued=True)
    common = pd.concat([gold, sterling], axis=1, join="inner").dropna()
    ratio = common.iloc[:, 0] / common.iloc[:, 1]
    yearly = ratio.groupby(ratio.index.asfreq("Y"))
    annual = yearly.mean()[yearly.count().eq(12)]
    log.note["Complete gold years"] = (f"{len(annual)} annual means using twelve jointly observed months "
                                       f"from {annual.index[0]} to {annual.index[-1]}.")
    add("GOLD_GBP_Y", annual, "%", "Y", "USH_GOLD_GBP_A", True)
    add("UK_STOCK", daily("FTSE", "wide", end=True), archive="BOE_SHARES_M", continued=True)
    for key in ["GILT", "CONSOL"]:
        add("UK_"+key, daily("UK10Y"), "bp", "M", "BOE_"+key+"_M", True)
    changes = read(work/"core/policy_extra.csv")
    changes = changes[changes.bank == "BoE"].sort_values("date")
    ix = pd.PeriodIndex(changes.date, freq="M")
    known = changes.groupby(ix).rate.last()
    timeline = pd.period_range(ix.min(), month-1, freq="M")
    add("UK_BANK", known.reindex(timeline, method="ffill")*100, "bp", "M", "BOE_BANK_M", True)
    for pair in ("GBPJPY", "GBPCAD", "GBPCHF", "GBPEUR"):
        market = (daily("EURGBP", minimum=14, invert=True) if pair == "GBPEUR"
                  else daily(pair, "wide", 14))
        add(pair, market, archive="BOE_"+pair+"_M", continued=True)
    add("RAIL", daily("DJT", "wide", end=True), archive="USH_RAIL_SHARES_M")
    add("RAIL_BONDS", daily("LQD", "wide"), archive="USH_RAIL_BONDS_M")
    add("DE_EARLY", daily("DAX"), archive="USH_DE_SHARES_M")
    add("MONEY", output["US_FED"][2], "bp", archive="USH_CALL_M")
    add("IND_EARLY", output["INDPRO"][2], archive="USH_IND_ACTIVITY_M")
    for suffix in ("GDPYOY", "CPIYOY", "UNEMP", "FISCAL"):
        add("UK_"+suffix, local("UK_"+suffix+"_A", "pp", "Y"), "pp", "Y", "BOE_"+suffix+"_A", True)
    return output


class Series:
    """A single library. No offset or slice can enter another vendor series."""
    def __init__(self, values, freq, unit):
        self.freq = freq
        self.changes = SCALE[freq]
        self.last = len(values)-1
        self.x = values.to_numpy(float)
        self.date = values.index.asfreq("D", how="end").astype(str).to_numpy()
        self.index = {d: i for i, d in enumerate(self.date)}
        self.time = values.index.asi8
        self.diff = unit != "%"
        assert np.isfinite(self.x).all() and (self.diff or np.min(self.x) > 0)
        gaps = np.diff(self.time) > (14 if freq == "D" else 1)
        self.segment = np.cumsum(np.r_[0, gaps])
        delta = np.diff(self.x)
        if not self.diff:
            delta *= 100 / abs(self.x[:-1])
        self.s = np.full(len(self.x), np.nan)
        k = self.changes
        if len(self.x) > k:
            y = np.lib.stride_tricks.sliding_window_view(delta, k)
            self.s[k:] = np.sqrt(np.sum((y-y.mean(axis=1, keepdims=True))**2, axis=1)/(k-1))
            self.s[k:] = np.where(self.segment[k:] == self.segment[:-k], self.s[k:], np.nan)
        self.s[self.s <= 1e-12] = np.nan

    def native(self, j):
        return 1. if self.diff else 100./abs(self.x[j])

    def trace(self, j, before, after):
        return (self.x[j-before:j+after+1]-self.x[j])*self.native(j)/self.s[j]

    def pool(self, width, today, minimum_date):
        look = FORWARD[self.freq][-1]
        prior = max(self.changes, width)
        if (today.last < prior or today.segment[-1] != today.segment[-1-prior]
                or not np.isfinite(today.s[-1])):
            return np.empty(0, int)
        ids = np.arange(prior, len(self.x)-look)
        return ids[(self.time[ids] > minimum_date)
                   & np.isfinite(self.s[ids])
                   & (self.segment[ids-prior] == self.segment[ids+look])
                   & (self.time[ids+look] < today.time[-1-prior])]


@njit
def distances(query, x, sd, ix, difference, band):
    """Chronological path RMSE, centered cosine, and a banded DTW cost."""
    m = len(query)
    out = np.empty((len(ix), 3))
    centered = query - np.mean(query)
    qnorm = np.sum(centered**2)
    other = np.empty(m)
    prev = np.empty(m+1)
    curr = np.empty(m+1)
    for k in range(len(ix)):
        j = ix[k]
        factor = 1/sd[j] if difference else 100/(abs(x[j])*sd[j])
        ss = 0.
        for i in range(m):
            other[i] = factor * (x[j+1-m+i]-x[j])
            ss += (other[i]-query[i])**2
        out[k, 0] = np.sqrt(ss/m)
        perp = other - np.mean(other)
        pnorm = np.sum(perp**2)
        if min(qnorm, pnorm) <= 1e-14:
            out[k, 1] = np.inf
        else:
            rho = np.sum(perp*centered) / np.sqrt(qnorm*pnorm)
            out[k, 1] = 1. - min(1., max(-1., rho))
        prev[:] = np.inf
        prev[0] = 0.
        for i in range(1, m+1):
            lo = max(1, i-band)
            hi = min(m, i+band)
            curr[lo-1] = np.inf
            if hi < m:
                curr[hi+1] = np.inf
            for b in range(lo, hi+1):
                curr[b] = (other[i-1]-query[b-1])**2 + min(prev[b-1], prev[b], curr[b-1])
            curr, prev = prev, curr
        out[k, 2] = np.sqrt(prev[-1]/m)
    return out


def compare_fields(left, right, absolute=1e-9):
    error = np.abs(np.asarray(left)-right)
    return bool((error <= absolute + 6.e-10 * abs(np.asarray(right))).all())


def check_index(lens, data, coverage, cutoff, log):
    freq, unit, recent, permitted = data
    current = Series(recent, freq, unit)
    sources = {name: Series(prices, freq, unit) for name, prices in permitted.items()}
    rows = coverage[coverage.lens == lens]
    log.test("Libraries", list(rows.series) == list(sources), lens)
    log.test("Period completion", current.date[-1] <= str(cutoff.date())
             and (freq == "D" or current.date[-1][:7] < str(cutoff.date())[:7]), lens)
    boundary = ""
    for name, item in sources.items():
        entry = rows[rows.series == name].iloc[0]
        log.test("Library boundaries", (entry["first"], entry["last"], entry.n) ==
                 (item.date[0], item.date[-1], len(item.x))
                 and (pd.isna(entry.min_endpoint_exclusive) if not boundary else
                      entry.min_endpoint_exclusive == boundary), name)
        log.test("Comparator dates", (entry.query_first, entry.query_last, entry.query_n) ==
                 (current.date[0], current.date[-1], len(current.x)), name)
        log.test("Basis and frequency", entry.unit == unit and entry.frequency == CLOCK[freq], name)
        if name == "GOLD_GBP_Y_recent":
            log.test("Complete gold years", len(item.x) == entry.n and entry["first"] == item.date[0], name)
        boundary = item.date[-1]
    return current, sources


def candidates(sources, current, width):
    gate = -10**10
    where, moments, cost = [], [], []
    band = max(1, min(5, width//10)) if current.freq == "D" else 1
    for name, src in sources.items():
        ix = src.pool(width, current, gate)
        gate = max(gate, src.time[-1])
        if not len(ix):
            continue
        q = current.trace(current.last, width, 0)
        values = distances(q, src.x, src.s, ix, src.diff, band)
        where.extend((name, j) for j in ix)
        moments.append(ix if current.freq == "D" else src.time[ix])
        cost.append(values)
    if not cost:
        return {}, np.empty(0), np.empty((0, 3))
    return {pair: k for k, pair in enumerate(where)}, np.concatenate(moments), np.vstack(cost)


def check_rank(row, records, current, sources, search, log):
    metric = NAMES.index(row.method)
    where, time, cost = search
    x = cost[:, metric]
    available = np.isfinite(x)
    key = f"{row.lens}_{row.window}{current.freq}_{row.method}"
    log.test("Search counts", row.eligible == int(available.sum()) and row.selected == len(records)
             and row.frequency == CLOCK[current.freq], key)
    log.test("Unpopulated cases", (row.chart_id == key and pd.isna(row.issue)) if records else
             (pd.isna(row.chart_id) and not available.any() and pd.notna(row.issue)), key)
    log.t["tested"] += int(available.sum())
    for k, item in enumerate(records):
        tag = f"{key}/#{k+1}"
        src = sources[item.source_series]
        j = src.index[item.end]
        ix = where.get((item.source_series, j))
        log.test("Single-source path and continuation", ix is not None, tag)
        if ix is None:
            continue
        log.test("Spacing", bool(available[ix]), tag)
        pool = np.flatnonzero(available)
        if len(pool) == 0:
            continue
        winner = pool[np.argmin(x[pool])]
        gap = x[ix]-x[winner]
        log.t["rank_error"] = max(log.t["rank_error"], gap)
        if winner != ix:
            log.t["ties"] += 1
        log.test("Independent rank", gap <= 2.e-10 and k+1 == item.rank, tag)
        log.test("Source selection", row.eligible == item.eligible and item.chart_id == key
                 and item.frequency == CLOCK[src.freq] and item.chart == "history_paths.html#"+key, tag)
        d = cost[ix]
        observed = [item.distance, item.vol_rms, 1-item.correlation, item.dtw_rms, item.z_euclidean**2/(2*(row.window+1))]
        calc = [d[metric], d[0], d[1], d[2], d[1]]
        log.test("Score columns", compare_fields(observed, calc, 1e-9), tag)
        log.test("Sample volatility", compare_fields([item.local_sd, item.query_sd],
                                                   [src.s[j], current.s[-1]], 1.e-11), tag)
        available &= abs(time-time[ix]) >= SCALE[current.freq]
    log.test("Search exhaustion", len(records) == 5 or not available.any(), key)

def outcomes(src, j):
    """Forward moves and extrema over every admissible prior/later pair."""
    numbers = []
    for h in FORWARD[src.freq]:
        piece = src.x[j:j+h+1]
        i0, i1 = np.triu_indices(h+1, 1)
        delta = piece[i1]-piece[i0]
        if not src.diff:
            delta *= 100/abs(piece[i0])
        final = (piece[-1]-piece[0])*src.native(j)
        down, up = min(0., np.min(delta)), max(0., np.max(delta))
        denom = src.s[j]*np.sqrt(h)
        numbers.append([final, final/denom, down, up, down/denom, up/denom])
    return np.asarray(numbers)


def check_line(page, n, idx, record, unit, src, j, width, log):
    ident = page["key"]
    tag = f"{ident}/#{n}"
    freq = src.freq
    horizons = FORWARD[freq]
    through = horizons[-1] if n else 0
    path = src.trace(j, width, through)
    line = page["lines"][n]
    x = np.arange(-width, through+1)*(12 if freq == "Y" else 1)
    log.test("Chart clock", np.array_equal(x, line["x"]) and width == line["zero"], tag)
    error = np.abs(path-line["y"])
    log.test("Chart ordinates", error.max() <= 5.0001e-6 and line["y"][width] == 0, tag)
    log.t["ordinates"] += len(error)
    log.t["path_error"] = max(log.t["path_error"], error.max())
    label = f"#{n}" if n else "Current"
    dates = [src.date[j-width], src.date[j], src.date[j+through]]
    log.test("Chart period labels", [line[k] for k in ["start", "end", "through"]] == dates
             and line["label"] == label, tag)
    log.test("Chart directory", [idx.start, idx.end, idx.through] == dates and idx.label == label
             and idx.title == page["title"] and idx.chart == "history_paths.html#"+ident, tag)
    if not n:
        log.test("Current boundary", line["x"][-1] == 0 and line["y"][-1] == 0, tag)
        return None
    log.test("Match dates", record.start == dates[0] and record.end == dates[1]
             and record.unit == unit and line["note"].startswith(record.source_series+" · "), tag)
    log.test("Embargo", src.date[j+through] < min(record.query_start, page["lines"][0]["start"]), tag)
    vals = outcomes(src, j)
    for z, h in enumerate(horizons):
        suf = f"{h}{freq.lower()}"
        timestamp = getattr(record, "through_"+suf)
        log.test("Forward period labels", timestamp == src.date[j+h], tag)
        fields = ["next", "vol", "dd", "runup", "dd_vol", "runup_vol"]
        raw = np.asarray([getattr(record, c+"_"+suf) for c in fields], dtype=float)
        delta = np.abs(vals[z]-raw)/(1+np.abs(vals[z]))
        log.t["move_error"] = max(log.t["move_error"], delta.max())
        log.test("All forward moves", compare_fields(raw, vals[z]), tag)
        # The plotted move uses one-period sigma. The exported horizon
        # volatility unit divides that move by an additional sqrt(h).
        scaled = raw[1] * np.sqrt(h)
        log.test("Chart and CSV units", abs(line["y"][width+h]-scaled)
                 <= 5.0001e-6 + 6e-10 * abs(scaled), tag)
        printed = re.search(r"\+"+suf+r"\s+([−+\-]?[\d.]+)", line["note"])
        log.test("Native chart annotation", printed is not None
                 and abs(float(printed[1].replace("−", "-")) - vals[z, 0])
                 <= (0.05000001 if unit == "bp" else 0.00500001), tag)
    return vals


def check_summary(rows, freq, moves, unit, link, log):
    for pos, h in enumerate(FORWARD[freq]):
        r = rows[h]
        m = moves[:, pos]
        native, vol = m[:, 0], m[:, 1]
        nums = [r.median, r.low, r.high, r.median_vol, r.low_vol, r.high_vol, r.worst_drawdown, r.best_runup]
        expected = [np.median(native), np.min(native), np.max(native), np.median(vol), np.min(vol),
                    np.max(vol), np.min(m[:, 2]), np.max(m[:, 3])]
        log.test("Distribution fields", compare_fields(nums, expected) and r.unit == unit
                 and r.chart == link and r.frequency == CLOCK[freq], link)
        log.test("Signed counts", r.n == len(m) and r.up == (native > 0).sum()
                 and r.down == (native < 0).sum() and r.flat == (native == 0).sum(), link)


def check_page(page, rows, idx, summary, current, sources, unit, log):
    name = page["key"]
    freq = current.freq
    w = rows[0].window
    expected_clock = "Sessions from match" if freq == "D" else "Months from match"
    log.test("Chart coverage", len(page["lines"]) == len(rows)+1
             and page["unit"] == CLOCK[freq].title()+" σ" and page["clock"] == expected_clock
             and page["subtitle"].endswith(UNIT[unit]), name)
    check_line(page, 0, idx[name, 0], None, unit, current, current.last, w, log)
    moves = []
    for n, row in enumerate(rows, start=1):
        source = sources[row.source_series]
        j = source.index[row.end]
        look = FORWARD[freq][-1]
        log.test("Current reference", row.query_start == current.date[-w-1]
                 and row.as_of == current.date[-1], name)
        log.test("Disjoint risk history", source.time[j+look] < current.time[-1-max(w, SCALE[freq])], name)
        log.test("No internal gaps", source.segment[j+look] == source.segment[j-max(w, SCALE[freq])]
                 and current.segment[-1] == current.segment[-1-max(w, SCALE[freq])], name)
        line = check_line(page, n, idx[name, n], row, unit, source, j, w, log)
        moves.append(line)
    check_summary(summary, freq, np.stack(moves), unit, rows[0].chart, log)


def run(work, phase):
    log = Audit()
    cutoff = pd.Timestamp((work/"core/as_of.txt").read_text().strip())
    log.test("Common cutoff", cutoff == pd.Timestamp((work/"history/as_of.txt").read_text().strip()),
             "as_of.txt")
    data = datasets(work, cutoff, log)
    coverage = read(phase/"history_coverage.csv")
    matches = read(phase/"history_matches.csv.gz")
    windows = read(phase/"history_windows.csv")
    spread = read(phase/"history_spread.csv.gz")
    lines = read(phase/"history_charts.csv.gz")
    sources = read(phase/"history_sources.csv.gz")
    payload = re.search(r'id="book">([^<]+)</script>', (phase/"history_paths.html").read_text())[1]
    if payload.startswith("gzip:"):
        payload = gzip.decompress(base64.b64decode(payload[5:]))
    raw = json.loads(payload)["pages"]
    book = {p["key"]: p for p in raw}
    log.test("Lens inventory", set(data) == set(coverage.lens) == set(matches.lens) == set(windows.lens),
             "all")
    log.test("Receipt hash", sources.sha256.dropna().str.fullmatch(r"[a-f0-9]{64}").all(), "sources")
    for key in ["dow", f"dow_yahoo_{cutoff:%Y%m%d}"]:
        file = work/"raw/history_us"/(key+".data")
        digest = sha256(file.read_bytes()).hexdigest()
        log.test("Dow receipt", digest in set(sources.sha256), key)
    log.test("Chart inventory", len(book) == len(raw) and set(book) == set(windows.chart_id.dropna())
             == set(lines.chart_id) == set(matches.chart_id), "chart IDs")
    log.test("Unique rows", not lines.duplicated(["chart_id", "rank"]).any()
             and not matches.duplicated(["chart_id", "rank"]).any()
             and not windows.duplicated(["lens", "method", "window"]).any()
             and not spread.duplicated(["lens", "method", "window", "horizon"]).any(), "all")
    groups = defaultdict(list)
    for rec in matches.itertuples():
        groups[rec.chart_id].append(rec)
    index = {(rec.chart_id, rec.rank): rec for rec in lines.itertuples()}
    summaries = defaultdict(dict)
    for rec in spread.itertuples():
        summaries[rec.lens, rec.window, rec.method][rec.horizon] = rec
    log.test("Chart index size", len(index) == len(matches)+len(raw), "directory")
    log.test("Distribution size", len(summaries) == len(raw)
             and len(spread) == sum(len(FORWARD[data[m.lens][0]]) for m in windows.itertuples()
                                     if m.selected), "distribution")
    for name, spec in data.items():
        freq, unit = spec[:2]
        current, past = check_index(name, spec, coverage, cutoff, log)
        eligible = windows[windows.lens == name]
        log.test("Requested windows", set(zip(eligible.window, eligible.method))
                 == {(w, m) for w in WIDTHS[freq] for m in NAMES}, name)
        for width, sub in eligible.groupby("window"):
            trial = candidates(past, current, width)
            for row in sub.itertuples():
                records = groups.get(row.chart_id, [])
                check_rank(row, records, current, past, trial, log)
                if records:
                    check_page(book[row.chart_id], records, index,
                               summaries[name, width, row.method], current, past, unit, log)
    supported = windows[windows.selected > 0]
    log.test("PNG coverage", set(p.stem for p in (phase/"charts").glob("*.png"))
             == set(supported.lens), "core charts")
    first = matches.loc[matches.groupby("frequency").end.idxmin()]
    log.note.update({
        "Common cutoff": cutoff.isoformat(),
        "Lens inventory": f"{len(data)} comparisons and {len(coverage)} source rows. Separate JST panel excluded.",
        "Search counts": f'{len(windows):,} requests, {len(supported):,} populated. {log.t["tested"]:,} finite distances.',
        "Independent rank": (f'All {len(matches):,} selected ranks. {log.t["ties"]} alternative minima '
                             f'within tolerance 2e-10. Worst difference {log.t["rank_error"]:.3g}.'),
        "Score columns": "RMS and chronological DTW. Squared standardized Euclidean distance divided by 2n checked against 1 minus correlation.",
        "Chart period labels": "Earliest selected endpoints. " + ", ".join(f"{r.frequency} {r.end}" for r in first.itertuples()),
        "Chart inventory": f"{len(book):,} decoded pages and {len(lines):,} dated curves.",
        "Chart ordinates": f'{log.t["ordinates"]:,} plotted points, max rounding difference {log.t["path_error"]:.5g}.',
        "All forward moves": (f'Moves and all ordered pairs for excursions. Largest error relative to '
                              f'1 + |value| = {log.t["move_error"]:.3g}. Compressed CSV has 10 significant digits.'),
        "Single-source path and continuation": "No crossing between distinct libraries. Publisher composites and documented Dow handoff retained.",
        "Current boundary": "Each present path ends at zero, with no forward line.",
        "PNG coverage": "Primary PNG names only. Numerical checks use all paths embedded in the HTML."
    })
    return log.write(work/"history_checks.csv")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("work", type=Path)
    cli.add_argument("--phase", type=Path, default=DEFAULT_PHASE)
    options = cli.parse_args()
    raise SystemExit(0 if run(options.work, options.phase) else 1)
