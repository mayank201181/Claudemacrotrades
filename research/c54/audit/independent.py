"""C54 independent check from the notice inventory and raw market responses.

Use --raw <cache>/fx/raw --rules research/c54/rules.csv --out <audit.json>.
Use --distance relative to check absolute simple deviations from the
median in place of absolute log deviations for the Yahoo route choice.
Use --cost for the supplemental NY cost-family news-day audit alone.
Use --basket for paired 20-session relative returns split by trend.
Python 3.12, NumPy, PyArrow. No network, production loader, prepared panel or study
results are used. The output records aggregate statistics, not quote histories.
"""

import argparse
import csv
import json
import math
from bisect import bisect_left
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from statistics import fmean, median, stdev
from zoneinfo import ZoneInfo

import numpy as np
import pyarrow.parquet as pq

FEE = {
    "CNH": 6,
    "INR": 10,
    "IDR": 20,
    "KRW": 10,
    "MYR": 15,
    "THB": 12,
    "PHP": 15,
    "TWD": 10,
}
PEER_FEE = {**FEE, "JPY": 4, "SGD": 5}
AS_OF = date(2026, 12, 24)
NY = ZoneInfo("America/New_York")
OTHER_HOLIDAYS = {date(2016, 12, 26), date(2017, 1, 2), date(2022, 12, 26)}
VIA = ("EUR", "GBP", "AUD", "JPY", "SGD")
SAMPLE = ("all", "against", "with")
HORIZONS = (0, 5, 20, 60)


def sessions():
    day = date(2003, 1, 1)
    while day <= AS_OF:
        if (
            day.weekday() < 5
            and (day.month, day.day) not in {(1, 1), (12, 25)}
            and day not in OTHER_HOLIDAYS
        ):
            yield day
        day += timedelta(days=1)


DAYS = list(sessions())
CUTS = [datetime.combine(d, time(17), tzinfo=NY).timestamp() for d in DAYS]
END_HOUR = {t - 3600: i for i, t in enumerate(CUTS)}
DAY_INDEX = {d: i for i, d in enumerate(DAYS)}


@dataclass(frozen=True)
class News:
    ccy: str
    session: int
    state: int
    direction: int
    families: frozenset[str]


def reaction(r):
    day = date.fromisoformat(r["news_date"])
    zone = ZoneInfo(r["time_zone"])
    start = datetime.combine(day, time.min, tzinfo=zone)
    end = datetime.combine(day, time.max, tzinfo=zone)
    if r["local_time"]:
        start = end = datetime.combine(
            day, time.fromisoformat(r["local_time"]), tzinfo=zone
        )
    return bisect_left(CUTS, end.timestamp()), bisect_left(CUTS, start.timestamp()) - 1


def inventory(path):
    """Only original fields are used, ignoring session/state_through/screen."""
    grouped = defaultdict(list)
    counts = Counter()
    blackout = defaultdict(set)
    named = {}
    for row in csv.DictReader(
        path.read_text(encoding="utf-8-sig").splitlines(keepends=True)
    ):
        counts["rows"] += 1
        ccy = row["ccy"]
        day, guard = reaction(row)
        blackout[ccy].update(range(day - 20, day + 21))
        if "screen only" in row["notes"].casefold():
            counts["screen_only"] += 1
            continue
        direction = {"stronger": -1, "weaker": 1, "unclear": 0}[row["local_direction"]]
        if not direction:
            counts["unclear_other"] += 1
            continue
        if ccy not in FEE:
            raise ValueError(f"Unexpected signed market {ccy}")
        grouped[ccy, day].append((direction, guard, row["family"]))
        if (ccy, row["series"], row["news_date"]) in {
            ("INR", "oil_window", "2026-10-10"),
            ("KRW", "nps_hedge", "2026-12-24"),
            ("CNH", "fx_deposit_rrr", "2026-11-03"),
        }:
            named[ccy] = (row["news_date"], day, guard)
    news = []
    for (ccy, day), rows in grouped.items():
        if len({x[0] for x in rows}) > 1:
            counts["conflicting_pair_dates"] += 1
        elif day >= len(DAYS):
            counts["pending_pair_dates"] += 1
        else:
            news.append(
                News(
                    ccy,
                    day,
                    min(x[1] for x in rows),
                    rows[0][0],
                    frozenset(x[2] for x in rows),
                )
            )
    counts["signed_pair_dates"] = len(news)
    counts["signed_dates"] = len({n.session for n in news})
    counts["state_lag_1"] = sum(n.session - n.state == 1 for n in news)
    counts["state_lag_2"] = sum(n.session - n.state == 2 for n in news)
    if set(named) != {"CNH", "KRW", "INR"}:
        raise ValueError("Expected three named releases")
    named["CNY"] = named["CNH"]
    return news, blackout, counts, named


