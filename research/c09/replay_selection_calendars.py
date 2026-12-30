"""Calendar reconstruction for the original C08 selection replay only."""

from __future__ import annotations

from base64 import b64encode
from collections import defaultdict
from csv import DictReader
from dataclasses import dataclass
import gzip
from hashlib import sha256
from io import TextIOWrapper
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
TIMELINE = pd.date_range("1900-01-01", "2026-12-16")
DAYS = len(TIMELINE)
MONTH = TIMELINE.month.to_numpy()
YEAR = TIMELINE.year.to_numpy()
BUSINESS = TIMELINE.weekday < 5
SIX = ((TIMELINE + pd.DateOffset(months=6)) - TIMELINE[0]).days.to_numpy()
KEY = ("series", "economy", "family", "instrument", "event")
PHASES = ("all", "2000-17", "2018+", "strict")


def index(values):
    return (pd.DatetimeIndex(values) - TIMELINE[0]).days.to_numpy(dtype=np.int32)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def check_inputs(work):
    c08 = work / "research" / "c08"
    hashes = json.loads((HERE / "manifest.json").read_text())["c08_sha256"]
    for name in ("C08_tables.zip", "macro_dates.csv.gz", "macro_map.csv", "phase_changes.csv.gz",
                 "lead_calendar.csv.gz", "shortlist.csv", "policy_moves.csv", "policy_coverage.csv",
                 "events/equity.csv", "events/fx.csv", "events/macro.csv", "events/policy.csv"):
        assert digest(c08 / name) == hashes[name], name
    inputs = json.loads((HERE / "grid.json").read_text())["input_hashes"]
    for name in ("cash.csv", "fx.csv"):
        assert digest(work / "inputs" / name) == inputs[name], name
    with ZipFile(c08 / "C08_tables.zip") as archive:
        with archive.open("turning_point_table.csv") as table:
            rows = list(DictReader(TextIOWrapper(table, encoding="utf-8")))
    reference = {tuple(r[f] for f in (*KEY, "period")): r for r in rows}
    roster = sorted({k[:-1] for k in reference})
    assert len(reference) == len(rows) == 14840 and len(roster) == 3710
    assert set(reference) == {(*key, p) for key in roster for p in PHASES}
    return c08, reference, roster


def connected(anchors, max_gap):
    """Bridge short gaps and preserve isolated observations."""
    dates = np.unique(anchors)
    mask = np.zeros(DAYS, dtype=bool)
    if len(dates):
        for run in np.split(dates, np.flatnonzero(np.diff(dates) > max_gap) + 1):
            mask[run[0]:run[-1]+1] = True
    return mask


def market_data(path, symbols):
    prices = pd.read_csv(path, index_col="date", usecols=["date", *symbols],
                         float_precision="round_trip", low_memory=False)
    prices.index = index(prices.index)
    assert prices.index.is_unique
    prices = prices.sort_index().loc[0:DAYS-1]
    return {name: series.dropna() for name, series in prices.items()}


def spot_masks(series):
    """Identify possible impulse endpoints independently of size or sign."""
    actual = series.index.to_numpy()
    assert BUSINESS[actual].all() and (series > 0).all()
    weekdays = np.flatnonzero(BUSINESS)
    weekdays = weekdays[(weekdays >= actual[0]) & (weekdays <= actual[-1])]
    slots = weekdays.searchsorted(actual)
    logp = np.full(len(weekdays), np.nan)
    logp[slots] = np.log(series.to_numpy())
    changes = np.diff(logp, prepend=np.nan)
    valid = np.isfinite(changes)
    start = weekdays.searchsorted(weekdays - 364)

    def trailing(v):
        sums = np.cumsum(np.r_[0, v])
        return sums[1:] - sums[start]

    count = trailing(valid)
    total = trailing(np.nan_to_num(changes))
    variable = count * trailing(np.nan_to_num(changes**2)) > total**2
    base = (weekdays - weekdays[0] >= 365) & (count >= 126) & variable
    epoch = np.full(len(weekdays), -1)
    epoch[slots] = np.cumsum(np.r_[1, np.diff(actual) > 7])
    present = np.cumsum(np.r_[0, epoch >= 0])
    ok = np.zeros(len(weekdays), dtype=bool)
    for h in (21, 42, 63):
        enough = (present[h+1:] - present[:-h-1]) * 5 >= 4 * (h+1)
        ok[h:] |= enough & base[:-h] & (epoch[h:] >= 0) & (epoch[h:] == epoch[:-h])
    candidate = weekdays[ok]
    alarm = connected(candidate, 7)
    alarm[weekdays[-22]+1:] = False
    return candidate, alarm


