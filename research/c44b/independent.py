"""Independent Henry Hub replication from the dated public input files.

From this directory run `python -B independent.py --self-test` on synthetic data.
`python -B independent.py --run` writes local summaries and dated event checks.
The only non-standard dependency is xlrd, used for the EIA workbooks.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
from bisect import bisect_left
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import mean, median
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
RAW = HERE / ".local" / "inputs" / "energy" / "raw"
OUT = HERE / ".local" / "blind"
LETTERS = "FGHJKMNQUVXZ"
WARM = date(1999, 12, 1)
SPLICE = date(2024, 4, 5)
LAST = date(2026, 12, 24)
OLD = (date(1990, 1, 1), date(1999, 12, 31))
PRE = (date(2000, 1, 3), date(2018, 12, 31))
POST = (date(2019, 1, 1), LAST)
FEE = 0.036
HOLD = 20


def delivery(code: str) -> int:
    """Integer delivery month, January of year Y is month 12Y."""
    y = int(code[3:])
    if len(code) == 5:
        y += 1900 if y >= 90 else 2000
    return 12 * y + LETTERS.index(code[2])


def symbol(month: int) -> str:
    y, m = divmod(month, 12)
    return f"NG{LETTERS[m]}{y % 100:02d}"


def positive(value):
    if isinstance(value, (int, float)) and math.isfinite(value) and value > 0:
        return float(value)
    return None


def calendar():
    expiry = {}
    for f in ("nymex_2_a", "nymex_2_b"):
        with (RAW / f).open(newline="") as stream:
            for row in csv.reader(stream):
                if row[3] != "NG" or not re.fullmatch(r"NG[FGHJKMNQUVXZ]\d{4}", row[0]):
                    continue
                m = delivery(row[0])
                dt = datetime.strptime(row[4], "%Y%m%d").date()
                if expiry.setdefault(m, dt) != dt:
                    raise ValueError(f"Conflicting expiry for {row[0]}")
    months = sorted(expiry)
    if months != list(range(months[0], months[-1] + 1)):
        raise ValueError("Missing expiry month")
    dates = [expiry[m] for m in months]
    if sorted(set(dates)) != dates:
        raise ValueError("Ambiguous expiry ordering")
    return expiry, lambda day: months[bisect_left(dates, day)]


def decode(contracts, expiry):
    """Session union. A later positive quote never fills a missing earlier rank."""
    by_date = defaultdict(dict)
    for code, series in contracts.items():
        if not re.fullmatch(r"NG[FGHJKMNQUVXZ]\d{2}", code):
            continue
        m = delivery(code)
        end = min(expiry[m], LAST)
        day = date.fromisoformat(series["d0"])
        for step, value in zip(series["dt"], series["p"], strict=True):
            day += timedelta(days=step)
            if day > end:
                break
            if day.weekday() < 5 and positive(value) is not None:
                by_date[day][m] = float(value)
    return by_date


@dataclass(frozen=True, slots=True)
class Row:
    day: date
    month: int
    first: float | None
    far: float | None
    second: float | None
    next_far: float | None
    source: str = "named"
    roll_ok: bool = True

    def spread(self, switched=False):
        f, b = (self.second, self.next_far) if switched else (self.first, self.far)
        if f is not None and b is not None:
            return round(f - b, 12)
        return None


def fourth(tape, front, begin, end):
    result = []
    for day in sorted(tape):
        if begin <= day <= end:
            q, m = tape[day], front(day)
            result.append(Row(day, m, q.get(m), q.get(m + 3), q.get(m + 1), q.get(m + 4)))
    return result


def yahoo(name):
    eastern = ZoneInfo("America/New_York")
    data = json.loads((RAW / name).read_bytes())["chart"]["result"][0]
    marks = data["indicators"]["quote"][0]
    out = {}
    for t, v, close in zip(data["timestamp"], marks["volume"], marks["close"], strict=True):
        day = datetime.fromtimestamp(t, eastern).date()
        if WARM <= day <= LAST and day.weekday() < 5 and positive(v) and positive(close):
            out[day] = float(close)
    return out


def eia():
    import xlrd

    book_quotes = defaultdict(dict)
    for name in ["ng1", "ng2", "ng3", "ng4", "ng_old"]:
        book = xlrd.open_workbook(str(RAW / name), on_demand=True)
        sheet = book.sheet_by_name("Data 2" if name == "ng_old" else "Data 1")
        columns = [(c, int(code[-1])) for c, code in enumerate(sheet.row_values(1))
                   if re.fullmatch("RNGC[1-4]", str(code))]
        for i in range(3, sheet.nrows):
            day = xlrd.xldate_as_datetime(sheet.cell_value(i, 0), book.datemode).date()
            if WARM <= day <= SPLICE and day.weekday() < 5:
                for c, rank in columns:
                    value = positive(sheet.cell_value(i, c))
                    if value is not None:
                        book_quotes[day].setdefault(rank, value)
        book.release_resources()
    return book_quotes


def agrees(a, b, tolerance):
    return a is not None and b is not None and abs(a - b) <= tolerance


def sixth(tape, front, govt, us, generic, listed):
    rows = []
    previous = None
    for d in sorted(govt):
        q = govt[d]
        if 1 not in q:
            continue
        pair = (q[1], q.get(2))
        repeated = pair == previous
        previous = pair
        if repeated and d not in generic:
            continue
        m = front(d)
        named, r = tape.get(d, {}), us.get(d, {})
        cents = (date(2008, 7, 22) <= d <= date(2010, 11, 12)
                 and all(k in q and abs(round(q[k], 2) - q[k]) < 1e-10 for k in range(1, 5)))
        tol = 0.00501 if cents else 0.00051
        if all(agrees(pair[k], named.get(m + k), tol) for k in (0, 1)):
            far, nxt = named.get(m + 5), named.get(m + 6)
        elif all(agrees(pair[k], positive(r.get(f"NG0{k+1}")), tol) for k in (0, 1)):
            far, nxt = positive(r.get("NG06")), positive(r.get("NG07"))
        else:
            far = nxt = None
        rows.append(Row(d, m, pair[0], far, pair[1], nxt, "EIA"))

    for d in sorted(generic):
        if not SPLICE < d <= LAST:
            continue
        m = front(d)
        named, p = tape.get(d, {}), generic[d]
        if agrees(p, named.get(m), 0.0051):
            second, far, nxt = (named.get(m + k) for k in (1, 5, 6))
        else:
            second, far, nxt = (listed.get(m + k, {}).get(d) for k in (1, 5, 6))
        rows.append(Row(d, m, p, far, second, nxt, "Yahoo", agrees(p, named.get(m), 1e-5)))
    return rows


def link(prev, now):
    """A daily change on today's contracts, with no discrete roll jump."""
    offset = now.month - prev.month
    if (prev.source != now.source or not 1 <= (now.day - prev.day).days <= 7
            or offset not in (0, 1) or (offset and not now.roll_ok)):
        return None
    old, new = prev.spread(bool(offset)), now.spread()
    if prev.spread() is None or old is None or new is None:
        return None
    return round(new - old, 12)


