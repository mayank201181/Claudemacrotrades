"""Build one bounded desk edition from public, derived alerts only.

    python -m attention.desk --out OUT [--root LOCAL_MIRROR | --feeds TEMP]

The C11 ranking takes one alert file per branch. C14 reads additional public
statistics and calendar files only after selection. A local mirror uses
subdirectories named after each branch without the -data suffix.
"""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from http.client import HTTPException
import argparse
import json
import math
from pathlib import Path
import time
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from cftc_live.schedule import expected_report
from .feeds import last_close
from .forward import attach, direction
from .hybrid import top_rows
from .score import TOP, big_change, report, session_age, write_report

SGT = ZoneInfo("Asia/Singapore")
RAW = "https://raw.githubusercontent.com/mayank201181/Claudemacrotrades"
FEEDS = ("scanner", "moves")
# Owner 22 Dec 2026: the desk list is for traded markets. Countries has its own tab, with its own Attention strip there,
# so its rows take no seat here and flag no market. NAMES keeps it so that older editions still read.
FLOOR_TABS, FLOOR = ("cftc", "trend", "technicals", "analogs", "hybrid", "vol"), 2
H4 = "technicals-h4"
SOURCES = ("cftc", "trend", "technicals", H4, "analogs", "hybrid", "vol", *FEEDS)
NAMES = dict(cftc="CFTC", trend="Trend", technicals="Technicals", countries="Countries",
             analogs="Analogs", hybrid="Hybrid", vol="Vol", scanner="Scanner", moves="Moves")
# Fold equivalent desk keys only. Do not equate a fund with its index,
# a curve with its long leg, or two different statistics from one country.
ALIASES = {
    "ASX200": "AS51", "N225": "NKY", "TAIEX": "TWSE", "IBOV": "BOVESPA",
    "RTY": "RUT", "MEXBOL": "MXX", "DJIA": "DJI", "JP10Y": "JGB10Y", "EU10Y": "EUR10Y_AAA",
    "BOND": "UST30Y", "UST2 FUT": "UST2Y",
    "UST10 FUT": "UST10Y", "US 2S10S": "US2Y10Y", "US 5S30S": "US5Y30Y",
    "HENRYHUB": "NATGAS", "HEATOIL": "ULSD", "GASOLINE": "RBOB",
    **{f"US{n}Y": f"UST{n}Y" for n in (2, 5, 10, 30)},
    **{f"{s}_FUT": s for s in ("GOLD", "SILVER", "COPPER", "WTI", "BRENT", "NATGAS")},
}
FIELDS = "tab id label signal score pctl z chg_1w_sd chg_1m_sd obs_date age stale reason".split()
EXTRAS = "instrument n z_plain depth rarity magnitude significance frame study metric group bar_end_utc stale_after original_signal pctl_metric".split()
EXTRAS += "indicator country block flip direction event lead_pctl a b adir bdir tenor n_low n_high place up usual".split()
VOL_FIELDS = "kind unit value iv_date iv_status lookback first straddle range range_start".split()
MAX_BYTES = 2_000_000
DIGEST = 20          # rows printed for the Takeaways (desk_attention.txt); the JSON keeps TOP
BUDGET = 5000        # characters for those rows


def canonical(key):
    if "|" in key:
        return key
    legs = key.upper().split("__")
    return "__".join(sorted(ALIASES.get(leg, leg) for leg in legs))


def read(source, root=None, feeds=None):
    path = "evolving/attention/1Y.json" if source == "hybrid" else "attention.json"
    directory = root or (feeds if source in FEEDS else None)
    if directory:
        with (Path(directory) / source / path).open("rb") as f:
            data = f.read(MAX_BYTES + 1)
    elif source in FEEDS:
        return None
    else:
        # One self-contained response per source. Bypass a cached pre-publish URL.
        url = f"{RAW}/{source}-data/{path}?edition={int(time.time())}"
        with urlopen(Request(url, headers={"Cache-Control": "no-cache"}), timeout=12) as f:
            data = f.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("Oversized source")
    return json.loads(data)


def collect(root=None, feeds=None):
    def fetch(source):
        for attempt in range(2):
            try:
                return source, read(source, root, feeds)
            except (HTTPException, OSError, ValueError, RecursionError):
                if root or source in FEEDS or attempt:
                    return source, None
                time.sleep(1)
    with ThreadPoolExecutor(max_workers=len(SOURCES)) as pool:
        return dict(pool.map(fetch, SOURCES))


def _date(s):
    d = date.fromisoformat(s)
    if d.isoformat() != s:
        raise ValueError("Bad session date")
    return d


def _time(s):
    t = datetime.fromisoformat(s)
    if not t.tzinfo:
        raise ValueError("Missing zone")
    return t


