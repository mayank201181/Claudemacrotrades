"""Resolve the legacy Investing identifiers once, before any History downloads.

Only instruments with an explicit route can move. Unavailable benchmarks stay
searchable as metadata. Never infer a replacement from a name or a tenor alone.
"""
import os
from importlib import import_module

VENDOR = "Investing.com"
BLOCKED = "blocked: source refuses cloud IPs"
# Official tenors already published by the desk. Keep the official convention
# visible and the original curve unit (%). No fitted DE, CH or UK spot nodes.
NODES = {
    "US": ("US Treasury", (2, 5, 10, 30)),
    "JP": ("Japan MoF", (2, 5, 10, 30)),
    "AU": ("RBA", (2, 5, 10)),
    "CA": ("Bank of Canada", (2, 5, 10)),
    "NO": ("Norges Bank", (5, 10)),
    "SG": ("MAS", (2, 5, 10, 30)),
    "CN": ("ChinaBond", (2, 5, 10, 30)),
    "KR": ("AsianBondsOnline", (2, 5, 10, 30)),
    "ID": ("AsianBondsOnline", (5, 10, 30)),
    "PH": ("AsianBondsOnline", (2, 5, 10)),
    "TH": ("AsianBondsOnline", (2, 5, 10)),
    "HK": ("AsianBondsOnline", (2, 10)),
}
ALIASES = {f"{cc}{n}Y": f"CRV_{cc}_GOV_{n}Y" for cc, (_, terms) in NODES.items() for n in terms}
ADAPTERS = ("asia_benchmarks", "em_benchmarks", "europe_benchmarks", "malaysia_benchmarks", "listed_replacements")
EMPTY = dict(second="", second_symbol="", second_feed="", second_source_url="", second_source_note="")
NO_PREFIX = dict(prefix="", prefix_url="", prefix_note="")


def local_comparisons():
    # This is a local, explicit secondary comparison only. CI never contacts
    # the restricted provider, even if a local preference is inherited.
    return (os.environ.get("A64_LOCAL_INVESTING_COMPARISON") == "1"
            and not any(os.environ.get(k) for k in ("GITHUB_ACTIONS", "CI", "RUNNER_ENVIRONMENT")))


def _tokens(*values):
    return " ".join(dict.fromkeys(" ".join(values).split()))


def _alias(old, target):
    key = old["id"]
    if (old["sub_class"] != "Government" or old["unit"] != "bp" or
            target["source"] != NODES[key[:2]][0] or target["unit"] != "%" or
            target["tenor"] != key[2:] or target["sub_class"] != "Government curve"):
        raise ValueError("Unexpected government benchmark migration")
    # These labels describe the official node, not an individual cash bond.
    construction = {"US": "Treasury par", "JP": "JGB constant maturity",
                    "AU": "RBA F2 interpolated", "CN": "ChinaBond YTM"}.get(key[:2])
    if construction:
        target["name"] += " · " + construction
    if key.startswith("CA"):
        target["licence"] = "CanDeal DNA / Bank of Canada. Reference only. Confirm permission for commercial use."
    if key == "NO10Y":
        from .country_feed import SWEA
        target.update(second="Sveriges Riksbank", second_feed="swea", second_symbol="NOGVB10Y",
                      second_source_url=SWEA + "NOGVB10Y/1980-01-01",
                      second_source_note="SWEA international government bonds, NOGVB10Y (Refinitiv).",
                      convention="Norges Bank generic vs Refinitiv, exact fixing time and issue may differ")
    if key == "HK10Y":
        from .asia_benchmarks import route
        hk = {**old, **route(key)}
        target.update(hk_reference=hk, second=hk["source"], second_feed=hk["feed"],
                      second_symbol=hk["symbol"], second_source_url=hk["source_url"],
                      second_source_note=hk["source_note"], prefix=hk["source"],
                      prefix_url=hk["source_url"], prefix_note=hk["source_note"],
                      convention="ADB closing yield vs HKGB benchmark at 16:00 Hong Kong")
    target["aliases"] = _tokens(key, old["symbol"], target["aliases"], old["aliases"])
    target["retired_id"] = key
    target["legacy_symbol"] = old["symbol"]
    target["source_note"] += f" {key} (formerly {VENDOR} {old['symbol']}) now opens this official tenor in %."


