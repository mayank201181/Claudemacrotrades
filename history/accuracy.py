"""Private read-only checks on the exact shards selected for publication.

Only bounded per-check summaries belong in the index. Keep the gap inventory in
the private receipt and the bounded leaderboards and counts in both.
"""
from collections import Counter, defaultdict
from datetime import date, timedelta
from functools import lru_cache
from math import isfinite
import heapq

WINDOW = 20
CODES = frozenset("""
    integrity intraday_range calendar coverage gaps secondary jumps publisher_sample
    fx_triangle_close fx_triangle_open fx_computed fx_inputs fx_inverse duplicate
    iv_band iv_triangle rate_inputs rate_identity benchmark_curve swap_spread curve_gap curve_kink
    fwd_cip fwd_sign fwd_term futures_basis etf_corr etf_gap
""".split())
UNITS = frozenset(("count", "bp", "%", "pips", "rho", "vol_pt", "r"))


@lru_cache(maxsize=512)
def _start(calendar, expected):
    """Use venue sessions. Twenty sparse prints might span several years."""
    from scripts.freshness import is_session
    try:
        end = date.fromisoformat(expected)
        remaining = WINDOW
        for n in range(90):
            day = end - timedelta(days=n)
            if is_session(calendar, day):
                remaining -= 1
                if not remaining:
                    return day.isoformat()
    except (KeyError, ValueError, OverflowError, RuntimeError):
        pass
    return ""


def _empty(reason="no_overlap"):
    return dict(status="skip", n=0, failures=0, worst=0, date="", unit="count",
                reason=reason, confirmed=0, rolls=0)


class _Stats:
    """One vote per session. Multiple tests of a candle can fail together."""

    def __init__(self):
        self.rows = defaultdict(dict)
        self.seen = {}
        self.failed = {}

    def skip(self, key, code, reason):
        if code not in self.rows[key]:
            self.rows[key][code] = _empty(reason)

    def add(self, key, code, day, breach, unit, reason):
        group = key, code
        if group not in self.seen:
            self.seen[group] = set()
            self.failed[group] = set()
            self.rows[key][code] = dict(_empty(""), status="pass", unit=unit)
        r = self.rows[key][code]
        if day not in self.seen[group]:
            self.seen[group].add(day)
            r["n"] += 1
        if breach is None:
            return
        if day not in self.failed[group]:
            self.failed[group].add(day)
            r["failures"] += 1
        if r["status"] != "fail" or abs(breach) > abs(r["worst"]):
            r.update(status="fail", date=day, worst=float(breach), unit=unit, reason=reason)


