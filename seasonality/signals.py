"""Attention signals. Only dates, metadata and integer moves leave the build."""
from __future__ import annotations

from calendar import monthrange
from copy import copy
from datetime import date, timedelta

import numpy as np

from . import alignment
from .core import LOOKBACKS, YEARS, Series, shift_year

HOLDS = tuple(range(3, 11))
ENTRIES = 20
REPEATS = 20
MINIMUM = {"%": 0.3, "bp": 4, "pts": 1, "pips": 5}


def sessions(calendar, asof):
    """All entries plus enough sessions to exit the longest hold at the last entry."""
    days = []
    exact = 1
    start = asof + timedelta(days=1)
    need = ENTRIES + max(HOLDS)
    while len(days) < need:
        y, m = start.year, start.month
        try:
            month = alignment._month(calendar, y, m) if isinstance(calendar, str) and calendar else ()
        except (KeyError, ValueError, TypeError, NotImplementedError):
            month = ()
        if not month:
            exact = 0
            candidates = (date(y, m, d) for d in range(1, monthrange(y, m)[1]+1))
            month = [d for d in candidates if d.weekday() < 5 and (m, d.day) not in ((1, 1), (12, 25))]
        days.extend(d for d in month if d >= start)
        start = date(y + (m == 12), m % 12 + 1, 1)
    return days[:need], exact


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


def _windows(s, entries, offsets, asof):
    # Targets [repeat, entry, prior year]. Each actual calendar year gets one
    # offset, even across New Year. Repeat zero is the unshifted calendar.
    past = np.array([[shift_year(d, j) for j in range(1, YEARS+1)] for d in entries], dtype="datetime64[D]")
    years = past.astype("datetime64[Y]").astype(int) + 1970
    targets = past + offsets[:, asof.year - years]
    return np.stack([np.rint(s.windows(targets, h) * s.scale) for h in HOLDS], axis=-2)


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
    qualifies = (counts * 100 >= np.array(LOOKBACKS) * hit) & (np.abs(med) >= minimum * scale)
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


def run(items, asof: date, history_ids=()):
    """Build the two session grids and their default-filter shortlists."""
    docs = [dict(version=1, asof=str(asof), part=p, holds=list(HOLDS), lookbacks=list(LOOKBACKS),
                 series=[]) for p in (1, 2)]
    counts = np.zeros((2, REPEATS+1), dtype=int)
    summaries = [[], []]
    rng = np.random.default_rng(19)
    offsets = rng.integers(30, 331, size=(REPEATS+1, YEARS+1))
    offsets[0] = 0
    for meta, original in [*items, *crosses(items, history_ids)]:
        s = _commodity(original)
        days, exact = sessions(meta.get("calendar"), asof)
        moves = _windows(s, days[:ENTRIES], offsets, asof)
        score = evaluate(moves, s.label, s.scale)
        sid = meta["id"]
        attrs = dict(id=sid, name=meta.get("name") or sid, group=meta.get("group") or meta.get("asset_class") or "Other",
                     unit=s.label, scale=s.scale, cal=exact, last=str(s.d[-1]),
                     status=meta.get("status") or "", stale=meta.get("stale") or 0)
        if meta.get("derived"):
            attrs.update(derived=1, last=meta["last"])
        for p, doc in enumerate(docs):
            part = slice(10*p, 10*p+10)
            grid = {k: v[0, part] for k, v in score.items()}
            row = dict(attrs, entries=list(map(str, days[part])),
                       exits=[[str(days[i+h]) for h in HOLDS] for i in range(part.start, part.stop)],
                       moves=[[_trim(years) for years in entry] for entry in moves[0, part]])
            doc["series"].append(row)
            # Best per market contributes exactly one iff any window passes.
            counts[p] += score["passed"][:, part].any(axis=(1, 2))
            winner = best(grid)
            if winner is not None:
                summaries[p].append(_summary(row, grid, winner))
    lines = []
    for doc, totals, rows in zip(docs, counts, summaries):
        fake = totals[1:]
        doc["placebo"] = dict(real=int(totals[0]), mean=float(fake.mean()), lo=int(fake.min()),
                              hi=int(fake.max()), repeats=REPEATS)
        lines.append(f"Part {doc['part']} | as of {asof} | {len(rows)} matches")
        lines.extend(line for _, line in sorted(rows))
    return docs, "\n".join(lines) + "\n"
