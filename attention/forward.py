"""C13 descriptive forward outcomes. Standard library only.

The table is an aggregate across instruments in the same row type, direction,
score band and quote unit. It contains no price history or baseline. A missing
or invalid table must never prevent an attention edition from publishing.
"""
from __future__ import annotations

from bisect import bisect_right
from datetime import date, datetime, timezone
from functools import lru_cache
from http.client import HTTPException
import json
import math
import os
from pathlib import Path
from urllib.request import Request, urlopen

HORIZONS = (2, 5, 10)
BANDS = ("<60", "60-75", "75-90", "90-95", "95-99", "99-100")
READS = ("thin", "nothing", "continuation", "reversal")
TABS = {"technicals", "trend", "analogs", "cftc", "countries", "scanner", "moves", "hybrid"}
ROLES = {"own", "fx", "equity", "yield", "commodity", "joint", "leg_a", "leg_b"}
RAW = "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades/attention-data/forward_table.json"
LOCAL = Path(__file__).with_name("forward_table.json")
MAX_BYTES = 8_000_000
# Columns in the compact aggregate. The first four returns are in horizon
# sigma, the next four are % or bp. No vendor observations are serialized.
STATS = ("mean", "median", "mfe", "mae", "mean_raw", "median_raw", "mfe_raw", "mae_raw")
COUNTS = ("n", "up", "down")
PACKED = (*COUNTS, *STATS, "first_n", "first_med", "second_med", "read")
UNITS = ("%", "bp", "% strike")


def number(x):
    return type(x) in (int, float) and math.isfinite(x)


def band(score):
    if number(score) and 0 <= score <= 100:
        return BANDS[bisect_right((60, 75, 90, 95, 99), score)]
    return None


def metric(row):
    tab, x = row["tab"], row["x"]
    if tab == "technicals":
        return x["frame"] + "." + x["study"]
    if tab == "cftc":
        return x["group"]
    if tab == "countries":
        return (x.get("indicator") or row["id"].split("|", 1)[1]) + "." + x["metric"]
    if tab == "hybrid":
        return "rho" if x["original_signal"] == "rho_flip" else x["pctl_metric"]
    if tab == "scanner":
        return x["study"]
    if tab == "moves":
        return "1D"
    return x["metric"]


def direction(row, role="own"):
    """Favourable side in the outcome's own quote. Zero means use up by convention."""
    tab, signal, x = row["tab"], row["signal"], row["x"]
    if role in ("leg_a", "leg_b"):
        return x["adir" if role == "leg_a" else "bdir"]
    if tab in ("analogs", "vol"):
        return 0
    if x.get("direction") in (-1, 0, 1):
        return int(x["direction"])
    if signal == "FLIP" and tab == "hybrid":
        return {"correl_rise": 1, "correl_fall": -1}.get(x.get("original_signal"), 0)
    if signal == "FLIP" and tab == "cftc":
        rank = {"short": -1, "long": 1, "bottom decile": -1, "middle": 0, "top decile": 1}
        old, _, new = (x.get("flip") or "").partition(" to ")
        return 1 if rank[new] > rank[old] else -1
    if signal == "FLIP" and tab == "trend":
        if x["metric"] == "vix":
            return 0
        if x["metric"] == "tm1":
            states = ["STRONG_DOWN", "DOWN", "NEUTRAL", "UP", "STRONG_UP"]
            tm = x["tm1"]
            up = states.index(tm["state"]) > states.index(tm["previous"])
            return (1 if up else -1) * (-1 if x["cls"] == "rates" else 1)
        # The ATR distance can be negative while momentum recovers from
        # -2 to -1. Only use the state transition or a dated legacy sign.
        raise ValueError("Trend transition missing")
    if tab == "technicals" and x["study"] in ("adx", "contraction") and not x.get("event"):
        return 0
    if signal == "CONFLUENCE":
        return 1 if x["lead_pctl"] > 50 else -1
    side = {"HIGH": 1, "LOW": -1, "EXTREME HIGH": 1, "EXTREME LOW": -1,
            "SURGE": 1, "DROP": -1}.get(signal, 0)
    if tab == "scanner" and x["study"] == "CFTC":
        if x["instrument"].startswith(("USD", "UST")):
            side = -side
    return side


def group(row, role, unit, side=None):
    """Single contract for table creation and lookup, including opposite flips."""
    return (row["tab"], metric(row), row["signal"], side if side is not None else direction(row, role),
            role, unit, band(row["score"]) if "score" in row else row["band"])


