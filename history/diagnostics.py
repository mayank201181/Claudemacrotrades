"""Public Actions summary. Only fixed labels and counts of series can leave here."""
from collections import Counter, defaultdict
import os
from urllib.error import HTTPError, URLError

try:
    from requests import exceptions as request_errors
except ImportError:  # Desk health imports PUBLISHERS only and installs no HTTP client.
    class request_errors:
        class Timeout(Exception):
            pass

        class ConnectionError(Exception):
            pass


# Never render source strings from the index or private receipt. Distinguish
# different DTCC tapes, but group shared publishers across adapter modules.
PUBLISHERS = {
    "ASX / RBA": "asx_rba",
    "AsianBondsOnline": "asianbondsonline",
    "BCB": "bcb",
    "BNM": "bnm",
    "Bank Negara Malaysia": "bnm",
    "Bank of Canada": "boc",
    "Bank of England": "boe",
    "Bank of Italy": "bdi",
    "Bank Negara Malaysia · traded MGS": "bnm",
    "HKGB Closing Reference Pricings": "hkgb",
    "Taipei Exchange (TPEx)": "tpex",
    "Yahoo Finance Japan": "yahoo_japan",
    "China Securities Index": "csi",
    "No active feed": "source_blocked",
    "Bank of England via FRED": "fred",
    "Bank of Thailand": "bot",
    "Bundesbank": "bundesbank",
    "CFETS": "cfets",
    "Cboe": "cboe",
    "ChinaBond": "chinabond",
    "DTCC CFTC FX forward prints": "dtcc_forwards",
    "DTCC FX ATM estimate": "dtcc_vol",
    "DTCC + US Treasury": "dtcc_swaps",
    "DTCC SDR 5Y median": "dtcc_swaps",
    "DTCC public CFTC Part 43": "dtcc_swaps",
    "Dukascopy bid, NY 17:00": "dukascopy",
    "ECB": "ecb",
    "ECB AAA spot curve": "ecb",
    "EIA": "eia",
    "FRED": "fred",
    "Investing.com": "investing",
    "Japan MoF": "mof",
    "MAS": "mas",
    "MNB": "mnb",
    "MNB BIRS fixing": "mnb",
    "Norges Bank": "norges",
    "RBA": "rba",
    "RBNZ": "rbnz",
    "SNB": "snb",
    "Same-date USD legs, NY 17:00": "fx_cross",
    "Same-date yield difference": "yield_difference",
    "Sveriges Riksbank": "riksbank",
    "US Treasury": "treasury",
    "Westmetall / LME": "westmetall",
    "Yahoo Finance": "yahoo",
    "Yahoo hourly, NY 17:00": "yahoo_hourly",
}
HTTP = {n: f"http_{n}" for n in (400, 401, 403, 404, 408, 409, 410, 425, 429, 451, 500, 502, 503, 504)}
CLASSES = {label: label for label in (
    *HTTP.values(), "http_other", "timeout", "network", "invalid_data", "blocked", "cooldown", "unavailable",
    "empty", "no_prints", "below_depth", "resume", "encode", "stage", "other",
)}


def failure_code(exc):
    """Extract typed HTTP/transport failures without parsing exception text."""
    # Adapters may deliberately wrap an upstream exception. Follow explicit
    # causality only, never a message, URL or unrelated exception context.
    for _ in range(4):
        if exc.__cause__ is None or getattr(exc, "code", None) is not None:
            break
        exc = exc.__cause__
    code = getattr(exc, "code", None)
    if type(code) is str and code in CLASSES:
        return CLASSES[code]
    status = getattr(getattr(exc, "response", None), "status_code", None)
    for value in (code, status):
        if type(value) is int and value in HTTP:
            return HTTP[value]
    if isinstance(exc, HTTPError):
        return "http_other"
    if isinstance(exc, (TimeoutError, request_errors.Timeout)) or isinstance(getattr(exc, "reason", None), TimeoutError):
        return "timeout"
    if isinstance(exc, (ConnectionError, URLError, request_errors.ConnectionError)):
        return "network"
    if isinstance(exc, (ValueError, KeyError, TypeError)):
        return "invalid_data"
    return "other"


def _positive(value, limit=0):
    return type(value) is int and value > limit


def _publisher(spec):
    publisher = spec.get("source")
    return PUBLISHERS.get(publisher, "other") if type(publisher) is str else "other"


def issue_marker(specs, series, results):
    """One vote per affected series. Use overdue sessions, never raw age."""
    counts = Counter()
    for spec, row, audit in zip(specs, series, results, strict=True):
        overdue = row.get("cadence") != "print" and _positive(row.get("stale"))
        if overdue or "failure" in audit:
            counts[_publisher(spec)] += 1
    top = sorted(counts, key=lambda source: (-counts[source], source))[:3]
    return " ".join([str(counts.total()), *(f"{source}={counts[source]}" for source in top)])


def _table(groups, columns):
    names = columns.split()
    lines = [f"| source | {' | '.join(names)} |", "|---|" + "---:|" * len(names)]
    for source, counts in sorted(groups.items()):
        lines.append(f"| {source} | " + " | ".join(str(counts[k]) for k in names) + " |")
    return lines


