"""Investing.com benchmark government yield OHLC in basis points, keyed by local session.

IDs resolved from the investpy instrument directory. Provider response dates label
sessions and are never treated as timestamps of an intraday print. Only direct
benchmark time series are eligible. Synthetic curve highs/lows require synchronized
ticks and cannot be reconstructed by subtracting extrema of separate benchmarks.
"""
from __future__ import annotations

import gzip
import json
import os
from datetime import date, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
from urllib.parse import urlencode

from hybrid.transport import get_bytes

# Symbol, verified provider instrument ID, timezone and conservative session close.
BONDS = {
    "US2Y": (23701, "America/New_York", 17),
    "US5Y": (23703, "America/New_York", 17),
    "US10Y": (23705, "America/New_York", 17),
    "US30Y": (23706, "America/New_York", 17),
    "DE2Y": (23685, "Europe/Berlin", 18),
    "DE10Y": (23693, "Europe/Berlin", 18),
    "JP10Y": (23901, "Asia/Tokyo", 18),
    "UK10Y": (23673, "Europe/London", 18),
    "AU10Y": (23878, "Australia/Sydney", 18),
}
FIELDS = {"open": "last_openRaw", "high": "last_maxRaw", "low": "last_minRaw", "close": "last_closeRaw"}


def _load_window(root, symbol, iid, first, last, mode, *, refresh=False):
    path = root / f"{symbol}_{first}_{last}.json.gz"
    if path.exists() and not refresh:
        with gzip.open(path, "rt") as stream:
            return json.load(stream)["data"] or []
    if mode == "replay":
        raise ValueError(f"Missing frozen Investing bond window {path.name}")
    url = f"https://api.investing.com/api/financialdata/historical/{iid}"
    params = {"start-date": str(first), "end-date": str(last), "time-frame": "Daily", "add-missing-rows": "false"}
    address = url + "?" + urlencode(params)
    body = get_bytes(address, timeout=25, headers={
        "Domain-Id": "www", "Origin": "https://www.investing.com",
        "Referer": "https://www.investing.com/", "User-Agent": "Mozilla/5.0",
    })
    payload = json.loads(body)
    observed = payload.get("data")
    if not isinstance(observed, list) and not (observed is None and isinstance(payload.get("summary"), dict)):
        raise ValueError(f"Missing Investing data for {symbol}, {first} to {last}")
    tmp = path.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_bytes(gzip.compress(body, mtime=0))
    os.replace(tmp, path)
    return payload["data"] or []


def get_bars(symbol, root: Path, now: pd.Timestamp, mode: str):
    iid, timezone, hour = BONDS[symbol]
    now = pd.Timestamp(now)
    if now.tzinfo is None:
        raise ValueError("A timezone-aware observation clock is required")
    local = now.tz_convert(ZoneInfo(timezone))
    last = local.date() - timedelta(days=int(local.hour < hour))
    directory = Path(root) / "raw" / "yields"
    directory.mkdir(parents=True, exist_ok=True)
    rows = []
    # Bounded windows avoid the API's truncation on multi-decade requests.
    # Committed years are replayed verbatim. Reuse latest saved partial year
    # before requesting the short trailing window on a warm daily refresh.
    segment_start = 2000
    if mode == "refresh" and not any(directory.glob(f"{symbol}_2000-01-01_*.json.gz")):
        segment_start = 2000 + 4 * ((last.year - 2000 - 4) // 4)
    for year in range(segment_start, last.year + 1, 4):
        first = date(year, 1, 1)
        end = min(last, date(year + 3, 12, 31))
        while first <= end:
            # A warm archive can contain a full historical segment or a chain
            # of partial segments. Use only responses ending on/before cutoff.
            present = [date.fromisoformat(p.name.split("_")[2][:10])
                       for p in directory.glob(f"{symbol}_{first}_*.json.gz")]
            eligible = [d for d in present if first <= d <= end]
            upto = max(eligible) if eligible else end
            rows.extend(_load_window(directory, symbol, iid, first, upto, mode))
            first = upto + timedelta(days=1)
    if mode in {"replay", "refresh"}:
        for revision in sorted((directory / "revisions").glob(f"{symbol}_*.json.gz")):
            if date.fromisoformat(revision.name.split("_")[2][:10]) <= last:
                with gzip.open(revision, "rt") as src:
                    rows.extend(json.load(src)["data"] or [])
    if mode == "refresh":
        # Updates can arrive after the close. Re-fetch corrections and releases
        # even if a same-service-date request previously had an empty response.
        revisions = directory / "revisions"
        revisions.mkdir(exist_ok=True)
        first = last - timedelta(days=18)
        rows.extend(_load_window(revisions, symbol, iid, first, last, mode, refresh=True))
    if not rows:
        raise ValueError(f"{symbol} has no Investing benchmark candles")
    data = pd.DataFrame(rows)
    result = pd.DataFrame({name: pd.to_numeric(data[col], errors="coerce") * 100 for name, col in FIELDS.items()})
    result.index = pd.to_datetime(data["rowDateTimestamp"], utc=True).dt.tz_localize(None).dt.normalize()
    result.index.name = "date"
    return result[~result.index.duplicated(keep="last")].sort_index(), f"Investing.com benchmark yield OHLC, id {iid}, bp"
