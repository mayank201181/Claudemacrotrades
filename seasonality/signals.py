"""Attention signals. Only dates, metadata and integer moves leave the build."""
from __future__ import annotations

from calendar import monthrange
from copy import copy
from datetime import date, timedelta

import numpy as np

from . import alignment
from .core import LOOKBACKS, YEARS, Series, shift_year

HOLDS = tuple(range(3, 11))
# Where the last-five-years rule looks. His card of 1 Jan 2027: main markets only, holds from one session.
MAIN = frozenset("""
    EURUSD USDJPY GBPUSD AUDUSD NZDUSD USDCAD USDCHF USDSEK USDNOK EURGBP EURCHF EURJPY AUDJPY DXY
    USDCNH USDKRW USDSGD USDTWD USDINR USDIDR USDTHB USDMYR USDPHP USDMXN USDBRL USDZAR
    SPX NDX RTY SX5E DAX FTSE N225 TOPIX HSI HSCEI CSI300 KOSPI TAIEX NIFTY STI ASX200 VIX
    CRV_US_GOV_2Y CRV_US_GOV_10Y CRV_US_GOV_30Y US2Y10Y CRV_DE_GOV_10Y CRV_UK_GOV_10Y CRV_JP_GOV_10Y
    XAUUSD XAGUSD COPPER BRENT WTI NATGAS
""".split())
RECENT_HOLDS = tuple(range(1, 11))
BLOCK = 10
PARTS = 25
ENTRIES = BLOCK * PARTS
REPEATS = 20
MINIMUM = {"%": 0.3, "bp": 4, "pts": 1, "pips": 5}


def sessions(calendar, asof):
    """All entries plus enough sessions to exit the longest hold at the last entry."""
    days = []
    exact = []
    start = asof + timedelta(days=1)
    need = ENTRIES + max(HOLDS)
    while len(days) < need:
        y, m = start.year, start.month
        try:
            month = alignment._month(calendar, y, m) if isinstance(calendar, str) and calendar else ()
        except (KeyError, ValueError, TypeError, NotImplementedError):
            month = ()
        supported = bool(month)
        if not month:
            candidates = (date(y, m, d) for d in range(1, monthrange(y, m)[1]+1))
            month = [d for d in candidates if d.weekday() < 5 and (m, d.day) not in ((1, 1), (12, 25))]
        for day in month:
            if day >= start:
                days.append(day)
                exact.append(supported)
        start = date(y + (m == 12), m % 12 + 1, 1)
    # Each block uses every session from its first entry to its last exit.
    flags = [int(all(exact[i:i + BLOCK + max(HOLDS)])) for i in range(0, ENTRIES, BLOCK)]
    return days[:need], flags


def crosses(items, history_ids=()):
    """CNH per unit of foreign currency. Neither leg can borrow the other's close."""
    by_id = {m["id"]: (m, s) for m, s in items}
    if "USDCNH" not in by_id:
        return
    base, a = by_id["USDCNH"]
    for leg in ("USDCHF", "USDCAD", "EURUSD", "GBPUSD", "USDSGD"):
        ccy = leg.replace("USD", "")
        sid = ccy + "CNH"
        if sid in by_id or sid in history_ids or leg not in by_id:
            continue
        other, b = by_id[leg]
        dates, i, j = np.intersect1d(a.d, b.d, return_indices=True)
        if not dates.size:
            continue
        calendars = (base.get("calendar"), other.get("calendar"))
        parts = [part for cal in calendars for part in (cal if isinstance(cal, str) and cal else "FX").split("+")]
        status = max((m.get("status") or "" for m in (base, other)),
                     key=lambda x: 2 if x == "mismatch" else int(x != "ok"))
        meta = dict(id=sid, name=ccy + "/CNH", asset_class="FX", unit="price", derived=1,
                    calendar="+".join(dict.fromkeys(parts)), status=status,
                    stale=max(m.get("stale") or 0 for m in (base, other)),
                    last=min(str(a.d[-1]), str(b.d[-1])))
        values = a.c[i] / b.c[j] if leg.startswith("USD") else a.c[i] * b.c[j]
        yield meta, Series(meta, dates, values)


