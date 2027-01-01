"""Build the Seasonality tab's derived statistics from the private History database.

Runs as the last step of the History workflow (the only identity the History store accepts), reads the active
index and every series shard read-only, and writes derived statistics to --out. Nothing here writes to the store.
The Seasonality workflow then publishes --out to the public seasonality-data branch: moves, hit counts and dates
only, never a price level.

    python -m seasonality.build --out out            # inside the History job (HISTORY_URL + OIDC set)
    python -m seasonality.build --out out --demo     # local check on synthetic series
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import stdev

import numpy as np

from . import alignment, core, moves, screen

SKIP_STATUS = {"source_blocked", "blocked", "unavailable"}


def group_of(meta):
    sid = meta.get("id", "")
    cls = meta.get("asset_class") or "Other"
    if sid.startswith("FWD_") or meta.get("unit") == "pips":
        return "FX forwards"
    return cls


def slug(name):
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def visible(data, meta):
    """Drop quarantined observations, as the app's own read route does."""
    held = {e.get("date") for e in (meta.get("quarantine") or []) if e.get("action") == "quarantine"}
    d, c = data["d"], data["c"]
    if held:
        keep = [x not in held for x in d]
        d = [x for x, k in zip(d, keep) if k]
        c = [x for x, k in zip(c, keep) if k]
    return d, [np.nan if x is None else x for x in c]