def score(rows, changes):
    history = deque(maxlen=21)
    for row, move in zip(rows, changes, strict=True):
        z = None
        if move is not None:
            if len(history) == 21 and (row.day - history[0][0]).days <= 49:
                normal = max(0.005, 1.2533 * math.fsum(abs(x) for _, x in history) / 21)
                z = move / normal
            history.append((row.day, move))
        yield z


@dataclass(frozen=True, slots=True)
class Window:
    day: date
    front: int
    entry: date
    exit: date
    prior: float | None
    z: float | None
    gross: float
    rolls: int
    adverse: float

    @property
    def fee(self):
        return round((1 + self.rolls) * FEE, 12)

    @property
    def net(self):
        return round(self.gross - self.fee, 12)


def windows(rows, periods):
    """Partition by trigger and exit. The scale can span the 2018/19 cut."""
    changes = [None] + [link(a, b) for a, b in zip(rows, rows[1:])]
    scores = list(score(rows, changes)) if rows else []
    samples = {p: [] for p in periods}
    for i in range(len(rows) - HOLD - 1):
        today = rows[i]
        start, stop = i + 1, i + HOLD + 1
        entry, end = rows[start], rows[stop]
        sample = next((p for p in periods if p[0] <= today.day and end.day <= p[1]), None)
        if sample is None or (end.day - entry.day).days > 45:
            continue
        steps = changes[start + 1:stop + 1]
        if None in steps:
            continue
        cumulative = [round(math.fsum(steps[:k]), 12) for k in range(1, HOLD + 1)]
        # Positive spread change is adverse for a short. Exclude the exit close.
        worst_before_exit = max(0., *cumulative[:-1])
        samples[sample].append(Window(today.day, today.month, entry.day, end.day,
                                      rows[i - 1].spread() if i else None, scores[i],
                                      -cumulative[-1], end.month - entry.month, worst_before_exit))
    return samples


def match(sample):
    donors = defaultdict(list)
    events = {"fall": [], "rise": []}
    for w in sample:
        if w.z is None or w.prior is None or w.prior <= 0:
            continue
        if abs(w.z) < 2:
            donors[w.day.month, w.front % 12].append(w)
        else:
            events["fall" if w.z < 0 else "rise"].append(w)
    matched = {}
    for side in events.values():
        for w in side:
            pool = donors[w.day.month, w.front % 12]
            candidates = [d for d in pool if d.day.year != w.day.year]
            candidates.sort(key=lambda d: (round(abs(d.prior - w.prior), 12), d.day))
            if len(candidates) >= 5:
                matched[w.day] = candidates[:5]
    return events, matched