def stock_masks(series, rows):
    """Censor the final unresolved extreme in each continuous close history."""
    actual = series.index.to_numpy()
    prices = series.to_numpy()
    starts = np.r_[0, np.flatnonzero(np.diff(actual) > 30) + 1]
    masks = {name: connected(actual, 30) for name in ("peak", "trough", "stabilisation")}
    for lo, hi in zip(starts, np.r_[starts[1:], len(actual)]):
        states = [(r.known, r.event) for r in rows
                  if r.event != "trough" and actual[lo] <= r.date <= actual[hi-1]]
        anchor, previous = max(states, default=(actual[lo], "stabilisation"))
        tail = prices[actual.searchsorted(anchor):hi][::-1]
        # Reverse order resolves equal extrema toward the segment end.
        if previous == "peak":
            unresolved = actual[hi - 1 - np.argmin(tail)]
            label = "trough"
        else:
            unresolved = actual[hi - 1 - np.argmax(tail)]
            label = "peak"
        masks[label][unresolved:actual[hi-1]+1] = False
    return {name: (actual, mask) for name, mask in masks.items()}


def bank_windows(c08):
    banks = pd.read_csv(c08 / "policy_coverage.csv").set_index("economy").instrument.to_dict()
    moves = pd.read_csv(c08 / "policy_moves.csv")
    spans = defaultdict(list)
    for (country, _), block in moves.groupby(["economy", "segment"]):
        lo, = index(block.loc[block.clock == "open", "date"])
        hi, = index(block.loc[block.clock == "close", "date"])
        public = block.loc[(block.eligible == 1) & (block.move != 0), "published"]
        first = min(index(public), default=hi+1)
        if country != "USA":
            first = min(first, SIX[lo])
        spans[banks[country]].append((lo, first, hi))
    return spans


def policy_masks(spans, event, strict):
    pause = int(event.startswith(("last_", "penultimate_"))) + int(event.startswith("penultimate_"))
    mask = np.zeros(DAYS, dtype=bool)
    for opened, dated, closed in spans:
        cutoff = closed
        for _ in range(pause):
            cutoff = SIX.searchsorted(cutoff, side="right") - 1
        mask[dated if strict else opened:cutoff+1] = True
    return np.flatnonzero(mask & BUSINESS), mask


def macro_windows(c08):
    tape = pd.read_csv(c08 / "macro_dates.csv.gz", keep_default_na=False)
    freq = pd.read_csv(c08 / "macro_map.csv").set_index("series").freq.to_dict()
    windows = {}
    for name, records in tape.loc[tape.known != ""].groupby("series"):
        gap = 150 if freq[name] == "Q" else 125 if name == "IP_CHN" else 75
        dates = index(records.date)
        eligible = dates[records.eligible == 1]
        mask = connected(dates, gap)
        windows[name, False] = dates, mask
        windows[name, True] = eligible, mask & connected(eligible, gap)
    return windows


def phase_codes(c08):
    changes = pd.read_csv(c08 / "phase_changes.csv.gz", keep_default_na=False)
    labels = sorted(set(changes.phase))
    assert labels[0] == ""
    codes = {}
    for country, group in changes.groupby("economy"):
        group = group.sort_values("date")
        starts = index(group.date)
        assert starts[0] == 0 and np.all(np.diff(starts) > 0)
        run_lengths = np.diff(np.r_[starts, DAYS])
        states = np.repeat([labels.index(label) for label in group.phase], run_lengths)
        before = np.r_[0, states[:-1]]
        codes[country] = np.where(before > 0, 12 * before + MONTH, -1)
    return codes


