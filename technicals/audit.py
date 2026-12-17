"""Extend the Hybrid decoded-output guard to the Technicals publication schema."""

from __future__ import annotations

import argparse
import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path

from hybrid.audit_output import (
    bounded_list,
    fields,
    numeric,
    public_error,
    read_json,
    require,
)

from .publish import (
    ASSET_COLUMNS,
    GROUPS,
    INDEX_COLUMNS,
    PROVISIONAL,
    SPREAD_DETAIL,
    STALE_DETAIL,
    STATE_KEYS,
    SYMBOL,
    TIMEFRAMES,
    UNVERIFIED,
    make_brief,
    rank_key,
    signal_catalog,
)
from .release_clock import CLOCK_KEYS, clock_matches, completed_week, row_clock

LABELS = {"PASS", "WATCH", "NO EDGE"}


def date_string(value):
    if value is not None:
        require(
            type(value) is str and date.fromisoformat(value).isoformat() == value,
            "bad session date",
        )


def finite_or_none(value, lower=None, upper=None):
    if value is not None:
        require(
            numeric(value)
            and (lower is None or lower <= value)
            and (upper is None or value <= upper),
            "out-of-bounds or non-numeric statistic",
        )


def count(value):
    if value is not None:
        require(type(value) is int and 0 <= value <= 10_000_000, "invalid sample count")


def audit_state(state):
    fields(state, TIMEFRAMES, TIMEFRAMES, TIMEFRAMES)
    for reading in state.values():
        fields(reading, STATE_KEYS, STATE_KEYS)
        for key, value in reading.items():
            if value is None:
                continue
            if key in ("above50", "above200"):
                require(value in ("Above", "Below", "At average"), "invalid SMA state")
            elif key in ("tsmom12", "adx_dir", "macd"):
                require(
                    value in ("Positive", "Negative", "Neutral"), "invalid sign state"
                )
            elif key in ("nr4", "nr7", "inside"):
                require(value in ("Yes", "No"), "invalid pattern state")
            elif key in ("adx14", "rsi14"):
                if numeric(value):
                    finite_or_none(value, 0, 100)
                    continue
                pattern = (
                    r"(?:Above 25|At or below 25)"
                    if key == "adx14"
                    else r"(?:Below 30|Above 70|30–70)"
                )
                match = (
                    re.fullmatch(pattern + r" \((\d{1,3}\.\d{2})\)", value)
                    if isinstance(value, str)
                    else None
                )
                require(
                    match is not None and 0 <= float(match[1]) <= 100,
                    "invalid bounded oscillator state",
                )
            elif key in ("bb_pct", "atr_pct"):
                finite_or_none(value, 0, 100)
            else:
                finite_or_none(value, 0)


