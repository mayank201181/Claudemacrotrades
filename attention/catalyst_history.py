"""Optional five-session conditional history. No market data downloads here."""
from datetime import date
from functools import lru_cache
import json
from pathlib import Path

from . import forward
from .score import big_change

TABLE = Path(__file__).with_name("catalyst_history.json")
FIELDS = ("n", "median_sd", "up", "down", "read", "without_n", "without_median_sd",
          "base_n", "base_median_sd")


@lru_cache(maxsize=1)
def _load():
    with TABLE.open("rb") as f:
        raw = f.read(8_000_001)
    if len(raw) > 8_000_000:
        raise ValueError("Oversize history")
    table = json.loads(raw)
    if table["version"] != 1 or table["h"] != 5 or table["fields"] != list(FIELDS):
        raise ValueError("Wrong history edition")
    return table


def _unpack(values):
    if not isinstance(values, list):
        return None
    h = dict(zip(FIELDS, values, strict=True))
    for key in ("n", "up", "down", "without_n", "base_n"):
        if type(h[key]) is not int or h[key] < 0:
            return None
    if not h["n"] or h["up"] + h["down"] > h["n"]:
        return None
    for arm in ("", "without_", "base_"):
        value = h[arm + "median_sd"]
        if h[arm + "n"]:
            if not forward.number(value):
                return None
        elif value is not None:
            return None
    if h["read"] not in (*forward.READS, "neutral", "no baseline"):
        return None
    if (h["n"] < 20) != (h["read"] == "thin"):
        return None
    return h


def lookup(row, number, day):
    """Exact C13 primary outcome, direction, band and single catalyst. No pooling fallback."""
    if type(number) is not int or not 1 <= number <= 7:
        return None
    try:
        table = _load()
        if date.fromisoformat(table["as_of"]) > date.fromisoformat(str(day)):
            return None
        catalog = forward.load_table()
        if not catalog:
            return None
        item = forward.resolve(row, catalog)
        role, unit = next(forward._roles(item, catalog))
        parts = forward.group(item, role, unit)
        change = item["x"].get("change_only")
        if parts[-1] == "<60" and not change:
            # Low-score desk seats can have a calendar hit without being
            # part of the reading-change replay. CFTC has its own cohort.
            if not big_change(item):
                return None
            change = True
        if change:
            parts = (*parts[:-1], "change")
        bucket = table["cells"].get(forward.key(parts))
        if not bucket:
            return None
        result = _unpack(bucket.get(str(number)))
        return dict(result, as_of=table["as_of"], role=role, unit=unit) if result else None
    except (OSError, KeyError, IndexError, TypeError, ValueError, AttributeError, StopIteration,
            OverflowError, RecursionError):
        return None
