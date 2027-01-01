"""Validate the strict, derived-only schema and both views of the indicator cube."""

from datetime import date, timedelta
import re

from hybrid.audit_output import fields, numeric, read_json, require
from .feeds import CASH_ENERGY, YAHOO, assets as inventory
from .indicators import CATALOG, format_reading
from .indicator_publish import LIMIT, META_KEYS, build_token, confluence, leaders
from .indicator_retention import date_bounds
from .yield_feed import BONDS
from .real_rates import valid_moves
from .publish import TIMEFRAMES, encoded
from .release_clock import CLOCK_KEYS, clock_matches, row_clock


def output_paths(assets):
    return {"indicators.json"} | {f"indicator-assets/{asset}.json" for asset in assets} | {
        f"indicator-studies/{study['id']}.json" for study in CATALOG
    }


def integer(value, minimum=0):
    return type(value) is int and minimum <= value <= 1_000_000


def audit_cell(cell, study, observed):
    require(type(cell) is list and len(cell) == 6, "indicator cell length")
    reading, state, flags, ages, text, duration = cell
    require(state in (None, "bull", "bear", "neutral"), "indicator state")
    if reading is not None:
        low, high = study["bounds"]
        require(numeric(reading) and abs(reading) <= 1_000_000, "indicator reading must be a finite derived scalar")
        require(reading == round(reading, 6), "indicator reading exceeds published precision")
        require((low is None or reading >= low) and (high is None or reading <= high), "indicator reading out of bounds")
    require(type(ages) is list and len(ages) == len(study["flags"]), "indicator flag-age schema")
    require(all(a is None or integer(a) for a in ages), "indicator flag age")
    names = list(study["flags"])
    age_map = dict(zip(names, ages))
    require(type(flags) is list and all(type(f) is str and f in names for f in flags), "unknown indicator flag")
    require(len(flags) == len(set(flags)) and set(flags) == {f for f in names if age_map[f] == 0},
            "current flags disagree with event ages")
    require(duration is None if state is None else integer(duration, 1), "invalid indicator state duration")
    if not observed:
        require(state is None and reading is None and not flags and all(n is None for n in ages),
                "reading or flags without an observed bar")
    expected = format_reading(study["id"], reading, state, flags, age_map, duration)
    require(type(text) is str and text == expected, "indicator text differs from the canonical derived fields")


def audit_rows(rows, meta):
    require(type(rows) is dict and set(rows) == {s["id"] for s in CATALOG}, "indicator card coverage")
    for study in CATALOG:
        pair = rows[study["id"]]
        require(type(pair) is dict and set(pair) == set(TIMEFRAMES), "indicator timeframes")
        audit_cell(pair["D"], study, meta["daily"] is not None)
        audit_cell(pair["W"], study, meta["weekly"] is not None)


def audit_side(item, tally, meta, tf, retained):
    """The vote side must be the published strength's own sign. The running week has no published twin."""
    def aged(row):
        require(type(row["side"]) is int and row["side"] in (-1, 0, 1), "comparison side")
        require(row["side_age"] is None or integer(row["side_age"]) and 1 <= row["side_age"] <= 60, "comparison side age")

    if retained:
        require(item["side"] is None and item["side_age"] is None and item.get("now") is None, "retained comparison side")
        return
    aged(item)
    require(item["side"] == (tally["bull_raw"] > tally["bear_raw"]) - (tally["bull_raw"] < tally["bear_raw"]),
            "comparison side differs from the published votes")
    now = item.get("now")
    if tf == "W" and now is not None:
        keys = {"side", "side_age", "strength", "done", "through", "complete", "missing"}
        fields(now, keys, keys)
        aged(now)
        require(numeric(now["strength"]) and -100 <= now["strength"] <= 100 and type(now["complete"]) is bool
                and now["side"] == (now["strength"] > 0) - (now["strength"] < 0)
                and now["through"] == meta["daily"], "running week comparison")
        require(numeric(now["done"]) and -100 <= now["done"] <= 100 and integer(now["missing"]) and now["missing"] >= 0
                and (not now["complete"] or now["done"] == now["strength"]), "completed week comparison")


