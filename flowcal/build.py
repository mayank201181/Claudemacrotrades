"""Build the public Money due calendar. Run from the root with python -m flowcal.build --out out."""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from functools import partial
from pathlib import Path

from . import bonds, dividends, japan, jgb, operations, registers, treasury
from .feeds import Report, conversion, download, ecb_rates, require
from .model import BIS, DAY, SGT, hand, iso, last_close, size, stamp, website

VERSION = 1
FRESH = 7 * DAY
SOURCES = {
    "tw": ("Taiwan payment calendar and stock exchange", dividends.taiwan),
    "id": ("Indonesian exchange and depository", dividends.indonesia),
    "th": ("Thai exchange", dividends.thailand),
    "jp": ("Japanese accounts and resolutions", japan.initial),
    "recent": ("New Japanese exchange filings", japan.recent),
    "treasury": ("United States Treasury auctions", treasury.funding),
    "us": ("Treasury stock, repurchases and allotments", treasury.service),
    "redemptions": ("Treasury bond repurchase schedule", treasury.bond_repurchases),
    "loans": ("Japanese ministry loan results", jgb.loans),
    "uk": ("British government debt", bonds.gilts),
    "jgb": ("Japanese bond balances", bonds.japanese_bonds),
    "supply": ("Japanese ministry auctions", jgb.issues),
    "eu": ("European Union debt", registers.euro_loans),
    "esm": ("European stability funds", registers.stability),
    "de": ("German debt agency", registers.germany),
    "fr": ("French debt agency", registers.france),
    "ch": ("Swiss Treasury", registers.swiss),
    "ca": ("Bank of Canada", registers.canada),
    "south": ("Italian and Spanish bond auctions", registers.maturities),
    "au": ("Australian indexed bonds", registers.australia),
    "nz": ("New Zealand Debt Management", registers.new_zealand),
    "nikkei": ("Nikkei index announcements", operations.index_notices),
    "ecb": ("Eurosystem dollar operations", operations.eurosystem),
    "boj": ("Bank of Japan dollar operations", operations.bank_of_japan),
    "short": ("Bank of England short loans", operations.short_term),
    "long": ("Bank of England six-month loans", operations.long_term),
    "dollars": ("Bank of England dollars", operations.dollar_funding),
}


def valid_previous(d, now):
    if d is None:
        return {"rows": [], "sources": {}}
    require(d["schema"] == VERSION and isinstance(d["sources"], dict) and isinstance(d["rows"], list),
            "unsupported prior calendar")
    built = datetime.fromisoformat(d["built_at"])
    require(built <= now, "future calendar")
    for row in d["rows"]:
        iso(row["date"])
        website(row["url"])
        for _, href in row["links"]:
            website(href)
        require(datetime.fromisoformat(row["read_at"]) <= built, "future source read")
    return d


def collect(key, reader, now, get, previous):
    today = now.astimezone(SGT).date()
    earlier = [r for r in previous["rows"] if r["provider"] == key]
    prior = previous["sources"].get(key, {})
    try:
        if reader is japan.recent:
            reader = partial(reader, previous=earlier)
        report = reader(today, get)
        require(isinstance(report, Report), "unparsed response")
        if report.as_of:
            require(iso(report.as_of) <= str(today), "future publication")
        rows = [dict(row, provider=key, read_at=stamp(now), carried=False) for row in report.rows]
        return rows, dict(state="ok", read_at=stamp(now), as_of=report.as_of, coverage=report.coverage,
                          url=website(report.url) if report.url else None)
    except Exception as exc:
        # Keep no remote error text or network parameters in the public file.
        print(f"{key} unavailable ({type(exc).__name__})", file=sys.stderr)
        when = prior.get("read_at")
        valid = when and now - datetime.fromisoformat(when) <= FRESH
        kept = [dict(r, carried=True) for r in earlier if valid and now - datetime.fromisoformat(r["read_at"]) <= FRESH]
        return kept, dict(state="carried" if kept else "unavailable", read_at=when, as_of=prior.get("as_of"), coverage="")


