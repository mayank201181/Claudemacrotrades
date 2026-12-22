"""The public boundary. Validate the complete directory before Git sees it."""
from __future__ import annotations

from base64 import b64decode
from datetime import date
from hashlib import sha256
import json
import math
from pathlib import Path
import re

import numpy as np
import pandas as pd

from . import packed, regimes
from .paths import BASKET, HORIZONS, RISK


SYMBOL = re.compile(r"[A-Z0-9_]{1,32}")
CREDIT = frozenset(("USIG", "USHY", "BAA10Y", "BAA20Y", "BAA_AAA"))
LIMIT = 20_000_000
DISABLED = {"git": {"deploymentEnabled": False}}
SCHEMA = 1


def require(ok, message):
    if not ok:
        raise ValueError(message)


def encode(data):
    return (json.dumps(data, sort_keys=True, allow_nan=False, ensure_ascii=False,
                       separators=(",", ":"))+"\n").encode()


def context(basket, pages):
    """Small, public comparison for the shared digest. No client portfolio state."""
    ends = [j for group in basket["groups"].values() for method in group.values()
            for j,_,_ in method["60"]["refs"]]
    dates = sorted(set(ends))
    out = dict(appearances=len(ends), distinct=len(dates),
               adjacent=sum(b-a < 60 for a,b in zip(dates,dates[1:])))
    z = next((p["state_blocks"] for p in pages
              if p["id"].startswith("macro-broad-") and p.get("state_blocks")),None)
    if z:
        counts = [r["retained"] for r in z["omissions"]]
        inputs = list(z["observed"].values())
        out["broad"] = dict(day=z["as_of"],blocks=len(counts),base=len(z["matches"]),
                            low=min(counts),high=max(counts),oldest=min(inputs) if inputs and all(inputs) else None)
    return out


def build(now, universe, books, clocks, report, sections):
    """Load the small index first. Phone clients then fetch one chart book at a time."""
    files = {"site/vercel.json": encode(DISABLED)}
    cutoff = now.tz_convert("UTC").isoformat()

    def pack(name, obj):
        body = encode(dict(id=name, schema=SCHEMA, cutoff=cutoff, data=obj))
        files[name+".json"] = body
        return sha256(body).hexdigest()

    items = []
    for row in universe:
        sym = row["symbol"]
        require(SYMBOL.fullmatch(sym), "Invalid symbol")
        item = row.copy()
        if sym in books:
            if "history" in books[sym]:
                require(sym not in CREDIT and sym != "BASKET", "Restricted history")
                item["packed"] = True
            item["rev"] = pack("assets/"+sym, books[sym])
        items.append(item)
    require(set(sections) == {"cases", "macro", "capex"}, "Unexpected section")
    tabs = {s: dict(rev=pack(s, v), pages=len(v)) for s, v in sections.items()}
    idx = dict(schema=SCHEMA, cutoff=cutoff, as_of=now.tz_convert("Asia/Singapore").date().isoformat(),
               universe=items, clocks=clocks, sections=tabs, summary=report)
    if "BASKET" in books:
        idx["analog_context"] = context(books["BASKET"],sections["macro"])
        states = regimes.calendar(books, idx["as_of"])
        if states:
            idx["regimes"] = states
            idx["analog_context"]["regimes"] = regimes.basket_line(books["BASKET"], states)
    idx["build_id"] = sha256(encode(idx)).hexdigest()[:24]
    files["index.json"] = encode(idx)
    return files


def dates(spec):
    gaps = np.frombuffer(b64decode(spec["gaps"], validate=True), "u1")
    x = np.stack((gaps >> 4, gaps & 15), axis=1).ravel()[:spec["count"]-1].astype(int)
    require(len(x)+1 == spec["count"] and len(spec["breaks"]) == (x == 15).sum(), "Calendar length")
    x[x == 15] = spec["breaks"]
    require((x >= 1).all(), "Calendar must increase")
    return np.datetime64(spec["start"], "D") + np.r_[0, np.cumsum(x)]


