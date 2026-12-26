"""Independent checks of the late data correction, from the original New York bars.

Run after the complete build. No imports from the analysis. The switch calendar is
fixed. Only the open/close arithmetic and affected windows are recomputed here.
"""

import csv
import gzip
import json
from collections import Counter
from datetime import datetime
from hashlib import sha256
from math import isclose, sqrt
from os import environ
from pathlib import Path
from statistics import stdev
from zoneinfo import ZoneInfo

WORK = Path(environ["C23_WORK"])
ROOT = Path(__file__).resolve().parents[2]
FUTURES = {"SILVER_FUT": "SI", "GOLD_FUT": "GC", "COPPER": "HG", "BRENT": "BZ"}
NY = ZoneInfo("America/New_York")
HORIZONS = (2, 5, 10, 20, 60)


def rows(file):
    opener = gzip.open if file.suffix == ".gz" else open
    with opener(file, "rt") as src:
        yield from csv.DictReader(src)


def same(observed, target, context):
    if target is None:
        assert observed is None or observed == "", (context, observed)
    else:
        assert isclose(float(observed), target, abs_tol=2e-7, rel_tol=2e-7), (context, observed, target)


def yahoo(symbol):
    urlpart = "/chart/" + symbol + "%3DF?interval=1d&"
    (receipt,) = (x for x in rows(ROOT / "input_receipts.csv") if urlpart in x["url"])
    cache = WORK / "source" / "raw" / "query1.finance.yahoo.com"
    data = (cache / sha256(receipt["url"].encode()).hexdigest()).read_bytes()
    assert sha256(data).hexdigest() == receipt["sha256"]
    response = json.loads(data)["chart"]["result"][0]
    result = {}
    for i, timestamp in enumerate(response["timestamp"]):
        day = datetime.fromtimestamp(timestamp, NY).date().isoformat()
        q = response["indicators"]["quote"][0]
        result[day] = tuple(q[k][i] for k in ("open", "close", "high", "low"))
    return result


def switches(market, prices):
    provider = yahoo(FUTURES[market])
    events = set()
    stats = Counter()
    for r in prices:
        if r["segment"] != "Yahoo":
            continue
        same(r["close"], provider[r["date"]][1], r["date"])
        stats["front_closes"] += 1
    for r in rows(ROOT / "switch_nights.csv"):
        if r["market"] != market:
            continue
        d = r["incoming"]
        opened, last, high, low = provider[d]
        prev = provider[r["prior"]][1]
        gap = 100 * (opened - prev) / prev
        same(r["gap_pct"], gap, d)
        same(r["raw_move_pct"], 100 * (last - prev) / prev, d)
        same(r["adjusted_move_pct"], 100 * (last - opened) / prev, d)
        assert int(r["abs_gap_gt_1"]) == (abs(gap) > 1)
        assert int(r["abs_gap_gt_3"]) == (abs(gap) > 3)
        assert int(r["whole_change_removed"]) == (opened == last != prev)
        stats["nights"] += 1
        stats["over_one"] += abs(gap) > 1
        stats["over_three"] += abs(gap) > 3
        stats["flat_candle_lost"] += high == low and last == opened != prev
        stats["whole_lost"] += last == opened != prev
        if abs(gap) > 3:
            events.add(d)
    print(market, dict(stats))
    return events


def audit_metals(prices):
    """Use consecutive 60-change samples with a fresh calculation at every eligible close."""
    check = iter(rows(ROOT / "metals_move_check.csv.gz"))
    count = 0
    for market in sorted(prices.keys() - {"BRENT"}):
        tape = prices[market]
        values = [float(r["close"]) for r in tape]
        earlier = [float(r["value_adjusted"]) for r in tape]
        assert values == [float(r["value"]) for r in tape]
        for t, r in enumerate(tape):
            d = r["date"]
            obs = next(check)
            assert (market, d) == (obs["market"], obs["date"])
            count += 1
            for name, series in (("raw", values), ("adjusted_check", earlier)):
                sd = None
                if t >= 60 and tape[t - 60]["segment"] == r["segment"]:
                    sd = stdev(series[j] - series[j - 1] for j in range(t - 59, t + 1)) or None
                same(obs[name + "_daily_sd_pct"], 100 * sd / values[t] if sd else None, (market, d))
                for h in HORIZONS:
                    native = scaled = None
                    if t + h < len(tape) and tape[t + h]["segment"] == r["segment"]:
                        change = series[t + h] - series[t]
                        native = 100 * change / values[t]
                        if sd:
                            scaled = change / (sd * sqrt(h))
                    same(obs[f"{name}_move{h}_pct"], native, (market, d, h))
                    same(obs[f"{name}_s{h}"], scaled, (market, d, h))
    assert next(check, None) is None
    print(count, "metal dates, both scales and all five horizons")


def audit_brent(prices, events):
    days = [x["date"] for x in prices]
    closes = [float(x["close"]) for x in prices]
    lookup = {d: i for i, d in enumerate(days)}

    def dates(a, b):
        if a < 0 or b >= len(days):
            return []
        return [d for d in days[a + 1 : b + 1] if d in events]

    def windows(info, extended=False):
        i = lookup[info["date"]]
        reached = info["anchor"] == "reached"
        hs = HORIZONS if reached and extended else HORIZONS[:-1]
        result = {f"move{h}": dates(i, i + h) for h in hs}
        if reached:
            result["scale60"] = dates(i - 60, i)
            extreme = min if info["side"] == "low" else max
            j = extreme(range(i, lookup[info["end"]] + 1), key=closes.__getitem__)
            result["further"] = dates(i, j)
        return {k: v for k, v in result.items() if v}

    assert sorted(events) == [r["incoming"] for r in rows(ROOT / "brent_switches.csv")]
    doc = json.loads((ROOT / "today.json").read_text())
    assert doc["brent"]["switches_over_3pct"] == sorted(events)
    assert doc["brent"]["scale60"] == dates(len(days) - 61, len(days) - 1)
    cases = flags = alerts = 0
    for r in rows(ROOT / "regime_cases.csv.gz"):
        if r["market"] != "BRENT":
            continue
        expected = windows(r)
        reported = {
            k[6:]: v.split()
            for k, v in r.items()
            if k.startswith("brent_") and v and k != "brent_switch_flag"
        }
        assert reported == expected, (r["date"], reported, expected)
        assert bool(expected) == bool(int(r["brent_switch_flag"]))
        cases += 1
        flags += bool(expected)

    def check_groups(obj):
        if isinstance(obj, dict):
            if "brent_switches" in obj and "scope" in obj:
                assert bool(obj["brent_switches"]) == obj["brent_switch_flag"]
                for event in obj["brent_switches"]:
                    assert event["market"] == "BRENT"
                    assert event["affected"] == windows(dict(event, side=obj["side"]), True)
                    yield 1
            for v in obj.values():
                yield from check_groups(v)
        elif isinstance(obj, list):
            for item in obj:
                yield from check_groups(item)

    for card in doc["markets"]:
        affected = sum(check_groups(card))
        assert bool(affected) == card.get("brent_class_flag", False)
        if affected:
            assert "brent_warning" in card
            alerts += 1
    print(cases, "Brent anchors,", flags, "flagged,", alerts, "cards with class warnings")


if __name__ == "__main__":
    prices = {m: list(rows(WORK / "bars" / f"{m}.csv")) for m in FUTURES}
    large = {m: switches(m, bars) for m, bars in prices.items()}
    audit_brent(prices["BRENT"], large["BRENT"])
    audit_metals(prices)