def audit_comparisons(path, idx, cells):
    """Accept only generation-matched comparisons, never arbitrary sidecars."""
    doc = read_json(path, 500_000)
    keys = {"schema", "build_id", "as_of", "rows"}
    fields(doc, keys, keys, ("rows",))
    require(type(doc["schema"]) is int and doc["schema"] == 1 and doc["build_id"] == idx["build_id"]
            and doc["as_of"] == idx["snapshot_utc"], "comparison generation")
    require(type(doc["rows"]) is dict and doc["rows"].keys() == cells.keys(), "comparison universe")
    for meta in idx["assets"]:
        asset = meta["id"]
        row = doc["rows"][asset]
        expected = dict(as_of=idx["snapshot_utc"], last_bar_date=meta["daily"],
                        sessions_behind=meta["sessions_behind"], status=meta["status"],
                        history_warning=bool(meta.get("historyWarning")), bar_note=meta.get("bar_note"))
        fields(row, {*expected, *TIMEFRAMES}, {*expected, *TIMEFRAMES}, TIMEFRAMES)
        require(all(type(row[k]) is type(v) and row[k] == v for k, v in expected.items()), "comparison clock")
        for tf, key, cap, floor in (("D", "daily", 1260, 252), ("W", "weekly", 260, 52)):
            item = row[tf]
            retained = bool(meta.get("retained"))
            if not retained and meta[key] is None:
                require(item is None, "comparison without observed bar")
                continue
            keys = {"net", "change_1", "change_5", "new", "ranks", "extension20"}
            if not retained:
                keys.add("prior_date")
            # Daily against weekly (31 Dec 2026). Releases before it carry none of these fields.
            if "side" in item:
                keys |= {"side", "side_age"} | ({"now"} if tf == "W" else set())
            fields(item, keys, keys, ("new", "ranks", "extension20", "now"))
            if "side" in item:
                audit_side(item, idx["confluence"][tf][asset], meta, tf, retained)
            prior = item.get("prior_date")
            require(prior is None or isinstance(prior, str) and
                    date.fromisoformat(prior) < date.fromisoformat(meta[key]), "comparison prior date")
            tally = idx["confluence"][tf][asset]
            net = tally["net"] if tally["available"] else None
            require(type(item["net"]) is type(net) and item["net"] == net, "comparison net")
            for delta in (item["change_1"], item["change_5"]):
                require(delta is None or (prior and type(delta) is int and net is not None
                        and -5 <= net - delta <= 5), "comparison change")
            active, ranked = [], set()
            if not retained:
                for study in CATALOG:
                    sid = study["id"]
                    cell = cells[asset][sid][tf]
                    if cell[2]:
                        active.append(sid)
                    if study["unit"] not in {"Pattern", "Direction", "Count"} and cell[0] is not None:
                        ranked.add(sid)
            require(item["new"] == active and type(item["ranks"]) is dict
                    and item["ranks"].keys() == ranked, "comparison study IDs")
            for pair in (item["extension20"], *item["ranks"].values()):
                require(type(pair) is list and len(pair) == 2, "comparison pair")
                pct, n = pair
                require(integer(n) and n <= cap and (pct is None or (numeric(pct) and n >= floor
                        and 0 <= pct <= 100)) and (not retained or n == 0), "comparison rank")


