"""Optional Movers snapshots. Never serialize a Series, a book, or private metadata."""
from __future__ import annotations

import base64
import gzip
import json
import time
from bisect import bisect_right
from collections import Counter, defaultdict
from dataclasses import replace
from datetime import date

import numpy as np

from . import core, moves, moves_feeds as feeds, moves_history as history, moves_sources as sources

COUNT = 60
MAX_SECONDS = 90
MAX_DAY = 180_000
MAX_TOTAL = 9_000_000
EMPTY = [[None] * len(history.LOOKBACKS) for _ in moves.HORIZONS]


def _dates(counts, total):
    """Keep thin weekday holidays. A lone weekend observation never sets the default."""
    return [d for d in sorted(counts, reverse=True) if counts[d] and
            (date.fromisoformat(d).weekday() < 5 or counts[d] >= max(2, total / 10))][:COUNT]


def _books(row, series):
    """Which single delivery was most active over the five sessions through each close?"""
    choices = {}
    for ticker, (days, prices, volumes, *_) in series.meta.get("_books", {}).items():
        s = core.Series(series.meta, days, prices)
        if s.n != len(days):
            continue
        for j in range(max(0, s.n - history.RECENT), s.n):
            day = str(s.d[j])
            if day >= row["last"]:
                continue
            # Like moves.pick, prefer books with a full month and keep the
            # first on a tie. Label a shorter book when it is all we have.
            score = j >= 21, sum(volumes[max(0, j-4):j+1])
            if day not in choices or score > choices[day][0]:
                choices[day] = score, s, j, ticker.split(".")[0]
    contract = row.get("contract", "").split(",")[0]
    if row["id"].split("-")[0] in (*feeds.EUREX, "YT", "XT"):
        contract = "Futures settlements"  # the delivery code is only known for the latest close
    for j in range(max(0, series.n - history.RECENT), series.n):
        day = str(series.d[j])
        choices.setdefault(day, (None, series, j, contract))
    return choices


def _sample(line, row, series, j, contract, clock):
    """Re-do overlap checks and the front-month seam on the prefix, never tomorrow's join."""
    if row["id"] in moves.FUTURES and contract != row.get("contract", "").split(",")[0]:
        # A long Yahoo archive for today's delivery cannot extend another contract.
        line = replace(line, series=series, extensions=[])
    if line.front or line.extensions:
        cut = core.Series(series.meta, series.d[:j+1], series.c[:j+1])
        extensions = line.extensions
        line = replace(line, series=cut, source=[], extensions=[], rolls=set())
        if line.front:
            front, key, meta, known = line.front
            sources._future(line, front, key, meta, row["id"], known=known)
        for earlier in extensions:
            sources._extend(line, earlier, series.label)
    elif row["id"] in moves.FUTURES and series is not line.series:
        line = replace(line, series=series)
    # Overlap adjustments can change prices at each cut, but the venue
    # session gaps are constant on identical date prefixes.
    days = line.series.d
    if not clock or not np.array_equal(clock[0][:len(days)], days):
        clock[:] = [days, moves.session_clock(days, line.calendar)]
    return history.measurements(line.series, line.calendar, line.loose, unit=series.label, rolls=line.rolls,
                                excluded=line.doubt | line.quarantine, raw_only=True, sessions=clock[1][:len(days)],
                                horizons=moves.DAILY)


def _ranks(sample, day, current):
    days, readings = sample
    stop = days.searchsorted(np.datetime64(day))
    last = date.fromisoformat(day)
    starts = [days.searchsorted(np.datetime64(core.shift_year(last, y))) if y else 0 for y in history.LOOKBACKS]
    out, means = [], []
    for h, move in zip(moves.DAILY, current):
        values = readings[h]
        stats = {i: history.comparison(values[i:stop], move) for i in set(starts)}
        out.append([stats[i][0] for i in starts])
        means.append([stats[i][1] for i in starts])
    return str(days[0]), out, means


def _previous(item, series, j):
    if j and item["move"][0] is not None:
        previous = series.d[j-1]
        if previous < np.busday_offset(series.d[j], -1, roll="forward"):
            item["from"] = str(previous)


def _latest(row, rank, captured, average=None):
    # Copy the published rounding and rank even on an unresolved close or a contract switch.
    item = {key: row[key] for key in ("id", "move", "sigma", "contract", "disputed", "oldQuote", "oldStart") if key in row}
    item.update(first=rank.get("first") or row["last"], p=rank.get("p", EMPTY))
    item.update({k: row[k] for k in ("avg", "m34", "s34", "end") if k in row})
    if average:
        item.update(first=average["first"], p34=average["p34"], long=average["long"])
    if captured:
        _previous(item, captured[0], captured[0].n - 1)
    return item