def _text(s):
    return isinstance(s, str) and 0 < len(s.strip()) <= len(s) <= 512 and s.isprintable()


def _number(n):
    return type(n) in (int, float) and math.isfinite(n)


def _row(r, source, day, built, now):
    """Re-evaluate freshness at selection, not just at upstream build time."""
    tab = "technicals" if source == H4 else source
    item = {k: r[k] for k in FIELDS}
    extra = {k: r["x"][k] for k in EXTRAS if k in r["x"]}
    if tab == "vol":
        extra.update({k: r["x"][k] for k in VOL_FIELDS if k in r["x"]})
    if tab == "trend" and extra.get("metric") == "tm1" and r.get("signal") == "FLIP" and "tm1" in r["x"]:
        extra["direction"] = direction(r)
    obs = _date(item["obs_date"])
    if (r["tab"] != tab or obs > day or type(r["age"]) is not int or r["age"] < 0
            or type(r["stale"]) is not bool or not _text(extra["instrument"])
            or not all(_text(r[k]) for k in ("id", "label", "reason", "signal"))
            or len(r["signal"]) > 24 or not _number(r["score"]) or not 0 <= r["score"] <= 100
            or not all(v is None or _text(v) or _number(v) for v in extra.values())
            or not all(r[k] is None or _number(r[k]) for k in ("z", "chg_1w_sd", "chg_1m_sd"))
            or not (r["pctl"] is None and tab == "hybrid" or _number(r["pctl"]) and 0 <= r["pctl"] <= 100)):
        raise ValueError("Invalid row")
    # Owner, 26 Dec 2026: an analog is here to show something that matches. How far the past paths disagree, and a
    # closest match that is worse than this market's usual one, stay in the Analogs tab's own Attention strip.
    if r["stale"] or tab == "analogs" and (extra.get("metric") == "dispersion"
                                           or extra.get("metric") == "distance" and r["pctl"] >= 50):
        return None
    if tab == "cftc" or (tab == "scanner" and extra.get("study") == "CFTC"):
        if any(r["obs_date"] != expected_report(t)[0] for t in (built, now)):
            return None
    elif source == H4:
        end = _time(extra["bar_end_utc"]).astimezone(UTC)
        if extra["frame"] != "H4" or end.date() != obs or end > built:
            raise ValueError("Bar not complete")
        if _time(extra["stale_after"]) <= now:
            return None
    elif tab in ("trend", "technicals", "countries", "analogs", "vol"):
        if tab == "vol" and (extra["iv_status"] != "current" or r["age"] or day > last_close(built)
                             or _date(extra["iv_date"]) > day or extra["lookback"] != "full"):
            return None
        if source == "technicals" and extra["frame"] not in ("D", "W"):
            raise ValueError("Wrong technical frame")
        if _time(extra["stale_after"]) <= now:
            return None
    elif obs < last_close(now):
        return None
    if tab in ("cftc", "countries") or extra.get("study") == "CFTC":
        item["age"] += session_age(day, now.date())
    item["link"] = f"?view={tab}" if tab in ("cftc", "technicals", "countries", "analogs", "hybrid") else None
    if tab == "vol":
        item["link"] = "?view=vol&sub=attention"
    item["x"] = extra
    return item


def _changes(source, doc, rows, day, built, now):
    """Recheck below-cutoff changes without adding any to the C11 competition."""
    if source == "hybrid":
        # The public 1Y file already contains the full pool behind the
        # balanced twenty. Preserve the desk correlation and asset filters.
        try:
            changes = top_rows(doc, correl_only=True, shortlist=False)
        except (TypeError, KeyError, ValueError, OverflowError, IndexError, AttributeError):
            return
    else:
        changes = doc.get("extra_changes", [])
        if not isinstance(changes, list) or len(changes) > doc["count"] - len(rows):
            return
    seen = {r["id"] for r in rows if isinstance(r, dict) and isinstance(r.get("id"), str)}
    for candidate in changes:
        try:
            row = _row(candidate, source, day, built, now)
            if row and big_change(row) and row["id"] not in seen:
                seen.add(row["id"])
                yield row
        except (TypeError, KeyError, ValueError, OverflowError, IndexError, AttributeError):
            continue