class Book:
    """A read-only view of stored columns with a separate diagnostic accumulator."""

    def __init__(self, specs, meta, data, *, full=True, secondary=None, dividends=None,
                 asof="", previous=None, starts=None):
        # Decorate private spec copies only, never the acquisition registry.
        self.specs = {k: dict(v) for k, v in specs.items()}
        self.meta, self.data, self.full = {k: dict(v) for k, v in meta.items()}, data, full
        self.secondary, self.dividends = secondary or {}, dividends or {}
        self.asof = asof or max((s.get("last", "") for s in meta.values()), default="")
        self.previous = previous or {}
        self.gap_counts, self.gap_list = {}, defaultdict(list)
        self._columns, self._dates, self._tail = {}, {}, {}
        self._current, self._recent, self._sealed = _Stats(), _Stats(), _Stats()
        self._triangles, self._last_triangles = [], []
        self.fx_cuts, self.fx_review = {}, []
        self.breaches = defaultdict(lambda: defaultdict(dict))
        self.fx_evidence, self.masked, self.ranges, self.revalidated = {}, {}, {}, {}
        for key, shard in data.items():
            prior = self.previous.get(key, {})
            if (prior.get("sha256") and prior["sha256"] == self.meta[key].get("sha256")
                    and "accuracy" in prior):
                # Only compare the old gap count if this exact shard was retained.
                self.meta[key]["gaps"] = prior["accuracy"]["gaps"]
            days = shard.get("d", [])
            meta_row = self.meta.get(key, {})
            expected = meta_row.get("expected")
            calendar = meta_row.get("calendar") or self.specs[key].get("calendar")
            boundary = _start(calendar, expected) if expected and calendar else ""
            self._tail[key] = boundary or (days[-WINDOW] if len(days) >= WINDOW else "")
            # On an append, also include every new row even after a long outage.
            start = min((starts or {}).get(key, self._tail[key]), self._tail[key])
            self._dates[key] = list(days) if full else [day for day in days if day >= start]

    def col(self, key, field="c"):
        cache = key, field
        if cache not in self._columns:
            raw = self.data.get(key, {})
            self._columns[cache] = {d: v for d, v in zip(raw.get("d", []), raw.get(field, []))
                                    if v is not None}
        return self._columns[cache]

    def dates(self, key):
        return self._dates.get(key, [])

    def record(self, key, code, day, breach=None, unit="count", reason=""):
        if code not in CODES or unit not in UNITS or (breach is not None and not isfinite(breach)):
            raise ValueError("Unknown check, unit or invalid diagnostic")
        if breach is not None:
            events = self.breaches[key][code]
            if day not in events or abs(breach) > abs(events[day][1]):
                events[day] = reason, breach
        self._current.add(key, code, day, breach, unit, reason)
        if day >= self._tail.get(key, ""):
            self._recent.add(key, code, day, breach, unit, reason)
        elif breach is not None:
            self._sealed.add(key, code, day, breach, unit, reason)

    def skip(self, key, code, reason="no_overlap"):
        if code not in CODES:
            raise ValueError("Unknown check")
        for stats in (self._current, self._recent):
            stats.skip(key, code, reason)

    def note(self, key, code, day, reason):
        field = {"confirmed_move": "confirmed", "roll": "rolls"}[reason]
        self.record(key, code, day)
        for stats in (self._current, self._recent):
            if day in stats.seen.get((key, code), ()):
                stats.rows[key][code][field] += 1

    def triangle(self, key, day, gap_bp, reason):
        # Rank only comparable directly observed close gaps. No price levels.
        entry = abs(gap_bp), key, day, float(gap_bp), reason
        for heap in (self._triangles, self._last_triangles):
            if heap is self._last_triangles and day < self._tail.get(key, ""):
                continue
            heapq.heappush(heap, entry)
            if len(heap) > 10:
                heapq.heappop(heap)

    def top(self, recent=False):
        heap = self._last_triangles if recent else self._triangles
        return [dict(pair=k, date=d, bp=gap, reason=reason)
                for _, k, d, gap, reason in sorted(heap, reverse=True)]

    def gap(self, key, first, last, count):
        self.gap_list[key].append([first, last, count])

    def results(self, recent=False):
        if recent:
            for key, checks in self._current.rows.items():
                for code in checks:
                    self._recent.skip(key, code, "no_overlap")
        return (self._recent if recent else self._current).rows

    def carry(self, key):
        """Keep earlier failures until the affected observation is rechecked.

        In particular a rotating publisher sample, a missing reference or an
        incomplete full replay cannot clear an older finding. Prefer a locked
        historical breach over a skipped tail observation of the same test.
        """
        old = self.previous.get(key, {}).get("accuracy", {})
        carried = {}
        for group in ("prior", "checks"):
            for code, before in old.get(group, {}).items():
                if before["status"] != "fail" or code in carried:
                    continue
                if before["date"] not in self._current.seen.get((key, code), ()):
                    carried[code] = before
        for code, row in self._sealed.rows.get(key, {}).items():
            existing = carried.get(code)
            frozen_n = (self._current.rows[key][code]["n"]
                        - self._recent.rows.get(key, {}).get(code, {}).get("n", 0))
            extra = dict(row, n=max(row["failures"], frozen_n))
            if existing:
                # The carried finding and the sealed rows describe the same
                # frozen history. Never add them: a sum ratchets every run.
                best = existing if abs(existing["worst"]) >= abs(row["worst"]) else row
                extra = dict(best, n=max(existing["n"], extra["n"]),
                             failures=max(existing["failures"], row["failures"]))
            carried[code] = extra
        for code, row in carried.items():
            # A prior count can never exceed the sessions tested now. This also
            # repairs counts inflated by the old sum (Dec 2026, USDCHF refused).
            cap = self._current.rows.get(key, {}).get(code, {}).get("n")
            n, failures = (min(row["n"], cap), min(row["failures"], cap)) if cap else (row["n"], row["failures"])
            n = min(100_000, max(n, failures, row["confirmed"] + row["rolls"]))
            carried[code] = dict(row, n=n, failures=min(failures, n))
        return carried

    def index_record(self, key):
        dates = self.dates(key)
        checks = self.results().get(key, {})
        item = dict(checks=checks, prior=self.carry(key), gaps=self.gap_counts.get(key, 0),
                    scope="full" if self.full else "recent", **{"from": dates[0] if dates else ""},
                    through=dates[-1] if dates else "")
        link = self.specs.get(key, {}).get("accuracy_link")
        if link:
            item["reference"] = dict(name=link[0], url=link[1])
        return item


