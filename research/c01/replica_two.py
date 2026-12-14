"""Independent C01 verification from definitions.md and the normalized CSVs.

No dependency on the research engine, fitted signs, results or other replicas.
The coordinator supplies a list of cells and invokes once per split.
"""
from __future__ import annotations

import argparse
import calendar
import csv
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timezone
from hashlib import sha256
from pathlib import Path

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view as windows


def day(text):
    return date.fromisoformat(text[:10]).toordinal()


US_DAY = 86400 * 10**6


def instant(text):
    t = datetime.fromisoformat(text)
    if t.tzinfo is not None:
        t = t.astimezone(timezone.utc)
    return t.toordinal() * US_DAY + (t.hour * 3600 + t.minute * 60 + t.second) * 10**6 + t.microsecond


STOP_CLOCK = instant("2026-12-14T14:50:24+00:00")
LIMITS = {
    "is": (day("2000-01-01"), day("2014-12-31")),
    "validation": (day("2015-01-01"), day("2021-12-31")),
    "holdout": (day("2022-01-01"), STOP_CLOCK // US_DAY),
}
DRAWS = 1000
FIELDS = ("cell n members atr_mean atr_median atr_hit atr_p05 atr_p95 "
          "unit_mean unit_median unit_hit unit_p05 unit_p95 ev_gross ev_net "
          "delta_atr delta_unit delta_ev pct_a pct_b").split()
TREND = {"M0", "M1", "M2"}
COT = {"follow", "fade"}


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def number(s):
    return float(s) if s and s.strip() else np.nan


def segments(dates):
    if len(dates) == 0:
        return
    gap = np.diff(dates)
    if np.any(gap <= 0):
        raise ValueError("Expected distinct ordered sessions")
    starts = np.r_[0, np.flatnonzero(gap > 7) + 1, len(dates)]
    for i, j in zip(starts, starts[1:]):
        yield slice(i, j)


def direction(x):
    return np.where(np.isfinite(x), np.sign(x), 0).astype(np.int8)


def compare_sma(left, right):
    eps = 1e-12 * np.maximum(1, np.maximum(abs(left), abs(right)))
    return np.where(abs(left - right) <= eps, 0, direction(left - right))


def align(events, dates, cuts, max_age=None):
    """Each tuple is (UTC availability in microseconds, reference day, value)."""
    answer = np.full(len(dates), np.nan)
    if not events:
        return answer
    known, reference, value = map(np.asarray, zip(*sorted(events, key=lambda x: x[:2])))
    ix = np.searchsorted(known, cuts, side="right") - 1
    ok = ix >= 0
    if max_age is not None:
        ok &= dates - reference[ix] <= max_age
    assert np.all(known[ix[ok]] <= cuts[ok])
    answer[ok] = value[ix[ok]]
    return answer


def market_events(path, lag):
    rows = sorted(read(path), key=lambda r: r["date"])
    dates = np.array([day(r["date"]) for r in rows])
    prices = np.array([number(r["close"]) for r in rows])
    score = np.full(len(rows), np.nan)
    for sl in segments(dates):
        p = prices[sl]
        if lag == 63 and len(p) > 63:
            score[sl][63:] = p[63:] - p[:-63]
        elif lag == 252 and len(p) >= 252:
            score[sl][251:] = p[251:] - np.median(windows(p, 252), axis=1)
    return [(instant(r["available_utc"]), d, x) for r, d, x in zip(rows, dates, score)]


def macro_events(path, fed):
    series = []
    for r in read(path):
        if not r["available_utc"]:
            continue
        if fed:
            ref = day(r["release"])
        else:
            dt = date.fromisoformat(r["reference"][:10])
            ref = dt.replace(day=calendar.monthrange(dt.year, dt.month)[1]).toordinal()
        series.append((instant(r["available_utc"]), ref, number(r["value"])))
    return series


class Information:
    def __init__(self, root, variants, regimes):
        self.events = {}
        need = set(regimes)
        for name in ("us", "oecd"):
            if "quad_" + name in need:
                need.update(("growth_" + name, "inflation"))
        for name in need.intersection({"growth_us", "growth_oecd", "inflation", "fed"}):
            self.events[name] = (macro_events(root / (name + ".csv"), name == "fed"),
                                 120 if name == "fed" else 100)
        if "dollar" in need:
            self.events["dollar"] = market_events(root / "DXY.csv", 63), 7
        if "vix" in need:
            self.events["vix"] = market_events(root / "VIX.csv", 252), 7

        self.policy = defaultdict(list)
        if "carry" in variants:
            for r in read(root / "rates.csv"):
                if r["available_utc"]:
                    self.policy[r["currency"]].append((instant(r["available_utc"]), 0, number(r["rate"])))
        self.reports = defaultdict(list)
        if COT & variants:
            for r in read(root / "positions.csv"):
                if r["release_date"]:
                    self.reports[r["asset"]].append((
                        day(r["release_date"]), day(r["report_date"]), day(r["week_end"]),
                        number(r["net"]) * number(r["orientation"])))

    def labels(self, dates, cuts):
        result = {"all": np.full(len(cuts), "all")}
        for name, (events, age) in self.events.items():
            x = align(events, dates, cuts, age)
            if name == "fed":
                result[name] = np.select((x > 0, x < 0, x == 0), ("hiking", "cutting", "hold"), "")
            else:
                words = ("above", "below") if name == "vix" else ("up", "down")
                result[name] = np.select((x > 0, x < 0), words, "")
        for region in ("us", "oecd"):
            if "growth_" + region in result and "inflation" in result:
                g, i = result["growth_" + region], result["inflation"]
                result["quad_" + region] = np.where(
                    (g != "") & (i != ""), np.char.add(np.char.add(g, "_"), i), "")
        return result

    def carry(self, asset, dates, cuts):
        base, quote = asset[:3], asset[-3:]
        return direction(align(self.policy[base], dates, cuts) - align(self.policy[quote], dates, cuts))

    def positioning(self, asset, dates, cuts):
        weeks = {}
        events = []
        # At every release construct the panel as known then. A missing week
        # cannot be filled by a later report that had yet to be published.
        for release, report, week, net in sorted(self.reports[asset], key=lambda x: x[:3]):
            weeks[week] = net
            z = np.nan
            if len(weeks) >= 156:
                history = np.array([weeks.get(week - 7 * j, np.nan) for j in range(155, -1, -1)])
                sd = history.std(ddof=1)
                if sd > 0:
                    z = (net - history.mean()) / sd
            events.append(((release + 1) * US_DAY, report, z))
        return align(events, dates, np.minimum(dates * US_DAY, cuts), 14)


def volatility(high, low, close):
    """One price segment. A missing range restarts the sequence of valid TRs."""
    n = len(close)
    tr = high - low
    tr[1:] = np.maximum(tr[1:], np.maximum(abs(high[1:] - close[:-1]), abs(low[1:] - close[:-1])))
    atr = np.full(n, np.nan)
    rank_group = np.zeros(n, np.int8)
    streak = 0
    for i, true_range in enumerate(tr):
        if not np.isfinite(true_range):
            streak = 0
            continue
        streak += 1
        if streak == 20:
            atr[i] = tr[i-19:i+1].mean()
        elif streak > 20:
            atr[i] = atr[i-1] + (true_range - atr[i-1]) / 20
    if n >= 250:
        a = windows(atr, 250)
        valid = np.isfinite(a).all(axis=1)
        last = a[:, -1:]
        rank = ((a < last).sum(axis=1) + ((a == last).sum(axis=1) + 1) / 2) / 250
        rank_group[249:] = np.where(valid, np.searchsorted([1/3, 2/3], rank) + 1, 0)
    return atr, rank_group


class Tape:
    def __init__(self, root, record, split, variants, info):
        asset = record["asset"]
        self.asset = asset
        self.is_rate = record["asset_class"] == "Rates"
        self.price_fee = number(record["cost_quote"])
        self.atr_fee = number(record["fallback_atr"])
        path = root / "bars" / (asset + ".csv")
        rows = [] if not path.exists() else sorted(
            (r for r in read(path) if day(r["date"]) <= LIMITS[split][1]
             and instant(r["cut_utc"]) <= STOP_CLOCK), key=lambda r: r["date"])
        n = len(rows)
        self.dates = dates = np.array([day(r["date"]) for r in rows], dtype=np.int64)
        cuts = np.array([instant(r["cut_utc"]) for r in rows], dtype=np.int64)
        self.open, high, low, self.close = (
            np.array([number(r[k]) for r in rows]) for k in ("open", "high", "low", "close"))
        self.atr = np.full(n, np.nan)
        self.tercile = np.zeros(n, np.int8)
        self.segment = np.empty(n, np.int64)
        self.labels = info.labels(dates, cuts)
        signals = self.signals = {v: np.zeros(n, np.int8) for v in variants}
        if "carry" in variants:
            signals["carry"] = info.carry(asset, dates, cuts)
        if COT & variants:
            z = info.positioning(asset, dates, cuts)
            signals["follow"] = np.where(abs(z) < 1.5, direction(z), 0)
            signals["fade"] = np.where(abs(z) > 2, -direction(z), 0)
        close_only = not np.any(np.isfinite(high) & np.isfinite(low))
        for i, sl in enumerate(segments(dates)):
            self.segment[sl] = i
            p = self.close[sl]
            self.atr[sl], self.tercile[sl] = volatility(high[sl], low[sl], p)
            for name, k in (("ts21", 21), ("ts63", 63), ("ts252", 252), ("rev5", 5)):
                if name in variants and len(p) > k:
                    signals[name][sl][k:] = (-1 if k == 5 else 1) * direction(p[k:] - p[:-k])
            if not TREND & variants or len(p) < 35:
                continue
            short = windows(p, 5).mean(axis=1)[30:]
            long = windows(p, 35).mean(axis=1)
            trend = compare_sma(short, long)
            actual = p[34:]
            above = compare_sma(actual, short) * trend >= 0
            prior_min = windows(p if close_only else low[sl], 5)[29:-1].min(axis=1)
            prior_max = windows(p if close_only else high[sl], 5)[29:-1].max(axis=1)
            through = np.where(trend > 0, actual < prior_min, actual > prior_max)
            state = np.where(above, 0, np.where(through, 2, 1))
            for v in TREND & variants:
                signals[v][sl][34:] = np.where(state == int(v[1]), trend, 0)

    def eligible(self, split, h):
        left, right = LIMITS[split]
        if len(self.dates) <= h:
            return np.empty(0, np.int64)
        entry = self.open[1:len(self.dates) - h + 1]
        ok = ((self.dates[:-h] >= left) & (self.dates[h:] <= right)
              & (self.segment[:-h] == self.segment[h:])
              & np.isfinite(entry) & (entry != 0)
              & np.isfinite(self.atr[:-h]) & (self.atr[:-h] > 0) & (self.tercile[:-h] != 0)
              & windows(np.isfinite(self.close[1:]), h).all(axis=1))
        return np.flatnonzero(ok)


class Outcomes:
    """Eligible dates in one split, including those with inactive signals."""
    def __init__(self, tape, split, h, variants):
        self.name = (split, tape.asset, h)
        t = tape.eligible(split, h)
        self.labels = {r: v[t] for r, v in tape.labels.items()}
        self.tercile = tape.tercile[t]
        self.side = {v: tape.signals[v][t].copy() for v in variants}
        if not len(t):
            return

        if TREND & variants:
            train = tape.eligible("is", h)
            forward = (tape.close[train+h] - tape.open[train+1]) / tape.atr[train]
            for v in TREND & variants:
                raw = tape.signals[v][train]
                signed = (raw * forward)[raw != 0]
                orient = 0 if not len(signed) else (-1 if signed.mean() < 0 else 1)
                self.side[v] *= orient

        atr, entry = tape.atr[t], tape.open[t+1]
        movement = windows(tape.close[1:], h)[t] - entry[:, None]
        risk = 1.5 * atr
        fee = tape.price_fee if np.isfinite(tape.price_fee) else atr * tape.atr_fee
        assert np.all(np.isfinite(fee))
        assert np.array_equal(movement[:, -1], tape.close[t+h] - entry)
        assert np.all(tape.segment[t] == tape.segment[t+h])
        assert np.all(tape.dates[t] < tape.dates[t+1])
        assert np.all(tape.dates[t+h] <= LIMITS[split][1])

        # Simulate both possible sides from the same path for the matched-date null.
        self.net_r = {}
        results = {}
        for s in (-1, 1):
            signed_path = s * movement
            exits = signed_path <= -risk[:, None]
            exits[:, -1] = True
            j = exits.argmax(axis=1)
            gross = signed_path[np.arange(len(t)), j] / risk
            self.net_r[s] = gross - fee / risk
            net_fwd = signed_path[:, -1] - fee
            unit = net_fwd if tape.is_rate else (100 * net_fwd / abs(entry))
            results[s] = np.stack((net_fwd / atr, unit, gross, self.net_r[s]))

        self.trades = {}
        self.controls = {}
        for v, side in self.side.items():
            fired = side != 0
            if not fired.any():
                continue
            self.trades[v] = np.where(side > 0, results[1], results[-1])
            self.controls[v] = self.trades[v][:, fired].mean(axis=1)


def permutations(indices, *fields):
    key = "|".join(map(str, (20261214, *fields))).encode("utf-8")
    seed = int.from_bytes(sha256(key).digest()[:8], byteorder="little")
    rng = np.random.Generator(np.random.PCG64(seed))
    return rng.permuted(np.broadcast_to(indices, (DRAWS, len(indices))), axis=1)


class ShiftLabels:
    """A. Sum block contributions without expanding 1,000 copies of the labels.

    Until the short block appears, start positions are multiples of 63. After it
    appears, subtract the unused tail length. Both sets of slots are tabulated.
    """
    def __init__(self, panel, regime, label):
        self.valid = label != ""
        n = self.valid.sum()
        self.pad = (-n) % 63
        k = (n + self.pad) // 63
        blocks = np.arange(k)
        self.order = permutations(blocks, "A", *panel.name, regime)
        self.slot = blocks[None, :]
        if self.pad:
            partial = (self.order == k - 1).argmax(axis=1)
            self.slot = self.slot + k * (self.slot > partial[:, None])

    def totals(self, values, membership):
        aligned = np.pad(values, (0, self.pad)).reshape(-1, 63)
        if self.pad:
            shifted = np.pad(values, (self.pad, 0)).reshape(-1, 63)
            aligned = np.concatenate((aligned, shifted))
        cross = np.einsum("ij,kj->ik", aligned, membership)
        return cross[self.slot, self.order].sum(axis=1)

    def draw(self, panel, variant, match):
        labels = np.pad(match[self.valid], (0, self.pad)).reshape(-1, 63)
        active = panel.side[variant][self.valid] != 0
        values = np.where(active, panel.trades[variant][0, self.valid], 0.0)
        n = self.totals(active.astype(np.int64), labels)
        numerator = self.totals(values, labels)
        conditional = np.divide(numerator, n, out=np.full(DRAWS, np.inf), where=n > 0)
        return conditional - panel.controls[variant][0]


def match_entries(panel, regime, bucket, match, counts):
    """B. Reuse a stratum permutation across variants with distinct side counts."""
    totals = {v: np.zeros(DRAWS) for v in counts}
    for third in (1, 2, 3):
        index = np.flatnonzero(match & (panel.tercile == third))
        if not index.size:
            continue
        order = None
        for sign in (1, -1):
            needed = defaultdict(list)
            for v in counts:
                k = np.count_nonzero(panel.side[v][index] == sign)
                if k:
                    needed[k].append(v)
            if not needed:
                continue
            returns = panel.net_r[sign]
            for v in needed.pop(len(index), ()):
                totals[v] += returns[index].sum()
            if not needed:
                continue
            if order is None:
                order = permutations(index, "B", *panel.name, regime, bucket, third)
            selected = order if sign == 1 else order[:, ::-1]
            if len(needed) == 1:
                k = next(iter(needed))
                subtotal = returns[selected[:, :k]].sum(axis=1)
                for v in needed[k]:
                    totals[v] += subtotal
            else:
                sums = returns[selected[:, :max(needed)]]
                np.cumsum(sums, axis=1, out=sums)
                for k, variants in needed.items():
                    for v in variants:
                        totals[v] += sums[:, k-1]
    return {v: result / counts[v] for v, result in totals.items()}


@dataclass
class Contribution:
    atr: np.ndarray
    unit: np.ndarray
    means: np.ndarray
    deltas: np.ndarray
    timing: np.ndarray
    matched: np.ndarray


def measure(panel, requests):
    if not len(panel.tercile):
        return
    shuffles = {}
    for (regime, bucket), variants in requests.items():
        label = panel.labels[regime]
        match = label == bucket
        chosen = {v: match & (panel.side[v] != 0) for v in variants}
        counts = {v: int(mask.sum()) for v, mask in chosen.items() if mask.any()}
        if not counts:
            continue
        if regime != "all" and regime not in shuffles:
            shuffles[regime] = ShiftLabels(panel, regime, label)
        matched = match_entries(panel, regime, bucket, match, counts)
        for v in counts:
            draws = (np.zeros(DRAWS) if regime == "all"
                     else shuffles[regime].draw(panel, v, match))
            rows = panel.trades[v][:, chosen[v]]
            means = rows.mean(axis=1)
            deltas = (means - panel.controls[v])[[0, 1, 3]]
            yield variants[v], Contribution(rows[0], rows[1], means, deltas, draws, matched[v])


def distribution(values):
    hit = np.mean([np.mean(x > 0) for x in values])
    if len(values) == 1:
        lo, mid, hi = np.percentile(values[0], [5, 50, 95], method="linear")
    else:
        n = len(values)
        x = np.concatenate(values)
        weights = np.concatenate([np.full(len(v), 1 / (len(v) * n)) for v in values])
        order = np.argsort(x, kind="stable")
        w = weights[order]
        middle = np.cumsum(w) - 0.5 * w
        fraction = (middle - middle[0]) / (middle[-1] - middle[0])
        lo, mid, hi = np.interp([0.05, 0.5, 0.95], fraction, x[order])
    return mid, hit, lo, hi


def percentile(x, draws):
    diff = draws - x
    return 100 * (np.sum(diff < -1e-12) + 0.5 * np.sum(abs(diff) <= 1e-12)) / DRAWS


def summarize(cell, parts):
    if not parts:
        return [cell, 0, 0] + [""] * (len(FIELDS) - 3)
    n = sum(len(p.atr) for p in parts)
    x, y, gross, net = np.mean([p.means for p in parts], axis=0)
    dx, dy, de = np.mean([p.deltas for p in parts], axis=0)
    a = percentile(dx, np.mean([p.timing for p in parts], axis=0))
    b = percentile(net, np.mean([p.matched for p in parts], axis=0))
    return [cell, n, len(parts), x, *distribution([p.atr for p in parts]),
            y, *distribution([p.unit for p in parts]), gross, net, dx, dy, de, a, b]


def run(inputs, keys, split, out):
    inventory = {r["asset"]: r for r in read(inputs / "inventory.csv")
                 if not r["asset"].startswith("@")}
    queries = list(read(keys))
    by_asset = {}
    for r in queries:
        who, variant, h, regime, bucket = (r[k] for k in ("asset", "variant", "h", "regime", "bucket"))
        if r["cell"] != "|".join((who, variant, h, regime, bucket)):
            raise ValueError("Cell text does not match key fields")
        if who.startswith("@"):
            members = [a for a, x in inventory.items() if x["asset_class"] == r["asset_class"]]
        else:
            members = [who]
        for asset in members:
            item = inventory[asset]
            if variant in COT and not int(float(item["has_cot"])):
                continue
            if variant == "carry" and item["asset_class"] != "FX":
                continue
            plan = by_asset.setdefault(asset, {}).setdefault(int(h), {})
            destinations = plan.setdefault((regime, bucket), {}).setdefault(variant, set())
            destinations.add(r["cell"])

    info = Information(inputs, {r["variant"] for r in queries}, {r["regime"] for r in queries})
    rows, pools = {}, defaultdict(list)
    for asset, plan in sorted(by_asset.items()):
        variants = {v for h in plan for group in plan[h].values() for v in group}
        tape = Tape(inputs, inventory[asset], split, variants, info)
        for h, requests in plan.items():
            variants = {v for group in requests.values() for v in group}
            panel = Outcomes(tape, split, h, variants)
            for ids, result in measure(panel, requests):
                for cell in ids:
                    if cell.startswith("@"):
                        pools[cell].append(result)
                    else:
                        rows[cell] = summarize(cell, [result])
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="") as dest:
        writer = csv.writer(dest)
        writer.writerow(FIELDS)
        for r in queries:
            cell = r["cell"]
            if cell not in rows:
                rows[cell] = summarize(cell, pools.get(cell, ()))
            writer.writerow(rows[cell])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--keys", type=Path, required=True)
    parser.add_argument("--split", choices=LIMITS, required=True)
    parser.add_argument("--out", type=Path, required=True)
    run(**vars(parser.parse_args()))
