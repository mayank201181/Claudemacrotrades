"""Private, dated dispositions alongside (never in place of) the raw checks.

One finding per instrument, check and date. Collapse only at presentation
time. The retained dates are needed to age a finding across the rolling
boundary even when the original publisher has stopped providing the date.
"""
from collections import Counter, defaultdict
from datetime import date

from .review_evidence import Evidence

PENDING = "UNRESOLVED"
PRIORITY = {"EXPLAINED": 1, "FIXED": 2, PENDING: 3}
VERIFIED = {"verified_yahoo", "verified_cross", "verified_bi5", "verified_chart"}


def _previous(book, key, result):
    old = book.previous.get(key, {}).get("accuracy", {})
    entries = {}
    for group in old.get("verdicts", {}).get("groups", ()):
        code = group["check"]
        seen = book._current.seen.get((key, code), ())
        for day in group["dates"]:
            if day not in seen or group["verdict"] == "FIXED":
                entries[code, day] = group["verdict"], group["reason"]
    # A v8 snapshot only retained the worst date. Never impute dates for
    # the other failures. A full audit upon upgrade reconstructs the rest.
    for code, prior in result.get("prior", {}).items():
        if prior["date"] not in book._current.seen.get((key, code), ()):
            entries.setdefault((code, prior["date"]), (PENDING, prior["reason"] or "evidence_missing"))
    if key not in book.data:
        for code, finding in result.get("checks", {}).items():
            if finding["status"] == "fail":
                entries.setdefault((code, finding["date"]), (PENDING, finding["reason"] or "evidence_missing"))
    return entries


def _ledger(book, key, record, evidence):
    entries = _previous(book, key, record)
    for code, events in book.breaches.get(key, {}).items():
        for day, (reason, _) in events.items():
            try:
                verdict = evidence.decide(key, code, day, reason)
            except (IndexError, KeyError, ValueError, TypeError, ArithmeticError, RuntimeError):
                verdict = PENDING, "evidence_missing"
            entries[code, day] = verdict or (PENDING, reason or "evidence_missing")

    # Verified is a writer disposition tied to an actual released row.
    # A masked/rejected row still needs attention. Never clear a new
    # integrity failure merely because the row was once repaired.
    meta = book.meta.get(key, {})
    retained = set(book.data.get(key, {}).get("d", ())) if meta.get("quarantine") else set()
    for event in meta.get("quarantine", ()):
        day, action = event["date"], event["action"]
        if day in book.breaches.get(key, {}).get("integrity", {}):
            continue
        if action in VERIFIED and day in retained:
            verdict = "FIXED", "verified_repair"
        elif action == "kept_verified" and day in retained:
            verdict = "EXPLAINED", "prior_confirmed"
        else:
            verdict = PENDING, "quarantined"
        entries["integrity", day] = verdict
    for day in book.masked.get(key, ()):
        if day not in book.breaches.get(key, {}).get("coverage", {}):
            entries["coverage", day] = "FIXED", "mask_recount"

    grouped = defaultdict(list)
    for (code, day), (verdict, reason) in entries.items():
        if date.fromisoformat(day).isoformat() != day:
            raise ValueError("Invalid finding date")
        grouped[code, verdict, reason].append(day)
    from .accuracy import _start
    since = book._tail.get(key) or (_start(meta["calendar"], meta["expected"])
                                    if meta.get("calendar") and meta.get("expected") else "")
    return dict(since=since, groups=[
        dict(check=code, verdict=status, reason=reason, dates=sorted(days))
        for (code, status, reason), days in sorted(grouped.items())])


def apply(book, series, *, remote=False):
    proof = Evidence(book, remote=remote)
    for item in series:
        key = item["id"]
        if item.get("rows") and key not in book.data and item["accuracy"].get("verdicts"):
            # Keep findings on an unreadable shard but age them with the venue.
            from .accuracy import _start
            if item.get("expected") and item.get("calendar"):
                item["accuracy"]["verdicts"]["since"] = _start(item["calendar"], item["expected"])
            continue
        result = item["accuracy"]
        result["verdicts"] = _ledger(book, key, result, proof)


def unresolved(series):
    """Yield strictly the three private export columns, sorted by id, check, date."""
    for s in sorted(series, key=lambda item: item["id"]):
        groups = s["accuracy"]["verdicts"]["groups"]
        yield from sorted((s["id"], g["check"], day) for g in groups
                          if g["verdict"] == PENDING for day in g["dates"])


def totals(series):
    """One vote per series/check/scope. Retain date-level evidence for mixed cases."""
    result = {window: defaultdict(Counter) for window in ("full", "recent", "older")}
    for s in series:
        ledger = s["accuracy"]["verdicts"]
        best = {}
        for group in ledger["groups"]:
            days = group["dates"]
            scopes = ["full"]
            if ledger["since"] and days[-1] >= ledger["since"]:
                scopes.append("recent")
            if not ledger["since"] or days[0] < ledger["since"]:
                scopes.append("older")
            for scope in scopes:
                vote = scope, group["check"]
                verdict = group["verdict"]
                if vote not in best or PRIORITY[best[vote]] < PRIORITY[verdict]:
                    best[vote] = verdict
        for (scope, code), status in best.items():
            result[scope][code][status] += 1
    return {k: {code: dict(v) for code, v in by.items()} for k, by in result.items()}


def public_summary(counts):
    from .accuracy import CODES
    lines = ["", "## Accuracy dispositions (series per check)", "",
             "| window | check | explained | fixed | unresolved |", "|---|---|---:|---:|---:|"]
    for scope in ("full", "recent", "older"):
        for code, row in sorted(counts[scope].items()):
            if code in CODES:
                lines.append(f"| {scope} | {code} | " + " | ".join(str(int(row.get(k, 0)))
                             for k in PRIORITY) + " |")
    return "\n".join(lines) + "\n"
