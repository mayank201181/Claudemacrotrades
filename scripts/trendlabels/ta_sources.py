"""Public desk inputs, observation clocks and one canonical identity per instrument."""
from __future__ import annotations

import csv
import json
import math
import time
import urllib.request
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from cftc_live.build import expected_report
from hybrid.transport import SHARED
from scripts import freshness
from technicals import data, feeds, fx_tail, sovereign_tail
from technicals.publish import load_frames
from . import trendlabels as tl
from . import ta_metrics as m

DESK = "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/"
INPUTS = {
    "technical": ("technicals-data/ta_comparisons.json", "as_of"),
    "cftc": ("cftc-data/cftc.json", "generated"),
    "laggards": ("drivers-data/laggards.json", "built_at"),
    "drivers": ("drivers-data/drivers.json", "built_at"),
}


def current_as_of(raw, key, as_of):
    stamp = raw.get("meta", raw).get(key)
    return bool(stamp and datetime.fromisoformat(stamp) <= datetime.fromisoformat(as_of))


def overlays(as_of, folder=None):
    """Fetch each single-file snapshot. Unknown or future releases never join the scan."""
    result = {}
    for name, (path, clock) in INPUTS.items():
        try:
            if folder:
                payload = (folder / path).read_bytes()
            else:
                with urllib.request.urlopen(DESK + path, timeout=20) as stream:
                    payload = stream.read(3_000_001)
            if len(payload) > 3_000_000:
                raise ValueError("Unexpected data branch size")
            raw = json.loads(payload)
            if current_as_of(raw, clock, as_of):
                result[name] = raw
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            print(f"::warning::{name} unavailable ({type(exc).__name__})")
    return result


def stale(symbol, last, now):
    if last is None:
        return None
    expected = data.clock(symbol, pd.Timestamp(now))[0].date()
    if last > expected:
        raise ValueError(f"{symbol}: future close")
    return freshness.lag(freshness.symbol_calendar(symbol, "technicals"), last, expected)


def _inventory():
    # These three close-only Technicals rows are context for Drivers. They
    # must not alter Trend's outright rates breadth or spread flip units.
    return {key: entry for key, entry in feeds.assets().items()
            if key not in data.real_rates.SYMBOLS}


def histories(root, now, originals, *, live=True, workers=6):
    """Read only public-market observations from the existing local Technicals cache.

    The trend job never saves its working copy back to the Technicals vault.
    A cold run uses the same feed adapters, with no new source or credentials.
    """
    root = Path(root)
    now = pd.Timestamp(now)
    cutoff = now
    manifest = {}
    if (root / "coverage.csv").is_file():
        with (root / "coverage.csv").open() as stream:
            manifest = {r["asset"]: r for r in csv.DictReader(stream)}
    inventory = _inventory()
    selected = set(inventory)
    frames = {}
    for key in sorted(selected & manifest.keys()):
        row = manifest[key]
        source = load_frames(root, {**row, "last_week": ""})["D"]
        if source is not None:
            source = source.loc[:data.clock(key, now)[0]]
            if not source.empty:
                frames[key] = source
    if not live:
        return frames

    # Only refresh gaps not already covered by this exact TL1 run. A cross
    # with yesterday's candle must never borrow today's date from a USD leg.
    refresh = {key for key in selected if m.ALIASES.get(key, key) not in originals
               and (key not in frames or stale(key, frames[key].index[-1].date(), now))}
    # Do not start a second year's worth of cumulative DTCC zip downloads
    # in a cold Trend job. Technicals owns that ledger. A sealed warm cache
    # can still be advanced. The public comparisons remain separately dated.
    cold = not (root / "raw" / "sdr-prints" / f"v{data.sdr_feed.sdr_prints.VERSION}").is_dir()
    previous = SHARED.deadline
    try:
        SHARED.deadline = min(previous or math.inf, time.monotonic() + 600)
        for attempt in range(2):
            # A completely dark cohort can reintroduce SDR on the retry.
            if cold:
                refresh.difference_update(data.sdr_feed.ASSETS)
            if not refresh:
                break
            if attempt:
                time.sleep(20)
                # Hold the original cutoff fixed even if a second local market closes.
            updated = data.run(root, now, "refresh", symbols=sorted(refresh), workers=workers)
            fx_tail.complete(updated, root, now)
            sovereign_tail.complete(updated, root, now)
            for row in updated:
                symbol = row["asset"]
                new = load_frames(root, {**row, "last_week": ""})["D"]
                if new is not None:
                    new = new.loc[:data.clock(symbol, cutoff)[0]]
                if new is not None and not new.empty and (symbol not in frames or new.index[-1] >= frames[symbol].index[-1]):
                    frames[symbol] = new
            # Include all expected symbols in a dark class, even if the
            # provider returned no observations at all on the first pass.
            cohorts = {k: (m.group(k, v[0]), False) for k, v in inventory.items()
                       if m.group(k, v[0]) not in {"volatility", "other"}}
            fresh = {k for k in cohorts if m.ALIASES.get(k, k) in originals
                     or (k in frames and not stale(k, frames[k].index[-1].date(), cutoff))}
            refresh = set(tl.missing_classes(cohorts, fresh))
        # A still-dark class publishes with its own stale dates (rows carry last_bar_date/sessions_behind);
        # aborting here would also withhold labels.json, which live digest rules read.
    finally:
        SHARED.deadline = previous
    return frames


