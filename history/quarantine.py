"""Explicit, private remediation for rejected New York sessions.

Only verified replacements of quarantined observations may cross the frozen
revision boundary. Failed verification leaves the original object protected
by its digest and withholds the session from all signed-in reads.
"""
from datetime import date
from math import isfinite

from hybrid import duka_guard
from .engine import as_rows, merge


_REPAIRS = frozenset({"verified_bi5", "verified_cross", "verified_yahoo", "verified_chart"})
_REASONS = frozenset({"bounds", "level", "range", "invalid", "jump"})
_ORIGINS = frozenset({"stored", "chart", "bi5", "derived"})


def _reason(key, values):
    o, h, l, c = values
    if o is h is l is None:
        o = h = l = c
    return duka_guard.reason(key, o, h, l, c)


def usable(shard, meta):
    """Use the same release mask as the signed-in reader, including as a leg."""
    held = {q["date"] for q in meta.get("quarantine", ()) if q["action"] == "quarantine"}
    if not held:
        return shard
    return dict(shard, **{k: [v for d, v in zip(shard["d"], shard[k], strict=True) if d not in held]
                          for k in "dohlc"}, rolls=[d for d in shard["rolls"] if d not in held])


def peer_closes(key, peers, previous):
    other = {"USDCNH": "AUDCNH", "AUDCNH": "USDCNH"}.get(key)
    if other not in peers:
        return {}
    meta = previous[other]
    if not meta["source"].startswith("Dukascopy") or meta["symbol"] != other:
        return {}
    reviewed = {q["date"] for q in meta.get("quarantine", ())}
    return {d: r[4] for d, r in as_rows(peers[other]).items()
            if d >= meta["primary_first"] and d not in reviewed and not _reason(other, r[1:])}


def _replacement(key, days, peer):
    if not days or key not in {"USDCNH", "AUDCNH"}:
        return {}
    from hybrid import cnh_repair
    with duka_guard.capture() as events:
        try:
            opts = {"peer_cut": peer} if peer else {}
            candidates = cnh_repair.verified(key, sorted(days), allow_close_only=True, **opts)
        except (ValueError, RuntimeError, OSError, TimeoutError):
            return {}
    evidence = {e["date"]: e["action"] for e in events
                if e["id"] == key and e["action"] in _REPAIRS}
    return {d: (tuple(values), evidence[d]) for d, values in candidates.items()
            if d in days and d in evidence and len(values) == 4
            and all(x is None or type(x) in (float, int) and isfinite(x) for x in values)
            and not _reason(key, values)}


class Review:
    def __init__(self, spec, prior, expected):
        self.key = spec["id"]
        self.active = spec.get("feed") == "duka" or self.key in ("XAUUSD", "XAGUSD")
        self.end = expected
        self.journal = {e["date"]: dict(e) for e in (prior or {}).get("quarantine", ())}
        self.verified = {}
        self.original = {}
        self.peer = {}

    def reject(self, day, reason, source):
        if (day > self.end or date.fromisoformat(day).isoformat() != day or
                date.fromisoformat(day).weekday() >= 5):
            return
        if source != "stored" and day in self.journal and self.journal[day]["action"] != "quarantine":
            return  # A repeat of the defective raw response cannot undo a verified correction.
        self.journal[day] = dict(date=day, reason=reason if reason in _REASONS else "invalid",
                                 source=source if source in _ORIGINS else "chart", action="quarantine")

    def inspect(self, prior, old):
        if not self.active or not old:
            return
        first = prior.get("primary_first") or prior["first"]
        self.original = as_rows(old)
        for d, row in self.original.items():
            if d < first:
                continue  # Official fixing prefix, never a Dukascopy quote.
            reason = _reason(self.key, row[1:])
            if reason:
                self.reject(d, reason, "stored")

    def observe(self, events):
        if self.active:
            for e in events:
                if e.get("id") == self.key and e.get("action") == "quarantine":
                    self.reject(e["date"], e["reason"], e["source"])

    def combine(self, spec, old, batch, full, prior):
        if not self.active:
            return merge(spec, old, batch, self.end, full, prior), batch
        for row in batch["primary"]:
            reason = _reason(self.key, row[1:])
            if reason:
                self.reject(row[0], reason, "chart" if spec.get("feed") == "duka" else "bi5")
        if not self.journal:
            return merge(spec, old, batch, self.end, full, prior), batch

        # Never allow a second pull of a rejected quote back in through the
        # normal revision window, including a degraded close-only response.
        primary = [r for r in batch["primary"] if r[0] not in self.journal]
        # The batch's own first session. A verified correction inside that span
        # (including the latest stored session) must reach the merge as a live
        # observation, or the merge would see a shorter primary and refuse it.
        window = min((r[0] for r in batch["primary"]), default=None)
        failed = {d for d, e in self.journal.items() if e["action"] == "quarantine"}
        replacements = _replacement(self.key, failed, self.peer)
        repaired_old = {}
        for d, (values, action) in replacements.items():
            if d in self.original:
                before = self.original[d][1:]
                # A discarded non-terminal hour need not invalidate an
                # independently corroborated, otherwise clean close-only row.
                if (before[:3] == (None, None, None) and not _reason(self.key, before)
                        and abs(before[3] / values[3] - 1) <= .001):
                    action = "kept_verified"
                    if window is not None and d >= window:
                        primary.append([d, *before])
                else:
                    repaired_old[d] = values
                    if window is not None and d >= window:
                        primary.append([d, *values])
            else:
                primary.append([d, *values])
            self.verified[d] = action

        # Work on copies. The old digest remains available on an outage, a
        # failed stage or a CAS conflict. Never self-check against Yahoo.
        clean = dict(batch, primary=sorted(primary),
                     secondary=[r for r in batch.get("secondary", ()) if r[0] not in self.journal])
        frozen = old
        # A cold run may have withheld a session entirely. A later
        # verification can restore exactly that hole even after the revision
        # window has moved on. Never insert an unreviewed historical day.
        holes = {d: vals for d, (vals, _) in replacements.items()
                 if old and old["d"][0] < d < old["d"][-1] and d not in self.original}
        if repaired_old or holes:
            rows = self.original.copy()
            rows.update({d: (d, *v) for d, v in {**holes, **repaired_old}.items()})
            frozen = dict(old, **{k: list(col) for k, col in
                                 zip("dohlc", zip(*sorted(rows.values())), strict=True)})
        item, data, audit = merge(spec, frozen, clean, self.end, full, prior)
        audit["added"] += len(holes)
        audit["revised"] += sum(self.original[d][1:] != vals for d, vals in repaired_old.items())
        return (item, data, audit), clean

    def finish(self, item, audit, data=None):
        if not self.journal:
            return
        if data is not None and "failure" not in audit:
            present = set(data["d"])
            for d, action in self.verified.items():
                if d in present:
                    self.journal[d]["action"] = action
        item["quarantine"] = [self.journal[d] for d in sorted(self.journal)]
        audit["quarantine"] = item["quarantine"]
        audit["retained_digest"] = item["sha256"]