def counts(records):
    groups = defaultdict(Counter)
    for checks in records.values():
        for code, result in checks.items():
            group = groups[code]
            group[result["status"]] += 1
            group["covered"] += result["status"] != "skip"
            group["sessions"] += result["n"]
    return {code: dict(g) for code, g in groups.items()}


def flagged(record):
    return any(r["status"] == "fail" for k in ("checks", "prior")
               for r in record.get(k, {}).values())


def summary(book):
    """Strict allowlists. No IDs, dates, sizes, URLs, payloads or exception messages."""
    from .diagnostics import _publisher
    current = book.results()
    lines = ["", "## History accuracy", ""]
    scopes = [("Full history" if book.full else "Append window", current),
              ("Last 20 sessions", book.results(recent=True))]
    for name, records in scopes:
        lines.extend([f"### {name}", "", "| check | covered | passed | flagged | skipped |",
                      "|---|---:|---:|---:|---:|"])
        for code, group in sorted(counts(records).items()):
            if code in CODES:
                lines.append(f"| {code} | " + " | ".join(str(group.get(k, 0))
                             for k in ("covered", "pass", "fail", "skip")) + " |")
        lines.append("")
    lines.extend(["### Accuracy by source including unresolved findings", "",
                  "| source | assessed | flagged |", "|---|---:|---:|"])
    by_source = defaultdict(Counter)
    for key, spec in book.specs.items():
        row = book.index_record(key)
        if any(x["n"] for x in row["checks"].values()) or row["prior"]:
            counts_for_source = by_source[_publisher(spec)]
            counts_for_source["assessed"] += 1
            counts_for_source["flagged"] += flagged(row)
    for source, group in sorted(by_source.items()):
        lines.append(f"| {source} | {group['assessed']} | {group['flagged']} |")
    lines.extend(["", "### New findings by check and source", "",
                  "| check | source | flagged |", "|---|---|---:|"])
    failures = Counter((code, _publisher(book.specs[key]))
                       for key, checks in current.items()
                       for code, result in checks.items() if result["status"] == "fail")
    for (code, source), n in sorted(failures.items()):
        lines.append(f"| {code} | {source} | {n} |")
    return "\n".join(lines) + "\n"


def check(book, *, remote=False):
    """Compare selected observations without writing to a shard or its provider."""
    from . import accuracy_bars, accuracy_fx, accuracy_rates, accuracy_relative
    if remote:
        from . import accuracy_sample, accuracy_dividends
        accuracy_sample.add_references(book)
        accuracy_dividends.load(book)
    for suite in (accuracy_bars, accuracy_fx, accuracy_rates, accuracy_relative):
        suite.run(book)
        # Each check belongs to one suite. Drop its temporary column view
        # before processing the next family.
        book._columns.clear()
    if remote:
        accuracy_sample.run(book)
    return book


def audit(book, series, *, remote=False):
    import os
    check(book, remote=remote)
    for row in series:
        key = row["id"]
        if key not in book.data:
            if row.get("rows") and row.get("accuracy"):
                continue  # unreadable prior shard is already a failed update
            book.skip(key, "coverage", "unreadable_file" if row.get("rows") else "no_observations")
        row["accuracy"] = book.index_record(key)
    from . import adjudication
    adjudication.apply(book, series, remote=remote)
    decisions = adjudication.totals(series)
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        try:
            with open(path, "a", encoding="ascii") as output:
                output.write(summary(book) + adjudication.public_summary(decisions))
        except OSError:
            pass
    return dict(window="full" if book.full else "append", counts=counts(book.results()),
                recent=counts(book.results(recent=True)), fx=book.top(), recent_fx=book.top(True),
                fx_review=book.fx_review, verdicts=decisions,
                gaps=dict(book.gap_list), flagged=sum(flagged(r["accuracy"]) for r in series))
