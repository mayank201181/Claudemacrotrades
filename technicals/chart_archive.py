"""Prepare native A51 chart history outside Git and upload it to the private chart ingest route."""
import argparse
import bisect
import csv
import gzip
import hashlib
import json
import math
import os
import re
import tempfile
import threading
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen

import pandas as pd

from . import feeds
from .audit import audit_output
from .chart_studies import build_chart_studies, validate_published_frame
from .indicator_retention import spec_hash
from .publish import load_frames
from .yield_feed import BONDS

HORIZONS = {"1M": 1, "3M": 3, "6M": 6, "1Y": 12, "2Y": 24, "5Y": 60, "10Y": 120, "20Y": 240}
INGEST = "https://macro-desk-lake.vercel.app/api/technicals/chart-ingest"
AUDIENCE = "macro-desk:a52-charts:write"


def json_bytes(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def private_dir(path):
    path = path.resolve()
    markers = [parent / ".git" for parent in (path, *path.parents)]
    if any(marker.is_file() or (marker / "HEAD").is_file() for marker in markers):
        raise ValueError("Chart history must be written outside Git")
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    return path


def atomic_bytes(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        try:
            f.write(data)
            f.close()
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def native_rows(frame):
    if frame is None:
        return []
    rows = []
    for stamp, o, h, l, c in frame[["open", "high", "low", "close"]].itertuples(name=None):
        if not math.isfinite(c):
            raise ValueError("A native chart observation has no close")
        values = [float(v) if math.isfinite(v) else None for v in (o, h, l)]
        rows.append([stamp.date().isoformat(), *values, float(c)])
    return rows


def window_dates(rows):
    if not rows:
        return {}
    dates = [r[0] for r in rows]
    end = pd.Timestamp(dates[-1])
    windows = {}
    for horizon, months in HORIZONS.items():
        start = (end - pd.DateOffset(months=months)).date().isoformat()
        if dates[0] <= start:
            i = bisect.bisect_left(dates, start)
            windows[horizon] = [i, dates[i]]
    return windows or {"ALL": [0, dates[0]]}


def print_sessions(directory, symbol, bars, last_week):
    """Join private print statistics to the exact close-only A51 history.

    The first execution and the late-day median can both lie outside P10/P90.
    An absent A51 weekly close also stays blank, even if earlier days had prints.
    """
    path = directory / "sdr-chart" / (symbol + ".csv")
    if not bars["D"]:
        return {"D": [], "W": []}
    daily = pd.read_csv(path, parse_dates=["date"], index_col="date", float_precision="round_trip")
    columns = ["open", "high", "low", "close"]
    if (list(daily.columns) != [*columns, "prints"] or daily.index.has_duplicates or
            not daily.index.is_monotonic_increasing or daily.index.hasnans or
            not daily["prints"].map(lambda n: math.isfinite(n) and n >= 0 and n == int(n)).all()):
        raise ValueError(f"{symbol}: invalid private SDR session table")
    valid = daily["close"].notna()
    if ((daily.loc[valid, "prints"] < 3).any() or not daily.loc[valid, columns].map(math.isfinite).all().all()
            or not daily.loc[~valid, columns].isna().all().all()
            or (daily.loc[valid, "low"] > daily.loc[valid, "high"]).any()):
        raise ValueError(f"{symbol}: invalid counts, percentiles or gap")
    observed = daily[valid]
    if (observed.index.strftime("%Y-%m-%d").tolist() != [bar[0] for bar in bars["D"]]
            or any(not math.isclose(a, b[4], rel_tol=0, abs_tol=1e-9)
                   for a, b in zip(observed.close, bars["D"]))):
        raise ValueError(f"{symbol}: private trade medians differ from A51")
    if observed.empty:
        return {"D": [], "W": []}
    daily = daily.loc[observed.index[0]:]
    def rows(frame):
        return [[stamp.date().isoformat(), *(float(v) if pd.notna(v) else None for v in values[:4]), int(values[4])]
                for stamp, *values in frame[[*columns, "prints"]].itertuples(name=None)]
    # Aggregate only the threshold-qualified sessions represented by the weekly
    # envelope. A weekly count is the sum of prints in those plotted sessions.
    weekly = daily[columns].resample("W-FRI").agg(dict(open="first", high="max", low="min", close="last"))
    weekly["prints"] = daily["prints"].where(daily.close.notna(), 0).resample("W-FRI").sum()
    weekly = weekly.loc[:last_week] if last_week else weekly.iloc[:0]
    native = {bar[0]: bar[4] for bar in bars["W"]}
    actual = set(weekly.index.strftime("%Y-%m-%d"))
    if not set(native) <= actual:
        raise ValueError(f"{symbol}: missing weekly SDR sessions")
    for stamp, close in native.items():
        if not math.isclose(weekly.at[pd.Timestamp(stamp), "close"], close, rel_tol=0, abs_tol=1e-9):
            raise ValueError(f"{symbol}: private weekly close differs from A51")
    weekly.loc[~weekly.index.isin(pd.to_datetime(list(native))), columns] = float("nan")
    return {"D": rows(daily), "W": rows(weekly)}


def print_windows(native, sessions):
    """Anchor horizon ends to the last evaluated day, including a trailing gap."""
    if not native:
        return {}
    dates = [row[0] for row in native]
    visible = [row for row in sessions if row[0] >= dates[0]]
    return {key: [bisect.bisect_left(dates, start), start]
            for key, (_, start) in window_dates(visible).items()}


def retained_fingerprint(public, meta):
    card = json.loads((public / "indicator-assets" / (meta["id"] + ".json")).read_bytes())
    key = [spec_hash(meta["id"]), meta["id"], meta["barType"], meta["daily"], meta["weekly"], meta["weeklySession"], card["rows"]]
    return digest(json_bytes(key))


def restore_native(path, fingerprint):
    try:
        record = json.loads(gzip.decompress(path.read_bytes()))
        bars = record["bars"]
        if (isinstance(bars, dict) and set(bars) == {"D", "W"}
                and all(isinstance(bars[f], list) for f in ("D", "W"))
                and record["proof"] == fingerprint and record["sha256"] == digest(json_bytes(bars))):
            return bars
    except (OSError, ValueError, KeyError, TypeError, EOFError, zlib.error):
        pass
    return {"D": [], "W": []}


def make_shard(root, public, row, meta):
    symbol = meta["id"]
    frames = load_frames(root, row)
    bars = {f: native_rows(frames[f]) for f in ("D", "W")}
    proof = retained_fingerprint(public, meta) if symbol in BONDS else None
    retention = root / "chart-rate-history" / (symbol + ".json.gz")
    if meta.get("retained"):
        # A retained A51 card can outlive the native feed. Only a matching preserved release can supply it.
        bars = restore_native(retention, proof)
    status = {"D": meta["status"], "W": meta["weeklyStatus"]}
    for f, end in [("D", meta["daily"]), ("W", meta["weekly"])]:
        rows = bars[f]
        if not rows:
            if end and not meta.get("retained"):
                raise ValueError(f"{symbol} {f}: native history unexpectedly missing")
            status[f] = "unavailable"
            continue
        if rows[-1][0] != end:
            raise ValueError(f"{symbol} {f}: chart and indicator session do not match")
        if any(b[0] <= a[0] for a, b in zip(rows, rows[1:])):
            raise ValueError(f"{symbol} {f}: unordered native observations")
        if f == "W" and any(date.fromisoformat(r[0]).weekday() != 4 for r in rows):
            raise ValueError(f"{symbol}: invalid weekly date")
    if proof and not meta.get("retained") and meta["barType"] == "ohlc" and bars["D"]:
        private_dir(retention.parent)
        record = {"proof": proof, "bars": bars, "sha256": digest(json_bytes(bars))}
        atomic_bytes(retention, gzip.compress(json_bytes(record), mtime=0))
    starts = {f: window_dates(rows) for f, rows in bars.items()}
    extra = {}
    if symbol in BONDS:
        from .sovereign_tail import source_changes
        changes = source_changes(root, symbol, bars, retained=meta.get("retained", False))
        if changes:
            extra["yieldSources"] = changes
    if row.get("instrument_type") == "sdr_print_median":
        sessions = print_sessions(root, symbol, bars, row["last_week"])
        starts = {f: print_windows(bars[f], sessions[f]) for f in bars}
        extra["printSessions"] = sessions
    return {**extra, "schema": 1, "asset": symbol, "name": meta["name"], "barType": meta["barType"],
            "unit": row["unit"], "status": status, "available": {f: list(w) for f, w in starts.items()},
            "starts": starts, "bars": bars}


def write_study_parts(directory, shard, row, cards):
    """Partition by study, after computing full history on the exact archived bars.

    A signed-in chart reads just the immutable group containing its selected
    study. Keep each group comfortably inside the existing ingest size limit.
    """
    parts = set()
    checked = 0
    shard["studyParts"] = {"D": {}, "W": {}}
    for timeframe, bars in shard["bars"].items():
        frame = pd.DataFrame(bars, columns=("date", "open", "high", "low", "close")).set_index("date").astype(float)
        frame.index = pd.to_datetime(frame.index)
        asset = shard["asset"]
        frame.attrs.update(asset=asset, asset_class="ETF" if asset == "TLT" else row["asset_class"])
        tapes = build_chart_studies(frame, timeframe)
        checked += validate_published_frame(tapes, cards, timeframe, asset)
        group = {}
        size = 0

        def flush():
            if not group:
                return
            content = json_bytes({"asset": asset, "frame": timeframe, "studies": group})
            compressed = gzip.compress(content, compresslevel=6, mtime=0)
            if len(content) > 3_000_000 or len(compressed) > 1_500_000:
                raise ValueError(f"{asset} {timeframe}: study group exceeds ingest limit")
            fingerprint = digest(compressed)
            atomic_bytes(directory / (fingerprint + ".gz"), compressed)
            parts.add(fingerprint)
            for study in group:
                shard["studyParts"][timeframe][study] = fingerprint

        for study, tape in sorted(tapes.items()):
            study_size = len(json_bytes(tape))
            if size + study_size > 1_300_000:
                flush()
                group, size = {}, 0
            group[study] = tape
            size += study_size
        flush()
    return sorted(parts), checked


def metadata(public):
    index = json.loads((public / "indicators.json").read_bytes())
    if index.get("schema") != 1 or not re.fullmatch(r"[a-f0-9]{20}", index.get("build_id", "")) or not index.get("snapshot_utc"):
        raise ValueError("Invalid indicator release")
    return index, index["build_id"]


def prepare(root, public, output):
    started = time.monotonic()
    root, public, output = root.resolve(), public.resolve(), output.resolve()
    if any(a.is_relative_to(b) or b.is_relative_to(a) for a, b in [(root, public), (public, output)]):
        raise ValueError("Keep the chart archive and all private inputs outside the public release")
    audit_output(public)
    private_dir(root)
    private_dir(output)
    index, build = metadata(public)
    with (root / "coverage.csv").open(newline="") as f:
        source_rows = list(csv.DictReader(f))
    sources = {r["asset"]: r for r in source_rows}
    assets = {a["id"]: a for a in index["assets"]}
    universe = set(feeds.assets())
    if (len(source_rows) != len(universe) or len(index["assets"]) != len(universe)
            or set(sources) != universe or set(assets) != universe):
        raise ValueError("Chart release must match the full Technicals asset universe")
    manifest = {"build": build, "snapshot": index["snapshot_utc"], "assets": {}, "parts": {}}
    with tempfile.TemporaryDirectory(dir=output) as scratch:
        stage = Path(scratch) / build
        stage.mkdir(mode=0o700)
        (stage / "parts").mkdir()
        bytes_total = 0
        cells_checked = 0
        for symbol, meta in sorted(assets.items()):
            shard = make_shard(root, public, sources[symbol], meta)
            cards = json.loads((public / "indicator-assets" / (symbol + ".json")).read_bytes())["rows"]
            manifest["parts"][symbol], checked = write_study_parts(stage / "parts", shard, sources[symbol], cards)
            cells_checked += checked
            body = gzip.compress(json_bytes(shard), compresslevel=6, mtime=0)
            atomic_bytes(stage / (symbol + ".json.gz"), body)
            manifest["assets"][symbol] = digest(body)
            bytes_total += len(body)
        bytes_total += sum(p.stat().st_size for p in (stage / "parts").iterdir())
        encoded = json_bytes(manifest)
        atomic_bytes(stage / "manifest.json", encoded)
        destination = output / build
        try:
            stage.rename(destination)
        except OSError:
            if not destination.is_dir() or (destination / "manifest.json").read_bytes() != encoded:
                raise
            files = [(Path(s + ".json.gz"), h) for s, h in manifest["assets"].items()]
            files.extend((Path("parts") / (h + ".gz"), h) for group in manifest["parts"].values() for h in group)
            for relative, expected in files:
                path = destination / relative
                if not path.is_file() or digest(path.read_bytes()) != expected:
                    os.replace(stage / relative, path)
    return {"build": build, "assets": len(assets), "archive_bytes": bytes_total, "matched_published_cells": cells_checked,
            "export_seconds": round(time.monotonic() - started, 3)}


def oidc_token():
    parts = urlsplit(os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"])
    query = dict(parse_qsl(parts.query))
    query["audience"] = AUDIENCE
    url = urlunsplit(parts._replace(query=urlencode(query)))
    request = Request(url, headers={"Authorization": "Bearer " + os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]})
    with urlopen(request, timeout=25) as response:
        return json.load(response)["value"]


def send(params, token, body, content_type):
    url = INGEST + "?" + urlencode(params)
    headers = {"Authorization": "Bearer " + token, "Content-Type": content_type}
    if "sha256" in params:
        headers["X-Content-SHA256"] = params["sha256"]
    for attempt in range(3):
        try:
            with urlopen(Request(url, method="POST", headers=headers, data=body), timeout=35) as response:
                if 200 <= response.status < 300:
                    return
                raise RuntimeError(f"Chart ingest failed: HTTP {response.status}")
        except HTTPError as error:
            if error.code not in (408, 429, 500, 502, 503, 504) or attempt == 2:
                raise RuntimeError(f"Chart ingest failed: HTTP {error.code}") from None
        except (TimeoutError, URLError):
            if attempt == 2:
                raise RuntimeError("Chart ingest connection failed") from None
        time.sleep(2 ** attempt)


def upload(public, output):
    started = time.monotonic()
    index, build = metadata(public)
    release = output / build
    manifest = json.loads((release / "manifest.json").read_bytes())
    hashes = manifest["assets"]
    if (manifest["build"] != build or manifest["snapshot"] != index["snapshot_utc"] or
            len(hashes) != len(index["assets"]) or set(hashes) != {a["id"] for a in index["assets"]}
            or set(hashes) != set(feeds.assets())):
        raise ValueError("Refusing an incomplete or mismatched chart generation")
    parts = manifest.get("parts")
    if parts is not None and (set(parts) != set(hashes) or not all(
            isinstance(group, list) and group and len(group) == len(set(group)) and
            all(re.fullmatch(r"[a-f0-9]{64}", h) for h in group) for group in parts.values())):
        raise ValueError("Invalid private study manifest")
    lock = threading.Lock()
    token, issued = None, 0

    def current_token():
        nonlocal token, issued
        with lock:
            if token is None or time.monotonic() - issued > 150:
                token, issued = oidc_token(), time.monotonic()
            return token

    params = {"build": build, "snapshot": manifest["snapshot"]}
    def stage(symbol):
        for fingerprint in (parts or {}).get(symbol, []):
            data = (release / "parts" / (fingerprint + ".gz")).read_bytes()
            if digest(data) != fingerprint:
                raise ValueError(f"Study object failed integrity check for {symbol}")
            send(dict(params, op="stage-study", asset=symbol, sha256=fingerprint), current_token(), data, "application/gzip")
        data = (release / (symbol + ".json.gz")).read_bytes()
        if digest(data) != hashes[symbol]:
            raise ValueError(f"Chart object failed integrity check for {symbol}")
        send(dict(params, op="stage", asset=symbol, sha256=hashes[symbol]), current_token(), data, "application/gzip")
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(stage, sorted(hashes)))
    activation = {"assets": hashes}
    if parts is not None:
        activation["parts"] = parts
    send(dict(params, op="activate"), oidc_token(), json_bytes(activation), "application/json")
    return {"build": build, "assets": len(hashes), "upload_seconds": round(time.monotonic() - started, 3)}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("command", choices=("prepare", "upload"))
    cli.add_argument("--root", type=Path)
    cli.add_argument("--public", required=True, type=Path)
    cli.add_argument("--out", required=True, type=Path)
    args = cli.parse_args()
    if args.command == "prepare" and not args.root:
        cli.error("--root is required for prepare")
    result = prepare(args.root, args.public, args.out) if args.command == "prepare" else upload(args.public, args.out)
    print(json.dumps(result, sort_keys=True))
