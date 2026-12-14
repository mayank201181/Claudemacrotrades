"""Public C01 spot FX, audited A49 hourly sessions with zero carried hours.

    python research/c01/fx.py --root <private>/fx --mode fetch
    python research/c01/fx.py --root <private>/fx --mode replay [--out <private>/fx_replay]

Copies of raw/, including receipt sidecars, suffice to rebuild. No network on replay.
"""
from __future__ import annotations

import argparse
import concurrent.futures as futures
import gzip
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from hybrid import duka_guard
from research.c01.fx_fetch import PAIRS, NOW, START, backfill
from technicals import data, feeds as f

OHLC = f.OHLC
LEDGER = Path(__file__).resolve().parents[2] / "technicals" / "coverage.csv"


def sources(root, output):
    records = []
    for path in sorted((root / "raw").rglob("*.meta")):
        record = json.loads(path.read_text())
        raw = (root / record["path"]).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == record["sha256"], path
        assert hashlib.sha256(gzip.decompress(raw)).hexdigest() == record["body_sha256"], path
        records.append(record)
    actual = set(p.relative_to(root).as_posix() for p in (root / "raw").rglob("*.gz"))
    if actual != {r["path"] for r in records}:
        raise ValueError("Missing or incorrect source receipt")
    if not records:
        raise ValueError("Empty hourly archive")
    data.atomic_csv(pd.DataFrame(records), output / "sources.csv")


def empty():
    return pd.DataFrame(columns=OHLC, index=pd.DatetimeIndex([], tz="UTC"), dtype=float)


def hourly_duka(root, s, log):
    """Run Hybrid checks over the entire chronological tape without rewriting raw bytes."""
    rows = []
    for file in sorted((root / "raw" / "duka" / s).glob("*.json.gz")):
        body = gzip.decompress(file.read_bytes()).strip()
        if not (body.startswith(b"a45(") and body.endswith(b");")):
            raise ValueError(f"Invalid Dukascopy envelope {s}")
        page = json.loads(body[4:-2]) or []
        if not isinstance(page, list):
            raise ValueError(f"Invalid Dukascopy page {s}")
        rows.extend(page)
    if not rows:
        return empty()
    with duka_guard.capture() as quarantine:
        checked = duka_guard.chart(s, rows, placeholders=True)
    log.extend((s, q["date"], q["action"], "duka_guard_" + q["reason"])
               for q in quarantine)
    frame = pd.DataFrame(checked, columns=["stamp", *OHLC, "volume"])
    frame.loc[frame.volume.le(0), OHLC] = float("nan")
    frame.index = pd.to_datetime(frame.pop("stamp"), unit="ms", utc=True)
    return frame[OHLC].sort_index(kind="stable")


def hourly_yahoo(root, s):
    if not list((root / "raw" / "yahoo_hour" / s).glob("*.gz")):
        return empty()
    # Strict A49 study clock. Disable the live dashboard's later quiet-hour fill.
    y = f.yahoo_frame(s, root, hourly=True, carry_quiet=False)[0]
    return y.loc[NOW - pd.Timedelta(days=730): NOW]


def daily(s, h, target, log):
    if h.empty:
        return pd.DataFrame(columns=OHLC, index=pd.DatetimeIndex([], name="date"))
    rows = data.ny_daily(h, s, NOW, log)
    return data.clean(rows.loc[START.tz_localize(None):target], s, log, fx=True)