def check_book(item, book):
    sym = item["symbol"]
    limited = sym in CREDIT
    legs = list(BASKET) if sym == "BASKET" else ["SPX" if limited else sym]
    require(book["legs"] == legs and item["projected"] == limited, "Unexpected public legs")
    require(len(book["units"]) == len(legs) and set(book["units"]) <= {"bp", "%"}, "Invalid units")
    require(set(book["groups"]) == set(item["windows"]), "Window mismatch")
    ix = dates(book["dates"])
    eligible = not limited and sym != "BASKET"
    require(item.get("packed", False) is eligible and ("history" in book) == eligible,
            "Incorrect packed history coverage")
    levels = packed.decode(book["history"], sym, book["units"][0], len(ix)) if eligible else None
    if limited:
        require(book["units"] == ["%"] and book["kind"] is None and
                0 <= (date.fromisoformat(item["last"])-ix[-1].item()).days <= 5, "SPX proxy mismatch")
    else:
        require(str(ix[-1]) == item["last"] and str(ix[0]) == item["first"]
                and len(ix) == item["n"], "Tape mismatch")
    t = len(ix)-1
    bounds = {}
    for key, trace in book["traces"].items():
        i, past = int(key), trace["past"]
        require(len(trace["legs"]) == len(legs), "Wrong number of displayed legs")
        if levels is not None:
            tail = trace["tail"]
            require(set(trace) == {"legs", "past", "tail"}
                    and max(past, RISK) <= i and 0 <= tail <= min(t-i, max(HORIZONS)),
                    "Invalid packed path bounds")
            first = i-max(past, RISK)
            require((np.diff(ix[first:i+tail+1]) <= np.timedelta64(14, "D")).all(), "Unmarked date break")
            packed.check_trace(levels, i, trace["legs"][0], tail, book["units"][0])
            bounds[i] = (past, tail)
            continue
        tail = None
        for strip in trace["legs"]:
            require(set(strip) - {"extrema"} == {"sigma", "step", "data", "moves"}, "Unexpected trace fields")
            require(strip["sigma"] > 0 and strip["step"] > 0, "Scale must be positive")
            y = np.frombuffer(b64decode(strip["data"], validate=True), "<i2")
            require(len(y) > past and y[past] == 0, "Incorrect match alignment")
            require(tail is None or tail == len(y)-past-1, "Inconsistent leg lengths")
            tail = len(y)-past-1
            scale = strip["sigma"]*strip["step"]
            require(set(strip["moves"]) == {str(h) for h in HORIZONS if h <= tail}, "Missing continuation")
            if "extrema" in strip:
                require(set(strip["extrema"]) == set(strip["moves"]), "Missing excursion")
            for h, move in strip["moves"].items():
                require(abs(y[past+int(h)]*scale-move) <= scale*.501+1e-6, "Move and strip disagree")
                if "extrema" in strip:
                    raw = y[past:past+int(h)+1] * scale
                    lo, hi = strip["extrema"][h]
                    require(lo[1] <= min(0, move) and hi[1] >= max(0, move), "Bad excursion sign")
                    for (day, value), extreme in ((lo, raw.min()), (hi, raw.max())):
                        require(type(day) is int and 0 <= day <= int(h) and type(value) in (int, float)
                                and abs(extreme-value) <= scale*.501+1e-6
                                and abs(raw[day]-value) <= scale*.501+1e-6, "Excursion and strip disagree")
        require(past <= i and i+tail <= t and tail <= max(HORIZONS), "Path out of bounds")
        require((np.diff(ix[i-past:i+tail+1]) <= np.timedelta64(14, "D")).all(), "Unmarked date break")
        bounds[i] = (past, tail)
    require(bounds[t][1] == 0, "Reference must stop at zero")
    used = {t}
    for key, group in book["groups"].items():
        w = int(key)
        require(0 < w <= bounds[t][0], "Reference too short")
        for selections in group.values():
            require(set(selections) == {"60", "120", "250"}, "Missing forward selector")
            for minimum, choice in selections.items():
                refs = choice["refs"]
                require(len(refs) <= min(5, choice["n"]), "Too many matches")
                if "selected_dates" in choice:
                    rows = choice["selected_dates"]
                    require(limited and len(rows) == len(refs), "Projection date count")
                    for row, (pos, _, tail) in zip(rows, refs):
                        stamps = [date.fromisoformat(d) for d in row]
                        require(len(stamps) == len(HORIZONS)+1 and
                                0 <= (stamps[0]-ix[pos].item()).days <= 5 and
                                stamps[-1] < date.fromisoformat(item["last"]), "Projection dates")
                        for a, b, h in zip(stamps, stamps[1:], (0, *HORIZONS)):
                            require(a < b if tail > h else a == b, "Projection order")
                for i, metric, length in refs:
                    require(length >= int(minimum) and i+length < t-max(w, RISK), "Overlapping path")
                    require(bounds[i][0] >= w and bounds[i][1] >= length, "Insufficient continuation")
                    require((metric is None if limited else metric >= 0), "Unexpected distance")
                    used.add(i)
                if not limited:
                    require(all(abs(i[0]-j[0]) >= 60 for k,i in enumerate(refs) for j in refs[k+1:]),
                            "Matches too close")
    require(used == set(bounds), "Unreferenced traces")


