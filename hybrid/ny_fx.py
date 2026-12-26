"""Private 17:00 New York FX observations shared by Hybrid and Vol.

The Technicals daily file is authoritative on every date it contains. Independently
observed NY-session bars can fill gaps, followed by synchronous NY dollar legs,
then by an actual H.10 fixing (or a cross of two same-date H.10 fixings).
"""
from __future__ import annotations

import csv
import json
import math
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from typing import NamedTuple

import numpy as np
import pandas as pd

from .cache import atomic_text
from . import cnh_repair, duka_guard

DUKA = "ny17-dukascopy"
YAHOO = "ny17-yahoo"
NATIVE = "ny17-technicals"
CROSS = "ny17-cross"
H10 = "h10-noon"
SOURCES = (DUKA, YAHOO, NATIVE, CROSS, H10)
NY = "America/New_York"
START = "2000-01-01"


class Bar(NamedTuple):
    open: float | None
    high: float | None
    low: float | None
    close: float
    source: str


def read_panel(cache_root, symbol):
    path = Path(cache_root) / "ny17" / (symbol + ".csv")
    if not path.is_file():
        return {}
    with path.open(newline="") as stream:
        result = {}
        for row in csv.DictReader(stream):
            source = row["source"]
            if source not in SOURCES:
                raise ValueError(f"Unknown private FX source for {symbol}")
            values = [float(row[k]) if row[k] else None for k in ("open", "high", "low")]
            bar = Bar(*values, float(row["close"]), source)
            if duka_guard.stored(symbol, row["date"], bar[:4]):
                result[row["date"]] = bar
        return result


def _write_panel(cache_root, symbol, panel):
    def emit(out):
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(("date", *Bar._fields))
        writer.writerows((day, *panel[day]) for day in sorted(panel))
    atomic_text(cache_root / "ny17" / (symbol + ".csv"), emit)


def coverage(panel):
    """Counts over all available dated observations; compact exact H.10 date runs."""
    counts = dict.fromkeys(SOURCES, 0)
    ranges = []
    days = sorted(panel)
    for d in days:
        source = panel[d].source
        counts[source] += 1
        if source == H10:
            day = date.fromisoformat(d)
            previous = day - timedelta(days=3 if day.weekday() == 0 else 1)
            if ranges and previous.isoformat() == ranges[-1][1]:
                ranges[-1][1] = d
            else:
                ranges.append([d, d])
    n = len(days)
    ny = n - counts[H10]
    return dict(rows=n, ny17_rows=ny, h10_rows=counts[H10],
                ny17_pct=round(100 * ny / n, 6) if n else None, source_counts=counts,
                latest_source=panel[days[-1]].source if n else None,
                first_date=days[0] if n else None, last_date=days[-1] if n else None,
                h10_ranges=ranges)


def _canonical_rows(path, cutoff, row):
    if not path.exists():
        return {}
    with path.open(newline="") as stream:
        frame = list(csv.DictReader(stream))
    source = NATIVE
    # The frozen FX collector emits a single vendor per file. Confirm that the
    # accompanying coverage describes this file before attributing a vendor.
    if (frame and row and str(row.get("rows")) == str(len(frame))
            and row.get("first") == frame[0]["date"] and row.get("last") == frame[-1]["date"]):
        label = row.get("source", "")
        if label.startswith("Dukascopy BID hourly -> 17:00"):
            source = DUKA
        elif label.startswith("Yahoo chart 60m -> 17:00"):
            source = YAHOO
    result = {}
    for r in frame:
        d = r["date"]
        if START <= d <= cutoff:
            values = tuple(float(r[k]) for k in ("open", "high", "low", "close"))
            if not all(math.isfinite(x) and x > 0 for x in values):
                raise ValueError(f"Invalid native FX bar in {path.name}")
            if duka_guard.stored(path.stem, d, values):
                result[d] = Bar(*values, source)
    return result


def _hourly_panels(symbol, root, now, wanted, ignore_duka=False, *, observed_session=None):
    """Apply the frozen session/cleaning routines to additional private hourly observations."""
    from technicals import data, feeds

    parts = {}
    until = None
    if observed_session is not None:
        until = (pd.Timestamp(observed_session) + pd.Timedelta(hours=17)).tz_localize(NY).tz_convert("UTC")
        if until > now:
            return {}, False
    try:
        y = feeds.yahoo_frame(symbol, root, True, carry_quiet=until is None)[0].loc[now - pd.Timedelta(days=730):now]
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        y = None
    if (DUKA in wanted or until is not None) and not ignore_duka:
        try:
            d = feeds.duka_frame(symbol, root)
            if y is not None and not y.empty:
                overlap = pd.concat([d.close, y.close], axis=1, join="inner").dropna()
                if until is not None:
                    # A clean prior history cannot validate a bad quote today.
                    hours = pd.date_range(end=until, periods=25, freq="h")[:-1]
                    overlap = overlap.reindex(hours).dropna()
                    overlap = overlap[np.isfinite(overlap).all(axis=1) & overlap.gt(0).all(axis=1)]
                    if len(overlap) < 20:
                        return {}, False
                if len(overlap) >= 20 and (overlap.iloc[:, 0] / overlap.iloc[:, 1] - 1).abs().median() > .01:
                    ignore_duka = True
                    d = d.iloc[:0]
            if DUKA in wanted:
                parts[DUKA] = d
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            if until is not None:
                return {}, False
    if until is not None and ignore_duka:
        return {}, True
    if YAHOO in wanted and y is not None:
        parts[YAHOO] = y
    # A single-source roll always uses the provider's own hourly OHLC.
    # On a day with two complete bars, Dukascopy is the independent primary.
    result = {}
    for source in (YAHOO, DUKA):
        if source not in parts or parts[source].empty:
            continue
        log = []
        frame = data.clean(data.ny_daily(parts[source], symbol, now, log), symbol, log)
        if observed_session is not None:
            frame = frame.loc[observed_session:observed_session]
        for stamp, op, hi, lo, cl in frame.itertuples():
            result[stamp.date().isoformat()] = Bar(op, hi, lo, cl, source)
    return result, ignore_duka


