"""Construct monthly US J, I and X from already matured C08 market contracts.

Use C09_WORK for the private workspace. The only public output is a coverage
and hash ledger. Dates in joint.csv are reference month ends. A row becomes
usable on "available", never on the date its first contract started.

The first leg is the 5% price anchor. Its native directional hit frequency
sets the target for the second leg on their paired calendar. The two orders
of SPX and DXY therefore fit different contracts. Each month's fit uses
expanding data released by the *previous* month end. Hold that fit fixed over
the latest 252 or 756 completed paired contracts, including the current month.
These are overlapping descriptive windows, not independent observations.
"""
from __future__ import annotations

import csv
from hashlib import sha256
from itertools import product
import sys

import numpy as np
import pandas as pd

if __package__:
    from . import protocol
else:
    import protocol

sys.path[:0] = [str(protocol.REPO), str(protocol.REF)]
from hybrid import evolving, scanner
import joint_market as c08

ANCHORS = ("DXY", "SPX")
DRIVERS = ("SPX", "DXY", "US2Y", "US10Y", "VIX", "GOLD", "COPPER", "NDX")
PAIRS = tuple((a, b) for a, b in product(ANCHORS, DRIVERS) if a != b)
RATES = {"US2Y", "US10Y"}
SIGNS = {1: "up", -1: "dn"}
LOOKBACKS = (252, 756)
MIN_TRAIN = 252
CUT = pd.Timestamp("2026-12-16")
DAY = pd.Timedelta(days=1)
COLUMNS = ["series", "date", "available", "value", "eligible"]


def series_id(a, b, tenor, sa, sb, n, measure):
    return f"joint_{a}_{SIGNS[sa]}_{b}_{SIGNS[sb]}_t{tenor}_n{n}_{measure}"


def discovery_start(symbol):
    return pd.Timestamp("1976-01-01" if symbol in RATES else "1970-01-01")


def read_us(directory):
    """Read only US legs. Discard held-out dates before converting to numbers."""
    panels = {}
    for name, symbols in (("fx", ("DXY",)), ("cash", tuple(s for s in DRIVERS if s != "DXY"))):
        # Authenticate source bytes against cash_sources and fx_sources.
        # Held-out rows are hashed as opaque text, never parsed into the fit.
        with (protocol.HERE / f"{name}_sources.csv").open(newline="") as f:
            sources = {row["instrument"]: row for row in csv.DictReader(f)}
        field = "close_and_flag_sha256" if name == "fx" else "close_sha256"
        extra = ",False" if name == "fx" else ""
        hashes = {s: sha256(b"date,close,extra\n" if name == "fx" else b"date,close\n") for s in symbols}
        data = {s: {} for s in symbols}
        floors = {s: str(discovery_start(s).date()) for s in symbols}
        with (directory / f"{name}.csv").open(newline="") as handle:
            reader = csv.reader(handle)
            header = next(reader)
            if header[0] != "date" or len(set(header)) != len(header):
                raise ValueError(f"Ambiguous {name} header")
            columns = {s: header.index(s) for s in symbols}
            previous = ""
            for row in reader:
                day = row[0]
                if day <= previous:
                    raise ValueError(f"Non-increasing {name} calendar")
                previous = day
                for s, column in columns.items():
                    if not row[column]:
                        continue
                    hashes[s].update(f"{day},{row[column]}{extra}\n".encode())
                    if floors[s] <= day <= "2026-12-16":
                        data[s][day] = float(row[column])
        for symbol, observations in data.items():
            if hashes[symbol].hexdigest() != sources[symbol][field]:
                raise ValueError(f"Private input does not match the receipt for {symbol}")
            panels[symbol] = pd.Series(list(observations.values()), name=symbol, dtype=float,
                                       index=pd.DatetimeIndex(list(observations), name="date"))
    return panels


def observed(series, start, cut):
    """No filled dates, weekends or observations outside this US partition."""
    idx = series.index
    if not idx.is_monotonic_increasing or not idx.is_unique or not idx.equals(idx.normalize()):
        raise ValueError("Ambiguous observation calendar")
    result = series[(idx >= start) & (idx <= cut) & (idx.weekday < 5)].dropna()
    if not np.isfinite(result).all() or (series.name not in RATES and (result <= 0).any()):
        raise ValueError(f"Invalid market history for {series.name}")
    return result


def native_counts(anchor, t):
    """C08 native target, with one cumulative numerator per anchor direction."""
    v = anchor.to_numpy(dtype=float)
    _, keep = c08.coverage(anchor.index, t)
    move = scanner._changes(v, t, False)[keep]
    barrier = scanner._sizes(False)[1]
    counts = {sign: np.r_[0, np.cumsum(sign * move >= barrier)] for sign in SIGNS}
    return anchor.index[t:][keep], counts


def publication(common, rate):
    """Last known constituent, including H.15 delays around the 1990 switch."""
    if not rate:
        return common
    available = common + pd.to_timedelta(np.where(common.year < 1990, 14, 1), unit="D")
    return pd.DatetimeIndex(np.maximum.accumulate(available.to_numpy()))


def measures(first_hit, second_hit):
    """C08 integer numerators preserve exact ties in excess joint incidence."""
    n = len(first_hit)
    if not n or n != len(second_hit):
        raise ValueError("Inconsistent paired support")
    ab = int(first_hit.sum()) * int(second_hit.sum())
    j = int((first_hit & second_hit).sum())
    return j / n, ab / n**2, (j*n - ab) / n**2