def _source(source, doc, now, *, peer_rows=None):
    day = _date(doc["as_of"])
    if day > now.date():
        raise ValueError("Future edition")
    if source == "hybrid":
        if doc["cohort"] != "1Y" or day > last_close(now):
            raise ValueError("Unfinished Hybrid cohort")
        rows = top_rows(doc, correl_only=True)
        built, count, expired = None, len(rows), day < last_close(now)
    else:
        built, count, rows = _time(doc["built_at"]), doc["count"], doc["rows"]
        if (not isinstance(rows, list) or type(count) is not int or count < 0
                or len(rows) != min(count, TOP) or built > now or day > built.astimezone(SGT).date()):
            raise ValueError("Invalid source envelope")
        # CFTC releases follow their own holiday calendar. Weekly Analogs has
        # per-market expiry. Mirror the site's weekend rule for the hourly feed.
        utc = now.astimezone(UTC)
        weekend = utc.weekday() == 5 or utc.weekday() == 6 and utc.hour < 23
        limit = {H4: 30 if weekend else 3, "cftc": 14*24, "analogs": 8*24,
                 "scanner": 20, "moves": 20}.get(source, 30)
        expired = now - built > timedelta(hours=limit)
    meta = dict(as_of=doc["as_of"], count=count, eligible=0, invalid=0, state="expired" if expired else "ok")
    if expired:
        return [], meta
    valid = []
    for r in rows:
        try:
            row = _row(r, source, day, built, now)
        except (TypeError, KeyError, ValueError, OverflowError):
            meta["invalid"] += 1
            continue
        if row:
            valid.append(row)
    if peer_rows is not None:
        peer_rows.extend(valid)
        peer_rows.extend(_changes(source, doc, rows, day, built, now))
    meta["eligible"] = len(valid)
    if rows and not valid:
        meta["state"] = "invalid" if meta["invalid"] else "expired"
    return valid, meta


def _key(row):
    """Desk dedup key. Implied vol is a different statistic from the spot-based tabs' readings on the same
    instrument, so a Vol row never folds into (and loses its tab seat to) a Trend/Technicals row."""
    key = canonical(row["x"]["instrument"])
    return "VOL:" + key if row["tab"] == "vol" else key


def _size(r):
    """Largest absolute own-history z or standardized change on the row (0 when none is published)."""
    vals = [r.get(k) for k in ("z", "chg_1w_sd", "chg_1m_sd")] + [r["x"].get("z_plain")]
    return max((abs(v) for v in vals if _number(v)), default=0.0)


