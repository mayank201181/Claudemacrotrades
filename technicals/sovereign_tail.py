"""Extend the private sovereign state panel with observed, source-labelled closes.

A native session always supersedes a fallback. A close-only row contains no
open, high or low, so the existing weekly and indicator kernels can withhold
studies that need an observed range.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from hybrid import official_yields

from . import data
from .yield_feed import BONDS

NATIVE = "Investing.com benchmark"
# Official end-of-day curve observations qualify as source-labelled, close-only
# substitutes. The Bundesbank noon-reference quotations remain excluded.
FALLBACK = BONDS.keys() & official_yields.SUPPORTED


def _read_panel(path):
    frame = pd.read_csv(
        path, parse_dates=["date"], index_col="date", float_precision="round_trip"
    )
    if frame.index.has_duplicates or not frame.index.is_monotonic_increasing:
        raise ValueError("Unordered private sovereign history")
    if "source" not in frame:
        frame["source"] = NATIVE
    return frame[[*data.OHLC, "source"]]


def _retained(root, symbol, now):
    # Some old vaults contain the last audited cards and their matching native
    # chart, with no original vendor CSV. Verify both before extending history.
    from . import chart_archive, indicator_retention

    record = indicator_retention.read_record(
        root / "indicator-history" / f"{symbol}.json", symbol
    )
    if (
        not record
        or pd.to_datetime(record["snapshot_utc"] or record["as_of"], utc=True) > now
    ):
        return None
    meta = record["meta"]
    key = [
        indicator_retention.spec_hash(symbol),
        symbol,
        meta["barType"],
        meta["daily"],
        meta["weekly"],
        meta["weeklySession"],
        record["rows"],
    ]
    proof = chart_archive.digest(chart_archive.json_bytes(key))
    tape = chart_archive.restore_native(
        root / "chart-rate-history" / f"{symbol}.json.gz", proof
    )["D"]
    if not tape or tape[-1][0] != meta["daily"]:
        return None
    frame = pd.DataFrame(tape, columns=["date", *data.OHLC]).set_index("date")
    frame.index = pd.to_datetime(frame.index)
    frame["source"] = NATIVE
    return frame


def _observed(root, symbol, start, end, now):
    if symbol.startswith("US"):
        from .fixing_feed import treasury_leg
        return treasury_leg(symbol, root, now, start, end)
    return official_yields.observed(symbol, start, end)


def _extend(row, root, now):
    symbol = row["asset"]
    target, week = data.clock(symbol, now)
    panel_path = root / "states" / f"{symbol}.csv"
    if symbol not in FALLBACK:
        return row
    native_path = root / "bars" / f"{symbol}.csv"
    pieces = []
    if panel_path.is_file():
        pieces.append(_read_panel(panel_path).loc[:target])
    if native_path.is_file():
        pieces.append(_read_panel(native_path).loc[:target])
    if not pieces:
        old = _retained(root, symbol, now)
        if old is not None:
            pieces.append(old.loc[:target])
    panel = (
        pd.concat(pieces) if pieces else pd.DataFrame(columns=[*data.OHLC, "source"])
    )
    panel = panel[~panel.index.duplicated(keep="last")].sort_index()
    # Do not query the secondary feed or touch the original records during a
    # healthy primary run, unless removing an old provisional tail.
    if not panel_path.exists() and row["status"] == "fresh":
        return row
    if panel.empty or panel.index[-1] < target or panel.iloc[-1]["source"] != NATIVE:
        end = target.date()
        last_native = panel.index[panel["source"] == NATIVE]
        if len(last_native):
            start = last_native.max().date() + timedelta(days=1)
        elif panel.empty:
            start = date(max(2000, end.year - 5), 1, 1)
        else:
            start = max(end - timedelta(days=21), panel.index[0].date())
        try:
            observations, meta = _observed(root, symbol, start, end, now)
            fallback = (
                pd.Series(observations, dtype=float, name="close").dropna().mul(100)
            )
            fallback.index = pd.to_datetime(fallback.index)
            fallback = fallback.loc[
                (fallback.index >= pd.Timestamp(start)) & (fallback.index <= target)
            ]
            fallback = fallback[np.isfinite(fallback)]
            if not fallback.empty:
                addition = fallback.to_frame().reindex(columns=data.OHLC)
                dated_sources = meta.get("observation_sources", {})
                default_source = meta.get("default_source", meta["provider"])
                addition["source"] = [dated_sources.get(d.date().isoformat(), default_source)
                                      for d in addition.index]
                panel = pd.concat(
                    [panel.drop(index=addition.index, errors="ignore"), addition]
                ).sort_index()
        except (KeyError, OSError, RuntimeError, TypeError, ValueError) as exc:
            row["reason"] = (
                row.get("reason", "")
                + f"; secondary yield source unavailable ({type(exc).__name__})"
            ).strip("; ")
    if panel.empty:
        return row
    if not panel_path.exists() and (panel["source"] == NATIVE).all():
        # When no secondary observation actually arrived, leave the primary's
        # status/proof untouched, including the existing audited retention path.
        return row
    panel.index.name = "date"
    data.atomic_csv(panel, panel_path, index=True)
    first, last = (
        stamp.date().isoformat() for stamp in [panel.index[0], panel.index[-1]]
    )
    row.update(
        first=first,
        last=last,
        rows=len(panel),
        state_first=first,
        state_last=last,
        state_rows=len(panel),
        source=panel.iloc[-1]["source"],
        status="fresh" if panel.index[-1] == target else "stale",
        bar_type="ohlc"
        if panel.iloc[-1][["open", "high", "low"]].notna().all()
        else "close-only",
        last_week=week.date().isoformat(),
    )
    return row


def complete(coverage, root, now):
    root = Path(root)
    bonds = [row for row in coverage if row["asset"] in BONDS]
    if bonds:
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda row: _extend(row, root, now), bonds))
        data.atomic_csv(pd.DataFrame(coverage), root / "coverage.csv")
    return coverage


def verify_par_spreads(coverage, root):
    """Verify comparable private leg and spread closes before publishing. Return dates only."""
    from .fixing_feed import SLOPES

    rows = {row["asset"]: row for row in coverage}
    closes = {}
    verified = {}

    def close(symbol, session):
        if symbol not in closes:
            path = Path(root) / "states" / f"{symbol}.csv"
            last = pd.read_csv(path, usecols=["date", "close"], float_precision="round_trip").iloc[-1]
            if last["date"] != session:
                raise ValueError(f"{symbol}: private Treasury date disagrees with coverage")
            closes[symbol] = float(last["close"])
        return closes[symbol]

    for spread, (long, short) in SLOPES.items():
        mark = rows.get(spread, {})
        session = mark.get("state_last") or mark.get("last")
        if not session or any(rows.get(leg, {}).get("source") != official_yields.TREASURY_PROVIDER
                              for leg in (long, short)):
            continue
        if any((rows[leg].get("state_last") or rows[leg].get("last")) != session
               for leg in (long, short)):
            continue
        error = abs(close(spread, session) - (close(long, session) - close(short, session)))
        if not error <= 1e-8:
            raise ValueError(f"{spread}: same-date Treasury par legs disagree with the curve spread")
        verified[spread] = session
    return {"count": len(verified), "dates": verified}


def source_changes(root, asset, bars, *, retained=False):
    """Compress the private source of each close into ordered effective dates."""
    file = root / "states" / f"{asset}.csv"
    if retained or not file.is_file():
        # All original and historically retained sovereign rows use Investing.
        return {frame: [[rows[0][0], NATIVE]] for frame, rows in bars.items() if rows}
    panel = _read_panel(file)
    result = {}
    for frame in ("D", "W"):
        dates = pd.DatetimeIndex([r[0] for r in bars[frame]])
        dated = panel["source"].reindex(dates, method=None if frame == "D" else "ffill")
        if dated.isna().any():
            raise ValueError("Missing source date for a sovereign chart")
        changes = [
            [day.date().isoformat(), provider]
            for day, provider in dated[dated.ne(dated.shift())].items()
        ]
        result[frame] = changes
    return result
