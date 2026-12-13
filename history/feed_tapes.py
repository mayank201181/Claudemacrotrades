"""Reuse the sealed A45/A54 sources. All work happens in runner-temporary copies."""
from __future__ import annotations

import csv
import os
import tempfile
import zipfile
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from multiprocessing import get_context
from pathlib import Path

from technicals import sdr_feed, sdr_prints
from technicals.chart_archive import private_dir
from vol import dtcc


class NoPrints(ValueError):
    """A verified tape yielded no publishable observations, not an outage."""

    def __init__(self, reason="no_eligible_prints"):
        self.reason = reason
        super().__init__("Below A54 print depth" if reason == "below_depth" else "No eligible prints")


@dataclass
class _Tape:
    # A successful load may genuinely be empty. A failed load is never a _Tape.
    values: dict
    below_depth: frozenset = frozenset()
    missing_reports: frozenset = frozenset()
    missing_spots: frozenset = frozenset()
    unmatched_days: frozenset = frozenset()


def observations(ctx, feed, key, start, end):
    tape = ctx.tapes.get(feed)
    if not isinstance(tape, _Tape):
        raise ValueError("DTCC tape unavailable") from getattr(ctx, "tape_errors", {}).get(feed)
    if feed == "sdr":
        values = tape.values[key]  # A missing A54 contract is a broken snapshot.
    else:
        # A45 emits only cells that contain a qualifying observation.
        values = tape.values.get(key, {})
    rows = {d: v for d, v in values.items() if start <= d <= end}
    # A print earlier in the window cannot prove that a missing later
    # report was a quiet day. Fail the refresh and preserve the prior shard.
    latest = max(rows, default="") if key not in tape.below_depth else ""
    if any(start <= d <= end and d > latest for d in tape.missing_reports):
        raise ValueError("Incomplete DTCC archive")
    if feed == "dtcc" and key[0] in tape.missing_spots and (
            not latest or any(latest < d <= end for d in tape.unmatched_days)):
        raise ValueError("Missing FX spot input")
    if not rows or key in tape.below_depth:
        raise NoPrints("below_depth" if key in tape.below_depth else "no_eligible_prints")
    return rows


def _rates(root, now, end, warnings):
    # Process corrections in old reports too. The A54 reader automatically
    # consumes later lifecycle messages, but usually re-fetches only two days.
    base = root / "raw" / "sdr-prints" / f"v{sdr_prints.VERSION}"
    reports = base / "reports"
    if reports.exists():
        through = now.date() - timedelta(days=1)
        todo = [(through - timedelta(days=n), reports, None) for n in range(2, 24)]
        with ThreadPoolExecutor(3) as pool:
            if not all(status == "verified" for _, status in pool.map(sdr_feed._update_report, todo)):
                raise ValueError("Revised DTCC rates archive unavailable")
    snapshot = sdr_feed.prepare(root, now, workers=3, force=True)
    data = sdr_feed._read_json(snapshot)
    through = now.date() - timedelta(days=1)
    last = date.fromisoformat(data["last_report"])
    if last < through - timedelta(days=2):
        raise ValueError("Missing current DTCC rates reports")
    if last < through:
        warnings.append("sdr_report_lag")
    # Keep A54's daily three-print gate and annual 80% test distinct. A
    # non-admitted contract used to disappear here and become a KeyError.
    rates = data["series"]
    if any(not series["records"] for series in rates.values()):
        raise ValueError("Empty DTCC rates snapshot")
    values = {key: {row[0]: row[4] for row in series["records"]
                    if row[4] is not None and row[5] >= 3}
              for key, series in rates.items()}
    below = frozenset(k for k, v in rates.items() if not v["passes"] and values[k])
    missing = sdr_feed._days(last + timedelta(days=1), through)
    return _Tape(values, below, frozenset(str(d) for d in missing))


def _affected(symbol, failed_pairs):
    # Spot lookup can use either a direct quote or synchronous USD legs.
    return any(pair == symbol or ("USD" in pair and pair.replace("USD", "") in
                                   (symbol[:3], symbol[3:])) for pair in failed_pairs)


def missing_spots(symbols, bars, end, failures=()):
    """Check the inputs used by spot_lookup, including synchronous USD crosses."""
    cutoff = int(datetime.combine(end - timedelta(days=4), time.min, UTC).timestamp())
    recent = {s: {t for t in points if t >= cutoff}
              for s, points in bars.items() if s not in failures}

    def leg(ccy):
        return recent.get(ccy + "USD") or recent.get("USD" + ccy, set())

    return frozenset(s for s in symbols if not recent.get(s) and (
        "USD" in (s[:3], s[3:]) or leg(s[:3]).isdisjoint(leg(s[3:]))))


def _cached_report(path, day):
    if not path.is_file():
        return False
    try:
        doc = dtcc.read_json(path)
        return (doc["version"] == dtcc.VERSION and doc["date"] == day and doc["raw"] > 0
                and isinstance(doc["atm"], dict))
    except (OSError, EOFError, ValueError, KeyError, TypeError):
        return False