def key(parts):
    return "|".join(map(str, parts))


def _roles(row, table):
    x, tab = row["x"], row["tab"]
    if tab == "countries":
        indicator = x.get("indicator") or row["id"].split("|", 1)[1]
        if indicator == "fao_food_price_index":
            yield "commodity", "%"
        else:
            yield "fx", "%"
            yield "equity", "%"
            if indicator in table["yields"]:
                yield "yield", "bp"
    elif tab == "hybrid":
        yield "joint", "% strike"
        for field in ("a", "b"):
            unit = table["basis"][tab].get(x.get(field))
            if unit:
                yield "leg_" + field, unit
    else:
        unit = table["basis"].get(tab, {}).get(x["instrument"])
        if unit:
            yield "own", unit


def _expand(values, joint):
    if values is None:
        values = [0, 0, 0, *([None] * len(STATS)), 0, None, None, 0] + ([0] if joint else [])
    if type(values) is not list or len(values) != len(PACKED) + int(joint):
        raise ValueError("Wrong forward column count")
    h = dict(zip(PACKED, values))
    if type(h["read"]) is not int or not 0 <= h["read"] < len(READS):
        raise ValueError("Invalid forward read")
    h["read"] = READS[h["read"]]
    if joint:
        h["hits"] = values[-1]
    if not all(_count(h[k]) for k in COUNTS):
        raise ValueError("Invalid packed counts")
    h["share_up"] = round(100 * h["up"] / h["n"], 2) if h["n"] else None
    return h


def _count(v):
    return type(v) is int and 0 <= v <= 100_000_000


def _check_h(h, joint):
    fields = {*PACKED, "share_up"} | ({"hits"} if joint else set())
    if (not isinstance(h, dict) or set(h) != fields or h["read"] not in READS
            or not all(_count(h[k]) for k in (*COUNTS, "first_n"))
            or h["up"] + h["down"] > h["n"] or h["first_n"] > h["n"]
            or (h["n"] < 20) != (h["read"] == "thin")
            or (joint and (not _count(h["hits"]) or h["hits"] > h["up"]))):
        raise ValueError("Invalid forward counts")
    n = h["n"]
    if not all(number(h[k]) if n else h[k] is None for k in STATS):
        raise ValueError("Invalid forward estimate")
    if n and (min(h["mfe"], h["mfe_raw"]) < 0 or max(h["mae"], h["mae_raw"]) > 0):
        raise ValueError("Invalid excursion sign")
    for k, size in (("first_med", h["first_n"]), ("second_med", n - h["first_n"])):
        if not (number(h[k]) if size else h[k] is None):
            raise ValueError("Invalid chronological split")
    if h["share_up"] != (round(100 * h["up"] / n, 2) if n else None):
        raise ValueError("Invalid share up")


def _regime_dates(observed, as_of):
    if (type(observed) is not dict or not observed or not observed.keys() <= {"VIX", "US10Y"}
            or any(type(s) is not str or date.fromisoformat(s).isoformat() != s or s > as_of
                   for s in observed.values())):
        raise ValueError("Invalid historical regime dates")


def _regime_paths(split, counts, observed):
    # Each horizon has three [n, median σ] pairs per independent axis.
    # The residual n is unclassified. All subsets must shrink with horizon.
    if type(split) is not list or len(split) != len(HORIZONS):
        raise ValueError("Invalid regime horizons")
    previous = None
    for n, values in zip(counts, split):
        if type(values) is not list or len(values) != 12:
            raise ValueError("Invalid regime columns")
        sizes = []
        for axis, offset in (("VIX", 0), ("US10Y", 6)):
            classified = 0
            for i in range(offset, offset + 6, 2):
                size, median = values[i:i+2]
                if not _count(size) or not (number(median) and abs(median) < 1e6 if size else median is None):
                    raise ValueError("Invalid regime count or median")
                classified += size
                sizes.append(size)
            if classified > n or (classified and axis not in observed):
                raise ValueError("Invalid regime coverage")
            sizes.append(n - classified)
        if previous and any(x > y for x, y in zip(sizes, previous)):
            raise ValueError("Inconsistent regime windows")
        previous = sizes


