"""Refresh private DTCC print history and supply close-only medians to Technicals.

The first uninterrupted downloadable UTC archive began on 2024-12-03. Private
report documents preserve execution identity and lifecycle events for the full
history, including late reports referring to an earlier local execution day.
Run python -m technicals.sdr_feed --root /private/history [--zip-dir /private/zips].
"""
from __future__ import annotations

import argparse
import fcntl
import gzip
import hashlib
import json
import multiprocessing
import os
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from threading import local
from time import sleep
from zipfile import BadZipFile

import pandas as pd
import requests

from . import sdr_calendars, sdr_coverage, sdr_prints

FIRST_REPORT = date(2024, 12, 3)
DAY = timedelta(days=1)
BASE = "https://pddata.dtcc.com/ppd/api/report/cumulative/cftc/"
LABEL = "DTCC 5Y print median, not a dealer close"
# Frozen after the desk-wide coverage and independent reference checks.
ASSETS = {
    "CAD5YCORRA": "CADCORRA",
    "CLP5YICP": "CLPICP",
    "COP5YIBR": "COPIBR",
    "EUR5YESTR": "EURESTR",
    "EUR5YEURIBOR6M": "EUREURIBOR6M",
    "GBP5YSONIA": "GBPSONIA",
    "INR5YMIBOR": "INRMIBOR",
    "KRW5YCD91D": "KRWCD91D",
    "MXN5YFTIIE": "MXNFTIIE",
    "MYR5YKLIBOR3M": "MYRKLIBOR3M",
    "PLN5YWIBOR6M": "PLNWIBOR6M",
    "SGD5YSORA": "SGDSORA",
    "THB5YTHOR": "THBTHOR",
    "TWD5YTAIBOR3M": "TWDTAIBOR3M",
    "USD5YSOFR": "USDSOFR",
}
COLUMNS = ["open", "high", "low", "close", "prints"]
_HTTP = local()


def currency(symbol):
    return sdr_prints.SERIES[ASSETS[symbol]].currency


def name(symbol):
    spec = sdr_prints.SERIES[ASSETS[symbol]]
    return f"{spec.currency} {spec.name} · {LABEL}"


def cutoff(now):
    stamp = pd.Timestamp(now)
    if stamp.tzinfo is None:
        raise ValueError("A timezone-aware DTCC cutoff is required")
    return stamp.tz_convert("UTC")


def clock(symbol, now):
    stamp = cutoff(now)
    ccy = currency(symbol)
    _, full = sdr_calendars.full_local_dates(ccy, FIRST_REPORT, stamp.date() - DAY)
    friday = stamp.date() - (stamp.weekday() - 4) % 7 * DAY
    days = sdr_calendars.business_dates(ccy, full - 21 * DAY, max(full, friday))
    daily = max(d for d in days if d <= full)
    if max(d for d in days if d <= friday) > daily:
        friday -= 7 * DAY
    return pd.Timestamp(daily), pd.Timestamp(friday)


def _write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        filename = Path(tmp.name)
    try:
        with gzip.open(filename, "wt", encoding="utf-8", compresslevel=3) as out:
            json.dump(value, out, allow_nan=False, separators=(",", ":"))
        os.replace(filename, path)
    finally:
        filename.unlink(missing_ok=True)