def _commodity(s):
    # Keep the observation in the session index. Reject only moves touching it,
    # without changing how any other Seasonality view measures the series.
    if (s.meta.get("asset_class") == "Commodities" and s.label == "pts"
            and s.meta.get("unit") not in ("%", "vol_pt") and np.count_nonzero(s.c <= 0) == 1):
        s = copy(s)
        s.label = "%"
        s.mover = lambda a, b: np.where((a > 0) & (b > 0), (b/a - 1) * 100, np.nan)
    return s


def _targets(entries, offsets, asof):
    # Targets [repeat, entry, prior year]. Each actual calendar year gets one
    # offset, even across New Year. Repeat zero is the unshifted calendar.
    past = np.array([[shift_year(d, j) for j in range(1, YEARS+1)] for d in entries], dtype="datetime64[D]")
    years = past.astype("datetime64[Y]").astype(int) + 1970
    targets = past + offsets[:, asof.year - years]
    shifted = targets[1:]
    shifted[shifted + 20 > np.datetime64(asof)] -= 365
    return targets


def _repeated(s, targets):
    """Shifted years that roll to a close already used by a later year of the same repeat."""
    start = np.searchsorted(s.d, targets, side="right")
    same = start[..., :, None] == start[..., None, :]
    out = np.tril(same, -1).any(axis=-1)
    out[0] = False
    return out


def _through(items, asof):
    """Drop closes after the edition date, so a market that closed later cannot use them."""
    for meta, s in items:
        keep = s.d <= np.datetime64(asof)
        if keep.any():
            yield meta, s if keep.all() else Series(meta, s.d[keep], s.c[keep])


def evaluate(moves, unit, scale, hit=90, agree=3, minimum=None):
    """Evaluate any grid of stored moves, with prior years on the last axis."""
    moves = np.asarray(moves, dtype=float)
    if moves.shape[-1] < YEARS:
        moves = np.pad(moves, [(0, 0)]*(moves.ndim-1) + [(0, YEARS-moves.shape[-1])], constant_values=np.nan)
    if minimum is None:
        minimum = MINIMUM.get(unit, 0.3)
    medians, hits = [], []
    for n in LOOKBACKS:
        sample = moves[..., :n]
        # Ordinary median propagates any missing year. Half ticks are exact.
        med = np.median(sample, axis=-1)
        same = (sample * med[..., None] > 0).sum(axis=-1)
        medians.append(med)
        hits.append(np.where(np.isfinite(med), same, -1))
    med = np.stack(medians, axis=-1)
    counts = np.stack(hits, axis=-1)
    return _votes(med, counts, hit, agree, minimum * scale)


def _votes(med, counts, hit, agree, cutoff):
    qualifies = (counts * 100 >= np.array(LOOKBACKS) * hit) & (np.abs(med) >= cutoff)
    up = (qualifies & (med > 0)).sum(axis=-1)
    down = (qualifies & (med < 0)).sum(axis=-1)
    sign = (up > 0).astype(int) - (down > 0)
    total = np.maximum(up, down)
    return dict(passed=(sign != 0) & (total >= agree), sign=sign, agree=total,
                med=med, hit=counts, qualifies=qualifies)


def _rank(score, ij):
    # Within each lookback all counts have the same denominator. Missing = -1.
    return (-score["agree"][ij], -score["hit"][ij][2], -score["hit"][ij][3])


def best(score):
    """Best passing (entry index, hold index) in a single market and part."""
    def key(ij):
        med = score["med"][ij][2]
        return (*_rank(score, ij), -abs(med) if np.isfinite(med) else 1, *ij)
    return min(zip(*np.nonzero(score["passed"])), key=key, default=None)