def validate(fwd, as_of=None, *, nested=False):
    """Whitelist the optional field recursively before it reaches a public file."""
    required = {"h2", "h5", "h10", "n", "read", "role", "unit", "direction", "band", "as_of"}
    optional = {"regimes"} if nested else {"regimes", "others"}
    if not isinstance(fwd, dict) or set(fwd) - required - optional or required - set(fwd):
        raise ValueError("Unknown or missing forward fields")
    if (fwd["unit"] not in UNITS or type(fwd["role"]) is not str or fwd["role"] not in ROLES
            or fwd["band"] not in BANDS or type(fwd["as_of"]) is not str
            or (fwd["unit"] == "% strike") != (fwd["role"] == "joint")
            or type(fwd["direction"]) is not int or fwd["direction"] not in (-1, 0, 1)
            or date.fromisoformat(fwd["as_of"]).isoformat() != fwd["as_of"]
            or (as_of and fwd["as_of"] > str(as_of))):
        raise ValueError("Invalid forward identity")
    for days in HORIZONS:
        _check_h(fwd[f"h{days}"], fwd["role"] == "joint")
    if not _count(fwd["n"]) or fwd["n"] != fwd["h5"]["n"] or fwd["read"] != fwd["h5"]["read"]:
        raise ValueError("Wrong default horizon")
    if "regimes" in fwd:
        split = fwd["regimes"]
        if type(split) is not dict or set(split) != {"observed", "paths"}:
            raise ValueError("Invalid regime outcome")
        _regime_dates(split["observed"], fwd["as_of"])
        _regime_paths(split["paths"], [fwd[f"h{h}"]["n"] for h in HORIZONS], split["observed"])
    others = fwd.get("others", [])
    if type(others) is not list or len(others) > 2:
        raise ValueError("Unexpected outcomes")
    seen = {fwd["role"]}
    for outcome in others:
        validate(outcome, as_of, nested=True)
        if (outcome["role"] in seen or outcome["band"] != fwd["band"]
                or outcome["as_of"] != fwd["as_of"]
                or ("regimes" in outcome and "regimes" in fwd
                    and outcome["regimes"]["observed"] != fwd["regimes"]["observed"])):
            raise ValueError("Mixed forward editions")
        seen.add(outcome["role"])


def validate_table(table):
    if (type(table) is not dict or set(table) - {"regimes"} != {"v", "as_of", "cells", "basis", "yields", "signs"}
            or type(table["v"]) is not int or table["v"] != 1
            or type(table["basis"]) is not dict or not table["basis"].keys() <= TABS
            or type(table["yields"]) is not list or not all(type(i) is str for i in table["yields"])
            or type(table["signs"]) is not dict
            or not all(type(v) is int and abs(v) <= 1 for v in table["signs"].values())
            or type(table["as_of"]) is not str
            or type(table["cells"]) is not dict or not table["cells"]
            or date.fromisoformat(table["as_of"]).isoformat() != table["as_of"]):
        raise ValueError("Invalid forward table")
    if "regimes" in table:
        split = table["regimes"]
        if (type(split) is not dict or set(split) != {"observed", "cells"}
                or type(split["cells"]) is not dict or split["cells"].keys() != table["cells"].keys()):
            raise ValueError("Invalid regime table")
        _regime_dates(split["observed"], table["as_of"])
    for assets in table["basis"].values():
        if type(assets) is not dict or not all(u in ("%", "bp") for u in assets.values()):
            raise ValueError("Invalid instrument units")
    for name, values in table["cells"].items():
        tab, study, signal, side, role, unit, bucket = name.split("|")
        if (tab not in TABS or not study or not signal or side not in ("-1", "0", "1")
                or role not in ROLES or unit not in UNITS or bucket not in BANDS
                or (unit == "% strike") != (role == "joint")
                or type(values) is not list or len(values) != 3):
            raise ValueError("Invalid forward cell")
        for v in values:
            _check_h(_expand(v, role == "joint"), role == "joint")
        if "regimes" in table:
            _regime_paths(split["cells"][name], [v[0] if v else 0 for v in values], split["observed"])
    return table


def _decode(data):
    if len(data) > MAX_BYTES:
        raise ValueError("Oversized forward table")
    return validate_table(json.loads(data))