def unique_links(row, others):
    seen = {row["url"]}
    result = []
    for label, href in [*row["links"], *others]:
        if href not in seen:
            seen.add(href)
            result.append([label, href])
    return result


def combine(rows):
    """An identity survives a date revision. Never sum duplicate reports of one payment."""
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["id"]].append(row)
    result = []
    for group in grouped.values():
        # Fresh, primary evidence wins. C29 resolutions have more detail than
        # the discovery feed. Hand checks of primary notices supply exact totals
        # in place of share-count estimates, leaving ownership live.
        group.sort(key=lambda r: (r.get("carried", False), r["provider"] == "manual",
                                  r["provider"] == "recent", r["estimate"], not r["amount"]))
        base = dict(group[0])
        other_dates = {r["date"] for r in group if r["date"] != base["date"] and not r.get("carried")}
        stated = {r["amount"] for r in group if r["amount"] and not r["estimate"] and not r.get("carried")}
        # The Eurosystem series reports only whole millions. Its detailed
        # operation record supplies unrounded cash, not another maturity.
        rounded = (base["url"] == operations.ECB and base["id"].startswith("ecb:") and stated and
                   max(stated) - min(stated) <= 500_000)
        conflict = len(stated) > 1 and not rounded
        notice = next((r for r in group if r["provider"] == "manual"), None)
        fresh = next((r for r in group if r["provider"] != "manual"), None)
        if notice and fresh and fresh["date"] == notice["date"]:
            # The exact exchange or company terms and owner check are separate
            # from the machine observation, which can itself be stale.
            base = dict(notice)
            base.update(provider=fresh["provider"], read_at=fresh["read_at"], carried=fresh["carried"])
            if fresh["fraction"] and not base["fraction"]:
                base.update(fraction=fresh["fraction"], foreign_basis=fresh["foreign_basis"])
                addition = fresh["note"].removeprefix(base["note"]).strip()
                base["note"] = (base["note"] + " " + addition).strip()
            if not base["amount"] and fresh["amount"]:
                base.update(amount=fresh["amount"], estimate=fresh["estimate"])
            if fresh.get("disclosure"):
                base["disclosure"] = fresh["disclosure"]
        elif notice and fresh and not fresh["carried"]:
            base = dict(fresh)
        if other_dates:
            base.update(status="expected", fraction=None, foreign_basis="not known")
        if conflict:
            base.update(amount=None, fixed_usd=None, fraction=None, foreign_basis="not known", estimate=False)
        if not base.get("carried"):
            base["amount_conflict"] = conflict
        for other in group:
            if other["url"] != base["url"]:
                base["links"] = unique_links(base, [[other["publisher"], other["url"]], *other["links"]])
            else:
                base["links"] = unique_links(base, other["links"])
        if not base.get("carried") or len(group) > 1:
            base["disagreement"] = sorted(other_dates)
        result.append(base)
    return result


def conversions(now, get, currencies):
    """Prefer the completed New York close. Use a dated reference fix if newer."""
    rates, missing, sources = {}, [], {}
    try:
        fixes = ecb_rates(now, get)
    except Exception:
        fixes = {}
    with ThreadPoolExecutor(4) as pool:
        tasks = {c: pool.submit(conversion, now, get, c) for c in sorted(currencies)}
        for c, task in tasks.items():
            try:
                rates[c] = task.result()
            except Exception:
                missing.append(c)
            if c in fixes and (c not in rates or rates[c][1] < fixes[c][1]):
                rates[c] = fixes[c]
    for key, name, ok, coverage in [
        ("closes", "Yahoo Finance", len(missing) < len(currencies), "Missing closes for " + ", ".join(missing) if missing else ""),
        ("fixes", "European Central Bank reference rates", bool(fixes), ""),
    ]:
        sources[key] = dict(name=name, read_at=stamp(now) if ok else None, state="ok" if ok else "unavailable",
                            coverage=coverage, as_of=None)
    return rates, sources