def episodes(events):
    ids = {}
    last_exit = None
    group = 0
    for w in events:
        if last_exit is None or w.entry >= last_exit:
            group += 1
        ids[w.day] = group
        last_exit = max(last_exit or w.exit, w.exit)
    return ids


def qmedian(values):
    return round(median(values), 12) if values else None


def summary(events, matched, ordinary):
    groups = episodes(events)
    gross = [w.gross for w in events]
    net = [w.net for w in events]
    rel = [(round(w.gross - median(d.gross for d in matched[w.day]), 12), w.fee)
           for w in events if w.day in matched]
    return {
        "n": len(events),
        "groups": len(set(groups.values())),
        "ordinary_n": len(ordinary),
        "ordinary_median": qmedian([w.gross for w in ordinary]),
        "gross_median": qmedian(gross),
        "gross_mean": round(mean(gross), 12) if gross else None,
        "gross_worst": min(gross, default=None),
        "gross_worst_date": str(min(events, key=lambda w: w.gross).day) if events else None,
        "net_median": qmedian(net),
        "net_mean": round(mean(net), 12) if net else None,
        "net_worst": min(net, default=None),
        "beats_cost": sum(n > 0 for n in net),
        "matched_n": len(rel),
        "matched_difference": qmedian([d for d, _ in rel]),
        "matched_difference_after_event_fee": qmedian([d - cost for d, cost in rel]),
        "worst_widening_1_19": max((w.adverse for w in events), default=None),
        "worst_widening_date": str(max(events, key=lambda w: w.adverse).day) if events else None,
        "widening_counts_1_19": {str(c): sum(w.adverse >= c / 100 for w in events)
                                 for c in (20, 50, 100)},
    }


def checks(tenor, label, side, events, matched):
    groups = episodes(events)
    for w in events:
        controls = matched.get(w.day, [])
        control = qmedian([d.gross for d in controls])
        yield {
            "curve": tenor, "period": label, "direction": side, "date": w.day,
            "front": symbol(w.front), "entry": w.entry, "exit": w.exit, "z": round(w.z, 10),
            "rolls": w.rolls, "fee": w.fee, "gross": w.gross, "net": w.net,
            "widening_1_19": w.adverse, "episode_in_period": groups[w.day],
            "control_dates": "|".join(str(d.day) for d in controls),
            "control_median": control,
            "difference": None if not controls else round(w.gross - control, 12),
            "difference_after_fee": None if not controls else round(w.net - control, 12),
        }


def report(tenor, samples, audit):
    result = {}
    pooled = {"fall": [], "rise": []}
    pooled_matches, pooled_ordinary = {}, []
    for period, sample in samples.items():
        label = f"{period[0].year}-{period[1].year}"
        events, matched = match(sample)
        result[label] = {}
        for side, rows in events.items():
            result[label][side] = summary(rows, matched, sample)
            audit.extend(checks(tenor, label, side, rows, matched))
            pooled[side].extend(rows)
        pooled_matches.update(matched)
        pooled_ordinary.extend(sample)
    if len(samples) > 1:
        result["pooled"] = {side: summary(rows, pooled_matches, pooled_ordinary)
                            for side, rows in pooled.items()}
    return result