def render_summary(specs, series, results):
    """Use the same post-cadence stale flag as Desk Health. Counts can overlap."""
    totals, prints = defaultdict(Counter), defaultdict(Counter)
    failures, fx = Counter(), Counter()
    investing, migrated = defaultdict(Counter), defaultdict(Counter)
    for spec, row, audit in zip(specs, series, results, strict=True):
        source = _publisher(spec)
        stats = totals[source]
        status = row.get("status")
        raw = row.get("raw_lag", row.get("stale"))
        stats["total"] += 1
        stats["raw_lagged"] += _positive(raw)
        stats["stale"] += _positive(row.get("stale"))
        if spec.get("legacy_symbol"):
            counts = migrated[source]
            counts["aliases"] += bool(spec.get("retired_id"))
            counts["direct"] += not spec.get("retired_id") and status != "source_blocked"
            counts["excluded"] += status == "source_blocked"
            counts["failed"] += "failure" in audit
            counts["checked"] += _positive(audit.get("overlap"))
            counts["mismatch"] += _positive(audit.get("mismatches"))
            counts["spliced"] += bool(row.get("prefix_last"))
        if status == "source_blocked":
            stats["blocked"] += 1
        if "failure" in audit:
            stats["failed"] += 1
            # A Blob read/write error must not look like an HTTP block on the feed.
            phase = audit.get("phase")
            label = phase if phase in ("resume", "encode", "stage") else audit.get("failure_code")
            stats["blocked"] += status == "blocked" or label in ("blocked", "http_401", "http_403")
            failures[source, CLASSES.get(label, "other") if type(label) is str else "other"] += 1
        elif status in ("ok", "mismatch"):
            stats["succeeded"] += 1

        # The reported incident covers benchmarks and indices. Keep its
        # denominator distinct from the other Investing instruments without
        # making any additional requests or exposing instrument identifiers.
        if source == "investing" and spec.get("feed") == "investing":
            group = (spec.get("asset_class"), spec.get("sub_class"))
            target = group in (("Rates", "Government"), ("Equities", "Index"))
            cohort = investing["benchmarks_and_indices" if target else "other"]
            cohort["total"] += 1
            cohort["passed"] += "failure" not in audit
            cohort["failed"] += "failure" in audit

        if row.get("cadence") == "print":
            counts = prints[source]
            counts["no_prints"] += status == "no_prints"
            counts["below_depth"] += status == "below_depth"
            if _positive(row.get("rows")):
                counts["last_print"] += 1
                counts["illiquid"] += _positive(raw, 60)

        if spec.get("feed") in ("duka", "nyhour", "cross") and _positive(audit.get("overlap")):
            before = audit.get("mismatches")
            fx["compared_before"] += 1
            fx["compared_after"] += _positive(audit.get("current_overlap", audit["overlap"]))
            fx["before"] += _positive(before)
            fx["after"] += _positive(audit.get("current_mismatches", before))

    lines = ["## History series by primary source", "",
             *_table(totals, "total succeeded failed blocked raw_lagged stale")]
    if failures:
        lines.extend(["", "### Failure classes", ""])
        for (source, label), count in sorted(failures.items()):
            lines.append(f"- {source}: {count} {label}")
    if investing:
        lines.extend(["", "### Investing primary series", "",
                      *_table(investing, "total passed failed")])
    if migrated:
        lines.extend(["", "### Former Investing series", "",
                      *_table(migrated, "aliases direct excluded failed checked mismatch spliced")])
    if prints:
        lines.extend(["", "### Print series", "",
                      *_table(prints, "last_print illiquid no_prints below_depth")])
    if fx:
        lines.extend(["", "### FX spot series", "",
                      "| rule | compared | mismatches |", "|---|---:|---:|",
                      f"| before | {fx['compared_before']} | {fx['before']} |",
                      f"| after | {fx['compared_after']} | {fx['after']} |"])
    return "\n".join(lines) + "\n"


def _previous_summary(previous):
    """Regrade the untouched prior snapshot on its own clock, before any recovery.

    The old index cannot distinguish an absent print from a failed tape. Keep
    its recorded failure count and expose empty print IDs only as a count.
    """
    from .engine import freshness
    counts = Counter()
    try:
        for prior in previous.values():
            item = freshness(dict(prior), prior["expected"], [])
            counts["old"] += _positive(prior["stale"])
            counts["adjusted"] += _positive(item["stale"])
            counts["failed"] += prior["status"] in ("blocked", "failed", "unavailable")
            if item["cadence"] == "print":
                counts["last_print"] += _positive(item["rows"])
                counts["illiquid"] += _positive(item["raw_lag"], 60)
                counts["empty"] += not item["rows"]
    except (KeyError, ValueError, TypeError, OverflowError):
        return ""
    return ("\n### Previous index at its original cutoff\n\n"
            "| published_stale | adjusted_stale | last_print | illiquid | empty_print_series | recorded_failures |\n"
            "|---:|---:|---:|---:|---:|---:|\n"
            f"| {counts['old']} | {counts['adjusted']} | {counts['last_print']} | "
            f"{counts['illiquid']} | {counts['empty']} | {counts['failed']} |\n")


def write_summary(specs, series, results, previous=None):
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        text = render_summary(specs, series, results)
        if previous and series and "cadence" in series[0]:
            text += _previous_summary(previous)
        try:
            with open(path, "a", encoding="ascii") as output:
                output.write(text)
        except OSError:
            # Optional Actions diagnostics must not prevent receipt/index publication.
            pass
