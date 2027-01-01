"""Export the 252-session, 0.5 ATR study at its original close.

Run with the corrected study's C23_WORK or --work DIR. Only the writer needs
the tapes, CFTC cache and study dependencies. Run with --check for a read-only
comparison to today.json. To replay the archive alone, use the standard library
and call replay(json.load(gzip.open("history.json.gz"))).

All scalar changes are signed percentage points or bp. q and a are integers
in 1e-5 of the starting raw close, or a alone in 0.1 bp. For funds paying
distributions, f is the initial ratio of the adjusted series to the raw close
times 1e5. Use f + a[i] as the denominator for a return from i. q still tracks
the raw range series. Futures use the absolute raw denominator through negative
WTI. A truncated tail (feed break or cut date) has cut=true.

Calendar n counts years complete at both horizons. EV.since dates the first
usable input on the tape (a released rank or ten completed seasonal pairs).
The joint year needs both on the same close. The hit lists require an inside
close at age 21 or later in a finished stay.

Finished stays cannot identify the *open* observation. Only on active markets,
at_cut carries side, start and zone bits. Its extra map gives one observation
[entry, regime, move5, move10] per qualifying stay without a daily path. For
paths, delta stores only the two residuals from integer encoding at that entry
in trillionths of the native unit. Both maps are keyed by stay start and apply
only at this cut's age. They contain no levels or computed card statistics.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import os
from collections import defaultdict
from pathlib import Path
from statistics import fmean, median

ROOT = Path(__file__).resolve().parents[1]
CUT = "2026-12-24"
HORIZONS = (5, 10)
SIDES = {"low": 1, "high": -1}
SIGNALS = {"crowd": "crowd_for", "season": "season_for", "both": "season_for+crowd_for"}
AXES = {
    "vix": {"a": "above", "b": "below", "x": "just crossed", "n": "no VIX reading"},
    "dollar": {"a": "above", "b": "below", "x": "just crossed", "n": "no dollar reading"},
    "curve_level": {"i": "inverted", "f": "flat", "s": "steep", "n": "no curve reading"},
}
SCALE = 100_000
RESIDUAL = 10**12


def path_move(stay, i, h):
    """Decode a path difference in card units, with no wrapping or interpolation."""
    j = i + h
    if j >= len(stay["a"]):
        return None
    change = stay["a"][j] - stay["a"][i]
    if "q" not in stay:
        return change / 10
    divisor = abs(stay["f"] + stay["a"][i] if "f" in stay else stay["q"][i])
    return 100 * change / divisor if divisor else None


def observations(market):
    """One first inside close at or after age per finished stay that reached it."""
    current = market["at_cut"]
    age = len(current["z"])
    for stay in market[current["side"]]:
        if stay["n"] < age:
            continue
        start = stay["s"]
        if "z" not in stay:
            yield (start, *current["extra"][start])
            continue
        i = stay["z"].index("1", age - 1)
        delta = current["delta"].get(start, (0, 0))
        changes = []
        for h, correction in zip(HORIZONS, delta, strict=True):
            move = path_move(stay, i, h)
            changes.append(None if move is None else move + correction / RESIDUAL)
        yield start, stay["d"][i], stay["r"][i], *changes


def summarize(values, side):
    values = [x for x in values if x is not None]
    up = [x for x in values if x > 0]
    down = [x for x in values if x < 0]

    def stat(fn, xs):
        return round(fn(xs), 9) if xs else None

    return {
        "n": len(values),
        "up": len(up),
        "down": len(down),
        "flat": values.count(0),
        "median": stat(median, values),
        "median_up": stat(median, up),
        "median_down": stat(median, down),
        "mean": stat(fmean, values),
        "worst": stat(min if side == "low" else max, values),
    }


def replay(history):
    """Pure check of the frozen snapshot. Counts include missing regime states."""
    cards = {}
    for key, market in history["markets"].items():
        if "at_cut" not in market:
            continue
        current = market["at_cut"]
        side, bits = current["side"], current["z"]
        finished = len(market[side])
        samples = list(observations(market))
        regime = {
            name: {label: sum(row[2][k] == code for row in samples) for code, label in labels.items()}
            for k, (name, labels) in enumerate(AXES.items())
        }
        cards[key] = {
            "side": side,
            "start": current["s"],
            "age": len(bits),
            "closes_outside": bits.count("0"),
            "finished": finished,
            "ended_before": finished - len(samples),
            "reached": len(samples),
            "regime": regime,
        }
        for k, h in enumerate(HORIZONS, 3):
            cards[key][str(h)] = summarize((row[k] for row in samples), side)
    return {"cut": history["cut"], "markets": cards}


def require(ok, context):
    if not ok:
        raise AssertionError(context)


def verify(history, check, today):
    """Use today only as an independent oracle after decoding the written format."""
    actual = check["markets"]
    expected = {m["market"]: m for m in today["markets"] if "252" in m["zones"]}
    require(check["cut"] == today["as_of"] == CUT, "wrong cut")
    require(len(actual) == 49 and actual.keys() == expected.keys(), actual.keys() ^ expected.keys())
    for key, m in expected.items():
        card, groups = actual[key], m["groups"]
        zone = m["zones"]["252"]
        require(m["past_signal"] == "252" and zone["margin"] == 0.5, key)
        for field in ("side", "start", "age", "closes_outside"):
            require(card[field] == zone[field] == m[field], (key, field))
        require(card["finished"] == groups["completed"] == zone["prior_n"], key)
        require(card["ended_before"] == groups["ended_before"]["n"], key)
        require(card["reached"] == groups["reached"]["n"] == zone["prior_reached"], key)
        past = [p for p in m["past"] if p["entry"]]
        require(len(past) == card["reached"], key)
        for obs, case in zip(observations(history["markets"][key]), past, strict=True):
            start, entry, tag, *moves = obs
            require((start, entry) == (case["start"], case["entry"]), (key, start, entry))
            for code, (axis, labels) in zip(tag, AXES.items(), strict=True):
                require(labels[code] == case["regime"][axis], (key, entry, axis))
            for h, move in zip(HORIZONS, moves, strict=True):
                ref = case["moves"][str(h)]
                published = None if move is None else round(move, 9)
                require(published == ref, (key, entry, h, published, ref))
        for axis, states in card["regime"].items():
            for label, n in states.items():
                require(n == sum(p["regime"][axis] == label for p in past), (key, axis, label))
        for h in map(str, HORIZONS):
            stats = card[h]
            # Use all native moves, including those without a full pre-entry SD60.
            ref = groups["reached"]["from_age"][h]
            for field in ("n", "median", "mean", "worst"):
                require(stats[field] == ref[field], (key, h, field, stats[field], ref[field]))
            native = [p["moves"][h] for p in past if p["moves"][h] is not None]
            require(stats["flat"] == native.count(0), (key, h, "flat"))
            conditional = groups["conditional_on_reaching"][h]
            for direction, sign in (("up", 1), ("down", -1)):
                part = [x for x in native if x * sign > 0]
                require(stats[direction] == len(part), (key, h, direction))
                if stats["n"] == conditional["n"]:
                    label = "bounce" if SIDES[card["side"]] == sign else "continuation"
                    require(
                        stats[direction] == conditional[label]["n"]
                        and stats["median_" + direction] == conditional[label]["median"],
                        (key, h, label),
                    )
                # Individual changes in past are already rounded to nine places.
                require(
                    same(stats["median_" + direction], median(part) if part else None),
                    (key, h, direction, "median"),
                )


def same(x, y):
    return x == y or (x is not None and y is not None and abs(x - y) <= 1.0001e-9)


def records(path):
    with path.open(encoding="utf-8", newline="") as f:
        yield from csv.DictReader(f)


def selected(rows):
    """Ceiling of 30% with a floor of eight. Most recent wins a length tie."""
    count = max(8, (3 * len(rows) + 9) // 10)
    longest = sorted(rows, key=lambda r: (int(r["age"]), r["start"]), reverse=True)
    return {r["start"] for r in longest[:count]}


FRONTS = {"GOLD_FUT": "GC", "SILVER_FUT": "SI", "COPPER": "HG", "WTI": "CL", "BRENT": "BZ", "NATGAS": "NG"}


def sources(meta, segments):
    key = meta["market"]
    future = key in FRONTS
    yahoo = f"Yahoo {FRONTS[key]}=F front" if future else meta["source"]
    labels = {
        "Yahoo": (yahoo, "daily front close dated in New York" if future else "local exchange close"),
        "FedNoon": ("Fed H.10", "noon New York fixing"),
        "DukaNY": ("Dukascopy", "17:00 New York bid, direct or matched legs"),
        "SpotNY": ("Dukascopy spot", "17:00 New York bid or last short-day bid"),
        "YahooNY": ("Yahoo hourly", "hour ending at 17:00 New York"),
        "ECB": ("ECB", "euro reference fixing"),
        "FedH15": ("Fed H.15", "daily constant maturity yield"),
        "Treasury1": ("US Treasury", "daily par curve"),
        "Treasury": ("US Treasury", "daily par curve"),
        "EIA": ("EIA NYMEX", "front settlement"),
        "LBMA": (
            "London fixing",
            "London gold PM fixing" if key == "GOLD_FUT" else "London silver noon fixing",
        ),
        "Official": (meta["source"], "official daily yield"),
    }
    names, clocks = [], []
    for row in segments:
        name, clock = labels[row["segment"]]
        if names:
            name = (
                "resumed "
                if row["segment"] == "Treasury" and "US Treasury" in names[-1]
                else name + " from "
            ) + row["start"]
        names.append(name)
        if not clocks or clocks[-1] != clock:
            clocks.append(clock)
    return ", then ".join(names), ", then ".join(clocks)


def calendar(days, value, block):
    """One common sample for both horizons, including completed 2026 anchors.

    Use the study's first quote within seven calendar days, rolling Feb 29
    to March 1 in ordinary years. A December holiday can spill into January.
    Volatility uses the 60 session changes ending at the anchor.
    """
    import numpy as np
    import pandas as pd

    values = pd.Series(value)
    vol = values.groupby(block).diff().rolling(60).std().to_numpy()
    leap = np.arange("2000-01-01", "2001-01-01", dtype="datetime64[D]")
    months = leap.astype("datetime64[M]")
    dom = leap - months.astype("datetime64[D]")
    years = days[[0, -1]].astype("datetime64[Y]").astype(int) + 1970
    shifts = (np.arange(years[0], years[1] + 1) - 2000) * np.timedelta64(12, "M")
    target = (months[:, None] + shifts).astype("datetime64[D]") + dom[:, None]
    anchor = days.searchsorted(target)
    valid = anchor + 20 < len(days)
    i = anchor[valid]
    valid[valid] = (
        (days[i] - target[valid] <= np.timedelta64(7, "D"))
        & (block[i] == block[i + 20])
        & np.isfinite(vol[i])
        & (vol[i] > 0)
    )
    i = anchor[valid]
    n = valid.sum(axis=1)
    result = [[int(k)] for k in n]
    for h in (10, 20):
        moves = np.full(anchor.shape, np.nan)
        moves[valid] = (value[i + h] - value[i]) / (vol[i] * math.sqrt(h))
        med = np.full(len(leap), np.nan)
        med[n > 0] = np.nanmedian(moves[n > 0], axis=1)
        for row, up, x in zip(result, (moves > 0).sum(axis=1), med, strict=True):
            row.extend([int(up), round(float(x), 2) if row[0] else None])
    # Date the first usable input independently of the first extreme. At
    # an actual session of a given month/day, the tenth paired anniversary
    # must have finished strictly earlier. The current year cannot qualify.
    eligible = n >= 10
    tenth = (valid[eligible].cumsum(axis=1) >= 10).argmax(axis=1)
    end = days[anchor[eligible, :][np.arange(len(tenth)), tenth] + 20]
    quoted = days[np.minimum(anchor[eligible], len(days) - 1)] == target[eligible]
    # In ordinary years March 1 has its own row. Ignore the synthetic Feb 29.
    actual = target[eligible].astype("datetime64[M]") == months[eligible, None] + shifts
    ready = np.zeros(len(days), dtype=bool)
    ready[anchor[eligible][quoted & actual & (target[eligible] > end[:, None])]] = True
    return {str(day)[5:]: row for day, row in zip(leap, result, strict=True)}, ready


def coverage(dates, season, crowd):
    """First availability, including gaps in rank histories such as Russell futures."""

    def year(mask):
        return int(dates[mask.argmax()][:4]) if mask.any() else None

    return {"crowd": year(crowd), "season": year(season), "both": year(crowd & season)}


class Study:
    """Indices into the frozen main case registry. No refitting or signal search."""

    def __init__(self, work):
        import numpy as np

        self.work = work
        folder = work / "study"
        self.meta = {m["market"]: m for m in records(folder / "included.csv")}
        cases = np.load(folder / "cases.npy", mmap_mode="r")
        self.index = {
            tuple(key): cases[a:b]
            for key, a, b in json.loads((folder / "cases.json").read_text())
            if key[:2] in (["E_any", "21+"], ["B_days", "1"])
        }
        fields = ["day", *AXES, "low_start", "high_start", "native10", "native60"]
        self.daily = {k: np.load(folder / f"daily_{k}.npy", mmap_mode="r") for k in fields}

    def rows(self, span, key):
        q = self.index[key]
        i, j = q.searchsorted([span.start, span.stop])
        return q[i:j] - span.start


class Tape:
    """One corrected tape in memory. Serialize changes and zone membership only."""

    def __init__(self, study, key):
        import numpy as np
        import pandas as pd

        self.study, self.key = study, key
        meta = study.meta[key]
        self.unit = "bp" if meta["unit"] == "bp" else "%"
        self.fund = meta["asset_class"] == "Fund"
        path = study.work / "bars" / (key + ".csv")
        require(hashlib.sha256(path.read_bytes()).hexdigest() == meta["tape_sha256"], (key, "tape"))
        bars = pd.read_csv(path, float_precision="round_trip")
        self.dates = bars.date.tolist()
        self.clocks = bars.clock.to_numpy()
        self.idx = {d: i for i, d in enumerate(self.dates)}
        self.days = bars.date.to_numpy(dtype="datetime64[D]")
        offset = int(float(meta["offset"]))
        self.span = slice(offset, offset + int(meta["n"]))
        require(
            self.dates[-1] <= CUT
            and self.dates == sorted(self.idx)
            and np.array_equal(study.daily["day"][self.span], self.days.astype(int)),
            (key, "dates"),
        )
        self.close = bars.close.to_numpy(dtype=float)
        self.value = bars.value.to_numpy(dtype=float)
        require(np.isfinite(self.value).all() and np.isfinite(self.close).all(), (key, "missing data"))
        if key in {"GOLD_FUT", "SILVER_FUT", "COPPER"}:
            require(np.array_equal(self.close, self.value) and "value_adjusted" in bars, (key, "raw front"))
        self.divisor = (
            np.ones(len(bars))
            if self.unit == "bp"
            else np.abs(self.close if key in FRONTS else self.value) / 100
        )
        self.block = np.cumsum(
            np.r_[
                True,
                (np.diff(self.days) > np.timedelta64(30, "D"))
                | (bars.segment.to_numpy()[1:] != bars.segment.to_numpy()[:-1]),
            ]
        )
        self.ratio = float(next(records(study.work / "atr" / (key + ".csv")))["ratio"])
        tags = []
        for axis, labels in AXES.items():
            encode = {v: k for k, v in labels.items()}
            encode[""] = "n"
            tags.append([encode[x] for x in study.daily[axis][self.span].tolist()])
        self.regime = list(map("".join, zip(*tags, strict=True)))
        self.zones = {}
        for side, sign in SIDES.items():
            flags = np.full(len(bars), b"0", dtype="S1")
            flags[study.rows(self.span, ("B_days", "1", "reached", "daily", sign))] = b"1"
            self.zones[side] = flags.tobytes().decode("ascii")

    def move(self, i, j):
        if j >= len(self.dates) or self.block[i] != self.block[j] or self.divisor[i] == 0:
            return None
        return float((self.value[j] - self.value[i]) / self.divisor[i])

    def bits(self, row):
        a, b = self.idx[row["start"]], self.idx[row["last_inside"]]
        z = self.zones[row["side"]][a : b + 1]
        require(
            z[0] == z[-1] == "1"
            and len(z) == int(row["age"])
            and z.count("0") == int(row["closes_outside"]),
            (self.key, row["start"], "zone"),
        )
        return z

    def stay(self, row, detailed):
        import numpy as np

        a, b, c = (self.idx[row[k]] for k in ("start", "end", "confirmed_on"))
        z = self.bits(row)
        require(
            row["end"] == row["last_inside"] and b + 3 <= c and self.block[a] == self.block[c],
            (self.key, row["start"], "confirmation"),
        )

        def change(i, j):
            x = self.move(i, j)
            return None if x is None else round(x, 9)

        out = {
            "s": row["start"],
            "e": row["end"],
            "c": row["confirmed_on"],
            "n": len(z),
            "out": z.count("0"),
            "b5": change(b, b + 5),
            "bc": change(b, c),
            "a5": change(c, c + 5),
            "px": bool(int(row["proxy_atr"])),
        }
        if detailed:
            stop = b + 1
            while stop < min(len(self.days), b + 11) and self.block[stop] == self.block[b]:
                stop += 1
            out.update(d=self.dates[a:stop], z=z)
            change_path = self.value[a:stop] - self.value[a]
            if self.unit == "bp":
                scaled = change_path * 10
            else:
                require(self.close[a] != 0, (self.key, row["start"], "zero start"))
                out["q"] = np.rint(self.close[a:stop] / self.close[a] * SCALE).astype(int).tolist()
                scaled = change_path / self.close[a] * SCALE
                if self.fund and not np.array_equal(self.close[a:stop], self.value[a:stop]):
                    out["f"] = round(float(self.value[a] / self.close[a] * SCALE))
            out["a"] = np.rint(scaled).astype(int).tolist()
            out["r"] = self.regime[a : b + 1]
            if stop < b + 11:
                out["cut"] = True
        return out

    def evidence(self, side, finished, since):
        """The joint first hit has its own dates, distinct from the separate hits."""
        ev = {"since": since}
        starts = self.study.daily[side + "_start"][self.span] - self.span.start
        for name, signal in SIGNALS.items():
            prefix = ("E_any", "21+", signal)
            hits = self.study.rows(self.span, (*prefix, "first_hit", SIDES[side]))
            seen = set()
            ev[name] = []
            for i in hits:
                a = starts[i]
                if a not in finished:
                    continue
                require(
                    a not in seen and a + 20 <= i <= finished[a] and self.zones[side][i] == "1",
                    (self.key, side, signal, self.dates[i]),
                )
                seen.add(a)
                case = [self.dates[i]]
                for h in (10, 60):
                    native = float(self.study.daily[f"native{h}"][self.span.start + i])
                    value = native if math.isfinite(native) else None
                    require(same(value, self.move(i, i + h)), (self.key, self.dates[i], h))
                    case.append(round(value, 9) if value is not None else None)
                ev[name].append(case)
        return ev

    def at_cut(self, row, finished):
        """Minimal per-case information missing from the restricted, rounded paths."""
        side = row["side"]
        bits = self.bits(row)
        extra, delta = {}, {}
        for stay in finished:
            if stay["n"] < len(bits):
                continue
            a = self.idx[stay["s"]]
            i = self.zones[side].index("1", a + len(bits) - 1, a + stay["n"])
            moves = [self.move(i, i + h) for h in HORIZONS]
            if "d" not in stay:
                extra[stay["s"]] = [self.dates[i], self.regime[i], *moves]
                continue
            correction = []
            for h, x in zip(HORIZONS, moves, strict=True):
                approx = path_move(stay, i - a, h)
                require((approx is None) == (x is None), (self.key, stay["s"], h))
                correction.append(0 if x is None else round((x - approx) * RESIDUAL))
            if any(correction):
                delta[stay["s"]] = correction
        return {"side": side, "s": row["start"], "z": bits, "extra": extra, "delta": delta}


def build(work):
    import numpy as np
    from positioning import CACHE, positions

    study = Study(work)
    receipts = {m["market"]: m for m in records(ROOT / "data_sources.csv") if m["status"] == "use"}
    require(study.meta.keys() == receipts.keys(), "study universe")
    cftc = hashlib.sha256(CACHE.read_bytes()).hexdigest()
    require({r["sha256"] for r in records(ROOT / "cftc_sources.csv")} == {cftc}, "CFTC receipt")
    segments, groups, active = defaultdict(list), defaultdict(list), {}
    for row in records(ROOT / "source_segments.csv"):
        segments[row["market"]].append(row)
    for row in records(ROOT / "stays.csv"):
        if row["L"] != "252":
            continue
        key = row["market"]
        require(float(row["margin"]) == 0.5 and key in receipts, (key, "main rule"))
        if row["end_type"] == "third_beyond_margin":
            groups[key, row["side"]].append(row)
        elif row["end_type"] == "open" and row["last_inside"] == CUT:
            require(key not in active, (key, "duplicate current stay"))
            active[key] = row
    markets = {}
    for key, meta in sorted(receipts.items()):
        require(study.meta[key]["tape_sha256"] == meta["tape_sha256"], (key, "receipt"))
        tape = Tape(study, key)
        source, close_cut = sources(meta, segments[key])
        market = {
            "name": meta["name"],
            "asset_class": meta["asset_class"],
            "unit": tape.unit,
            "start_year": int(meta["start"][:4]),
            "source": source,
            "close_cut": close_cut,
            "atr_ratio": tape.ratio,
        }
        season, ready = calendar(tape.days, tape.value, tape.block)
        rank = positions(key, tape.days, tape.clocks)["cftc_rank"]
        since = coverage(tape.dates, ready, np.isfinite(rank))
        ev = {}
        for side in SIDES:
            rows = sorted(groups[key, side], key=lambda r: r["start"])
            paths = selected(rows)
            market[side] = [tape.stay(row, row["start"] in paths) for row in rows]
            finished = {tape.idx[s["s"]]: tape.idx[s["e"]] for s in market[side]}
            ev[side] = tape.evidence(side, finished, since)
        market["season"] = season
        market["evidence"] = ev
        if key in active:
            market["at_cut"] = tape.at_cut(active[key], market[active[key]["side"]])
        markets[key] = market
    return {"cut": CUT, "markets": markets}


def pack(history):
    payload = json.dumps(history, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
    buffer = io.BytesIO()
    with gzip.GzipFile(filename="", fileobj=buffer, mode="wb", compresslevel=9, mtime=0) as gz:
        gz.write(payload)
    return buffer.getvalue()


def export(work, output, check_only=False):
    archive = output / "history.json.gz"
    snapshot = output / f"check_{CUT}.json"
    data = archive.read_bytes() if check_only else pack(build(work))
    history = json.loads(gzip.decompress(data))
    check = replay(history)
    verify(history, check, json.loads((ROOT / "today.json").read_text()))
    encoded = (json.dumps(check, allow_nan=False, indent=2) + "\n").encode()
    if check_only:
        require(snapshot.read_bytes() == encoded, "published replay differs")
    else:
        output.mkdir(parents=True, exist_ok=True)
        archive.write_bytes(data)
        snapshot.write_bytes(encoded)
    print(len(history["markets"]), "markets,", len(check["markets"]), "cards verified")
    print(len(data), "bytes, sha256", hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--work", type=Path, default=os.environ.get("C23_WORK", "/workspace/scratch/c23_corrected")
    )
    parser.add_argument("--output", type=Path, default=ROOT / "live")
    parser.add_argument("--check", action="store_true", help="verify both files offline without writing")
    args = parser.parse_args()
    if not args.check:
        os.environ["C23_WORK"] = str(args.work)  # positioning reads this on import
    export(args.work, args.output, args.check)