def event_data(c08):
    by_target = defaultdict(list)
    by_market = defaultdict(list)
    for source in ("policy", "macro", "equity", "fx"):
        table = pd.read_csv(c08 / f"events/{source}.csv")
        table["date"] = index(table.date)
        table["known"] = index(table.known)
        if "eligible" not in table:
            table["eligible"] = 1
        for r in table.itertuples():
            assert 0 <= r.date <= r.known < DAYS
            by_market[r.family, r.instrument].append(r)
            countries = [r.economy]
            if r.economy == "EMU" and (source == "policy" or r.instrument == "EURUSD"):
                countries += ["DEU", "NLD", "FRA", "ITA", "ESP", "IRL"]
            for country in countries:
                by_target[country, r.family, r.instrument, r.event].append((r.date, r.eligible))
    return by_target, by_market


def signature(mask):
    return sha256(b64encode(np.packbits(mask).tobytes())).hexdigest()


@dataclass
class Window:
    raw: np.ndarray
    permitted: np.ndarray
    dates: np.ndarray
    strata: np.ndarray
    complete: np.ndarray


def reconstruct(work, c08, roster):
    targets = sorted({key[1:] for key in roster})
    codes = phase_codes(c08)
    events, market = event_data(c08)
    banks = bank_windows(c08)
    macro = macro_windows(c08)
    spot = market_data(work / "inputs" / "fx.csv", {s for _, f, s, _ in targets if f == "fx"})
    stock = market_data(work / "inputs" / "cash.csv",
                        {s for _, f, s, _ in targets if f.startswith("equity")})
    fx = {s: spot_masks(z) for s, z in spot.items()}
    equity = {(f, s): stock_masks(stock[s], records) for (f, s), records in market.items()
              if f.startswith("equity") and s in stock}
    masks, routes = {}, {}
    for target in targets:
        country, family, sym, label = target
        pairs = sorted(events[target])
        raw = np.asarray([d for d, _ in pairs], dtype=np.int32)
        assert len(raw) == len(np.unique(raw))
        for strict in (False, True):
            permitted = np.asarray([d for d, e in pairs if e or not strict], dtype=np.int32)
            if family.startswith("equity"):
                grid, alarm = equity[family, sym][label]
            elif family == "fx":
                grid, alarm = fx[sym]
            elif family == "policy":
                grid, alarm = policy_masks(banks[sym], label, strict)
            elif sym in ("NBER", "EABCN"):
                first = min(r.date for r in market[family, sym])
                alarm = np.arange(DAYS) >= first
                endings = TIMELINE.is_month_end if sym == "NBER" else TIMELINE.is_quarter_end
                grid = np.flatnonzero(endings & alarm)
            else:
                assert family == "macro"
                grid, alarm = macro.get((sym, strict), ([], np.zeros(DAYS, dtype=bool)))
            possible = np.zeros(DAYS, dtype=bool)
            possible[grid] = True
            possible[permitted] = True
            dates = np.flatnonzero(possible).astype(np.int32)
            tags = codes[country][dates].astype(np.int16)
            gaps = np.cumsum(np.r_[0, ~alarm])
            complete = np.zeros(DAYS, dtype=bool)
            complete[:DAYS-270] = gaps[271:] == gaps[30:DAYS-240]
            masks[target, strict] = Window(raw, permitted, dates, tags, complete)
            routes["|".join((*target, str(int(strict))))] = [signature(possible), signature(alarm)]
    return masks, routes


def compare_routes(routes):
    """Only after reconstruction. No support masks from the analysis enter scoring."""
    with gzip.open(HERE / "c08_support.json.gz", "rt") as stream:
        recorded = json.load(stream)["routes"]
    return [k for k, route in routes.items() if route != recorded.get(k)]
