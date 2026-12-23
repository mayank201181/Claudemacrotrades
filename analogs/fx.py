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
BACKUP_SPAN = pd.Timedelta(days=730)
SOURCE_TOLERANCE = .01


def expected_dates(now: pd.Timestamp) -> str:
    """Latest completed weekday roll. No market requests or holiday assumptions."""
    return data.clock("EURUSD", pd.Timestamp(now))[0].date().isoformat()


def _stop_on_refusal(seconds, error):
    if isinstance(error, HTTPError) and error.code in REFUSED:
        raise error


def _download(root, now, yahoo, pairs=PAIRS):
    """One queue per host, sharing the desk scheduler. A refusal stops that queue."""
    errors = {}
    for i, pair in enumerate(pairs):
        mode = "refresh" if (root / "bars" / f"{pair}.csv").exists() else "backfill"
        try:
            with transport.SHARED.on_backoff(_stop_on_refusal):
                if yahoo:
                    feeds.fetch_yahoo(pair, root, now, mode, hourly=True)
                else:
                    feeds.fetch_duka(pair, root, now, mode)
        except HTTPError as exc:
            if exc.code in REFUSED:
                errors.update(dict.fromkeys(pairs[i:], "source_blocked"))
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


def _check_depth(pair, dates, previous):
    """Protect the previous native interval before any backup can hide a regression."""
    if not previous or not previous.get("n"):
        return
    if "native_last" in previous:
        last = pd.Timestamp(previous["native_last"])
        count = previous["native_n"]
    elif previous["source"].startswith("Dukascopy BID through "):
        # Legacy mixed editions recorded the cut but only a combined count.
        # Bound the Yahoo share by its maximum possible number of weekdays.
        last = pd.Timestamp(previous["source"].split("through ")[1].split(",")[0])
        end = pd.Timestamp(previous["last"])
        capacity = len(pd.bdate_range(max(last, end-BACKUP_SPAN), end, inclusive="right"))
        count = max(1, previous["n"] - capacity)
    elif previous["source"].startswith("Yahoo hourly"):
        return  # historically backup-only
    else:
        last = pd.Timestamp(previous["last"])
        count = previous["n"]
    first = pd.Timestamp(previous["first"])
    if first not in dates or last not in dates or ((dates >= first) & (dates <= last)).sum() < count:
        raise ValueError(f"{pair} native FX history shorter than previous edition through {last.date()}")


def _load(root, pair, now, expected, failures, *, previous=None):
    hourly, daily = [], []
    names = ("Dukascopy BID", "Yahoo")
    for i, read in enumerate((_native, _yahoo)):
        try:
            h = read(root, pair)
            h = h.loc[h.index + pd.Timedelta(hours=1) <= now]
            if i:
                h = h.loc[now - BACKUP_SPAN:]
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
    # Guard wrong-instrument charts before admitting any backup.
    joint = pd.concat(hourly, axis=1, join="inner").dropna()
    if len(joint) >= 20 and (joint.iloc[:, 0]/joint.iloc[:, 1]-1).abs().median() > SOURCE_TOLERANCE:
        native = native.iloc[:0]
        failures[0][pair] = "instrument mismatch"
    _check_depth(pair, native.index, previous)
    source, series = names[0], native
    withheld = False
    if native.empty:
        source, series = names[1], backup
    elif native.index[-1] < expected - pd.Timedelta(days=7):
        last = native.index[-1]
        tail = backup.loc[backup.index > last]
        if not tail.empty:
            # A return can cross the cut only if both observed the same NY
            # roll and agree there. Gaps >14 days already break all paths.
            separate = (tail.index[0] - last).days > 14
            if separate or (last in backup.index and abs(native.at[last]/backup.at[last]-1) <= SOURCE_TOLERANCE):
                source = f"{names[0]} through {last.date()}, then {names[1]}"
                series = pd.concat([native, tail])
            else:
                withheld = True
    label = f"{source} hourly · 17:00 New York"
    if withheld:
        label += " · unverified backup withheld"
    if any(name in source and pair in err for name, err in zip(names, failures)):
        label += " · incomplete source refresh"
    info = dict(name=pair[:3] + "/" + pair[3:], group="FX", unit="%", calendar="FX",
                expected=expected.date().isoformat(), series=series.astype(float).rename(pair),
                source=label)
    if not native.empty:
        info.update(native_n=len(native), native_last=native.index[-1].date().isoformat())
    if series.empty:
        info["source"] = "Dukascopy BID and Yahoo hourly · 17:00 New York"
        reason = ", ".join(f"{name} {err[pair]}" for name, err in zip(names, failures) if pair in err)
        info["issue"] = "No complete direct 24-hour roll" + (f" ({reason})" if reason else "")
    return info


def collect(cache: Path, now: pd.Timestamp, *, offline=False, previous=None, skip=()) -> dict[str, dict]:
    """Load direct pairs into memory. The raw cache is private and never published.

    `skip` names pairs that another adapter supplies, so they cost no requests here.
    """
    pairs = tuple(p for p in PAIRS if p not in skip)
    now = pd.Timestamp(now).tz_convert("UTC")
    expected = pd.Timestamp(expected_dates(now))
    prior = {row["symbol"]: row for row in previous["universe"]} if previous is not None else {}
    root = Path(cache) / "fx"
    failures = [{}, {}]
    if not offline:
        with ThreadPoolExecutor(max_workers=2) as pool:
            failures = list(pool.map(lambda yahoo: _download(root, now, yahoo, pairs), (False, True)))
    result = {}
    for pair in pairs:
        row = _load(root, pair, now, expected, failures, previous=prior.get(pair))
        result[pair] = row
        if not offline and "native_last" in row and all(pair not in e for e in failures):
            # The next incremental request must repair the native outage,
            # even if a later backup close was available this time.
            marker = pd.DataFrame({"date": [row["native_last"]]})
            data.atomic_csv(marker, root / "bars" / f"{pair}.csv")
    return result