def check_blocks(z):
    n = len(z["fields"])
    fields = [f for block in z["fields"] for f in block]
    require(n >= 3 and all(z["fields"]) and len(z["omissions"]) == n and z["pool"] >= 60 and
            len(fields) == len(set(fields)) and set(fields).isdisjoint(z["excluded"]), "Block coverage")
    anchor = pd.Period(z["anchor"], freq="M")
    require(pd.Period(date.fromisoformat(z["as_of"]),freq="M") == anchor and
            pd.Period(z["last"],freq="M") < anchor-19 and
            all(d is None or (d[:7] == z["anchor"] and date.fromisoformat(d).isoformat() <= z["as_of"])
                for d in z["observed"].values()), "Block dates")
    months = [r["month"] for r in z["matches"]]
    ranks = {r["month"]:r["rank"] for r in z["matches"]}
    for r in z["matches"]:
        require(len(r["parts"]) == n and min(r["parts"]) >= 0 and 1 <= r["rank"] <= z["pool"] and
                math.isclose(sum(r["parts"]),r["distance2"],rel_tol=1e-10), "Block contribution")
    for omit in z["omissions"]:
        selected = omit["months"]
        require(omit["retained"] == len(set(selected).intersection(months)), "Block retention")
        move = omit["pool_shift"]
        require(move["month"] in ranks and move["before"] == ranks[move["month"]] and
                1 <= move["after"] <= z["pool"], "Pool rank shift")
        move = omit["list_shift"]
        shared = [m for m in months if m in selected]
        if shared:
            m = max(shared,key=lambda t: abs(months.index(t)-selected.index(t)))
            require(move == dict(month=m,before=months.index(m)+1,after=selected.index(m)+1), "List rank shift")
        else:
            require(move is None, "Spurious rank shift")
        for dates in (months,selected):
            ordered = sorted(pd.Period(m,freq="M").ordinal for m in dates)
            require(1 <= len(dates) <= 5 and min(dates)>=z["first"] and max(dates)<=z["last"] and
                    all(b-a >= 12 for a,b in zip(ordered,ordered[1:])), "Block spacing")