def _trim(row):
    values = [int(x) if np.isfinite(x) else None for x in row]
    while values and values[-1] is None:
        values.pop()
    return values


def _summary(row, score, ij):
    i, j = ij
    entry = row["entries"][i]
    direction = "UP" if score["sign"][ij] > 0 else "DN"
    fields = [row["id"], row["group"], direction, entry, row["exits"][i][j], f"{HOLDS[j]}D"]
    for n, k, med in zip(LOOKBACKS, score["hit"][ij], score["med"][ij]):
        fields.append(f"{n}Y {k}/{n} {med/row['scale']:+g}{row['unit']}" if k >= 0 else f"{n}Y —")
    return (*_rank(score, ij), entry, row["id"]), " | ".join(fields)


def _compact(grid, part, moves):
    """Keep only grouped candidates, but count neighbours from the full block."""
    loose = _votes(grid["med"], grid["hit"], 80, 3, 0)
    ten = np.where(grid["hit"][..., 2] >= 8, np.sign(grid["med"][..., 2]), 0)
    for i, j in np.argwhere(loose["passed"]).tolist():
        neighbours = ten[max(0, i-1):i+2, max(0, j-1):j+2]
        sign = loose["sign"][i, j]
        same = int(np.count_nonzero(neighbours == sign)) - int(ten[i, j] == sign)
        yield [part.start + i, j, same, neighbours.size - 1, moves[i][j]]


def run(items, asof: date, history_ids=()):
    """Build full grids, default shortlists and a compact grouped edition."""
    items = list(_through(items, asof))
    docs = [dict(version=1, asof=str(asof), part=p, holds=list(HOLDS), lookbacks=list(LOOKBACKS),
                 series=[]) for p in range(1, PARTS+1)]
    labels, _ = sessions(None, asof)
    year = dict(version=1, asof=str(asof), holds=list(HOLDS), lookbacks=list(LOOKBACKS),
                hit=80, agree=3, parts=[], series=[])
    counts = np.zeros((PARTS, REPEATS+1), dtype=int)
    summaries = [[] for _ in docs]
    rng = np.random.default_rng(19)
    offsets = rng.integers(30, 331, size=(REPEATS+1, YEARS+1))
    # Late local entries can reach January of the second year ahead. Append
    # a column for index -1 without changing any of the original seeded draws.
    offsets = np.column_stack((offsets, rng.integers(30, 331, size=REPEATS+1)))
    offsets[0] = 0
    for meta, original in [*items, *crosses(items, history_ids)]:
        s = _commodity(original)
        days, exact = sessions(meta.get("calendar"), asof)
        targets = _targets(days[:ENTRIES], offsets, asof)
        moves = np.stack([np.rint(s.windows(targets, h) * s.scale) for h in HOLDS], axis=-2)
        moves[np.broadcast_to(_repeated(s, targets)[:, :, None], moves.shape)] = np.nan
        score = evaluate(moves, s.label, s.scale)
        sid = meta["id"]
        attrs = dict(id=sid, name=meta.get("name") or sid, group=meta.get("group") or meta.get("asset_class") or "Other",
                     unit=s.label, scale=s.scale, cal=exact, last=str(s.d[-1]),
                     status=meta.get("status") or "", stale=meta.get("stale") or 0)
        if meta.get("derived"):
            attrs.update(derived=1, last=meta["last"])
        dates = list(map(str, days))
        compact = dict(attrs, days=dates, rows=[])
        year["series"].append(compact)
        for p, doc in enumerate(docs):
            part = slice(BLOCK*p, BLOCK*(p+1))
            grid = {k: v[0, part] for k, v in score.items()}
            row = dict(attrs, cal=exact[p], entries=dates[part],
                       exits=[[dates[i+h] for h in HOLDS] for i in range(part.start, part.stop)],
                       moves=[[_trim(years) for years in entry] for entry in moves[0, part]])
            doc["series"].append(row)
            compact["rows"].extend(_compact(grid, part, row["moves"]))
            # Best per market contributes exactly one iff any window passes.
            counts[p] += score["passed"][:, part].any(axis=(1, 2))
            winner = best(grid)
            if winner is not None:
                summaries[p].append(_summary(row, grid, winner))
    lines = []
    for p, (doc, totals, rows) in enumerate(zip(docs, counts, summaries)):
        fake = totals[1:]
        doc["placebo"] = dict(real=int(totals[0]), mean=float(fake.mean()), lo=int(fake.min()),
                              hi=int(fake.max()), repeats=REPEATS)
        year["parts"].append({"part": doc["part"], "from": str(labels[p*BLOCK]), "to": str(labels[(p+1)*BLOCK-1]),
                              "placebo": dict(real=int(totals[0]), counts=fake.tolist())})
        lines.append(f"Part {doc['part']} | as of {asof} | {len(rows)} matches")
        lines.extend(line for _, line in sorted(rows))
    return docs, "\n".join(lines) + "\n", year