def audit_indicator_output(root, legacy, *, allow_legacy=False):
    from . import lineage

    path = root / "indicators.json"
    idx = read_json(path, LIMIT)
    fields(idx, "schema build_id as_of snapshot_utc studies assets confluence leaders",
           "schema build_id as_of snapshot_utc studies assets confluence leaders".split(),
           ("studies", "assets", "confluence", "leaders"))
    require(type(idx["schema"]) is int and idx["schema"] == 1 and isinstance(idx["build_id"], str)
            and re.fullmatch(r"[a-f0-9]{20}", idx["build_id"]), "indicator index schema or generation")
    require(idx["as_of"] == legacy["as_of"] and idx["snapshot_utc"] == legacy.get("snapshot_utc"),
            "indicator snapshot differs from legacy release")
    # Compare encoded catalogue to check flag key order, which defines each age vector.
    require(encoded(idx["studies"]) == encoded(CATALOG), "invalid indicator catalogue")
    require(type(idx["assets"]) is list and len(idx["assets"]) == len(legacy["assets"]), "indicator asset coverage")
    definitions = inventory()
    # Existing output may be audited before replacement. Only the old energy
    # IDs and their exact old display names are eligible in that read path.
    historical_names = {}
    if allow_legacy:
        definitions.update({sym: ("Commodities", info[0]) for sym,info in CASH_ENERGY.items()})
        historical_names = {"WTI": "WTI Crude", "BRENT": "Brent Crude", "NATGAS": "Natural Gas"}
    cells, clocks = {}, {}
    legacy_clock = allow_legacy and all("last_bar_date" not in a for a in legacy["assets"])
    keys = set() if legacy_clock else set(CLOCK_KEYS)
    sizes = []
    for meta, original in zip(idx["assets"], legacy["assets"]):
        asset = original["id"]
        require(type(meta) is dict and set(meta) - {"rate_move", "historyWarning", "retained", "bar_note", "underlying", "lineage_id", "input_change"} == {*META_KEYS, "weeklySession", *keys}
                and meta.get("bar_note") == original.get("bar_note"),
                "indicator asset metadata")
        require(valid_moves(meta, idx["snapshot_utc"]), "invalid rate comparison")
        if not allow_legacy or "underlying" in meta:
            require(meta.get("underlying") == YAHOO.get(asset, asset), "unrecognized underlying")
        clocks[asset] = row_clock(idx["as_of"], asset, meta["daily"], original.get("expected"))
        require(legacy_clock or clock_matches(meta, clocks[asset]), "indicator clock mismatch")
        if "historyWarning" in meta:
            require(asset in ("USDCNH", "AUDCNH") and meta["historyWarning"] is True, "invalid history warning")
        if "retained" in meta:
            require(asset in BONDS and meta["retained"] is True and original["status"] == "unavailable"
                    and original["barType"] == "unavailable" and original["daily"] is None and original["weekly"] is None
                    and meta["status"] == "stale" and meta["barType"] == "ohlc" and original["expected"]
                    and all(meta[k] == original[k] for k in ("id", "name", "group")), "invalid retained asset")
            date_bounds(meta, date.fromisoformat(original["expected"]))
            require(meta["weeklyStatus"] == ("stale" if meta["weekly"] else "unavailable"), "retained week claimed fresh")
        else:
            require(all(meta[key] == original.get(key) for key in META_KEYS), "indicator asset metadata differs")
        require(asset in definitions and meta["group"] == definitions[asset][0]
                and meta["name"] in (asset, definitions[asset][1], historical_names.get(asset, asset)), "unrecognized indicator asset metadata")
        if meta["weekly"] is None:
            require(meta["weeklySession"] is None, "weekly session without a bar")
        else:
            week, actual = date.fromisoformat(meta["weekly"]), date.fromisoformat(meta["weeklySession"])
            require(week - timedelta(days=6) <= actual <= week and actual <= date.fromisoformat(meta["daily"]),
                    "actual weekly closing session is outside its completed bar")
        card = root / "indicator-assets" / f"{asset}.json"
        shard = read_json(card, LIMIT)
        sizes.append(card.stat().st_size)
        fields(shard, {"schema", "build_id", "asset", "rows", "lineage", *keys},
               "schema build_id asset rows".split(), ("rows","lineage"))
        if "lineage" in shard or "lineage_id" in meta or "input_change" in meta:
            require(asset in lineage.SOVEREIGN and meta["daily"] and "lineage_id" in meta, "lineage scope")
            lineage.audit(shard.get("lineage"), meta, idx["snapshot_utc"] or idx["as_of"])
        elif not allow_legacy:
            require(asset not in lineage.SOVEREIGN or not meta["daily"], "missing sovereign lineage")
        require(legacy_clock or clock_matches(shard, clocks[asset]), "indicator shard clock mismatch")
        require(type(shard["schema"]) is int and shard["schema"] == 1 and shard["build_id"] == idx["build_id"]
                and shard["asset"] == asset, "indicator card identity")
        rows = shard["rows"]
        audit_rows(rows, meta)
        cells[asset] = rows

    for study in CATALOG:
        sid = study["id"]
        file = root / "indicator-studies" / (sid + ".json")
        shard = read_json(file, LIMIT)
        sizes.append(file.stat().st_size)
        fields(shard, "schema build_id study rows" + ("" if legacy_clock else " clocks"),
               "schema build_id study rows".split(), ("rows", "clocks"))
        require(legacy_clock or encoded(shard.get("clocks")) == encoded(clocks), "study clock mismatch")
        require(type(shard["schema"]) is int and shard["schema"] == 1 and shard["build_id"] == idx["build_id"]
                and shard["study"] == sid, "indicator study identity")
        expected = {a: rows[sid] for a, rows in cells.items()}
        require(encoded(shard["rows"]) == encoded(expected), "study shard differs from asset cards")
    for key in ("confluence", "leaders"):
        require(type(idx[key]) is dict and set(idx[key]) == set(TIMEFRAMES), "confluence timeframes")
    coverage, current = {}, {}
    for tf in TIMEFRAMES:
        counts = {a: confluence(rows, tf) for a, rows in cells.items()}
        if allow_legacy and all("underlying" not in a for a in idx["assets"]):
            for row in counts.values():
                row.pop("without_family")
        require(encoded(idx["confluence"][tf]) == encoded(counts), "invalid family tally")
        require(encoded(idx["leaders"][tf]) == encoded(leaders(idx["assets"], counts, tf)), "invalid indicator leaders")
        coverage[tf] = sum(c["available"] for c in counts.values())
        status = "status" if tf == "D" else "weeklyStatus"
        live_assets = [a["id"] for a in idx["assets"] if a[status] == "fresh"]
        current[tf] = {
            "fresh_assets": len(live_assets),
            "stale_assets": sum(a[status] == "stale" for a in idx["assets"]),
            "unavailable_assets": sum(a[status] == "unavailable" for a in idx["assets"]),
            "available_cells": sum(counts[a]["available"] for a in live_assets),
            "sortable_cells": sum(rows[tf][0] is not None for a in live_assets for rows in cells[a].values()),
            "flagging_cells": sum(len(counts[a]["fresh_studies"]) for a in live_assets),
        }
    require(build_token(idx, cells) == idx["build_id"], "indicator content hash mismatch")
    if (root / "ta_comparisons.json").is_file():
        audit_comparisons(root / "ta_comparisons.json", idx, cells)
    return {
        "indicator_studies": len(CATALOG),
        "indicator_cells_available": coverage,
        "indicator_fresh_coverage": current,
        "indicator_index_bytes": path.stat().st_size,
        "largest_indicator_shard_bytes": max(sizes),
    }
