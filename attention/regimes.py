"""Optional, observation-dated C15 history on already selected desk rows.

The checked-in table contains pooled history, indexed by the same seven fields
as C13. Only evidence verified on the original alert date can produce a note.
Neither the C11 score nor the C14 candidate universe depends on this module.
"""
from datetime import date, datetime
import json
import os
from pathlib import Path
import re

from . import forward, regime_conditions, regime_inputs
from .desk import SGT

TABLE = Path(__file__).with_name("regime_table.json")
MAX_BYTES = 64_000
LABELS = {
    "vix": {"lt15": "VIX below 15", "15to25": "VIX 15–25", "gt25": "VIX above 25"},
    "vix_med": {"below": "VIX below 1y median", "above": "VIX at or above 1y median"},
    "fxvol": {s: f"G10 1m realised vol · {s} third" for s in ("bottom", "middle", "top")},
    "ratesvol": {s: f"US 10y 1m realised vol · {s} third" for s in ("bottom", "middle", "top")},
    "usd": {"above": "DXY at or above 200d mean", "below": "DXY below 200d mean"},
    "drawdown": {"gt10": "S&P 500 over 10% off 1y high", "le10": "S&P 500 within 10% of 1y high"},
    "curve": {"normal": "US 2s10s flat or positive", "inverted": "US 2s10s inverted"},
}
CATALYST = {"1": "central bank event", "2": "policy data", "3": "seasonal shift",
            "4": "MA5 turn", "5": "peer turn", "6": "change into event", "7": "run-up"}
FIELDS = {"series", "cut", "family", "state", "test", "last_entry", "n", "dates", "median", "read", "beats", "comparable"}
BAD = (ValueError, TypeError, IndexError, KeyError, AttributeError, OSError, RecursionError, ArithmeticError)


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate field")
    return obj


def _valid(arm, side):
    if (type(arm) is not dict or set(arm) != FIELDS or
            any(type(arm[k]) is not int for k in ("n", "dates", "beats", "series", "cut")) or
            type(arm["comparable"]) is not bool or
            not (0 < arm["cut"] and 0 < arm["series"] and 20 <= arm["dates"] <= arm["n"] <= 10**7)
            or not 475 < arm["beats"] <= 500 or not forward.number(arm["median"])
            or not 0 < abs(arm["median"]) < 1e6
            or arm["read"] != ("continuation" if side * arm["median"] > 0 else "reversal")):
        return False
    test = arm["test"]
    if test == "all":
        return arm["comparable"]
    if test in ("i3+", "e3+"):
        return True
    return bool(re.fullmatch(r"[ie][1-7](?:\+[1-7])?", test)) and (
        len(test) == 2 or test[1] < test[3])


def decode(raw):
    if len(raw) > MAX_BYTES:
        raise ValueError("Oversized history")
    table = json.loads(raw, object_pairs_hook=_unique)
    if (type(table) is not dict or set(table) != {"v", "as_of", "cells"}
            or type(table["v"]) is not int or table["v"] != 1
            or type(table["cells"]) is not dict or not table["cells"]
            or date.fromisoformat(table["as_of"]).isoformat() != table["as_of"]):
        raise ValueError("Invalid C15 header")
    for key, entries in table["cells"].items():
        tab, metric, signal, side, role, unit, band = key.split("|")
        if (tab not in forward.TABS or not metric or not signal or side not in ("1", "-1")
                or role not in forward.ROLES or unit not in forward.UNITS or band not in forward.BANDS[1:]
                or (role == "joint") != (unit == "% strike") or type(entries) is not list or not entries):
            raise ValueError("Invalid C13 group")
        seen = set()
        for arm in entries:
            if (not _valid(arm, int(side)) or not "2005-01-01" <= arm["last_entry"] <= table["as_of"]
                    or date.fromisoformat(arm["last_entry"]).isoformat() != arm["last_entry"]):
                raise ValueError("Invalid C15 summary")
            identity = arm["family"], arm["state"], arm["test"]
            if identity in seen or not all(type(k) is str and k for k in identity):
                raise ValueError("Duplicate or invalid condition")
            seen.add(identity)
    return table


