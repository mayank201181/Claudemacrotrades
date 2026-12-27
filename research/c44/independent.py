"""Blind Henry Hub replication using raw public files, xlrd and the standard library.

Run with Python 3.11+ and xlrd 2.0.1:
    python independent.py /path/to/energy/raw > /outside/repo/blind.json

Only derived observations and dates are reported. Gross is the signed quote
change. The direction tested for a negative impulse is negative, so the net
result is minus gross less charge. The calculation does not read study files.
"""

import argparse
import csv
import json
from bisect import bisect_left
from collections import Counter, deque
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal as D
from hashlib import sha256
from itertools import accumulate
from pathlib import Path
from statistics import median
from zoneinfo import ZoneInfo

import xlrd


START = date(2000, 1, 3)
SEED = date(1999, 12, 1)
SPLIT = date(2019, 1, 1)
END = date(2026, 12, 24)
MONTHS = "FGHJKMNQUVXZ"
NY = ZoneInfo("America/New_York")
CHARGE = D("0.036")


def eia_marks(raw, audit):
    """Keep original published cells first, then fill from the older workbook."""
    prices = {}
    for name in ("ng1", "ng2", "ng3", "ng4", "ng_old"):
        book = xlrd.open_workbook(str(raw / name))
        sheet = book.sheet_by_name("Data 2" if name == "ng_old" else "Data 1")
        assert sheet.cell_value(1, 0) == "Sourcekey" and sheet.cell_value(2, 0) == "Date"
        ranks = [int(k.removeprefix("RNGC")) for k in sheet.row_values(1)[1:]]
        for row in range(3, sheet.nrows):
            serial, *values = sheet.row_values(row)
            day = xlrd.xldate_as_datetime(serial, book.datemode).date()
            if not SEED <= day <= END:
                continue
            row_prices = prices.setdefault(day, {})
            for rank, value in zip(ranks, values, strict=True):
                if isinstance(value, (int, float)) and rank not in row_prices:
                    row_prices[rank] = D(str(value))
                    audit[f"{name}_rank_{rank}"] += 1
    return {day: row for day, row in prices.items() if 1 in row}


def yahoo(file):
    packet = json.loads(file.read_bytes(), parse_float=D)["chart"]["result"][0]
    bars = packet["indicators"]["quote"][0]
    marks = {}
    for stamp, price, vol in zip(packet["timestamp"], bars["close"], bars["volume"], strict=True):
        day = datetime.fromtimestamp(stamp, NY).date()
        if day.weekday() < 5 and SEED <= day <= END and (price or 0) > 0 and (vol or 0) > 0:
            marks[day] = D(price)
    return marks


def contract_tape(raw, name):
    packet = json.loads((raw / name).read_bytes(), parse_float=D)
    quotes = {}
    for symbol, item in packet["contracts"].items():
        origin = date.fromisoformat(item["d0"])
        observations = zip(accumulate(item["dt"]), item["p"], strict=True)
        quotes[symbol] = {
            day: D(price)
            for days, price in observations
            if SEED <= (day := origin + timedelta(days=days)) <= END and price is not None
        }
    return quotes


def ng_month(serial):
    year, month = divmod(serial, 12)
    return f"NG{MONTHS[month]}{year % 100:02d}"


def expiration_dates(raw):
    """Index by actual delivery month, with January of year Y numbered 12*Y."""
    by_month = {}
    for name in ("nymex_2_a", "nymex_2_b"):
        with (raw / name).open(newline="") as stream:
            for ticker, _, _, root, last, *_ in csv.reader(stream):
                if root == "NG":
                    month = 12 * int(ticker[-4:]) + MONTHS.index(ticker[2])
                    by_month[month] = datetime.strptime(last, "%Y%m%d").date()
    assert sorted(by_month) == list(range(min(by_month), max(by_month) + 1))
    assert [by_month[i] for i in sorted(by_month)] == sorted(set(by_month.values()))
    return by_month


def agrees(a, b, tolerance):
    return a is not None and b is not None and abs(a - b) <= tolerance


@dataclass
class Session:
    day: date
    front: int
    official: bool
    prices: dict  # absolute delivery month -> mark
    switch_ok: bool

    def spread(self):
        return self.prices[self.front] - self.prices[self.front + 5]