def construct(root, output, s, prior):
    target, week = data.clock(s, NOW)
    reasons, log = [], []
    for provider in ("chart", "yahoo"):
        status = root / "raw" / "status" / provider / (s + ".json")
        info = json.loads(status.read_text())
        if info["reason"]:
            reasons.append(provider + " " + info["reason"])
    d = hourly_duka(root, s, log)
    y = hourly_yahoo(root, s)
    overlap_n = 0
    if not d.empty and not y.empty:
        a, b = (x.close[~x.index.duplicated(keep="last")] for x in (d, y))
        joint = pd.concat([a, b], axis=1, join="inner").dropna()
        overlap_n = len(joint)
        if overlap_n >= 20 and (joint.iloc[:, 0] / joint.iloc[:, 1] - 1).abs().median() > 0.01:
            reasons.append("chart rejected for median same-hour identity discrepancy >1%")
            d = empty()
    source = "Dukascopy BID hourly -> 17:00 America/New_York"
    bars = daily(s, d, target, log)
    if (bars.empty or bars.index[-1] < target - pd.Timedelta(days=7)) and not y.empty:
        newer = daily(s, y, target, log)
        if not newer.empty and (bars.empty or newer.index[-1] > bars.index[-1]):
            reasons.append("no current complete native path, entire tape from Yahoo hourly")
            bars, source = newer, "Yahoo chart 60m -> 17:00 America/New_York"
    rows = len(bars)
    status, first, last, gap, stale = "unavailable", "", "", "", ""
    if not rows:
        source = ""
        reasons.append("No complete 24-hour NY-roll sessions with observed OHLC")
    else:
        first, last = str(bars.index[0].date()), str(bars.index[-1].date())
        gap = int(bars.index.to_series().diff().dt.days.max()) if rows > 1 else 0
        stale = (target - bars.index[-1]).days
        status = "fresh" if not stale else "stale"
        if stale:
            reasons.append(f"stale by {stale} days against expected NY close")
        assert bars.index.is_unique and bars.index.is_monotonic_increasing
        assert (bars.index.weekday < 5).all() and bars.index.max() <= target
        assert (bars[OHLC] > 0).all().all()
        assert ((bars.high >= bars[["open", "close"]].max(axis=1))
                & (bars.low <= bars[["open", "close"]].min(axis=1))).all()
    # An empty file with the same header explicitly removes stale cached data.
    data.atomic_csv(bars, output / "bars" / (s + ".csv"), index=True)
    cat, name = f.assets()[s]
    n = Counter((a, why) for _, _, a, why in log)
    old_end = prior.loc[s, "last"]
    old_n = prior.loc[s, "rows"]
    reset = bars.index.to_series().diff().dt.days.gt(7)
    contiguous = reset.groupby(reset.cumsum()).size()
    row = dict(asset=s, asset_class=cat, name=name, source=source,
               first=first, last=last, rows=rows, status=status, reason=" | ".join(reasons),
               expected=str(target.date()), last_week=str(week.date()),
               instrument_type="spot_fx", unit=f"{s[3:]}/{s[:3]}",
               bar_type="ohlc" if rows else "unavailable", state_first=first,
               state_last=last, state_rows=rows, stale_days=stale, max_gap_days=gap,
               gaps_gt_7d=int(reset.sum()), longest_segment=int(contiguous.max()) if rows else 0,
               duka_yahoo_overlap_hours=overlap_n,
               quarantine=sum(count for (act, _), count in n.items() if act == "quarantine"),
               incomplete_rolls=sum(count for (_, cause), count in n.items()
                                    if cause.startswith("incomplete_roll")),
               large_move_flags=n["flag", "abs_close_move_gt_8_prior_ATR20"],
               a49_first=prior.loc[s, "first"], a49_last=old_end, a49_rows=old_n,
               delta_to_a49_at_a49_end=int((bars.index <= pd.Timestamp(old_end)).sum()) - old_n)
    return row, log


def run(root, mode, output=None, pairs=PAIRS):
    root = Path(root)
    output = Path(output) if output else root
    if mode == "fetch":
        with futures.ThreadPoolExecutor(2) as pool:
            jobs = [pool.submit(backfill, root, provider, pairs) for provider in ("chart", "yahoo")]
            for job in jobs:
                job.result()
    elif mode != "replay":
        raise ValueError("Choose fetch or replay")
    prior = pd.read_csv(LEDGER).set_index("asset")
    sources(root, output)
    ledger, events = [], []
    for s in pairs:
        row, log = construct(root, output, s, prior)
        print(s, row["rows"], row["first"], row["last"], row["status"], flush=True)
        ledger.append(row)
        events.extend(log)
    data.atomic_csv(pd.DataFrame(ledger), output / "coverage.csv")
    data.atomic_csv(pd.DataFrame(events, columns=["asset", "date", "action", "reason"]),
                    output / "cleaning_log.csv")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--mode", choices=("fetch", "replay"), required=True)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    run(args.root, args.mode, args.out)