def _candidates(row, table, as_of, inputs):
    fwd = row["fwd"]
    forward.validate(fwd, as_of)
    for outcome in (fwd, *fwd.get("others", [])):
        role, unit, side = (outcome[k] for k in ("role", "unit", "direction"))
        key = forward.group(row, role, unit)
        if (key[3] != side or key[-1] != outcome["band"] or not outcome["n"]
                or outcome["as_of"] < table["as_of"]):
            continue
        entries = table["cells"].get(forward.key(key))
        if not entries:
            continue
        known = regime_conditions.known_day(row, outcome, as_of)
        if not known or known.isoformat() < table["as_of"]:
            continue
        for arm in entries:
            # Unavailable states and exact exclusions deliberately stay silent.
            if (arm["state"] in LABELS.get(arm["family"], {}) and not arm["test"].startswith("e")
                    and regime_conditions.matches(row, outcome, arm["test"], known, as_of, inputs)):
                yield arm, role, known


def _note(row, options, as_of):
    # Never sort by the size of the return or the shuffle percentile. Suppress
    # conflicting reads on one outcome. A note always names one specific leg.
    choices = {}
    for arm, role, known in options:
        choices.setdefault(role, []).append((arm, role, known))
    usable = [x for group in choices.values() if len({x[0]["read"] for x in group}) == 1 for x in group]
    if not usable:
        return None
    def priority(item):
        a, role, _ = item
        return (a["test"] != "all", not a["comparable"], -a["dates"], -a["n"], a["cut"], a["test"], role)

    arm, role, known = min(usable, key=priority)
    if role in ("leg_a", "leg_b"):
        symbol = row["x"][role[-1]]
        if not re.fullmatch(r"[A-Za-z0-9_ ./-]{1,40}", symbol):
            return None
        target = f"Leg {role[-1].upper()} · {symbol}"
    elif role == "joint":
        target = "Weaker signed leg"
    elif role == "own":
        target = "Similar H4 rows at bar close" if row["x"].get("frame") == "H4" else "Similar rows"
    else:
        return None
    test = arm["test"]
    condition = "" if test == "all" else ("3+ catalysts" if test == "i3+" else
                                          " + ".join(CATALYST[k] for k in test[1:].split("+")))
    if not arm["comparable"]:
        condition += " · thin comparator"
    return {"as_of": as_of, "known_date": known.isoformat(), "regime": LABELS[arm["family"]][arm["state"]],
            "outcome": target, "condition": condition,
            **{k: arm[k] for k in ("median", "n", "dates", "read", "last_entry")}}


def annotate(doc, peers, root, feeds, data):
    """Return the original object on any missing dependency or absent match."""
    if os.environ.get("ATTENTION_REPLAY") == "1":
        return doc
    try:
        now = datetime.fromisoformat(doc["built_at"])
        as_of = date.fromisoformat(doc["as_of"])
        if now.tzinfo is None or now.astimezone(SGT).date() != as_of:
            return doc
        with TABLE.open("rb") as stream:
            table = decode(stream.read(MAX_BYTES+1))
        if table["as_of"] > doc["as_of"]:
            return doc
        inputs = dict(data or {}, peer_rows=peers, now=now)
        matches = {}
        for i, row in enumerate(doc["rows"]):
            try:
                options = list(_candidates(row, table, as_of, inputs))
                if options:
                    matches[i] = options
            except BAD:
                continue
        if not matches:
            return doc
        families = {a["family"] for options in matches.values() for a, _, _ in options}
        lookup = regime_inputs.load(root, feeds, families, now)
        rows = list(doc["rows"])
        changed = False
        for i, options in matches.items():
            try:
                selected = [x for x in options if lookup(x[0]["family"], x[2]) == x[0]["state"]]
                note = _note(rows[i], selected, table["as_of"])
                if note:
                    rows[i] = dict(rows[i], regime=note)
                    changed = True
            except BAD:
                continue
        return dict(doc, rows=rows) if changed else doc
    except BAD:
        return doc
