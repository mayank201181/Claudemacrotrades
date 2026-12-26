"""Show the ten published checks and the owner-identified silver gap, directly from closes."""

import csv
import json
from decimal import Decimal as D
from decimal import getcontext
from os import environ
from pathlib import Path

W = Path(environ["C23_WORK"])
ROOT = Path(__file__).resolve().parents[2]
getcontext().prec = 34


def read(name):
    with name.open() as f:
        return list(csv.DictReader(f))


def choose(cards):
    """Choose by chronology and breadth, never outcome."""
    rows = {r["market"]: r for r in cards}
    examples = []
    selected = set()

    def take(name=None, mode=0.5, new=False, klass=None, side=None):
        candidates = [name] if name is not None else [k for k in sorted(rows) if k not in selected]
        for market in candidates:
            if market not in rows:
                continue
            row = rows[market]
            if klass is not None and row["asset_class"] != klass:
                continue
            section = row if mode == 0.5 else row["one_margin"]
            if section.get("past_signal") != "252":
                continue
            if side is not None and section["side"] != side:
                continue
            recs = [r for r in section["past"] if r["entry"] and r["moves"]["20"] is not None]
            if not recs:
                continue
            pick = recs[-1] if new else recs[0]
            examples.append((market, mode, section["side"], section["age"], pick))
            selected.add(market)
            break

    take("SILVER_FUT")
    take("SILVER_FUT", new=True)
    take("GOLD_FUT")
    take("GOLD_FUT", mode=1, new=True)
    take("XAGUSD", new=True)
    take(klass="FX", side="high", new=True)
    take(klass="FX", side="low", new=True)
    take(klass="Rates", new=True)
    take(klass="Fund", new=True)
    take(klass="Equity", new=True)
    while len(examples) < 10:
        n = len(examples)
        take(new=True)
        if n == len(examples):
            break
    return examples


def check(k, market, mode, side, age, rec):
    rows = read(W / "bars" / f"{market}.csv")
    dates = [b["date"] for b in rows]
    closes = [D(b["close"]) for b in rows]
    values = [D(b["value"]) for b in rows]
    atr_table = read(W / "atr" / f"{market}.csv")
    i = dates.index(rec["entry"])
    a, b, c = map(dates.index, (rec["start"], rec["end"], rec["confirmed_on"]))

    def classify(t):
        win = closes[t - 251 : t + 1]
        low, high = min(win), max(win)
        obs = closes[t]
        gap = (obs - low if side == "low" else high - obs) - (high - low) / 10
        if gap <= 0:
            return "I"
        pair = rows[t - 13 : t + 1]
        if any(
            not (p["high"] and p["low"])
            or D(p["high"]) <= D(p["low"])
            or not (D(p["low"]) <= D(p["close"]) <= D(p["high"]))
            for p in pair
        ):
            mad = sum(abs(closes[j] - closes[j - 1]) for j in range(t - 13, t + 1)) / D(14)
            atr = mad * D(atr_table[t]["ratio"])
        else:
            atr = sum(
                max(D(p["high"]), closes[j - 1]) - min(D(p["low"]), closes[j - 1])
                for j, p in enumerate(pair, t - 13)
            ) / D(14)
        return "X" if gap > D(str(mode)) * atr else "."

    start = a - 3
    while start > 252 and "".join(classify(t) for t in range(start, start + 3)) != "XXX":
        start -= 1
    window = lambda l, r: "".join(classify(t) for t in range(l, r))
    assert classify(a) == classify(b) == classify(i) == "I"
    assert window(start, a).startswith("XXX") and "I" not in window(start, a)
    assert "XXX" not in window(a, c)
    assert window(c - 2, c + 1) == "XXX" and "I" not in window(b + 1, c + 1)
    assert b - a + 1 == rec["length"] and rec["closes_outside"] == b - a + 1 - window(a, b + 1).count("I")
    assert i == next(j for j in range(a + age - 1, b + 1) if classify(j) == "I")
    print(k, market, mode, side, "N", age, "source", rec["source"], "proxy", rec["proxy_used"])
    print("Prior clearance", dates[start], window(start, a))
    print(
        "Inside",
        dates[a],
        window(a, i),
        "|",
        dates[i],
        window(i, b + 1),
        "|",
        dates[b],
        window(b + 1, c + 1),
        dates[c],
    )
    print(
        "Last-to-first +1",
        b - a + 1,
        "outside",
        b - a + 1 - window(a, b + 1).count("I"),
        "hit day",
        i - a + 1,
    )
    print("Regime", rec["regime"])
    for h in (2, 5, 10, 20):
        d = values[i + h] - values[i]
        den = (
            D(1)
            if rec["unit"] == "bp"
            else abs(
                closes[i]
                if market in ("SILVER_FUT", "GOLD_FUT", "COPPER", "BRENT", "WTI", "NATGAS")
                else values[i]
            )
            / 100
        )
        delta = d / den
        actual = rec["moves"][str(h)]
        assert dates[i + h] == rec["move_dates"][str(h)]
        if market in ("SILVER_FUT", "GOLD_FUT", "COPPER"):
            assert delta == (closes[i + h] - closes[i]) / den
            earlier = (D(rows[i + h]["value_adjusted"]) - D(rows[i]["value_adjusted"])) / den
            assert abs(float(earlier) - rec["moves_adjusted_check"][str(h)]) < 1e-8
        print(h, dates[i + h], repr(float(delta)), actual, rec["unit"])
        assert abs(float(delta) - actual) < 1e-8
    print()
    return (
        [
            market,
            str(mode),
            side,
            str(age),
            rec["source"],
            dates[a],
            dates[b],
            dates[c],
            str(b - a + 1),
            dates[i],
            str(i - a + 1),
        ]
        + [f"{rec['moves'][str(h)]:+.4f}" for h in (2, 5, 10, 20)]
        + [rec["unit"]]
    )


if __name__ == "__main__":
    doc = json.loads((ROOT / "today.json").read_text())
    out = [check(i, *case) for i, case in enumerate(choose(doc["markets"]), 1)]
    assert len(out) == 10
    silver = next(x for x in doc["markets"] if x["market"] == "SILVER_FUT")
    for m, panel in ((0.5, silver), (1, silver["one_margin"])):
        entry = next(x for x in panel["past"] if x["entry"] == "2014-10-28")
        assert entry["start"] == "2014-09-02" and entry["entry_age"] == 41
        case = check("Correction", "SILVER_FUT", m, "low", 41, entry)
        assert case[-5:-1] == ["-4.6203", "-7.3203", "-8.8507", "-3.6718"]
    print("Selected windows")
    for row in out:
        print("| " + " | ".join(row) + " |")