def audit_output(root, *, allow_legacy=False):
    root = Path(root)
    require(root.is_dir() and not root.is_symlink(), "invalid publication root")
    # Legacy-only directories are accepted only when migrating a previously published release.
    has_indicators = (root / "indicators.json").is_file()
    require(has_indicators or allow_legacy, "missing indicator index")
    directories = {"assets", "site"}
    if has_indicators:
        directories.update(("indicator-assets", "indicator-studies"))
    paths = set()
    for item in root.rglob("*"):
        rel = item.relative_to(root).as_posix()
        require(not item.is_symlink(), "unexpected symlink")
        if item.is_dir():
            require(rel in directories, "unexpected output directory")
        else:
            require(
                item.is_file() and (item.stat().st_mode & 0o111) == 0,
                "unexpected executable or special file",
            )
            paths.add(rel)
    idx = read_json(root / "index.json", 1_500_000)
    scalars = ["schema", "as_of", "build_id"]
    nested = ["assets", "catalog", "columns", "live", "ended"]
    fields(idx, scalars + ["snapshot_utc"] + nested, scalars + nested, nested)
    require(
        idx["schema"] == 1 and idx["columns"] == INDEX_COLUMNS, "index schema mismatch"
    )
    require(
        re.fullmatch(r"[a-f0-9]{20}", idx["build_id"]) is not None, "invalid build ID"
    )
    require(idx["as_of"] is not None, "missing snapshot date")
    date_string(idx["as_of"])
    if idx.get("snapshot_utc") is not None:
        stamp = datetime.fromisoformat(idx["snapshot_utc"])
        require(
            stamp.utcoffset() == timedelta(0)
            and stamp.date().isoformat() == idx["as_of"],
            "acquisition timestamp disagrees with snapshot date",
        )
    catalog, _ = signal_catalog()
    require(
        idx["catalog"] == catalog,
        "public signal catalogue differs from frozen definitions",
    )
    assets, live, ended, largest = set(), [], [], 0
    for item in bounded_list(idx["assets"], 500):
        keys = [
            "id",
            "name",
            "group",
            "instrumentType",
            "unit",
            "status",
            "statusDetail",
            "daily",
            "weekly",
            "weeklyStatus",
        ]
        fields(item, keys + ["expected", "barType", "bar_note", *CLOCK_KEYS], keys)
        if "bar_note" in item:
            require(item["bar_note"] == (PROVISIONAL if item["status"] == "fresh" else UNVERIFIED),
                    "invalid bar verification note")
        require(
            item.get("barType") in (None, "ohlc", "close-only", "unavailable"),
            "invalid input type",
        )
        asset = item["id"]
        require(
            SYMBOL.fullmatch(asset) and asset not in assets, "invalid or repeated asset"
        )
        assets.add(asset)
        require(
            item["group"] in GROUPS
            and all(
                item[k] in ("fresh", "stale", "unavailable")
                for k in ("status", "weeklyStatus")
            ),
            "bad coverage metadata",
        )
        require(
            item["statusDetail"] in (None, STALE_DETAIL, SPREAD_DETAIL)
            or public_error(item["statusDetail"]) == item["statusDetail"],
            "unfiltered provider error",
        )
        date_string(item.get("expected"))
        for date_key in ("daily", "weekly"):
            date_string(item[date_key])
        timing = row_clock(idx["as_of"], asset, item["daily"], item.get("expected"))
        legacy_clock = allow_legacy and not any(k in item for k in CLOCK_KEYS)
        require(legacy_clock or clock_matches(item, timing), "asset clock mismatch")
        require(
            (not item["daily"] or item["daily"] <= idx["as_of"])
            and completed_week(asset, item["weekly"], item["daily"], idx["as_of"]),
            "source as-of is in future",
        )
        path = root / "assets" / (asset + ".json")
        shard = read_json(path, 200_000)
        largest = max(largest, path.stat().st_size)
        keys = [
            "asset",
            "as_of",
            "daily",
            "weekly",
            "status",
            "weeklyStatus",
            "state",
            "columns",
            "rows",
            "build_id",
        ]
        fields(shard, keys + ([] if legacy_clock else list(CLOCK_KEYS)), keys, ("state", "columns", "rows"))
        require(legacy_clock or clock_matches(shard, timing), "shard clock mismatch")
        require(
            shard["asset"] == asset
            and shard["as_of"] == idx["as_of"]
            and shard["build_id"] == idx["build_id"],
            "shard from a different generation",
        )
        require(
            all(
                shard[k] == item[k]
                for k in ("daily", "weekly", "status", "weeklyStatus")
            ),
            "shard coverage mismatch",
        )
        require(
            shard["columns"] == ASSET_COLUMNS and len(shard["rows"]) == len(catalog),
            "incomplete signal table",
        )
        audit_state(shard["state"])
        for sid, row in enumerate(shard["rows"]):
            require(
                type(row) is list and len(row) == len(ASSET_COLUMNS),
                "invalid signal row",
            )
            (
                rid,
                active,
                age,
                n_in,
                hit_in,
                mean_in,
                q,
                n,
                hit,
                mean,
                label,
                stop,
                target,
                marker,
            ) = row
            require(
                type(rid) is int and rid == sid, "missing or repeated catalogue row"
            )
            require(active is None or type(active) is bool, "invalid signal state")
            count(age)
            count(n)
            count(n_in)
            for v in (hit_in, q, hit):
                finite_or_none(v, 0, 1)
            for v in (mean_in, mean):
                finite_or_none(v)
            require(
                label in LABELS and (stop, target) in ((1, 2), (None, None)),
                "unrecognized reference statistics",
            )
            require((active is True) == (age is not None), "invalid signal age")
            require(
                marker in (None, "new", "ended")
                and (marker != "new" or active is True)
                and (marker != "ended" or active is False),
                "marker disagrees with latest signal state",
            )
            require(
                shard["status"] == "fresh" or active is None and marker is None,
                "stale asset in live table",
            )
            if catalog[sid]["timeframe"] == "W" and shard["weeklyStatus"] != "fresh":
                require(active is None and marker is None, "stale week in live table")
            if label == "PASS":
                require(
                    n is not None
                    and n >= 30
                    and q is not None
                    and 0 <= q < 0.10
                    and mean is not None
                    and mean > 0
                    and hit is not None,
                    "ineligible PASS statistics",
                )
            summary = [asset, sid, age, n, hit, mean, label, stop, target, marker]
            if active:
                live.append(summary)
            if marker == "ended":
                ended.append(summary)
    require(assets, "empty output universe")
    expected_paths = {"index.json", "brief.json", "site/vercel.json"} | {f"assets/{a}.json" for a in assets}
    if "freshness.json" in paths:
        from scripts.freshness import validate_report
        validate_report(read_json(root / "freshness.json", 2_000_000), "technicals")
        expected_paths.add("freshness.json")
    indicator_report = {}
    if has_indicators:
        from .indicator_audit import audit_indicator_output, output_paths

        expected_paths.update(output_paths(assets))
        if "ta_comparisons.json" in paths:
            expected_paths.add("ta_comparisons.json")
        if "attention.json" in paths:
            from .attention import audit
            # Fifty C11 aggregates plus validated below-cutoff changes.
            audit(read_json(root / "attention.json", 512_000), read_json(root / "indicators.json", 500_000))
            expected_paths.add("attention.json")
        require(paths == expected_paths, "unexpected or missing publication file")
        indicator_report = audit_indicator_output(root, idx, allow_legacy=allow_legacy)
    else:
        require(paths == expected_paths, "unexpected or missing publication file")
    require(
        read_json(root / "site/vercel.json", 300)
        == {"git": {"deploymentEnabled": False}},
        "invalid branch Vercel control",
    )
    require(
        idx["live"] == sorted(live, key=rank_key)
        and idx["ended"] == sorted(ended, key=rank_key),
        "front page differs from current asset signal tables",
    )
    require(
        read_json(root / "brief.json", 25_000) == make_brief(idx),
        "brief eligibility, order, or wording differs",
    )
    return {
        "assets": len(assets),
        "files": len(paths),
        "signals_per_asset": len(catalog),
        "live": len(live),
        "ended": len(ended),
        "index_bytes": (root / "index.json").stat().st_size,
        "brief_bytes": (root / "brief.json").stat().st_size,
        "largest_asset_bytes": largest,
        **indicator_report,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("path", type=Path)
    print(json.dumps(audit_output(cli.parse_args().path), sort_keys=True))