def _direct(symbol, cache_root, root, now, end, row, canonical, refresh):
    with duka_guard.record(cache_root, symbol) as events:
        # Include the Technicals receipt even after its raw archive was cleaned.
        if duka_guard.ledger(root, symbol).is_file():
            with duka_guard.record(root, symbol):
                pass
        _, panel = _get_direct(symbol, cache_root, root, now, end, row, canonical, refresh)
        if symbol in cnh_repair.SYMBOLS:
            fixed = cnh_repair.load(cache_root, symbol, events, refresh=refresh, alternate=root)
            for event in events:
                day = event["date"]
                panel.pop(day, None)
                if START <= day <= end and day in fixed:
                    source = DUKA if event["action"] == "verified_bi5" else YAHOO
                    panel[day] = Bar(*fixed[day], source)
        if symbol in duka_guard.LEVELS:
            panel = {d:b for d,b in panel.items() if duka_guard.stored(symbol, d, b[:4])}
            for event in events:
                if event["action"] == "quarantine":
                    panel.pop(event["date"], None)
        return symbol, panel


def _get_direct(symbol, cache_root, root, now, end, row, canonical, refresh):
    from technicals import data, feeds

    saved = {d:b for d,b in read_panel(cache_root, symbol).items()
             if START <= d <= end and b.source in (DUKA, YAHOO, NATIVE)
             # Panels saved before 26 Dec 2026 can hold a Christmas or New Year bar made of
             # carried Yahoo hours. A day the source really quoted in full returns below.
             and not (b.source == YAHOO and tuple(map(int, d.split("-")[1:])) in feeds.FX_CLOSED)}
    bar_file = root / "bars" / (symbol + ".csv")
    current = _canonical_rows(bar_file, end, row) if canonical else {}
    # These are the candles that this generation of the Technicals tab used.
    # An independent Hybrid fetch may add dates but cannot revise that release.
    restored = current
    if not canonical and end in saved and saved[end].source == DUKA:
        return symbol, saved
    if canonical and refresh and max(current, default="") < end:
        # Keep the existing audited file's history as well as a successful
        # refresh. The frozen getter can switch to a shorter Yahoo archive.
        saved.update(current)
        row, _ = data.get(symbol, root, now, "refresh" if current else "backfill")
        current = _canonical_rows(bar_file, end, row)
    vendor = next(iter(current.values())).source if current else None
    rejected = bool(row and "chart rejected" in row.get("reason", ""))
    # A full primary file already includes every admitted bar from that
    # source. Recover the other provider's genuine sessions only in gaps.
    wanted = {DUKA, YAHOO} - {vendor}
    # On the first import a Technicals cache may have been seeded by its
    # short daily-refresh window. Ask the same hourly feed for the prefix.
    # A successful empty reply is also a meaningful inception boundary.
    cutoff_file = cache_root / "ny17-prefix" / (symbol + ".json")
    begin = min((*current, *saved), default=None)
    if canonical and refresh and begin and begin > "2005-01-05" and not rejected and not cutoff_file.is_file():
        try:
            historical = pd.Timestamp(begin, tz="UTC") + pd.Timedelta(days=1)
            feeds.fetch_duka(symbol, root, historical, "backfill")
            wanted.add(DUKA)
            atomic_text(cutoff_file, lambda f: json.dump({"checked_before": begin}, f))
        except (OSError, ValueError, KeyError, IndexError, RuntimeError, TypeError):
            pass
    if not canonical and refresh:
        if saved and not bar_file.exists():
            # The native fetchers choose a small incremental window when a
            # prior bar file exists. These additional symbols are not in A51.
            bar_file.parent.mkdir(parents=True, exist_ok=True)
            pd.DataFrame.from_dict(saved, orient="index", columns=Bar._fields).rename_axis("date")[feeds.OHLC].to_csv(bar_file)
        mode = "refresh" if saved else "backfill"
        for fetch in (lambda: feeds.fetch_duka(symbol, root, now, mode),
                      lambda: feeds.fetch_yahoo(symbol, root, now, mode, True)):
            try:
                fetch()
            except (OSError, ValueError, KeyError, IndexError, RuntimeError, TypeError):
                continue
    extra, rejected = _hourly_panels(symbol, root, now, wanted, ignore_duka=rejected)
    if rejected:
        # Never retain history from a chart that the identity check rejected.
        saved = {d: b for d, b in saved.items() if b.source not in (DUKA, NATIVE)}
    if current and vendor in (DUKA, YAHOO):
        # Accept withdrawals inside the authoritative file's observed span.
        # Earlier/later history from a temporarily shortened file and
        # independently observed sessions from the other venue remain usable.
        first, last = min(current), max(current)
        for old in (saved, extra):
            for d in [d for d, b in old.items() if first <= d <= last
                      and d not in current and b.source in (vendor, NATIVE)]:
                del old[d]
    # Previously measured Dukascopy bars outrank independent Yahoo gap fills.
    # The restored Technicals release wins all overlapping dates.
    for d,b in extra.items():
        if START <= d <= end and (b.source == DUKA or d not in saved or saved[d].source == YAHOO):
            saved[d] = b
    saved.update(current)
    saved.update(restored)
    return symbol, saved