def monthly(first, second, t, cut=CUT):
    """Compute one ordered pair and tenor. No events or subsequent moves enter."""
    a, b = first.name, second.name
    if (a, b) not in PAIRS or t not in c08.TENORS:
        raise ValueError("Outside the US joint grid")
    rate = b in RATES
    start = discovery_start(b)  # Both legs, including native A, start inside the partition.
    first, second = (observed(s, start, cut) for s in (first, second))
    common = first.index.intersection(second.index)
    if len(common) < MIN_TRAIN + t:
        return pd.DataFrame(columns=COLUMNS)
    base, x, y = c08.windows(first, second, t, rate_b=rate)
    if len(base) < MIN_TRAIN:
        return pd.DataFrame(columns=COLUMNS)
    native, counts = native_counts(first, t)
    expiry = pd.DatetimeIndex(base.expiry)
    known = publication(common, rate)[base.obs_ix.to_numpy() + t]
    epochs = np.r_[0, (np.diff(expiry.to_numpy("datetime64[D]")).astype(int) > 7).cumsum()]
    last = min(cut - DAY, expiry[-1] + 7*DAY)
    records = []
    for date in pd.date_range(expiry[MIN_TRAIN-1], last, freq="ME"):
        prior = date - pd.offsets.MonthEnd(1)
        n_native = native.searchsorted(prior, side="right")
        n_train = known.searchsorted(prior, side="right")
        end = expiry.searchsorted(date, side="right")
        if min(n_train, n_native) < MIN_TRAIN or date - expiry[end-1] > 7*DAY:
            continue
        available = max(date + DAY, known[end-1])
        if available > cut:
            continue
        widths = [n for n in LOOKBACKS if end >= n and epochs[end-n] == epochs[end-1]]
        if not widths:
            continue
        for sa in SIGNS:
            target = counts[sa][n_native] / n_native
            _, strike = evolving._calibrate(y[:n_train], np.ones(n_train, dtype=bool), rate, target)
            if strike is None:
                raise ValueError("Missing fit on covered history")
            threshold = strike / (100 if rate else 1)
            for n in widths:
                sample = slice(end-n, end)
                hit_a = sa*x[sample] >= scanner._sizes(False)[1]
                for sb in SIGNS:
                    hit_b = sb*y[sample] >= threshold
                    for measure, value in zip("JIX", measures(hit_a, hit_b), strict=True):
                        key = series_id(a, b, t, sa, sb, n, measure)
                        records.append((key, date, available, value, 1))
    return pd.DataFrame.from_records(records, columns=COLUMNS)


def build(panels):
    """Include empty histories in the source register. Hash the private series."""
    batches, receipts = [], []
    for (a, b), t in product(PAIRS, c08.TENORS):
        frame = monthly(panels[a], panels[b], t)
        if not frame.empty:
            batches.append(frame)
        groups = dict(tuple(frame.groupby("series", sort=False)))
        for (sa, sb), n, label in product(c08.SIDES, LOOKBACKS, "JIX"):
            key = series_id(a, b, t, sa, sb, n, label)
            rows = groups.get(key, frame.iloc[:0])
            digest = sha256(rows.to_csv(index=False, lineterminator="\n").encode()).hexdigest()
            receipts.append(dict(series=key, anchor=a, driver=b, side_a=sa, side_b=sb, tenor=t,
                                 windows=n, statistic=label, n=len(rows),
                                 first=rows.date.iloc[0].date() if len(rows) else "",
                                 last=rows.date.iloc[-1].date() if len(rows) else "",
                                 last_available=rows.available.iloc[-1].date() if len(rows) else "",
                                 series_sha256=digest))
    sources = pd.DataFrame(receipts).sort_values("series").reset_index(drop=True)
    result = pd.concat(batches, ignore_index=True).sort_values(["series", "date"]).reset_index(drop=True)
    if (not sources.series.is_unique or len(sources) != 672 or sources.n.sum() != len(result)
            or result.duplicated(["series", "available"]).any() or result.duplicated(["series", "date"]).any()
            or not (result.date < result.available).all() or result.available.max() > CUT
            or not result.date.dt.is_month_end.all() or not np.isfinite(result.value).all()):
        raise ValueError("Invalid monthly release panel")
    return result, sources


def main():
    protocol.verify()
    if not (protocol.HERE / "primary_receipt.json").is_file():
        raise RuntimeError("The sealed A1 and A2 output receipt is required")
    directory = (protocol.WORK / "inputs").resolve()
    if protocol.REPO in (directory, *directory.parents):
        raise ValueError("Use a private workspace outside the checkout")
    result, sources = build(read_us(directory))
    pending = directory / "joint.pending"
    result.to_csv(pending, index=False, lineterminator="\n")
    restored = pd.read_csv(pending, parse_dates=["date", "available"], float_precision="round_trip")
    pd.testing.assert_frame_equal(restored, result, check_exact=True)
    receipt = protocol.HERE / "joint_sources.csv"
    body = sources.to_csv(index=False, lineterminator="\n").encode()
    if receipt.exists() and receipt.read_bytes() != body:
        raise ValueError("Unexpected change in joint input coverage or values")
    if not receipt.exists():
        receipt.write_bytes(body)
    pending.replace(directory / "joint.csv")
    print(f"{len(sources)} joint inputs, {(sources.n > 0).sum()} with coverage, {len(result)} monthly records")


if __name__ == "__main__":
    main()