def load_history(*, rolls=None):
    """Optional roll dates for Movers, without changing the index or (meta, d, c) tuples."""
    from history.store import Store, unpack
    store = Store()
    raw = store.transfer()
    if not raw:
        raise RuntimeError("No active History index")
    index = unpack(raw)
    items = [m for m in index["series"] if m.get("rows") and m.get("sha256") and m.get("status") not in SKIP_STATUS]

    def get(m):
        try:
            return m, store.load(m)
        except Exception as exc:  # noqa: BLE001 - one missing shard must not stop the tab
            print(f"skip {m['id']}: {type(exc).__name__}", file=sys.stderr)
            return m, None

    with ThreadPoolExecutor(8) as pool:
        loaded = list(pool.map(get, items))
    out = []
    for m, data in loaded:
        if data is None or data.get("id") != m["id"]:
            continue
        if rolls is not None and isinstance(data.get("rolls"), (list, tuple)):
            # A malformed optional field must never lose a good close or the rest of the edition.
            confirmed = tuple(d for d in data["rolls"] if isinstance(d, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", d))
            if confirmed:
                rolls[m["id"]] = confirmed
        d, c = visible(data, m)
        out.append((m, d, c))
    return index, out


def demo_history():
    rng = np.random.default_rng(7)
    days = np.arange(np.datetime64("1995-01-02"), np.datetime64("2026-12-15"))
    days = days[np.is_busday(days)]
    doy = np.array([d.astype(object).timetuple().tm_yday for d in days])
    rows = []
    specs = [("EURUSD", "FX", "price", 0.006, 0.0), ("USDJPY", "FX", "price", 0.006, 0.0008),
             ("SPX", "Equities", "price", 0.011, 0.0), ("US10Y", "Rates", "bp", 0.06, 0.0),
             ("FWD_USDJPY_1M_T", "FX", "pips", 3.0, 0.0), ("VIX", "Vol", "%", 1.0, 0.0)]
    for sid, cls, unit, vol, season in specs:
        drift = season * np.sin(2 * np.pi * doy / 365.25)
        steps = rng.normal(0, vol, days.size) + drift
        if unit == "price":
            c = 100 * np.exp(np.cumsum(steps))
        elif unit == "%":
            c = 18 + np.cumsum(steps) * 0.1
        else:
            c = 3 + np.cumsum(steps) if unit == "bp" else np.cumsum(steps)
        rows.append((dict(id=sid, name=sid, asset_class=cls, sub_class="", region="", unit=unit, status="ok",
                          stale=0, first=str(days[0]), last=str(days[-2])),
                     [str(x) for x in days[:-1]], list(c[:-1])))
    return dict(asof=str(days[-2]), run="demo"), rows


def build(index, rows, out: Path):
    t0 = time.time()
    asof = date.fromisoformat(index["asof"])
    entries = core.weekdays_after(asof, core.OFFSETS)
    out.mkdir(parents=True, exist_ok=True)
    (out / "deep").mkdir(exist_ok=True)
    series_meta, upcoming, bt, analog, calendars = [], {}, {}, {}, {}
    unsupported = set()
    skipped = dict(short=0, error=0)
    short_ids = []
    screened = []
    for m, d, c in rows:
        try:
            s = core.Series(m, d, c)
            # Three full prior years at today's calendar day, by calendar span (row counts vary with holidays).
            if s.n < 500 or s.d[0].astype(object) > core.shift_year(asof, 3) - timedelta(days=7):
                skipped["short"] += 1
                short_ids.append([m["id"], str(s.d[0]) if s.n else "", int(s.n)])
                continue
            sid = m["id"]
            g = group_of(m)
            last = str(s.d[-1])
            first = s.d[0].astype(object)
            full_years = sum(1 for j in range(1, core.DEEP_YEARS + 1)
                             if first <= core.shift_year(asof, j) - timedelta(days=7))
            windows = core.per_year(s, entries)
            replay = core.backtest(s)
            matches = core.analogs(s)
            months, weeks = core.calendar_years(s, asof)
            dm, _ = core.calendar_years(s, asof, core.DEEP_YEARS)
            deep = dict(id=sid, asof=index["asof"], unit=s.label, scale=s.scale,
                        years=[asof.year - j for j in range(1, core.DEEP_YEARS + 1)],
                        windows=core.per_year(s, entries[:1], core.DEEP_YEARS)[0],
                        months={str(k): v for k, v in dm.items() if any(x is not None for x in v)},
                        paths={str(k): v for k, v in core.year_paths(s, asof).items()})
            deep["month_end"] = alignment.month_end(s, entries, asof)
            write(out / "deep" / f"{slug(sid)}.json", deep)
            # Advertise only series with all six views, including the per-symbol file.
            series_meta.append(dict(id=sid, name=m.get("name") or sid, group=g, sub=m.get("sub_class") or "",
                                    region=m.get("region") or "", unit=s.label, scale=s.scale,
                                    first=str(s.d[0]), last=last, status=m.get("status") or "",
                                    stale=m.get("stale") or 0, years=full_years,
                                    year_rolls=alignment.year_rolls(s, entries),
                                    month_end_5d=alignment.digest5(deep["month_end"])))
            control = deep["month_end"]
            for row in control.get("entries", []):
                if row and row.get("unsupported"):
                    unsupported.add((control["calendar"], row["entry"][:4]))
            upcoming[sid], bt[sid], analog[sid] = windows, replay, matches
            screened.append((m, s))
            calendars.setdefault(g, {})[sid] = dict(m={str(k): v for k, v in months.items()},
                                                   w={str(k): v for k, v in weeks.items()})
        except Exception as exc:  # noqa: BLE001
            skipped["error"] += 1
            print(f"error {m.get('id')}: {type(exc).__name__}", file=sys.stderr)
    groups = sorted({x["group"] for x in series_meta})
    meta = dict(version=1, asof=index["asof"], history_run=index.get("run"),
                generated=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                entries=[e.isoformat() for e in entries], horizons=core.HORIZONS, lookbacks=core.LOOKBACKS,
                hits=core.HITS, meds=core.MEDS, bt_sessions=core.BT_SESSIONS, paths=core.PATHS,
                analog_fwd=core.ANALOG_FWD, years=core.YEARS,
                coverage=dict(index=len(index.get("series", [])), loaded=len(rows), built=len(series_meta), **skipped),
                month_end_unsupported=[dict(calendar=k, year=y) for k, y in sorted(unsupported)],
                short=sorted(short_ids),
                groups=[dict(name=g, file=f"calendar_{slug(g)}.json",
                             count=sum(x["group"] == g for x in series_meta)) for g in groups],
                series=series_meta, seconds=round(time.time() - t0))
    if not series_meta:
        raise ValueError("No complete seasonality series")
    write(out / "upcoming.json", upcoming)
    # Whole-year screen for the seasonal story study (seasonality/screen.py). Never fails the tab.
    try:
        t1 = time.time()
        doc = screen.run(screened, asof)
        doc["seconds"] = round(time.time() - t1)
        write(out / "screen.json", doc)
        print(f"screen: {doc['n_episodes']} episodes from {doc['tests']} tests in {doc['seconds']} s", file=sys.stderr)
    except Exception as exc:  # noqa: BLE001
        print(f"screen failed: {type(exc).__name__}: {exc}", file=sys.stderr)
    signal_files = []
    try:
        from . import signals
        start = time.monotonic()
        items = [(dict(m, group=group_of(m)), s) for m, s in screened]
        known = {m["id"] for m in index.get("series", [])}
        known.update(m["id"] for m, _, _ in rows)
        docs, lines, year = signals.run(items, asof, known)
        for doc in docs:
            write(out / f"signals_{doc['part']}.json", doc)
        write(out / "signals_year.json", year)
        (out / "signals_summary.txt").write_text(lines)
        meta["signal_blocks"] = [{k: part[k] for k in ("part", "from", "to")} for part in year["parts"]]
        signal_files = [f"signals_{doc['part']}.json" for doc in docs] + ["signals_year.json", "signals_summary.txt"]
        last_five, recent_lines = signals.recent(items, asof)
        write(out / "signals_recent.json", last_five)
        (out / "signals_recent_summary.txt").write_text(recent_lines)
        signal_files += ["signals_recent.json", "signals_recent_summary.txt"]
        meta["signal_recent"] = len(last_five["series"])
        print(f"signals: {len(docs[0]['series'])} series in {time.monotonic()-start:.2f} s", file=sys.stderr)
    except Exception as exc:  # noqa: BLE001 - this optional view must never fail the tab
        print(f"signals failed: {type(exc).__name__}", file=sys.stderr)
    write(out / "bt.json", bt)
    write(out / "analogs.json", analog)
    for g in groups:
        write(out / f"calendar_{slug(g)}.json", calendars.get(g, {}))
    # The public branch can advance while a reader has an older edition open.
    # Hash only the derived files for this edition, never any History inputs.
    files = ["upcoming.json", "bt.json", "analogs.json", *signal_files]
    if (out / "screen.json").exists():
        files.append("screen.json")
    files.extend(g["file"] for g in meta["groups"])
    files.extend(f"deep/{slug(s['id'])}.json" for s in series_meta)
    meta["sha256"] = {p: hashlib.sha256((out / p).read_bytes()).hexdigest() for p in files}
    from history.coverage import attach
    attach(meta, index)
    write(out / "meta.json", meta)
    summary(out, meta, upcoming)
    return meta


def write(path: Path, obj):
    path.write_text(json.dumps(obj, separators=(",", ":"), allow_nan=False))


def summary(out, meta, upcoming):
    """Plain-text top list for the desk pack: 3Y and 5Y 100% hit, 5D from today, |median| >= 0.4 (x10 for bp)."""
    lines = [f"SEASONALITY as of {meta['asof']} (entry at that close, per-year windows, own-history only). "
             "Top 25 by score = |median| / sample SD of the five annual 5D moves. Zero SD ranks last. Ties by ID."]
    h = meta.get("horizons", core.HORIZONS).index(5)
    hits = []
    eligible = 0
    for x in meta["series"]:
        r = upcoming.get(x["id"])
        if not r:
            continue
        vals5 = [v for v in r[0][h][:5] if v is not None]
        vals3 = [v for v in r[0][h][:3] if v is not None]
        st5, st3 = core.stats(vals5), core.stats(vals3)
        if not st5 or st5["n"] < 5 or not st3 or st3["n"] < 3:
            continue
        eligible += 1
        thr = core.threshold(x["unit"], 0.4) * x["scale"]
        if st5["hit"] == 5 and st3["sign"] == st5["sign"] and abs(st5["med"]) >= thr:
            # Both terms use the same stored ticks. Keep the economic size
            # filter separate from the cross-series ordering.
            sd = stdev(vals5)
            score = abs(st5["med"]) / sd if sd else 0
            hits.append((score, x, st5, thr))
    hits.sort(key=lambda t: (-t[0], t[1]["id"]))
    for score, x, st, thr in hits[:25]:
        u = x["unit"]
        unit = "%" if u == "%" else " " + u
        rank = f"{score:.2f}x" if score else "n/a (zero SD)"
        flags = []
        if x['last'] < meta['asof']:
            flags.append('older close')
        if x.get("stale"):
            flags.append(f"stale by {x['stale']} session{'s' if x['stale'] != 1 else ''}")
        if x['status'] != 'ok':
            flags.append(x['status'] or 'unconfirmed')
        suffix = ', '.join([x['last'], *flags])
        lines.append(f"{x['id']} {'UP' if st['sign'] > 0 else 'DOWN'} 5D: 5/5 years, median {st['med'] / x['scale']:+.2f}"
                     f"{unit} ({suffix}) | threshold {thr / x['scale']:.2f}{unit} | score {rank}")
    lines.append(f"{len(hits)} of {eligible} eligible series pass both filters. "
                 f"Fair signs alone imply ~{eligible * 2 / 32:.0f} at 5/5 before the magnitude filter.")
    (out / "seasonality_summary.txt").write_text("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out")
    ap.add_argument("--demo", action="store_true")
    a = ap.parse_args()
    rolls = {}
    index, rows = demo_history() if a.demo else load_history(rolls=rolls)
    # Attention signals can need India's calendar up to 260 local sessions ahead.
    if not a.demo and date(2026, 11, 1) <= date.fromisoformat(index["asof"]) <= date(2027, 12, 31):
        alignment.load_india_2027()
    # Attention > Moves (seasonality/moves.py) reads the same closes. It never fails the Seasonality tab.
    if not a.demo:
        try:
            doc = moves.write(index, rows, Path(a.out), rolls=rolls)
            print(f"moves: {doc['count']} ranked, {len(doc['late'])} late, {len(doc['short'])} short, "
                  f"{sum('disputed' in r for r in doc['rows'])} disputed, missing: {'; '.join(doc['missing']) or 'none'}")
        except Exception as exc:  # noqa: BLE001 - counts, names and class names only, this log is public
            print(f"moves failed: {type(exc).__name__}")
            try:
                moves.keep_last(Path(a.out))
            except Exception as gone:  # noqa: BLE001
                print(f"no earlier moves to keep: {type(gone).__name__}")
    meta = build(index, rows, Path(a.out))
    print(json.dumps(dict(asof=meta["asof"], **meta["coverage"], seconds=meta["seconds"])))


if __name__ == "__main__":
    main()
