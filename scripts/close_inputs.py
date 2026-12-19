"""Select only the final, published NY17 FX observation from each native calculation."""
import csv
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

from scripts.close_receipt import clean_day, stage
from scripts.freshness import ISO, PRIMARY

NY_SOURCE = {"ny17-dukascopy": "duka", "ny17-yahoo": "yahoo", "ny17-cross": "cross",
             "ny17-technicals": "technicals"}


def pair(symbol):
    return isinstance(symbol, str) and symbol[:3] in ISO and symbol[3:] in ISO and symbol[:3] != symbol[3:]


def manifest(tab, doc):
    """Map published ids to true close dates, not file as_of or weekly labels."""
    rows = {}
    if tab == "technicals":
        raw, field, stamp = doc["assets"], "id", "daily"
    elif tab == "drivers":
        raw, field, stamp = doc["targets"], "key", "last_date"
    else:
        raw, field, stamp = doc["universe"], "symbol", "last_date"
    for r in raw:
        symbol, day = r[field], r.get(stamp)
        if not pair(symbol):
            continue
        if symbol in rows or (day is not None and not clean_day(day)):
            raise ValueError("duplicate pair or invalid date")
        if tab == "technicals":
            source = "technicals" if r.get("group", "").startswith("FX") and not r.get("retained") else "excluded"
            stale = r.get("status") != "fresh"
        elif tab == "drivers":
            source = "yahoo" if day and day == doc.get("input_dates", {}).get(symbol) else "excluded"
            stale = source == "excluded"
        else:
            c = r.get("fx_coverage") or {}
            source = NY_SOURCE.get(c.get("latest_source"), "excluded")
            if (r.get("asset_class") != "fx" or r.get("fx_history") != "ny17-v1" or c.get("last_date") != day
                    or r.get("status") not in {"ok", "stale"}):
                source = "excluded"
            stale = r.get("stale") is not False or r.get("status") != "ok"
        rows[symbol] = (day, source, stale)
    return rows


def public(tab, folder, root=None, levels=None):
    """Select the same files and loaders as each tab. No latest intraday marks."""
    body = (folder / PRIMARY[tab]).read_bytes()
    doc = json.loads(body)
    if tab == "technicals":
        from technicals.publish import load_frames
        with (root / "coverage.csv").open(newline="", encoding="utf-8") as f:
            coverage = {r["asset"]: r for r in csv.DictReader(f)}
    elif tab == "hybrid":
        from hybrid.a42.series import read_series
    elif tab == "vol":
        from vol import engine
    elif tab == "drivers":
        from drivers_live.build import FX_NATIVE_FROM, YAHOO
    else:
        raise ValueError("unknown primary")
    rows = {}
    for symbol, (day, source, stale) in manifest(tab, doc).items():
        close = None
        if day and source != "excluded":
            try:
                if tab == "technicals":
                    s = load_frames(root, coverage[symbol])["D"]["close"]
                elif tab == "hybrid":
                    s = read_series(root / "series", symbol).loc[:doc["as_of"]]
                elif tab == "vol":
                    s = engine._book(root / "vol", {"symbol": symbol}, engine.day(doc["as_of"]))["close"]
                else:
                    if day < FX_NATIVE_FROM.isoformat() or not YAHOO[symbol][1].endswith("=X"):
                        raise ValueError("not an observed NY close")
                    s = levels[symbol]
                if str(s.index[-1])[:10] == day and math.isfinite(s.iloc[-1]) and s.iloc[-1] > 0:
                    close = float(s.iloc[-1])
            except Exception:
                pass  # One absent or inconsistent private file must stay blank.
        rows[symbol] = (day, source, stale, close)
    stage(tab, sha256(body).hexdigest(), rows)


def history(specs, latest, selected, results):
    """After private index acceptance, take only unmasked primary closes."""
    rows = {}
    for spec, item, result in zip(specs, latest["series"], results, strict=True):
        key = spec["id"]
        if not pair(key) or spec.get("asset_class") != "FX" or spec.get("feed") not in {"duka", "nyhour", "cross"}:
            continue
        if item["id"] != key or key in rows:
            raise ValueError("inconsistent historical id")
        source = "yahoo" if spec["feed"] == "nyhour" else spec["feed"]
        day = item.get("last") or None
        data, value = selected.get(key), None
        stale = bool(item.get("stale") or "failure" in result or item.get("failure_code"))
        # As in history.accuracy_fx._first, fail closed for an unknown prefix boundary.
        first = max(item.get("primary_first") or "", (item.get("prefix_last") or "") + " ")
        if item.get("prefix") and first == " ":
            first = item.get("splice") or "~"
        if (day and day >= first
                and not any(q["date"] == day and q["action"] == "quarantine" for q in item.get("quarantine", ()))
                and data and data["d"] and data["d"][-1] == day and len(data["c"]) == len(data["d"])
                and "failure" not in result and not item.get("failure_code")):
            candidate = data["c"][-1]
            if type(candidate) in (float, int) and math.isfinite(candidate) and candidate > 0:
                value = candidate
        rows[key] = (day, source, stale, value)
    stage("history", latest["run"], rows)


if __name__ == "__main__":
    try:
        public(sys.argv[1], Path("out"), Path(sys.argv[2]))
    except Exception:
        sys.exit("NY17 input unavailable")