def _direct(old, adapters, local):
    key = old["id"]
    spec = {**old, **EMPTY, **NO_PREFIX, "legacy_symbol": old["symbol"], "convention": ""}
    routes = [(m, m.route(key)) for m in adapters]
    active = [(m, change) for m, change in routes if change]
    if len(active) > 1:
        raise ValueError("Ambiguous instrument migration")
    if not active:
        reason = next((m.BLOCKED[key] for m in adapters if key in getattr(m, "BLOCKED", {})),
                      "No verified free daily benchmark matching this instrument.")
        spec.update(feed="source_blocked", source="No active feed",
                    source_note=f"{BLOCKED}. {VENDOR} {old['symbol']}. {reason}",
                    convention=reason)
    else:
        module, change = active[0]
        if not all(change.get(k) for k in ("source", "source_url", "source_note", "symbol", "feed")):
            raise ValueError("Incomplete source migration")
        spec.update(change)
        spec["extension"] = module.__name__.split(".")[-1]
        spec["source_note"] += f" Replaces {VENDOR} {old['symbol']}. No vendor bars were imported."
        if local and not spec["second"]:
            spec.update(second=VENDOR, second_symbol=old["symbol"], second_feed="investing",
                        second_source_url=old["source_url"], second_source_note=old["source_note"],
                        convention=spec["convention"] + " · Optional vendor comparison, cut may differ.")
    spec["aliases"] = _tokens(key, old["symbol"], old["aliases"], spec["aliases"])
    if spec["id"] != key or spec["unit"] != old["unit"] or spec["asset_class"] != old["asset_class"]:
        raise ValueError("Replacement must preserve instrument identity")
    return spec


def resolve(registry):
    """The output is the only registry used by the publication job."""
    rows = {r["id"]: dict(r) for r in registry}
    adapters = [import_module("." + name, __package__) for name in ADAPTERS]
    local = local_comparisons()
    for key, spec in list(rows.items()):
        if spec["feed"] != "investing":
            if spec["second_feed"] == "investing" and not local:
                spec.update(EMPTY)
                spec["convention"] = ""
            if spec["prefix"] == VENDOR:
                spec.update(NO_PREFIX)
            continue
        if key in ALIASES:
            _alias(spec, rows[ALIASES[key]])
            del rows[key]
        else:
            rows[key] = _direct(spec, adapters, local)
    if any(r["feed"] == "investing" or r["source"] == VENDOR or r["prefix"] == VENDOR
           or (not local and r["second_feed"] == "investing") for r in rows.values()):
        raise ValueError("Restricted source in the active registry")
    return list(rows.values())


def reconcile(specs, previous):
    """Only explicitly aliased, empty former slots may disappear on first publish."""
    keys = {s["id"] for s in specs}
    if not keys or len(keys) != len(specs):
        raise ValueError("Refuse to drop or duplicate a series")
    retired = {s["retired_id"]: s for s in specs if s.get("retired_id")}
    for key in previous.keys() - keys:
        prior, target = previous[key], retired.get(key)
        if (not target or ALIASES.get(key) != target["id"] or
                prior.get("source") != VENDOR or prior.get("symbol") != target["legacy_symbol"] or
                prior.get("rows") != 0 or prior.get("sha256") or prior.get("bytes") or
                prior.get("first") or prior.get("last") or prior.get("unit") != "bp" or
                prior.get("primary_first") or prior.get("prefix_last") or
                prior.get("asset_class") != "Rates" or prior.get("sub_class") != "Government" or
                not {key, prior["symbol"]} <= set(target["aliases"].split())):
            raise ValueError("Refuse to drop or duplicate a series")
    for spec in specs:
        prior = previous.get(spec["id"])
        if prior and prior.get("rows") and (spec.get("feed") == "source_blocked" or
                (spec.get("legacy_symbol") and prior.get("source") == VENDOR)):
            raise ValueError("Nonempty vendor history requires explicit source reconciliation")