def canonical(tech, bars_by_id, labels):
    """TL1 always owns its close. Earlier A51 observations can lengthen clean history."""
    frames, classes, sources = {}, {}, {}
    doc = {r["asset"]: r for r in labels["rows"]}
    for key, (category, _) in _inventory().items():
        asset = m.ALIASES.get(key, key)
        classes[asset] = m.group(key, category)
        if key in tech:
            frames[asset] = tech[key]
            sources[asset] = "technicals"
    for a in tl.ASSETS:
        symbol = a["id"]
        if symbol not in classes:
            classes[symbol] = m.group(symbol, "FX G10") if a["cls"] == "fx" else a["cls"]
        if symbol not in bars_by_id:
            continue
        bars = pd.DataFrame(bars_by_id[symbol], columns=["date", "close", "high", "low"])
        bars.index = pd.to_datetime(bars.pop("date"))
        frame = bars.reindex(columns=feeds.OHLC).astype(float)
        if a["cls"] == "rates":
            frame *= 100  # TL1 yields are in percentage points. Technicals uses basis points.
        if frame.index[-1].date().isoformat() != doc[symbol]["last_date"]:
            raise ValueError(f"{symbol}: label and history dates differ")
        previous = frames.get(symbol)
        sources[symbol] = "tl1"
        # Never stitch a scaled ETF to a cash index, nor an indicative bond
        # close to a par yield. Check identity from overlapping observations.
        if (previous is not None and a["src"] in {"yahoo", "yahoo_fx"} and
                previous.index[0] < frame.index[0]):
            common = previous.index.intersection(frame.index)[:60]
            discrepancy = (previous.close.loc[common] / frame.close.loc[common] - 1).abs()
            prefix = previous.loc[previous.index < frame.index[0]]
            if (len(common) >= 40 and discrepancy.median() < .005
                    and (frame.index[0] - prefix.index[-1]).days <= 7):
                candidate = pd.concat([prefix, frame])
                r = m.states_for(symbol, classes[symbol], candidate)[-1]
                check = (r["short_days"], "Trend up" if r["short"] > 0 else "Trend down",
                         r["mom"], tl.read_tag(a, r))
                if check == tuple(doc[symbol][k] for k in ("short_days", "short", "mom_state", "read")):
                    frame = candidate
                    sources[symbol] = "technicals_then_tl1"
        frames[symbol] = frame
    return frames, classes, sources


def positioning(asset, cftc, as_of):
    """Positive aligned z means crowded in the direction of a higher quoted instrument."""
    contract, sign = asset, 1
    if asset.startswith("UST") and asset.endswith("Y"):
        contract, sign = ("ULTRA" if asset == "UST30Y" else asset[:-1]), -1
    elif len(asset) == 6 and "USD" in {asset[:3], asset[3:]}:
        contract, sign = (asset[3:], -1) if asset.startswith("USD") else (asset[:3], 1)
        contract = {"XAU": "GOLD", "XAG": "SILVER"}.get(contract, contract)
    row = next((r for r in cftc.get("rows", []) if r["key"] == contract), None)
    if row is None:
        return None
    category = "mm" if row["report"] == "disagg" else "lev"
    group = (row.get("g") or {}).get(category) or {}
    z = group.get("z3y")
    # Source statistics drop NaNs. A missing latest position must not
    # transplant the preceding report's z into this report.
    if group.get("net") is None or not row.get("d") or row["d"] > as_of[:10]:
        return None
    if type(z) not in (int, float) or not np.isfinite(z):
        return None
    meta = cftc["meta"]
    expected = max(meta.get("expected_report") or "", expected_report(datetime.fromisoformat(as_of))[0])
    lag = max(0, (pd.Timestamp(expected) - pd.Timestamp(row["d"])).days // 7)
    return dict(contract=contract, group=category, report_date=row["d"], as_of=meta["generated"],
                last_bar_date=row["d"], sessions_behind=lag, late=row["d"] < expected,
                net_z3y=z, quote_z3y=sign * z)


def laggard(asset, snapshot, session):
    item = next((r for r in snapshot.get("fx", []) if r["key"] == asset), None)
    if not item:
        return None
    # The upstream trigger object contains price thresholds. Never copy it.
    flag = item.get("flag")
    if flag not in {"laggard", "leader", "near", "stale", "thin", "", None}:
        return None
    match = item.get("stale_flag") if flag == "stale" else flag
    candidates = {k: h for k, h in item.get("h", {}).items()
                  if k in {"1d", "1w", "2w", "1m", "3m", "5d", "20d"}
                  and type(h.get("z")) in (int, float) and np.isfinite(h["z"])
                  and (not match or h["flag"] == match)}
    if not candidates or not item.get("obs_date"):
        return None
    horizon = item["horizon"] or max(candidates, key=lambda k: abs(candidates[k]["z"]))
    if horizon not in candidates:
        return None
    h = candidates[horizon]
    z = h["z"]
    day = h.get("date") or item["obs_date"]
    return dict(flag=flag or None, horizon=horizon, as_of=snapshot["built_at"],
                last_bar_date=day, sessions_behind=max(item["overdue_sessions"], h.get("carried_sessions", 0)),
                matched=bool(flag != "stale" and day == session and not item["overdue_sessions"] and not h.get("carried_sessions")),
                quote_z=(-z if asset.endswith("USD") else z) if z is not None else None)
