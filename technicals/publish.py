"""Build derived-only Technicals files from completed bars and the frozen study."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import re
import tempfile
from datetime import UTC, date, datetime
from pathlib import Path

import numpy as np
import pandas as pd
from hybrid.audit_output import public_error
from scripts.trendlabels.trendlabels import PROVISIONAL, UNVERIFIED

from . import real_rates
from .data import weekly_bars
from .release_clock import CLOCK_KEYS, due, row_clock
from .signals import catalogue, compute

TIMEFRAMES = ("D", "W")
INDEX_COLUMNS = [
    "asset",
    "id",
    "bars",
    "n",
    "hit",
    "mean",
    "label",
    "stop",
    "target",
    "marker",
]
ASSET_COLUMNS = [
    "id",
    "live",
    "bars",
    "is_n",
    "is_hit",
    "is_mean",
    "q",
    "n",
    "hit",
    "mean",
    "label",
    "stop",
    "target",
    "marker",
]
STALE_DETAIL = "Source has no bar for the expected completed session"
SPREAD_DETAIL = "Synchronized intraday yield-spread ranges unavailable"
GROUPS = ("FX G10", "FX Asia/EM", "Metals", "Indices", "Commodities", "Rates")
STATE_KEYS = (
    "above50",
    "above200",
    "tsmom12",
    "adx14",
    "adx_dir",
    "rsi14",
    "macd",
    "nr4",
    "nr7",
    "inside",
    "bb_pct",
    "atr_pct",
    "high52_atr",
    "low52_atr",
)
SYMBOL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,39}\Z")


def encoded(value):
    return json.dumps(
        value, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    ).encode("utf-8")


def number(value):
    if value is None or value == "" or not math.isfinite(float(value)):
        return None
    return float(value)


def integer(value):
    value = number(value)
    return None if value is None else int(value)


def display_state(indicators):
    state = dict.fromkeys(STATE_KEYS)
    if indicators is None or indicators.empty:
        return state
    last = indicators.iloc[-1]
    for key in STATE_KEYS:
        value = number(last.get(key))
        if value is None:
            continue
        if key in ("above50", "above200"):
            value = "Above" if value > 0 else "Below" if value < 0 else "At average"
        elif key in ("tsmom12", "macd", "adx_dir"):
            value = "Positive" if value > 0 else "Negative" if value < 0 else "Neutral"
        elif key in ("nr4", "nr7", "inside"):
            value = "Yes" if value else "No"
        elif key == "adx14":
            band = "Above 25" if value > 25 else "At or below 25"
            value = f"{band} ({value:.2f})"
        elif key == "rsi14":
            band = "Below 30" if value < 30 else "Above 70" if value > 70 else "30–70"
            value = f"{band} ({value:.2f})"
        elif key in ("bb_pct", "atr_pct"):
            value = round(value, 2)
        else:
            value = round(value, 3)
        state[key] = value
    return state


def signal_catalog():
    directory = Path(__file__).parent
    receipt = json.loads((directory / "freeze_receipt.json").read_text())
    current = hashlib.sha256((directory / "definitions.md").read_bytes()).hexdigest()
    if current != receipt["definitions_sha256"]:
        raise ValueError("Signal definitions differ from the preregistered study")
    public, internal = [], []
    for timeframe in TIMEFRAMES:
        for code, meta in sorted(catalogue(timeframe).items()):
            for sign in sorted(meta["directions"], reverse=True):
                direction = "long" if sign == 1 else "short"
                item = {
                    "id": len(public),
                    "name": meta["name"],
                    "timeframe": timeframe,
                    "direction": direction,
                    "definition": meta["definition"],
                }
                public.append(item)
                internal.append((code, sign, meta["kind"], item))
    return public, internal


def rates_lookup(path):
    fields = {
        "asset",
        "asset_class",
        "signal",
        "timeframe",
        "direction",
        "is_n",
        "is_hit",
        "is_mean",
        "q",
        "oos_n",
        "oos_hit",
        "oos_mean",
        "label",
    }
    result = {}
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if not fields.issubset(reader.fieldnames or ()):
            raise ValueError("Missing columns in frozen base_rates.csv")
        for row in reader:
            if row["asset"].startswith("@"):
                continue
            lookup = (row["asset"], row["signal"], row["timeframe"], row["direction"])
            if lookup in result or row["label"] not in ("PASS", "WATCH", "NO EDGE"):
                raise ValueError("Invalid or duplicate cell in frozen base_rates.csv")
            result[lookup] = row
    if not result:
        raise ValueError("The frozen study has no per-asset rows")
    return result


def load_frames(root, row):
    frames = {frame: None for frame in TIMEFRAMES}
    session = row.get("state_last") or row["last"]
    if not session:
        return frames
    name = row["asset"] + ".csv"
    source = root / "states" / name
    if not source.exists():
        source = root / "bars" / name
    day = pd.read_csv(source, index_col="date", parse_dates=["date"]).reindex(
        columns=["open", "high", "low", "close"]
    )
    if day.empty or day.index.has_duplicates or not day.index.is_monotonic_increasing:
        raise ValueError(f"Invalid canonical dates for {row['asset']}")
    if day.index[-1].date().isoformat() != session:
        raise ValueError(f"Coverage and final bar disagree for {row['asset']}")
    indicator_class = "ETF" if row["asset"] == "TLT" else row["asset_class"]
    day.attrs.update(asset=row["asset"], asset_class=indicator_class)
    frames["D"] = day
    if row["last_week"]:
        week = weekly_bars(day, row["last_week"])
        if not week.empty:
            week.attrs.update(day.attrs)
            frames["W"] = week
    return frames


def generate_shard(root, row, catalog, stats, as_of, frames=None):
    asset = row["asset"]
    # The raw coverage clock supplies prior weekdays. Resolve known holidays
    # for ranking without changing the frozen bar-construction kernel.
    from scripts.freshness import ISO, technical_fx_week

    fx = asset[:3] in ISO and asset[3:] in ISO
    row = dict(row)
    session = row.get("state_last") or row["last"]
    row["expected"] = due(asset, row.get("expected"), session)
    if fx and row.get("last_week"):
        row["last_week"] = technical_fx_week(date.fromisoformat(row["last_week"])).isoformat()
    status = row["status"]
    if session and row["expected"] and status != "unavailable":
        status = "fresh" if session == row["expected"] else "stale"
    fresh = status == "fresh"
    if frames is None:
        frames = load_frames(root, row)
    indicators, flags, ready, state = {}, {}, {}, {}
    for timeframe, frame in frames.items():
        if frame is None or frame.empty:
            indicators[timeframe], flags[timeframe], ready[timeframe] = None, None, None
        else:
            indicators[timeframe], flags[timeframe], ready[timeframe] = compute(
                frame, timeframe, with_readiness=True
            )
        state[timeframe] = display_state(indicators[timeframe])
    week = frames["W"]
    week_date = week.index[-1].date().isoformat() if week is not None else None
    week_status = (
        "unavailable"
        if week_date is None
        else "fresh"
        if fresh and week_date == row["last_week"]
        else "stale"
    )
    week_updates_today = bool(week_status == "fresh" and session <= week_date)
    records, live_index, ended = [], [], []
    for code, sign, kind, item in catalog:
        timeframe = item["timeframe"]
        panel = indicators[timeframe]
        usable_risk = (
            panel is not None and not panel.empty and panel["atr20"].iloc[-1] > 0
        )
        stop, target = (1, 2) if usable_risk else (None, None)
        flags_df = flags[timeframe]
        marker, age, live = None, None, None
        if flags_df is not None:
            values = flags_df[code].to_numpy()
            evaluable = ready[timeframe][code].to_numpy()
            if len(values) and evaluable[-1]:
                live = bool(values[-1] == sign)
                prior = len(values) > 1 and evaluable[-2] and values[-2] == sign
                if live:
                    if kind == "state":
                        off = np.flatnonzero(values != sign)
                        age = (
                            len(values) - 2 - int(off[-1])
                            if len(off)
                            else len(values) - 1
                        )
                    else:
                        age = 0
                if (
                    fresh
                    and (timeframe == "D" or week_updates_today)
                    and len(values) > 1
                    and evaluable[-2]
                ):
                    if live and not prior:
                        marker = "new"
                    elif not live and prior:
                        marker = "ended"
        # No live or transition claim may use a stale session; last known readings stay dated.
        if not fresh or timeframe == "W" and week_status != "fresh":
            live, age, marker = None, None, None
        s = stats.get((asset, code, timeframe, item["direction"]), {})
        n, hit, mean, label = (
            integer(s.get("oos_n")),
            number(s.get("oos_hit")),
            number(s.get("oos_mean")),
            s.get("label", "NO EDGE"),
        )
        rec = [
            item["id"],
            live,
            age,
            integer(s.get("is_n")),
            number(s.get("is_hit")),
            number(s.get("is_mean")),
            number(s.get("q")),
            n,
            hit,
            mean,
            label,
            stop,
            target,
            marker,
        ]
        records.append(rec)
        idx = [asset, item["id"], age, n, hit, mean, label, stop, target, marker]
        if live:
            live_index.append(idx)
        elif marker == "ended":
            ended.append(idx)
    status_detail = None
    if not fresh:
        if row["status"] == "stale":
            status_detail = STALE_DETAIL
        elif "synchronized intraday spread" in row["reason"].lower():
            status_detail = SPREAD_DETAIL
        else:
            status_detail = public_error(row["reason"] or "source unavailable")
    timing = row_clock(as_of, asset, session, row["expected"])
    meta = {
        **timing,
        "id": asset,
        "name": row.get("name") or asset,
        "group": row["asset_class"],
        "status": status,
        "instrumentType": row.get("instrument_type") or None,
        "barType": (
            "unavailable"
            if frames["D"] is None
            else "ohlc"
            if frames["D"].iloc[-1][["open", "high", "low"]].notna().all()
            else "close-only"
        ),
        "unit": row.get("unit") or None,
        "statusDetail": status_detail,
        "expected": row["expected"] or None,
        "daily": session or None,
        "weekly": week_date,
        "weeklyStatus": week_status,
    }
    # Only vetted constant strings can cross the private/public boundary.
    note = PROVISIONAL if fresh else UNVERIFIED
    if row.get("source", "").endswith(" | " + note):
        meta["bar_note"] = note
    shard = {
        "asset": asset,
        **timing,
        "daily": meta["daily"],
        "weekly": week_date,
        "status": status,
        "weeklyStatus": week_status,
        "state": state,
        "columns": ASSET_COLUMNS,
        "rows": records,
    }
    return meta, shard, live_index, ended


def rank_key(row):
    # Use the frozen-table precision for every ranking and tie break.
    return (row[5] is None, -(row[5] or 0), row[0], row[1])


def make_brief(index):
    result = {
        "as_of": index["as_of"],
        "build_id": index["build_id"],
        "pass": [],
        "watch": [],
    }
    clocks = {a["id"]: {k: a[k] for k in CLOCK_KEYS if k in a}
              for a in index.get("assets", [])}
    for asset, sid, since, n, hit, mean, label, stop, target, _ in index["live"]:
        if label == "NO EDGE" or len(result[label.lower()]) >= (
            15 if label == "PASS" else 5
        ):
            continue
        sig = index["catalog"][sid]
        entry = {
            "asset": asset,
            **clocks.get(asset, {}),
            "signal": sig["name"],
            "timeframe": sig["timeframe"],
            "direction": sig["direction"],
            "bars_since": since,
            "oos_n": n,
            "hit": hit,
            "mean_r": mean,
            "stop_atr": stop,
            "target_atr": target,
            "label": label,
        }
        if label == "PASS":
            if n is None or n < 30 or mean is None or hit is None:
                raise ValueError("Ungradable PASS in frozen table")
            entry["reading"] = (
                f"{asset} {sig['name']} ({sig['timeframe']}, {sig['direction']}) fired "
                f"{since} bars ago; OOS n={n}, hit {100 * hit:.1f}%, mean {mean:.3f}R; PASS"
            )
        result[label.lower()].append(entry)
    return result


def publish(root, out, rates_path, as_of, snapshot_utc=None, *, expected_assets=None):
    from . import lineage
    from .audit import audit_output
    from .indicator_publish import completed_asset, write_indicator_files
    from .indicator_retention import remember, retained_card

    with (root / "coverage.csv").open(newline="", encoding="utf-8") as handle:
        coverage = sorted(csv.DictReader(handle), key=lambda row: row["asset"])
    if not coverage:
        raise ValueError("Source coverage manifest is empty")
    if expected_assets is not None and [r["asset"] for r in coverage] != sorted(expected_assets):
        raise ValueError("On-disk coverage differs from the expected live universe")
    stats = rates_lookup(rates_path)
    catalog, internal = signal_catalog()
    index = {
        "schema": 1,
        "as_of": as_of,
        "snapshot_utc": snapshot_utc,
        "assets": [],
        "catalog": catalog,
        "columns": INDEX_COLUMNS,
        "live": [],
        "ended": [],
    }
    out = out.resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    private = root.resolve()
    if out.is_relative_to(private) or private.is_relative_to(out):
        raise ValueError(
            "Private cache and public release must occupy separate directories"
        )
    previous = None
    previous_indicators = None
    if out.exists() and any(out.iterdir()):
        # Only replace a known Technicals output, never arbitrary existing files.
        audit_output(out, allow_legacy=True)
        if (out / "indicators.json").is_file():
            previous_indicators = json.loads((out / "indicators.json").read_bytes())["build_id"]
        previous = json.loads((out / "index.json").read_bytes())
        prior = previous.get("snapshot_utc")
        if previous["as_of"] > as_of or (previous["as_of"] == as_of and prior and
                (not snapshot_utc or lineage.snapshot(prior)[1] > lineage.snapshot(snapshot_utc)[1])):
            raise ValueError(
                "Cannot replace the current release with an older snapshot"
            )
    with tempfile.TemporaryDirectory(prefix=".technicals-", dir=out.parent) as td:
        stage = Path(td) / "out"
        (stage / "assets").mkdir(parents=True)
        digest = hashlib.sha256()
        indicator_assets, cards, reports, pending = [], {}, {}, {}
        for row in coverage:
            if not SYMBOL.fullmatch(row["asset"]) or row["asset_class"] not in GROUPS:
                raise ValueError("Unexpected asset ID or group")
            if (row.get("state_last") or row["last"]) and (
                row.get("state_last") or row["last"]
            ) > as_of:
                raise ValueError("Future observation in source coverage")
            frames = load_frames(root, row)
            meta, shard, live, ended = generate_shard(root, row, internal, stats, as_of, frames)
            recovered = retained_card(private, meta, as_of, snapshot_utc)
            asset_meta, card = recovered if recovered is not None else completed_asset(meta, frames)
            if meta["id"] in real_rates.SYMBOLS and asset_meta["daily"]:
                asset_meta["rate_move"] = real_rates.moves(meta["id"], row["source"], frames["D"])
            if meta["id"] in lineage.SOVEREIGN and asset_meta["daily"]:
                reports[meta["id"]] = lineage.describe(private, asset_meta, frames, card,
                                                        snapshot_utc or as_of, pending)
            indicator_assets.append(asset_meta)
            cards[meta["id"]] = card
            payload = encoded(shard)
            digest.update(payload)
            (stage / "assets" / (meta["id"] + ".json")).write_bytes(payload)
            index["assets"].append(meta)
            index["live"].extend(live)
            index["ended"].extend(ended)
        index["live"].sort(key=rank_key)
        index["ended"].sort(key=rank_key)
        digest.update(encoded(index))
        index["build_id"] = digest.hexdigest()[:20]
        for path in (stage / "assets").glob("*.json"):
            data = json.loads(path.read_bytes())
            data["build_id"] = index["build_id"]
            path.write_bytes(encoded(data))
        (stage / "index.json").write_bytes(encoded(index))
        (stage / "brief.json").write_bytes(encoded(make_brief(index)))
        (stage / "site").mkdir()
        (stage / "site" / "vercel.json").write_bytes(
            encoded({"git": {"deploymentEnabled": False}})
        )
        indicator_build = write_indicator_files(stage, index, indicator_assets, cards, reports)
        report = audit_output(stage)
        unchanged = previous and previous["build_id"] == index["build_id"] and previous_indicators == indicator_build
        if not unchanged:
            old = Path(td) / "previous"
            if out.exists():
                out.rename(old)
            try:
                stage.rename(out)
            except OSError:
                if old.exists():
                    old.rename(out)
                raise
    report["indicator_rate_cards_saved"] = remember(private, as_of, snapshot_utc, indicator_assets, cards)
    lineage.remember(pending)
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--root",
        type=Path,
        required=True,
        help="Private data root with coverage.csv and bars/",
    )
    cli.add_argument(
        "--out",
        type=Path,
        required=True,
        help="New or previously audited release directory",
    )
    cli.add_argument(
        "--rates", type=Path, default=Path(__file__).with_name("base_rates.csv")
    )
    cli.add_argument(
        "--as-of",
        default=datetime.now(UTC).date().isoformat(),
        help="UTC snapshot date",
    )
    cli.add_argument(
        "--snapshot-utc",
        help="Original UTC timestamp for exact replay of a delivered snapshot",
    )
    args = cli.parse_args()
    print(
        json.dumps(
            publish(args.root, args.out, args.rates, args.as_of, args.snapshot_utc),
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
