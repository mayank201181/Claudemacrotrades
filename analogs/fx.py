"""Direct spot FX. Only complete, observed 17:00 New York rolls enter the atlas."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import gzip
import json
from pathlib import Path
from urllib.error import HTTPError

import numpy as np
import pandas as pd

from hybrid import duka_guard, transport
from technicals import data, feeds


# Run both queues in desk order. Never silently drop a less liquid pair.
CORE = ("EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "USDCNH", "USDKRW", "EURGBP", "AUDJPY")
PAIRS = CORE + tuple(sorted(s for s, (group, _) in feeds.assets().items()
                            if group.startswith("FX ") and len(s) == 6 and s not in CORE))
REFUSED = {401, 403, 429, 451}


def expected_dates(now: pd.Timestamp) -> str:
    """Latest completed weekday roll. No market requests or holiday assumptions."""
    return data.clock("EURUSD", pd.Timestamp(now))[0].date().isoformat()


def _stop_on_refusal(seconds, error):
    if isinstance(error, HTTPError) and error.code in REFUSED:
        raise error


def _download(root, now, yahoo):
    """One queue per host, sharing the desk scheduler. A refusal stops that queue."""
    errors = {}
    for i, pair in enumerate(PAIRS):
        mode = "refresh" if (root / "bars" / f"{pair}.csv").exists() else "backfill"
        try:
            with transport.SHARED.on_backoff(_stop_on_refusal):
                if yahoo:
                    feeds.fetch_yahoo(pair, root, now, mode, hourly=True)
                else:
                    feeds.fetch_duka(pair, root, now, mode)
        except HTTPError as exc:
            if exc.code in REFUSED:
                errors.update(dict.fromkeys(PAIRS[i:], "source_blocked"))
                break
            errors[pair] = f"HTTP {exc.code}"
        except (OSError, EOFError, RuntimeError, ValueError, KeyError, TypeError, IndexError, OverflowError) as exc:
            errors[pair] = type(exc).__name__
    return errors


def _native(root, pair):
    # Apply the desk quote guard chronologically across page boundaries too.
    rows = []
    for path in sorted((root / "raw" / "duka" / pair).glob("*.json.gz")):
        payload = gzip.decompress(path.read_bytes()).strip()
        if not (payload.startswith(b"a45(") and payload.endswith(b");")):
            raise ValueError("Invalid hourly BID response")
        rows.extend(json.loads(payload[4:-2]) or [])
    with duka_guard.capture():
        checked = duka_guard.chart(pair, rows, placeholders=True)
    frame = pd.DataFrame(checked, columns=["stamp", *feeds.OHLC, "volume"])
    if frame.empty:
        return pd.DataFrame(columns=feeds.OHLC, index=pd.DatetimeIndex([], tz="UTC"), dtype=float)
    frame.index = pd.to_datetime(frame.pop("stamp"), unit="ms", utc=True)
    # A revised inactive hour invalidates the old quote at that timestamp.
    keep = ~frame.index.duplicated(keep="last") & frame.volume.gt(0)
    return frame.loc[keep, feeds.OHLC].sort_index()


def _yahoo(root, pair):
    for path in (root / "raw" / "yahoo_hour" / pair).glob("*.gz"):
        # A cached forming hour must never mature during a later replay.
        if int(path.with_suffix("").with_suffix(".fetched").read_text().strip()) <= 0:
            raise ValueError("Invalid hourly capture time")
        meta = json.loads(gzip.decompress(path.read_bytes()))["chart"]["result"][0]["meta"]
        if meta["instrumentType"] != "CURRENCY" or meta["dataGranularity"] not in ("60m", "1h"):
            raise ValueError("Expected hourly currency bars")
    return feeds.yahoo_frame(pair, root, hourly=True, carry_quiet=False)[0]


def _load(root, pair, now, expected, failures):
    hourly, daily = [], []
    names = ("Dukascopy BID", "Yahoo")
    for i, read in enumerate((_native, _yahoo)):
        try:
            h = read(root, pair)
            h = h.loc[h.index + pd.Timedelta(hours=1) <= now]
            if i:
                h = h.loc[now - pd.Timedelta(days=730):]
            h = h.loc[np.isfinite(h).all(axis=1) & (h.index == h.index.floor("h"))]
            log = []
            bars = data.ny_daily(h, pair, now, log)
            close = data.clean(bars.loc[:expected], pair, log, fx=True).close
        except (OSError, EOFError, KeyError, TypeError, ValueError, IndexError, OverflowError) as exc:
            failures[i].setdefault(pair, type(exc).__name__)
            h = pd.DataFrame({"close": pd.Series(dtype=float, index=pd.DatetimeIndex([], tz="UTC"))})
            close = pd.Series(dtype=float, index=pd.DatetimeIndex([], name="date"))
        hourly.append(h.close)
        daily.append(close)
    native, backup = daily
    # Guard wrong-instrument charts before selecting either complete tape.
    joint = pd.concat(hourly, axis=1, join="inner").dropna()
    if len(joint) >= 20 and (joint.iloc[:, 0]/joint.iloc[:, 1]-1).abs().median() > .01:
        native = native.iloc[:0]
        failures[0][pair] = "instrument mismatch"
    source, series = names[0], native
    stale = native.empty or native.index[-1] < expected - pd.Timedelta(days=7)
    if stale and not backup.empty and (native.empty or backup.index[-1] > native.index[-1]):
        source, series = names[1], backup
        # Preserve an older independent segment only across a mandatory break.
        if not native.empty and (backup.index[0] - native.index[-1]).days > 14:
            source = f"{names[0]} through {native.index[-1].date()}, then {names[1]}"
            series = pd.concat([native, backup])
    label = f"{source} hourly · 17:00 New York"
    if any(name in source and pair in err for name, err in zip(names, failures)):
        label += " · incomplete source refresh"
    info = dict(name=pair[:3] + "/" + pair[3:], group="FX", unit="%", calendar="FX",
                expected=expected.date().isoformat(), series=series.astype(float).rename(pair),
                source=label)
    if series.empty:
        info["source"] = "Dukascopy BID and Yahoo hourly · 17:00 New York"
        reason = ", ".join(f"{name} {err[pair]}" for name, err in zip(names, failures) if pair in err)
        info["issue"] = "No complete direct 24-hour roll" + (f" ({reason})" if reason else "")
    return info


def collect(cache: Path, now: pd.Timestamp, *, offline=False) -> dict[str, dict]:
    """Load all direct pairs into memory. The raw cache is private and never published."""
    now = pd.Timestamp(now).tz_convert("UTC")
    expected = pd.Timestamp(expected_dates(now))
    root = Path(cache) / "fx"
    failures = [{}, {}]
    if not offline:
        with ThreadPoolExecutor(max_workers=2) as pool:
            failures = list(pool.map(lambda yahoo: _download(root, now, yahoo), (False, True)))
    result = {}
    for pair in PAIRS:
        row = _load(root, pair, now, expected, failures)
        result[pair] = row
        if not offline and not row["series"].empty and all(pair not in e for e in failures):
            # Technicals uses this date marker to size the next incremental request.
            marker = pd.DataFrame({"date": [row["series"].index[-1]]})
            data.atomic_csv(marker, root / "bars" / f"{pair}.csv")
    return result