def sessions(raw, named, calendar, audit):
    eia = eia_marks(raw, audit)
    generic = yahoo(raw / "NG=F")
    old_strip = {date.fromisoformat(s["date"]): s for s in
                 json.loads((raw / "us").read_bytes(), parse_float=D)}
    aliases = {f.stem: yahoo(f) for f in sorted(raw.glob("NG???.NYM"))}
    last = max(eia)
    dates = sorted(set(eia) | {d for d in generic if d > last})
    expiries = sorted(calendar.values())
    start_month = min(calendar)
    previous_pair = None
    rows = []
    for day in dates:
        # The expiring contract is still the front on its own last trading day.
        front = start_month + bisect_left(expiries, day)
        assert calendar[front - 1] < day <= calendar[front]
        symbols = {r: ng_month(front + r - 1) for r in (1, 2, 6, 7)}
        marks = {r: named.get(k, {}).get(day) for r, k in symbols.items()}
        if day <= last:
            near = eia[day]
            pair = (near[1], near.get(2))
            repeated = pair == previous_pair and pair[1] is not None
            previous_pair = pair
            if repeated and day not in generic:
                audit["inactive_repeats"] += 1
                continue
            cents = (date(2008, 7, 22) <= day <= date(2010, 11, 12)
                     and len(near) == 4 and all(p % D(".01") == 0 for p in near.values()))
            tol = D(".00501") if cents else D(".00051")
            audit["cent_precision"] += int(cents)
            legacy = old_strip.get(day, {})
            exact = all(agrees(near.get(r), marks[r], tol) for r in (1, 2))
            backup = all(agrees(near.get(r), legacy.get(f"NG{r:02d}"), tol) for r in (1, 2))
            ranks = {1: pair[0], 2: pair[1]}
            for r in (6, 7):
                if exact and marks[r] is not None:
                    ranks[r] = marks[r]
                    audit[f"eia_named_{r}"] += 1
                elif backup and legacy.get(f"NG{r:02d}") is not None:
                    ranks[r] = D(legacy[f"NG{r:02d}"])
                    audit[f"eia_strip_{r}"] += 1
            switch_ok = True
        else:
            ranks = {1: generic[day]}
            exact = agrees(ranks[1], marks[1], D(".0051"))
            switch_ok = agrees(ranks[1], marks[1], D(".00001"))
            for r in (2, 6, 7):
                if exact and marks[r] is not None:
                    ranks[r] = marks[r]
                    audit[f"generic_named_{r}"] += 1
                elif day in aliases.get(symbols[r], {}):
                    ranks[r] = aliases[symbols[r]][day]
                    audit[f"generic_alias_{r}"] += 1
        prices = {front + rank - 1: D(p) for rank, p in ranks.items() if p is not None}
        rows.append(Session(day, front, day <= last, prices, switch_ok))
    assert all(s.day.weekday() < 5 for s in rows)
    return rows


def step(before, after):
    roll = after.front - before.front
    if ((after.day - before.day).days > 7 or before.official != after.official
            or roll not in (0, 1) or (roll and not after.switch_ok)):
        return None
    if before.front + 5 not in before.prices:
        return None
    try:
        # Match each of today's two delivery IDs to itself on the previous row.
        f = after.front
        front = after.prices[f] - before.prices[f]
        deferred = after.prices[f + 5] - before.prices[f + 5]
        return front - deferred
    except KeyError:
        return None


def signals(rows, moves):
    """Accumulate the scale only after making today's decision."""
    history = deque(maxlen=21)
    triggers = {}
    for i, (row, move) in enumerate(zip(rows, moves, strict=True)):
        if move is None:
            continue
        if row.day >= START and len(history) == 21 and (row.day - history[0][0]).days <= 49:
            normal = max(D(".005"), D("1.2533") * sum(x[1] for x in history) / 21)
            if move <= -2 * normal and rows[i - 1].spread() > 0:
                triggers[row.day] = move / normal
        history.append((row.day, abs(move)))
    return triggers


@dataclass
class Outcome:
    anchor: date
    entry: date
    exit: date
    gross: D
    rolls: int

    @property
    def net(self):
        return -self.gross - CHARGE * (1 + self.rolls)


def windows(rows, moves, h):
    for i in range(len(rows) - 1 - h):
        anchor, entry, exit_row = rows[i], rows[i + 1], rows[i + h + 1]
        if anchor.day < START or (anchor.day < SPLIT <= exit_row.day):
            continue
        if (exit_row.day - entry.day).days > 2 * h + 5:
            continue
        path = moves[i + 2:i + h + 2]
        if None in path:
            continue
        assert len(path) == h
        gross = sum(path)
        # Verify by telescoping separately, backing out only the roll-date
        # revaluation of the previous close. This also checks the lag and roll bill.
        check = exit_row.spread() - entry.spread()
        rolls = 0
        for k in range(i + 1, i + h + 1):
            prev, nxt = rows[k], rows[k + 1]
            if nxt.front != prev.front:
                rolls += 1
                check += prev.spread() - (prev.prices[nxt.front] - prev.prices[nxt.front + 5])
        assert check == gross and rolls == exit_row.front - entry.front
        yield Outcome(anchor.day, entry.day, exit_row.day, gross, rolls)


def decimal_median(values):
    values = list(values)
    return float(median(values)) if values else None


def describe(windows_at_h, triggers):
    ordinary = [w.gross for w in windows_at_h]
    events = [w for w in windows_at_h if w.anchor in triggers]
    # Equal exit and next entry share the mark but no return. All paths in
    # the same horizon are ordered by entry and exit, so adjacent checks suffice.
    overlap = sum(a.exit > b.entry for a, b in zip(events, events[1:]))
    return {
        "count": len(events),
        "gross_median": decimal_median(w.gross for w in events),
        "ordinary_count": len(ordinary),
        "ordinary_median": decimal_median(ordinary),
        "net_median": decimal_median(w.net for w in events),
        "net_hits": sum(w.net > 0 for w in events),
        "net_ties": sum(w.net == 0 for w in events),
        "event_rolls": dict(sorted(Counter(w.rolls for w in events).items())),
        "connected_groups": len(events) - overlap,
    }


