"""Build the indicator-first release from the same completed frames as the A49 job."""

from __future__ import annotations

import hashlib

import pandas as pd

from .feeds import YAHOO
from .indicators import CATALOG, latest
from .publish import TIMEFRAMES, encoded
from .release_clock import row_clock

LIMIT = 300_000
META_KEYS = ("id", "name", "group", "daily", "weekly", "status", "weeklyStatus", "barType")


def attention_scanner():
    """Isolate optional dependencies from both normal releases."""
    try:
        from .attention import Scanner
        return Scanner()
    except Exception as exc:
        print("::warning::Technicals attention unavailable", type(exc).__name__)
        return None


def pack_cell(study, cell):
    return [
        cell["reading"],
        cell["state"],
        cell["flags"],
        [cell["ages"][key] for key in study["flags"]],
        cell["text"],
        cell["duration"],
    ]


def has_history_warning(asset, day):
    """Flag documented, still-present vendor highs within the last 250 calendar weeks."""
    if day is None or day.empty or asset not in ("USDCNH", "AUDCNH"):
        return False
    earliest = day.index[-1] - pd.Timedelta(weeks=250)
    if asset == "AUDCNH":
        dates = pd.to_datetime(["2025-03-03", "2025-08-26"])
        bars = day.loc[day.index.isin(dates) & (day.index >= earliest)]
        return bool(((bars["open"] > 0) & (bars.high > 3 * bars["open"]) & (bars.high < float("inf"))).any())
    start, end = pd.Timestamp("2025-12-15"), pd.Timestamp("2026-01-07")
    before = day.loc[day.index < start, "close"]
    prior = before[(before > 0) & (before < float("inf"))].tail(20)
    if len(prior) != 20:
        return False
    cutoff = max(start, earliest)
    highs = day.loc[(day.index >= cutoff) & (day.index <= end), "high"]
    return bool(((highs > 3 * prior.median()) & (highs < float("inf"))).any())


def completed_asset(meta, frames):
    """Keep dates and private input access common to both published views."""
    cells = {}
    for timeframe in TIMEFRAMES:
        bars = frames[timeframe]
        readings = latest(bars, timeframe)
        for study in CATALOG:
            sid = study["id"]
            cells.setdefault(sid, {})[timeframe] = pack_cell(study, readings[sid])
    public = {key: meta[key] for key in META_KEYS}
    if has_history_warning(meta["id"], frames["D"]):
        public["historyWarning"] = True
    public["weeklySession"] = None
    if meta["weekly"]:
        friday = pd.Timestamp(meta["weekly"])
        session_dates = frames["D"].index
        dates = session_dates[(session_dates > friday - pd.Timedelta(days=7)) & (session_dates <= friday)]
        if dates.empty:
            raise ValueError("Weekly bar has no observed closing session")
        public["weeklySession"] = dates[-1].date().isoformat()
    return public, cells


# Fresh looks back this many completed bars (owner's ask, 6 Dec 2026): a flag stays fresh on the bar it fired and the
# next one, so a signal can be seen over two sessions (two weeks on W), unless it has reversed (see _still_live).
# Bull/bear votes still use the latest bar.
FRESH_BARS = 2
# Extra windows (owner's ask, 12 Dec 2026): the same count over the latest 1 and 3 bars, published as fresh1 and
# fresh3 beside fresh (2 bars), so the "Most flagged" board can switch between them.
FRESH_WINDOWS = (1, 3, 5)
# Study-level counts (owner's ask, 15 Dec 2026, from his work Technical Scanner): raw votes per study, not per family,
# so a confluence strength of -100..+100 = (bull - bear) / (bull + bear) studies can be shown beside the family net,
# and fresh flips per study over the latest 1/2/3/5 bars ("fresh_s1".."fresh_s5").
STUDY_WINDOWS = (1, 2, 3, 5)


def _still_live(study, kind, age, state, today, bars=FRESH_BARS):
    """A flag from an earlier bar in the window stays fresh only if it has not reversed: the study is not now in the
    opposite state and no opposite-side flag fired on the latest bar. Neutral flags (inside bar, NR4/NR7) carry over."""
    if age is None or age >= bars:
        return False
    side = study["flags"][kind]["side"]
    if side not in ("bull", "bear"):
        return True
    other = "bear" if side == "bull" else "bull"
    return state != other and all(study["flags"][f]["side"] != other for f in today)