def check_state_clocks(pages, stamp):
    """Reject an unreleased observation or a chart contradicting its state."""
    from . import macro
    limits = macro.daily_limits(stamp)
    panels = {}
    for p in pages:
        if "state_blocks" in p:
            z = p["state_blocks"]
            panel = p["id"].split("-")[1]
            require(panel not in panels, "Repeated block panel")
            panels[panel] = z
            used = {f for block in z["fields"] for f in block if f in limits}
            observed = z["observed"]
            require(used == observed.keys() and all(observed[f] and
                    date.fromisoformat(observed[f]) <= limits[f].date() for f in used), "Daily state clock")
    for p in pages:
        prefix, sep, field = p["id"].partition("-input-")
        if sep and field in limits:
            ref = p["lines"][0]
            d = ref.get("observation")
            z = panels.get(prefix.removeprefix("macro-"))
            # Legacy overlays can omit their own stamp. When available, the
            # panel observation is authoritative across all the overlays.
            if z:
                require(field in z["observed"] and ref["end"] == z["as_of"] and
                        (d is None or d == z["observed"][field]), "Inconsistent input chart")
            if d is not None:
                require(d[:7] == ref["end"][:7] and d <= ref["end"] and
                        date.fromisoformat(d) <= limits[field].date(), "Daily chart clock")


def check_page(page):
    if "state_blocks" in page:
        check_blocks(page["state_blocks"])
    require(2 <= len(page["lines"]) <= 8, "Missing comparison or unreadable legend")
    for i, line in enumerate(page["lines"]):
        x, y, zero = line["x"], line["y"], line["zero"]
        start, end, through = (date.fromisoformat(line[k]) for k in ("start", "end", "through"))
        require(len(x) == len(y) and 0 <= zero < len(x) and x[zero] == 0 and y[zero] is not None,
                "Bad path origin")
        require(start <= end <= through and all(a < b for a,b in zip(x, x[1:])), "Path order")
        if "dates" in line:
            stamps = [date.fromisoformat(d) if d is not None else None for d in line["dates"]]
            observed = [d for d in stamps if d is not None]
            require(len(stamps) == len(x) and (stamps[0], stamps[zero], stamps[-1]) == (start, end, through)
                    and all(d is not None or v is None for d,v in zip(stamps, y))
                    and all(a < b for a,b in zip(observed, observed[1:])), "Invalid inspection dates")
        require(all(v is None or math.isfinite(v) for v in y), "Invalid chart value")
        require((not i and end == through and x[-1] == 0) or
                (i and end < through and x[-1] > 0), "Missing or spurious future")


def last_published(index):
    """Latest endpoint shown for each market, kept while a receding source is withheld."""
    return {r["symbol"]: r["last"] if "rev" in r else r["previous_last"]
            for r in index["universe"] if "rev" in r or "previous_last" in r}