class Reader:
    """Read verified original files only. Record a reproducible input fingerprint."""

    def __init__(self, root, distance="log"):
        self.root = root
        self.distance = distance
        self.receipts = {}
        self.yahoo_cache = {}

    def read(self, p):
        meta = json.loads(p.with_name(p.name + ".meta").read_bytes())
        b = p.read_bytes()
        digest = sha256(b).hexdigest()
        if meta["sha256"] != digest or not meta["url"].startswith("https://"):
            raise ValueError(f"Receipt failed for {p.name}")
        self.receipts[p.name] = digest
        return b

    def broker(self, ccy):
        marks = {}
        for p in sorted(self.root.glob(f"OANDA_USD{ccy}_USD{ccy}_D_*.parquet")):
            for r in pq.read_table(BytesIO(self.read(p))).to_pylist():
                start = datetime.fromtimestamp(r["time"], NY)
                end = start.date() + timedelta(days=1)
                if (
                    start.time() == time(17)
                    and end in DAY_INDEX
                    and end <= date(2026, 11, 30)
                    and r["volume"]
                    and r["volume"] > 0
                    and valid(r["open"], r["high"], r["low"], r["close"])
                ):
                    marks[DAY_INDEX[end]] = r["close"]
        return filtered(marks)

    def bids(self, ccy):
        bars = {}
        for p in self.root.glob(f"{ccy}_bid_*.json"):
            b = self.read(p).strip()
            raw = json.loads(b[b.index(b"(") + 1 : b.rindex(b")")])
            for row in raw or []:
                if row and row[0] % 3_600_000 == 0:
                    bars[row[0] // 1000] = row[1:]
        marks = {}
        prev = None
        wide, gap = (1.12, 1.25) if ccy == "CNH" else (1.35, 2.0)
        for ts, (o, h, l, c, v) in sorted(bars.items()):
            if not (valid(o, h, l, c) and v and v > 0 and h / l <= wide):
                continue
            if ccy == "CNH" and not (3 <= l <= h <= 15):
                continue
            if (
                prev
                and ts - prev[0] <= 72 * 3600
                and not (1 / gap <= o / prev[1] <= gap)
            ):
                continue
            prev = ts, c
            if ts in END_HOUR:
                marks[END_HOUR[ts]] = c
        return filtered(marks)

    def yahoo(self, symbol):
        if symbol in self.yahoo_cache:
            return self.yahoo_cache[symbol]
        if "USD" in symbol and symbol != "AUDUSD":
            f = symbol.replace("USD", "") + "_hour.json"
        else:
            f = symbol + "_route.json"
        result = json.loads(self.read(self.root / f))["chart"]["result"][0]
        if result["meta"]["symbol"] != (
            "JPY=X" if symbol == "USDJPY" else symbol + "=X"
        ):
            raise ValueError(f"Unexpected symbol in {f}")
        quote = result["indicators"]["quote"][0]
        rows = zip(
            result["timestamp"],
            *(quote[k] for k in ("open", "high", "low", "close")),
            strict=True,
        )
        marks = {
            END_HOUR[t]: c
            for t, o, h, l, c in rows
            if t in END_HOUR and valid(o, h, l, c)
        }
        self.yahoo_cache[symbol] = filtered(marks)
        return self.yahoo_cache[symbol]

    def crosses(self, ccy):
        quotes = defaultdict(list)
        for pivot in VIA:
            base = pivot in ("EUR", "GBP", "AUD")
            usd = self.yahoo(pivot + "USD" if base else "USD" + pivot)
            local = self.yahoo(ccy + pivot if pivot == "JPY" else pivot + ccy)
            for i in usd.keys() & local.keys():
                if pivot == "JPY":
                    quotes[i].append(usd[i] / local[i])
                elif base:
                    quotes[i].append(local[i] / usd[i])
                else:
                    quotes[i].append(local[i] * usd[i])
        chosen = {}
        for i, rates in quotes.items():
            if len(rates) < 3:
                continue
            center = median(rates)
            if self.distance == "relative":
                distances = [abs(rate / center - 1) * 1e4 for rate in rates]
            else:
                distances = [abs(math.log(rate / center)) * 1e4 for rate in rates]
            if sum(d <= 15 for d in distances) >= 3:
                chosen[i] = rates[distances.index(min(distances))]
        return chosen

    def pair(self, ccy):
        providers = {
            "OANDA": self.broker(ccy),
            "Dukascopy": self.bids(ccy),
            "Yahoo": self.yahoo("USD" + ccy),
        }
        if ccy in {"INR", "IDR", "KRW", "MYR", "PHP", "TWD", "CNY"}:
            providers["cross"] = self.crosses(ccy)
        rates, origin = {}, {}
        for name, feed in providers.items():
            for i, c in feed.items():
                if i not in rates:
                    rates[i], origin[i] = c, name
        return rates, origin


def valid(o, h, l, c):
    return (
        all(x is not None and math.isfinite(x) and x > 0 for x in (o, h, l, c))
        and l < h
        and l <= o <= h
        and l <= c <= h
    )


def filtered(marks):
    clean = {}
    kept = []
    for i, c in sorted(marks.items()):
        if len(kept) >= 5 and not (0.5 <= c / median(kept[-61:]) <= 2):
            continue
        kept.append(c)
        clean[i] = c
    return clean


def move(marks, first, last):
    """USD log change in bp. Missing endpoints stay missing."""
    if first in marks and last in marks:
        return 10000 * math.log(marks[last] / marks[first])
    return None


def vol(marks, start):
    if all(i in marks for i in range(start, start + 21)):
        returns = [move(marks, i, i + 1) for i in range(start, start + 20)]
        return stdev(returns) * math.sqrt(252) / 100
    return None


def outcomes(marks, center, sign, fee):
    measured = {}
    for k in HORIZONS:
        first = center if k else center - 1
        unsigned = move(marks, first, center + k)
        if unsigned is not None:
            measured[f"D{k}"] = sign * unsigned - fee
    pre, post = vol(marks, center - 21), vol(marks, center)
    if pre is not None and post is not None:
        measured["RV20"] = pre - post
    return measured


def trend(marks, guard):
    change = move(marks, guard - 60, guard)
    if change is None:
        return None
    return (change > 0) - (change < 0)


def anchors(marks, blocked, event, side):
    """Date selection does not depend on the availability of control exits."""
    if side is None:
        return []
    lag = event.session - event.state
    chosen = []
    for d in range(event.session - 64, max(0, event.session - 756) - 1, -1):
        if d in blocked or (chosen and chosen[-1] - d < 21):
            continue
        if trend(marks, d - lag) == side:
            chosen.append(d)
            if len(chosen) == 10:
                break
    return chosen


def score(news, blackout, tape):
    denominators = Counter()
    groups = defaultdict(lambda: defaultdict(list))
    paired = defaultdict(lambda: defaultdict(list))
    matching = {}
    for event in news:
        ccy, d = event.ccy, event.session
        marks = tape[ccy][0]
        side = trend(marks, event.state)
        tag = (
            "unknown"
            if side is None
            else {0: "flat", 1: "with", -1: "against"}[side * event.direction]
        )
        denominators[tag] += 1
        measured = outcomes(marks, d, event.direction, FEE[ccy])
        if not measured:
            continue
        comp = {
            j: outcomes(marks, j, event.direction, FEE[ccy])
            for j in anchors(marks, blackout[ccy], event, side)
        }
        if tag == "against" and "D20" in measured:
            matched = [str(DAYS[j]) for j, obs in comp.items() if "D20" in obs]
            if matched:
                matching[f"{ccy}_{DAYS[d]}"] = matched
        for metric, value in measured.items():
            available = [c[metric] for c in comp.values() if metric in c]
            for sample in ("all", tag, ccy):
                groups[sample, metric][d].append(value)
                if available:
                    paired[sample, metric][d].append((value, fmean(available)))
    summary = {}
    for sample in (*SAMPLE, *FEE):
        row = {}
        for metric in ("D0", "D5", "D20", "D60", "RV20"):
            obs = groups[sample, metric]
            dates = [fmean(items) for items in obs.values()]
            if sample in FEE:
                row[metric] = len(dates)
                continue
            pairs = paired[sample, metric]
            events = [fmean(v for v, _ in items) for items in pairs.values()]
            controls = [fmean(v for _, v in items) for items in pairs.values()]
            excess = [e - c for e, c in zip(events, controls, strict=True)]
            row[metric] = {
                "n": len(dates),
                "legs": sum(map(len, obs.values())),
                "mean": fmean(dates) if dates else None,
                "positive_dates": sum(v > 0 for v in dates),
                "paired_n": len(excess),
                "paired_event": fmean(events) if events else None,
                "paired_control": fmean(controls) if controls else None,
                "paired_excess": fmean(excess) if excess else None,
            }
        summary[sample] = row
    return {
        "trend_counts": denominators,
        "pooled": {s: summary[s] for s in SAMPLE},
        "usable_by_currency": {s: summary[s] for s in FEE},
        "against_D20_matches": matching,
    }


def against_20_placebo(news, tape, observed):
    """Unadjusted one-sided randomisation test for one predeclared cell.

    Preserve each direction and guard lag. The same displacement applies
    to all pairs, modulo the session ring for D0 only. Never wrap an exit.
    """
    begin = bisect_left(DAYS, date(2005, 1, 1))
    span = len(DAYS) - begin
    seed = 20261227
    offsets = np.random.default_rng(seed).integers(1, span, size=2000).tolist()
    sizes, means = [], []
    high = low = 0
    for offset in offsets:
        pooled = defaultdict(list)
        for e in news:
            i = begin + (e.session - begin + offset) % span
            marks = tape[e.ccy][0]
            if trend(marks, i - (e.session - e.state)) != -e.direction:
                continue
            result = move(marks, i, i + 20)
            if result is not None:
                pooled[i].append(result * e.direction - FEE[e.ccy])
        sizes.append(len(pooled))
        if not pooled:
            high += 1
            low += 1
            continue
        value = fmean(fmean(items) for items in pooled.values())
        means.append(value)
        high += value >= observed
        low += value <= observed
    return {
        "seed": seed,
        "ring": span,
        "draws": len(offsets),
        "usable": len(means),
        "median_n": median(sizes),
        "placebo_mean": fmean(means),
        "observed": observed,
        "at_least_or_empty": high,
        "upper": (1 + high) / (1 + len(offsets)),
        "lower": (1 + low) / (1 + len(offsets)),
    }


def current(named, tape):
    reports = {}
    for ccy, (release, d, guard) in named.items():
        marks, names = tape[ccy]
        last = len(DAYS) - 1
        observed = max((i for i in marks if d <= i <= last), default=None)
        reports[ccy] = {
            "news": release,
            "D0": str(DAYS[d]),
            "state": str(DAYS[guard]),
            "elapsed": last - d,
            "raw_USD_D0_bp": move(marks, d - 1, d),
            "raw_USD_since_bp": move(marks, d, last),
            "d0_source": [names.get(d - 1), names.get(d)],
            "asof_source": names.get(last),
            "latest": str(DAYS[observed]) if observed is not None else None,
            "latest_elapsed": observed - d if observed is not None else None,
            "latest_source": names.get(observed),
            "raw_USD_since_to_latest_bp": move(marks, d, observed),
        }
    return reports


def cost_d0(news, blackout, tape):
    """One vote per date. A positive control means its assigned mean was positive."""
    event_obs, matched_obs = defaultdict(list), defaultdict(list)
    for e in news:
        if "cost" not in e.families:
            continue
        marks = tape[e.ccy][0]
        d = e.session
        raw = move(marks, d - 1, d)
        if raw is None:
            continue
        net = e.direction * raw - FEE[e.ccy]
        event_obs[d].append(net)
        candidates = anchors(marks, blackout[e.ccy], e, trend(marks, e.state))
        controls = [
            e.direction * r - FEE[e.ccy]
            for j in candidates
            if (r := move(marks, j - 1, j)) is not None
        ]
        if controls:
            matched_obs[d].append((net, fmean(controls)))
    dates = {d: fmean(legs) for d, legs in event_obs.items()}
    controls = [fmean(c for _, c in pairs) for pairs in matched_obs.values()]
    matched_events = [fmean(x for x, _ in pairs) for pairs in matched_obs.values()]
    positive = sum(c > 0 for c in controls)
    contributions = defaultdict(list)
    for d, value in dates.items():
        contributions[DAYS[d].year].append(value)
    best = sorted(contributions, key=lambda y: (-math.fsum(contributions[y]), y))[:2]
    kept = [v for d, v in dates.items() if DAYS[d].year not in best]
    return {
        "n": len(dates),
        "legs": sum(map(len, event_obs.values())),
        "mean": fmean(dates.values()),
        "positive_dates": sum(x > 0 for x in dates.values()),
        "paired_n": len(controls),
        "paired_event": fmean(matched_events),
        "paired_control": fmean(controls),
        "paired_excess": fmean(matched_events) - fmean(controls),
        "control_positive_dates": positive,
        "control_positive_fraction": positive / len(controls),
        "removed_years": best,
        "remaining_n": len(kept),
        "remaining_mean": fmean(kept),
    }


def basket_20(news, blackout, tape):
    """Compare matched USD-pair returns after an ex ante equal Asian hedge.

    The eight primary pairs and JPY and SGD are eligible peers. CNY never
    enters the pool. The roster is selected again at each comparator guard,
    independently of the event roster and of price availability at exit.
    """

    def has_history(marks, cutoff):
        observed = sum(
            i in marks and i - 1 in marks for i in range(cutoff - 20, cutoff + 1)
        )
        return cutoff in marks and observed >= 20

    def net(e, start):
        cutoff = start - (e.session - e.state)
        peers = [c for c in PEER_FEE if c != e.ccy and has_history(tape[c][0], cutoff)]
        if len(peers) < 2:
            return None
        target = move(tape[e.ccy][0], start, start + 20)
        legs = [move(tape[c][0], start, start + 20) for c in peers]
        if target is None or None in legs:
            return None
        fee = FEE[e.ccy] + fmean(PEER_FEE[c] for c in peers)
        return e.direction * (target - fmean(legs)) - fee

    events = defaultdict(lambda: defaultdict(list))
    paired = defaultdict(lambda: defaultdict(list))
    for e in news:
        marks = tape[e.ccy][0]
        side = trend(marks, e.state)
        if not side:
            continue
        group = "with" if side == e.direction else "against"
        result = net(e, e.session)
        if result is None:
            continue
        events[group][e.session].append(result)
        eligible = anchors(marks, blackout[e.ccy], e, side)
        controls = [value for j in eligible if (value := net(e, j)) is not None]
        if controls:
            paired[group][e.session].append((result, fmean(controls)))
    result = {}
    for group in ("against", "with"):
        pairs = paired[group]
        actual = [fmean(x for x, _ in rows) for rows in pairs.values()]
        control = [fmean(c for _, c in rows) for rows in pairs.values()]
        result[group] = {
            "all_n": len(events[group]),
            "all_mean": fmean(fmean(v) for v in events[group].values()),
            "paired_n": len(pairs),
            "paired_legs": sum(map(len, pairs.values())),
            "paired_event": fmean(actual),
            "paired_control": fmean(control),
            "paired_excess": fmean(x - c for x, c in zip(actual, control, strict=True)),
        }
    result["against_minus_with_excess"] = (
        result["against"]["paired_excess"] - result["with"]["paired_excess"]
    )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("raw", "rules", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--distance", choices=("log", "relative"), default="log")
    supplement = parser.add_mutually_exclusive_group()
    supplement.add_argument(
        "--cost", action="store_true", help="Only the cost family D0 check"
    )
    supplement.add_argument(
        "--basket", action="store_true", help="Only the paired basket D20 check"
    )
    args = parser.parse_args()
    news, blackout, counts, named = inventory(args.rules)
    raw = Reader(args.raw, args.distance)
    currencies = PEER_FEE if args.basket else (*FEE, "CNY")
    tape = {ccy: raw.pair(ccy) for ccy in currencies}
    summary = {
        "as_of": str(AS_OF),
        "units": "Signed net log bp except RV20 (pre less post annualized vol points) and raw USD changes",
        "rules_sha256": sha256(args.rules.read_bytes()).hexdigest(),
        "verified_raw_files": len(raw.receipts),
        "raw_manifest_sha256": sha256(
            json.dumps(raw.receipts, sort_keys=True).encode()
        ).hexdigest(),
        "inventory": counts,
        "source_counts": {k: Counter(v[1].values()) for k, v in tape.items()},
    }
    if args.basket:
        summary.update(
            distance=args.distance, basket_D20=basket_20(news, blackout, tape)
        )
    elif args.cost:
        summary.update(distance=args.distance, cost_D0=cost_d0(news, blackout, tape))
    else:
        numbers = score(news, blackout, tape)
        test = against_20_placebo(
            news, tape, numbers["pooled"]["against"]["D20"]["mean"]
        )
        summary.update(
            current=current(named, tape), against_D20_placebo=test, **numbers
        )
    args.out.write_text(
        json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