def _restore_unchanged(target, dest, day, missing):
    """A failed hourly refresh cannot invalidate matched ATM prints already
    calculated from the same verified report. Never copy across a revision.
    """
    if not _cached_report(target, day):
        return False
    old, fresh = dtcc.read_json(target), dtcc.read_json(dest)
    if not old.get("source_sha256") or old["source_sha256"] != fresh["source_sha256"]:
        return False
    for pair in missing:
        fresh["atm"].pop(pair, None)
        if pair in old["atm"]:
            fresh["atm"][pair] = old["atm"][pair]
    dtcc.gzip_json(dest, fresh)
    return True


def _fx(root, now, end, warnings):
    from .catalog import read_csv, HERE
    # A45 treats day D as knowable on D+1 UTC, never as a live NY-close IV.
    cutoff = min(end, str(now.date() - timedelta(days=1)))
    days = dtcc.weekdays(cutoff)
    folder = root / "vol" / "dtcc"
    archive, bars = folder / "days", folder / "bars"
    archive.mkdir(parents=True, exist_ok=True)
    state = dtcc.read_state(folder / "state.json")
    partial = set(state.get("partial", ()))
    requests = [day for day in days if day in days[-10:] or day in partial
                or not _cached_report(archive / f"{day}.json.gz", day)]
    failures = dtcc.refresh_bars(bars, cutoff, not (bars / "EURUSD.json.gz").is_file())
    symbols = {s["symbol"] for s in read_csv(HERE / "dtcc_tenors.csv")}
    missing = missing_spots(symbols, dtcc.load_bars(bars), date.fromisoformat(cutoff), failures)
    if missing:
        warnings.append("incomplete_dtcc_spot_inputs")
    # Track every intended refresh until a new archive has actually parsed.
    pending = set(requests)
    reprocessed = set(requests)
    # Build in small batches, retaining the A45 parser and contemporaneous
    # hourly-spot matching. This runner copy is discarded after the run.
    def acquire(day):
        try:
            name = dtcc.raw_name(day)
            file = Path(tmp) / name
            file.write_bytes(dtcc.get_bytes(dtcc.BASE + name, timeout=30))
            with zipfile.ZipFile(file) as zipped:
                if zipped.namelist() != [file.with_suffix(".csv").name]:
                    raise ValueError("Wrong DTCC report date")
            return file, day, Path(tmp) / (day + ".json.gz")
        except (ValueError, RuntimeError, OSError, zipfile.BadZipFile):
            return None

    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(2) as net, ProcessPoolExecutor(
            3, initializer=dtcc.init_worker, initargs=(bars,), mp_context=get_context("spawn")) as parse:
        for pos in range(0, len(requests), 6):
            batch = list(filter(None, net.map(acquire, requests[pos:pos+6])))
            for (path, day, dest), result in zip(batch, parse.map(dtcc.reprocess, batch), strict=True):
                path.unlink(missing_ok=True)
                target = archive / dest.name
                if result[-1]:
                    continue
                if missing and day not in partial and _restore_unchanged(target, dest, day, missing):
                    reprocessed.discard(day)
                target.write_bytes(dest.read_bytes())
                dest.unlink()
                pending.discard(day)
                partial.discard(day)
    if pending:
        warnings.append("incomplete_dtcc_reports")
    if set(days[-10:]) & pending:
        raise ValueError("Missing revision report")
    # Do not blend partial reports into subsequent A45 five-day pools.
    blocked = pending | partial
    dtcc.aggregate(root, cutoff)
    return _iv_rows(root, cutoff, now, blocked, reprocessed, missing)


def _iv_rows(root, cutoff, now, blocked, reprocessed, missing):
    # Inability to refresh one spot leg must not erase *all* its sealed
    # history. Exclude only pools touching days reprocessed without that leg.
    values = defaultdict(dict)
    with (root / "vol" / "iv" / "fx_dtcc.csv").open(newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != dtcc.FIELDS:
            raise ValueError("Unexpected A45 aggregate schema")
        for row in reader:
            # A45 pools must contain an eligible observation on the label
            # date. A publication date or stale carried mark is not a print.
            stamp = row["source_end"]
            if stamp != row["date"] or not row["source_start"] <= stamp <= cutoff:
                raise ValueError("Invalid A45 print date")
            if (row["available_date"] > str(now.date()) or
                    any(row["source_start"] <= d <= stamp for d in blocked) or
                    (row["symbol"] in missing and
                     any(row["source_start"] <= d <= stamp for d in reprocessed))):
                continue
            values[(row["symbol"], int(row["tenor"]))][stamp] = float(row["iv"])
    return _Tape(dict(values), missing_reports=frozenset(blocked),
                 missing_spots=frozenset(missing) if reprocessed else frozenset(),
                 unmatched_days=frozenset(reprocessed) if missing else frozenset())


def load_tapes(ctx):
    """One read per tape. A failed tape must leave all unrelated sources usable."""
    needed = {s["feed"] for s in ctx.specs.values()}
    result = {}
    ctx.tape_warnings = defaultdict(list)
    ctx.tape_errors = {}
    for key, variable, loader in (
        ("sdr", "NY17_TECHNICALS_ROOT", _rates),
        ("dtcc", "A64_VOL_ROOT", _fx),
    ):
        if key not in needed:
            continue
        try:
            with tempfile.TemporaryDirectory() as tmp:
                root = private_dir(Path(os.getenv(variable) or tmp))
                result[key] = loader(root, ctx.now, ctx.end, ctx.tape_warnings[key])
        except Exception as exc:
            ctx.tape_errors[key] = exc
            result[key] = {}
    return result