def verify(folder, previous=None):
    """Fail closed on malformed output, a failed core refresh or a receding snapshot."""
    folder = Path(folder)
    files = {p.relative_to(folder).as_posix(): p for p in folder.rglob("*") if p.is_file()}
    require(not any(p.is_symlink() for p in folder.rglob("*")), "Symlink in output")
    require(sum(p.stat().st_size for p in files.values()) < LIMIT, "Publication exceeds budget")
    idx = json.loads(files["index.json"].read_bytes())
    version = idx.pop("build_id")
    require(idx["schema"] == SCHEMA and version == sha256(encode(idx)).hexdigest()[:24], "Wrong index")
    require(json.loads(files["site/vercel.json"].read_bytes()) == DISABLED, "Deployment guard missing")
    allowed = {"index.json", "site/vercel.json"}
    stamp = pd.Timestamp(idx["cutoff"])
    require(stamp.tz_convert("Asia/Singapore").date().isoformat() == idx["as_of"], "SGT mismatch")

    def get(key, rev):
        name = key+".json"
        allowed.add(name)
        raw = files[name].read_bytes()
        require(sha256(raw).hexdigest() == rev, "Mixed build")
        obj = json.loads(raw)
        require(obj["schema"] == SCHEMA and obj["cutoff"] == idx["cutoff"] and obj["id"] == key,
                "Invalid envelope")
        return obj["data"]

    ready, sources = {}, {}
    symbols = set()
    for item in idx["universe"]:
        sym = item["symbol"]
        require(SYMBOL.fullmatch(sym) and sym not in symbols, "Bad or repeated symbol")
        symbols.add(sym)
        times = idx["clocks"][item["clock"]]
        require(times[0] == [int(stamp.timestamp()), item["expected"]] and
                all(a[0] < b[0] and a[1] < b[1] for a,b in zip(times, times[1:])), "Bad schedule")
        require(item.get("last", "") <= item["expected"], f"{sym} future observation")
        if "rev" not in item:
            require(item.get("issue") and "packed" not in item, "Missing reason or false availability")
            continue
        book = get("assets/"+sym, item["rev"])
        check_book(item, book)
        if sym == "BASKET":
            basket = book
        if sym in regimes.AXES:
            sources[sym] = book
        ready[sym] = item["last"]

    require(set(BASKET) | {"BASKET", "EURUSD", "GBPUSD", "USDJPY"} <= ready.keys(), "Core input missing")
    require(len(ready) >= 150, "Widespread input outage")
    for r in idx["universe"]:
        if r["symbol"] in (*BASKET, "BASKET", "EURUSD", "GBPUSD", "USDJPY"):
            lag = (date.fromisoformat(r["expected"])-date.fromisoformat(r["last"])).days
            require(lag <= (0 if r["symbol"] == "SPX" else 7), "Core data too old")

    require("regimes" not in idx or "analog_context" in idx, "Missing regime context")
    require(set(idx["sections"]) == {"cases", "macro", "capex"}, "Missing view")
    page_ids = {}
    for kind, section in idx["sections"].items():
        pages = get(kind, section["rev"])
        if kind == "macro":
            check_state_clocks(pages, stamp)
            if "analog_context" in idx:
                expected = context(basket, pages)
                if "regimes" in idx:
                    states = regimes.calendar(sources, idx["as_of"])
                    require(states and encode(states) == encode(idx["regimes"]), "Regime clock mismatch")
                    expected["regimes"] = regimes.basket_line(basket, states)
                require(encode(expected) == encode(idx["analog_context"]), "Mismatched digest context")
        require(len(pages) == section["pages"] > 0, "Missing chart pages")
        for page in pages:
            check_page(page)
            if "state_blocks" in page:
                z = page["state_blocks"]
                require(kind == "macro" and z["anchor"] == page["subtitle"][:7] and
                        date.fromisoformat(z["as_of"]) <= stamp.date(), "Mismatched block anchor")
            require(page["id"] not in page_ids, "Repeated chart ID")
            page_ids[page["id"]] = len(page["lines"])-1
    report = idx["summary"]
    require(report["as_of"] == ready["SPX"], "Summary date mismatch")
    for snapshot in (report, report["archive"]):
        require(sum(c["n"] for c in snapshot["cases"]) == snapshot["n"], "Case count mismatch")
        for case in snapshot["cases"]:
            require(sum(page_ids[i] for i in case["pages"]) == case["n"], "Missing scenario chart")
    if "attention" in idx:
        from . import attention
        allowed.add("attention.json")
        require("attention.json" in files, "Missing attention file")
        raw = files["attention.json"].read_bytes()
        require(sha256(raw).hexdigest() == idx["attention"], "Mixed attention build")
        attention.check(folder, idx, raw)
    require(allowed == files.keys(), "Unexpected output files")
    if previous is not None:
        require(stamp > pd.Timestamp(previous["cutoff"]), "Would replace a newer edition")
        old = last_published(previous)
        require(len(ready) >= .9*len(old), "Too many missing markets")
        receding = sorted(s for s in old.keys() & ready.keys() if ready[s] < old[s])
        require(not receding, "Receding session for "+", ".join(receding))
    return version
