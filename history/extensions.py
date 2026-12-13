"""Discover reviewed History feed modules installed beside the core readers."""
import re
from importlib import import_module
from importlib.util import find_spec

from . import catalog, replacements

MODULES = ("curves", "swap_curves", "forwards", "forward_prints")


def adapter(name):
    if name not in MODULES and name not in replacements.ADAPTERS:
        raise ValueError("Unknown History adapter")
    return import_module("." + name, __package__)


def universe():
    rows = catalog.universe()
    seen = {row["id"] for row in rows}
    for name in MODULES:
        if find_spec("." + name, __package__) is None:
            continue
        for item in adapter(name).universe():
            if name in ("forwards", "forward_prints") and not (
                    item["sub_class"] == "TRADED" and item["unit"] == "pips" and
                    re.fullmatch(r"FWD_[A-Z]{6}_(?:1W|2W|1M|3M|6M|1Y)_[BOT]", item["id"])):
                raise ValueError("Forward series must identify a published fixing or traded print")
            if item["id"] in seen or not item.get("source_url"):
                raise ValueError("Ambiguous or untraceable History series")
            seen.add(item["id"])
            rows.append(dict(item, extension=name))
    return replacements.resolve(rows)
