"""Reuse the sealed A45/A54 sources. All work happens in runner-temporary copies."""
from __future__ import annotations

import csv
import os
import tempfile
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import timedelta
from multiprocessing import get_context
from pathlib import Path

from technicals import sdr_feed, sdr_prints
from technicals.chart_archive import private_dir
from vol import dtcc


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
    if data["last_report"] < str(now.date() - timedelta(days=1)):
        warnings.append("sdr_report_lag")
    return {key: {row[0]: row[4] for row in series["records"] if row[4] is not None}
            for key, series in data["series"].items() if series["passes"]}


def _affected(symbol, failed_pairs):
    # Spot lookup can use either a direct quote or synchronous USD legs.
    return any(pair == symbol or ("USD" in pair and pair.replace("USD", "") in
                                   (symbol[:3], symbol[3:])) for pair in failed_pairs)


def _fx(root, now, end, warnings):
    # A45 treats day D as knowable on D+1 UTC, never as a live NY-close IV.
    cutoff = min(end, str(now.date() - timedelta(days=1)))
    days = dtcc.weekdays(cutoff)
    folder = root / "vol" / "dtcc"
    archive, bars = folder / "days", folder / "bars"
    archive.mkdir(parents=True, exist_ok=True)
    state = dtcc.read_state(folder / "state.json")
    partial = set(state.get("partial", ()))
    requests = [day for day in days if day in days[-10:] or day in partial
                or not (archive / f"{day}.json.gz").is_file()]
    failures = dtcc.refresh_bars(bars, cutoff, not (bars / "EURUSD.json.gz").is_file())
    if failures:
        warnings.append("incomplete_dtcc_spot_inputs")
    # Track every intended refresh until a new archive has actually parsed.
    pending = set(requests)
    # Build in small batches, retaining the A45 parser and contemporaneous
    # hourly-spot matching. This runner copy is discarded after the run.
    def acquire(day):
        try:
            name = dtcc.raw_name(day)
            file = Path(tmp) / name
            file.write_bytes(dtcc.get_bytes(dtcc.BASE + name, timeout=30))
            return file, day, Path(tmp) / (day + ".json.gz")
        except (ValueError, RuntimeError, OSError):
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
                # The root is a transient, unsealed copy. The publisher keeps
                # every previous shard for affected pairs when spot inputs fail.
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
    values = defaultdict(dict)
    with (root / "vol" / "iv" / "fx_dtcc.csv").open(newline="") as f:
        for row in csv.DictReader(f):
            if (_affected(row["symbol"], failures) or row["available_date"] > str(now.date())
                    or any(row["source_start"] <= day <= row["date"] for day in blocked)):
                continue
            values[(row["symbol"], int(row["tenor"]))][row["date"]] = float(row["iv"])
    return dict(values)


def load_tapes(ctx):
    """One read per tape. A failed tape must leave all unrelated sources usable."""
    needed = {s["feed"] for s in ctx.specs.values()}
    result = {}
    ctx.tape_warnings = defaultdict(list)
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
        except Exception:
            result[key] = {}
    return result