def build(docs, now, *, peer_rows=None):
    if not now.tzinfo:
        raise ValueError("Require a dated cutoff with zone")
    now = now.astimezone(SGT)
    sources, candidates, technicals = {}, [], []
    for source in SOURCES:
        doc = docs.get(source)
        try:
            rows, sources[source] = _source(source, doc, now, peer_rows=peer_rows)
        except (KeyError, TypeError, ValueError, IndexError, AttributeError, OverflowError):
            sources[source] = {"state": "missing" if doc is None else "invalid"}
            continue
        (technicals if source in ("technicals", H4) else candidates).extend(rows)
    if not any(s["state"] == "ok" for s in sources.values()):
        raise ValueError("No current input. Preserve the previous edition and its timestamp.")
    candidates.extend(report(technicals, now.date())["rows"])
    flags, best, counts, result = defaultdict(set), {}, Counter(), []
    # Ties (Technicals confluence often caps at 100) break on the size of the move, not on the id.
    for row in sorted(candidates, key=lambda r: (-r["score"], -_size(r), r["tab"], r["id"], r["label"])):
        key = _key(row)
        flags[key].add(row["tab"])
        best.setdefault(key, row)
    # Fix the winner *before* applying the cap: no lower-ranked duplicate can
    # reintroduce an item crowded out of the winning tab's slots.
    # Owner 17 Dec 2026: every dashboard tab gets its best FLOOR rows into the digest top 20, whatever their
    # score (scores are not rescaled; such rows carry floor=True). The other seats go by score. Any one tab
    # holds at most 40% of the top 20 (8) and of the full list of 50 (20); rows held back from the top 20
    # compete again for ranks 21-50.
    order = {key: i for i, key in enumerate(best)}
    taken, floor = set(), set()

    def take(key, row):
        taken.add(key)
        counts[row["tab"]] += 1
        # floor=True only where the seat was needed: the row ranks below 20th on score alone.
        result.append(dict(row, floor=key in floor and order[key] >= DIGEST, also_flagged_by=sorted(flags[key] - {row["tab"]})))

    for tab in FLOOR_TABS:
        for key in [k for k, r in best.items() if r["tab"] == tab][:FLOOR]:
            floor.add(key)
            take(key, best[key])
    for size, cap in ((DIGEST, DIGEST * 2 // 5), (TOP, TOP * 2 // 5)):
        for key, row in best.items():
            if len(result) >= size:
                break
            if key in taken or counts[row["tab"]] >= cap:
                continue
            take(key, row)
        if size == DIGEST:
            result.sort(key=lambda r: order[_key(r)])
    return dict(as_of=str(now.date()), built_at=now.isoformat(timespec="seconds"),
                sources=sources, count=len(result), rows=attach(result, now.date()))


def _short(s, k):
    return s if len(s) <= k else s[:k-1].rstrip() + "…"


def _similar(row):
    h = row.get("fwd", {}).get("h5")
    if not h or not h["n"]:
        return ""
    # Match the browser's Number.toFixed(1), including ties at ±0.25σ.
    med = Decimal.from_float(h["median"]).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    if not med:
        med = abs(med)
    return f" · 5d after similar {med:+.1f}σ med {h['up']}↑{h['down']}↓"


def render(doc):
    rows = doc["rows"][:DIGEST]
    n = len(rows)
    head = f"DESK ATTENTION | {doc['built_at']} | {n} item{'s' if n != 1 else ''}"
    omitted = [k for k, v in doc["sources"].items() if v["state"] != "ok"]
    if omitted:
        head += " | omitted " + ",".join(omitted)
    lines = [head]
    # Reserve all dates, ranks, labels, scores and corroborating sources first.
    parts = []
    for i, r in enumerate(rows, 1):
        s = f"{i}. {r['obs_date']} {NAMES[r['tab']]} · {_short(r['label'], 62)} · {r['signal']} {r['score']:.1f}/100"
        # Most tab reasons already include the percentile. Hybrid's reason
        # describes the change in probabilities, not its historical percentile.
        if r["pctl"] is not None and r["tab"] == "hybrid":
            s += f" · {r['x']['pctl_metric']} p{r['pctl']:.1f}"
        if r.get("floor"):
            s += " · tab floor"
        other = ", ".join(NAMES[k] for k in r["also_flagged_by"])
        parts.append((s + " · ", r["reason"], " · also flagged by " + other if other else ""))
    space = BUDGET - len(head) - 1 - sum(len(a) + len(c) + 1 for a, _, c in parts)
    # Never truncate a comparison or lose a row to fit the optional suffix.
    suffixes = [_similar(r) for r in rows]
    for i, suffix in enumerate(suffixes):
        if space - len(suffix) < 24 * n:
            suffixes[i] = ""
        else:
            space -= len(suffix)
    for i, (a, b, c) in enumerate(parts):
        why = _short(b, space // (n-i))
        lines.append(a + why + c + suffixes[i])
        space -= len(why)
    text = "\n".join(lines) + "\n"
    if len(text) > BUDGET:
        raise ValueError("Desk edition exceeds the digest budget")
    return text


def main():
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--root", type=Path, help="offline mirror of all inputs")
    mode.add_argument("--feeds", type=Path, help="optional local scanner and moves directories")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--now", help="ISO instant for deterministic replay with --root")
    args = p.parse_args()
    if args.now and not args.root:
        p.error("--now requires --root")
    docs = collect(args.root, args.feeds)
    peers = []
    doc = build(docs, _time(args.now) if args.now else datetime.now(SGT), peer_rows=peers)
    text = render(doc)
    # Only the live desk JSON gets the current C4 flag. It cannot take a
    # seat, enter the C13 reference sample or become its own C14 catalyst.
    try:
        from .squeeze import enrich
        annotated = enrich(doc, docs)
    except Exception as exc:
        print("Crowding comparison skipped:", type(exc).__name__)
        annotated = dict(doc, squeeze_sources={})
    write_report(args.out / "desk_attention.json", annotated)
    (args.out / "desk_attention.txt").write_text(text, encoding="utf-8")
    print(text.splitlines()[0])
    # C14 must never cost the C11 edition: report and carry on without it.
    try:
        from .catalysts import publish
        publish(doc, peers, args.root, args.out)
    except Exception as exc:  # noqa: BLE001
        for name in ("potential_trades.json", "potential_trades.txt"):
            (args.out / name).unlink(missing_ok=True)
        print(f"POTENTIAL TRADES skipped: {type(exc).__name__}: {exc}")
    # Last, on the written files: the side of its past year each row's market is on. It cannot cost either edition.
    try:
        from .place import mark, yahoo
        mark(args.out, docs, _time(doc["built_at"]), fetch=None if args.root else yahoo)
    except Exception as exc:  # noqa: BLE001
        print("Places in the yearly range skipped:", type(exc).__name__)
    # Then the markets that have sat near a 52-week low or high for unusually long, with what else they show.
    if not args.root:
        try:
            from .stays import mark as stays
            stays(args.out, _time(doc["built_at"]))
        except Exception as exc:  # noqa: BLE001
            print("Rare stays skipped:", type(exc).__name__, exc)


if __name__ == "__main__":
    main()