def _usd_values(frames):
    """Return US dollars per currency unit, exclusively from one observation cut."""
    legs = {}
    for symbol, prices in frames.items():
        if symbol.startswith("USD"):
            legs[symbol[3:]] = {d:1.0 / p for d,p in prices.items()}
        elif symbol.endswith("USD"):
            legs[symbol[:3]] = prices
    return legs


def _cross_close(symbol, legs):
    left, right = symbol[:3], symbol[3:]
    if right == "USD":
        return legs.get(left, {})
    if left == "USD":
        return {d:1.0 / p for d,p in legs.get(right, {}).items()}
    a, b = legs.get(left, {}), legs.get(right, {})
    return {d:a[d] / b[d] for d in a.keys() & b.keys()}


def build(cache_root, technicals_root, symbols, as_of, official, *, refresh=True, workers=4):
    """Materialize the requested universe using its native instruments and synchronous USD legs."""
    from technicals import feeds

    cache_root, root = Path(cache_root), Path(technicals_root)
    end = date.fromisoformat(str(as_of)[:10]).isoformat()
    stop = (pd.Timestamp(end) + pd.Timedelta(days=1)).tz_localize(NY).tz_convert("UTC")
    now = min(pd.Timestamp.now(tz="UTC"), stop)
    native_symbols = {s for s,(group,_) in feeds.assets().items() if group.startswith("FX") and len(s)==6}
    meta = {}
    if (root / "coverage.csv").is_file():
        with (root / "coverage.csv").open(newline="") as f:
            meta = {r["asset"]: r for r in csv.DictReader(f)}
    requested = set(symbols)
    if any(len(s)!=6 or not s.isascii() or not s.isalpha() or not s.isupper() for s in requested):
        raise ValueError("FX panels require six-letter currency pairs")
    # USD legs are acquired before cross instruments so a temporary venue
    # outage cannot starve all synthetic histories of their primary observations.
    acquired = sorted(requested, key=lambda s: ("USD" not in s, s not in native_symbols, s))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        direct = dict(pool.map(lambda s: _direct(s, cache_root, root, now, end, meta.get(s),
                                                  s in native_symbols, refresh), acquired))
    official = {s:{d:float(p) for d,p in values.items()
                    if START <= d <= end and math.isfinite(p) and p > 0} for s,values in official.items()}
    ny_legs = _usd_values({s:{d:b.close for d,b in values.items()} for s,values in direct.items() if "USD" in s})
    noon_legs = _usd_values(official)
    result, checks = {}, {}
    for s in acquired:
        panel = direct[s]
        if "USD" not in s:
            panel = {d:Bar(None,None,None,value,CROSS) for d,value in _cross_close(s, ny_legs).items()} | panel
        noon = official.get(s)
        if noon is None:
            noon = _cross_close(s, noon_legs)
        diffs = [10000 * abs(panel[d].close / noon[d] - 1) for d in panel.keys() & noon.keys()]
        checks[s] = dict(matched=len(diffs), median_abs_bp=float(np.median(diffs)) if diffs else None,
                         p99_abs_bp=float(np.percentile(diffs,99)) if diffs else None)
        for d in noon.keys() - panel.keys():
            panel[d] = Bar(None,None,None,noon[d],H10)
        if s in duka_guard.LEVELS:
            with duka_guard.record(cache_root, s) as events:
                # Do not quietly replace an unresolved native observation with
                # a USD-leg estimate or an official fixing at a different cut.
                for event in events:
                    if event["action"] == "quarantine":
                        panel.pop(event["date"], None)
                for day, bar in list(panel.items()):
                    if bar.source not in (CROSS, H10):
                        continue
                    problem = duka_guard.reason(s, *(bar.close,)*4)
                    if problem:
                        duka_guard.note(s, day, problem, "derived")
                        del panel[day]
        _write_panel(cache_root, s, panel)
        result[s] = panel
    atomic_text(cache_root / "ny17_checks.json", lambda f:json.dump(checks,f,sort_keys=True,allow_nan=False))
    return result