def _market(row, line, captured, rank, books, dates, average):
    sid = row["id"]
    series, cal, loose, doubt = captured
    excluded = doubt | moves.quarantined(series.meta)
    disputed = line.doubt | line.quarantine
    readings, samples, clock = {}, {}, []
    for day in dates:
        if day == row["last"]:
            yield day, _latest(row, rank, captured, average)
            continue
        if day not in books:
            continue
        _, s, j, contract = books[day]
        # In core.kind a nonpositive commodity price changes the display
        # unit. It must not change *earlier* measurements, even on one delivery.
        if s.label == "pts" and (s.meta.get("unit") or "price") == "price" and s.meta.get("asset_class") != "Vol":
            s = core.Series(s.meta, s.d[:j+1], s.c[:j+1])
        if s not in readings:
            readings[s] = moves._latest(s, cal, loose, excluded, extra=history.RECENT)
        windows, offset = readings[s]
        item = dict(id=sid, move=[], sigma=[], avg=[])
        if s.label != row["unit"]:
            item["unit"] = s.label
        if contract:
            item["contract"] = contract + (" · short history" if sid in moves.FUTURES and j < 21 else "")
        raw, used = [], {day}
        k = j - offset
        for w in windows.values():
            start = str(s.d[w.start[k] + offset])
            value, sigma = w.move[k], w.sigma[k]
            if np.isfinite(value):
                used.add(start)
                if start < line.floor or bisect_right(line.cuts, start) != bisect_right(line.cuts, day):
                    item["private"] = True
                    value = sigma = np.nan
            item["move"].append(history._number(value))
            item["sigma"].append(history._number(sigma, 2))
            item["avg"].append(history._number(w.base[w.start[k]], 6) if np.isfinite(value) else None)
            raw.append(None if day in disputed or start in disputed or not np.isfinite(value) else value)
        if used & doubt:
            item["disputed"] = sorted(used & doubt)
        moves.quote_notes(item, s, j)
        moves.close_time(item, date.fromisoformat(day), cal, row["group"])
        _previous(item, s, j)
        # Ordinary tapes need one vector pass. Only overlaps depend on the cut.
        if s not in samples or line.front or line.extensions:
            samples[s] = _sample(line, row, s, j, contract, clock)
        item["first"], ranks, item["long"] = _ranks(samples[s], day, raw)
        n = len(moves.HORIZONS)
        item["move"], item["m34"] = item["move"][:n], item["move"][n:]
        item["sigma"], item["s34"] = item["sigma"][:n], item["sigma"][n:]
        item["p"], item["p34"] = ranks[:n], ranks[n:]
        yield day, item


def _stamp(doc):
    return dict(version=1, asof=doc["asof"], built_at=doc["built_at"])


EXTRA_FIELDS = {"m34", "s34", "avg", "long", "p34", "end"}


def _encode(stamp, day, rows):
    """Preserve v1 rows for old clients. Compress only the optional matrices."""
    moves.check_price_free(rows)
    original = [{k: v for k, v in r.items() if k not in EXTRA_FIELDS} for r in rows]
    extra = {r["id"]: {k: v for k, v in r.items() if k in EXTRA_FIELDS} for r in rows}
    packed = gzip.compress(history._json(extra), compresslevel=5, mtime=0)
    return history._json(dict(stamp, date=day, rows=original, extra=base64.b64encode(packed).decode("ascii")))


def unpack(data):
    if "gzip" in data:
        return json.loads(gzip.decompress(base64.b64decode(data["gzip"], validate=True)))
    if "extra" in data:
        extra = json.loads(gzip.decompress(base64.b64decode(data["extra"], validate=True)))
        for row in data["rows"]:
            row.update({k: v for k, v in extra[row["id"]].items() if k in EXTRA_FIELDS})
    return data["rows"]


def averages(folder, doc):
    path = folder / "moves_avg.json"
    if path.exists():
        data = json.loads(path.read_bytes())
        if _stamp(doc).items() <= data.items():
            return data["rows"]
    return {}