def run():
    expiry, front = calendar()
    tape = decode(json.loads((RAW / "yh_ng").read_bytes())["contracts"], expiry)
    out = {"units": "USD/MMBtu, positive for narrowing. Widening counts use cent thresholds."}
    audit = []
    old = fourth(tape, front, *OLD)
    out["M1-M4"] = report("M1-M4", windows(old, (OLD,)), audit)
    newer = fourth(tape, front, WARM, LAST)
    out["M1-M4"].update(report("M1-M4", windows(newer, (PRE, POST)), audit))
    risk = {date.fromisoformat(row["date"]): row for row in json.loads((RAW / "us").read_bytes())}
    listed = {delivery(p.stem): yahoo(p.name) for p in RAW.glob("NG???[.]NYM")
              if re.fullmatch(r"NG[FGHJKMNQUVXZ]\d{2}", p.stem)}
    six = sixth(tape, front, eia(), risk, yahoo("NG=F"), listed)
    out["M1-M6"] = report("M1-M6", windows(six, (PRE, POST)), audit)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "result.json").write_text(json.dumps(out, indent=2, allow_nan=False) + "\n")
    with (OUT / "verified.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(audit[0]))
        writer.writeheader()
        writer.writerows(audit)
    print(json.dumps(out, indent=2, allow_nan=False))


def self_test():
    """Exercise the replication without opening files or loading any observations."""
    from dataclasses import replace

    d = date(2001, 1, 5)
    month = delivery("NGG01")
    assert delivery("NGZ1999") + 1 == delivery("NGF00")
    assert symbol(month) == "NGG01"
    tape = decode({"NGG01": {"d0": str(d), "dt": [0, 1, 2], "p": [3., 4., 5.]},
                   "NGH01": {"d0": str(d), "dt": [0, 3, 1], "p": [0, 6., -2.]}},
                  {month: d + timedelta(days=2), month + 1: d + timedelta(days=50)})
    assert dict(tape) == {d: {month: 3.}, d + timedelta(days=3): {month + 1: 6.}}
    a = Row(d, month, 4., 2., 3., 2.7)
    b = Row(d + timedelta(days=3), month + 1, 2.9, 2.7, 2.8, 2.6)
    assert link(a, b) == -0.1
    assert link(a, replace(b, roll_ok=False)) is None
    assert link(replace(a, far=None), b) is None
    assert link(replace(a, next_far=None), b) is None
    assert link(a, replace(b, day=d + timedelta(days=8))) is None
    assert link(a, replace(b, source="new")) is None

    rows = [replace(a, day=d + timedelta(days=k)) for k in range(46)]
    z = list(score(rows[:23], [0.] * 21 + [-0.01, 0.01]))
    assert z[20] is None and z[21] == -2 and z[22] == 2
    z = list(score(rows[:23], [0.1] * 21 + [-0.25066, None]))
    assert math.isclose(z[21], -2) and z[22] is None
    z = list(score(rows[:21] + [replace(a, day=d + timedelta(days=50))], [1.] * 22))
    assert z[-1] is None

    # The entry day and the exit day are outside the adverse path test.
    r = rows[:22]
    r[1] = replace(r[1], first=3.5)
    r[-1] = replace(r[-1], first=4.8)
    w, = windows(r, (PRE,))[PRE]
    assert w.entry == r[1].day and w.exit == r[-1].day and w.adverse == 0.5
    assert w.gross == -1.3 and w.net == -1.336
    assert not windows(r, ((d, r[-2].day),))[(d, r[-2].day)]
    broken = r.copy()
    broken[10] = replace(r[10], far=None)
    assert not windows(broken, (PRE,))[PRE]
    rolling = r[:2] + [replace(b, day=row.day) for row in r[2:]]
    rolled, = windows(rolling, (PRE,))[PRE]
    assert rolled.gross == 0.1 and rolled.rolls == 1 and rolled.net == 0.028

    base = replace(w, z=-2., prior=0.7, gross=0.036)
    donors = [replace(base, day=date(2002, 1, i), z=1., gross=i / 10) for i in range(1, 7)]
    other = [replace(base, day=date(2001, 1, 8), z=0.),
             replace(base, day=date(2000, 1, 2), z=0., front=month + 1),
             replace(base, day=date(2000, 2, 1), z=0.),
             replace(base, day=date(2000, 1, 4), z=0., prior=-1)]
    candidates = [base, *donors, *other]
    events, matched = match(candidates)
    assert matched[base.day] == donors[:5] and events["fall"] == [base]
    assert not match([base, *donors[:4], *other])[1]
    assert summary([base], matched, candidates)["beats_cost"] == 0
    assert summary([base], matched, candidates)["matched_difference_after_event_fee"] == -0.3

    overlap = [replace(base, day=d + timedelta(days=j), entry=d + timedelta(days=j+1),
                       exit=d + timedelta(days=j+21)) for j in (0, 12, 23, 43)]
    assert list(episodes(overlap).values()) == [1, 1, 1, 2]
    e = date(2009, 1, 6)
    later = date(2024, 4, 8)
    govt = {e: {1: 3., 2: 3.1, 3: 3.2, 4: 3.3}, e + timedelta(days=1): {1: 3., 2: 3.1}}
    named = {e: {month: 2.996, month + 1: 3.104, month + 5: 3.51},
             later: {month: 2.002, month + 5: 2.3}}
    risk = {e: {"NG01": 3., "NG02": 3.1, "NG06": 3.79}}
    trial = sixth(named, lambda _: month, govt, risk, {later: 2.}, {})
    assert len(trial) == 2 and trial[0].far == 3.51
    assert trial[-1].far == 2.3 and not trial[-1].roll_ok
    govt[e][4] = 3.303
    assert sixth(named, lambda _: month, govt, risk, {}, {})[0].far == 3.79
    assert sixth({}, lambda _: month, {}, {}, {later: 2.}, {month + 5: {later: 2.7}})[0].far == 2.7
    print("Independent synthetic checks passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    task = parser.add_mutually_exclusive_group(required=True)
    task.add_argument("--self-test", action="store_true")
    task.add_argument("--run", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
    else:
        run()