def value_rows(rows, now, rates, previous):
    prior = {r["id"]: r for r in previous["rows"]}
    close = last_close(now)
    for row in rows:
        fresh = size(row, rates)
        old = prior.get(row["id"])
        if not fresh["usd"] and old and old["usd"] and old["conversion_date"] and (
                old["currency"] == row["currency"] and old["amount"] == row["amount"] and
                old["fraction"] == row["fraction"] and now.date() - date.fromisoformat(old["conversion_date"]) <= FRESH):
            # Carry the already converted cash only. Do not reconstruct or store a price.
            for k in ("usd", "foreign_usd", "conversion_date", "conversion_source", "pct", "past"):
                fresh[k] = old[k]
        d = fresh["conversion_date"]
        fresh["stale_days"] = max(0, (close - date.fromisoformat(d)).days) if d else 0
        yield fresh


def build(now, get=download, previous=None, readers=None, notices=None, rates=None):
    require(now.tzinfo is not None, "use a zoned build time")
    today = now.astimezone(SGT).date()
    prior = valid_previous(previous, now)
    standard = readers is None
    jobs = SOURCES if standard else readers
    notices = hand(today) if notices is None else notices
    candidates, sources = [], {}
    with ThreadPoolExecutor(5) as pool:
        tasks = {}
        for key, (_, reader) in jobs.items():
            if reader is dividends.taiwan:
                reader = partial(reader, notices=notices)
            tasks[key] = pool.submit(collect, key, reader, now, get, prior)
        for key, job in tasks.items():
            rows, state = job.result()
            candidates.extend(rows)
            sources[key] = dict(state, name=jobs[key][0])
    # Do not publish a fresh time on total failure. The old file carries its
    # own timestamp and the browser continues aging and expiring it.
    require(any(s["state"] == "ok" for k, s in sources.items() if k != "nikkei"), "no automatic reader succeeded")
    # Remember a displaced hand date even after the revised payment ages
    # out of the live source. A later outage must not revive the old entry.
    superseded = {}
    observed = defaultdict(set)
    for row in candidates:
        if not row["carried"]:
            observed[row["id"]].add(row["date"])
    for row in notices:
        key = row["id"]
        terms = [row["date"], row["checked"]]
        if row["date"] >= str(today - 3 * DAY):
            if observed[key] and row["date"] not in observed[key]:
                superseded[key] = terms
            elif not observed[key] and prior.get("superseded", {}).get(key) == terms:
                superseded[key] = terms
                continue
        checked = datetime.combine(date.fromisoformat(row["checked"]), datetime.min.time(), SGT)
        candidates.append(dict(row, provider="manual", read_at=stamp(checked), carried=False))
    if standard:
        candidates.extend(dict(r, provider="calendar", read_at=stamp(now), carried=False) for r in operations.hedges(today))
        sources["calendar"] = dict(name="New York trading calendar", read_at=stamp(now), as_of=None,
                                   state="ok", coverage="Hedge dates are calendar estimates")
    # Resolve revisions before the time filter, including moves out of the window.
    rows = [r for r in combine(candidates) if r["date"] >= str(today - 3 * DAY)]
    require(rows, "refusing to publish an empty file")
    if rates is None:
        currencies = {r["currency"] for r in rows if r["amount"] and not r["fixed_usd"]} - {"USD"}
        rates, marks = conversions(now, get, currencies)
        sources.update(marks)
    valued = list(value_rows(rows, now, rates, prior))
    valued.sort(key=lambda r: (r["date"], r["pct"] is None, -(r["pct"] or 0), r["name"], r["id"]))
    return dict(schema=VERSION, built_at=stamp(now), close=str(last_close(now)), through=valued[-1]["date"],
                survey=BIS, sources=sources, superseded=superseded, rows=valued)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--previous", type=Path)
    args = parser.parse_args()
    previous = json.loads(args.previous.read_text()) if args.previous else None
    data = build(datetime.now(UTC), previous=previous)
    args.out.mkdir(exist_ok=True, parents=True)
    tmp = args.out / "flowcal.tmp"
    tmp.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n", encoding="utf-8")
    tmp.replace(args.out / "flowcal.json")
    print(f"{len(data['rows'])} payments and windows through {data['through']}")
    print("Sources", ", ".join(f"{k} {s['state']}" for k, s in data["sources"].items()))


if __name__ == "__main__":
    main()