@lru_cache(maxsize=1)
def load_table():
    """One optional, bounded, keyless read per live build. Offline tests use the snapshot."""
    tables = []
    try:
        tables.append(_decode(LOCAL.read_bytes()))
    except (OSError, ValueError, TypeError, OverflowError, RecursionError):
        pass
    if (os.environ.get("GITHUB_ACTIONS") == "true" and os.environ.get("GITHUB_REF") == "refs/heads/main"
            and os.environ.get("GITHUB_REPOSITORY") == "mayank201181/Claudemacrotrades"):
        try:
            with urlopen(Request(RAW, headers={"Cache-Control": "no-cache"}), timeout=6) as response:
                tables.append(_decode(response.read(MAX_BYTES + 1)))
        except (OSError, ValueError, TypeError, OverflowError, HTTPException, RecursionError):
            pass
    today = datetime.now(timezone.utc).date().isoformat()
    return max((t for t in tables if t["as_of"] <= today),
               key=lambda t: (t["as_of"], "regimes" in t), default=None)


def legacy_key(row):
    """Identify one old transition. A new date must never borrow its side."""
    return key((row["tab"], row["id"], row["obs_date"], metric(row), row["signal"], row["score"]))


def resolve(row, table):
    """Recover the public pre-C13 transition, without inferring it from today's level."""
    if "direction" not in row["x"] and row["tab"] == "trend" and row["signal"] == "FLIP":
        side = table["signs"].get(legacy_key(row))
        if side is not None:
            return dict(row, x=dict(row["x"], direction=side))
    if (row["tab"] == "technicals" and row["signal"] in ("NEW", "RARE EVENT")
            and "direction" not in row["x"]):
        x = row["x"]
        side = table["signs"][x["study"] + "." + x["event"]]
        return dict(row, x=dict(x, direction=side))
    return row


def lookup(row, table=None, *, as_of=None):
    """Resolve a C11 row without changing it. Empty samples retain n=0, never a zero return."""
    if isinstance(row, dict) and row.get("tab") == "vol":
        return None  # IV and straddle/range moves have no directional spot-return mapping.
    if table is None:
        table = load_table()
    if not table or (as_of and table["as_of"] > str(as_of)):
        return None
    outcomes = []
    try:
        row = resolve(row, table)
        for role, unit in _roles(row, table):
            parts = group(row, role, unit)
            if parts[-1] not in BANDS:
                return None
            values = table["cells"].get(key(parts), (None, None, None))
            result = {f"h{h}": _expand(v, role == "joint") for h, v in zip(HORIZONS, values)}
            result.update(n=result["h5"]["n"], read=result["h5"]["read"], as_of=table["as_of"],
                          band=parts[-1], role=role, unit=unit, direction=parts[3])
            if "regimes" in table and key(parts) in table["regimes"]["cells"]:
                split = table["regimes"]
                result["regimes"] = dict(observed=split["observed"], paths=split["cells"][key(parts)])
            outcomes.append(result)
        if not outcomes:
            return None
        fwd = outcomes[0]
        if len(outcomes) > 1:
            fwd["others"] = outcomes[1:]
        validate(fwd, as_of)
        return fwd
    except (KeyError, IndexError, TypeError, AttributeError, ValueError, OverflowError, ZeroDivisionError):
        return None


def attach(rows, as_of):
    """Keep selection and the original observation untouched, including for older readers."""
    if os.environ.get("ATTENTION_REPLAY") == "1" or not rows:
        return rows
    table = load_table()
    if not table:
        return rows
    out = []
    for row in rows:
        fwd = lookup(row, table, as_of=as_of)
        out.append(dict(row, fwd=fwd) if fwd else row)
    return out


def check_refresh(path, prior):
    """A failed or regressed rebuild must leave the published aggregate intact."""
    candidate = _decode(Path(path).read_bytes())
    if candidate["as_of"] > datetime.now(timezone.utc).date().isoformat():
        raise ValueError("Future table date")

    def counts5(table):
        counts = {tab: 0 for tab in TABS}
        for label, series in table["cells"].items():
            counts[label.partition("|")[0]] += series[1][0] if series[1] else 0
        return counts

    counts = counts5(candidate)
    if not all(counts.values()):
        raise ValueError("Incomplete sources")
    for old in (LOCAL, Path(prior)):
        if not old.is_file():
            continue
        previous = _decode(old.read_bytes())
        if previous["as_of"] > candidate["as_of"]:
            raise ValueError("Out-of-order forward refresh")
        # A chart-only fallback can silently lose years of public history.
        # Preserve the prior edition on a material loss of source coverage.
        lost = [tab for tab, n in counts5(previous).items() if counts[tab] < .75 * n]
        if lost:
            raise ValueError("Forward history shrank by over 25%: " + ", ".join(sorted(lost)))
    print("Forward table", candidate["as_of"], "5d outcomes", counts)