def measure(rows, moves, triggers, h):
    eligible = list(windows(rows, moves, h))
    early = [w for w in eligible if w.anchor < SPLIT]
    late = [w for w in eligible if w.anchor >= SPLIT]
    selected = [w for w in eligible if w.anchor in triggers]
    assert len(set(w.anchor for w in eligible)) == len(eligible)
    normal = {False: median(w.gross for w in early), True: median(w.gross for w in late)}
    excess = {w.anchor: w.net + normal[w.anchor >= SPLIT] for w in selected}
    return {
        "all": describe(eligible, triggers),
        "through_2018": describe(early, triggers),
        "from_2019": describe(late, triggers),
        "net_excess_medians": {
            "pooled_against_own_era": decimal_median(excess.values()),
            "through_2018": decimal_median(v for d, v in excess.items() if d < SPLIT),
            "from_2019": decimal_median(v for d, v in excess.items() if d >= SPLIT),
        },
        "net_tie_dates": [w.anchor for w in selected if w.net == 0],
        "event_dates": [w.anchor for w in selected],
        "events": [{"anchor": w.anchor, "entry": w.entry, "exit": w.exit, "rolls": w.rolls,
                    "net_hit": w.net > 0, "z": round(float(triggers[w.anchor]), 8)} for w in selected],
        "unusable_triggers": sorted(triggers.keys() - {w.anchor for w in selected}),
        "ordinary_dates": [w.anchor for w in eligible],
    }


def winter_check(raw, ng, tg, calendar):
    """Use named Jan/Feb contracts directly, independent of the reconstructed ranks."""
    def jan_feb(tape, root, day):
        jan = tape[root + f"F{(day.year + 1) % 100:02d}"]
        feb = tape[root + f"G{(day.year + 1) % 100:02d}"]
        if day in jan and day in feb:
            return jan[day] - feb[day]
        return None

    now = jan_feb(ng, "NG", END)
    dutch = jan_feb(tg, "TG", END)
    assert now is not None and dutch is not None
    # The archival series and the chart aliases can share upstream data.
    # This tests decoding, leg identity and sign, not independent liquidity.
    direct = {}
    for root in ("NG", "TTF"):
        a, b = (yahoo(raw / f"{root}{m}27.NYM").get(END) for m in "FG")
        direct[root] = float(a - b) if a is not None and b is not None else None
    sample = {}
    for year in range(END.year - 5, END.year):
        reference = END.replace(year=year)
        first_expiry = calendar[12 * (year + 1)]
        for offset in range(-15, 16):
            day = reference + timedelta(days=offset)
            if day > first_expiry or day.weekday() >= 5:
                continue
            past = jan_feb(ng, "NG", day)
            if past is not None:
                sample[day] = past
    n = len(sample)
    assert n >= 40 and len({day.year for day in sample}) >= 3
    below, ties = sum(x < now for x in sample.values()), sum(x == now for x in sample.values())
    return {
        "as_of": END, "ng_jan_feb_usd_per_mmbtu": float(now), "tg_jan_feb_eur_per_mwh": float(dutch),
        "positive_volume_alias_spreads": direct,
        "ng_seasonal_n": n, "ng_below": below, "ng_ties": ties,
        "ng_percentile": 100 * (below + ties / 2) / n,
        "ng_seasonal_median": decimal_median(sample.values()),
        "ng_seasonal_dates": sorted(sample),
    }


def calculate(raw):
    audit = Counter()
    ng = contract_tape(raw, "yh_ng")
    calendar = expiration_dates(raw)
    rows = sessions(raw, ng, calendar, audit)
    moves = [None] + [step(before, after) for before, after in zip(rows, rows[1:])]
    triggers = signals(rows, moves)
    names = ["ng1", "ng2", "ng3", "ng4", "ng_old", "us", "NG=F", "yh_ng", "yh_ttf",
             "nymex_2_a", "nymex_2_b", "TTFF27.NYM", "TTFG27.NYM"]
    names += sorted(f.name for f in raw.glob("NG???.NYM"))
    return {
        "raw_sha256": {name: sha256((raw / name).read_bytes()).hexdigest() for name in names},
        "inputs": dict(audit),
        "last_eia": max(s.day for s in rows if s.official),
        "dates_including_warmup": len(rows),
        "missing_sixth": sum(s.front + 5 not in s.prices for s in rows),
        "valid_moves": sum(v is not None for v in moves),
        "triggers": sorted(triggers),
        "h5": measure(rows, moves, triggers, 5),
        "h20": measure(rows, moves, triggers, 20),
        "winter": winter_check(raw, ng, contract_tape(raw, "yh_ttf"), calendar),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("raw", type=Path, help="Directory containing the frozen energy/raw inputs")
    args = cli.parse_args()
    print(json.dumps(calculate(args.raw), default=date.isoformat, indent=2, allow_nan=False))