def recent(items, asof: date):
    """Windows of the main markets that went the same way in each of the last five years.

    The other half of an either-or list (his words, 1 Jan 2027): a window belongs there
    if it meets the 90% rule or this one. Every 5/5 window is kept. The page applies the
    size filter and leaves out what the 90% rule already lists.
    """
    doc = dict(version=1, asof=str(asof), holds=list(RECENT_HOLDS), lookbacks=list(LOOKBACKS), series=[])
    lines = [f"Right in each of the last 5 years | main markets | as of {asof} | best hold per entry, 5Y median past the size filter"]
    found = []
    for meta, original in _through(items, asof):
        if meta["id"] not in MAIN:
            continue
        s = _commodity(original)
        days, exact = sessions(meta.get("calendar"), asof)
        targets = np.array([[shift_year(d, j) for j in range(1, YEARS+1)] for d in days[:ENTRIES]], dtype="datetime64[D]")
        moves = np.stack([np.rint(s.windows(targets, h) * s.scale) for h in RECENT_HOLDS], axis=-2)
        five = moves[..., :5]
        way = (five > 0).all(axis=-1).astype(int) - (five < 0).all(axis=-1)
        rows = []
        for i, j in np.argwhere(way).tolist():
            start = i // BLOCK * BLOCK
            near = way[max(start, i-1):min(start+BLOCK, i+2), max(0, j-1):j+2]
            rows.append([i, j, int((near == way[i, j]).sum()) - 1, near.size - 1, _trim(moves[i, j])])
        name = meta.get("name") or meta["id"]
        group = meta.get("group") or meta.get("asset_class") or "Other"
        doc["series"].append(dict(id=meta["id"], name=name, group=group, unit=s.label, scale=s.scale, cal=exact,
                                  last=str(s.d[-1]), status=meta.get("status") or "", stale=meta.get("stale") or 0,
                                  days=list(map(str, days)), rows=rows))
        score = evaluate(moves, s.label, s.scale)
        med = score["med"][..., 1]
        good = (way != 0) & (np.abs(med) >= MINIMUM.get(s.label, 0.3) * s.scale)
        for i in np.flatnonzero(good.any(axis=1)).tolist():
            j = min(np.flatnonzero(good[i]).tolist(), key=lambda h: (*_rank(score, (i, h)), -abs(med[i, h]), h))
            fields = [meta["id"], group, "UP" if way[i, j] > 0 else "DN", str(days[i]), str(days[i+RECENT_HOLDS[j]]), f"{RECENT_HOLDS[j]}D"]
            fields += [f"{n}Y {k}/{n} {m/s.scale:+g}{s.label}" if k >= 0 else f"{n}Y —"
                       for n, k, m in zip(LOOKBACKS, score["hit"][i, j], score["med"][i, j])]
            found.append((str(days[i]), meta["id"], " | ".join(fields)))
    lines += [line for *_, line in sorted(found)]
    return doc, "\n".join(lines) + "\n"