def _write(out, doc, by_date):
    stamp = _stamp(doc)
    dates = _dates({day: len(rows) for day, rows in by_date.items()}, len(doc["rows"]))
    if not dates:
        raise ValueError("No dates")
    index = history._json(dict(stamp, dates=[dict(date=d, count=len(by_date[d])) for d in dates]))
    files = {d: _encode(stamp, d, by_date[d]) for d in dates}
    total = len(index) + sum(map(len, files.values()))
    # Where the optional columns would cost the dates themselves, use the
    # existing sheet convention of a gzip inside JSON for the complete rows.
    for d in sorted(files, key=lambda day: -len(files[day])):
        if total <= MAX_TOTAL and len(files[d]) <= MAX_DAY:
            break
        packed = gzip.compress(history._json(by_date[d]), compresslevel=5, mtime=0)
        body = history._json(dict(stamp, date=d, gzip=base64.b64encode(packed).decode("ascii")))
        total += len(body) - len(files[d])
        files[d] = body
    largest = max(map(len, files.values()))
    if total > MAX_TOTAL or largest > MAX_DAY:
        raise ValueError("Dates exceed publication budget")
    folder = out / "moves_dates"
    folder.mkdir(exist_ok=True)
    for day, body in files.items():
        (folder / f"{day}.json").write_bytes(body)
    for old in folder.glob("????-??-??.json"):
        if old.stem not in files:
            old.unlink()
    (out / "moves_dates.json").write_bytes(index)
    print(f"Movers dates: {len(files)} files, {total} bytes including {len(index)} index, largest {largest}")


def publish(out, doc, lines, captured):
    start = time.monotonic()
    (out / "moves_dates.json").unlink(missing_ok=True)
    if not lines:
        return
    ranks = json.loads((out / "moves_rank.json").read_bytes())["rows"]
    avg = averages(out, doc)
    books, counts = {}, Counter()
    for row in doc["rows"]:
        sid = row["id"]
        if id(row) in captured:
            books[sid] = _books(row, captured[id(row)][0])
            counts.update(books[sid].keys())
        else:
            counts[row["last"]] += 1
    dates = _dates(counts, len(doc["rows"]))
    by_date = defaultdict(list)
    for row in doc["rows"]:
        sid = row["id"]
        if sid in lines:
            for day, item in _market(row, lines[sid], captured[id(row)], ranks[sid], books[sid], dates, avg.get(sid)):
                by_date[day].append(item)
        else:
            # A failed history sheet must not turn real closes into holidays.
            # Report their presence but never publish unguarded links.
            for day in dates:
                if day == row["last"]:
                    by_date[day].append(_latest(row, ranks[sid], captured.get(id(row))))
                elif day in books.get(sid, {}):
                    hidden = [None] * len(moves.HORIZONS)
                    item = dict(id=sid, first=day, move=hidden, sigma=hidden, p=EMPTY, private=True)
                    _, s, j, _ = books[sid][day]
                    moves.quote_notes(item, s, j)
                    by_date[day].append(item)
        if time.monotonic() - start > MAX_SECONDS:
            raise TimeoutError("Movers dates exceeded build time")
    _write(out, doc, by_date)
    print(f"Movers dates built in {time.monotonic() - start:.2f}s")


def late(folder, before, after, captured):
    """Roll the same date set forward. Earlier rows retain their original, explicitly marked basis."""
    path = folder / "moves_dates.json"
    if not path.exists():
        return
    index = json.loads(path.read_bytes())
    stamp = _stamp(before)
    if not stamp.items() <= index.items():
        raise ValueError("Wrong date index")
    previous = {r["id"]: r for r in before["rows"]}
    current = {(r["group"], r["name"]): r for r in after["rows"]}
    changed = {r["id"]: r for r in after["rows"] if r != previous.get(r["id"])}
    by_date = defaultdict(list)
    for entry in index["dates"]:
        day = date.fromisoformat(entry["date"]).isoformat()
        data = json.loads((folder / "moves_dates" / f"{day}.json").read_bytes())
        items = unpack(data)
        if not stamp.items() <= data.items() or day != data["date"] or len(items) != entry["count"]:
            raise ValueError("Wrong date file")
        for item in items:
            old = previous[item["id"]]
            row = current.get((old["group"], old["name"]))
            if not row or day > row["last"]:
                continue
            if row["id"] in changed:
                if day == row["last"] or old["unit"] != row["unit"]:
                    continue
                # The original source (possibly a German fixing) is the only one
                # with an as-of history here. Do not relabel it as a settlement.
                item.update(id=row["id"], late=True)
            by_date[day].append(item)
    rank_file = folder / "moves_rank.json"
    ranks = json.loads(rank_file.read_bytes())["rows"] if rank_file.exists() else {}
    avg = averages(folder, after)
    for sid, row in changed.items():
        rank = ranks.get(sid, {})
        if rank.get("last") != row["last"] or rank.get("move") != row["move"]:
            rank = {}
        by_date[row["last"]].append(_latest(row, rank, captured.get(id(row)), avg.get(sid)))
    _write(folder, after, by_date)