def confluence(cells, timeframe):
    """Each family gets one vote per side. Preserve every contributing study's name."""
    groups = {"bull": set(), "bear": set(), "fresh": set()}
    studies = {"bull": [], "bear": [], "fresh": []}
    windows = {n: set() for n in FRESH_WINDOWS}
    study_windows = {n: 0 for n in STUDY_WINDOWS}
    raw = {"bull": 0, "bear": 0}
    family = {s["family"]: raw.copy() for s in CATALOG}
    available = 0
    for study in CATALOG:
        sid = study["id"]
        reading, state, flags, ages, *_ = cells[sid][timeframe]
        available += int(reading is not None or state is not None or bool(flags))
        sides = {study["flags"][flag]["side"] for flag in flags}
        if flags or any(_still_live(study, kind, age, state, flags) for kind, age in zip(study["flags"], ages)):
            sides.add("fresh")
        for n in sorted(set(FRESH_WINDOWS) | set(STUDY_WINDOWS)):
            if flags or any(_still_live(study, kind, age, state, flags, n) for kind, age in zip(study["flags"], ages)):
                if n in windows:
                    windows[n].add(study["family"])
                if n in study_windows:
                    study_windows[n] += 1
        if state in raw:
            raw[state] += 1
            family[study["family"]][state] += 1
        sides.add(state)
        for side in groups:
            if side in sides:
                groups[side].add(study["family"])
                studies[side].append(sid)
    # Leave one study family out of the raw *state* votes. The legacy
    # study lists also include flags and cannot reconstruct these scores.
    omitted = {}
    for name, votes in family.items():
        up, down = (raw[side] - votes[side] for side in ("bull", "bear"))
        omitted[name] = [up - down, round(100 * (up - down) / (up + down), 1)] if up + down else None
    return {
        "net": len(groups["bull"]) - len(groups["bear"]),
        **{k: len(v) for k, v in groups.items()},
        **{f"fresh{n}": len(v) for n, v in windows.items()},
        **{k + "_studies": v for k, v in studies.items()},
        "available": available,
        "without_family": omitted,
        "bull_raw": raw["bull"],
        "bear_raw": raw["bear"],
        "strength": round(100 * (raw["bull"] - raw["bear"]) / (raw["bull"] + raw["bear"]), 1) if raw["bull"] + raw["bear"] else 0.0,
        **{f"fresh_s{n}": v for n, v in study_windows.items()},
    }


def leaders(assets, counts, timeframe):
    status = "status" if timeframe == "D" else "weeklyStatus"
    current = [item["id"] for item in assets if item[status] == "fresh"]
    out = {}
    for side in ("bull", "bear", "fresh", *(f"fresh{n}" for n in FRESH_WINDOWS)):
        def score(asset):
            row = counts[asset]
            return row[side] if side.startswith("fresh") else row["net"] * (1 if side == "bull" else -1)

        selected = [asset for asset in current if score(asset) > 0]
        out[side] = sorted(selected, key=lambda a: (-score(a), -counts[a]["fresh"], -abs(counts[a]["net"]), a))[:20]
    return out


def build_token(index, cards):
    """Bind both transposed orientations of the cube to one new generation."""
    canonical = {k: v for k, v in index.items() if k != "build_id"}
    digest = hashlib.sha256(encoded(canonical))
    for asset in sorted(cards):
        digest.update(encoded([asset, cards[asset]]))
    return digest.hexdigest()[:20]


def write_indicator_files(stage, legacy, assets, cards, reports=None):
    from .lineage import digest_fields, identifier

    reports = reports or {}
    # A retained card may have a different last bar. Add build-specific
    # clocks to public copies only, keeping the private proof stable.
    clocks = {
        meta["id"]: row_clock(legacy["as_of"], meta["id"], meta["daily"], row["expected"])
        for meta, row in zip(assets, legacy["assets"], strict=True)
    }
    idx = {
        "schema": 1,
        "as_of": legacy["as_of"],
        "snapshot_utc": legacy["snapshot_utc"],
        "studies": CATALOG,
        "assets": [{**a, **clocks[a["id"]], "underlying": YAHOO.get(a["id"], a["id"]),
                    **({"bar_note": r["bar_note"]} if "bar_note" in r else {})}
                   for a, r in zip(assets, legacy["assets"], strict=True)],
        "confluence": {},
        "leaders": {},
    }
    for timeframe in TIMEFRAMES:
        counts = {a: confluence(rows, timeframe) for a, rows in cards.items()}
        idx["confluence"][timeframe] = counts
        idx["leaders"][timeframe] = leaders(assets, counts, timeframe)
    for item in idx["assets"]:
        if item["id"] in reports:
            report = reports[item["id"]]
            item["lineage_id"] = identifier(report)
            item.update(digest_fields(item, report))
    idx["build_id"] = build_token(idx, cards)
    header = {"schema": 1, "build_id": idx["build_id"]}
    (stage / "indicator-assets").mkdir()
    (stage / "indicator-studies").mkdir()
    for asset, rows in cards.items():
        shard = {**header, "asset": asset, **clocks[asset], "rows": rows}
        if asset in reports:
            shard["lineage"] = reports[asset]
        (stage / "indicator-assets" / f"{asset}.json").write_bytes(encoded(shard))
    for study in CATALOG:
        sid = study["id"]
        rows = {asset: cells[sid] for asset, cells in cards.items()}
        (stage / "indicator-studies" / f"{sid}.json").write_bytes(
            encoded({**header, "study": sid, "clocks": clocks, "rows": rows})
        )
    (stage / "indicators.json").write_bytes(encoded(idx))
    return idx["build_id"]