def _read_json(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json.load(f)


def _download(day):
    url = BASE + f"CFTC_CUMULATIVE_RATES_{day:%Y_%m_%d}.zip"
    if not hasattr(_HTTP, "session"):
        _HTTP.session = requests.Session()
        _HTTP.session.headers.update({"User-Agent": "Mozilla/5.0"})
    for attempt in range(3):
        try:
            with _HTTP.session.get(url, timeout=(8, 20)) as response:
                response.raise_for_status()
                return response.content
        except requests.HTTPError as exc:
            status = exc.response.status_code
            if attempt == 2 or (status < 500 and status != 429):
                raise
        except requests.RequestException:
            if attempt == 2:
                raise
        sleep(2 ** attempt)


def _update_report(args):
    day, directory, zip_dir = args
    destination = directory / f"{day}.json.gz"
    try:
        if zip_dir is None:
            raw = _download(day)
        else:
            raw = (zip_dir / f"{day}.zip").read_bytes()
        source_sha = hashlib.sha256(raw).hexdigest()
        if destination.is_file():
            try:
                old = _document(directory, day)
            except (OSError, EOFError, ValueError, KeyError):
                old = {}
            if old.get("source_sha256") == source_sha:
                return day, "verified"
        with TemporaryDirectory(dir=directory) as tmp:
            path = Path(tmp) / f"{day}.zip"
            path.write_bytes(raw)
            doc = sdr_prints.parse_archive(path)
        if doc["date"] != day.isoformat() or doc["version"] != sdr_prints.VERSION:
            raise ValueError("Mismatched DTCC report day or schema")
        doc["source_sha256"] = source_sha
        _write_json(destination, doc)
        return day, "verified"
    except requests.HTTPError as exc:
        code = exc.response.status_code
        return day, "absent" if code == 404 else f"HTTP {code}"
    except (OSError, ValueError, EOFError, KeyError, BadZipFile) as exc:
        return day, type(exc).__name__


def _days(first, last):
    return [first + i * DAY for i in range((last - first).days + 1)]


def _document(directory, day):
    doc = _read_json(directory / f"{day}.json.gz")
    if doc["date"] != day.isoformat() or doc["version"] != sdr_prints.VERSION:
        raise ValueError(f"Invalid cached DTCC report for {day}")
    return doc


def _aggregate(directory, first, last, zip_dir):
    def documents():
        for day in _days(first, last):
            try:
                doc = _document(directory, day)
            except (OSError, EOFError, ValueError, KeyError):
                _, status = _update_report((day, directory, zip_dir))
                if status != "verified":
                    raise ValueError(f"Could not restore DTCC report for {day} ({status})")
                doc = _document(directory, day)
            yield doc
    return sdr_prints.aggregate_archives(documents())


@lru_cache(maxsize=8)
def _rule_hash(keys):
    # Never reuse a saved eligibility decision after changing a contract, filter,
    # aggregation or calendar. parse_archive's VERSION guards the compact reports.
    h = hashlib.sha256(json.dumps(keys).encode())
    for module in (sdr_prints, sdr_calendars, sdr_coverage):
        h.update(Path(module.__file__).read_bytes())
    return h.hexdigest()[:20]


def _snapshot_dir(base):
    return base / "snapshots" / _rule_hash(tuple(sorted(ASSETS.items())))


def _outputs(aggregates, first, last):
    specs = {key: sdr_prints.SERIES[key] for key in ASSETS.values()}
    admission = sdr_coverage.measure(specs, aggregates, first, last)
    universe = {}
    for row in admission:
        key, ccy = row["series"], row["currency"]
        start = date.fromisoformat(row["history_coverage_from"])
        end = date.fromisoformat(row["window_end"])
        observations = aggregates.get(key, {})
        records = []
        for day in sdr_calendars.business_dates(ccy, start, end):
            stamp = day.isoformat()
            bar = observations.get(stamp, {})
            count = bar.get("print_count", 0)
            values = [bar[k] for k in COLUMNS[:4]] if count >= 3 and bar["close"] is not None else [None] * 4
            records.append([stamp, *values, count])
        universe[key] = {"passes": row["depth_pass"] == "yes", "records": records}
    return universe


def _previous(directory, stamp):
    limit = stamp.strftime("%Y%m%dT%H%M%S") + ".json.gz"
    return max((p for p in directory.glob("*.json.gz") if p.name <= limit), default=None)


def _slot(stamp):
    return stamp.date(), stamp.hour < 18


def _refresh(base, stamp, previous, zip_dir, workers, force):
    until = stamp.date() - DAY
    reports = base / "reports"
    reports.mkdir(parents=True, exist_ok=True)
    prior = _read_json(previous) if previous else None
    if prior:
        prior_stamp = pd.Timestamp(prior["as_of"])
        if not force and _slot(prior_stamp) == _slot(stamp) and (
            prior["last_report"] == until.isoformat() or stamp - prior_stamp < pd.Timedelta(minutes=5)
        ):
            return previous
    first = date.fromisoformat(prior["first_report"]) if prior else FIRST_REPORT
    wanted = _days(first, until)
    # Each later cumulative tape carries lifecycle reports against older IDs.
    # Also re-fetch the two most recent files to pick up in-place amendments.
    refresh_from = min(until, date.fromisoformat(prior["last_report"])) - DAY if prior else until - DAY
    todo = [d for d in wanted if not (reports / f"{d}.json.gz").is_file() or d >= refresh_from]
    tasks = [(d, reports, zip_dir) for d in todo]
    outcome = {}
    if len(tasks) > 8 and workers > 1:
        # Spawn safely even when this runs beside existing threaded acquisition.
        with ProcessPoolExecutor(max_workers=workers, mp_context=multiprocessing.get_context("spawn")) as pool:
            outcome.update(pool.map(_update_report, tasks))
    elif tasks:
        with ThreadPoolExecutor(max_workers=min(workers, len(tasks))) as pool:
            outcome.update(pool.map(_update_report, tasks))

    known = {d for d in wanted if (reports / f"{d}.json.gz").is_file()}
    if not prior:
        # DTCC's online archive rolls, weekend files last. On complete vault loss,
        # skip only the confirmed 404s before the first weekday it still has; never
        # count a missing interior file as a zero.
        oldest = next((d for d in wanted if d in known and d.weekday() < 5), until)
        first = max((d + DAY for d in wanted if d < oldest and outcome.get(d) == "absent"), default=first)
    missing = next((d for d in wanted if d >= first and d not in known), None)
    last = missing - DAY if missing else until
    if prior and last < date.fromisoformat(prior["last_report"]):
        raise ValueError("DTCC report continuity regressed; retained the previous snapshot")
    if last < first or last - first < 365 * DAY:
        raise ValueError(f"DTCC lacks a continuous year of reports; first missing {missing}")
    aggregate = _aggregate(reports, first, last, zip_dir)
    payload = dict(as_of=stamp.isoformat(), first_report=first.isoformat(), last_report=last.isoformat(),
                   series=_outputs(aggregate, first, last))
    path = _snapshot_dir(base) / (stamp.strftime("%Y%m%dT%H%M%S") + ".json.gz")
    _write_json(path, payload)
    return path


def prepare(root, now, *, mode="refresh", zip_dir=None, workers=8, force=False):
    """Return a generation built from a contiguous set of complete UTC reports."""
    from .chart_archive import private_dir

    if mode not in ("refresh", "replay", "backfill") or workers < 1:
        raise ValueError("Invalid DTCC acquisition mode or worker count")
    stamp = cutoff(now)
    base = private_dir(Path(root) / "raw" / "sdr-prints" / f"v{sdr_prints.VERSION}")
    with (base / "refresh.lock").open("a") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        previous = _previous(_snapshot_dir(base), stamp)
        if mode == "replay":
            if previous is None:
                raise FileNotFoundError("No DTCC as-of snapshot at this time")
            return previous
        return _refresh(base, stamp, previous, zip_dir, workers, force)


def get_closes(symbol, root, now, mode):
    path = prepare(root, now, mode=mode)
    key = ASSETS[symbol]
    receipt = _read_json(path)
    data = receipt["series"][key]
    if not data["passes"]:
        raise ValueError("DTCC depth below three qualifying prints on 80% of business days")
    frame = pd.DataFrame(data["records"], columns=["date", *COLUMNS])
    frame["date"] = pd.to_datetime(frame["date"])
    frame = frame.set_index("date")
    from .chart_archive import atomic_bytes, private_dir

    output = private_dir(Path(root) / "sdr-chart") / f"{symbol}.csv"
    atomic_bytes(output, frame.to_csv().encode())
    closes = frame.close.dropna()
    closes.attrs.update(covered_day=frame.index[-1], latest_count=int(frame.prints.iloc[-1]),
                        last_report=receipt["last_report"])
    return closes, LABEL


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--zip-dir", type=Path)
    parser.add_argument("--as-of", default=None)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    stamp = pd.Timestamp(args.as_of) if args.as_of else pd.Timestamp.now(tz="UTC")
    receipt = _read_json(prepare(args.root, stamp, zip_dir=args.zip_dir, workers=args.workers))
    print(json.dumps({k: receipt[k] for k in ("as_of", "first_report", "last_report")}))


if __name__ == "__main__":
    main()
